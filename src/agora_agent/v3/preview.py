"""Detect early access providers in an ephemeral session and select their feature header.

To add a provider, append a rule to ``PREVIEW_RULES``. To move one to production,
delete its rule. Nothing else depends on which providers are listed.
"""
from typing import Any, Dict, FrozenSet, List, Mapping, NamedTuple, Optional

PREVIEW_FEATURE_HEADER = "agora-feature"


class PreviewFeatures:
    """Values of the ``agora-feature`` request header."""

    GEMINI = "gemini"
    FISH_AUDIO = "fish-audio"
    SONIOX_OMNIO = "avatar-actions"
    RIME_PRISM = "avatar-actions"
    GRADIUM_SPEAKERS = "avatar-actions"


class PreviewRule(NamedTuple):
    """One early access provider. Every condition that is set must match exactly."""

    feature: str
    stage: str
    vendor: str
    #: Name used in error messages. The matching model name is used when unset.
    label: Optional[str] = None
    models: Optional[FrozenSet[str]] = None
    url: Optional[str] = None
    #: A parameter that must hold a nonempty list.
    list_param: Optional[str] = None


#: In header order.
PREVIEW_RULES = (
    PreviewRule(PreviewFeatures.GEMINI, "asr", "gemini",
                models=frozenset({"gemini-transcribe-live-1", "gemini-transcribe-1"})),
    PreviewRule(PreviewFeatures.GEMINI, "mllm", "gemini",
                models=frozenset({"gemini-4-live", "gemini-4-live-translate", "models/gemini-live-1"})),
    PreviewRule(PreviewFeatures.GEMINI, "mllm", "gemini_duplex", "Gemini Live Duplex"),
    PreviewRule(PreviewFeatures.FISH_AUDIO, "mllm", "openai", "Fish Audio Realtime",
                models=frozenset({"realtime-1-mini"}), url="wss://api.fish.audio/v1/realtime"),
    PreviewRule(PreviewFeatures.RIME_PRISM, "mllm", "rime", "Rime Prism"),
    PreviewRule(PreviewFeatures.SONIOX_OMNIO, "mllm", "soniox", "Soniox Omnio"),
    PreviewRule(PreviewFeatures.GRADIUM_SPEAKERS, "tts", "gradium", "Gradium Full-Duplex TTS", list_param="speakers"),
)


class PreviewMatch(NamedTuple):
    feature: str
    label: str


def _match(rule: PreviewRule, pipeline: Mapping[str, Any]) -> Optional[PreviewMatch]:
    stage = pipeline.get(rule.stage)
    if not isinstance(stage, Mapping) or stage.get("vendor") != rule.vendor:
        return None
    params = stage.get("params")
    params = params if isinstance(params, Mapping) else {}
    model = stage.get("model") or params.get("model")
    if rule.models is not None and not (isinstance(model, str) and model in rule.models):
        return None
    if rule.url is not None and stage.get("url") != rule.url:
        return None
    if rule.list_param is not None:
        value = params.get(rule.list_param)
        if not isinstance(value, (list, tuple)) or not value:
            return None
    return PreviewMatch(rule.feature, rule.label or str(model))


def preview_matches(pipeline: Any) -> List[PreviewMatch]:
    """Early access providers used by a resolved ``agent.pipeline``."""
    if not isinstance(pipeline, Mapping):
        return []
    return [match for match in (_match(rule, pipeline) for rule in PREVIEW_RULES) if match is not None]


def required_preview_features(pipeline: Any) -> List[str]:
    """Feature header values needed by a resolved ``agent.pipeline``, in header order."""
    return list(dict.fromkeys(match.feature for match in preview_matches(pipeline)))


def with_preview_header(body: Any, additional_headers: Optional[Mapping[str, Any]], *defaults: Any) -> Dict[str, Any]:
    """Return per-request headers for an ephemeral start, adding the features its body needs.

    ``defaults`` are the lower-priority header sources, lowest first. A value the
    caller supplied is kept and extended, so detected features can't be removed.
    """
    headers = dict(additional_headers or {})
    agent = body.get("agent") if isinstance(body, Mapping) else None
    features = required_preview_features(agent.get("pipeline") if isinstance(agent, Mapping) else None)
    if not features:
        return headers
    supplied = ""
    for source in (*defaults, headers):
        for name, value in (source or {}).items():
            if name.lower() == PREVIEW_FEATURE_HEADER and value is not None:
                supplied = str(value)
    extra = [item.strip() for item in supplied.split(",") if item.strip()]
    headers = {name: value for name, value in headers.items() if name.lower() != PREVIEW_FEATURE_HEADER}
    headers[PREVIEW_FEATURE_HEADER] = ",".join(dict.fromkeys([*features, *extra]))
    return headers
