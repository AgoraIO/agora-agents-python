"""Preview endpoint routing helpers.

Preview providers are served by a partner host gated by an ``agora-feature``
header. Agent sessions use these helpers to create private generated clients
for preview traffic while the caller's ``Agora`` / ``AsyncAgora`` client stays
on its production endpoint.

Preview registrations are temporary. When a provider ships on the production
gateway, remove its registration and move its class into the corresponding
production vendor module, retaining historical imports as aliases.
"""

from __future__ import annotations

import typing

import httpx
from ...agent_management.client import AgentManagementClient, AsyncAgentManagementClient
from ...agents.client import AgentsClient, AsyncAgentsClient
from ...core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from ..vendors.mllm import GEMINI_PREVIEW_FEATURE, _is_fish_audio_preview_model, gemini_live_preview_feature
from ..vendors.stt import _is_gemini_asr_preview_model

#: Base URL that serves the preview providers.
PREVIEW_API_BASE_URL = "https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent"

#: Request header that opts a request into a preview provider family.
#:
#: This is the header the preview gateway routes on. A request that reaches the
#: gateway without it is not rejected — it is routed to the production
#: environment, where the preview providers do not exist.
PREVIEW_FEATURE_HEADER = "agora-feature"


class PreviewFeatures:
    """Preview provider families.

    Each value is one entry in the ``agora-feature`` header and gates a set of
    vendors on the preview endpoint.
    """

    #: Fish Audio Realtime speech-to-speech model.
    FISH_AUDIO = "fish-audio"
    #: Soniox Omnio speech-to-speech MLLM (any ``mllm.vendor: "soniox"``).
    SONIOX_OMNIO = "avatar-actions"
    #: Rime Prism speech-to-speech MLLM (any ``mllm.vendor: "rime"``).
    RIME_PRISM = "avatar-actions"
    #: Gradium two-voice TTS (``tts.vendor: "gradium"`` with ``tts.params.speakers``).
    #: The header value is provisional and needs confirming with Agora.
    GRADIUM_SPEAKERS = "avatar-actions"
    #: Gemini Live preview models. Chosen by model name from ``GEMINI_LIVE_MODEL_TABLE``.
    #: Also used by Gemini ASR preview models.
    GEMINI = GEMINI_PREVIEW_FEATURE
    #: Legacy Gemini gate retained for compatibility. ASR, Live, and TTS use production.
    GEMINI_LIVE = "gemini-live"
    LIVE_MODELS = "live-models"


PreviewFeature = str


def _pinned_headers(headers: typing.Any, feature_header: str) -> httpx.Headers:
    merged = httpx.Headers(headers)
    merged[PREVIEW_FEATURE_HEADER] = feature_header
    return merged


class _GatedSyncHttpxClient:
    """Pin the preview header after generated per-call header overrides."""

    def __init__(self, inner: httpx.Client, features: typing.Sequence[str]):
        self._inner = inner
        self._feature_header = ",".join(features)

    def request(self, *args: typing.Any, **kwargs: typing.Any) -> httpx.Response:
        kwargs["headers"] = _pinned_headers(kwargs.get("headers"), self._feature_header)
        return self._inner.request(*args, **kwargs)

    def stream(self, *args: typing.Any, **kwargs: typing.Any) -> typing.Any:
        kwargs["headers"] = _pinned_headers(kwargs.get("headers"), self._feature_header)
        return self._inner.stream(*args, **kwargs)


class _GatedAsyncHttpxClient:
    def __init__(self, inner: httpx.AsyncClient, features: typing.Sequence[str]):
        self._inner = inner
        self._feature_header = ",".join(features)

    async def request(self, *args: typing.Any, **kwargs: typing.Any) -> httpx.Response:
        kwargs["headers"] = _pinned_headers(kwargs.get("headers"), self._feature_header)
        return await self._inner.request(*args, **kwargs)

    def stream(self, *args: typing.Any, **kwargs: typing.Any) -> typing.Any:
        kwargs["headers"] = _pinned_headers(kwargs.get("headers"), self._feature_header)
        return self._inner.stream(*args, **kwargs)


def _preview_headers(
    features: typing.Sequence[str],
    headers: typing.Optional[typing.Dict[str, str]],
) -> typing.Dict[str, str]:
    """Merge the gate header over caller headers.

    The gate goes last on purpose: caller-supplied headers must not be able to
    drop or blank it. A preview request that loses the header is not rejected —
    it routes to the production environment, where the preview providers do not
    exist. Use ``features`` to change the value.
    """
    merged: typing.Dict[str, str] = {
        key: value for key, value in (headers or {}).items()
        if key.lower() != PREVIEW_FEATURE_HEADER
    }
    merged[PREVIEW_FEATURE_HEADER] = ",".join(features)
    return merged


def create_preview_session_clients(
    client: typing.Any,
    features: typing.Sequence[str],
) -> typing.Tuple[typing.Any, typing.Any]:
    """Create generated clients pinned to the preview host and feature gate."""
    source = client._client_wrapper
    kwargs = {
        "authorization": source._authorization,
        "username": source._username,
        "password": source._password,
        "headers": _preview_headers(features, source.get_custom_headers()),
        "base_url": PREVIEW_API_BASE_URL,
        "timeout": source.get_timeout(),
    }
    if isinstance(source, AsyncClientWrapper):
        kwargs["httpx_client"] = typing.cast(httpx.AsyncClient, _GatedAsyncHttpxClient(source.httpx_client.httpx_client, features))
        async_wrapper = AsyncClientWrapper(**kwargs)
        return (
            AsyncAgentsClient(client_wrapper=async_wrapper),
            AsyncAgentManagementClient(client_wrapper=async_wrapper),
        )
    if isinstance(source, SyncClientWrapper):
        kwargs["httpx_client"] = typing.cast(httpx.Client, _GatedSyncHttpxClient(source.httpx_client.httpx_client, features))
        sync_wrapper = SyncClientWrapper(**kwargs)
        return (
            AgentsClient(client_wrapper=sync_wrapper),
            AgentManagementClient(client_wrapper=sync_wrapper),
        )
    raise TypeError("Unsupported Agora client wrapper")


#: Vendors served only by the preview endpoint, keyed by category.
_PREVIEW_FEATURES_BY_CATEGORY: typing.Dict[str, typing.Dict[str, PreviewFeature]] = {
    "asr": {},
    "tts": {},
    "mllm": {},
}


def apply_preview_shape(properties: typing.MutableMapping[str, typing.Any]) -> None:
    """Deprecated no-op retained for preview helper import compatibility."""


def required_preview_features(properties: typing.Mapping[str, typing.Any]) -> typing.List[str]:
    """Return the preview features a start request needs.

    Derived from the request body rather than from the vendor classes, so
    hand-written configs are covered too.
    """
    features: typing.List[str] = []
    for category, vendors in _PREVIEW_FEATURES_BY_CATEGORY.items():
        config = properties.get(category)
        if not isinstance(config, dict):
            continue
        vendor = config.get("vendor")
        if not isinstance(vendor, str):
            continue
        feature = vendors.get(vendor)
        if feature is not None and feature not in features:
            features.append(feature)
    asr = properties.get("asr")
    if isinstance(asr, dict) and asr.get("vendor") == "gemini":
        params = asr.get("params")
        model = params.get("model") if isinstance(params, dict) else None
        if _is_gemini_asr_preview_model(model) and PreviewFeatures.GEMINI not in features:
            features.append(PreviewFeatures.GEMINI)
    mllm = properties.get("mllm")
    if isinstance(mllm, dict):
        vendor = mllm.get("vendor")
        params = mllm.get("params")
        model = params.get("model") if isinstance(params, dict) else None
        feature = None
        if vendor == "gemini":
            feature = gemini_live_preview_feature(model)
        elif (
            vendor == "openai"
            and mllm.get("url") == "wss://api.fish.audio/v1/realtime"
            and _is_fish_audio_preview_model(model)
        ):
            feature = PreviewFeatures.FISH_AUDIO
        elif vendor == "gemini_duplex":
            # Gemini Live Duplex models are served only by the preview endpoint.
            feature = PreviewFeatures.GEMINI
        elif vendor == "soniox":
            # Route every Soniox MLLM through the preview endpoint, whatever the
            # model, until Agora serves it in production.
            feature = PreviewFeatures.SONIOX_OMNIO
        elif vendor == "rime":
            # Rime Prism is served by the preview endpoint; only the MLLM vendor
            # matches (the Rime TTS vendor is a production provider).
            feature = PreviewFeatures.RIME_PRISM
        if feature is not None and feature not in features:
            features.append(feature)
    tts = properties.get("tts")
    if isinstance(tts, dict) and tts.get("vendor") == "gradium":
        # Two-voice Gradium is served only by the preview endpoint. Single-voice
        # Gradium (no speakers) stays on production.
        params = tts.get("params")
        speakers = params.get("speakers") if isinstance(params, dict) else None
        if isinstance(speakers, (list, tuple)) and speakers and PreviewFeatures.GRADIUM_SPEAKERS not in features:
            features.append(PreviewFeatures.GRADIUM_SPEAKERS)
    return features


__all__ = [
    "PREVIEW_API_BASE_URL",
    "PREVIEW_FEATURE_HEADER",
    "PreviewFeature",
    "PreviewFeatures",
    "apply_preview_shape",
    "create_preview_session_clients",
    "required_preview_features",
]
