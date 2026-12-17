from __future__ import annotations

from . import cn as cn_vendors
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


class GlobalSTTVendors:
    elevenlabs = ElevenLabsSTT
    fishaudio = FishAudioSTT
    speko = SpekoSTT
    ares = AresSTT
    deepgram = DeepgramSTT
    microsoft = MicrosoftSTT
    openai = OpenAISTT
    gemini = GeminiSTT
    google = GoogleSTT
    amazon = AmazonSTT
    assemblyai = AssemblyAISTT
    speechmatics = SpeechmaticsSTT
    sarvam = SarvamSTT
    rtzr = RtzrSTT
    smallestai = SmallestAISTT
    xai = XaiSTT


class CNSTTVendors:
    qwen = cn_vendors.QwenSTT
    stepfun = cn_vendors.StepFunSTT
    fengming = cn_vendors.FengmingSTT
    tencent = cn_vendors.TencentSTT
    microsoft = cn_vendors.MicrosoftSTT
    xfyun = cn_vendors.XfyunSTT
    xfyun_bigmodel = cn_vendors.XfyunBigModelSTT
    xfyun_dialect = cn_vendors.XfyunDialectSTT


class GlobalLLMVendors:
    openai = OpenAI
    azure = AzureOpenAI
    anthropic = Anthropic
    gemini = Gemini
    groq = Groq
    vertexai = VertexAILLM
    bedrock = AmazonBedrock
    dify = Dify
    custom = CustomLLM
    speko = SpekoLLM


class CNLLMVendors:
    aliyun = cn_vendors.AliyunLLM
    bytedance = cn_vendors.BytedanceLLM
    deepseek = cn_vendors.DeepSeekLLM
    tencent = cn_vendors.TencentLLM


class GlobalMLLMVendors:
    openai = OpenAIRealtime
    fishaudio = FishAudioRealtime
    soniox = SonioxOmnio
    rime = RimePrism
    openai_gpt_live = OpenAIGPTLive
    azure = AzureOpenAIRealtime
    gemini = GeminiLive
    gemini_duplex = GeminiLiveDuplex
    vertexai = VertexAI
    xai = XaiGrok


class CNMLLMVendors:
    qwen_omni = cn_vendors.QwenOmni


class GlobalTTSVendors:
    soniox = SonioxTTS
    speko = SpekoTTS
    gemini = GeminiTTS
    microsoft = MicrosoftTTS
    elevenlabs = ElevenLabsTTS
    minimax = MiniMaxTTS
    murf = MurfTTS
    cartesia = CartesiaTTS
    openai = OpenAITTS
    rime = RimeTTS
    fishaudio = FishAudioTTS
    google = GoogleTTS
    amazon = AmazonTTS
    sarvam = SarvamTTS
    smallestai = SmallestAITTS
    generic = GenericTTS
    xai = XaiTTS
    deepgram = DeepgramTTS
    gradium = GradiumTTS
    mistral = MistralTTS
    typecast = TypecastTTS


class CNTTSVendors:
    minimax_duplex = cn_vendors.MiniMaxDuplexTTS
    minimax = cn_vendors.MiniMaxTTS
    tencent = cn_vendors.TencentTTS
    bytedance = cn_vendors.BytedanceTTS
    microsoft = cn_vendors.MicrosoftTTS
    cosyvoice = cn_vendors.CosyVoiceTTS
    bytedance_duplex = cn_vendors.BytedanceDuplexTTS
    stepfun = cn_vendors.StepFunTTS
    generic = GenericTTS


class GlobalAvatarVendors:
    akool = AkoolAvatar
    liveavatar = LiveAvatarAvatar
    anam = AnamAvatar
    generic = GenericAvatar
    heygen = HeyGenAvatar


class CNAvatarVendors:
    sensetime = cn_vendors.SenseTimeAvatar
    spatius = cn_vendors.SpatiusAvatar


class GlobalVendors:
    stt: GlobalSTTVendors
    llm: GlobalLLMVendors
    mllm: GlobalMLLMVendors
    tts: GlobalTTSVendors
    avatar: GlobalAvatarVendors

    def __init__(self) -> None:
        self.stt = GlobalSTTVendors()
        self.llm = GlobalLLMVendors()
        self.mllm = GlobalMLLMVendors()
        self.tts = GlobalTTSVendors()
        self.avatar = GlobalAvatarVendors()


class CNVendors:
    stt: CNSTTVendors
    llm: CNLLMVendors
    mllm: CNMLLMVendors
    tts: CNTTSVendors
    avatar: CNAvatarVendors

    def __init__(self) -> None:
        self.stt = CNSTTVendors()
        self.llm = CNLLMVendors()
        self.mllm = CNMLLMVendors()
        self.tts = CNTTSVendors()
        self.avatar = CNAvatarVendors()
