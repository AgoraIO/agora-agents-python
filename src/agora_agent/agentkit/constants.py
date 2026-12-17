"""
Type-safe constants for agent configuration values.
Use these instead of raw strings to avoid typos and get IDE autocomplete.
"""

from typing import Literal


class CredentialMode:
    MANAGED = "managed"
    BYOK = "byok"

# Data channel: "rtm" | "datastream"
class DataChannel:
    RTM = "rtm"
    DATASTREAM = "datastream"

AudioScenarioValue = Literal["aiserver", "chorus"]


class AudioScenario:
    CHORUS: AudioScenarioValue = "chorus"
    AISERVER: AudioScenarioValue = "aiserver"


# Silence action when timeout elapses: "speak" | "think"
class SilenceActionValues:
    SPEAK = "speak"
    THINK = "think"


# SAL mode: "locking" | "recognition"
# (Use for sal.sal_mode — avoids shadowing SalMode type)
class SalModeValues:
    LOCKING = "locking"
    RECOGNITION = "recognition"


# Geofence area: "GLOBAL" | "NORTH_AMERICA" | "EUROPE" | "ASIA" | "INDIA" | "JAPAN"
class GeofenceArea:
    GLOBAL = "GLOBAL"
    NORTH_AMERICA = "NORTH_AMERICA"
    EUROPE = "EUROPE"
    ASIA = "ASIA"
    INDIA = "INDIA"
    JAPAN = "JAPAN"


# Geofence exclude area (when area is GLOBAL)
class GeofenceExcludeArea:
    NORTH_AMERICA = "NORTH_AMERICA"
    EUROPE = "EUROPE"
    ASIA = "ASIA"
    INDIA = "INDIA"
    JAPAN = "JAPAN"


# Filler word selection rule: "shuffle" | "round_robin"
class FillerWordsSelectionRule:
    SHUFFLE = "shuffle"
    ROUND_ROBIN = "round_robin"


class SpeakPriority:
    INTERRUPT = "INTERRUPT"
    APPEND = "APPEND"
    IGNORE = "IGNORE"


SpeakPriorityInterrupt = SpeakPriority.INTERRUPT
SpeakPriorityAppend = SpeakPriority.APPEND
SpeakPriorityIgnore = SpeakPriority.IGNORE


class MllmTurnDetectionMode:
    AGORA_VAD = "agora_vad"
    SERVER_VAD = "server_vad"
    SEMANTIC_VAD = "semantic_vad"


MllmTurnDetectionModeAgoraVad = MllmTurnDetectionMode.AGORA_VAD
MllmTurnDetectionModeServerVad = MllmTurnDetectionMode.SERVER_VAD
MllmTurnDetectionModeSemanticVad = MllmTurnDetectionMode.SEMANTIC_VAD


# Think action value constants (match Fern wire values)
ThinkOnListeningActionInject = "inject"
ThinkOnListeningActionInterrupt = "interrupt"
ThinkOnListeningActionIgnore = "ignore"
ThinkOnThinkingActionInterrupt = "interrupt"
ThinkOnThinkingActionIgnore = "ignore"
ThinkOnSpeakingActionInterrupt = "interrupt"
ThinkOnSpeakingActionIgnore = "ignore"
