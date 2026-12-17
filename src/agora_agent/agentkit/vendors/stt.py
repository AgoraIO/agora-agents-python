import warnings
from typing import Any, Dict, List, Optional

from ...types.gemini_asr_params_mode import GeminiAsrParamsMode
from .base import BaseSTT
from pydantic import BaseModel, ConfigDict, Field, model_validator

_DEEPGRAM_MANAGED_MODELS = {"nova-2", "nova-3"}
_SMALLEST_AI_BOOLEAN_PARAMS = (
    "word_timestamps",
    "sentence_timestamps",
    "diarize",
    "vad_events",
    "endpointing",
    "format",
    "finalize_on_words",
    "punctuate",
    "capitalize",
    "itn_normalize",
    "full_transcript",
    "redact_pii",
    "redact_pci",
)


class ElevenLabsSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, repr=False, description="ElevenLabs ASR API key")
    additional_params: Optional[Dict[str, Any]] = None


class ElevenLabsSTT(ElevenLabsSTTOptions, BaseSTT):
    """ElevenLabs ASR for global deployments."""

    def to_config(self) -> Dict[str, Any]:
        params = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        return {"vendor": "elevenlabs", "params": params}


class FishAudioSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, repr=False, description="Fish Audio ASR API key")
    additional_params: Optional[Dict[str, Any]] = None


class FishAudioSTT(FishAudioSTTOptions, BaseSTT):
    """Fish Audio ASR for global deployments."""

    def to_config(self) -> Dict[str, Any]:
        params = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        return {"vendor": "fishaudio", "params": params}


class SpekoSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, repr=False, description="Speko API key")
    additional_params: Optional[Dict[str, Any]] = None


class SpekoSTT(SpekoSTTOptions, BaseSTT):
    """Speko ASR for global deployments."""

    def to_config(self) -> Dict[str, Any]:
        params = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        return {"vendor": "speko", "params": params}


class SpeechmaticsSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Optional[str] = Field(default=None, description="Speechmatics API key")
    api_key: Optional[str] = Field(
        default=None,
        description="Deprecated alias for key; normalized to the REST API key field",
        deprecated="Use key instead.",
    )
    language: str = Field(..., description="Language code (e.g., en, es, fr)")
    model: Optional[str] = Field(default=None, description="Model name")
    uri: Optional[str] = Field(default=None, description="Speechmatics streaming WebSocket URL")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)

    @model_validator(mode="before")
    @classmethod
    def _warn_deprecated_api_key(cls, values: Any) -> Any:
        if isinstance(values, dict) and "api_key" in values:
            warnings.warn(
                "SpeechmaticsSTT.api_key is deprecated; use key instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        return values

    @model_validator(mode="after")
    def _validate_key(self) -> "SpeechmaticsSTTOptions":
        if self.key is None and self.__dict__.get("api_key") is None:
            raise ValueError("SpeechmaticsSTT requires key")
        return self

class SpeechmaticsSTT(SpeechmaticsSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.pop("api_key", None)
        params.update({
            "key": self.key if self.key is not None else self.__dict__.get("api_key"),
            "language": self.language,
        })
        if self.model is not None:
            params["model"] = self.model
        if self.uri is not None:
            params["uri"] = self.uri

        config: Dict[str, Any] = {
            "vendor": "speechmatics",
            "params": params,
        }
        return config


class DeepgramSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: Optional[str] = Field(default=None, description="Deepgram API key")
    model: Optional[str] = Field(default=None, description="Model (e.g., nova-2, enhanced, base)")
    language: Optional[str] = Field(default=None, description="Language code (e.g., en-US)")
    keyterm: Optional[str] = Field(default=None, description="Boost specialized terms and brands for Deepgram")
    smart_format: Optional[bool] = Field(default=None, description="Enable smart formatting")
    punctuation: Optional[bool] = Field(default=None, description="Enable punctuation")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_managed_model(self) -> "DeepgramSTTOptions":
        if self.api_key is None and (self.model is None or self.model.strip().lower() not in _DEEPGRAM_MANAGED_MODELS):
            raise ValueError("DeepgramSTT requires api_key unless using a supported Agora-managed model")
        return self


class DeepgramSTT(DeepgramSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})

        if self.api_key is not None:
            params["api_key"] = self.api_key
        if self.model is not None:
            params["model"] = self.model
        if self.language is not None:
            params["language"] = self.language
        if self.smart_format is not None:
            params["smart_format"] = self.smart_format
        if self.punctuation is not None:
            params["punctuation"] = self.punctuation
        if self.keyterm is not None:
            params["keyterm"] = self.keyterm
        config: Dict[str, Any] = {
            "vendor": "deepgram",
            "params": params,
        }
        return config


class RtzrSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(..., min_length=1, description="RTZR client ID")
    client_secret: str = Field(..., min_length=1, description="RTZR client secret")
    api_base: Optional[str] = Field(default=None, description="RTZR API base URL")
    model_name: Optional[str] = Field(default=None, description="RTZR recognition model name")
    language: Optional[str] = Field(default=None, description="RTZR recognition language code")
    sample_rate: Optional[int] = Field(default=None, gt=0, description="Input audio sample rate in Hz")
    encoding: Optional[str] = Field(default=None, description="Input audio encoding")
    use_itn: Optional[bool] = Field(default=None, description="Enable inverse text normalization")
    use_disfluency_filter: Optional[bool] = Field(default=None, description="Filter disfluencies such as stuttering")
    use_profanity_filter: Optional[bool] = Field(default=None, description="Filter profanity")
    use_punctuation: Optional[bool] = Field(default=None, description="Add punctuation to recognized text")
    keywords: Optional[List[str]] = Field(default=None, description="Keywords that improve recognition accuracy")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class RtzrSTT(RtzrSTTOptions, BaseSTT):
    """RTZR streaming speech-to-text provider."""

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({"client_id": self.client_id, "client_secret": self.client_secret})

        for name in (
            "api_base",
            "model_name",
            "language",
            "sample_rate",
            "encoding",
            "use_itn",
            "use_disfluency_filter",
            "use_profanity_filter",
            "use_punctuation",
            "keywords",
        ):
            value = getattr(self, name)
            if value is not None:
                params[name] = value

        return {"vendor": "rtzr", "params": params}


class MicrosoftSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="Azure subscription key")
    region: str = Field(..., description="Azure region (e.g., eastus)")
    language: str = Field(..., description="Language code (e.g., en-US)")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class MicrosoftSTT(MicrosoftSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "key": self.key,
            "region": self.region,
        })
        if self.language is not None:
            params["language"] = self.language

        config: Dict[str, Any] = {
            "vendor": "microsoft",
            "params": params,
        }
        return config


class OpenAISTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="OpenAI API key")
    model: Optional[str] = Field(default=None, description="Model (default: whisper-1)")
    language: Optional[str] = Field(default=None, description="Language code")
    prompt: Optional[str] = Field(default=None, description="Prompt that guides OpenAI transcription")
    input_audio_transcription: Optional[Dict[str, Any]] = Field(default=None, description="OpenAI transcription settings")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class OpenAISTT(OpenAISTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key

        transcription: Dict[str, Any] = {"model": "gpt-4o-mini-transcribe"}
        transcription.update(self.input_audio_transcription or {})
        if self.model is not None:
            transcription["model"] = self.model
        if self.prompt is not None:
            transcription["prompt"] = self.prompt
        if self.language is not None:
            transcription["language"] = self.language
        if not transcription.get("model"):
            raise ValueError("OpenAISTT: input_audio_transcription.model is required")
        if not transcription.get("prompt"):
            raise ValueError("OpenAISTT: input_audio_transcription.prompt is required")
        if not transcription.get("language"):
            raise ValueError("OpenAISTT: input_audio_transcription.language is required")
        params["input_audio_transcription"] = transcription

        config: Dict[str, Any] = {
            "vendor": "openai",
            "params": params,
        }
        return config


class GoogleSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(..., description="Google Cloud project ID")
    location: str = Field(..., description="Google Cloud region")
    adc_credentials_string: str = Field(..., description="Google service account credentials JSON string")
    language: str = Field(..., description="Language code (e.g., en-US)")
    model: Optional[str] = Field(default=None, description="Recognition model")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class GoogleSTT(GoogleSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "project_id": self.project_id,
            "location": self.location,
            "adc_credentials_string": self.adc_credentials_string,
        })

        if self.language is not None:
            params["language"] = self.language
        if self.model is not None:
            params["model"] = self.model

        config: Dict[str, Any] = {
            "vendor": "google",
            "params": params,
        }
        return config


class GeminiSTTModels:
    """Gemini transcription models."""

    TRANSCRIBE_35_LIVE = "gemini-3.5-transcribe-live"
    # Preview models: these route to the preview endpoint.
    TRANSCRIBE_LIVE_1 = "gemini-transcribe-live-1"
    TRANSCRIBE_1 = "gemini-transcribe-1"


_GEMINI_ASR_PREVIEW_MODELS = frozenset({
    GeminiSTTModels.TRANSCRIBE_1,
    GeminiSTTModels.TRANSCRIBE_LIVE_1,
})


def _is_gemini_asr_preview_model(model: Any) -> bool:
    return isinstance(model, str) and model in _GEMINI_ASR_PREVIEW_MODELS


class GeminiSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, description="Google Gemini API key")
    model: Optional[str] = Field(
        default=None,
        description="Google Gemini transcription model",
    )
    language: Optional[str] = Field(default=None, description="Language code for speech recognition")
    language_hints: Optional[List[str]] = Field(
        default=None,
        description="Candidate transcription languages",
    )
    language_codes: Optional[List[str]] = Field(
        default=None,
        description="Deprecated alias for language_hints",
        deprecated="Use language_hints instead.",
    )
    custom_vocabulary: Optional[List[str]] = Field(
        default=None,
        description="Words and phrases that bias speech recognition",
    )
    word_timestamp: Optional[bool] = Field(
        default=None,
        description="Include word-level timestamps; cannot be true with custom_vocabulary or SMART mode",
    )
    mode: Optional[GeminiAsrParamsMode] = Field(
        default=None,
        description="Transcription mode: SMART or VERBATIM; empty values use VERBATIM validation",
    )
    diarization: Optional[bool] = Field(
        default=None,
        description="Include speaker labels; true cannot be combined with SMART mode",
    )
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate in Hz")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)

    @model_validator(mode="before")
    @classmethod
    def _warn_deprecated_language_codes(cls, values: Any) -> Any:
        if isinstance(values, dict) and "language_codes" in values:
            warnings.warn(
                "GeminiSTT.language_codes is deprecated; use language_hints instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        return values

    @model_validator(mode="after")
    def _validate_transcription_options(self) -> "GeminiSTTOptions":
        word_timestamp = self.word_timestamp is True
        if self.custom_vocabulary and word_timestamp:
            raise ValueError("custom_vocabulary cannot be used with word_timestamp=true")

        mode = self.mode
        if mode is None or mode == "":
            mode = "VERBATIM"
        if not isinstance(mode, str) or mode not in {"SMART", "VERBATIM"}:
            raise ValueError("GeminiSTT mode must be SMART or VERBATIM")
        if mode == "SMART" and word_timestamp:
            raise ValueError("GeminiSTT mode=SMART cannot be used with word_timestamp=true")
        if mode == "SMART" and self.diarization is True:
            raise ValueError("GeminiSTT mode=SMART cannot be used with diarization=true")
        return self


class GeminiSTT(GeminiSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        model = self.model if self.model is not None else GeminiSTTModels.TRANSCRIBE_35_LIVE
        sample_rate = self.sample_rate if self.sample_rate is not None else 16000
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update(
            {
                "api_key": self.api_key,
                "model": model,
                "sample_rate": sample_rate,
            }
        )
        if self.language is not None:
            params["language"] = self.language
        language_codes = self.__dict__.get("language_codes")
        if language_codes is not None:
            params["language_hints"] = list(language_codes)
        if self.language_hints is not None:
            params["language_hints"] = list(self.language_hints)
        if self.custom_vocabulary is not None:
            params["custom_vocabulary"] = list(self.custom_vocabulary)
        if self.word_timestamp is not None:
            params["word_timestamp"] = self.word_timestamp
        if self.mode:
            params["mode"] = self.mode
        if self.diarization is not None:
            params["diarization"] = self.diarization

        return {
            "vendor": "gemini",
            "params": params,
        }


class AmazonSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_key: str = Field(..., description="AWS Access Key ID")
    secret_key: str = Field(..., description="AWS Secret Access Key")
    region: str = Field(..., description="AWS region (e.g., us-east-1)")
    language: str = Field(..., description="Language code")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class AmazonSTT(AmazonSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "access_key_id": self.access_key,
            "secret_access_key": self.secret_key,
            "region": self.region,
        })
        if self.language is not None:
            params["language_code"] = self.language

        config: Dict[str, Any] = {
            "vendor": "amazon",
            "params": params,
        }
        return config


class AssemblyAISTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="AssemblyAI API key")
    language: str = Field(..., description="Language code")
    ws_url: Optional[str] = Field(default=None, description="AssemblyAI streaming WebSocket URL")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class AssemblyAISTT(AssemblyAISTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        if self.language is not None:
            params["language"] = self.language
        if self.ws_url is not None:
            params["ws_url"] = self.ws_url

        config: Dict[str, Any] = {
            "vendor": "assemblyai",
            "params": params,
        }
        return config


class AresSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keywords: Optional[List[str]] = Field(default=None, description="Hotwords that improve ASR accuracy")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)

    @model_validator(mode="after")
    def _reject_nested_keywords(self) -> "AresSTTOptions":
        if self.additional_params is not None and "keywords" in self.additional_params:
            raise ValueError("AresSTT additional_params must not contain keywords; use the top-level keywords field")
        return self


class AresSTT(AresSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        config: Dict[str, Any] = {"vendor": "ares"}
        if self.keywords is not None:
            config["keywords"] = self.keywords
        if params:
            config["params"] = params
        return config


class SarvamSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Sarvam API key")
    language: str = Field(..., description="Language code (e.g., en, hi, ta)")
    model: Optional[str] = Field(default=None, description="Model name")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class SarvamSTT(SarvamSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "api_key": self.api_key,
            "language": self.language,
        })
        if self.model is not None:
            params["model"] = self.model

        config: Dict[str, Any] = {
            "vendor": "sarvam",
            "params": params,
        }
        return config


class XaiSTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="xAI API key")
    base_url: Optional[str] = Field(default=None, description="WebSocket endpoint URL for the xAI streaming STT API")
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate in Hz")
    language: Optional[str] = Field(default=None, description="Language code for speech recognition")
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class XaiSTT(XaiSTTOptions, BaseSTT):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        if self.base_url is not None:
            params["base_url"] = self.base_url
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate
        if self.language is not None:
            params["language"] = self.language

        config: Dict[str, Any] = {
            "vendor": "xai",
            "params": params,
        }
        return config


class SmallestAISTTOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, description="Smallest AI API key")
    language: Optional[str] = Field(default=None, description="Language code for speech recognition")
    url: Optional[str] = Field(default=None, description="Streaming WebSocket endpoint")
    sample_rate: Optional[int] = Field(default=None, gt=0, description="Input audio sample rate in Hz")
    encoding: Optional[str] = Field(default=None, description="Input audio encoding")
    word_timestamps: Optional[bool] = Field(default=None)
    sentence_timestamps: Optional[bool] = Field(default=None)
    diarize: Optional[bool] = Field(default=None)
    vad_events: Optional[bool] = Field(default=None)
    endpointing: Optional[bool] = Field(default=None)
    eou_timeout_ms: Optional[int] = Field(default=None, ge=0)
    format: Optional[bool] = Field(default=None)
    finalize_on_words: Optional[bool] = Field(default=None)
    max_words: Optional[str] = Field(default=None)
    punctuate: Optional[bool] = Field(default=None)
    capitalize: Optional[bool] = Field(default=None)
    itn_normalize: Optional[bool] = Field(default=None)
    full_transcript: Optional[bool] = Field(default=None)
    keywords: Optional[str] = Field(default=None)
    redact_pii: Optional[bool] = Field(default=None)
    redact_pci: Optional[bool] = Field(default=None)
    additional_params: Optional[Dict[str, Any]] = Field(default=None)


class SmallestAISTT(SmallestAISTTOptions, BaseSTT):
    """Smallest AI streaming speech-to-text provider."""

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        for name in (
            "language",
            "url",
            "sample_rate",
            "encoding",
            "eou_timeout_ms",
            "max_words",
            "keywords",
        ):
            value = getattr(self, name)
            if value is not None:
                params[name] = value
        for name in _SMALLEST_AI_BOOLEAN_PARAMS:
            value = getattr(self, name)
            if value is not None:
                params[name] = "true" if value else "false"
        return {"vendor": "smallestai", "params": params}
