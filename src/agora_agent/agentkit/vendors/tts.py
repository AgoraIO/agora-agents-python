import warnings
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import urlsplit

from ..constants import CredentialMode
from ..presets import MiniMaxPresetModels, OpenAITtsPresetModels
from .base import BaseTTS, CartesiaSampleRate, ElevenLabsSampleRate, GoogleTTSSampleRate, MicrosoftSampleRate
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SpekoTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, repr=False, description="Speko API key")
    sample_rate: int = Field(..., gt=0, description="Output sample rate in Hz")
    additional_params: Optional[Dict[str, Any]] = None
    skip_patterns: Optional[List[int]] = None


class SpekoTTS(SpekoTTSOptions, BaseTTS):
    """Speko TTS for global deployments."""

    def to_config(self) -> Dict[str, Any]:
        params = dict(self.additional_params or {})
        params.update({"api_key": self.api_key, "sample_rate": self.sample_rate})
        config: Dict[str, Any] = {"vendor": "speko", "params": params}
        if self.skip_patterns is not None:
            config["skip_patterns"] = self.skip_patterns
        return config


class SonioxTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, repr=False)
    base_url: Optional[str] = None
    model: Optional[str] = None
    language: Optional[str] = None
    voice: Optional[str] = None
    sample_rate: Optional[int] = None
    speed: Optional[float] = Field(default=None, ge=0.7, le=1.3)
    reduce_silence: Optional[bool] = None
    return_timestamps: Optional[bool] = None
    client_reference_id: Optional[str] = None
    dump: Optional[bool] = None
    additional_params: Optional[Dict[str, Any]] = None
    skip_patterns: Optional[List[int]] = None


class SonioxTTS(SonioxTTSOptions, BaseTTS):
    """Soniox streaming TTS. Only api_key is required."""

    def to_config(self) -> Dict[str, Any]:
        params = dict(self.additional_params or {})
        params.update(self.model_dump(exclude_none=True, exclude={"additional_params", "skip_patterns"}))
        config: Dict[str, Any] = {"vendor": "soniox", "params": params}
        if self.skip_patterns is not None:
            config["skip_patterns"] = self.skip_patterns
        return config


class GeminiTTSModels:
    """Gemini 3.8 Flash TTS model."""

    FLASH_38 = "gemini-3.8-flash-tts"


class GeminiTTS(BaseTTS):
    """Production Gemini TTS; preview-era options and wire fields remain compatible."""

    model_config = ConfigDict(extra="forbid")
    api_key: str = Field(..., repr=False)
    model: str = GeminiTTSModels.FLASH_38
    voice: str = "Puck"
    style: Optional[str] = None
    additional_params: Optional[Dict[str, Any]] = None
    skip_patterns: Optional[List[int]] = None

    @field_validator("api_key", "model", "voice")
    @classmethod
    def require_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GeminiTTS requires a nonblank value")
        return value

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "api_key": self.api_key,
            "model": self.model,
            "voice": self.voice,
        })
        if self.style is not None:
            params["style"] = self.style
        result: Dict[str, Any] = {"vendor": "gemini", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class ElevenLabsTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="ElevenLabs API key")
    model_id: str = Field(..., description="Model ID (e.g., eleven_flash_v2_5)")
    voice_id: str = Field(..., description="Voice ID")
    base_url: str = Field(..., description="WebSocket base URL")
    sample_rate: Optional[ElevenLabsSampleRate] = Field(default=None, description="Sample rate in Hz")
    skip_patterns: Optional[List[int]] = Field(default=None)
    optimize_streaming_latency: Optional[int] = Field(default=None, ge=0, le=4)
    stability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    similarity_boost: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    style: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    use_speaker_boost: Optional[bool] = Field(default=None)


class ElevenLabsTTS(ElevenLabsTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "key": self.key,
            "base_url": self.base_url,
            "model_id": self.model_id,
            "voice_id": self.voice_id,
        }

        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate
        if self.optimize_streaming_latency is not None:
            params["optimize_streaming_latency"] = self.optimize_streaming_latency
        if self.stability is not None:
            params["stability"] = self.stability
        if self.similarity_boost is not None:
            params["similarity_boost"] = self.similarity_boost
        if self.style is not None:
            params["style"] = self.style
        if self.use_speaker_boost is not None:
            params["use_speaker_boost"] = self.use_speaker_boost

        result: Dict[str, Any] = {"vendor": "elevenlabs", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class MicrosoftTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="Azure subscription key")
    region: str = Field(..., description="Azure region (e.g., eastus)")
    voice_name: str = Field(..., description="Voice name")
    sample_rate: Optional[MicrosoftSampleRate] = Field(default=None, description="Sample rate in Hz")
    speed: Optional[float] = Field(default=None, description="Speaking rate multiplier")
    volume: Optional[float] = Field(default=None, description="Audio volume")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Microsoft TTS params")
    skip_patterns: Optional[List[int]] = Field(default=None)


class MicrosoftTTS(MicrosoftTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
                "key": self.key,
                "region": self.region,
                "voice_name": self.voice_name,
        })

        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate
        if self.speed is not None:
            params["speed"] = self.speed
        if self.volume is not None:
            params["volume"] = self.volume

        result: Dict[str, Any] = {"vendor": "microsoft", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class OpenAITTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    voice: str = Field(..., description="Voice name (alloy, echo, fable, onyx, nova, shimmer)")
    model: Optional[str] = Field(default=None, description="Model name (tts-1, tts-1-hd)")
    base_url: Optional[str] = Field(default=None, description="Endpoint URL")
    instructions: Optional[str] = Field(default=None, description="Custom voice instructions")
    speed: Optional[float] = Field(default=None, description="Speech speed multiplier")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_byok_params(self) -> "OpenAITTSOptions":
        if self.api_key is not None:
            missing = [
                name
                for name, value in (
                    ("model", self.model),
                    ("base_url", self.base_url),
                )
                if not value
            ]
            if missing:
                raise ValueError(f"OpenAITTS requires {', '.join(missing)} when api_key is set")
        else:
            if self.model is not None and self.model.strip().lower() not in OpenAITtsPresetModels:
                raise ValueError("OpenAITTS requires api_key unless using the Agora-managed tts-1 model")
            if self.base_url is not None:
                raise ValueError("OpenAITTS base_url is only valid when api_key is set")
        return self


class OpenAITTS(OpenAITTSOptions, BaseTTS):
    @property
    def sample_rate(self) -> Optional[int]:
        return 24000

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "voice": self.voice,
        }
        if self.api_key is not None:
            params["api_key"] = self.api_key
            params["base_url"] = self.base_url
            params["model"] = self.model
        elif self.model is not None:
            params["model"] = self.model

        if self.instructions is not None:
            params["instructions"] = self.instructions
        if self.speed is not None:
            params["speed"] = self.speed

        result: Dict[str, Any] = {"vendor": "openai", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class CartesiaTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: Optional[str] = Field(default=None, description="Cartesia API key; optional in managed mode")
    credential_mode: Optional[Literal["managed", "byok"]] = Field(default=None, description="Credential mode; defaults to BYOK")
    voice_id: str = Field(..., description="Voice ID")
    model_id: str = Field(..., description="Model ID")
    base_url: Optional[str] = Field(default=None, description="WebSocket URL")
    language: Optional[str] = Field(default=None, description="Target language")
    sample_rate: Optional[CartesiaSampleRate] = Field(default=None, description="Sample rate in Hz")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_credential_mode(self) -> "CartesiaTTSOptions":
        if self.credential_mode != CredentialMode.MANAGED and not self.api_key:
            raise ValueError("CartesiaTTS requires api_key for credential_mode='byok' or when credential_mode is omitted")
        return self


class CartesiaTTS(CartesiaTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "model_id": self.model_id,
            "voice": {"mode": "id", "id": self.voice_id},
        }

        if self.api_key:
            params["api_key"] = self.api_key
        if self.base_url is not None:
            params["base_url"] = self.base_url
        if self.sample_rate is not None:
            params["output_format"] = {"container": "raw", "sample_rate": self.sample_rate}
        if self.language is not None:
            params["language"] = self.language

        result: Dict[str, Any] = {"vendor": "cartesia", "params": params}
        if self.credential_mode is not None:
            result["credential_mode"] = self.credential_mode
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class GoogleTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="Google Cloud service account credentials JSON string")
    voice_name: str = Field(..., description="Voice name")
    language_code: Optional[str] = Field(default=None, description="Language code (e.g., en-US)")
    sample_rate_hertz: Optional[GoogleTTSSampleRate] = Field(default=None, description="Sample rate in Hz")
    skip_patterns: Optional[List[int]] = Field(default=None)


class GoogleTTS(GoogleTTSOptions, BaseTTS):
    @property
    def sample_rate(self) -> Optional[int]:
        return self.sample_rate_hertz

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "credentials": self.key,
            "VoiceSelectionParams": {"name": self.voice_name},
        }

        if self.language_code is not None:
            params["VoiceSelectionParams"]["language_code"] = self.language_code
        if self.sample_rate_hertz is not None:
            params["AudioConfig"] = {"sample_rate_hertz": self.sample_rate_hertz}

        result: Dict[str, Any] = {"vendor": "google", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class AmazonTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_key: str = Field(..., description="AWS access key")
    secret_key: str = Field(..., description="AWS secret key")
    region: str = Field(..., description="AWS region (e.g., us-east-1)")
    voice_id: str = Field(..., description="Amazon Polly voice ID")
    engine: str = Field(..., description="Amazon Polly engine type")
    skip_patterns: Optional[List[int]] = Field(default=None)


class AmazonTTS(AmazonTTSOptions, BaseTTS):
    @property
    def sample_rate(self) -> Optional[int]:
        return None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
            "region_name": self.region,
            "voice": self.voice_id,
            "engine": self.engine,
        }

        result: Dict[str, Any] = {"vendor": "amazon", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class DeepgramTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Deepgram API key")
    model: str = Field(..., description="Deepgram TTS model (e.g., 'aura-2-thalia-en')")
    base_url: Optional[str] = Field(default=None, description="WebSocket endpoint")
    sample_rate: Optional[int] = Field(default=None, description="Sample rate in Hz")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Deepgram TTS parameters")
    skip_patterns: Optional[List[int]] = Field(default=None)


class DeepgramTTS(DeepgramTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
                "api_key": self.api_key,
                "model": self.model,
        })

        if self.base_url is not None:
            params["base_url"] = self.base_url
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate
        result: Dict[str, Any] = {"vendor": "deepgram", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class GradiumSpeaker(BaseModel):
    """One voice in a Gradium two-voice configuration.

    The LLM selects the voice by writing the speaker name in braces before that
    speaker's words, for example ``{Harper} Hi! {Nolan} Hello.``
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Speaker name the LLM writes in braces; unique, without { or }")
    voice_id: str = Field(..., description="Gradium voice identifier for this speaker")

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GradiumSpeaker requires name")
        if "{" in value or "}" in value:
            raise ValueError(f"GradiumSpeaker name {value!r} must not contain {{ or }}")
        return value

    @field_validator("voice_id")
    @classmethod
    def _validate_voice_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GradiumSpeaker requires voice_id")
        return value


class GradiumTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Gradium API key")
    url: Optional[str] = Field(default=None, description="WebSocket endpoint for streaming TTS output")
    model_name: Optional[str] = Field(default=None, description="Gradium TTS model name")
    voice_id: Optional[str] = Field(
        default=None, description="Gradium voice identifier. Cannot be combined with speakers"
    )
    speakers: Optional[List[GradiumSpeaker]] = Field(
        default=None,
        description=(
            "Two-voice speakers, sent in order as params.speakers. Each reply starts with the first "
            "speaker; a {Name} tag in the LLM output switches voice until the next tag. Confirm "
            "multi-speaker access on the configured gateway."
        ),
    )
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate in Hz")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Gradium TTS parameters")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_speakers(self) -> "GradiumTTSOptions":
        if self.speakers is None:
            return self
        if not self.speakers:
            raise ValueError("GradiumTTS speakers must be a non-empty list")
        if self.voice_id is not None:
            raise ValueError("GradiumTTS accepts voice_id or speakers, not both")
        names: set = set()
        for speaker in self.speakers:
            if speaker.name in names:
                raise ValueError(f"GradiumTTS speaker name {speaker.name!r} is duplicated")
            names.add(speaker.name)
        return self


class GradiumTTS(GradiumTTSOptions, BaseTTS):
    """Gradium TTS. Set ``speakers`` for two-voice output."""

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        if self.url is not None:
            params["url"] = self.url
        if self.model_name is not None:
            params["model_name"] = self.model_name
        if self.voice_id is not None:
            params["voice_id"] = self.voice_id
        if self.speakers is not None:
            params["speakers"] = [
                {"name": speaker.name, "voice_id": speaker.voice_id} for speaker in self.speakers
            ]
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate

        result: Dict[str, Any] = {"vendor": "gradium", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class RimeTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Optional[str] = Field(default=None, description="Rime API key")
    speaker: Optional[str] = Field(default=None, description="Speaker ID")
    model_id: Optional[str] = Field(default=None, description="Model ID")
    base_url: Optional[str] = Field(default=None, description="WebSocket URL")
    credential_mode: Optional[Literal["managed", "byok"]] = Field(default=None, description="Credential mode")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_credential_mode(self) -> "RimeTTSOptions":
        required: Dict[str, Optional[str]]
        if self.credential_mode == CredentialMode.MANAGED:
            required = {"base_url": self.base_url, "model_id": self.model_id}
            mode = "credential_mode='managed'"
        else:
            required = {"key": self.key, "speaker": self.speaker, "model_id": self.model_id}
            mode = "credential_mode='byok' or when credential_mode is omitted"

        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError(f"RimeTTS requires {', '.join(missing)} for {mode}")
        return self


class RimeTTS(RimeTTSOptions, BaseTTS):
    @property
    def sample_rate(self) -> Optional[int]:
        return None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {"modelId": self.model_id}
        if self.key is not None:
            params["api_key"] = self.key
        if self.speaker is not None:
            params["speaker"] = self.speaker
        if self.base_url is not None:
            params["base_url"] = self.base_url

        result: Dict[str, Any] = {"vendor": "rime", "params": params}
        if self.credential_mode is not None:
            result["credential_mode"] = self.credential_mode
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class FishAudioTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Optional[str] = Field(default=None, description="Fish Audio API key; optional in managed mode")
    credential_mode: Optional[Literal["managed", "byok"]] = Field(default=None, description="Credential mode; defaults to BYOK")
    reference_id: str = Field(..., description="Reference ID")
    backend: str = Field(..., description="Backend")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_credential_mode(self) -> "FishAudioTTSOptions":
        if self.credential_mode != CredentialMode.MANAGED and not self.key:
            raise ValueError("FishAudioTTS requires key for credential_mode='byok' or when credential_mode is omitted")
        return self


class FishAudioTTS(FishAudioTTSOptions, BaseTTS):
    @property
    def sample_rate(self) -> Optional[int]:
        return None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "reference_id": self.reference_id,
            "backend": self.backend,
        }
        if self.key:
            params["api_key"] = self.key

        result: Dict[str, Any] = {"vendor": "fishaudio", "params": params}
        if self.credential_mode is not None:
            result["credential_mode"] = self.credential_mode
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class MiniMaxTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Optional[str] = Field(default=None, description="MiniMax API key")
    group_id: Optional[str] = Field(default=None, description="MiniMax group identifier")
    model: str = Field(..., description="TTS model (e.g., 'speech-02-turbo')")
    voice_id: Optional[str] = Field(default=None, description="Voice style identifier (e.g., 'English_captivating_female1')")
    speed: Optional[float] = Field(default=None, description="Speaking speed")
    vol: Optional[float] = Field(default=None, description="Volume gain")
    pitch: Optional[float] = Field(default=None, description="Pitch adjustment")
    emotion: Optional[str] = Field(default=None, description="Emotion style")
    latex_read: Optional[bool] = Field(default=None, description="Whether to read LaTeX expressions")
    english_normalization: Optional[bool] = Field(default=None, description="Whether to normalize English text")
    timber_weights: Optional[List[Dict[str, Any]]] = Field(default=None, description="Alternative timbre mix config")
    sample_rate: Optional[int] = Field(default=None, description="Output sample rate in Hz")
    pronunciation_dict: Optional[Dict[str, Any]] = Field(default=None, description="Pronunciation replacement dictionary")
    language_boost: Optional[str] = Field(default=None, description="Language boost strategy")
    url: Optional[str] = Field(default=None, description="Optional WebSocket endpoint override")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional MiniMax TTS params")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="after")
    def _validate_byok_params(self) -> "MiniMaxTTSOptions":
        if self.voice_id is not None and self.timber_weights is not None:
            raise ValueError("MiniMaxTTS requires exactly one of voice_id or timber_weights")
        if self.key is not None:
            missing = [
                name
                for name, value in (
                    ("group_id", self.group_id),
                    ("voice_id or timber_weights", self.voice_id if self.voice_id is not None else self.timber_weights),
                )
                if value is None
            ]
            if missing and not (len(missing) == 1 and missing[0] == "voice_id or timber_weights"):
                raise ValueError(f"MiniMaxTTS requires {', '.join(missing)} when key is set")
            if self.voice_id is None and self.timber_weights is None:
                raise ValueError("MiniMaxTTS requires exactly one of voice_id or timber_weights")
        else:
            if self.voice_id is None and self.timber_weights is None:
                raise ValueError("MiniMaxTTS requires exactly one of voice_id or timber_weights")
            if self.model.strip().lower() not in MiniMaxPresetModels:
                raise ValueError("MiniMaxTTS requires key unless using a supported Agora-managed model")
        return self


class MiniMaxTTS(MiniMaxTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        if self.key is not None:
            params["key"] = self.key
            params["group_id"] = self.group_id
            params["model"] = self.model
            if self.url is not None:
                params["url"] = self.url
        voice_setting: Dict[str, Any] = {}
        if self.voice_id is not None:
            voice_setting["voice_id"] = self.voice_id
        if self.speed is not None:
            voice_setting["speed"] = self.speed
        if self.vol is not None:
            voice_setting["vol"] = self.vol
        if self.pitch is not None:
            voice_setting["pitch"] = self.pitch
        if self.emotion is not None:
            voice_setting["emotion"] = self.emotion
        if self.latex_read is not None:
            voice_setting["latex_read"] = self.latex_read
        if self.english_normalization is not None:
            voice_setting["english_normalization"] = self.english_normalization
        if voice_setting:
            params["voice_setting"] = voice_setting
        if self.timber_weights is not None:
            params["timber_weights"] = self.timber_weights
        if self.sample_rate is not None:
            params["audio_setting"] = {"sample_rate": self.sample_rate}
        if self.pronunciation_dict is not None:
            params["pronunciation_dict"] = self.pronunciation_dict
        if self.language_boost is not None:
            params["language_boost"] = self.language_boost

        result: Dict[str, Any] = {"vendor": "minimax", "params": params}
        if self.key is None:
            # Preset path: model not in params; stored as top-level hint for preset
            # inference. Stripped by strip_inferred_preset_fields before the POST body.
            result["_minimax_preset_model"] = self.model
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class MistralTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Mistral API key")
    model: Optional[str] = Field(default=None, description="Mistral TTS model name")
    voice: Optional[str] = Field(default=None, description="Mistral voice identifier")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Mistral TTS parameters")
    skip_patterns: Optional[List[int]] = Field(default=None)


class MistralTTS(MistralTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        if self.model is not None:
            params["model"] = self.model
        if self.voice is not None:
            params["voice"] = self.voice

        result: Dict[str, Any] = {"vendor": "mistral", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class TypecastTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Typecast API key")
    voice_id: str = Field(..., description="Typecast voice identifier")
    model: str = Field(..., description="Typecast TTS model name")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Typecast TTS parameters")
    skip_patterns: Optional[List[int]] = Field(default=None)


class TypecastTTS(TypecastTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update(
            {
                "api_key": self.api_key,
                "voice_id": self.voice_id,
                "model": self.model,
            }
        )

        result: Dict[str, Any] = {"vendor": "typecast", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class SarvamTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="Sarvam API subscription key")
    speaker: str = Field(..., description="Speaker/voice ID (e.g., 'anushka', 'abhilash', 'karun', 'hitesh', 'manisha', 'vidya', 'arya')")
    target_language_code: str = Field(..., description="Target language code (e.g., 'en-IN', 'hi-IN', 'ta-IN')")
    pitch: Optional[float] = Field(default=None, description="Pitch adjustment")
    pace: Optional[float] = Field(default=None, description="Speed of speech")
    loudness: Optional[float] = Field(default=None, description="Volume level")
    speech_sample_rate: Optional[int] = Field(default=None, gt=0, description="Output speech sample rate in Hz")
    enable_preprocessing: Optional[bool] = Field(
        default=None,
        description="Normalize English words and numeric entities before synthesis",
    )
    model: Optional[str] = Field(default=None, description="Sarvam TTS model; defaults to bulbul:v3 when omitted")
    sample_rate: Optional[int] = Field(
        default=None,
        gt=0,
        description="Deprecated alias for speech_sample_rate",
    )
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Sarvam TTS parameters")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @model_validator(mode="before")
    @classmethod
    def _warn_deprecated_sample_rate(cls, values: Any) -> Any:
        if isinstance(values, dict) and "sample_rate" in values:
            warnings.warn(
                "SarvamTTS.sample_rate is deprecated; use speech_sample_rate instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        return values

    @model_validator(mode="after")
    def _validate_sample_rate_alias(self) -> "SarvamTTSOptions":
        legacy_sample_rate = self.__dict__.get("sample_rate")
        if self.speech_sample_rate is not None and legacy_sample_rate is not None:
            raise ValueError("SarvamTTS accepts only one of speech_sample_rate or sample_rate")
        return self


class SarvamTTS(SarvamTTSOptions, BaseTTS):
    @property
    def resolved_sample_rate(self) -> Optional[int]:
        return None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params.update({
            "api_subscription_key": self.key,
            "speaker": self.speaker,
            "target_language_code": self.target_language_code,
        })
        if self.pitch is not None:
            params["pitch"] = self.pitch
        if self.pace is not None:
            params["pace"] = self.pace
        if self.loudness is not None:
            params["loudness"] = self.loudness
        legacy_sample_rate = self.__dict__.get("sample_rate")
        speech_sample_rate = self.speech_sample_rate if self.speech_sample_rate is not None else legacy_sample_rate
        if speech_sample_rate is not None:
            params["speech_sample_rate"] = speech_sample_rate
        if self.enable_preprocessing is not None:
            params["enable_preprocessing"] = self.enable_preprocessing
        if self.model is not None:
            params["model"] = self.model
        params.setdefault("model", "bulbul:v3")

        result: Dict[str, Any] = {"vendor": "sarvam", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class MurfTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., description="Murf API key")
    voice_id: Optional[str] = Field(default=None, description="Voice ID (e.g., 'Ariana', 'Natalie', 'Ken')")
    base_url: Optional[str] = Field(default=None, description="WebSocket endpoint")
    locale: Optional[str] = Field(default=None, description="Voice locale")
    rate: Optional[float] = Field(default=None, description="Speech rate")
    pitch: Optional[float] = Field(default=None, description="Pitch adjustment")
    model: Optional[str] = Field(default=None, description="TTS model")
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate")
    skip_patterns: Optional[List[int]] = Field(default=None)


class MurfTTS(MurfTTSOptions, BaseTTS):
    @property
    def resolved_sample_rate(self) -> Optional[int]:
        return None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {"api_key": self.key}

        if self.base_url is not None:
            params["base_url"] = self.base_url
        if self.voice_id is not None:
            params["voiceId"] = self.voice_id
        if self.locale is not None:
            params["locale"] = self.locale
        if self.rate is not None:
            params["rate"] = self.rate
        if self.pitch is not None:
            params["pitch"] = self.pitch
        if self.model is not None:
            params["model"] = self.model
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate

        result: Dict[str, Any] = {"vendor": "murf", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class GenericTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(..., description="HTTP(S) endpoint of the generic TTS service")
    headers: Optional[Dict[str, str]] = Field(default=None, description="Custom request headers")
    model: Optional[str] = Field(default=None, description="TTS model name")
    voice: Optional[str] = Field(default=None, description="Voice name")
    api_key: Optional[str] = Field(default=None, description="API key for the generic TTS service")
    speed: Optional[float] = Field(default=None, description="Speech rate")
    sample_rate: Optional[int] = Field(default=None, description="Output audio sample rate in Hz")
    response_format: Optional[str] = Field(default=None, description="Output audio format")
    instruction: Optional[str] = Field(default=None, description="Additional voice style control instruction")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional generic TTS params")
    skip_patterns: Optional[List[int]] = Field(default=None)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError("GenericTTS url must be a valid HTTP(S) endpoint")
        return value


class GenericTTS(GenericTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        if self.api_key is not None:
            params["api_key"] = self.api_key
        if self.model is not None:
            params["model"] = self.model
        if self.voice is not None:
            params["voice"] = self.voice
        if self.speed is not None:
            params["speed"] = self.speed
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate
        if self.response_format is not None:
            params["response_format"] = self.response_format
        if self.instruction is not None:
            params["instruction"] = self.instruction

        result: Dict[str, Any] = {
            "vendor": "generic_http",
            "url": self.url,
            "params": params,
        }
        if self.headers is not None:
            result["headers"] = self.headers
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class XaiTTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="xAI API key")
    language: str = Field(..., description="BCP-47 language code for speech synthesis")
    voice_id: Optional[str] = Field(default=None, description="xAI voice identifier")
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate in Hz")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional xAI TTS params")
    skip_patterns: Optional[List[int]] = Field(default=None)


class XaiTTS(XaiTTSOptions, BaseTTS):
    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        params["language"] = self.language
        if self.voice_id is not None:
            params["voice_id"] = self.voice_id
        if self.sample_rate is not None:
            params["sample_rate"] = self.sample_rate

        result: Dict[str, Any] = {"vendor": "xai", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result


class SmallestAITTSOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., min_length=1, description="Smallest AI API key")
    url: Optional[str] = Field(default=None, description="Streaming HTTP endpoint")
    model: Optional[str] = Field(default=None, description="TTS model name")
    voice_id: Optional[str] = Field(default=None, description="Voice identifier")
    sample_rate: Optional[int] = Field(default=None, gt=0, description="Output audio sample rate in Hz")
    speed: Optional[float] = Field(default=None, gt=0, description="Speech rate multiplier")
    language: Optional[str] = Field(default=None, description="Language code for speech synthesis")
    number_pronunciation_language: Optional[str] = Field(default=None)
    math_notation: Optional[bool] = Field(default=None)
    pronunciation_dicts: Optional[List[str]] = Field(default=None)
    session_id: Optional[str] = Field(default=None)
    request_id: Optional[str] = Field(default=None)
    additional_params: Optional[Dict[str, Any]] = Field(default=None)
    skip_patterns: Optional[List[int]] = Field(default=None)


class SmallestAITTS(SmallestAITTSOptions, BaseTTS):
    """Smallest AI streaming text-to-speech provider."""

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["api_key"] = self.api_key
        for name in (
            "url",
            "model",
            "voice_id",
            "sample_rate",
            "speed",
            "language",
            "number_pronunciation_language",
            "math_notation",
            "pronunciation_dicts",
            "session_id",
            "request_id",
        ):
            value = getattr(self, name)
            if value is not None:
                params[name] = value
        result: Dict[str, Any] = {"vendor": "smallestai", "params": params}
        if self.skip_patterns is not None:
            result["skip_patterns"] = self.skip_patterns
        return result
