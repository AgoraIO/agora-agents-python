"""Early access provider detection and legacy aliases for production vendors."""

from .client import (
    PREVIEW_FEATURE_HEADER,
    PreviewFeature,
    PreviewFeatures,
    required_preview_features,
)
from ..vendors.tts import GeminiTTS, GeminiTTSModels
from .vendors import (
    GEMINI_MLLM_DEFAULT_MODEL,
    GEMINI_PREVIEW_MLLM_URL,
    GEMINI_THINKING_LEVELS,
    GeminiLive,
    GeminiLiveModels,
    GeminiSTT,
    GeminiSTTModels,
    GeminiThinkingLevel,
    OpenAIGPTLive,
)

__all__ = [
    "GeminiTTS",
    "GeminiTTSModels",
    "PREVIEW_FEATURE_HEADER",
    "GeminiSTTModels",
    "GeminiSTT",
    "OpenAIGPTLive",
    "GEMINI_MLLM_DEFAULT_MODEL",
    "GEMINI_PREVIEW_MLLM_URL",
    "GEMINI_THINKING_LEVELS",
    "GeminiLiveModels",
    "GeminiLive",
    "GeminiThinkingLevel",
    "PreviewFeature",
    "PreviewFeatures",
    "required_preview_features",
]
