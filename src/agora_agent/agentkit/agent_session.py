import typing
import warnings

from ..agent_management.types.agent_think_agent_management_request_on_listening_action import (
    AgentThinkAgentManagementRequestOnListeningAction as AgentThinkRequestOnListeningAction,
)
from ..agent_management.types.agent_think_agent_management_request_on_speaking_action import (
    AgentThinkAgentManagementRequestOnSpeakingAction as AgentThinkRequestOnSpeakingAction,
)
from ..agent_management.types.agent_think_agent_management_request_on_thinking_action import (
    AgentThinkAgentManagementRequestOnThinkingAction as AgentThinkRequestOnThinkingAction,
)
from ..agent_management.types.agent_think_agent_management_response import (
    AgentThinkAgentManagementResponse as AgentThinkResponse,
)
from ..agents.types.get_turns_agents_response import GetTurnsAgentsResponse
from ..core.api_error import ApiError
from ..v3 import types as platform_types
from ..v3.errors import V3ValidationError
from .agent import (
    Agent,
    GetTurnsOptions,
    SayOptions,
    ThinkOptions,
    _start_properties_from_mapping,
)
from .avatar_types import (
    is_akool_avatar,
    is_anam_avatar,
    is_avatar_token_managed,
    is_generic_avatar,
    is_heygen_avatar,
    is_live_avatar_avatar,
    is_sensetime_avatar,
    is_spatius_avatar,
    validate_avatar_config,
    validate_tts_sample_rate,
)
from .debug import redact_secrets
from .presets import (
    get_preset_category,
    infer_asr_preset,
    infer_llm_preset,
    infer_tts_preset,
    normalize_preset_input,
    resolve_session_presets,
)
from .preview.client import apply_preview_shape, create_preview_session_clients, required_preview_features
from .token import _parse_numeric_uid, generate_convo_ai_token


# A new session can be "starting" until the agent joins. The API decides which operations it accepts then.
_ACTIVE_STATUSES = ("starting", "running")


def _error_reason(error: BaseException, status_code: int) -> typing.Optional[str]:
    body = getattr(error, "body", None)
    if getattr(error, "status_code", None) != status_code or not isinstance(body, dict):
        return None
    return body.get("reason")


def is_session_ended_error(error: BaseException) -> bool:
    """Whether an API error says the session is already over."""
    return _error_reason(error, 404) == "TaskNotFound" or _error_reason(error, 409) == "TaskNotRunning"


def is_session_stopping_error(error: BaseException) -> bool:
    """Whether an API error says the session is already stopping."""
    return _error_reason(error, 409) == "TaskConflict"


def _may_have_started(error: BaseException) -> bool:
    """Whether a failed start request could still have created a session."""
    status = getattr(error, "status_code", None)
    if status is None:
        from ..v3.errors import V3ConfigurationError, V3ValidationError
        return not isinstance(error, (V3ConfigurationError, V3ValidationError))
    return bool(status < 400 or status in (500, 502, 504))


class _AgentSessionRequiredOptions(typing.TypedDict, total=True):
    """Required fields shared by both sync and async session constructors."""

    client: typing.Any
    agent: Agent
    app_id: str
    name: str  # Agent instance name sent to the Start Agent API.
    channel: str
    agent_uid: str
    remote_uids: typing.List[str]


class AgentSessionOptions(_AgentSessionRequiredOptions, total=False):
    """Configuration options for creating an agent session.

    Required fields
    ---------------
    client, agent, app_id, name, channel, agent_uid, remote_uids

    ``name`` is the agent instance identifier for the Start Agent API. Prefer
    passing it through :meth:`Agent.create_session` rather than constructing
    :class:`AgentSession` directly.

    Optional fields
    ---------------
    app_certificate, token, idle_timeout, enable_string_uid, preset,
    pipeline_id, expires_in, debug, warn
    """

    app_certificate: str
    token: str
    idle_timeout: int
    enable_string_uid: bool
    preset: typing.Union[str, typing.Sequence[str]]
    pipeline_id: str
    expires_in: int
    debug: bool
    warn: typing.Callable[[str], None]


class _AgentSessionBase:
    """Shared state and helpers for :class:`AgentSession` and :class:`AsyncAgentSession`.

    Not intended for direct use — instantiate one of the concrete subclasses or
    call :meth:`Agent.create_session` / :meth:`Agent.create_async_session`.
    """

    def __init__(
        self,
        client: typing.Any,
        agent: typing.Optional[Agent],
        app_id: str,
        name: str,
        channel: str,
        agent_uid: str,
        remote_uids: typing.List[str],
        app_certificate: typing.Optional[str] = None,
        token: typing.Optional[str] = None,
        idle_timeout: typing.Optional[int] = None,
        enable_string_uid: typing.Optional[bool] = None,
        preset: typing.Optional[typing.Union[str, typing.Sequence[str]]] = None,
        pipeline_id: typing.Optional[str] = None,
        expires_in: typing.Optional[int] = None,
        debug: typing.Optional[bool] = None,
        warn: typing.Optional[typing.Callable[[str], None]] = None,
        _session_backend: typing.Optional[typing.Dict[str, typing.Any]] = None,
    ):
        self._session_backend = _session_backend
        self._client = client
        self._agent = agent
        self._app_id = app_id
        self._app_certificate = app_certificate
        self._name = name
        self._channel = channel
        self._token = token
        self._agent_uid = agent_uid
        self._remote_uids = remote_uids
        self._idle_timeout = idle_timeout
        self._enable_string_uid = enable_string_uid
        self._preset = preset
        self._pipeline_id = pipeline_id
        self._expires_in = expires_in
        self._debug = debug
        self._warn = warn or warnings.warn
        self._agent_id: typing.Optional[str] = None
        self._status: str = "idle"
        # New session lifecycle requests can overlap a GET. This revision keeps
        # a late response from an older session state from overwriting a later
        # start/stop transition.
        self._v3_state_revision = 0
        self._v3_transition_pending = False
        # "error" covers both a failed session and a failed stop call. This flag
        # records whether the session behind the current ID is known to be over.
        self._v3_ended = False
        self._v3_ambiguous_start = False
        self._event_handlers: typing.Dict[
            str, typing.List[typing.Callable[..., None]]
        ] = {}
        self._agents = client.agents
        self._agent_management = getattr(client, "agent_management", None)
        self._api_base_url = (
            client.get_current_url() if hasattr(client, "get_current_url") else None
        )

    @classmethod
    def _existing(cls, client, session_id: str):
        session = cls(client=client, agent=None, app_id=client.app_id, name=session_id,
                      channel="", agent_uid="", remote_uids=[], _session_backend={"retrieved": True})
        session._agent_id = session_id
        return session

    # ------------------------------------------------------------------
    # Public read-only properties
    # ------------------------------------------------------------------

    @property
    def id(self) -> typing.Optional[str]:
        return self._agent_id

    @property
    def status(self) -> str:
        return self._status

    @property
    def agent(self) -> Agent:
        if self._agent is None:
            raise RuntimeError("No local configuration is available for this session")
        return self._agent

    @property
    def app_id(self) -> str:
        return self._app_id

    @property
    def raw(self) -> typing.Any:
        """Direct access to the underlying Fern-generated AgentsClient.

        Use this to access any new endpoints that Fern generates without
        waiting for agentkit method updates.
        """
        return self._client.sessions if self._session_backend is not None else self._agents

    @property
    def raw_agent_management(self) -> typing.Any:
        """Direct access to the underlying Fern-generated AgentManagement client."""
        return None if self._session_backend is not None else self._agent_management

    def _require_agent_management(self) -> typing.Any:
        """Return the management client when the configured client supports it."""
        if self._agent_management is None:
            raise RuntimeError(
                "The configured client does not support agent management operations"
            )
        return self._agent_management

    def _bind_session_clients(self, features: typing.Sequence[str]) -> None:
        """Pin this session to production or preview without mutating its client."""
        if features:
            self._agents, self._agent_management = create_preview_session_clients(self._client, features)
            from .preview.client import PREVIEW_API_BASE_URL

            self._api_base_url = PREVIEW_API_BASE_URL
            return
        self._agents = self._client.agents
        self._agent_management = getattr(self._client, "agent_management", None)
        self._api_base_url = (
            self._client.get_current_url() if hasattr(self._client, "get_current_url") else None
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _convo_ai_headers(self) -> typing.Optional[typing.Dict[str, str]]:
        """Return per-request auth headers when client is in app-credentials mode.

        In app-credentials mode a fresh ConvoAI token (RTC + RTM) is generated
        for every request and returned as ``Authorization: agora token=<token>``.
        In basic-auth mode this returns ``None`` (the client-level header is used).
        """
        if getattr(self._client, "auth_mode", None) != "app-credentials":
            return None
        app_id: str = getattr(self._client, "app_id", self._app_id)
        app_certificate: typing.Optional[str] = getattr(
            self._client, "app_certificate", self._app_certificate
        )
        if not app_certificate:
            raise RuntimeError(
                "app_certificate is required for app-credentials auth mode"
            )
        token = generate_convo_ai_token(
            app_id=app_id,
            app_certificate=app_certificate,
            channel_name=self._channel,
            uid=_parse_numeric_uid(self._agent_uid, "agent_uid"),
        )
        return {"Authorization": f"agora token={token}"}

    def _request_options(self) -> typing.Optional[typing.Dict[str, typing.Any]]:
        """Build request_options dict with per-request auth headers if needed."""
        headers = self._convo_ai_headers()
        if headers is None:
            return None
        return {"additional_headers": headers}

    def _validate_avatar_config(self) -> None:
        avatar = self.agent.avatar
        tts = self.agent.tts
        if not avatar or avatar.get("enable", True) is False:
            return
        if self._is_mllm_mode():
            raise ValueError(
                "Avatars are only supported with the cascading ASR + LLM + TTS pipeline. "
                "Remove the avatar configuration when using MLLM, or switch to a cascading session."
            )

        if (
            is_heygen_avatar(avatar)
            or is_live_avatar_avatar(avatar)
            or is_akool_avatar(avatar)
            or is_anam_avatar(avatar)
            or is_generic_avatar(avatar)
            or is_sensetime_avatar(avatar)
            or is_spatius_avatar(avatar)
        ):
            validate_avatar_config(avatar)

        tts_params = tts.get("params") if isinstance(tts, dict) else None
        sample_rate = self.agent.tts_sample_rate
        if sample_rate is None and isinstance(tts_params, dict):
            sample_rate = (
                tts_params.get("sample_rate")
                or tts_params.get("sample_rate_hertz")
                or tts_params.get("speech_sample_rate")
                or tts_params.get("samplingRate")
            )
        if isinstance(sample_rate, int):
            validate_tts_sample_rate(avatar, sample_rate)
        elif is_heygen_avatar(avatar):
            self._warn(
                "Warning: HeyGen avatar detected but TTS sample_rate is not explicitly set. "
                "HeyGen requires 24,000 Hz. Please ensure your TTS provider is configured for 24kHz."
            )
        elif is_live_avatar_avatar(avatar):
            self._warn(
                "Warning: LiveAvatar avatar detected but TTS sample_rate is not explicitly set. "
                "LiveAvatar requires 24,000 Hz. Please ensure your TTS provider is configured for 24kHz."
            )
        elif is_akool_avatar(avatar):
            self._warn(
                "Warning: Akool avatar detected but TTS sample_rate is not explicitly set. "
                "Akool requires 16,000 Hz. Please ensure your TTS provider is configured for 16kHz."
            )
        elif is_spatius_avatar(avatar):
            avatar_sample_rate = avatar.get("params", {}).get("sample_rate")
            if isinstance(avatar_sample_rate, int):
                self._warn(
                    "Warning: Spatius avatar declares a sample_rate but TTS sample_rate is not explicitly set. "
                    "Please ensure your TTS provider matches the avatar sample_rate."
                )

    def _enrich_avatar_for_session(
        self, properties: typing.Dict[str, typing.Any]
    ) -> None:
        avatar = properties.get("avatar")
        if not isinstance(avatar, dict) or avatar.get("enable", True) is False:
            return

        params = avatar.get("params")
        if not isinstance(params, dict):
            params = {}
            avatar["params"] = params

        if is_generic_avatar(avatar):
            if not params.get("agora_appid"):
                params["agora_appid"] = self._app_id
            if not params.get("agora_channel"):
                params["agora_channel"] = self._channel

        if not is_avatar_token_managed(avatar):
            validate_avatar_config(avatar, require_session_fields=is_generic_avatar(avatar))
            return

        if not params.get("agora_uid"):
            validate_avatar_config(
                avatar, require_session_fields=is_generic_avatar(avatar)
            )
            return

        if not params.get("agora_token"):
            if not self._app_certificate:
                raise ValueError(
                    "Cannot auto-generate avatar RTC token: app_certificate is required when agora_token is omitted. "
                    "Pass app_certificate on the Agora client or supply agora_token explicitly on the avatar vendor."
                )
            token_kwargs: typing.Dict[str, typing.Any] = {}
            if self._expires_in is not None:
                token_kwargs["token_expire"] = self._expires_in
            params["agora_token"] = generate_convo_ai_token(
                app_id=self._app_id,
                app_certificate=self._app_certificate,
                channel_name=self._channel,
                uid=_parse_numeric_uid(str(params["agora_uid"]), "avatar agora_uid"),
                **token_kwargs,
            )

        if str(params.get("agora_uid")) == self._agent_uid:
            self._warn(
                "Warning: avatar agora_uid matches agent_rtc_uid. Use a unique UID for the avatar video publisher."
            )

        validate_avatar_config(avatar, require_session_fields=True)

    @staticmethod
    def _dump_model(value: typing.Any) -> typing.Any:
        if hasattr(value, "model_dump"):
            return value.model_dump(exclude_none=True)
        if isinstance(value, dict):
            return {
                k: _AgentSessionBase._dump_model(v)
                for k, v in value.items()
                if v is not None
            }
        if isinstance(value, list):
            return [_AgentSessionBase._dump_model(item) for item in value]
        return value

    def _is_mllm_mode(self) -> bool:
        mllm = self.agent.mllm
        if isinstance(mllm, dict) and mllm.get("enable") is True:
            return True
        return mllm is not None

    def _build_start_properties(
        self,
        token_opts: typing.Dict[str, typing.Any],
        skip_vendor_validation_categories: typing.AbstractSet[str],
        allow_missing_vendor_categories: typing.AbstractSet[str],
    ) -> typing.Dict[str, typing.Any]:
        base_properties = self.agent.to_properties(
            channel=self._channel,
            agent_uid=self._agent_uid,
            remote_uids=self._remote_uids,
            idle_timeout=self._idle_timeout,
            enable_string_uid=self._enable_string_uid,
            skip_vendor_validation_categories=skip_vendor_validation_categories,
            allow_missing_vendor_categories=allow_missing_vendor_categories,
            **token_opts,
        )
        properties = self._dump_model(base_properties)
        self._enrich_avatar_for_session(properties)

        if self._is_mllm_mode():
            if self.agent.mllm is not None:
                properties["mllm"] = self._dump_model(self.agent._resolve_mllm_config())
            return properties

        if self.agent.tts is not None:
            properties["tts"] = self._dump_model(self.agent.tts)
        if self.agent.llm is not None:
            properties["llm"] = self.agent._resolve_llm_config()
        if self.agent.stt is not None:
            turn_detection = properties.get("turn_detection") or {}
            properties["asr"] = self._dump_model(
                self.agent._resolve_asr_config(turn_detection)  # noqa: SLF001
            )

        return properties

    @staticmethod
    def _request_properties_for_start(
        resolved_properties: typing.Dict[str, typing.Any],
        *,
        resolved_preset: typing.Optional[str],
        pipeline_id: typing.Optional[str],
    ) -> typing.Any:
        try:
            return _start_properties_from_mapping(resolved_properties)
        except Exception as exc:
            if pipeline_id:
                return resolved_properties
            if resolved_preset:
                normalized_preset = normalize_preset_input(resolved_preset)
                if not normalized_preset:
                    raise
                preset_categories = {
                    category
                    for item in normalized_preset.split(",")
                    for category in [get_preset_category(item)]
                    if category is not None
                }
                error_categories = _AgentSessionBase._validation_error_categories(exc)
                if error_categories and error_categories.issubset(preset_categories):
                    return resolved_properties
            raise

    @staticmethod
    def _validation_error_categories(exc: Exception) -> typing.Set[str]:
        errors = getattr(exc, "errors", None)
        if not callable(errors):
            return set()
        categories: typing.Set[str] = set()
        for error in errors():
            loc = error.get("loc") if isinstance(error, dict) else None
            if isinstance(loc, tuple) and loc:
                field = loc[0]
                if field in {"asr", "llm", "tts"}:
                    categories.add(typing.cast(str, field))
        return categories

    def _vendor_validation_categories(
        self,
        pipeline_id: typing.Optional[str],
    ) -> typing.Tuple[typing.Set[str], typing.Set[str]]:
        skip_categories: typing.Set[str] = set()
        allow_missing_categories: typing.Set[str] = (
            {"asr", "llm", "tts"} if pipeline_id else set()
        )

        preset = normalize_preset_input(self._preset)
        if preset:
            for item in preset.split(","):
                category = get_preset_category(item)
                if category is not None:
                    skip_categories.add(category)
                    allow_missing_categories.add(category)

        if infer_asr_preset(self.agent.stt):
            skip_categories.add("asr")
        if infer_llm_preset(self.agent.llm):
            skip_categories.add("llm")
        if infer_tts_preset(self.agent.tts):
            skip_categories.add("tts")
        return skip_categories, allow_missing_categories

    @staticmethod
    def _page_value(pagination: typing.Any, field: str) -> typing.Any:
        if pagination is None:
            return None
        if isinstance(pagination, dict):
            return pagination.get(field)
        return getattr(pagination, field, None)

    @staticmethod
    def _response_turns(response: typing.Any) -> typing.List[typing.Any]:
        turns = (
            response.get("turns")
            if isinstance(response, dict)
            else getattr(response, "turns", None)
        )
        return list(turns or [])

    @staticmethod
    def _response_pagination(response: typing.Any) -> typing.Any:
        if isinstance(response, dict):
            return response.get("pagination")
        return getattr(response, "pagination", None)

    @classmethod
    def _with_all_turns(
        cls, first_response: typing.Any, turns: typing.List[typing.Any]
    ) -> GetTurnsAgentsResponse:
        data = cls._dump_model(first_response)
        if not isinstance(data, dict):
            data = {}
        data["turns"] = turns
        return GetTurnsAgentsResponse(**data)

    @staticmethod
    def _v3_status_from_response(response: typing.Any, *, default: str) -> str:
        """Local status for a session response. Unknown statuses pass through."""
        returned = response.get("status") if isinstance(response, dict) else None
        if not isinstance(returned, str) or not returned:
            return default
        lower = returned.lower()
        # A server "idle" session exists but isn't running yet. The local "idle" means no session.
        return {"failed": "error", "idle": "starting"}.get(lower, lower)

    def _set_v3_status(self, response: typing.Any, *, default: str) -> None:
        self._status = self._v3_status_from_response(response, default=default)
        self._v3_ended = self._status in ("stopped", "error")

    def _begin_v3_transition(self) -> None:
        self._v3_state_revision += 1
        self._v3_transition_pending = True

    def _end_v3_transition(self) -> None:
        self._v3_state_revision += 1
        self._v3_transition_pending = False

    def _check_v3_start(self) -> bool:
        """Raise if a start is not allowed. Return whether the previous session must be checked first."""
        assert self._session_backend is not None
        if self._session_backend.get("retrieved"):
            raise RuntimeError("Cannot start a retrieved session")
        if self._agent_id is not None and self._session_backend["body"].get("idempotency_key") is not None:
            raise RuntimeError("Create a new session handle and key after a successful idempotent start")
        if self._v3_transition_pending or self._status not in ("idle", "stopping", "stopped", "error"):
            raise RuntimeError(f"Cannot start session in {self._status} state")
        if self._v3_ambiguous_start and self._is_v3_phone() and self._session_backend["body"].get("idempotency_key") is None:
            raise RuntimeError(
                "The previous call request may have been accepted, so starting again could dial twice. "
                "Check client.sessions.list() first, then create a new session. "
                "Pass idempotency_key when creating a call to make start() safe to retry."
            )
        return self._agent_id is not None and not self._v3_ended and self._status in ("stopping", "error")

    def _is_v3_phone(self) -> bool:
        assert self._session_backend is not None
        return bool(self._session_backend["body"]["transport"]["type"] == "telephony")

    def _v3_previous_ended(self, response: typing.Any, error: typing.Optional[Exception]) -> bool:
        """Decide from a session lookup whether a new start may proceed, and whether the old session is over."""
        if error is not None:
            if is_session_ended_error(error):
                return True
            if self._is_v3_phone():
                raise RuntimeError(
                    f"Could not check whether call {self._agent_id} has ended, and starting again could dial twice. "
                    "Retry start(), call stop() again, or create a new session."
                ) from error
            # The API rejects a second agent on the same channel and UID.
            return False
        if self._v3_status_from_response(response, default="running") in ("stopped", "error"):
            return True
        raise RuntimeError(
            f"Session {self._agent_id} is still active. Call stop() again, or create a new session to start another."
        )

    def _begin_v3_start(self) -> typing.Tuple[typing.Optional[str], bool]:
        """Hide the previous ID while starting, and return it so a failed start can restore it."""
        previous = (self._agent_id, self._v3_ended)
        self._agent_id = None
        self._v3_ended = False
        self._v3_ambiguous_start = False
        self._status = "starting"
        return previous

    def _finish_v3_start(self, raw: typing.Any) -> str:
        assert self._session_backend is not None
        response = raw.data
        identifier = response.get("agent_session_id") if isinstance(response, dict) else None
        if not isinstance(identifier, str) or not identifier:
            from ..v3._transport import contract_violation
            raise contract_violation(raw, "Session response is missing agent_session_id")
        self._agent_id = identifier
        self._session_backend["successfully_started"] = True
        self._set_v3_status(response, default="running")
        self._end_v3_transition()
        self._emit("started", {"agent_id": identifier, "agent_session_id": identifier})
        return identifier

    def _fail_v3_start(
        self, error: BaseException, previous: typing.Tuple[typing.Optional[str], bool], *, sent: bool
    ) -> None:
        self._agent_id, self._v3_ended = previous
        self._v3_ambiguous_start = sent and _may_have_started(error)
        self._status = "error"
        self._end_v3_transition()
        self._emit("error", error)

    def _check_v3_stop(self) -> str:
        if self._agent_id is None or self._v3_transition_pending or self._v3_ended or self._status in ("idle", "stopped"):
            raise RuntimeError(f"Cannot stop session in {self._status} state")
        return self._agent_id

    def _finish_v3_stop(self, response: typing.Any) -> None:
        self._set_v3_status(response, default="stopped")
        self._end_v3_transition()
        if self._status == "stopped":
            self._emit("stopped", {"agent_id": self._agent_id, "agent_session_id": self._agent_id})

    def _fail_v3_stop(self, error: BaseException) -> bool:
        """Record a failed stop. Return True when the error means there is nothing left to stop."""
        if is_session_ended_error(error):
            self._finish_v3_stop({"status": "stopped"})
            return True
        if is_session_stopping_error(error):
            self._status = "stopping"
            self._end_v3_transition()
            return True
        self._status = "error"
        self._end_v3_transition()
        self._emit("error", error)
        return False

    @staticmethod
    def _resolve_v3_say_options(
        priority: typing.Optional[str],
        interruptable: typing.Optional[bool],
        if_busy: typing.Optional[platform_types.SpeakIfBusy],
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy],
        options: typing.Optional["SayOptions"],
    ) -> typing.Tuple[
        typing.Optional[platform_types.SpeakIfBusy],
        typing.Optional[platform_types.ActionInterruptionPolicy],
    ]:
        resolved_priority = priority
        resolved_interruptable = interruptable
        if options is not None:
            if resolved_priority is None and "priority" in options:
                resolved_priority = options["priority"]
            if resolved_interruptable is None and "interruptable" in options:
                resolved_interruptable = options["interruptable"]
        if resolved_priority is not None and if_busy is not None:
            raise V3ValidationError("Supply either priority or if_busy, not both")
        if resolved_interruptable is not None and interruption is not None:
            raise V3ValidationError("Supply either interruptable or interruption, not both")
        resolved_if_busy: typing.Optional[platform_types.SpeakIfBusy] = if_busy
        if resolved_priority is not None:
            mapping: typing.Dict[str, platform_types.SpeakIfBusy] = {
                "INTERRUPT": "interrupt",
                "APPEND": "queue",
                "IGNORE": "drop",
                "interrupt": "interrupt",
                "append": "queue",
                "queue": "queue",
                "ignore": "drop",
                "drop": "drop",
            }
            if resolved_priority not in mapping:
                raise V3ValidationError(f"Unsupported say priority: {resolved_priority}")
            resolved_if_busy = mapping[resolved_priority]
        resolved_interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = interruption
        if resolved_interruptable is not None:
            if not isinstance(resolved_interruptable, bool):
                raise V3ValidationError("interruptable must be a bool")
            resolved_interruption = "inherit" if resolved_interruptable else "off"
        return resolved_if_busy, resolved_interruption

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def on(self, event: str, handler: typing.Callable[..., None]) -> None:
        """Register an event handler.

        Parameters
        ----------
        event : str
            The event type (``started``, ``stopped``, ``error``).
        handler : callable
            The event handler to invoke when the event fires.
        """
        if event not in self._event_handlers:
            self._event_handlers[event] = []
        self._event_handlers[event].append(handler)

    def off(self, event: str, handler: typing.Callable[..., None]) -> None:
        """Unregister a previously registered event handler."""
        handlers = self._event_handlers.get(event)
        if handlers and handler in handlers:
            handlers.remove(handler)

    def _emit(self, event: str, data: typing.Any) -> None:
        handlers = self._event_handlers.get(event)
        if handlers:
            for handler in handlers:
                try:
                    handler(data)
                except Exception as exc:
                    # Prevent a misbehaving handler from blocking other handlers or
                    # the session lifecycle. Warn so the error is not silently lost.
                    warnings.warn(
                        f"Event handler for '{event}' raised an exception: {exc}",
                        stacklevel=2,
                    )


class AgentSession(_AgentSessionBase):
    """Manages the lifecycle of an agent session (synchronous).

    This class provides a high-level interface for managing agent sessions,
    including starting, stopping, and interacting with the agent.

    Use :meth:`Agent.create_session` to create a session — this is the
    recommended entry point.

    Examples
    --------
    >>> from agora_agent import Agora, Area, Agent, OpenAI, ElevenLabsTTS
    >>>
    >>> client = Agora(area=Area.US, app_id="...", app_certificate="...")
    >>> agent = Agent(client=client, instructions="You are a helpful voice assistant.")
    >>> agent = agent.with_llm(OpenAI(api_key="...", base_url="https://api.openai.com/v1/chat/completions", model="gpt-4")).with_tts(ElevenLabsTTS(key="...", model_id="...", voice_id="...", base_url="wss://api.elevenlabs.io/v1"))
    >>> session = agent.create_session(
    ...     channel="room-123",
    ...     agent_uid="1",
    ...     remote_uids=["100"],
    ...     name="assistant",
    ... )
    >>> agent_id = session.start()
    >>> session.say("Hello!")
    >>> session.stop()
    """

    @classmethod
    def get(cls, client, session_id: str) -> "AgentSession":
        """Retrieve a Platform session by agent_session_id without starting a new run."""
        from ..pool_client import Agora
        if not isinstance(client, Agora):
            raise TypeError("Session requires Agora")
        session = cls._existing(client, session_id)
        session.get_info()
        return session

    def start(self) -> str:
        """Start the agent session.

        Returns
        -------
        str
            The agent ID.

        Raises
        ------
        RuntimeError
            If the session is not in a startable state.
        ValueError
            If avatar/TTS configuration is invalid.
        """
        if self._session_backend is not None:
            check_previous = self._check_v3_start()
            self._begin_v3_transition()
            if check_previous:
                current, lookup_error = None, None
                try:
                    try:
                        current = self._client.sessions.get(agent_session_id=self._agent_id)
                    except Exception as error:
                        lookup_error = error
                    self._v3_ended = self._v3_previous_ended(current, lookup_error)
                except BaseException:
                    self._end_v3_transition()
                    raise
            previous = self._begin_v3_start()
            sent = False
            try:
                raw_resource = self._client.sessions.with_raw_response
                method = raw_resource.start if self._session_backend["stored"] else raw_resource.start_ephemeral
                from .session_backend import prepare_start_body
                body = prepare_start_body(self)
                sent = True
                return self._finish_v3_start(method(**body))
            except BaseException as error:
                self._fail_v3_start(error, previous, sent=sent)
                raise
        if self._status not in ("idle", "stopped", "error"):
            raise RuntimeError(f"Cannot start session in {self._status} state")

        self._validate_avatar_config()
        self._status = "starting"

        try:
            pipeline_id = (
                self._pipeline_id
                if self._pipeline_id is not None
                else self.agent.pipeline_id
            )
            if self._token:
                token_opts: typing.Dict[str, typing.Any] = {"token": self._token}
            else:
                token_opts = {
                    "app_id": self._app_id,
                    "app_certificate": self._app_certificate,
                    "expires_in": self._expires_in,
                }

            skip_categories, allow_missing_categories = (
                self._vendor_validation_categories(pipeline_id)
            )
            properties = self._build_start_properties(
                token_opts,
                skip_vendor_validation_categories=skip_categories,
                allow_missing_vendor_categories=allow_missing_categories,
            )
            resolved_preset, resolved_properties = resolve_session_presets(
                self._preset,
                properties,
            )

            apply_preview_shape(resolved_properties)
            self._bind_session_clients(required_preview_features(resolved_properties))

            if self._debug:
                print("[Agora Debug] Starting agent session...")
                if hasattr(self._client, "get_current_url"):
                    print("[Agora Debug] API Endpoint:", self._api_base_url)
                print(
                    "[Agora Debug] Request:",
                    redact_secrets(
                        {
                            "appid": self._app_id,
                            "name": self._name,
                            "preset": resolved_preset,
                            "pipeline_id": pipeline_id,
                            "properties": resolved_properties,
                        }
                    ),
                )

            request_properties = self._request_properties_for_start(
                resolved_properties,
                resolved_preset=resolved_preset,
                pipeline_id=pipeline_id,
            )

            response = self._agents.start(
                self._app_id,
                name=self._name,
                properties=request_properties,
                preset=resolved_preset,
                pipeline_id=pipeline_id,
                request_options=self._request_options(),
            )

            self._agent_id = (
                response.agent_id if hasattr(response, "agent_id") else None
            )
            self._status = "running"
            self._emit("started", {"agent_id": self._agent_id})
            return self._agent_id or ""
        except Exception as e:
            self._status = "error"
            self._emit("error", e)
            raise

    def stop(self) -> None:
        """Stop the agent session.

        Succeeds if the session has already ended or is already stopping. The
        service stops sessions asynchronously, so ``status`` can be
        ``stopping`` afterwards. ``stopped`` is emitted once this call confirms
        that the session has ended.

        If the request fails, the session may still be running. It keeps its ID,
        and you can call ``stop()`` again.
        """
        if self._session_backend is not None:
            session_id = self._check_v3_stop()
            self._begin_v3_transition()
            self._status = "stopping"
            try:
                response = self._client.sessions.stop(agent_session_id=session_id)
            except BaseException as error:
                if self._fail_v3_stop(error):
                    return
                raise
            self._finish_v3_stop(response)
            return
        if self._status != "running":
            raise RuntimeError(f"Cannot stop session in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        self._status = "stopping"

        try:
            self._agents.stop(
                self._app_id, self._agent_id, request_options=self._request_options()
            )
            self._status = "stopped"
            self._emit("stopped", {"agent_id": self._agent_id})
        except ApiError as e:
            if e.status_code == 404:
                self._status = "stopped"
                self._emit("stopped", {"agent_id": self._agent_id})
                return
            self._status = "error"
            self._emit("error", e)
            raise
        except Exception as e:
            self._status = "error"
            self._emit("error", e)
            raise

    def speak(
        self,
        text: str,
        *,
        if_busy: typing.Optional[platform_types.SpeakIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
    ) -> platform_types.SessionActionReceipt:
        """Speak ``text`` directly in a running Platform session."""
        if self._session_backend is None:
            raise NotImplementedError("speak is only supported for Platform sessions; use say() for legacy v2 sessions")
        if self._status not in _ACTIVE_STATUSES or not self._agent_id:
            raise RuntimeError(f"Cannot speak in {self._status} state")
        kwargs: typing.Dict[str, typing.Any] = {"agent_session_id": self._agent_id, "text": text}
        if if_busy is not None:
            kwargs["if_busy"] = if_busy
        if interruption is not None:
            kwargs["interruption"] = interruption
        return self._client.sessions.speak(**kwargs)

    def inject(
        self,
        messages: typing.List[platform_types.InjectMessage],
        *,
        if_busy: typing.Optional[platform_types.InjectIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
    ) -> platform_types.SessionActionReceipt:
        """Inject a user message into a running Platform session."""
        if self._session_backend is None:
            raise NotImplementedError("inject is only supported for Platform sessions; use think() for legacy v2 sessions")
        if self._status not in _ACTIVE_STATUSES or not self._agent_id:
            raise RuntimeError(f"Cannot inject in {self._status} state")
        kwargs: typing.Dict[str, typing.Any] = {"agent_session_id": self._agent_id, "messages": messages}
        if if_busy is not None:
            kwargs["if_busy"] = if_busy
        if interruption is not None:
            kwargs["interruption"] = interruption
        return self._client.sessions.inject(**kwargs)

    def say(
        self,
        text: str,
        priority: typing.Optional[str] = None,
        interruptable: typing.Optional[bool] = None,
        *,
        if_busy: typing.Optional[platform_types.SpeakIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
        options: typing.Optional["SayOptions"] = None,
    ) -> typing.Any:
        """Send a message to be spoken by the agent.

        Parameters
        ----------
        text : str
            The text to speak.
        priority : str, optional
            Priority of the message (``INTERRUPT``, ``APPEND``, ``IGNORE``).
        interruptable : bool, optional
            Whether the message can be interrupted by the user.
        if_busy : SpeakIfBusy, optional
            Platform session busy policy (``interrupt``, ``queue``, ``drop``).
        interruption : ActionInterruptionPolicy, optional
            Platform session interruption policy (``inherit``, ``off``).
        """
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot say in {self._status} state")
            resolved_if_busy, resolved_interruption = self._resolve_v3_say_options(
                priority, interruptable, if_busy, interruption, options
            )
            return self.speak(text, if_busy=resolved_if_busy, interruption=resolved_interruption)
        if if_busy is not None or interruption is not None:
            raise ValueError("if_busy and interruption are only supported on Platform sessions")
        if self._status != "running":
            raise RuntimeError(f"Cannot say in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {"text": text}
        if options is not None:
            kwargs.update(options)
        if priority is not None:
            kwargs["priority"] = priority
        if interruptable is not None:
            kwargs["interruptable"] = interruptable

        self._agents.speak(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    def interrupt(self) -> typing.Any:
        """Interrupt the agent while it is speaking or thinking."""
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot interrupt in {self._status} state")
            return self._client.sessions.interrupt(agent_session_id=self._agent_id)
        if self._status != "running":
            raise RuntimeError(f"Cannot interrupt in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        self._agents.interrupt(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    def history(self) -> platform_types.SessionHistory:
        """Read the Platform session's conversation history (``GET /sessions/{id}/history``).

        Returns a :class:`~agora_agent.v3.types.SessionHistory` with ``status``,
        optional ``start_ts`` (Unix seconds) and ``items`` (oldest first). Replace
        any previous view on each read; the runtime may merge entries and omit
        older turns. Unknown additive response fields are returned unchanged.

        Only the session ID is checked locally, so the server decides whether
        history is available: ``403 HistoryDisabled`` (retention ``none``),
        ``404 TaskNotFound`` and ``409 TaskNotRunning`` raise ``V3ApiError``.
        """
        if self._session_backend is None:
            raise NotImplementedError("history is only supported for Platform sessions; use get_history() for legacy v2 sessions")
        if not self._agent_id:
            raise RuntimeError(f"Cannot read history in {self._status} state; start the session first")
        return self._client.sessions.history(agent_session_id=self._agent_id)

    def think(
        self,
        text: str,
        *,
        on_listening_action: typing.Optional[AgentThinkRequestOnListeningAction] = None,
        on_thinking_action: typing.Optional[AgentThinkRequestOnThinkingAction] = None,
        on_speaking_action: typing.Optional[AgentThinkRequestOnSpeakingAction] = None,
        interruptable: typing.Optional[bool] = None,
        metadata: typing.Optional[typing.Dict[str, str]] = None,
        options: typing.Optional["ThinkOptions"] = None,
    ) -> AgentThinkResponse:
        """Inject a custom text instruction into the current session pipeline.

        In API v2.7, omitting ``on_listening_action`` uses the server default
        ``"interrupt"``. Pass ``on_listening_action="inject"`` explicitly to
        preserve the pre-v2.7 behavior.
        """
        if self._session_backend is not None:
            raise NotImplementedError("think is not supported for Platform sessions; use inject() instead")
        if self._status != "running":
            raise RuntimeError(f"Cannot think in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {"text": text}
        if options is not None:
            kwargs.update(options)
        if on_listening_action is not None:
            kwargs["on_listening_action"] = on_listening_action
        if on_thinking_action is not None:
            kwargs["on_thinking_action"] = on_thinking_action
        if on_speaking_action is not None:
            kwargs["on_speaking_action"] = on_speaking_action
        if interruptable is not None:
            kwargs["interruptable"] = interruptable
        if metadata is not None:
            kwargs["metadata"] = metadata

        return self._require_agent_management().agent_think(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    def update(self, properties: typing.Any) -> None:
        """Update the agent configuration at runtime.

        Parameters
        ----------
        properties : UpdateAgentsRequestProperties
            Partial configuration to update.
        """
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot update in {self._status} state")
            from .session_backend import update_body
            self._client.sessions.update(agent_session_id=self._agent_id, **update_body(properties))
            return
        if self._status != "running":
            raise RuntimeError(f"Cannot update in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        from .session_backend import legacy_update_body
        self._agents.update(
            self._app_id,
            self._agent_id,
            properties=legacy_update_body(properties),
            request_options=self._request_options(),
        )

    def get_history(self) -> typing.Any:
        """Get the conversation history."""
        if self._session_backend is not None:
            raise NotImplementedError("get_history is not documented for stored or ephemeral sessions; use history() instead")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        return self._agents.get_history(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    def get_info(self) -> typing.Any:
        """Get the current session info."""
        if self._session_backend is not None:
            if not self._agent_id:
                raise RuntimeError("No session ID available")
            self._v3_state_revision += 1
            revision = self._v3_state_revision
            session_id = self._agent_id
            transition_pending = self._v3_transition_pending
            response = self._client.sessions.get(agent_session_id=session_id)
            if revision == self._v3_state_revision and session_id == self._agent_id and not transition_pending and not self._v3_transition_pending:
                self._set_v3_status(response, default="running")
            return response
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        return self._agents.get(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    def get_turns(
        self,
        *,
        page_index: typing.Optional[int] = None,
        page_size: typing.Optional[int] = None,
        options: typing.Optional["GetTurnsOptions"] = None,
    ) -> GetTurnsAgentsResponse:
        """Get turn-by-turn analytics and timing details for this session."""
        if self._session_backend is not None:
            raise NotImplementedError("get_turns is not documented for stored or ephemeral sessions")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {}
        if options is not None:
            kwargs.update(options)
        if page_index is not None:
            kwargs["page_index"] = page_index
        if page_size is not None:
            kwargs["page_size"] = page_size

        return self._agents.get_turns(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    def get_all_turns(
        self, *, page_size: typing.Optional[int] = None
    ) -> GetTurnsAgentsResponse:
        """Get all turn analytics pages for this session.

        Raises ``RuntimeError`` if the server's pagination metadata is missing
        the fields required to advance, or if requesting the next page returns
        a page index that did not advance.
        """
        if self._session_backend is not None:
            raise NotImplementedError("get_all_turns is not documented for stored or ephemeral sessions")
        response = self.get_turns(page_index=1, page_size=page_size)
        all_turns = self._response_turns(response)
        pagination = self._response_pagination(response)
        current_page = self._page_value(pagination, "page_index") or 1
        while (
            pagination is not None
            and self._page_value(pagination, "is_last_page") is False
        ):
            total_pages = self._page_value(pagination, "total_pages")
            returned_index = self._page_value(pagination, "page_index")
            if returned_index is None and total_pages is None:
                raise RuntimeError(
                    "get_all_turns pagination cannot continue: response must include "
                    "page_index, total_pages, or is_last_page=true."
                )
            if total_pages is not None and current_page >= total_pages:
                break
            next_page = current_page + 1
            response = self.get_turns(page_index=next_page, page_size=page_size)
            all_turns.extend(self._response_turns(response))
            pagination = self._response_pagination(response)
            returned_index = (
                self._page_value(pagination, "page_index") if pagination else None
            )
            if returned_index is not None:
                if (
                    returned_index <= current_page
                    and self._page_value(pagination, "is_last_page") is not True
                ):
                    raise RuntimeError(
                        f"get_all_turns pagination did not advance: requested page {next_page}, "
                        f"received page {returned_index}."
                    )
                current_page = returned_index
            else:
                total_pages = (
                    self._page_value(pagination, "total_pages") if pagination else None
                )
                is_last_page = (
                    self._page_value(pagination, "is_last_page") if pagination else None
                )
                if total_pages is None and is_last_page is not True:
                    raise RuntimeError(
                        "get_all_turns pagination cannot continue: response must include "
                        "page_index, total_pages, or is_last_page=true."
                    )
                current_page = next_page
        return self._with_all_turns(response, all_turns)


class AsyncAgentSession(_AgentSessionBase):
    """Async version of :class:`AgentSession` for use with :class:`AsyncAgora`.

    Use :meth:`Agent.create_async_session` to create a session — this is the
    recommended entry point.

    Examples
    --------
    >>> from agora_agent import AsyncAgora, Area, Agent, OpenAI, ElevenLabsTTS
    >>>
    >>> client = AsyncAgora(area=Area.US, app_id="...", app_certificate="...")
    >>> agent = Agent(client=client, instructions="You are helpful.")
    >>> agent = agent.with_llm(OpenAI(api_key="...", base_url="https://api.openai.com/v1/chat/completions", model="gpt-4")).with_tts(ElevenLabsTTS(key="...", model_id="...", voice_id="...", base_url="wss://api.elevenlabs.io/v1"))
    >>> session = agent.create_async_session(
    ...     channel="room-123",
    ...     agent_uid="1",
    ...     remote_uids=["100"],
    ...     name="assistant",
    ... )
    >>> agent_id = await session.start()
    >>> await session.say("Hello!")
    >>> await session.stop()
    """

    @classmethod
    async def get(cls, client, session_id: str) -> "AsyncAgentSession":
        """Retrieve a Platform session by agent_session_id without starting a new run."""
        from ..pool_client import AsyncAgora
        if not isinstance(client, AsyncAgora):
            raise TypeError("Session requires AsyncAgora")
        session = cls._existing(client, session_id)
        await session.get_info()
        return session

    async def start(self) -> str:
        """Start the agent session.

        Returns
        -------
        str
            The agent ID.

        Raises
        ------
        RuntimeError
            If the session is not in a startable state.
        ValueError
            If avatar/TTS configuration is invalid.
        """
        if self._session_backend is not None:
            check_previous = self._check_v3_start()
            self._begin_v3_transition()
            if check_previous:
                current, lookup_error = None, None
                try:
                    try:
                        current = await self._client.sessions.get(agent_session_id=self._agent_id)
                    except Exception as error:
                        lookup_error = error
                    self._v3_ended = self._v3_previous_ended(current, lookup_error)
                except BaseException:
                    self._end_v3_transition()
                    raise
            previous = self._begin_v3_start()
            sent = False
            try:
                raw_resource = self._client.sessions.with_raw_response
                method = raw_resource.start if self._session_backend["stored"] else raw_resource.start_ephemeral
                from .session_backend import prepare_start_body
                body = prepare_start_body(self)
                sent = True
                return self._finish_v3_start(await method(**body))
            except BaseException as error:
                self._fail_v3_start(error, previous, sent=sent)
                raise
        if self._status not in ("idle", "stopped", "error"):
            raise RuntimeError(f"Cannot start session in {self._status} state")

        self._validate_avatar_config()
        self._status = "starting"

        try:
            pipeline_id = (
                self._pipeline_id
                if self._pipeline_id is not None
                else self.agent.pipeline_id
            )
            if self._token:
                token_opts: typing.Dict[str, typing.Any] = {"token": self._token}
            else:
                token_opts = {
                    "app_id": self._app_id,
                    "app_certificate": self._app_certificate,
                    "expires_in": self._expires_in,
                }

            skip_categories, allow_missing_categories = (
                self._vendor_validation_categories(pipeline_id)
            )
            properties = self._build_start_properties(
                token_opts,
                skip_vendor_validation_categories=skip_categories,
                allow_missing_vendor_categories=allow_missing_categories,
            )
            resolved_preset, resolved_properties = resolve_session_presets(
                self._preset,
                properties,
            )

            apply_preview_shape(resolved_properties)
            self._bind_session_clients(required_preview_features(resolved_properties))

            if self._debug:
                print("[Agora Debug] Starting agent session...")
                if hasattr(self._client, "get_current_url"):
                    print("[Agora Debug] API Endpoint:", self._api_base_url)
                print(
                    "[Agora Debug] Request:",
                    redact_secrets(
                        {
                            "appid": self._app_id,
                            "name": self._name,
                            "preset": resolved_preset,
                            "pipeline_id": pipeline_id,
                            "properties": resolved_properties,
                        }
                    ),
                )

            request_properties = self._request_properties_for_start(
                resolved_properties,
                resolved_preset=resolved_preset,
                pipeline_id=pipeline_id,
            )

            response = await self._agents.start(
                self._app_id,
                name=self._name,
                properties=request_properties,
                preset=resolved_preset,
                pipeline_id=pipeline_id,
                request_options=self._request_options(),
            )

            self._agent_id = (
                response.agent_id if hasattr(response, "agent_id") else None
            )
            self._status = "running"
            self._emit("started", {"agent_id": self._agent_id})
            return self._agent_id or ""
        except Exception as e:
            self._status = "error"
            self._emit("error", e)
            raise

    async def stop(self) -> None:
        """Stop the agent session.

        Succeeds if the session has already ended or is already stopping. The
        service stops sessions asynchronously, so ``status`` can be
        ``stopping`` afterwards. ``stopped`` is emitted once this call confirms
        that the session has ended.

        If the request fails, the session may still be running. It keeps its ID,
        and you can call ``stop()`` again.
        """
        if self._session_backend is not None:
            session_id = self._check_v3_stop()
            self._begin_v3_transition()
            self._status = "stopping"
            try:
                response = await self._client.sessions.stop(agent_session_id=session_id)
            except BaseException as error:
                if self._fail_v3_stop(error):
                    return
                raise
            self._finish_v3_stop(response)
            return
        if self._status != "running":
            raise RuntimeError(f"Cannot stop session in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        self._status = "stopping"

        try:
            await self._agents.stop(
                self._app_id, self._agent_id, request_options=self._request_options()
            )
            self._status = "stopped"
            self._emit("stopped", {"agent_id": self._agent_id})
        except ApiError as e:
            if e.status_code == 404:
                self._status = "stopped"
                self._emit("stopped", {"agent_id": self._agent_id})
                return
            self._status = "error"
            self._emit("error", e)
            raise
        except Exception as e:
            self._status = "error"
            self._emit("error", e)
            raise

    async def speak(
        self,
        text: str,
        *,
        if_busy: typing.Optional[platform_types.SpeakIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
    ) -> platform_types.SessionActionReceipt:
        """Speak ``text`` directly in a running Platform session."""
        if self._session_backend is None:
            raise NotImplementedError("speak is only supported for Platform sessions; use say() for legacy v2 sessions")
        if self._status not in _ACTIVE_STATUSES or not self._agent_id:
            raise RuntimeError(f"Cannot speak in {self._status} state")
        kwargs: typing.Dict[str, typing.Any] = {"agent_session_id": self._agent_id, "text": text}
        if if_busy is not None:
            kwargs["if_busy"] = if_busy
        if interruption is not None:
            kwargs["interruption"] = interruption
        return await self._client.sessions.speak(**kwargs)

    async def inject(
        self,
        messages: typing.List[platform_types.InjectMessage],
        *,
        if_busy: typing.Optional[platform_types.InjectIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
    ) -> platform_types.SessionActionReceipt:
        """Inject a user message into a running Platform session."""
        if self._session_backend is None:
            raise NotImplementedError("inject is only supported for Platform sessions; use think() for legacy v2 sessions")
        if self._status not in _ACTIVE_STATUSES or not self._agent_id:
            raise RuntimeError(f"Cannot inject in {self._status} state")
        kwargs: typing.Dict[str, typing.Any] = {"agent_session_id": self._agent_id, "messages": messages}
        if if_busy is not None:
            kwargs["if_busy"] = if_busy
        if interruption is not None:
            kwargs["interruption"] = interruption
        return await self._client.sessions.inject(**kwargs)

    async def say(
        self,
        text: str,
        priority: typing.Optional[str] = None,
        interruptable: typing.Optional[bool] = None,
        *,
        if_busy: typing.Optional[platform_types.SpeakIfBusy] = None,
        interruption: typing.Optional[platform_types.ActionInterruptionPolicy] = None,
        options: typing.Optional["SayOptions"] = None,
    ) -> typing.Any:
        """Send a message to be spoken by the agent.

        Parameters
        ----------
        text : str
            The text to speak.
        priority : str, optional
            Priority of the message (``INTERRUPT``, ``APPEND``, ``IGNORE``).
        interruptable : bool, optional
            Whether the message can be interrupted by the user.
        if_busy : SpeakIfBusy, optional
            Platform session busy policy (``interrupt``, ``queue``, ``drop``).
        interruption : ActionInterruptionPolicy, optional
            Platform session interruption policy (``inherit``, ``off``).
        """
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot say in {self._status} state")
            resolved_if_busy, resolved_interruption = self._resolve_v3_say_options(
                priority, interruptable, if_busy, interruption, options
            )
            return await self.speak(text, if_busy=resolved_if_busy, interruption=resolved_interruption)
        if if_busy is not None or interruption is not None:
            raise ValueError("if_busy and interruption are only supported on Platform sessions")
        if self._status != "running":
            raise RuntimeError(f"Cannot say in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {"text": text}
        if options is not None:
            kwargs.update(options)
        if priority is not None:
            kwargs["priority"] = priority
        if interruptable is not None:
            kwargs["interruptable"] = interruptable

        await self._agents.speak(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    async def interrupt(self) -> typing.Any:
        """Interrupt the agent while it is speaking or thinking."""
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot interrupt in {self._status} state")
            return await self._client.sessions.interrupt(agent_session_id=self._agent_id)
        if self._status != "running":
            raise RuntimeError(f"Cannot interrupt in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        await self._agents.interrupt(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    async def history(self) -> platform_types.SessionHistory:
        """Read the Platform session's conversation history (``GET /sessions/{id}/history``).

        Returns a :class:`~agora_agent.v3.types.SessionHistory` with ``status``,
        optional ``start_ts`` (Unix seconds) and ``items`` (oldest first). Replace
        any previous view on each read; the runtime may merge entries and omit
        older turns. Unknown additive response fields are returned unchanged.

        Only the session ID is checked locally, so the server decides whether
        history is available: ``403 HistoryDisabled`` (retention ``none``),
        ``404 TaskNotFound`` and ``409 TaskNotRunning`` raise ``V3ApiError``.
        """
        if self._session_backend is None:
            raise NotImplementedError("history is only supported for Platform sessions; use get_history() for legacy v2 sessions")
        if not self._agent_id:
            raise RuntimeError(f"Cannot read history in {self._status} state; start the session first")
        return await self._client.sessions.history(agent_session_id=self._agent_id)

    async def think(
        self,
        text: str,
        *,
        on_listening_action: typing.Optional[AgentThinkRequestOnListeningAction] = None,
        on_thinking_action: typing.Optional[AgentThinkRequestOnThinkingAction] = None,
        on_speaking_action: typing.Optional[AgentThinkRequestOnSpeakingAction] = None,
        interruptable: typing.Optional[bool] = None,
        metadata: typing.Optional[typing.Dict[str, str]] = None,
        options: typing.Optional["ThinkOptions"] = None,
    ) -> AgentThinkResponse:
        """Inject a custom text instruction into the current session pipeline.

        In API v2.7, omitting ``on_listening_action`` uses the server default
        ``"interrupt"``. Pass ``on_listening_action="inject"`` explicitly to
        preserve the pre-v2.7 behavior.
        """
        if self._session_backend is not None:
            raise NotImplementedError("think is not supported for Platform sessions; use inject() instead")
        if self._status != "running":
            raise RuntimeError(f"Cannot think in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {"text": text}
        if options is not None:
            kwargs.update(options)
        if on_listening_action is not None:
            kwargs["on_listening_action"] = on_listening_action
        if on_thinking_action is not None:
            kwargs["on_thinking_action"] = on_thinking_action
        if on_speaking_action is not None:
            kwargs["on_speaking_action"] = on_speaking_action
        if interruptable is not None:
            kwargs["interruptable"] = interruptable
        if metadata is not None:
            kwargs["metadata"] = metadata

        return await self._require_agent_management().agent_think(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    async def update(self, properties: typing.Any) -> None:
        """Update the agent configuration at runtime.

        Parameters
        ----------
        properties : UpdateAgentsRequestProperties
            Partial configuration to update.
        """
        if self._session_backend is not None:
            if self._status not in _ACTIVE_STATUSES or not self._agent_id:
                raise RuntimeError(f"Cannot update in {self._status} state")
            from .session_backend import update_body
            await self._client.sessions.update(agent_session_id=self._agent_id, **update_body(properties))
            return
        if self._status != "running":
            raise RuntimeError(f"Cannot update in {self._status} state")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        from .session_backend import legacy_update_body
        await self._agents.update(
            self._app_id,
            self._agent_id,
            properties=legacy_update_body(properties),
            request_options=self._request_options(),
        )

    async def get_history(self) -> typing.Any:
        """Get the conversation history."""
        if self._session_backend is not None:
            raise NotImplementedError("get_history is not documented for stored or ephemeral sessions; use history() instead")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        return await self._agents.get_history(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    async def get_info(self) -> typing.Any:
        """Get the current session info."""
        if self._session_backend is not None:
            if not self._agent_id:
                raise RuntimeError("No session ID available")
            self._v3_state_revision += 1
            revision = self._v3_state_revision
            session_id = self._agent_id
            transition_pending = self._v3_transition_pending
            response = await self._client.sessions.get(agent_session_id=session_id)
            if revision == self._v3_state_revision and session_id == self._agent_id and not transition_pending and not self._v3_transition_pending:
                self._set_v3_status(response, default="running")
            return response
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        return await self._agents.get(
            self._app_id, self._agent_id, request_options=self._request_options()
        )

    async def get_turns(
        self,
        *,
        page_index: typing.Optional[int] = None,
        page_size: typing.Optional[int] = None,
        options: typing.Optional["GetTurnsOptions"] = None,
    ) -> GetTurnsAgentsResponse:
        """Get turn-by-turn analytics and timing details for this session."""
        if self._session_backend is not None:
            raise NotImplementedError("get_turns is not documented for stored or ephemeral sessions")
        if not self._agent_id:
            raise RuntimeError("No agent ID available")

        kwargs: typing.Dict[str, typing.Any] = {}
        if options is not None:
            kwargs.update(options)
        if page_index is not None:
            kwargs["page_index"] = page_index
        if page_size is not None:
            kwargs["page_size"] = page_size

        return await self._agents.get_turns(
            self._app_id,
            self._agent_id,
            request_options=self._request_options(),
            **kwargs,
        )

    async def get_all_turns(
        self, *, page_size: typing.Optional[int] = None
    ) -> GetTurnsAgentsResponse:
        """Get all turn analytics pages for this session.

        Raises ``RuntimeError`` if the server's pagination metadata is missing
        the fields required to advance, or if requesting the next page returns
        a page index that did not advance.
        """
        if self._session_backend is not None:
            raise NotImplementedError("get_all_turns is not documented for stored or ephemeral sessions")
        response = await self.get_turns(page_index=1, page_size=page_size)
        all_turns = self._response_turns(response)
        pagination = self._response_pagination(response)
        current_page = self._page_value(pagination, "page_index") or 1
        while (
            pagination is not None
            and self._page_value(pagination, "is_last_page") is False
        ):
            total_pages = self._page_value(pagination, "total_pages")
            returned_index = self._page_value(pagination, "page_index")
            if returned_index is None and total_pages is None:
                raise RuntimeError(
                    "get_all_turns pagination cannot continue: response must include "
                    "page_index, total_pages, or is_last_page=true."
                )
            if total_pages is not None and current_page >= total_pages:
                break
            next_page = current_page + 1
            response = await self.get_turns(page_index=next_page, page_size=page_size)
            all_turns.extend(self._response_turns(response))
            pagination = self._response_pagination(response)
            returned_index = (
                self._page_value(pagination, "page_index") if pagination else None
            )
            if returned_index is not None:
                if (
                    returned_index <= current_page
                    and self._page_value(pagination, "is_last_page") is not True
                ):
                    raise RuntimeError(
                        f"get_all_turns pagination did not advance: requested page {next_page}, "
                        f"received page {returned_index}."
                    )
                current_page = returned_index
            else:
                total_pages = (
                    self._page_value(pagination, "total_pages") if pagination else None
                )
                is_last_page = (
                    self._page_value(pagination, "is_last_page") if pagination else None
                )
                if total_pages is None and is_last_page is not True:
                    raise RuntimeError(
                        "get_all_turns pagination cannot continue: response must include "
                        "page_index, total_pages, or is_last_page=true."
                    )
                current_page = next_page
        return self._with_all_turns(response, all_turns)
