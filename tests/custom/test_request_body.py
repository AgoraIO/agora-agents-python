"""
test_request_body.py — Integration-level tests for request body shape.

Covers:
  Scenario 1  — BYOK pipeline (full properties shape)
  Scenario 2  — Preset-backed pipeline (managed vendors, field-stripping)
  Scenario 3  — LLM config fields win over agent-level convenience fields
  Scenario 4  — VertexAILLM URL construction
  Scenario 5  — OpenAISTT params (5a model, 5b prompt, 5c language, 5d defaults)
  Scenario 6  — Mixed preset + BYOK (6a ASR preset + BYOK LLM/TTS, 6b TTS preset + BYOK LLM/ASR)
  Scenario 7  — Pipeline ID (7b shape with BYOK LLM, 7c empty properties)
  Scenario 8  — MLLM mode (8a start call, 8b/8c agent-level greeting wins/vendor wins)
  Scenario 9  — MLLM enable flag (advanced_features.enable_mllm, never mllm.enable)
  BYOK vendor coverage matrix (all STT, LLM, TTS vendors)
  Preset coverage matrix (all inferred presets)
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, Dict, List, Type, Union

import httpx
import pytest
from pydantic import ValidationError
from test_helpers import test_client

from agora_agent import (
    Agent,
    AgentClient,
    Agora,
    AmazonBedrock,
    AmazonSTT,
    AmazonTTS,
    Anthropic,
    Area,
    AresSTT,
    AssemblyAISTT,
    AzureOpenAI,
    AzureOpenAIRealtime,
    CartesiaTTS,
    CredentialMode,
    CustomLLM,
    DeepgramSTT,
    DeepgramTTS,
    Dify,
    ElevenLabsTTS,
    ElevenLabsSTT,
    FishAudioSTT,
    FillerWordsConfig,
    FillerWordsContent,
    FillerWordsContentGeneratedConfig,
    FillerWordsGeneratedLlmProvider,
    FillerWordsTrigger,
    FishAudioTTS,
    Gemini,
    GeminiLive,
    GeminiSTT,
    GoogleSTT,
    GoogleTTS,
    Groq,
    MicrosoftSTT,
    MicrosoftTTS,
    MiniMaxTTS,
    MurfTTS,
    OpenAI,
    OpenAIGPTLive,
    OpenAIRealtime,
    OpenAISTT,
    OpenAITTS,
    RimeTTS,
    SarvamSTT,
    SarvamTTS,
    SpekoLLM,
    SpekoSTT,
    SpekoTTS,
    SpeechmaticsSTT,
    VertexAI,
    VertexAILLM,
    XaiGrok,
)
from agora_agent.agentkit import AgentSession
from agora_agent.agentkit.debug import redact_secrets
from agora_agent.agentkit.preview import PREVIEW_API_BASE_URL, PREVIEW_FEATURE_HEADER
from agora_agent.agentkit.presets import resolve_session_presets
from agora_agent.agentkit.vendors import GeminiLiveDuplex, GeminiLiveModels
from agora_agent.agentkit.vendors.base import BaseMLLM
from agora_agent.agents.types.start_agents_request_properties_advanced_features import (
    StartAgentsRequestPropertiesAdvancedFeatures,
)
from agora_agent.cn import MiniMaxDuplexTTS, QwenOmni, QwenSTT, StepFunSTT
from agora_agent.types.speechmatics_asr_params import SpeechmaticsAsrParams

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

APP_ID = "0" * 32
APP_CERTIFICATE = "1" * 32


def dump(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(exclude_none=True)
    if hasattr(value, "dict"):
        return value.dict(exclude_none=True)
    return value


def dump_wire(value):
    if hasattr(value, "dict"):
        return value.dict(by_alias=True)
    return dump(value)


# ---------------------------------------------------------------------------
# Pattern 1: FakeAgentsClient — captures the full start() call
# ---------------------------------------------------------------------------


class StartResponse:
    agent_id = "agent-id"


class FakeAgentsClient:
    def __init__(self):
        self.calls = []

    def start(self, appid, **kwargs):
        self.calls.append({"appid": appid, **kwargs})
        return StartResponse()


class FakeAsyncAgentsClient:
    def __init__(self):
        self.calls = []

    async def start(self, appid, **kwargs):
        self.calls.append({"appid": appid, **kwargs})
        return StartResponse()


class FakeClient:
    app_id = "appid"
    app_certificate = None

    def __init__(self, agents):
        self.agents = agents


def start_session(agent, **session_kwargs):
    """Start agent session via FakeAgentsClient and return the captured call dict."""
    agents = FakeAgentsClient()
    client = FakeClient(agents)
    agent = agent._clone()  # noqa: SLF001
    agent._client = client  # noqa: SLF001
    agent.create_session(
        channel="channel",
        token="test-token",
        agent_uid="1",
        remote_uids=["100"],
        **session_kwargs,
    ).start()
    return agents.calls[0]


async def start_async_session(agent, **session_kwargs):
    """Start async agent session via FakeAsyncAgentsClient and return the captured call dict."""
    agents = FakeAsyncAgentsClient()
    client = FakeClient(agents)
    agent = agent._clone()  # noqa: SLF001
    agent._client = client  # noqa: SLF001
    await agent.create_async_session(
        channel="channel",
        token="test-token",
        agent_uid="1",
        remote_uids=["100"],
        **session_kwargs,
    ).start()
    return agents.calls[0]


def full_agent_with_tts(tts):
    return (
        Agent(test_client())
        .with_stt(DeepgramSTT(api_key="dg-key", model="nova-2", language="en"))
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o",
            )
        )
        .with_tts(tts)
    )


def invalid_google_tts_properties():
    return {
        "channel": "channel",
        "token": "test-token",
        "agent_rtc_uid": "1",
        "remote_rtc_uids": ["100"],
        "tts": {
            "vendor": "google",
            "params": {
                "credentials": "{}",
            },
        },
    }


# ---------------------------------------------------------------------------
# Pattern 2: _build_start_properties — properties-only shape
# ---------------------------------------------------------------------------


class _Agents:
    def start(
        self,
        app_id,
        name,
        properties,
        preset=None,
        pipeline_id=None,
        request_options=None,
    ):
        return SimpleNamespace(agent_id="agent-1")


class _Client:
    auth_mode = "basic"
    app_id = APP_ID
    app_certificate = APP_CERTIFICATE

    def __init__(self):
        self.agents = _Agents()
        self.agent_management = object()


def build_properties(agent, allow_missing=None):
    session = AgentSession(
        client=_Client(),
        agent=agent,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        name="test",
        channel="channel",
        agent_uid="1",
        remote_uids=["100"],
    )
    return session._build_start_properties(  # noqa: SLF001
        {"app_id": APP_ID, "app_certificate": APP_CERTIFICATE},
        skip_vendor_validation_categories=set(),
        allow_missing_vendor_categories=allow_missing or set(),
    )


def test_request_properties_validation_raises_without_preset_or_pipeline() -> None:
    with pytest.raises(Exception):
        AgentSession._request_properties_for_start(  # noqa: SLF001
            invalid_google_tts_properties(),
            resolved_preset=None,
            pipeline_id=None,
        )


def test_request_properties_validation_fallback_allows_preset_partial_config() -> None:
    properties = invalid_google_tts_properties()

    request_properties = AgentSession._request_properties_for_start(  # noqa: SLF001
        properties,
        resolved_preset="openai_tts_1",
        pipeline_id=None,
    )

    assert request_properties is properties


def test_request_properties_validation_fallback_is_limited_to_preset_category() -> None:
    with pytest.raises(Exception):
        AgentSession._request_properties_for_start(  # noqa: SLF001
            invalid_google_tts_properties(),
            resolved_preset="openai_gpt_4o_mini",
            pipeline_id=None,
        )


def test_request_properties_validation_fallback_allows_pipeline_partial_config() -> (
    None
):
    properties = invalid_google_tts_properties()

    request_properties = AgentSession._request_properties_for_start(  # noqa: SLF001
        properties,
        resolved_preset=None,
        pipeline_id="pipeline-id",
    )

    assert request_properties is properties


# ===========================================================================
# Scenario 1 — BYOK pipeline (full properties shape)
# ===========================================================================


def test_byok_pipeline_full_properties_shape() -> None:
    """OpenAI BYOK LLM + Deepgram BYOK STT + ElevenLabs TTS produces expected properties."""
    agent = (
        Agent(test_client())
        .with_stt(DeepgramSTT(api_key="dg-key", model="nova-2", language="en"))
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o",
            )
        )
        .with_tts(
            ElevenLabsTTS(
                key="el-key",
                model_id="eleven_flash_v2_5",
                voice_id="voice123",
                base_url="wss://api.elevenlabs.io/v1",
            )
        )
    )

    props = build_properties(agent)

    # RTC routing
    assert props["channel"] == "channel"
    assert props["agent_rtc_uid"] == "1"
    assert props["remote_rtc_uids"] == ["100"]

    # ASR
    asr = props["asr"]
    assert asr["vendor"] == "deepgram"
    assert asr["params"]["api_key"] == "dg-key"
    assert asr["params"]["model"] == "nova-2"
    assert asr["params"]["language"] == "en"

    # LLM
    llm = props["llm"]
    assert llm["api_key"] == "openai-key"
    assert llm["style"] == "openai"
    assert llm["params"]["model"] == "gpt-4o"

    # TTS
    tts = props["tts"]
    assert tts["vendor"] == "elevenlabs"
    assert tts["params"]["key"] == "el-key"
    assert tts["params"]["model_id"] == "eleven_flash_v2_5"
    assert tts["params"]["voice_id"] == "voice123"


def test_session_start_properties_preserves_turn_detection_asr_language() -> None:
    """session.start() must keep asr.language from turn_detection (matches agora-agents-ts)."""
    from agora_agent.agentkit.vendors.cn import TencentSTT

    agent = (
        Agent(test_client(), turn_detection={"language": "en-US"})
        .with_stt(
            TencentSTT(
                key="your-tencent-key",
                app_id="your-tencent-app-id",
                secret="your-tencent-secret",
                engine_model_type="16k_zh",
                voice_id="your-tencent-voice-id",
            )
        )
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o-mini",
            )
        )
        .with_tts(
            ElevenLabsTTS(
                key="el-key",
                model_id="eleven_flash_v2_5",
                voice_id="voice123",
                base_url="wss://api.elevenlabs.io/v1",
            )
        )
    )

    props = build_properties(agent)

    assert props["asr"] == {
        "vendor": "tencent",
        "language": "en-US",
        "params": {
            "key": "your-tencent-key",
            "app_id": "your-tencent-app-id",
            "secret": "your-tencent-secret",
            "engine_model_type": "16k_zh",
            "voice_id": "your-tencent-voice-id",
        },
    }
    assert props["turn_detection"] == {"language": "en-US"}


def test_session_start_properties_turn_detection_overrides_stt_top_level_language() -> (
    None
):
    agent = (
        Agent(test_client(), turn_detection={"language": "fr-FR"})
        .with_stt(SpeechmaticsSTT(api_key="stt-key", language="en"))
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o-mini",
            )
        )
        .with_tts(
            ElevenLabsTTS(
                key="el-key",
                model_id="eleven_flash_v2_5",
                voice_id="voice123",
                base_url="wss://api.elevenlabs.io/v1",
            )
        )
    )

    props = build_properties(agent)

    assert props["asr"]["language"] == "fr-FR"
    assert props["asr"]["params"]["language"] == "en"
    assert props["turn_detection"] == {"language": "fr-FR"}


# ===========================================================================
# Scenario 2 — Preset-backed pipeline (full start request, field stripping)
# ===========================================================================


def test_managed_llm_and_tts_produce_preset_and_strip_fields() -> None:
    """Managed OpenAI LLM + MiniMax TTS generate preset string and strip BYOK fields."""
    agent = (
        Agent(test_client())
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(
            MiniMaxTTS(model="speech_2_8_turbo", voice_id="English_captivating_female1")
        )
    )

    call = start_session(agent)
    assert "openai_gpt_4o_mini" in (call["preset"] or "")
    assert "minimax_speech_2_8_turbo" in (call["preset"] or "")

    properties = dump(call["properties"])
    # api_key and url stripped for managed LLM
    assert "api_key" not in properties.get("llm", {})
    # vendor retained for TTS
    assert properties["tts"]["vendor"] == "minimax"
    # BYOK key stripped for managed TTS
    assert "key" not in properties["tts"].get("params", {})


# ===========================================================================
# Scenario 3 — LLM config wins over agent-level fields
# ===========================================================================


def test_llm_config_greeting_wins_over_agent_level_greeting() -> None:
    """When OpenAI vendor sets greeting_message it overrides agent.with_greeting()."""
    agent = (
        Agent(test_client())
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o",
                greeting_message="vendor greeting",
            )
        )
        .with_greeting("agent greeting")
    )

    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["greeting_message"] == "vendor greeting"


# ===========================================================================
# Scenario 4 — VertexAILLM URL construction
# ===========================================================================


def test_vertex_ai_llm_constructs_correct_url_and_params() -> None:
    """VertexAILLM auto-constructs the aiplatform URL; project_id/location are URL-encoded, not in params."""
    agent = Agent(test_client()).with_llm(
        VertexAILLM(
            api_key="vertex-token",
            model="gemini-2.0-flash",
            project_id="my-project",
            location="us-central1",
        )
    )

    props = build_properties(agent, allow_missing={"asr", "tts"})
    llm = props["llm"]

    expected_url_fragment = "us-central1-aiplatform.googleapis.com"
    assert expected_url_fragment in llm["url"]
    assert "my-project" in llm["url"]
    assert llm["style"] == "gemini"
    assert llm["params"]["model"] == "gemini-2.0-flash"
    assert "project_id" not in llm["params"]
    assert "location" not in llm["params"]


# ===========================================================================
# Scenario 5 — OpenAISTT params
# ===========================================================================


def test_openai_stt_5a_model_param_is_sent() -> None:
    """5a: OpenAISTT model appears inside input_audio_transcription.model."""
    agent = Agent(test_client()).with_stt(
        OpenAISTT(
            api_key="oai-key",
            model="gpt-4o-mini-transcribe",
            prompt="transcribe clearly",
            language="en",
        )
    )

    props = build_properties(agent, allow_missing={"llm", "tts"})
    transcription = props["asr"]["params"]["input_audio_transcription"]
    assert transcription["model"] == "gpt-4o-mini-transcribe"


def test_openai_stt_5b_prompt_param_is_sent() -> None:
    """5b: OpenAISTT prompt appears inside input_audio_transcription.prompt."""
    agent = Agent(test_client()).with_stt(
        OpenAISTT(
            api_key="oai-key",
            model="gpt-4o-mini-transcribe",
            prompt="use proper nouns",
            language="en",
        )
    )

    props = build_properties(agent, allow_missing={"llm", "tts"})
    transcription = props["asr"]["params"]["input_audio_transcription"]
    assert transcription["prompt"] == "use proper nouns"


def test_openai_stt_5c_language_param_is_sent() -> None:
    """5c: OpenAISTT language appears inside input_audio_transcription.language."""
    agent = Agent(test_client()).with_stt(
        OpenAISTT(
            api_key="oai-key",
            model="gpt-4o-mini-transcribe",
            prompt="some prompt",
            language="fr",
        )
    )

    props = build_properties(agent, allow_missing={"llm", "tts"})
    transcription = props["asr"]["params"]["input_audio_transcription"]
    assert transcription["language"] == "fr"


def test_openai_stt_5d_api_key_is_top_level_in_params() -> None:
    """5d: OpenAISTT api_key is a top-level key inside asr.params (not inside input_audio_transcription)."""
    agent = Agent(test_client()).with_stt(
        OpenAISTT(
            api_key="oai-key",
            model="gpt-4o-mini-transcribe",
            prompt="some prompt",
            language="en",
        )
    )

    props = build_properties(agent, allow_missing={"llm", "tts"})
    asr_params = props["asr"]["params"]
    assert asr_params["api_key"] == "oai-key"
    assert "api_key" not in asr_params.get("input_audio_transcription", {})


# ===========================================================================
# Scenario 6 — Mixed preset + BYOK
# ===========================================================================


def test_6a_asr_preset_with_byok_llm_and_tts() -> None:
    """6a: Managed Deepgram ASR preset + BYOK LLM + BYOK TTS."""
    agent = (
        Agent(test_client())
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o",
            )
        )
        .with_tts(
            ElevenLabsTTS(
                key="el-key",
                model_id="eleven_flash_v2_5",
                voice_id="voice123",
                base_url="wss://api.elevenlabs.io/v1",
            )
        )
    )

    call = start_session(agent)
    preset = call.get("preset") or ""
    assert "deepgram_nova_3" in preset
    # No LLM or TTS preset inferred
    assert "openai_gpt" not in preset
    assert "openai_tts" not in preset

    properties = dump(call["properties"])
    assert properties["llm"]["api_key"] == "openai-key"
    assert properties["tts"]["vendor"] == "elevenlabs"


def test_6b_tts_preset_with_byok_llm_and_asr() -> None:
    """6b: Managed OpenAITTS preset + BYOK LLM + BYOK Deepgram ASR."""
    agent = (
        Agent(test_client())
        .with_stt(DeepgramSTT(api_key="dg-key", model="nova-2", language="en-US"))
        .with_llm(
            OpenAI(
                api_key="openai-key",
                base_url="https://api.openai.com/v1/chat/completions",
                model="gpt-4o",
            )
        )
        .with_tts(OpenAITTS(voice="alloy"))
    )

    call = start_session(agent)
    preset = call.get("preset") or ""
    assert "openai_tts_1" in preset
    assert "deepgram_nova_2" not in preset  # BYOK key present — no ASR preset inferred

    properties = dump(call["properties"])
    # BYOK ASR: key and model both retained (nothing stripped for BYOK path)
    assert properties["asr"]["params"]["api_key"] == "dg-key"
    assert properties["asr"]["params"]["model"] == "nova-2"
    # BYOK LLM key retained
    assert properties["llm"]["api_key"] == "openai-key"
    # TTS api_key stripped (managed)
    assert "api_key" not in properties["tts"].get("params", {})


# ===========================================================================
# Scenario 7 — Pipeline ID
# ===========================================================================


def test_7b_pipeline_id_with_byok_llm_override() -> None:
    """7b: pipeline_id present, single LLM override, ASR/TTS absent from properties."""
    agent = Agent(test_client(), pipeline_id="studio-pipeline").with_llm(
        OpenAI(
            api_key="openai-key",
            base_url="https://api.openai.com/v1/chat/completions",
            model="gpt-4o",
        )
    )

    call = start_session(agent)
    assert call["pipeline_id"] == "studio-pipeline"
    properties = dump(call["properties"])
    assert properties["llm"]["api_key"] == "openai-key"
    assert "asr" not in properties
    assert "tts" not in properties


def test_7c_pipeline_id_empty_properties_no_vendors() -> None:
    """7c: pipeline_id alone — no vendor keys in properties."""
    agent = Agent(test_client(), pipeline_id="studio-pipeline")

    call = start_session(agent)
    assert call["pipeline_id"] == "studio-pipeline"
    properties = dump(call["properties"])
    assert "asr" not in properties
    assert "llm" not in properties
    assert "tts" not in properties


def test_7d_pipeline_id_with_byok_tts_only() -> None:
    """7d: pipeline_id present, TTS-only BYOK override — ASR and LLM absent from properties."""
    agent = Agent(test_client(), pipeline_id="studio-pipeline").with_tts(
        ElevenLabsTTS(
            key="el-key",
            model_id="eleven_flash_v2_5",
            voice_id="some-voice",
            base_url="wss://api.elevenlabs.io/v1",
        )
    )

    call = start_session(agent)
    assert call["pipeline_id"] == "studio-pipeline"
    properties = dump(call["properties"])
    assert "asr" not in properties
    assert "llm" not in properties
    assert properties["tts"]["vendor"] == "elevenlabs"
    assert properties["tts"]["params"]["key"] == "el-key"


def test_7e_pipeline_id_with_byok_asr_and_tts() -> None:
    """7e: pipeline_id present, ASR+TTS BYOK overrides — LLM absent from properties."""
    agent = (
        Agent(test_client(), pipeline_id="studio-pipeline")
        .with_stt(DeepgramSTT(api_key="dg-key", language="en"))
        .with_tts(
            ElevenLabsTTS(
                key="el-key",
                model_id="eleven_flash_v2_5",
                voice_id="some-voice",
                base_url="wss://api.elevenlabs.io/v1",
            )
        )
    )

    call = start_session(agent)
    assert call["pipeline_id"] == "studio-pipeline"
    properties = dump(call["properties"])
    assert "llm" not in properties
    assert properties["asr"]["vendor"] == "deepgram"
    assert properties["tts"]["vendor"] == "elevenlabs"


# ===========================================================================
# Scenario 8 — MLLM mode
# ===========================================================================


def test_8a_mllm_start_call_has_correct_top_level_vendor() -> None:
    """8a: OpenAIRealtime MLLM session – start call contains mllm with vendor=openai."""
    agent = Agent(test_client()).with_mllm(
        OpenAIRealtime(
            api_key="realtime-key", model="gpt-4o-realtime-preview", voice="coral"
        )
    )

    call = start_session(agent)
    properties = dump(call["properties"])
    assert "mllm" in properties
    mllm = properties["mllm"]
    assert mllm["vendor"] == "openai"
    assert mllm["api_key"] == "realtime-key"
    assert mllm["params"]["model"] == "gpt-4o-realtime-preview"
    assert mllm["params"]["voice"] == "coral"


def test_8b_agent_greeting_fills_mllm_when_vendor_omits_it() -> None:
    """8b: agent.with_greeting() fills mllm.greeting_message when vendor does not set it."""
    agent = (
        Agent(test_client())
        .with_mllm(OpenAIRealtime(api_key="realtime-key"))
        .with_greeting("hello from agent")
    )

    props = build_properties(agent)
    assert props["mllm"]["greeting_message"] == "hello from agent"


def test_8c_vendor_greeting_wins_over_agent_level_greeting_in_mllm() -> None:
    """8c: Vendor-level greeting_message wins over agent.with_greeting() in MLLM mode."""
    agent = (
        Agent(test_client())
        .with_mllm(
            OpenAIRealtime(
                api_key="realtime-key",
                greeting_message="vendor greeting",
            )
        )
        .with_greeting("agent greeting")
    )

    props = build_properties(agent)
    assert props["mllm"]["greeting_message"] == "vendor greeting"


# ===========================================================================
# BYOK Vendor Coverage Matrix — STT vendors
# ===========================================================================


def test_byok_deepgram_stt_params() -> None:
    agent = Agent(test_client()).with_stt(
        DeepgramSTT(api_key="dg-key", model="nova-2", language="en")
    )
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "deepgram"
    assert props["asr"]["params"]["api_key"] == "dg-key"
    assert props["asr"]["params"]["model"] == "nova-2"
    assert props["asr"]["params"]["language"] == "en"


def test_byok_microsoft_stt_params() -> None:
    agent = Agent(test_client()).with_stt(
        MicrosoftSTT(key="ms-key", region="eastus", language="en-US")
    )
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "microsoft"
    assert props["asr"]["params"]["key"] == "ms-key"
    assert props["asr"]["params"]["region"] == "eastus"
    assert props["asr"]["params"]["language"] == "en-US"


def test_byok_google_stt_params() -> None:
    agent = Agent(test_client()).with_stt(
        GoogleSTT(
            project_id="my-project",
            location="global",
            adc_credentials_string="{}",
            language="en-US",
            model="long",
        )
    )
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "google"
    p = props["asr"]["params"]
    assert p["project_id"] == "my-project"
    assert p["location"] == "global"
    assert p["language"] == "en-US"
    assert p["model"] == "long"


def test_byok_amazon_stt_params() -> None:
    agent = Agent(test_client()).with_stt(
        AmazonSTT(
            access_key="ak", secret_key="sk", region="us-east-1", language="en-US"
        )
    )
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "amazon"
    p = props["asr"]["params"]
    assert p["access_key_id"] == "ak"
    assert p["secret_access_key"] == "sk"
    assert p["region"] == "us-east-1"
    assert p["language_code"] == "en-US"


def test_byok_assemblyai_stt_params() -> None:
    agent = Agent(test_client()).with_stt(AssemblyAISTT(api_key="assembly-key", language="en-US"))
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "assemblyai"
    assert props["asr"]["params"]["api_key"] == "assembly-key"
    assert props["asr"]["params"]["language"] == "en-US"


def test_byok_ares_stt_no_params() -> None:
    agent = Agent(test_client()).with_stt(AresSTT())
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "ares"
    assert "params" not in props["asr"]


def test_byok_speechmatics_stt_params() -> None:
    with pytest.warns(DeprecationWarning, match="use key instead"):
        agent = Agent(test_client()).with_stt(SpeechmaticsSTT(api_key="sm-key", language="en"))
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "speechmatics"
    assert props["asr"]["params"]["key"] == "sm-key"
    assert "api_key" not in props["asr"]["params"]
    assert props["asr"]["params"]["language"] == "en"


def test_byok_speechmatics_stt_key_takes_precedence() -> None:
    assert SpeechmaticsSTT(key="new-key", language="en").to_config()["params"]["key"] == "new-key"

    with pytest.warns(DeprecationWarning, match="use key instead"):
        config = SpeechmaticsSTT(key="new-key", api_key="legacy-key", language="en").to_config()
    assert config["params"]["key"] == "new-key"
    assert "api_key" not in config["params"]


def test_generated_speechmatics_params_normalizes_deprecated_api_key() -> None:
    params = SpeechmaticsAsrParams(api_key="legacy-key", language="en")
    assert dump(params) == {"key": "legacy-key", "language": "en"}


def test_generated_speechmatics_params_requires_a_key() -> None:
    with pytest.raises(ValueError, match="requires key"):
        SpeechmaticsAsrParams(language="en")


def test_byok_sarvam_stt_params() -> None:
    agent = Agent(test_client()).with_stt(SarvamSTT(api_key="sarvam-key", language="en-IN"))
    props = build_properties(agent, allow_missing={"llm", "tts"})
    assert props["asr"]["vendor"] == "sarvam"
    assert props["asr"]["params"]["api_key"] == "sarvam-key"
    assert props["asr"]["params"]["language"] == "en-IN"


# ---------------------------------------------------------------------------
# BYOK Vendor Coverage Matrix — LLM vendors
# ---------------------------------------------------------------------------


def test_byok_openai_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        OpenAI(
            api_key="openai-key",
            base_url="https://api.openai.com/v1/chat/completions",
            model="gpt-4o",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "openai-key"
    assert props["llm"]["style"] == "openai"
    assert props["llm"]["params"]["model"] == "gpt-4o"


def test_byok_azure_openai_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        AzureOpenAI(
            api_key="azure-key",
            endpoint="https://example.openai.azure.com",
            deployment_name="my-deployment",
            model="gpt-4o",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "azure-key"
    assert props["llm"]["style"] == "openai"
    assert props["llm"]["params"]["model"] == "gpt-4o"


def test_byok_anthropic_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        Anthropic(
            api_key="anthropic-key",
            model="claude-3-5-sonnet-20241022",
            url="https://api.anthropic.com/v1/messages",
            headers={"anthropic-version": "2023-06-01"},
            max_tokens=1024,
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "anthropic-key"
    assert props["llm"]["style"] == "anthropic"
    assert props["llm"]["headers"]["anthropic-version"] == "2023-06-01"
    assert props["llm"]["params"]["max_tokens"] == 1024


def test_byok_gemini_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        Gemini(
            api_key="gemini-key",
            model="gemini-2.0-flash",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert "api_key" not in props["llm"]
    assert props["llm"]["url"] == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:streamGenerateContent?alt=sse&key=gemini-key"
    assert props["llm"]["style"] == "gemini"
    assert props["llm"]["params"]["model"] == "gemini-2.0-flash"


def test_byok_groq_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        Groq(
            api_key="groq-key",
            model="llama-3.3-70b-versatile",
            base_url="https://api.groq.com/openai/v1/chat/completions",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "groq-key"
    assert props["llm"]["style"] == "openai"
    assert props["llm"]["params"]["model"] == "llama-3.3-70b-versatile"


def test_byok_custom_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        CustomLLM(
            api_key="custom-key",
            model="my-model",
            base_url="https://llm.example.com/chat",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "custom-key"
    assert props["llm"]["vendor"] == "custom"
    assert props["llm"]["style"] == "openai"


def test_byok_amazon_bedrock_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        AmazonBedrock(
            access_key="aws-access",
            secret_key="aws-secret",
            region="us-east-1",
            model="anthropic.claude-3-5-sonnet-20241022-v2:0",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["style"] == "bedrock"
    assert props["llm"]["access_key"] == "aws-access"
    assert "us-east-1" in props["llm"]["url"]


def test_byok_dify_llm_params() -> None:
    agent = Agent(test_client()).with_llm(
        Dify(
            api_key="dify-key",
            url="https://api.dify.ai/v1/chat-messages",
            model="default",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "tts"})
    assert props["llm"]["api_key"] == "dify-key"
    assert props["llm"]["style"] == "dify"
    assert props["llm"]["params"]["model"] == "default"


# ---------------------------------------------------------------------------
# BYOK Vendor Coverage Matrix — TTS vendors
# ---------------------------------------------------------------------------


def test_byok_elevenlabs_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        ElevenLabsTTS(
            key="el-key",
            model_id="eleven_flash_v2_5",
            voice_id="voice",
            base_url="wss://api.elevenlabs.io/v1",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "elevenlabs"
    assert props["tts"]["params"]["key"] == "el-key"
    assert props["tts"]["params"]["model_id"] == "eleven_flash_v2_5"
    assert props["tts"]["params"]["voice_id"] == "voice"


def test_byok_microsoft_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        MicrosoftTTS(key="ms-key", region="eastus", voice_name="en-US-JennyNeural")
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "microsoft"
    assert props["tts"]["params"]["key"] == "ms-key"
    assert props["tts"]["params"]["region"] == "eastus"
    assert props["tts"]["params"]["voice_name"] == "en-US-JennyNeural"


def test_byok_openai_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        OpenAITTS(
            api_key="oai-tts-key",
            voice="alloy",
            model="tts-1-hd",
            base_url="https://api.openai.com/v1",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "openai"
    assert props["tts"]["params"]["api_key"] == "oai-tts-key"
    assert props["tts"]["params"]["model"] == "tts-1-hd"
    assert props["tts"]["params"]["voice"] == "alloy"


def test_byok_cartesia_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        CartesiaTTS(
            api_key="cartesia-key",
            voice_id="voice",
            model_id="sonic-2",
            sample_rate=24000,
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "cartesia"
    p = props["tts"]["params"]
    assert p["api_key"] == "cartesia-key"
    assert p["voice"] == {"mode": "id", "id": "voice"}


def test_byok_google_tts_params() -> None:
    config = GoogleTTS(
        key="{}",
        voice_name="en-US-JennyNeural",
        language_code="en-US",
        sample_rate_hertz=24000,
    ).to_config()
    assert config["vendor"] == "google"
    p = config["params"]
    assert p["credentials"] == "{}"
    assert p["VoiceSelectionParams"]["name"] == "en-US-JennyNeural"
    assert p["VoiceSelectionParams"]["language_code"] == "en-US"


def test_byok_amazon_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        AmazonTTS(
            access_key="access",
            secret_key="secret",
            region="us-east-1",
            voice_id="Joanna",
            engine="neural",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "amazon"
    p = props["tts"]["params"]
    assert p["aws_access_key_id"] == "access"
    assert p["aws_secret_access_key"] == "secret"
    assert p["voice"] == "Joanna"


def test_byok_deepgram_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        DeepgramTTS(
            api_key="dg-tts-key",
            model="aura-2-thalia-en",
            base_url="wss://api.deepgram.com/v1/speak",
            sample_rate=24000,
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "deepgram"
    assert props["tts"]["params"]["api_key"] == "dg-tts-key"
    assert props["tts"]["params"]["model"] == "aura-2-thalia-en"


def test_byok_rime_tts_params() -> None:
    config = RimeTTS(key="rime-key", speaker="speaker", model_id="mist").to_config()
    assert config["vendor"] == "rime"
    assert config["params"]["api_key"] == "rime-key"
    assert config["params"]["speaker"] == "speaker"
    assert config["params"]["modelId"] == "mist"


def test_byok_fishaudio_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        FishAudioTTS(key="fish-key", reference_id="ref", backend="speech-1.5")
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "fishaudio"
    assert props["tts"]["params"]["api_key"] == "fish-key"
    assert props["tts"]["params"]["reference_id"] == "ref"


def test_byok_minimax_byok_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        MiniMaxTTS(
            key="mm-key",
            group_id="group",
            model="speech-02-turbo",
            voice_id="voice",
            url="wss://api-uw.minimax.io/ws/v1/t2a_v2",
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "minimax"
    assert props["tts"]["params"]["key"] == "mm-key"


def test_byok_sarvam_tts_params() -> None:
    agent = Agent(test_client()).with_tts(
        SarvamTTS(
            key="sarvam-key",
            speaker="anushka",
            target_language_code="en-IN",
            speech_sample_rate=24000,
        )
    )
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "sarvam"
    assert props["tts"]["params"]["api_subscription_key"] == "sarvam-key"
    assert props["tts"]["params"]["speaker"] == "anushka"


def test_byok_murf_tts_params() -> None:
    agent = Agent(test_client()).with_tts(MurfTTS(key="murf-key", voice_id="Ariana"))
    props = build_properties(agent, allow_missing={"asr", "llm"})
    assert props["tts"]["vendor"] == "murf"
    assert props["tts"]["params"]["api_key"] == "murf-key"
    assert props["tts"]["params"]["voiceId"] == "Ariana"


def test_start_session_google_tts_preserves_wire_aliases() -> None:
    agent = full_agent_with_tts(
        GoogleTTS(
            key="{}",
            voice_name="en-US-JennyNeural",
            language_code="en-US",
            sample_rate_hertz=24000,
        )
    )

    call = start_session(agent)
    properties = dump_wire(call["properties"])
    params = properties["tts"]["params"]

    assert params["VoiceSelectionParams"]["name"] == "en-US-JennyNeural"
    assert params["VoiceSelectionParams"]["language_code"] == "en-US"
    assert params["AudioConfig"]["sample_rate_hertz"] == 24000
    assert "voice_selection_params" not in params
    assert "audio_config" not in params


def test_start_session_rime_tts_preserves_wire_aliases() -> None:
    agent = full_agent_with_tts(
        RimeTTS(key="rime-key", speaker="speaker", model_id="mist")
    )

    call = start_session(agent)
    properties = dump_wire(call["properties"])
    params = properties["tts"]["params"]

    assert params["modelId"] == "mist"
    assert "model_id" not in params


@pytest.mark.parametrize(
    "tts,expected",
    [
        (
            CartesiaTTS(
                credential_mode=CredentialMode.MANAGED, voice_id="voice", model_id="sonic-2", sample_rate=24000
            ),
            {
                "vendor": "cartesia",
                "credential_mode": "managed",
                "params": {
                    "voice": {"mode": "id", "id": "voice"},
                    "model_id": "sonic-2",
                    "output_format": {"container": "raw", "sample_rate": 24000},
                },
            },
        ),
        (
            FishAudioTTS(credential_mode=CredentialMode.MANAGED, reference_id="ref", backend="speech-1.5"),
            {
                "vendor": "fishaudio",
                "credential_mode": "managed",
                "params": {"reference_id": "ref", "backend": "speech-1.5"},
            },
        ),
    ],
)
def test_start_session_cartesia_fishaudio_managed_credentials(tts, expected) -> None:
    properties = dump_wire(start_session(full_agent_with_tts(tts))["properties"])
    assert properties["tts"] == expected


def test_start_session_rime_tts_managed_credentials() -> None:
    agent = full_agent_with_tts(
        RimeTTS(
            credential_mode=CredentialMode.MANAGED,
            base_url="wss://users.rime.ai/ws",
            model_id="mist",
        )
    )

    call = start_session(agent)
    properties = dump_wire(call["properties"])

    assert properties["tts"]["credential_mode"] == "managed"
    assert properties["tts"]["params"] == {
        "modelId": "mist",
        "base_url": "wss://users.rime.ai/ws",
    }


def test_start_session_murf_tts_preserves_wire_aliases() -> None:
    agent = full_agent_with_tts(MurfTTS(key="murf-key", voice_id="Ariana"))

    call = start_session(agent)
    properties = dump_wire(call["properties"])
    params = properties["tts"]["params"]

    assert params["voiceId"] == "Ariana"
    assert "voice_id" not in params


@pytest.mark.asyncio
async def test_async_start_session_google_tts_preserves_wire_aliases() -> None:
    agent = full_agent_with_tts(
        GoogleTTS(
            key="{}",
            voice_name="en-US-JennyNeural",
            language_code="en-US",
            sample_rate_hertz=24000,
        )
    )

    call = await start_async_session(agent)
    properties = dump_wire(call["properties"])
    params = properties["tts"]["params"]

    assert params["VoiceSelectionParams"]["name"] == "en-US-JennyNeural"
    assert params["VoiceSelectionParams"]["language_code"] == "en-US"
    assert params["AudioConfig"]["sample_rate_hertz"] == 24000
    assert "voice_selection_params" not in params
    assert "audio_config" not in params


def test_start_session_managed_minimax_tts_keeps_partial_preset_config() -> None:
    agent = (
        Agent(test_client())
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(
            MiniMaxTTS(model="speech_2_8_turbo", voice_id="English_captivating_female1")
        )
    )

    call = start_session(agent)
    properties = dump_wire(call["properties"])

    assert "minimax_speech_2_8_turbo" in (call["preset"] or "")
    assert properties["tts"]["vendor"] == "minimax"
    assert properties["tts"]["params"] == {
        "voice_setting": {"voice_id": "English_captivating_female1"},
    }


# ---------------------------------------------------------------------------
# BYOK Vendor Coverage Matrix — MLLM vendors
# ---------------------------------------------------------------------------


def test_byok_openai_realtime_mllm_params() -> None:
    agent = Agent(test_client()).with_mllm(
        OpenAIRealtime(
            api_key="realtime-key", model="gpt-4o-realtime-preview", voice="coral"
        )
    )
    props = build_properties(agent)
    assert props["mllm"]["vendor"] == "openai"
    assert props["mllm"]["api_key"] == "realtime-key"
    assert props["mllm"]["url"] == "wss://api.openai.com/v1/realtime"
    assert props["mllm"]["params"]["model"] == "gpt-4o-realtime-preview"
    assert props["mllm"]["params"]["voice"] == "coral"


def test_byok_azure_openai_realtime_mllm_params() -> None:
    agent = Agent(test_client()).with_mllm(
        AzureOpenAIRealtime(
            url="AZURE_URL",
            api_key="APIKEY",
            messages=[
                {"role": "user", "content": "can you please count to 3 after greeting。"}
            ],
            params={
                "instructions": "You are a Conversational AI Agent, developed by Agora.",
                "model": "gpt-realtime-2",
                "voice": "alloy",
            },
            output_modalities=["audio"],
            max_history=20,
            greeting_message="Hey There Sir",
            turn_detection={"mode": "server_vad"},
        )
    )

    props = build_properties(agent)

    assert props["advanced_features"] == {"enable_mllm": True}
    assert props["mllm"] == {
        "url": "AZURE_URL",
        "api_key": "APIKEY",
        "messages": [
            {"role": "user", "content": "can you please count to 3 after greeting。"}
        ],
        "params": {
            "instructions": "You are a Conversational AI Agent, developed by Agora.",
            "model": "gpt-realtime-2",
            "voice": "alloy",
        },
        "output_modalities": ["audio"],
        "max_history": 20,
        "greeting_message": "Hey There Sir",
        "vendor": "azure",
        "turn_detection": {"mode": "server_vad"},
    }


def test_azure_openai_realtime_rejects_input_modalities() -> None:
    with pytest.raises(ValidationError):
        AzureOpenAIRealtime(
            url="AZURE_URL",
            api_key="APIKEY",
            input_modalities=["audio"],
            turn_detection={"mode": "server_vad"},
        )


def test_azure_mllm_requires_turn_detection_and_qwen_mllm_requires_url() -> None:
    with pytest.raises(ValidationError):
        AzureOpenAIRealtime(url="AZURE_URL", api_key="APIKEY")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        QwenOmni(  # type: ignore[call-arg]
            api_key="APIKEY",
            turn_detection={"mode": "server_vad"},
        )


def test_byok_qwen_omni_mllm_allows_omitting_turn_detection() -> None:
    agent = Agent(test_client(area=Area.CN)).with_mllm(
        QwenOmni(
            api_key="xxxxxxxx",
            url="wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
            model="qwen3.5-omni-plus-realtime",
        )
    )

    props = build_properties(agent)

    assert props["advanced_features"] == {"enable_mllm": True}
    assert props["mllm"] == {
        "vendor": "qwen_omni",
        "url": "wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
        "api_key": "xxxxxxxx",
        "params": {"model": "qwen3.5-omni-plus-realtime"},
    }


def test_byok_qwen_omni_mllm_serializes_optional_turn_detection() -> None:
    agent = Agent(test_client(area=Area.CN)).with_mllm(
        QwenOmni(
            api_key="APIKEY",
            url="QWEN_URL",
            turn_detection={"mode": "server_vad"},
        )
    )

    props = build_properties(agent)

    assert props["mllm"]["vendor"] == "qwen_omni"
    assert props["mllm"]["url"] == "QWEN_URL"
    assert props["mllm"]["turn_detection"] == {"mode": "server_vad"}


def test_byok_gemini_live_mllm_params() -> None:
    agent = Agent(test_client()).with_mllm(
        GeminiLive(api_key="gemini-key", model="gemini-live-2.5-flash")
    )
    props = build_properties(agent)
    assert props["mllm"]["vendor"] == "gemini"
    assert props["mllm"]["api_key"] == "gemini-key"
    assert props["mllm"]["url"] == ""
    assert props["mllm"]["params"]["model"] == "gemini-live-2.5-flash"


def test_byok_vertex_ai_mllm_params() -> None:
    agent = Agent(test_client()).with_mllm(
        VertexAI(
            project_id="my-project",
            location="us-central1",
            adc_credentials_string="{}",
            model="gemini-live-2.5-flash",
        )
    )
    props = build_properties(agent)
    assert props["mllm"]["vendor"] == "vertexai"
    assert props["mllm"]["url"] == ""
    assert props["mllm"]["params"]["model"] == "gemini-live-2.5-flash"
    assert props["mllm"]["params"]["project_id"] == "my-project"
    assert props["mllm"]["params"]["location"] == "us-central1"
    assert props["mllm"]["params"]["adc_credentials_string"] == "{}"


def test_byok_xai_grok_mllm_params() -> None:
    agent = Agent(test_client()).with_mllm(XaiGrok(api_key="xai-key"))
    props = build_properties(agent)
    assert props["mllm"]["vendor"] == "xai"
    assert props["mllm"]["api_key"] == "xai-key"


# ===========================================================================
# Preset Coverage Matrix
# ===========================================================================


def test_preset_deepgram_nova_2_inferred() -> None:
    tts = MiniMaxTTS(model="speech_2_8_turbo", voice_id="voice")
    preset, properties = resolve_session_presets(
        None,
        {
            "asr": DeepgramSTT(model="nova-2", language="en").to_config(),
            "tts": tts.to_config(),
        },
    )
    assert preset is not None and "deepgram_nova_2" in preset


def test_preset_deepgram_nova_3_inferred() -> None:
    tts = MiniMaxTTS(model="speech_2_8_turbo", voice_id="voice")
    preset, properties = resolve_session_presets(
        None,
        {
            "asr": DeepgramSTT(model="nova-3", language="en").to_config(),
            "tts": tts.to_config(),
        },
    )
    assert preset is not None and "deepgram_nova_3" in preset


def test_preset_openai_gpt_4o_mini_inferred() -> None:
    tts = MiniMaxTTS(model="speech_2_8_turbo", voice_id="voice")
    preset, properties = resolve_session_presets(
        None, {"llm": OpenAI(model="gpt-4o-mini").to_config(), "tts": tts.to_config()}
    )
    assert preset is not None and "openai_gpt_4o_mini" in preset


def test_preset_openai_tts_1_inferred() -> None:
    preset, properties = resolve_session_presets(
        None, {"tts": OpenAITTS(voice="alloy").to_config()}
    )
    assert preset == "openai_tts_1"
    assert properties["tts"]["vendor"] == "openai"


def test_preset_minimax_speech_2_8_turbo_inferred() -> None:
    preset, properties = resolve_session_presets(
        None,
        {"tts": MiniMaxTTS(model="speech_2_8_turbo", voice_id="voice").to_config()},
    )
    assert preset == "minimax_speech_2_8_turbo"


def test_preset_minimax_speech_2_6_turbo_inferred() -> None:
    preset, properties = resolve_session_presets(
        None,
        {"tts": MiniMaxTTS(model="speech-2.6-turbo", voice_id="voice").to_config()},
    )
    assert preset == "minimax_speech_2_6_turbo"


def test_explicit_minimax_preset_strips_internal_hint() -> None:
    """Explicit MiniMax TTS preset must not leak _minimax_preset_model to the wire."""
    # When the caller supplies the preset explicitly, inference is skipped but the
    # internal _minimax_preset_model hint set by MiniMaxTTS.to_config() must still
    # be removed before the POST body is sent.
    tts_config = MiniMaxTTS(model="speech_2_8_turbo", voice_id="voice").to_config()
    assert "_minimax_preset_model" in tts_config  # confirm the hint is set pre-strip

    _, properties = resolve_session_presets(
        "minimax_speech_2_8_turbo", {"tts": tts_config}
    )
    assert "_minimax_preset_model" not in properties["tts"]


def test_gpt_live_keeps_mcp_on_mllm_and_main_parameters_outside_vendor_params():
    requests = []

    def record(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})

    client = Agora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        httpx_client=httpx.Client(transport=httpx.MockTransport(record)),
    )
    servers = [{"name": "lookup", "endpoint": "https://tools.example/mcp", "transport": "streamable_http"}]
    silence = {"timeout_ms": 15000, "action": "think", "content": "Offer assistance"}
    agent = (Agent(client)
        .with_mllm(OpenAIGPTLive(api_key="test", prompt="Be brief", tool_enabled=True, mcp_servers=servers))
        .with_turn_detection({"language": "en-US"})
        .with_tools()
        .with_parameters({"silence_config": silence}))
    with pytest.warns(UserWarning, match="ignores agent-level turn_detection"):
        agent.create_session(channel="test", agent_uid="1", remote_uids=["2"], token="token").start()
    request = requests[0]
    assert "agora-feature" not in request.headers
    assert str(request.url).startswith("https://api-us-west-1.agora.io/")
    props = json.loads(request.content)["properties"]
    assert props["mllm"]["mcp_servers"] == servers
    assert "llm" not in props
    assert props["advanced_features"] == {"enable_tools": True, "enable_mllm": True}
    assert props["parameters"]["silence_config"] == silence
    assert props["mllm"]["params"]["prompt"] == "Be brief"
    assert "alpha_selector" not in props["mllm"]["params"]
    assert "enable" not in props["mllm"]
    assert "turn_detection" not in props
    assert "mcp_servers" not in props["mllm"]["params"]
    assert "silence_config" not in props["mllm"]["params"]


def test_generated_filler_words_context_limits_reach_request_properties() -> None:
    filler_words = FillerWordsConfig(
        enable=True,
        trigger=FillerWordsTrigger(mode="fixed_time"),
        content=FillerWordsContent(
            mode="generated",
            generated_config=FillerWordsContentGeneratedConfig(
                llm_provider=FillerWordsGeneratedLlmProvider(
                    url="https://example.com/chat/completions",
                    api_key="key",
                    model="gpt-4o-mini",
                ),
                prompt="Generate a brief acknowledgement.",
                fallback_strategy="static",
                context_message_limit=6,
                history_character_limit=1200,
            ),
        ),
    )

    properties = Agent(test_client()).with_filler_words(filler_words).to_properties(
        channel="room",
        agent_uid="1",
        remote_uids=["2"],
        token="rtc-token",
        allow_missing_vendor_categories={"asr", "llm", "tts"},
    )

    assert properties.filler_words is not None
    content = properties.filler_words.content
    assert content is not None
    generated = content.generated_config
    assert generated is not None
    assert generated.context_message_limit == 6
    assert generated.history_character_limit == 1200

@pytest.mark.parametrize(
    "provider,vendor,area",
    [(ElevenLabsSTT, "elevenlabs", Area.US), (FishAudioSTT, "fishaudio", Area.US), (QwenSTT, "qwen", Area.CN)],
)
def test_asr_start_request_preserves_additional_params(
    provider: Type[Union[ElevenLabsSTT, FishAudioSTT, QwenSTT]], vendor: str, area: Area,
) -> None:
    requests = []

    def record(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})

    client = AgentClient(
        area=area, app_id="0" * 32, app_certificate="1" * 32,
        httpx_client=httpx.Client(transport=httpx.MockTransport(record)),
    )
    additional = {"api_key": "ignored", "enabled": False, "keywords": []}
    stt = provider(api_key="asr-key", additional_params=additional)
    agent = (
        Agent(client, turn_detection={"language": "zh-CN"}).with_stt(stt)
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(ElevenLabsTTS(
            key="tts-key", voice_id="voice", model_id="eleven_flash_v2_5", base_url="wss://api.elevenlabs.io/v1",
        ))
    )
    props = agent.to_properties(
        channel="room", token="rtc-token", agent_uid="1", remote_uids=["100"],
    )
    expected = {
        "vendor": vendor, "language": "zh-CN",
        "params": {"api_key": "asr-key", "enabled": False, "keywords": []},
    }
    assert props.model_dump(exclude_none=True)["asr"] == expected
    agent.create_session(channel="room", token="rtc-token", agent_uid="1", remote_uids=["100"]).start()
    assert len(requests) == 1
    assert json.loads(requests[0].content)["properties"]["asr"] == expected
    assert additional["api_key"] == "ignored"


def test_speko_pipeline_sends_generated_join_payload() -> None:
    requests: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})

    with httpx.Client(transport=httpx.MockTransport(record)) as httpx_client:
        client = AgentClient(
            area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=httpx_client,
        )
        agent = (
            Agent(client, turn_detection={"language": "fr-FR"})
            .with_stt(SpekoSTT(api_key="asr-key", additional_params={"api_key": "ignored", "flag": False}))
            .with_llm(SpekoLLM(api_key="llm-key"))
            .with_tts(
                SpekoTTS(
                    api_key="tts-key",
                    sample_rate=24000,
                    skip_patterns=[1],
                    additional_params={"api_key": "ignored", "sample_rate": 8000},
                )
            )
        )
        agent.create_session(channel="room", token="rtc-token", agent_uid="1", remote_uids=["100"]).start()

    assert len(requests) == 1
    assert requests[0].method == "POST"
    assert requests[0].url.path.endswith("/join")
    props = json.loads(requests[0].content)["properties"]
    assert props["asr"] == {
        "vendor": "speko",
        "language": "fr-FR",
        "params": {"api_key": "asr-key", "flag": False},
    }
    assert props["tts"] == {
        "vendor": "speko",
        "params": {"api_key": "tts-key", "sample_rate": 24000},
        "skip_patterns": [1],
    }
    assert props["llm"] == {
        "vendor": "custom",
        "style": "openai",
        "url": "https://router.speko.dev/v1/chat/completions",
        "api_key": "llm-key",
        "input_modalities": ["text"],
        "params": {"model": "auto", "reasoning_effort": "none"},
    }


def test_cn_agent_preserves_duplex_and_stepfun_in_generated_properties() -> None:
    client = AgentClient(area=Area.CN, app_id="0" * 32, app_certificate="1" * 32)
    tts = MiniMaxDuplexTTS(key="k", model="speech-2.8-turbo", voice_id="v", subtitle_enable=False)
    props = (
        Agent(client=client, turn_detection={"language": "zh-CN"})
        .with_stt(StepFunSTT(api_key="step-key"))
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(tts)
        .to_properties(channel="room", token="token", agent_uid="1", remote_uids=["100"])
        .model_dump(exclude_none=True)
    )
    assert props["tts"] == tts.to_config()
    assert props["asr"] == {"vendor": "stepfun", "params": {"api_key": "step-key"}, "language": "zh-CN"}
    assert "minimax_speech_2_8_turbo" not in props.get("preset", [])


# ---------------------------------------------------------------------------
# Scenario 9 — MLLM enable flag
#
# MLLM is enabled through ``advanced_features.enable_mllm``, never ``mllm.enable``.
# Live A/B tests showed that when ``mllm.enable`` is in the join body (alone or
# together with ``advanced_features.enable_mllm``) RTM ``message.metrics`` never
# arrive. Audio and transcripts are unaffected, so the SDK must never send it.
# ---------------------------------------------------------------------------

MLLM_API_KEY = "test-mllm-api-key"


class _MllmRecorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


class _RawEnableMLLM(BaseMLLM):
    """A custom vendor whose raw config still carries the old ``enable`` flag."""

    def to_config(self) -> Dict[str, Any]:
        return {"enable": True, "vendor": "openai", "api_key": MLLM_API_KEY, "params": {"model": "gpt-realtime"}}


def _mllm_start(agent_factory, area: Area = Area.US, debug: bool = False) -> httpx.Request:
    recorder = _MllmRecorder()
    client = Agora(
        area=area, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=httpx.Client(transport=recorder)
    )
    agent_factory(Agent(client=client)).create_session(
        name="enable-fix", channel="enable-fix-channel", agent_uid="1", remote_uids=["100"], debug=debug
    ).start()
    assert len(recorder.requests) == 1
    return recorder.requests[0]


def _mllm_properties(request: httpx.Request) -> Dict[str, Any]:
    return json.loads(request.content)["properties"]


MLLM_ENABLE_VENDORS = {
    "gemini-ga": lambda: GeminiLive(api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_38),
    "gemini-ga-extended-thinking": lambda: GeminiLive(
        api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_38_EXTENDED_THINKING, thinking_level="low"
    ),
    "gemini-preview-4-live": lambda: GeminiLive(api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_4),
    "gemini-preview-4-live-thinking": lambda: GeminiLive(
        api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_4, thinking_level="high"
    ),
    "gemini-preview-live-1": lambda: GeminiLive(
        api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_1, thinking_level="low"
    ),
    "gemini-live-duplex": lambda: GeminiLiveDuplex(api_key=MLLM_API_KEY),
    "gemini-preview-4-live-translate": lambda: GeminiLive(
        api_key=MLLM_API_KEY, model=GeminiLiveModels.LIVE_4_TRANSLATE, translate_to="es"
    ),
    "openai-realtime": lambda: OpenAIRealtime(api_key=MLLM_API_KEY),
    "openai-gpt-live": lambda: OpenAIGPTLive(api_key=MLLM_API_KEY),
    "azure-openai-realtime": lambda: AzureOpenAIRealtime(
        url="wss://azure.example/realtime", api_key=MLLM_API_KEY, turn_detection={"mode": "server_vad"}
    ),
    "xai-grok": lambda: XaiGrok(api_key=MLLM_API_KEY),
    "vertex-ai": lambda: VertexAI(
        model="gemini-live", project_id="project", location="us-central1", adc_credentials_string="{}"
    ),
    "raw-config-with-enable": lambda: _RawEnableMLLM(),
}


@pytest.mark.parametrize("vendor", sorted(MLLM_ENABLE_VENDORS))
def test_every_mllm_vendor_sends_enable_mllm_and_never_mllm_enable(vendor: str) -> None:
    properties = _mllm_properties(_mllm_start(lambda agent: agent.with_mllm(MLLM_ENABLE_VENDORS[vendor]())))

    assert properties["advanced_features"] == {"enable_mllm": True}
    assert "enable" not in properties["mllm"]
    for absent in ("asr", "llm", "tts"):
        assert absent not in properties


def test_cn_mllm_vendor_sends_enable_mllm_and_never_mllm_enable() -> None:
    properties = _mllm_properties(
        _mllm_start(lambda agent: agent.with_mllm(QwenOmni(api_key=MLLM_API_KEY, url="wss://qwen.example/realtime")), Area.CN)
    )

    assert properties["advanced_features"] == {"enable_mllm": True}
    assert "enable" not in properties["mllm"]


def test_raw_mllm_enable_is_dropped_from_builder_and_session_paths() -> None:
    agent = Agent(client=Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE)).with_mllm(_RawEnableMLLM())
    properties = agent.to_properties(channel="c", agent_uid="1", remote_uids=["100"], token="rtc-token")

    assert properties.mllm is not None and properties.mllm.enable is None
    assert properties.advanced_features is not None and properties.advanced_features.enable_mllm is True


@pytest.mark.parametrize(
    "features",
    [
        {"enable_rtm": True},
        {"enable_rtm": True, "enable_mllm": False},
        StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True),
        StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True, enable_mllm=False),
    ],
    ids=["dict", "dict-with-false", "model", "model-with-false"],
)
def test_enable_mllm_merges_with_caller_advanced_features(features: Any) -> None:
    properties = _mllm_properties(
        _mllm_start(lambda agent: agent.with_advanced_features(features).with_mllm(OpenAIRealtime(api_key=MLLM_API_KEY)))
    )

    assert properties["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert properties["parameters"]["data_channel"] == "rtm"
    assert "enable" not in properties["mllm"]


def test_enable_mllm_merges_regardless_of_builder_order() -> None:
    properties = _mllm_properties(
        _mllm_start(
            lambda agent: agent.with_mllm(GeminiLive(api_key=MLLM_API_KEY))
            .with_advanced_features({"enable_rtm": True})
            .with_tools()
        )
    )

    assert properties["advanced_features"] == {"enable_rtm": True, "enable_tools": True, "enable_mllm": True}


def test_builder_keeps_the_caller_advanced_features_unchanged() -> None:
    agent = Agent(client=Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE))
    features = StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True)
    agent = agent.with_advanced_features(features).with_mllm(OpenAIRealtime(api_key=MLLM_API_KEY))

    assert agent.advanced_features == StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True)
    assert agent.mllm is not None and "enable" not in agent.mllm


def _mllm_cascading(agent: Agent) -> Agent:
    return (
        agent.with_stt(GeminiSTT(api_key=MLLM_API_KEY, model="gemini-3.7-transcribe-live", language="en-US"))
        .with_llm(Gemini(api_key=MLLM_API_KEY, model="gemini-2.0-flash"))
        .with_tts(GoogleTTS(key=MLLM_API_KEY, voice_name="en-US-Chirp3-HD-Charon", language_code="en-US"))
    )


def test_mllm_cascading_path_never_gets_enable_mllm() -> None:
    properties = _mllm_properties(_mllm_start(_mllm_cascading))

    assert "advanced_features" not in properties
    assert "mllm" not in properties
    for present in ("asr", "llm", "tts"):
        assert present in properties


@pytest.mark.parametrize(
    "features",
    [
        {"enable_rtm": True, "enable_mllm": True},
        StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True, enable_mllm=True),
    ],
    ids=["dict", "model"],
)
def test_mllm_cascading_path_keeps_caller_flags_and_drops_enable_mllm(features: Any) -> None:
    properties = _mllm_properties(_mllm_start(lambda agent: _mllm_cascading(agent.with_advanced_features(features))))

    assert properties["advanced_features"] == {"enable_rtm": True}
    assert "mllm" not in properties


def test_mllm_cascading_path_omits_advanced_features_left_empty() -> None:
    properties = _mllm_properties(_mllm_start(lambda agent: _mllm_cascading(agent.with_advanced_features({"enable_mllm": True}))))

    assert "advanced_features" not in properties


@pytest.mark.parametrize(
    "model",
    [
        GeminiLiveModels.LIVE_4,
        GeminiLiveModels.LIVE_4_TRANSLATE,
        GeminiLiveModels.LIVE_1,
    ],
)
def test_preview_models_route_to_preview_with_the_ga_body_apart_from_model(model: str) -> None:
    def factory(model_name: str):
        return lambda agent: agent.with_advanced_features({"enable_rtm": True}).with_mllm(
            GeminiLive(api_key=MLLM_API_KEY, model=model_name)
        )

    ga = _mllm_start(factory(GeminiLiveModels.LIVE_38))
    preview = _mllm_start(factory(model))

    assert str(preview.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert preview.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    assert PREVIEW_FEATURE_HEADER not in ga.headers
    assert not str(ga.url).startswith(f"{PREVIEW_API_BASE_URL}/")

    ga_body = json.loads(ga.content)
    preview_body = json.loads(preview.content)
    assert preview_body["properties"]["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert "enable" not in preview_body["properties"]["mllm"]
    assert preview_body["properties"]["mllm"]["params"]["model"] == model
    preview_body["properties"]["mllm"]["params"]["model"] = GeminiLiveModels.LIVE_38
    for body in (ga_body, preview_body):
        body["properties"].pop("token")
    assert preview_body == ga_body


def _mllm_debug_body(output: str) -> Dict[str, Any]:
    prefix = "[Agora Debug] Request body: "
    lines = [line for line in output.splitlines() if line.startswith(prefix)]
    assert len(lines) == 1, output
    return json.loads(lines[0][len(prefix) :])


@pytest.mark.parametrize("vendor", ["gemini-ga", "gemini-preview-4-live", "openai-realtime", "raw-config-with-enable"])
def test_debug_output_equals_the_wire_body(vendor: str, capsys: pytest.CaptureFixture[str]) -> None:
    request = _mllm_start(
        lambda agent: agent.with_advanced_features({"enable_rtm": True}).with_mllm(MLLM_ENABLE_VENDORS[vendor]()),
        debug=True,
    )
    printed = _mllm_debug_body(capsys.readouterr().out)

    assert printed == redact_secrets(json.loads(request.content))
    assert printed["properties"]["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert "enable" not in printed["properties"]["mllm"]
