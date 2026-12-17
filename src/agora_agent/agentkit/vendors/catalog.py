from __future__ import annotations

import typing

from . import cn as cn_vendors
from . import region
from .avatar import AkoolAvatar, AnamAvatar, GenericAvatar, HeyGenAvatar, LiveAvatarAvatar
from .llm import (
    AmazonBedrock,
    Anthropic,
    AzureOpenAI,
    CustomLLM,
    Dify,
    Gemini,
    Groq,
    OpenAI,
    SpekoLLM,
    VertexAILLM,
)
from .mllm import (
    AzureOpenAIRealtime,
    FishAudioRealtime,
    GeminiLive,
    GeminiLiveDuplex,
    OpenAIGPTLive,
    OpenAIRealtime,
    SonioxOmnio,
    RimePrism,
    VertexAI,
    XaiGrok,
)
from .stt import (
    ElevenLabsSTT,
    FishAudioSTT,
    AmazonSTT,
    AresSTT,
    AssemblyAISTT,
    DeepgramSTT,
    GeminiSTT,
    GoogleSTT,
    MicrosoftSTT,
    OpenAISTT,
    RtzrSTT,
    SarvamSTT,
    SmallestAISTT,
    SpekoSTT,
    SpeechmaticsSTT,
    XaiSTT,
)
from .tts import (
    AmazonTTS,
    CartesiaTTS,
    DeepgramTTS,
    ElevenLabsTTS,
    FishAudioTTS,
    GeminiTTS,
    GoogleTTS,
    GradiumTTS,
    MicrosoftTTS,
    MiniMaxTTS,
    MistralTTS,
    MurfTTS,
    OpenAITTS,
    GenericTTS,
    RimeTTS,
    SarvamTTS,
    SonioxTTS,
    SmallestAITTS,
    SpekoTTS,
    TypecastTTS,
    XaiTTS,
)


class VendorNamespace:
    def __init__(
        self,
        *,
        asr: typing.Mapping[str, typing.Any],
        llm: typing.Mapping[str, typing.Any],
        mllm: typing.Mapping[str, typing.Any],
        tts: typing.Mapping[str, typing.Any],
        avatar: typing.Mapping[str, typing.Any],
    ) -> None:
        self.asr = dict(asr)
        self.llm = dict(llm)
        self.mllm = dict(mllm)
        self.tts = dict(tts)
        self.avatar = dict(avatar)


GLOBAL_VENDOR_NAMESPACE = VendorNamespace(
    asr={
        "elevenlabs": ElevenLabsSTT,
        "fishaudio": FishAudioSTT,
        "speko": SpekoSTT,
        "ares": AresSTT,
        "deepgram": DeepgramSTT,
        "microsoft": MicrosoftSTT,
        "openai": OpenAISTT,
        "gemini": GeminiSTT,
        "google": GoogleSTT,
        "amazon": AmazonSTT,
        "assemblyai": AssemblyAISTT,
        "speechmatics": SpeechmaticsSTT,
        "sarvam": SarvamSTT,
        "rtzr": RtzrSTT,
        "smallestai": SmallestAISTT,
        "xai": XaiSTT,
    },
    llm={
        "openai": OpenAI,
        "azure": AzureOpenAI,
        "anthropic": Anthropic,
        "gemini": Gemini,
        "groq": Groq,
        "vertexai": VertexAILLM,
        "bedrock": AmazonBedrock,
        "dify": Dify,
        "custom": CustomLLM,
        "speko": SpekoLLM,
    },
    mllm={
        "openai": OpenAIRealtime,
        "fishaudio": FishAudioRealtime,
        "soniox": SonioxOmnio,
        "rime": RimePrism,
        "openai_gpt_live": OpenAIGPTLive,
        "azure": AzureOpenAIRealtime,
        "gemini": GeminiLive,
        "gemini_duplex": GeminiLiveDuplex,
        "vertexai": VertexAI,
        "xai": XaiGrok,
    },
    tts={
        "soniox": SonioxTTS,
        "speko": SpekoTTS,
        "gemini": GeminiTTS,
        "microsoft": MicrosoftTTS,
        "elevenlabs": ElevenLabsTTS,
        "minimax": MiniMaxTTS,
        "murf": MurfTTS,
        "cartesia": CartesiaTTS,
        "openai": OpenAITTS,
        "rime": RimeTTS,
        "fishaudio": FishAudioTTS,
        "google": GoogleTTS,
        "amazon": AmazonTTS,
        "sarvam": SarvamTTS,
        "smallestai": SmallestAITTS,
        "generic": GenericTTS,
        "xai": XaiTTS,
        "deepgram": DeepgramTTS,
        "gradium": GradiumTTS,
        "mistral": MistralTTS,
        "typecast": TypecastTTS,
    },
    avatar={
        "akool": AkoolAvatar,
        "liveavatar": LiveAvatarAvatar,
        "anam": AnamAvatar,
        "generic": GenericAvatar,
        "heygen": HeyGenAvatar,
    },
)

CN_VENDOR_NAMESPACE = VendorNamespace(
    asr={
        "qwen": cn_vendors.QwenSTT,
        "fengming": cn_vendors.FengmingSTT,
        "stepfun": cn_vendors.StepFunSTT,
        "tencent": cn_vendors.TencentSTT,
        "microsoft": cn_vendors.MicrosoftSTT,
        "xfyun": cn_vendors.XfyunSTT,
        "xfyun_bigmodel": cn_vendors.XfyunBigModelSTT,
        "xfyun_dialect": cn_vendors.XfyunDialectSTT,
    },
    llm={
        "aliyun": cn_vendors.AliyunLLM,
        "bytedance": cn_vendors.BytedanceLLM,
        "deepseek": cn_vendors.DeepSeekLLM,
        "tencent": cn_vendors.TencentLLM,
    },
    mllm={
        "qwen_omni": cn_vendors.QwenOmni,
    },
    tts={
        "minimax": cn_vendors.MiniMaxTTS,
        "minimax_duplex": cn_vendors.MiniMaxDuplexTTS,
        "tencent": cn_vendors.TencentTTS,
        "bytedance": cn_vendors.BytedanceTTS,
        "microsoft": cn_vendors.MicrosoftTTS,
        "cosyvoice": cn_vendors.CosyVoiceTTS,
        "bytedance_duplex": cn_vendors.BytedanceDuplexTTS,
        "stepfun": cn_vendors.StepFunTTS,
        "generic": GenericTTS,
    },
    avatar={
        "sensetime": cn_vendors.SenseTimeAvatar,
        "spatius": cn_vendors.SpatiusAvatar,
    },
)


class RegionVendorCatalog:
    cn = CN_VENDOR_NAMESPACE
    global_ = GLOBAL_VENDOR_NAMESPACE

    def __init__(self, scope: region.AreaScope) -> None:
        self._scope = scope

    @property
    def active(self) -> VendorNamespace:
        return CN_VENDOR_NAMESPACE if self._scope == "cn" else GLOBAL_VENDOR_NAMESPACE
