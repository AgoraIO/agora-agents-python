"""Validate public write shapes against the packaged, shared OpenAPI contract.

Formats (UUID/date-time) remain server validated. No defaults are injected and no
response fields are discarded; this keeps rollout responses forward compatible.
"""
import copy
import ipaddress
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .errors import V3ValidationError


@lru_cache(maxsize=1)
def specification():
    return json.loads(Path(__file__).with_name("openapi.json").read_text())


def _equal(left, right):
    if isinstance(left, bool) != isinstance(right, bool):
        return False
    return left == right


def validate(value, schema, path="body"):
    if schema is True:
        return
    if schema is False:
        raise V3ValidationError(path + " is not allowed")
    if "$ref" in schema:
        target = specification()
        for key in schema["$ref"][2:].split("/"):
            target = target[key.replace("~1", "/").replace("~0", "~")]
        validate(value, target, path)
    for keyword in ("anyOf", "oneOf"):
        if keyword in schema:
            count = 0
            for candidate in schema[keyword]:
                try:
                    validate(value, candidate, path)
                    count += 1
                except ValueError:
                    pass
            if count == 0 or keyword == "oneOf" and count != 1:
                raise V3ValidationError(path + " does not match " + keyword + " in the public contract")
    for candidate in schema.get("allOf", []):
        validate(value, candidate, path)
    if "if" in schema:
        try:
            validate(value, schema["if"], path)
        except ValueError:
            branch = schema.get("else")
        else:
            branch = schema.get("then")
        if branch is not None:
            validate(value, branch, path)
    if "not" in schema:
        try:
            validate(value, schema["not"], path)
        except ValueError:
            pass
        else:
            raise V3ValidationError(path + " contains an unsupported field combination")
    if "const" in schema and not _equal(value, schema["const"]):
        raise V3ValidationError(path + " has an invalid constant")
    if "enum" in schema and not any(_equal(value, item) for item in schema["enum"]):
        raise V3ValidationError(path + " has an invalid enum value")
    kind = schema.get("type")
    matches = {"object": isinstance(value, dict), "array": isinstance(value, list),
               "string": isinstance(value, str), "boolean": isinstance(value, bool),
               "null": value is None,
               "integer": isinstance(value, int) and not isinstance(value, bool),
               "number": isinstance(value, (int, float)) and not isinstance(value, bool)}
    if isinstance(kind, list):
        if not any(matches.get(item, True) for item in kind):
            raise V3ValidationError(path + " must be one of " + ", ".join(kind))
    elif kind and not matches.get(kind, True):
        raise V3ValidationError(path + " must be " + kind)
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                raise V3ValidationError(path + "." + key + " is required")
        for key, others in schema.get("dependentRequired", {}).items():
            for other in others if key in value else ():
                if other not in value:
                    raise V3ValidationError(f"{path}.{other} is required when {key} is set")
        for limit, compare in (("minProperties", lambda a, b: a < b), ("maxProperties", lambda a, b: a > b)):
            if limit in schema and compare(len(value), schema[limit]):
                raise V3ValidationError(path + " has an invalid number of properties")
        prop_names = schema.get("propertyNames")
        if prop_names is not None:
            for key in value:
                if not isinstance(key, str):
                    raise V3ValidationError(path + " keys must be strings")
                validate(key, prop_names, path + "." + key)
        props = schema.get("properties", {})
        patterns = schema.get("patternProperties", {})
        for key, item in value.items():
            if not isinstance(key, str):
                raise V3ValidationError(path + " keys must be strings")
            candidates = ([props[key]] if key in props else []) + [node for pattern, node in patterns.items() if re.search(pattern, key)]
            if not candidates:
                candidates = [schema.get("additionalProperties", True)]
            for candidate in candidates:
                validate(item, candidate, path + "." + key)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", math.inf):
            raise V3ValidationError(path + " has an invalid number of items")
        if schema.get("uniqueItems") and any(_equal(item, previous) for index, item in enumerate(value) for previous in value[:index]):
            raise V3ValidationError(path + " must contain unique items")
        for index, item in enumerate(value):
            validate(item, schema.get("items", {}), f"{path}[{index}]")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", math.inf) or "pattern" in schema and re.search(schema["pattern"], value) is None:
            raise V3ValidationError(path + " has an invalid length or pattern")
        max_utf8 = schema.get("x-max-utf8-bytes")
        if max_utf8 is not None and len(value.encode("utf-8")) > max_utf8:
            raise V3ValidationError(path + f" exceeds {max_utf8} UTF-8 bytes")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if (
            not math.isfinite(value)
            or value < schema.get("minimum", -math.inf)
            or value > schema.get("maximum", math.inf)
            or value <= schema.get("exclusiveMinimum", -math.inf)
            or value >= schema.get("exclusiveMaximum", math.inf)
        ):
            raise V3ValidationError(path + " is outside its supported range")


def _extras(value, *, saved=False):
    if not isinstance(value, dict):
        return
    credential = value.get("credential")
    if isinstance(credential, dict):
        fields = credential.get("fields")
        if saved and isinstance(fields, dict):
            for item in fields.values():
                if item is not None and (not isinstance(item, str) or re.fullmatch(r"\$secrets\.[A-Za-z0-9_]{1,64}\.[A-Za-z0-9_]{1,64}", item) is None):
                    raise V3ValidationError("Saved BYOK credentials require secret_ref values; inline credentials are allowed only for ephemeral sessions")
    if "allowed_ips" in value and value["allowed_ips"] is not None:
        for address in value["allowed_ips"]:
            try:
                if address == "*":
                    continue
                if "/" in address:
                    host, prefix = address.split("/")
                    if not re.fullmatch(r"0|[1-9][0-9]?", prefix) or int(prefix) > 32:
                        raise V3ValidationError()
                    ipaddress.IPv4Address(host)
                else:
                    ipaddress.IPv4Address(address)
            except (ValueError, TypeError):
                raise V3ValidationError("allowed_ips requires IPv4 addresses, IPv4 CIDRs, or '*'") from None
    for item in value.values():
        if isinstance(item, dict):
            _extras(item, saved=saved)


def validate_write(method, path, body):
    if method in {"GET", "DELETE"} or body is None:
        return
    tail = path.split("/projects/", 1)[-1].split("/", 1)[-1]
    for template, operations in specification()["paths"].items():
        candidate = template.split("{appid}/", 1)[-1]
        pattern = re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(candidate))
        if re.fullmatch(pattern, tail) and method.lower() in operations:
            op = operations[method.lower()]
            schema = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if schema:
                checking = copy.deepcopy(body)
                # Existing optional geofence supplement awaits backend rollout.
                if tail in {"sessions", "sessions/ephemeral"} and isinstance(checking.get("transport"), dict):
                    checking["transport"].pop("geofence", None)
                if method == "PATCH" and tail.startswith("agents/"):
                    # The API accepts null to clear a field of realtime turn detection.
                    # The contract's variants don't list it.
                    pipeline = checking.get("pipeline")
                    turn = pipeline.get("turn_detection") if isinstance(pipeline, dict) and pipeline.get("mode") == "realtime" else None
                    if isinstance(turn, dict):
                        pipeline["turn_detection"] = {key: item for key, item in turn.items() if item is not None or key == "type"}
                validate(checking, schema)
                if method == "POST" and tail in {"agents", "sessions/ephemeral"}:
                    agent = checking.get("agent", checking)
                    stage = (agent.get("pipeline") or {}).get("mllm")
                    if stage:
                        from urllib.parse import urlsplit
                        vendor = stage["vendor"]
                        if not isinstance(vendor, str) or not vendor.strip():
                            raise V3ValidationError("MLLM vendor must be a nonempty string")
                        fields = stage["credential"].get("fields", {})
                        if vendor in {"openai", "azure", "gemini", "vertexai", "openai_gpt_live", "xai"}:
                            if len(fields) != 1 or not (fields.get("api_key") or vendor == "vertexai" and fields.get("adc_credentials_string")):
                                raise V3ValidationError("Expected one MLLM provider credential")
                        elif not fields or any(not isinstance(value, str) or not value for value in fields.values()):
                            raise V3ValidationError("Expected at least one non-empty MLLM provider credential")
                        if vendor == "azure" and not stage.get("url"):
                            raise V3ValidationError("Azure requires a realtime endpoint")
                        if stage.get("url"):
                            endpoint = urlsplit(stage["url"])
                            if vendor in {"gemini", "vertexai"} or endpoint.scheme != "wss" or not endpoint.hostname or endpoint.username is not None or endpoint.port not in (None, 443):
                                raise V3ValidationError("Invalid realtime endpoint")
                if method == "PATCH" and tail.startswith("agents/") and "pipeline" in checking and checking["pipeline"] == {}:
                    raise V3ValidationError("pipeline cannot be empty; omit pipeline to keep it unchanged")
                if tail.startswith("campaigns") and isinstance(checking.get("lifecycle"), dict):
                    life = checking["lifecycle"]
                    idle_ms = life.get("idle_timeout_ms")
                    max_ms = life.get("max_duration_ms")
                    if (idle_ms if idle_ms is not None else 0) > (max_ms if max_ms is not None else 300000):
                        raise V3ValidationError("idle_timeout_ms exceeds max_duration_ms")
                _extras(checking, saved=tail == "agents" or tail.startswith("agents/"))
                if tail == "campaigns" and method == "POST" and len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()) > 10 * 1024 * 1024:
                    raise V3ValidationError("Campaign create body exceeds 10 MiB")
                if tail.startswith("sessions/") and method == "PATCH":
                    pipeline = ((body.get("agent") or {}).get("overrides") or {}).get("pipeline") or {}
                    if isinstance(pipeline, dict):
                        if "mllm" in pipeline and ("llm" in pipeline or {"model", "api_key", "credential", "adc_credentials_string", "location", "project_id", "translate_to", "echo_target_language", "http_options"} & ((pipeline["mllm"] or {}).get("params") or {}).keys()):
                            raise V3ValidationError("Invalid realtime update")
                        for module in pipeline.values():
                            if isinstance(module, dict) and {"url", "base_url", "api_base_url", "endpoint"}.intersection((module.get("params") or {}).keys()):
                                raise V3ValidationError("Session update cannot change endpoint aliases")
            return
