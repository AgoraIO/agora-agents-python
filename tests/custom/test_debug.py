import json
import logging
from typing import Any, Dict, List

import httpx
import pytest

from agora_agent import Agent, Agora, Area, AsyncAgora, Gemini, GeminiSTT, GoogleTTS, V3Options
from agora_agent.agentkit.debug import REDACTED, redact_secrets

API_KEY = "test-google-api-key"
APP_ID = "0" * 32
APP_CERTIFICATE = "1" * 32


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"status": "RUNNING", "create_ts": 1, "agent_session_id": "agent-1"})


def test_redact_rtzr_credentials():
    original = {"credential": {"mode": "byok", "fields": {"client_id": "id", "client_secret": "secret"}}}
    assert redact_secrets(original)["credential"]["fields"] == {"client_id": REDACTED, "client_secret": REDACTED}
    assert original["credential"]["fields"]["client_secret"] == "secret"


def test_redact_secrets_walks_nested_structures() -> None:
    redacted = redact_secrets(
        {
            "appid": APP_ID,
            "properties": {
                "token": "007eJxTYKhsrH10",
                "asr": {"vendor": "gemini", "params": {"api_key": API_KEY, "model": "m"}},
                "mcp_servers": [{"name": "a", "headers": {"authorization": "Bearer x"}}],
            },
        }
    )

    assert redacted == {
        "appid": REDACTED,
        "properties": {
            "token": REDACTED,
            "asr": {"vendor": "gemini", "params": {"api_key": REDACTED, "model": "m"}},
            "mcp_servers": [{"name": "a", "headers": {"authorization": REDACTED}}],
        },
    }


def test_redact_secrets_covers_query_keys_and_google_credentials() -> None:
    redacted = redact_secrets(
        {
            "llm": {
                "url": (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"gemini-2.0-flash:streamGenerateContent?alt=sse&key={API_KEY}"
                ),
            },
            "tts": {"params": {"credentials": API_KEY}},
        }
    )

    assert API_KEY not in json.dumps(redacted)


def test_redact_secrets_leaves_empty_values_visible() -> None:
    assert redact_secrets({"params": {"api_key": ""}}) == {"params": {"api_key": ""}}


def test_redact_secrets_does_not_mutate_input() -> None:
    original = {"properties": {"asr": {"params": {"api_key": API_KEY}}}}
    redact_secrets(original)

    assert original["properties"]["asr"]["params"]["api_key"] == API_KEY


def test_debug_output_redacts_credentials_without_changing_request(capsys) -> None:
    recorder = _Recorder()
    client = Agora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        httpx_client=httpx.Client(transport=recorder),
    )
    agent = (
        Agent(client=client)
        .with_stt(
            GeminiSTT(
                api_key=API_KEY,
                model="gemini-3.7-transcribe-live",
                language="en-US",
                word_timestamp=True,
            )
        )
        .with_llm(Gemini(api_key=API_KEY, model="gemini-2.0-flash"))
        .with_tts(
            GoogleTTS(
                key=API_KEY,
                voice_name="en-US-Chirp3-HD-Charon",
                language_code="en-US",
            )
        )
    )

    agent.create_session(
        channel="debug-channel",
        agent_uid="1",
        remote_uids=["100"],
        debug=True,
    ).start()

    output = capsys.readouterr().out
    assert API_KEY not in output
    assert recorder.requests[0].headers["Authorization"] not in output

    sent = json.loads(recorder.requests[0].content)
    assert sent["agent"]["pipeline"]["asr"]["credential"]["fields"]["api_key"] == API_KEY


def test_redact_secrets_redacts_entire_credential_fields_map_and_secrets_map() -> None:
    payload: Dict[str, Any] = {
        "pipeline": {
            "tts": {
                "vendor": "sarvam",
                "credential": {
                    "mode": "byok",
                    "fields": {
                        "api_subscription_key": "sk-sarvam-secret",
                        "arbitrary_vendor_field": "sk-custom-secret",
                        "empty_field": "",
                    },
                },
            }
        },
        "secrets": {"caller_chosen_name": "sk-secret-set-value"},
    }
    redacted = redact_secrets(payload)
    assert redacted["pipeline"]["tts"]["credential"]["fields"] == {
        "api_subscription_key": REDACTED,
        "arbitrary_vendor_field": REDACTED,
        "empty_field": "",
    }
    assert redacted["secrets"] == {"caller_chosen_name": REDACTED}
    # Original input is never mutated.
    assert payload["pipeline"]["tts"]["credential"]["fields"]["api_subscription_key"] == "sk-sarvam-secret"
    assert payload["secrets"]["caller_chosen_name"] == "sk-secret-set-value"


def test_debug_logging_skips_secrets_writes_and_redacts_credential_fields_sync(caplog) -> None:
    captured: List[httpx.Request] = []
    create_secret = "sk-create-custom-value-991"
    set_key_secret = "sk-setkey-single-value-992"
    sarvam_secret = "sk-sarvam-provider-value-993"

    def handle(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        if request.url.path.endswith("/secrets"):
            return httpx.Response(201, json={"name": "prod", "keys": ["custom_tok"], "create_ts": 1, "update_ts": 1}, headers={"ETag": '"1"'})
        if "/secrets/prod/keys/" in request.url.path:
            return httpx.Response(200, json={"key": "custom_tok"}, headers={"ETag": '"2"'})
        return httpx.Response(
            201,
            json={"agent_session_id": "s1", "status": "running", "create_ts": 1},
            headers={"ETag": '"1"'},
        )

    client = Agora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        debug=True,
        v3=V3Options(base_url="https://mock.agora.test"),
    )
    client._client_wrapper.httpx_client.httpx_client._transport = httpx.MockTransport(handle)

    with caplog.at_level(logging.DEBUG, logger="agora_agent"):
        client.secrets.create(name="prod", secrets={"custom_tok": create_secret})
        client.secrets.set_key(name="prod", key="custom_tok", value=set_key_secret)
        client.sessions.start_ephemeral(
            agent={
                "instructions": "Help",
                "pipeline": {
                    "mode": "cascaded",
                    "tts": {
                        "vendor": "sarvam",
                        "credential": {"mode": "byok", "fields": {"api_subscription_key": sarvam_secret}},
                        "params": {"model": "bulbul:v3", "speaker": "shubh"},
                    },
                },
            },
            transport={"type": "rtc", "channel": "dbg", "subscribe_uids": ["100"]},
        )

    assert len(captured) == 3
    assert json.loads(captured[0].content)["secrets"]["custom_tok"] == create_secret
    assert json.loads(captured[1].content)["value"] == set_key_secret
    assert json.loads(captured[2].content)["agent"]["pipeline"]["tts"]["credential"]["fields"]["api_subscription_key"] == sarvam_secret

    log_text = caplog.text
    assert create_secret not in log_text
    assert set_key_secret not in log_text
    assert sarvam_secret not in log_text
    assert "body=<redacted secrets write>" in log_text
    assert REDACTED in log_text


@pytest.mark.asyncio
async def test_debug_logging_skips_secrets_writes_and_redacts_credential_fields_async(caplog) -> None:
    captured: List[httpx.Request] = []
    create_secret = "sk-async-create-value-994"
    set_key_secret = "sk-async-setkey-value-995"
    sarvam_secret = "sk-async-sarvam-value-996"

    async def handle(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        if request.url.path.endswith("/secrets"):
            return httpx.Response(201, json={"name": "prod", "keys": ["custom_tok"], "create_ts": 1, "update_ts": 1}, headers={"ETag": '"1"'})
        if "/secrets/prod/keys/" in request.url.path:
            return httpx.Response(200, json={"key": "custom_tok"}, headers={"ETag": '"2"'})
        return httpx.Response(
            201,
            json={"agent_session_id": "s1", "status": "running", "create_ts": 1},
            headers={"ETag": '"1"'},
        )

    client = AsyncAgora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        debug=True,
        v3=V3Options(base_url="https://mock.agora.test"),
    )
    client._client_wrapper.httpx_client.httpx_client._transport = httpx.MockTransport(handle)

    with caplog.at_level(logging.DEBUG, logger="agora_agent"):
        await client.secrets.create(name="prod", secrets={"custom_tok": create_secret})
        await client.secrets.set_key(name="prod", key="custom_tok", value=set_key_secret)
        await client.sessions.start_ephemeral(
            agent={
                "instructions": "Help",
                "pipeline": {
                    "mode": "cascaded",
                    "tts": {
                        "vendor": "sarvam",
                        "credential": {"mode": "byok", "fields": {"api_subscription_key": sarvam_secret}},
                        "params": {"model": "bulbul:v3", "speaker": "shubh"},
                    },
                },
            },
            transport={"type": "rtc", "channel": "dbg", "subscribe_uids": ["100"]},
        )

    assert len(captured) == 3
    assert json.loads(captured[0].content)["secrets"]["custom_tok"] == create_secret
    assert json.loads(captured[1].content)["value"] == set_key_secret
    assert json.loads(captured[2].content)["agent"]["pipeline"]["tts"]["credential"]["fields"]["api_subscription_key"] == sarvam_secret

    log_text = caplog.text
    assert create_secret not in log_text
    assert set_key_secret not in log_text
    assert sarvam_secret not in log_text
    assert "body=<redacted secrets write>" in log_text
    assert REDACTED in log_text
