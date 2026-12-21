"""Generated wire types from root openapi.json; constraints live in the shared contract."""
from __future__ import annotations

from typing import Any, Dict, List, Union

from typing_extensions import Literal, Required, TypedDict


class AgentDeleteResponse(TypedDict, total=False):
    deleted: Required[Literal[True]]

class AgentListData(TypedDict, total=False):
    count: Required[int]
    list: Required[List[AgentListItem]]

class AgentListItem(TypedDict, total=False):
    agent_id: Required[str]
    agent_name: Required[str]
    create_ts: Required[int]
    update_ts: Required[int]

class AgentListResponse(TypedDict, total=False):
    data: Required[AgentListData]
    has_more: Required[bool]
    next_cursor: Required[Union[str, None]]

class AgentResponse(TypedDict, total=False):
    agent_id: Required[str]
    create_ts: Required[int]
    update_ts: Required[int]
    agent_name: Required[str]
    instructions: Union[str, None]
    messages: Union[List[Message], None]
    greeting: Union[TextGreeting, None]
    variables: Union[Dict[str, VariableDefinition], None]
    pipeline: Union[Union[ResolvedCascadedPipeline, ResolvedRealtimePipeline], None]
    filler_words: Union[FillerWords, None]

class AsrInput(TypedDict, total=False):
    credential: Union[Union[ManagedCredential, PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[JSONObject, None]
    url: Union[str, None]
    model: Union[str, None]
    language: Union[str, None]

class AvatarInput(TypedDict, total=False):
    credential: Union[Union[ManagedCredential, PublicByokCredential], None]
    vendor: Union[AvatarVendor, None]
    params: Union[JSONObject, None]
    enabled: Union[bool, None]

class CallPolicy(TypedDict, total=False):
    max_ring_duration_ms: Union[int, None]
    max_call_duration_ms: Union[int, None]
    max_silence_duration_ms: Union[int, None]
    end_call: Union[SessionEndCallPolicy, None]
    transfer_enabled: bool
    transfer: Union[List[TransferRule], None]

class CallingDay(TypedDict, total=False):
    weekday: Required[Literal['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']]
    ranges: Required[List[TimeRange]]

class CampaignCallPolicy(TypedDict, total=False):
    max_ring_duration_ms: Union[int, None]
    max_call_duration_ms: Union[int, None]
    max_silence_duration_ms: Union[int, None]
    end_call: Union[CampaignEndCallPolicy, None]
    transfer_enabled: bool
    transfer: Union[List[TransferRule], None]

class CampaignCounts(TypedDict, total=False):
    contacts: int
    pending: int
    calling: int
    completed: int
    failed: int
    canceled: int

class CampaignCreate(TypedDict, total=False):
    name: Required[str]
    agent_id: Required[str]
    transport: Required[CampaignTransport]
    contacts: Required[List[ContactInput]]
    lifecycle: CampaignLifecycle
    pacing: Pacing
    schedule: Required[Union[ImmediateSchedule, ScheduledSchedule]]
    data_policy: DataPolicy

class CampaignDeleteResponse(TypedDict, total=False):
    deleted: Required[Literal[True]]

class CampaignEndCallPolicy(TypedDict, total=False):
    on_user_request: bool
    on_ai_assistant: bool
    on_voicemail: bool

class CampaignFailure(TypedDict, total=False):
    code: Required[str]
    provider: Union[str, None]
    message: Required[str]
    ts: Required[int]

class CampaignLifecycle(TypedDict, total=False):
    idle_timeout_ms: int
    max_duration_ms: int
    graceful_stop: GracefulStop

class CampaignListData(TypedDict, total=False):
    count: Required[int]
    list: Required[List[CampaignResponse]]

class CampaignListResponse(TypedDict, total=False):
    data: Required[CampaignListData]
    has_more: Required[bool]
    next_cursor: Required[Union[str, None]]

class CampaignPatch(TypedDict, total=False):
    lifecycle: Union[CampaignLifecycle, None]
    pacing: Union[PacingPatch, None]
    schedule: Union[Union[ImmediateSchedule, ScheduledSchedule], None]
    transport: Union[CampaignTransportPatch, None]

class CampaignResponse(TypedDict, total=False):
    campaign_id: str
    name: str
    status: Literal['scheduled', 'running', 'paused', 'completed', 'canceled', 'failed']
    agent_id: str
    transport: CampaignTransportResponse
    lifecycle: CampaignLifecycle
    schedule: Union[ImmediateSchedule, ScheduledSchedule]
    counts: CampaignCounts
    create_ts: int
    start_ts: Union[int, None]
    complete_ts: Union[int, None]
    failure: Union[CampaignFailure, None]

CampaignTransport = TypedDict('CampaignTransport', {'type': Required["Literal['telephony']"], 'from': Required['Union[str, List[str]]'], 'call_policy': 'Union[CampaignCallPolicy, None]'}, total=False)

class CampaignTransportPatch(TypedDict, total=False):
    call_policy: Union[CampaignCallPolicy, None]

CampaignTransportResponse = TypedDict('CampaignTransportResponse', {'type': "Literal['telephony']", 'from': 'List[str]', 'call_policy': 'Union[CampaignCallPolicy, None]'}, total=False)

class CampaignVoicemailPolicy(TypedDict, total=False):
    mode: Required[Literal['continue', 'hangup']]

class CascadedPipelineInput(TypedDict, total=False):
    mode: Required[Literal['cascaded']]
    avatar: Union[AvatarInput, None]
    turn_detection: Union[TurnDetection, None]
    asr: Union[AsrInput, None]
    tts: Union[TtsInput, None]
    llm: Union[LlmInput, None]
    silence_config: Union[SilenceConfig, None]

class ContactInput(TypedDict, total=False):
    phone: Required[str]
    values: Dict[str, Union[str, int, float, bool]]

class DataPolicy(TypedDict, total=False):
    retention: Literal['30_days', 'none']

class DisabledInterruption(TypedDict, total=False):
    mode: Required[Literal['off']]
    when_off: Literal['append', 'ignore']

class ErrorResponse(TypedDict, total=False):
    detail: Required[str]
    reason: Required[ErrorReason]

class FillerTrigger(TypedDict, total=False):
    mode: Required[Literal['fixed_time']]
    response_wait_ms: Required[int]

class FillerWords(TypedDict, total=False):
    enabled: Union[bool, None]
    trigger: Union[FillerTrigger, None]
    content: Union[Union[StaticFillerContent, GeneratedFillerContent], None]

class FunctionTool(TypedDict, total=False):
    type: Required[Literal['function']]
    name: Required[str]
    description: Required[str]
    parameters: Required[JSONObject]
    execution: Required[ToolExecution]
    server: Required[ToolServer]

class GeneratedFillerContent(TypedDict, total=False):
    mode: Required[Literal['generated']]
    instructions: Required[str]
    fallback_strategy: Union[Literal['static'], None]

class GracefulStop(TypedDict, total=False):
    enabled: bool
    timeout_ms: int

class ImmediateSchedule(TypedDict, total=False):
    mode: Required[Literal['immediate']]
    timezone: str
    days: List[CallingDay]

class InboundCallPolicy(TypedDict, total=False):
    max_call_duration_ms: Union[int, None]
    max_silence_duration_ms: Union[int, None]
    end_call: Union[InboundEndCallPolicy, None]
    transfer_enabled: bool
    transfer: Union[List[TransferRule], None]

class InboundInput(TypedDict, total=False):
    agent_id: Required[Union[str, None]]
    call_policy: Union[InboundCallPolicy, None]

class InboundOutput(TypedDict, total=False):
    agent_id: Required[Union[str, None]]
    call_policy: Union[InboundCallPolicy, None]

class KeywordInterruption(TypedDict, total=False):
    mode: Required[Literal['keywords']]
    keywords: Required[List[str]]

class Lifecycle(TypedDict, total=False):
    idle_timeout_ms: int
    max_duration_ms: int
    graceful_stop: Union[GracefulStop, None]

class LlmInput(TypedDict, total=False):
    mcp_servers: Union[List[McpServer], None]
    tools: Union[List[FunctionTool], None]
    credential: Union[Union[ManagedCredential, PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[JSONObject, None]
    url: Union[str, None]
    style: Union[str, None]
    model: Union[str, None]
    headers: Union[Dict[str, str], None]
    input_modalities: Union[List[str], None]
    output_modalities: Union[List[str], None]
    max_history: Union[int, None]
    failure_message: Union[str, None]

class ManagedCredential(TypedDict, total=False):
    mode: Required[Literal['managed']]

class ManualTurnBoundary(TypedDict, total=False):
    type: Required[Literal['manual']]

class McpServer(TypedDict, total=False):
    name: Required[str]
    endpoint: Required[str]
    transport: Required[Literal['streamable_http']]
    headers: Union[Dict[str, str], None]
    allowed_tools: Union[List[str], None]
    timeout_ms: Union[int, None]

class Message(TypedDict, total=False):
    role: Required[Literal['system', 'user', 'assistant']]
    content: Required[str]

class NumberCreate(TypedDict, total=False):
    number: Required[str]
    description: Union[str, None]
    sip_trunk: Required[SipTrunkInput]
    inbound: Union[InboundInput, None]

class NumberDeleteResponse(TypedDict, total=False):
    deleted: Required[Literal[True]]

class NumberListData(TypedDict, total=False):
    count: Required[int]
    list: Required[List[NumberResponse]]

class NumberListResponse(TypedDict, total=False):
    data: Required[NumberListData]
    has_more: Required[bool]
    next_cursor: Required[Union[str, None]]

class NumberPatch(TypedDict, total=False):
    number: Union[str, None]
    description: Union[str, None]
    sip_trunk: Union[SipTrunkInput, None]
    inbound: Union[InboundInput, None]

class NumberResponse(TypedDict, total=False):
    number_id: str
    number: str
    description: Union[str, None]
    sip_trunk: Union[SipTrunkOutput, None]
    inbound: Union[InboundOutput, None]
    create_ts: int

class Pacing(TypedDict, total=False):
    max_concurrent: int
    max_calls_per_second: Union[int, None]

class PacingPatch(TypedDict, total=False):
    max_concurrent: Union[int, None]
    max_calls_per_second: Union[int, None]

class PublicAgentInput(TypedDict, total=False):
    instructions: Union[str, None]
    messages: Union[List[Message], None]
    greeting: Union[TextGreeting, None]
    variables: Union[Dict[str, VariableDefinition], None]
    pipeline: Union[CascadedPipelineInput, RealtimePipeline]
    filler_words: Union[FillerWords, None]

class PublicByokCredential(TypedDict, total=False):
    mode: Required[Literal['byok']]
    fields: Dict[str, str]

class PublicEphemeralSessionCreate(TypedDict, total=False):
    agent: Required[PublicAgentInput]
    values: Union[Dict[str, Union[str, int, float, bool]], None]
    labels: Union[Dict[str, str], None]
    transport: Required[Union[RtcTransport, TelephonyTransport]]
    lifecycle: Union[Lifecycle, None]
    data_policy: Union[DataPolicy, None]

class ResolvedAsr(TypedDict, total=False):
    credential: Union[ResolvedCredential, None]
    url: Union[str, None]
    vendor: Union[str, None]
    model: Union[str, None]
    language: Union[str, None]
    params: Union[Dict[str, JsonValue], None]

class ResolvedAvatar(TypedDict, total=False):
    enabled: Union[bool, None]
    credential: Union[ResolvedCredential, None]
    vendor: Union[str, None]
    params: Union[Dict[str, JsonValue], None]

class ResolvedCascadedPipeline(TypedDict, total=False):
    mode: Required[Literal['cascaded']]
    avatar: Union[ResolvedAvatar, None]
    turn_detection: Union[TurnDetection, None]
    asr: Union[ResolvedAsr, None]
    tts: Union[ResolvedTts, None]
    llm: Union[ResolvedLlm, None]
    silence_config: Union[SilenceConfig, None]

class ResolvedCredential(TypedDict, total=False):
    mode: Required[Literal['managed', 'byok']]

class ResolvedLlm(TypedDict, total=False):
    credential: Union[ResolvedCredential, None]
    url: Union[str, None]
    vendor: Union[str, None]
    style: Union[str, None]
    model: Union[str, None]
    params: Union[Dict[str, JsonValue], None]
    input_modalities: Union[List[str], None]
    output_modalities: Union[List[str], None]
    max_history: Union[int, None]
    failure_message: Union[str, None]
    mcp_servers: Union[List[McpServer], None]
    tools: Union[List[FunctionTool], None]

class ResolvedTts(TypedDict, total=False):
    credential: Union[ResolvedCredential, None]
    url: Union[str, None]
    vendor: Union[str, None]
    model: Union[str, None]
    params: Union[Dict[str, JsonValue], None]
    skip_patterns: Union[List[str], None]

class RtcEncryption(TypedDict, total=False):
    mode: Required[Literal['aes_128_xts', 'aes_128_ecb', 'aes_256_xts', 'sm4_128_ecb', 'aes_128_gcm', 'aes_256_gcm', 'aes_128_gcm2', 'aes_256_gcm2']]
    key: Required[str]
    salt: Union[str, None]

class RtcTransport(TypedDict, total=False):
    type: Required[Literal['rtc']]
    channel: Required[str]
    token: Union[str, None]
    uid: Union[str, int]
    subscribe_uids: Required[List[Union[str, int]]]
    encryption: Union[RtcEncryption, None]
    audio_scenario: Literal['aiserver', 'chorus']

class ScheduledSchedule(TypedDict, total=False):
    mode: Required[Literal['scheduled']]
    timezone: Required[str]
    start: Required[str]
    end: Required[str]
    days: List[CallingDay]

class SecretCreate(TypedDict, total=False):
    name: Required[str]
    secrets: Required[Dict[str, str]]

class SecretDeleted(TypedDict, total=False):
    deleted: Required[Literal[True]]

class SecretKey(TypedDict, total=False):
    key: Required[str]
    create_ts: int
    update_ts: int

class SecretKeyWrite(TypedDict, total=False):
    value: Required[str]

class SecretList(TypedDict, total=False):
    data: Required[SecretPage]
    has_more: Required[bool]
    next_cursor: Required[Union[str, None]]

class SecretPage(TypedDict, total=False):
    count: Required[int]
    list: Required[List[SecretSet]]

class SecretReplace(TypedDict, total=False):
    secrets: Required[Dict[str, str]]

class SecretSet(TypedDict, total=False):
    name: Required[str]
    keys: Required[List[Union[str, SecretKey]]]
    create_ts: Required[int]
    update_ts: Required[int]

class SecretUpdate(TypedDict, total=False):
    secrets: Required[Dict[str, Union[str, None]]]

class SemanticTurnEnd(TypedDict, total=False):
    type: Required[Literal['semantic']]
    silence_duration_ms: Union[int, None]
    max_wait_ms: Union[int, Literal[-1], None]
    pause_state_enabled: Union[bool, None]

class SemanticTurnStart(TypedDict, total=False):
    type: Required[Literal['semantic']]
    interrupt_duration_ms: Union[int, None]
    speaking_interrupt_duration_ms: Union[int, None]
    prefix_padding_ms: Union[int, None]

class SessionAgentOverridesPatch(TypedDict, total=False):
    messages: List[Message]
    pipeline: SessionPipelinePatch

class SessionAgentPatch(TypedDict, total=False):
    overrides: SessionAgentOverridesPatch

class SessionCreate(TypedDict, total=False):
    agent_id: Required[str]
    values: Union[Dict[str, Union[str, int, float, bool]], None]
    labels: Union[Dict[str, str], None]
    transport: Required[Union[RtcTransport, TelephonyTransport]]
    lifecycle: Union[Lifecycle, None]
    data_policy: Union[DataPolicy, None]

class SessionData(TypedDict, total=False):
    count: Required[int]
    list: Required[List[SessionSummary]]

class SessionList(TypedDict, total=False):
    data: Required[SessionData]
    has_more: Required[bool]
    next_cursor: Required[Union[str, None]]

class SessionModulePatch(TypedDict, total=False):
    params: Dict[str, JsonValue]

class SessionPatch(TypedDict, total=False):
    transport: SessionTransportPatch
    agent: SessionAgentPatch

class SessionPipelinePatch(TypedDict, total=False):
    llm: SessionModulePatch
    mllm: Dict[str, Any]

class SessionResponse(TypedDict, total=False):
    agent_session_id: Required[str]
    agent_name: str
    agent_id: Union[str, None]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]
    stop_ts: Required[Union[int, None]]
    labels: Union[Dict[str, str], None]
    failure: Required[Union[Failure, None]]
    analysis: Union[SessionAnalysis, None]

class SessionStartResponse(TypedDict, total=False):
    agent_session_id: Required[str]
    agent_name: str
    agent_id: Union[str, None]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]
    stop_ts: Required[Union[int, None]]
    labels: Union[Dict[str, str], None]
    failure: Required[Union[Failure, None]]

class SessionStopResponse(TypedDict, total=False):
    agent_session_id: Required[str]
    agent_name: str
    agent_id: Union[str, None]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]
    stop_ts: Required[Union[int, None]]
    labels: Union[Dict[str, str], None]
    failure: Required[Union[Failure, None]]

class SessionSummary(TypedDict, total=False):
    agent_session_id: Required[str]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]

class SessionTransportPatch(TypedDict, total=False):
    token: Required[str]

class SessionUpdateResponse(TypedDict, total=False):
    agent_session_id: Required[str]
    agent_name: str
    agent_id: Union[str, None]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]
    stop_ts: Required[Union[int, None]]
    labels: Union[Dict[str, str], None]
    failure: Required[Union[Failure, None]]

class SilenceConfig(TypedDict, total=False):
    enabled: Required[bool]
    timeout_ms: Required[int]
    action: Required[Literal['speak', 'think']]
    content: Required[str]

class SipAuth(TypedDict, total=False):
    username: Required[str]
    password: Required[str]

class SipTrunkInput(TypedDict, total=False):
    name: Union[str, None]
    hostname: Required[str]
    port: Union[int, None]
    transport: Literal['udp', 'tcp', 'tls']
    auth: Union[SipAuth, None]
    allowed_ips: Union[List[str], None]

class SipTrunkOutput(TypedDict, total=False):
    name: Union[str, None]
    hostname: str
    port: int
    transport: Literal['udp', 'tcp', 'tls']
    allowed_ips: Union[List[str], None]

class SpeechInterruption(TypedDict, total=False):
    mode: Required[Literal['start_of_speech']]

class StaticFillerContent(TypedDict, total=False):
    mode: Required[Literal['static']]
    phrases: Required[List[str]]
    selection_rule: Literal['shuffle', 'round_robin']

TelephonyTransport = TypedDict('TelephonyTransport', {'type': Required["Literal['telephony']"], 'from': Required['str'], 'to': Required['str'], 'call_policy': 'Union[CallPolicy, None]'}, total=False)

class TextGreeting(TypedDict, total=False):
    mode: Required[Literal['text']]
    on: Literal['each_join', 'first_join']
    delay_ms: int
    text: Required[str]

class TimeRange(TypedDict, total=False):
    start: Required[str]
    end: Required[str]

class ToolExecution(TypedDict, total=False):
    mode: Required[Literal['sync']]

class ToolServer(TypedDict, total=False):
    method: Required[Literal['GET', 'POST']]
    url: Required[str]
    headers: Union[Dict[str, str], None]
    body: Union[JSONObject, None]
    timeout_ms: Union[int, None]

class TtsInput(TypedDict, total=False):
    skip_patterns: Union[List[SkipPattern], None]
    credential: Union[Union[ManagedCredential, PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[JSONObject, None]
    url: Union[str, None]
    headers: Union[Dict[str, str], None]

class TurnDetection(TypedDict, total=False):
    speech_threshold: Union[float, int, None]
    start_of_speech: Union[Union[SemanticTurnStart, VadTurnStart, ManualTurnBoundary], None]
    end_of_speech: Union[Union[SemanticTurnEnd, VadTurnEnd, ManualTurnBoundary], None]
    interruption: Union[Union[SpeechInterruption, KeywordInterruption, DisabledInterruption], None]

class VadTurnEnd(TypedDict, total=False):
    type: Required[Literal['vad']]
    silence_duration_ms: Union[int, None]

class VadTurnStart(TypedDict, total=False):
    type: Required[Literal['vad']]
    interrupt_duration_ms: Union[int, None]
    speaking_interrupt_duration_ms: Union[int, None]
    prefix_padding_ms: Union[int, None]

class VariableDefinition(TypedDict, total=False):
    type: Required[Literal['str', 'int', 'float', 'bool', 'date', 'datetime']]
    required: bool
    options: Union[List[Union[str, int, float, bool]], None]
    extract: bool
    description: Union[str, None]

class VoicemailPolicy(TypedDict, total=False):
    mode: Required[Literal['continue', 'hangup']]

class AgentRequest_AgentCreateInput(TypedDict, total=False):
    agent_name: Required[str]
    instructions: Union[str, None]
    messages: Union[List[AgentRequest_Message], None]
    greeting: Union[AgentRequest_TextGreeting, None]
    variables: Union[Dict[str, AgentRequest_VariableDefinition], None]
    pipeline: Union[AgentRequest_CascadedPipelineInput, AgentRequest_RealtimePipeline]
    filler_words: Union[AgentRequest_FillerWords, None]

class AgentRequest_AgentPatch(TypedDict, total=False):
    agent_name: Union[str, None]
    instructions: Union[str, None]
    messages: Union[List[AgentRequest_Message], None]
    greeting: Union[AgentRequest_GreetingPatch, None]
    variables: Union[Dict[str, Union[AgentRequest_VariableDefinitionPatch, None]], None]
    pipeline: AgentRequest_CascadedPipelinePatch
    filler_words: Union[AgentRequest_FillerWordsPatch, None]

class AgentRequest_AsrInput(TypedDict, total=False):
    credential: Union[Union[AgentRequest_ManagedCredential, AgentRequest_PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    model: Union[str, None]
    language: Union[str, None]

class AgentRequest_AsrPatch(TypedDict, total=False):
    credential: Union[AgentRequest_PublicCredentialPatch, None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    model: Union[str, None]
    language: Union[str, None]

class AgentRequest_AvatarInput(TypedDict, total=False):
    credential: Union[Union[AgentRequest_ManagedCredential, AgentRequest_PublicByokCredential], None]
    vendor: Union[AgentRequest_AvatarVendor, None]
    params: Union[AgentRequest_JSONObject, None]
    enabled: Union[bool, None]

class AgentRequest_AvatarPatch(TypedDict, total=False):
    credential: Union[AgentRequest_PublicCredentialPatch, None]
    vendor: Union[AgentRequest_AvatarVendor, None]
    params: Union[AgentRequest_JSONObject, None]
    enabled: Union[bool, None]

class AgentRequest_CascadedPipelineInput(TypedDict, total=False):
    mode: Required[Literal['cascaded']]
    avatar: Union[AgentRequest_AvatarInput, None]
    turn_detection: Union[AgentRequest_TurnDetection, None]
    asr: Union[AgentRequest_AsrInput, None]
    tts: Union[AgentRequest_TtsInput, None]
    llm: Union[AgentRequest_LlmInput, None]
    silence_config: Union[AgentRequest_SilenceConfig, None]

class AgentRequest_CascadedPipelinePatch(TypedDict, total=False):
    mode: Literal['cascaded', 'realtime']
    avatar: Union[AgentRequest_AvatarPatch, None]
    turn_detection: Union[AgentRequest_CascadedTurnDetectionPatch, RealtimeTurnDetection, None]
    asr: Union[AgentRequest_AsrPatch, None]
    tts: Union[AgentRequest_TtsPatch, None]
    llm: Union[AgentRequest_LlmPatch, None]
    silence_config: Union[AgentRequest_SilenceConfigPatch, None]
    mllm: Union[Dict[str, Any], None]

class AgentRequest_CascadedTurnDetectionPatch(TypedDict, total=False):
    speech_threshold: Union[float, int, None]
    start_of_speech: Union[AgentRequest_TurnBoundaryPatch, None]
    end_of_speech: Union[AgentRequest_TurnBoundaryPatch, None]
    interruption: Union[AgentRequest_InterruptionPatch, None]

class AgentRequest_DisabledInterruption(TypedDict, total=False):
    mode: Required[Literal['off']]
    when_off: Literal['append', 'ignore']

class AgentRequest_FillerContentPatch(TypedDict, total=False):
    mode: Union[Literal['static', 'generated'], None]
    phrases: Union[List[str], None]
    selection_rule: Union[Literal['shuffle', 'round_robin'], None]
    instructions: Union[str, None]
    fallback_strategy: Union[Literal['static'], None]

class AgentRequest_FillerTrigger(TypedDict, total=False):
    mode: Required[Literal['fixed_time']]
    response_wait_ms: Required[int]

class AgentRequest_FillerTriggerPatch(TypedDict, total=False):
    mode: Union[Literal['fixed_time'], None]
    response_wait_ms: Union[int, None]

class AgentRequest_FillerWords(TypedDict, total=False):
    enabled: Union[bool, None]
    trigger: Union[AgentRequest_FillerTrigger, None]
    content: Union[Union[AgentRequest_StaticFillerContent, AgentRequest_GeneratedFillerContent], None]

class AgentRequest_FillerWordsPatch(TypedDict, total=False):
    enabled: Union[bool, None]
    trigger: Union[AgentRequest_FillerTriggerPatch, None]
    content: Union[AgentRequest_FillerContentPatch, None]

class AgentRequest_FunctionTool(TypedDict, total=False):
    type: Required[Literal['function']]
    name: Required[str]
    description: Required[str]
    parameters: Required[AgentRequest_JSONObject]
    execution: Required[AgentRequest_ToolExecution]
    server: Required[AgentRequest_ToolServer]

class AgentRequest_GeneratedFillerContent(TypedDict, total=False):
    mode: Required[Literal['generated']]
    instructions: Required[str]
    fallback_strategy: Union[Literal['static'], None]

class AgentRequest_GreetingPatch(TypedDict, total=False):
    mode: Union[Literal['text'], None]
    on: Union[Literal['each_join', 'first_join'], None]
    delay_ms: Union[int, None]
    text: Union[str, None]

class AgentRequest_InterruptionPatch(TypedDict, total=False):
    mode: Union[Literal['start_of_speech', 'keywords', 'off'], None]
    keywords: Union[List[str], None]
    when_off: Union[Literal['append', 'ignore'], None]

class AgentRequest_KeywordInterruption(TypedDict, total=False):
    mode: Required[Literal['keywords']]
    keywords: Required[List[str]]

class AgentRequest_LlmInput(TypedDict, total=False):
    mcp_servers: Union[List[AgentRequest_McpServer], None]
    tools: Union[List[AgentRequest_FunctionTool], None]
    credential: Union[Union[AgentRequest_ManagedCredential, AgentRequest_PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    style: Union[str, None]
    model: Union[str, None]
    headers: Union[Dict[str, str], None]
    input_modalities: Union[List[str], None]
    output_modalities: Union[List[str], None]
    max_history: Union[int, None]
    failure_message: Union[str, None]

class AgentRequest_LlmPatch(TypedDict, total=False):
    mcp_servers: Union[List[AgentRequest_McpServer], None]
    tools: Union[List[AgentRequest_FunctionTool], None]
    credential: Union[AgentRequest_PublicCredentialPatch, None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    style: Union[str, None]
    model: Union[str, None]
    headers: Union[Dict[str, str], None]
    input_modalities: Union[List[str], None]
    output_modalities: Union[List[str], None]
    max_history: Union[int, None]
    failure_message: Union[str, None]

class AgentRequest_ManagedCredential(TypedDict, total=False):
    mode: Required[Literal['managed']]

class AgentRequest_ManualTurnBoundary(TypedDict, total=False):
    type: Required[Literal['manual']]

class AgentRequest_McpServer(TypedDict, total=False):
    name: Required[str]
    endpoint: Required[str]
    transport: Required[Literal['streamable_http']]
    headers: Union[Dict[str, str], None]
    allowed_tools: Union[List[str], None]
    timeout_ms: Union[int, None]

class AgentRequest_Message(TypedDict, total=False):
    role: Required[Literal['system', 'user', 'assistant']]
    content: Required[str]

class AgentRequest_PublicByokCredential(TypedDict, total=False):
    mode: Required[Literal['byok']]
    fields: Required[Dict[str, str]]

class AgentRequest_PublicCredentialPatch(TypedDict, total=False):
    mode: Union[Literal['managed', 'byok'], None]
    fields: Union[Dict[str, Union[str, None]], None]

class AgentRequest_SemanticTurnEnd(TypedDict, total=False):
    type: Required[Literal['semantic']]
    silence_duration_ms: Union[int, None]
    max_wait_ms: Union[int, Literal[-1], None]
    pause_state_enabled: Union[bool, None]

class AgentRequest_SemanticTurnStart(TypedDict, total=False):
    type: Required[Literal['semantic']]
    interrupt_duration_ms: Union[int, None]
    speaking_interrupt_duration_ms: Union[int, None]
    prefix_padding_ms: Union[int, None]

class AgentRequest_SilenceConfig(TypedDict, total=False):
    enabled: Required[bool]
    timeout_ms: Required[int]
    action: Required[Literal['speak', 'think']]
    content: Required[str]

class AgentRequest_SilenceConfigPatch(TypedDict, total=False):
    enabled: Union[bool, None]
    timeout_ms: Union[int, None]
    action: Union[Literal['speak', 'think'], None]
    content: Union[str, None]

class AgentRequest_SpeechInterruption(TypedDict, total=False):
    mode: Required[Literal['start_of_speech']]

class AgentRequest_StaticFillerContent(TypedDict, total=False):
    mode: Required[Literal['static']]
    phrases: Required[List[str]]
    selection_rule: Literal['shuffle', 'round_robin']

class AgentRequest_TextGreeting(TypedDict, total=False):
    mode: Required[Literal['text']]
    on: Literal['each_join', 'first_join']
    delay_ms: int
    text: Required[str]

class AgentRequest_ToolExecution(TypedDict, total=False):
    mode: Required[Literal['sync']]

class AgentRequest_ToolServer(TypedDict, total=False):
    method: Required[Literal['GET', 'POST']]
    url: Required[str]
    headers: Union[Dict[str, str], None]
    body: Union[AgentRequest_JSONObject, None]
    timeout_ms: Union[int, None]

class AgentRequest_TtsInput(TypedDict, total=False):
    skip_patterns: Union[List[AgentRequest_SkipPattern], None]
    credential: Union[Union[AgentRequest_ManagedCredential, AgentRequest_PublicByokCredential], None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    headers: Union[Dict[str, str], None]

class AgentRequest_TtsPatch(TypedDict, total=False):
    skip_patterns: Union[List[AgentRequest_SkipPattern], None]
    credential: Union[AgentRequest_PublicCredentialPatch, None]
    vendor: Union[str, None]
    params: Union[AgentRequest_JSONObject, None]
    url: Union[str, None]
    headers: Union[Dict[str, str], None]

class AgentRequest_TurnBoundaryPatch(TypedDict, total=False):
    type: Union[Literal['semantic', 'vad', 'manual'], None]
    interrupt_duration_ms: Union[int, None]
    speaking_interrupt_duration_ms: Union[int, None]
    prefix_padding_ms: Union[int, None]
    silence_duration_ms: Union[int, None]
    max_wait_ms: Union[int, Literal[-1], None]
    pause_state_enabled: Union[bool, None]

class AgentRequest_TurnDetection(TypedDict, total=False):
    speech_threshold: Union[float, int, None]
    start_of_speech: Union[Union[AgentRequest_SemanticTurnStart, AgentRequest_VadTurnStart, AgentRequest_ManualTurnBoundary], None]
    end_of_speech: Union[Union[AgentRequest_SemanticTurnEnd, AgentRequest_VadTurnEnd, AgentRequest_ManualTurnBoundary], None]
    interruption: Union[Union[AgentRequest_SpeechInterruption, AgentRequest_KeywordInterruption, AgentRequest_DisabledInterruption], None]

class AgentRequest_VadTurnEnd(TypedDict, total=False):
    type: Required[Literal['vad']]
    silence_duration_ms: Union[int, None]

class AgentRequest_VadTurnStart(TypedDict, total=False):
    type: Required[Literal['vad']]
    interrupt_duration_ms: Union[int, None]
    speaking_interrupt_duration_ms: Union[int, None]
    prefix_padding_ms: Union[int, None]

class AgentRequest_VariableDefinition(TypedDict, total=False):
    type: Required[Literal['str', 'int', 'float', 'bool', 'date', 'datetime']]
    required: bool
    options: Union[List[Union[str, int, float, bool]], None]
    extract: bool
    description: Union[str, None]

class AgentRequest_VariableDefinitionPatch(TypedDict, total=False):
    type: Union[Literal['str', 'int', 'float', 'bool', 'date', 'datetime'], None]
    required: Union[bool, None]
    options: Union[List[Union[str, int, float, bool]], None]
    extract: Union[bool, None]
    description: Union[str, None]

class SessionEndCallPolicy(TypedDict, total=False):
    on_user_request: bool
    on_ai_assistant: bool
    on_voicemail: bool

class InboundEndCallPolicy(TypedDict, total=False):
    on_user_request: bool
    on_voicemail: bool
    on_ai_assistant: bool

class SessionAnalysis(TypedDict, total=False):
    status: Required[Literal['pending', 'completed', 'failed', 'skipped']]
    skip_reason: Required[Union[Literal['no_user_turns', 'retention_none'], None]]
    complete_ts: Required[Union[int, None]]
    result: Required[Union[Dict[str, Union[str, int, float, bool, None]], None]]
    error: Required[Union[str, None]]

class RealtimeServerVad(TypedDict, total=False):
    type: Required[Literal['server_vad']]
    threshold: float
    prefix_padding_ms: int
    silence_duration_ms: int
    idle_timeout_ms: int
    start_of_speech_sensitivity: Literal['high', 'low']
    end_of_speech_sensitivity: Literal['high', 'low']

class RealtimeSemanticVad(TypedDict, total=False):
    type: Required[Literal['semantic_vad']]
    eagerness: Literal['auto', 'low', 'medium', 'high']

class RealtimeAgoraVad(TypedDict, total=False):
    type: Required[Literal['agora_vad']]
    threshold: float
    interrupt_duration_ms: int
    speaking_interrupt_duration_ms: int
    prefix_padding_ms: int
    silence_duration_ms: int

class MllmParams(TypedDict, total=False):
    voice: str
    language: str
    input_audio_transcription: MllmInputAudioTranscription
    transcribe_user: bool
    transcribe_agent: bool
    transcription_mode: str
    thinking_level: str
    media_resolution: str
    affective_dialog: bool
    proactive_audio: bool
    temperature: float
    speed: float
    max_tokens: int
    max_output_tokens: Union[int, Literal['inf']]
    sample_rate: int
    project_id: str
    location: str
    translate_to: str
    echo_target_language: bool
    http_options: MllmHttpOptions

class Mllm(TypedDict, total=False):
    vendor: Required[Literal['openai', 'azure', 'gemini', 'vertexai', 'openai_gpt_live', 'xai']]
    model: str
    credential: Required[PublicByokCredential]
    url: str
    headers: Union[Dict[str, str], None]
    max_history: Union[int, None]
    params: MllmParams
    input_modalities: List[Literal['text', 'audio']]
    output_modalities: List[Literal['text', 'audio']]
    tools: List[FunctionTool]
    mcp_servers: List[McpServer]

class RealtimePipeline(TypedDict, total=False):
    mode: Required[Literal['realtime']]
    mllm: Required[Mllm]
    turn_detection: Union[RealtimeTurnDetection, None]
    silence_config: Union[SilenceConfig, None]
    avatar: Union[AvatarInput, None]

class AgentRequest_Mllm(TypedDict, total=False):
    vendor: Required[Literal['openai', 'azure', 'gemini', 'vertexai', 'openai_gpt_live', 'xai']]
    model: str
    credential: Required[AgentRequest_PublicByokCredential]
    url: str
    headers: Union[Dict[str, str], None]
    max_history: Union[int, None]
    params: MllmParams
    input_modalities: List[Literal['text', 'audio']]
    output_modalities: List[Literal['text', 'audio']]
    tools: List[AgentRequest_FunctionTool]
    mcp_servers: List[AgentRequest_McpServer]

class AgentRequest_RealtimePipeline(TypedDict, total=False):
    mode: Required[Literal['realtime']]
    mllm: Required[AgentRequest_Mllm]
    turn_detection: Union[RealtimeTurnDetection, None]
    silence_config: Union[AgentRequest_SilenceConfig, None]
    avatar: Union[AgentRequest_AvatarInput, None]

class Failure(TypedDict, total=False):
    code: Required[str]
    provider: Union[str, None]
    message: Required[str]
    ts: Required[int]

class Session(TypedDict, total=False):
    agent_session_id: Required[str]
    agent_name: str
    agent_id: Union[str, None]
    status: Required[SessionStatus]
    create_ts: Required[int]
    start_ts: Union[int, None]
    stop_ts: Required[Union[int, None]]
    labels: Union[Dict[str, str], None]
    failure: Required[Union[Failure, None]]

class SessionActionReceipt(TypedDict, total=False):
    agent_session_id: Required[str]
    channel: Required[str]
    start_ts: Required[int]

class HistoryMessage(TypedDict, total=False):
    role: Required[Literal['user', 'assistant']]
    content: Required[str]
    turn_id: int
    speech_started_ms: int
    speech_ended_ms: int
    audio_processing_delay_ms: int

class SessionHistory(TypedDict, total=False):
    agent_session_id: Required[str]
    status: Required[SessionStatus]
    start_ts: int
    items: Required[List[HistoryMessage]]

class SpeakActionRequest(TypedDict, total=False):
    text: Required[str]
    if_busy: SpeakIfBusy
    interruption: ActionInterruptionPolicy

class InjectMessage(TypedDict, total=False):
    role: Required[Literal['user']]
    content: Required[str]

class InjectBusyPolicy(TypedDict, total=False):
    listening: Literal['interrupt', 'queue', 'drop', 'merge']
    thinking: Literal['interrupt', 'queue', 'drop']
    speaking: Literal['interrupt', 'queue', 'drop']

class InjectActionRequest(TypedDict, total=False):
    messages: Required[List[InjectMessage]]
    if_busy: InjectIfBusy
    interruption: ActionInterruptionPolicy

class MllmHttpOptions(TypedDict, total=False):
    api_version: Required[Literal['v1beta']]

class MllmInputAudioTranscription(TypedDict, total=False):
    model: str
    language: str
    prompt: str

class SessionMllmParams(TypedDict, total=False):
    voice: str
    language: str
    input_audio_transcription: MllmInputAudioTranscription
    transcribe_user: bool
    transcribe_agent: bool
    transcription_mode: str
    thinking_level: str
    media_resolution: str
    affective_dialog: bool
    proactive_audio: bool
    temperature: float
    speed: float
    max_tokens: int
    max_output_tokens: Union[int, Literal['inf']]
    sample_rate: int

class ResolvedMllm(TypedDict, total=False):
    vendor: Required[Literal['openai', 'azure', 'gemini', 'vertexai', 'openai_gpt_live', 'xai']]
    model: str
    credential: Required[ResolvedCredential]
    url: str
    max_history: Union[int, None]
    params: MllmParams
    input_modalities: List[Literal['text', 'audio']]
    output_modalities: List[Literal['text', 'audio']]
    tools: List[FunctionTool]
    mcp_servers: List[McpServer]

class ResolvedRealtimePipeline(TypedDict, total=False):
    mode: Required[Literal['realtime']]
    mllm: Required[ResolvedMllm]
    turn_detection: Union[RealtimeTurnDetection, None]
    silence_config: Union[SilenceConfig, None]
    avatar: Union[ResolvedAvatar, None]

class TransferRule(TypedDict, total=False):
    to: Required[str]
    condition: Required[str]
    mode: Literal['refer', 'invite']
    max_ring_duration_ms: int
    headers: Dict[str, str]

AvatarVendor = Literal['akool', 'liveavatar', 'anam', 'sensetime', 'spatius', 'generic']
CampaignTransferPolicy = TransferRule
ErrorReason = Literal['InvalidRequestBody', 'MissingRequiredField', 'InvalidFieldValue', 'InvalidModuleParameter', 'UnknownSecretReference', 'NotImplemented', 'InvalidPermission', 'HistoryDisabled', 'ServiceNotEnabled', 'AccountSuspended', 'TaskNotFound', 'ResourceNotFound', 'AgentNotFound', 'NumberNotFound', 'NumberAlreadyExists', 'ResourceConflict', 'MethodNotAllowed', 'PayloadTooLarge', 'UnsupportedMediaType', 'TaskConflict', 'CampaignActive', 'CampaignInvalidState', 'CampaignNotEditable', 'IdempotencyKeyConflict', 'SecretSetAlreadyExists', 'SecretSetInUse', 'SecretSetEmpty', 'TaskNotRunning', 'RateLimitExceeded', 'PreconditionFailed', 'PreconditionRequired', 'ResourceQuotaLimitExceeded', 'ConcurrencyLimitExceeded', 'InternalError', 'ServiceUnavailable', 'ResourceAllocationFailed', 'TaskOperationTimeout']
JSONObject = Dict[str, 'JsonValue']
JsonValue = Any
SkipPattern = Literal['fullwidth_parentheses', 'lenticular_brackets', 'parentheses', 'square_brackets', 'curly_braces']
TransferPolicy = TransferRule
AgentRequest_AvatarVendor = Literal['akool', 'liveavatar', 'anam', 'sensetime', 'spatius', 'generic']
AgentRequest_JSONObject = Dict[str, 'AgentRequest_JsonValue']
AgentRequest_JsonValue = Any
AgentRequest_SkipPattern = Literal['fullwidth_parentheses', 'lenticular_brackets', 'parentheses', 'square_brackets', 'curly_braces']
AgentCreateInput = AgentRequest_AgentCreateInput
AgentPatch = AgentRequest_AgentPatch
RealtimeTurnDetection = Union[RealtimeServerVad, RealtimeSemanticVad, RealtimeAgoraVad]
SessionStatus = Literal['idle', 'starting', 'running', 'stopping', 'stopped', 'failed']
SpeakIfBusy = Literal['interrupt', 'queue', 'drop']
ActionInterruptionPolicy = Literal['inherit', 'off']
InjectIfBusy = Union[Literal['interrupt', 'queue', 'drop'], InjectBusyPolicy]

# Compatibility names retained for the additive preview namespace.
AgentCreateModel = AgentCreateInput
AgentPatchRequest = AgentPatch
SessionLifecycle = Lifecycle
EphemeralSessionAgent = PublicAgentInput
StartSessionResponse = SessionStartResponse
class RtcGeofence(TypedDict, total=False):
    area: Required[Literal["global", "north_america", "europe", "asia", "india", "japan"]]
    exclude_area: Literal["north_america", "europe", "asia", "india", "japan"]
class RtcSessionTransport(RtcTransport, total=False):
    geofence: RtcGeofence
SessionTransport = Union[RtcSessionTransport, TelephonyTransport]

__all__ = ['AgentDeleteResponse', 'AgentListData', 'AgentListItem', 'AgentListResponse', 'AgentResponse', 'AsrInput', 'AvatarInput', 'AvatarVendor', 'CallPolicy', 'CallingDay', 'CampaignCallPolicy', 'CampaignCounts', 'CampaignCreate', 'CampaignDeleteResponse', 'CampaignEndCallPolicy', 'CampaignFailure', 'CampaignLifecycle', 'CampaignListData', 'CampaignListResponse', 'CampaignPatch', 'CampaignResponse', 'CampaignTransferPolicy', 'CampaignTransport', 'CampaignTransportPatch', 'CampaignTransportResponse', 'CampaignVoicemailPolicy', 'CascadedPipelineInput', 'ContactInput', 'DataPolicy', 'DisabledInterruption', 'ErrorReason', 'ErrorResponse', 'FillerTrigger', 'FillerWords', 'FunctionTool', 'GeneratedFillerContent', 'GracefulStop', 'ImmediateSchedule', 'InboundCallPolicy', 'InboundInput', 'InboundOutput', 'JSONObject', 'JsonValue', 'KeywordInterruption', 'Lifecycle', 'LlmInput', 'ManagedCredential', 'ManualTurnBoundary', 'McpServer', 'Message', 'NumberCreate', 'NumberDeleteResponse', 'NumberListData', 'NumberListResponse', 'NumberPatch', 'NumberResponse', 'Pacing', 'PacingPatch', 'PublicAgentInput', 'PublicByokCredential', 'PublicEphemeralSessionCreate', 'ResolvedAsr', 'ResolvedAvatar', 'ResolvedCascadedPipeline', 'ResolvedCredential', 'ResolvedLlm', 'ResolvedTts', 'RtcEncryption', 'RtcTransport', 'ScheduledSchedule', 'SecretCreate', 'SecretDeleted', 'SecretKey', 'SecretKeyWrite', 'SecretList', 'SecretPage', 'SecretReplace', 'SecretSet', 'SecretUpdate', 'SemanticTurnEnd', 'SemanticTurnStart', 'SessionAgentOverridesPatch', 'SessionAgentPatch', 'SessionCreate', 'SessionData', 'SessionList', 'SessionModulePatch', 'SessionPatch', 'SessionPipelinePatch', 'SessionResponse', 'SessionStartResponse', 'SessionStopResponse', 'SessionSummary', 'SessionTransportPatch', 'SessionUpdateResponse', 'SilenceConfig', 'SipAuth', 'SipTrunkInput', 'SipTrunkOutput', 'SkipPattern', 'SpeechInterruption', 'StaticFillerContent', 'TelephonyTransport', 'TextGreeting', 'TimeRange', 'ToolExecution', 'ToolServer', 'TransferPolicy', 'TtsInput', 'TurnDetection', 'VadTurnEnd', 'VadTurnStart', 'VariableDefinition', 'VoicemailPolicy', 'AgentRequest_AgentCreateInput', 'AgentRequest_AgentPatch', 'AgentRequest_AsrInput', 'AgentRequest_AsrPatch', 'AgentRequest_AvatarInput', 'AgentRequest_AvatarPatch', 'AgentRequest_AvatarVendor', 'AgentRequest_CascadedPipelineInput', 'AgentRequest_CascadedPipelinePatch', 'AgentRequest_CascadedTurnDetectionPatch', 'AgentRequest_DisabledInterruption', 'AgentRequest_FillerContentPatch', 'AgentRequest_FillerTrigger', 'AgentRequest_FillerTriggerPatch', 'AgentRequest_FillerWords', 'AgentRequest_FillerWordsPatch', 'AgentRequest_FunctionTool', 'AgentRequest_GeneratedFillerContent', 'AgentRequest_GreetingPatch', 'AgentRequest_InterruptionPatch', 'AgentRequest_JSONObject', 'AgentRequest_JsonValue', 'AgentRequest_KeywordInterruption', 'AgentRequest_LlmInput', 'AgentRequest_LlmPatch', 'AgentRequest_ManagedCredential', 'AgentRequest_ManualTurnBoundary', 'AgentRequest_McpServer', 'AgentRequest_Message', 'AgentRequest_PublicByokCredential', 'AgentRequest_PublicCredentialPatch', 'AgentRequest_SemanticTurnEnd', 'AgentRequest_SemanticTurnStart', 'AgentRequest_SilenceConfig', 'AgentRequest_SilenceConfigPatch', 'AgentRequest_SkipPattern', 'AgentRequest_SpeechInterruption', 'AgentRequest_StaticFillerContent', 'AgentRequest_TextGreeting', 'AgentRequest_ToolExecution', 'AgentRequest_ToolServer', 'AgentRequest_TtsInput', 'AgentRequest_TtsPatch', 'AgentRequest_TurnBoundaryPatch', 'AgentRequest_TurnDetection', 'AgentRequest_VadTurnEnd', 'AgentRequest_VadTurnStart', 'AgentRequest_VariableDefinition', 'AgentRequest_VariableDefinitionPatch', 'AgentCreateInput', 'AgentPatch', 'SessionEndCallPolicy', 'InboundEndCallPolicy', 'SessionAnalysis', 'RealtimeTurnDetection', 'RealtimeServerVad', 'RealtimeSemanticVad', 'RealtimeAgoraVad', 'MllmParams', 'Mllm', 'RealtimePipeline', 'AgentRequest_Mllm', 'AgentRequest_RealtimePipeline', 'SessionStatus', 'Failure', 'Session', 'SessionActionReceipt', 'HistoryMessage', 'SessionHistory', 'SpeakIfBusy', 'ActionInterruptionPolicy', 'SpeakActionRequest', 'InjectMessage', 'InjectBusyPolicy', 'InjectIfBusy', 'InjectActionRequest', 'MllmHttpOptions', 'MllmInputAudioTranscription', 'SessionMllmParams', 'ResolvedMllm', 'ResolvedRealtimePipeline', 'TransferRule', 'AgentCreateModel', 'AgentPatchRequest', 'SessionLifecycle', 'EphemeralSessionAgent', 'StartSessionResponse', 'RtcGeofence', 'RtcSessionTransport', 'SessionTransport']
