from typing import Type, Union, get_args

import pytest

from agora_agent import (
    Agent,
    AgentClient,
    Area,
    DeepgramSTT,
    ElevenLabsSTT,
    FishAudioSTT,
    GenericTTS,
    GradiumTTS,
    MiniMaxCNTTS,
    MiniMaxTTS,
    MistralTTS,
    OpenAI,
    RtzrSTT,
    SmallestAISTT,
    SmallestAITTS,
    SonioxTTS,
    SpekoLLM,
    SpekoSTT,
    SpekoTTS,
    SpatiusAvatar,
    TencentSTT,
    XaiGrok,
    XaiSTT,
    XaiTTS,
)
from agora_agent.agentkit.regional_agent import CNLLM, CNSTT, CNTTS, GlobalLLM, GlobalSTT, GlobalTTS
from agora_agent.agentkit.vendors.catalog import CN_VENDOR_NAMESPACE, GLOBAL_VENDOR_NAMESPACE
from agora_agent.agentkit.vendors.namespaces import (
    CNLLMVendors,
    CNSTTVendors,
    CNTTSVendors,
    GlobalLLMVendors,
    GlobalSTTVendors,
    GlobalTTSVendors,
)
from agora_agent.agentkit.vendors.region import (
    CN_ASR_VENDORS,
    CN_AVATAR_VENDORS,
    CN_LLM_VENDORS,
    CN_TTS_VENDORS,
    GLOBAL_ASR_VENDORS,
    GLOBAL_AVATAR_VENDORS,
    GLOBAL_LLM_VENDORS,
    GLOBAL_TTS_VENDORS,
)
from agora_agent.cn import MiniMaxDuplexTTS, QwenSTT, StepFunSTT


def _client(area: Area) -> AgentClient:
    return AgentClient(area=area, app_id="0" * 32, app_certificate="1" * 32)


def test_agent_requires_client_at_construction() -> None:
    with pytest.raises(TypeError, match="client is required"):
        Agent()  # type: ignore[call-arg]


def test_cn_client_exposes_cn_vendor_catalog() -> None:
    client = _client(Area.CN)

    assert client.area_scope == "cn"
    assert Agent(client=client).__class__.__name__ == "CNAgent"


def test_global_client_exposes_global_vendor_catalog() -> None:
    client = _client(Area.US)

    assert client.area_scope == "global"
    assert Agent(client=client).__class__.__name__ == "GlobalAgent"


def test_regional_agent_builder_preserves_agent_kwargs() -> None:
    cn_agent = Agent(client=_client(Area.CN), turn_detection={"language": "zh-CN"})
    global_agent = Agent(client=_client(Area.US), turn_detection={"language": "en-US"})

    assert cn_agent.__class__.__name__ == "CNAgent"
    assert cn_agent.turn_detection == {"language": "zh-CN"}
    assert global_agent.__class__.__name__ == "GlobalAgent"
    assert global_agent.turn_detection == {"language": "en-US"}


def test_agent_constructor_auto_selects_area_aware_subclass() -> None:
    cn_agent = Agent(client=_client(Area.CN))
    global_agent = Agent(client=_client(Area.US))

    assert cn_agent.__class__.__name__ == "CNAgent"
    assert global_agent.__class__.__name__ == "GlobalAgent"


def test_default_asr_vendor_is_area_aware_when_with_stt_is_omitted() -> None:
    cn_properties = Agent(client=_client(Area.CN)).to_properties(
        channel="room",
        agent_uid="1",
        remote_uids=["100"],
        token="rtc-token",
        allow_missing_vendor_categories={"llm", "tts"},
    )
    global_properties = Agent(client=_client(Area.US)).to_properties(
        channel="room",
        agent_uid="1",
        remote_uids=["100"],
        token="rtc-token",
        allow_missing_vendor_categories={"llm", "tts"},
    )

    assert cn_properties.asr is not None
    assert cn_properties.asr.vendor == "fengming"
    assert global_properties.asr is not None
    assert global_properties.asr.vendor == "ares"


def test_cn_client_allows_global_only_vendor() -> None:
    client = _client(Area.CN)
    agent = Agent(client=client).with_stt(
        DeepgramSTT(api_key="dg-key", model="nova-2", language="en-US")
    )
    assert agent.__class__.__name__ == "CNAgent"
    assert agent.stt is not None
    assert agent.stt["vendor"] == "deepgram"


def test_global_client_allows_cn_only_vendor() -> None:
    client = _client(Area.US)
    tencent_stt = TencentSTT(
        key="sec", app_id="appid", secret="secret", engine_model_type="16k_zh", voice_id="voice"
    )
    agent = Agent(client=client).with_stt(tencent_stt)
    assert agent.__class__.__name__ == "GlobalAgent"
    assert agent.stt is not None
    assert agent.stt["vendor"] == "tencent"


def test_direct_import_vendors_work_with_bound_global_client() -> None:
    agent = (
        Agent(client=_client(Area.US))
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(MiniMaxTTS(model="speech_2_6_turbo", voice_id="English_captivating_female1"))
    )

    assert agent.__class__.__name__ == "GlobalAgent"


def test_direct_import_cn_vendors_work_with_bound_cn_client() -> None:
    agent = (
        Agent(client=_client(Area.CN))
        .with_stt(TencentSTT(key="sec", app_id="appid", secret="secret", engine_model_type="16k_zh", voice_id="voice"))
        .with_tts(MiniMaxCNTTS(key="mm-key", model="speech-01-turbo", voice_id="female-shaonv"))
    )

    assert agent.__class__.__name__ == "CNAgent"


def test_spatius_avatar_is_classified_as_cn_vendor() -> None:
    assert "spatius" in CN_AVATAR_VENDORS
    assert "spatius" not in GLOBAL_AVATAR_VENDORS

    agent = Agent(client=_client(Area.CN)).with_avatar(
        SpatiusAvatar(
            spatius_api_key="spatius-key",
            spatius_app_id="spatius-app",
            spatius_avatar_id="spatius-avatar",
            agora_uid="2",
        )
    )
    assert agent.__class__.__name__ == "CNAgent"


def test_generic_tts_is_classified_as_shared_vendor() -> None:
    assert "generic" in CN_TTS_VENDORS
    assert "generic" in GLOBAL_TTS_VENDORS

    cn_agent = Agent(client=_client(Area.CN)).with_tts(
        GenericTTS(
            url="https://tts.example.com/v1/audio",
            headers={"Authorization": "Bearer token"},
            model="tts-model",
            voice="voice-1",
        )
    )
    global_agent = Agent(client=_client(Area.US)).with_tts(
        GenericTTS(
            url="https://tts.example.com/v1/audio",
            headers={"Authorization": "Bearer token"},
            model="tts-model",
            voice="voice-1",
        )
    )

    assert cn_agent.__class__.__name__ == "CNAgent"
    assert global_agent.__class__.__name__ == "GlobalAgent"
    assert cn_agent.tts is not None and cn_agent.tts["vendor"] == "generic_http"
    assert global_agent.tts is not None and global_agent.tts["vendor"] == "generic_http"


def test_xai_asr_and_tts_are_classified_as_global_vendors() -> None:
    assert "xai" not in CN_ASR_VENDORS
    assert "xai" in GLOBAL_ASR_VENDORS
    assert "xai" not in CN_TTS_VENDORS
    assert "xai" in GLOBAL_TTS_VENDORS

    global_agent = (
        Agent(client=_client(Area.US))
        .with_stt(XaiSTT(api_key="xai-stt-key"))
        .with_tts(
            XaiTTS(
                api_key="xai-tts-key",
                language="en-US",
            )
        )
    )

    assert global_agent.__class__.__name__ == "GlobalAgent"
    assert global_agent.stt is not None and global_agent.stt["vendor"] == "xai"
    assert global_agent.tts is not None and global_agent.tts["vendor"] == "xai"


@pytest.mark.parametrize(
    ("vendor_name", "tts"),
    [
        ("gradium", GradiumTTS(api_key="gradium-key")),
        ("mistral", MistralTTS(api_key="mistral-key")),
    ],
)
def test_new_tts_are_classified_as_global_vendors(vendor_name: str, tts) -> None:
    assert vendor_name not in CN_TTS_VENDORS
    assert vendor_name in GLOBAL_TTS_VENDORS
    assert GLOBAL_VENDOR_NAMESPACE.tts[vendor_name] is type(tts)
    assert getattr(GlobalTTSVendors, vendor_name) is type(tts)

    global_agent = Agent(client=_client(Area.US)).with_tts(tts)

    assert global_agent.__class__.__name__ == "GlobalAgent"
    assert global_agent.tts is not None and global_agent.tts["vendor"] == vendor_name


def test_xai_grok_remains_mllm_vendor() -> None:
    agent = Agent(client=_client(Area.US)).with_mllm(XaiGrok(api_key="xai-key"))

    assert agent.__class__.__name__ == "GlobalAgent"
    assert agent.mllm is not None and agent.mllm["vendor"] == "xai"


@pytest.mark.parametrize("provider,vendor", [(ElevenLabsSTT, "elevenlabs"), (FishAudioSTT, "fishaudio")])
def test_global_asr_catalogs(provider: Type[Union[ElevenLabsSTT, FishAudioSTT]], vendor: str) -> None:
    assert GLOBAL_VENDOR_NAMESPACE.asr[vendor] is provider
    assert vendor not in CN_VENDOR_NAMESPACE.asr
    assert getattr(GlobalSTTVendors, vendor) is provider
    assert not hasattr(CNSTTVendors, vendor)
    assert provider in get_args(GlobalSTT)
    assert provider not in get_args(CNSTT)
    assert vendor in GLOBAL_ASR_VENDORS
    assert vendor not in CN_ASR_VENDORS


def test_qwen_is_a_cn_asr_provider() -> None:
    assert CN_VENDOR_NAMESPACE.asr["qwen"] is QwenSTT
    assert "qwen" not in GLOBAL_VENDOR_NAMESPACE.asr
    assert CNSTTVendors.qwen is QwenSTT
    assert not hasattr(GlobalSTTVendors, "qwen")
    assert QwenSTT in get_args(CNSTT)
    assert QwenSTT not in get_args(GlobalSTT)
    assert "qwen" in CN_ASR_VENDORS
    assert "qwen" not in GLOBAL_ASR_VENDORS


def test_rtzr_is_registered_as_a_global_stt_vendor() -> None:
    assert "rtzr" in GLOBAL_ASR_VENDORS
    assert "rtzr" not in CN_ASR_VENDORS
    assert GLOBAL_VENDOR_NAMESPACE.asr["rtzr"] is RtzrSTT
    assert GlobalSTTVendors.rtzr is RtzrSTT
    assert RtzrSTT in get_args(GlobalSTT)


def test_smallest_ai_is_registered_as_global_only() -> None:
    assert "smallestai" in GLOBAL_ASR_VENDORS
    assert "smallestai" in GLOBAL_TTS_VENDORS
    assert GLOBAL_VENDOR_NAMESPACE.asr["smallestai"] is SmallestAISTT
    assert GLOBAL_VENDOR_NAMESPACE.tts["smallestai"] is SmallestAITTS
    assert GlobalSTTVendors.smallestai is SmallestAISTT
    assert GlobalTTSVendors.smallestai is SmallestAITTS
    assert SmallestAISTT in get_args(GlobalSTT)
    assert SmallestAITTS in get_args(GlobalTTS)

    assert "smallestai" not in CN_ASR_VENDORS
    assert "smallestai" not in CN_TTS_VENDORS
    assert "smallestai" not in CN_VENDOR_NAMESPACE.asr
    assert "smallestai" not in CN_VENDOR_NAMESPACE.tts
    assert not hasattr(CNSTTVendors, "smallestai")
    assert not hasattr(CNTTSVendors, "smallestai")


def test_smallest_ai_configs_reach_global_request_properties() -> None:
    properties = (
        Agent(_client(Area.US))
        .with_stt(
            SmallestAISTT(
                api_key="stt-key",
                language="en-US",
                word_timestamps=True,
                sentence_timestamps=False,
                eou_timeout_ms=480,
            )
        )
        .with_tts(SmallestAITTS(api_key="tts-key", voice_id="emily"))
        .to_properties(
            channel="room",
            agent_uid="1",
            remote_uids=["2"],
            token="rtc-token",
            allow_missing_vendor_categories={"llm"},
        )
    )

    assert properties.asr is not None and properties.asr.vendor == "smallestai"
    assert properties.asr.params.word_timestamps == "true"
    assert properties.asr.params.sentence_timestamps == "false"
    assert properties.asr.params.eou_timeout_ms == 480
    assert properties.tts is not None and properties.tts.vendor == "smallestai"


def test_speko_providers_are_registered_as_global_only() -> None:
    assert GLOBAL_VENDOR_NAMESPACE.asr["speko"] is GlobalSTTVendors.speko is SpekoSTT
    assert GLOBAL_VENDOR_NAMESPACE.tts["speko"] is GlobalTTSVendors.speko is SpekoTTS
    assert GLOBAL_VENDOR_NAMESPACE.llm["speko"] is GlobalLLMVendors.speko is SpekoLLM
    assert "speko" in GLOBAL_ASR_VENDORS
    assert "speko" in GLOBAL_TTS_VENDORS
    assert "speko" in GLOBAL_LLM_VENDORS
    assert SpekoSTT in get_args(GlobalSTT)
    assert SpekoTTS in get_args(GlobalTTS)
    assert SpekoLLM in get_args(GlobalLLM)

    assert "speko" not in CN_ASR_VENDORS and "speko" not in CN_VENDOR_NAMESPACE.asr
    assert "speko" not in CN_TTS_VENDORS and "speko" not in CN_VENDOR_NAMESPACE.tts
    assert "speko" not in CN_LLM_VENDORS and "speko" not in CN_VENDOR_NAMESPACE.llm
    assert not hasattr(CNSTTVendors, "speko") and SpekoSTT not in get_args(CNSTT)
    assert not hasattr(CNTTSVendors, "speko") and SpekoTTS not in get_args(CNTTS)
    assert not hasattr(CNLLMVendors, "speko") and SpekoLLM not in get_args(CNLLM)


def test_speech_vendor_regional_catalogs_and_type_unions() -> None:
    assert CN_VENDOR_NAMESPACE.tts["minimax_duplex"] is CNTTSVendors.minimax_duplex is MiniMaxDuplexTTS
    assert CN_VENDOR_NAMESPACE.asr["stepfun"] is CNSTTVendors.stepfun is StepFunSTT
    assert GLOBAL_VENDOR_NAMESPACE.tts["soniox"] is GlobalTTSVendors.soniox is SonioxTTS
    assert "minimax_duplex" in CN_TTS_VENDORS
    assert "minimax_duplex" not in GLOBAL_TTS_VENDORS
    assert "minimax_duplex" not in GLOBAL_VENDOR_NAMESPACE.tts
    assert "stepfun" in CN_ASR_VENDORS
    assert MiniMaxDuplexTTS in get_args(CNTTS)
    assert MiniMaxDuplexTTS not in get_args(GlobalTTS)
    assert StepFunSTT in get_args(CNSTT)
    assert SonioxTTS in get_args(GlobalTTS)


def test_fish_audio_realtime_is_global_mllm_vendor() -> None:
    from agora_agent import FishAudioRealtime
    from agora_agent.agentkit.vendors.namespaces import GlobalMLLMVendors

    assert GLOBAL_VENDOR_NAMESPACE.mllm["fishaudio"] is FishAudioRealtime
    assert GlobalMLLMVendors.fishaudio is FishAudioRealtime
    agent = Agent(client=_client(Area.US)).with_mllm(FishAudioRealtime(api_key="fish-key", voice="v"))
    assert agent.__class__.__name__ == "GlobalAgent"
    assert agent.mllm is not None and agent.mllm["vendor"] == "openai"


def test_gemini_live_duplex_is_global_mllm_vendor() -> None:
    from typing import get_args

    from agora_agent import GeminiLiveDuplex
    from agora_agent.agentkit.regional_agent import GlobalMLLM

    assert GeminiLiveDuplex in get_args(GlobalMLLM)
    agent = Agent(client=_client(Area.US)).with_mllm(GeminiLiveDuplex(api_key="k"))
    assert agent.mllm is not None and agent.mllm["vendor"] == "gemini_duplex"


def test_soniox_omnio_is_global_mllm_vendor() -> None:
    from agora_agent import SonioxOmnio
    from agora_agent.agentkit.regional_agent import GlobalMLLM
    from agora_agent.agentkit.vendors.namespaces import GlobalMLLMVendors

    assert GLOBAL_VENDOR_NAMESPACE.mllm["soniox"] is SonioxOmnio
    assert GlobalMLLMVendors.soniox is SonioxOmnio
    assert SonioxOmnio in get_args(GlobalMLLM)
    agent = Agent(client=_client(Area.US)).with_mllm(SonioxOmnio(api_key="soniox-key"))
    assert agent.__class__.__name__ == "GlobalAgent"
    assert agent.mllm is not None and agent.mllm["vendor"] == "soniox"
