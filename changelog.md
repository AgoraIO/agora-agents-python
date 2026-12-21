# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/).

## [v3.0.0-beta.1] — 2026-12-21

This is a beta. Install it with `pip install agora-agents==3.0.0b1`. Installing without a version still gets v2.

AgentKit now runs on the v3 Conversational AI API: configure an `Agent` once, then start a session with it or save it for reuse. Follow the [upgrade guide](docs/guides/v3-api-preview.md#upgrade-from-v2).

### Breaking changes

**Sessions**

- **Session type** — `agent.create_session()` started a v2 agent. It now creates a v3 ephemeral session. Use `agent.save()` and `saved.create_session()` to run a stored agent.
- **Session ID** — `session.start()` and `session.id` returned the v2 agent ID. They now return the `agent_session_id`.
- **One user per session** — `remote_uids=["*"]` or several UIDs → exactly one UID, the one your end user joins with.
- **Required stages** — A cascaded agent needs an LLM and a TTS vendor. Saving or starting one without them raises an error that names the missing stage.
- **Session options** — `enable_string_uid`, `preset`, `pipeline_id` and `expires_in` are rejected. String UIDs are detected from the value. Agents built with `pipeline_id` or `with_sal()` can't start or be saved.
- **Session name** — `name` was sent to the API. It is now only a local label. Use `labels` for metadata.
- **Stop status** — `session.stop()` always ended in `stopped`. The status is now what the API reports, often `stopping`. Call `get_info()` to confirm the end.
- **Start status** — A session can be `starting` after `start()` returns. Wait for `running` before calling `say()`, `inject()`, `interrupt()` or `update()`, or handle `409 TaskNotRunning`.
- **Session methods** — `think()` → `inject()`. `get_history()` → `history()`, while the session runs. `get_turns()` and `get_all_turns()` have no v3 equivalent.
- **Runtime updates** — `session.update()` accepts only `token`, `messages`, `llm.params`, `mllm.params` and `mllm.messages`.

**Settings that moved**

- **System prompt** — LLM `system_messages` and MLLM `instructions` → `agent.with_instructions()`.
- **Message history** — MLLM `messages` and other LLM history → `agent.with_messages()`.
- **Greeting** — `greeting_message` on the LLM or MLLM, and `with_greeting_configs()` → `agent.with_greeting(text, on=..., delay_ms=...)`. `greeting_audio_url` is removed.
- **Failure message and history limit** — `with_failure_message()` and `with_max_history()` → `failure_message` and `max_history` on the LLM vendor. MLLM vendors don't support `failure_message`.
- **Interruption** — `with_interruption()` → `interruption` inside `with_turn_detection()`.
- **Turn detection** — `mode`, `config` and the flat fields deprecated in v2 → `start_of_speech` and `end_of_speech`, each with a `type` and its settings beside it.
- **Filler words** — `enable` → `enabled`, and `fixed_time_config` and other nested settings move up one level.
- **Silence** — `parameters.silence_config` → `agent.with_silence()`.
- **Labels** — `agent.with_labels()` → `labels=` on the session or call.
- **Encryption** — `agent.with_rtc()` → `encryption=` on the session, with a named mode such as `aes_256_gcm2` instead of a number.
- **Audio scenario** — `agent.with_audio_scenario()` → `audio_scenario=` on the session.
- **Farewell and retention** — `parameters.farewell_config` → `graceful_stop=`, and `parameters.opt_out` → `data_policy={"retention": "none"}`, on the session or call.
- **Geofence** — `agent.with_geofence()` → `geofence=` on the session, with lowercase areas. The v3 API doesn't support it yet, so starting a session that sets it fails.
- **Tools** — `with_tools()` and `advanced_features.enable_tools` are removed. Set `tools` or `mcp_servers` on the LLM or MLLM vendor. Function tool names now allow only letters and digits (`get_weather` → `getWeather`), and each function tool needs a description and an `https://` URL.
- **Template variables** — LLM `template_variables` → `agent.with_variable()` and `values=` on the session.

**Removed**

- **Parameters** — `with_parameters()` and `with_advanced_features()` are removed. RTM is always on. `speak`, `enable_metrics`, `enable_error_message` and `data_channel` have no v3 equivalent.
- **`mllm_direct_audio`** — This parameter streams the caller's audio straight to the speech-to-speech model. It has no v3 field yet.
- **Preview gateway** — Early access providers used a separate preview gateway for the whole session. They now use the standard v3 endpoint, in ephemeral sessions only. Saving an agent that uses one raises `V3ValidationError`. See [early access providers](docs/guides/preview-endpoint.md).
- **Preview helpers** — `PREVIEW_API_BASE_URL`, `create_preview_session_clients`, `apply_preview_shape`, `PreviewFeatures.GEMINI_LIVE` and `PreviewFeatures.LIVE_MODELS` are removed.
- **Config types** — The types and constants for removed settings, such as `SessionParams`, `AdvancedFeatures`, `InterruptionConfig`, `GeofenceConfig`, `RtcConfig`, `LlmGreetingConfigs` and `DataChannel`, are removed. `TurnDetectionConfig`, `SilenceConfig` and the `FillerWords*` types are now typed dictionaries instead of Pydantic models.
- **TTS `skip_patterns`** — Numeric patterns are rejected on v3 sessions.

**Client**

- **Low-level client** — `client.agents` started and stopped v2 agents. It now manages saved agents. Use `client.sessions` for running ones.
- **Host and area** — Requests went to a regional host chosen by `area`. AgentKit sessions and v3 resources now use `https://agents.api.agora.io` for every global area. `area` still selects the host for `client.telephony`, `client.phone_numbers` and `client.agent_management`, and the default ASR vendor. Set `V3Options(base_url=...)` or `AGORA_AGENTS_V3_BASE_URL` to change the v3 host.
- **Global regions only** — V3 doesn't support `Area.CN` or the CN vendors yet. Starting a session or calling a v3 resource from an `Area.CN` client raises `V3ConfigurationError`. Stay on v2.21 if you use them, or set a v3 base URL.
- **Calls, numbers and campaigns** — `client.numbers`, `client.campaigns` and outbound calls require `customer_id` and `customer_secret`. An App Certificate or token isn't enough.
- **Retries** — v3 writes are never retried automatically, even with `max_retries`. Pass `idempotency_key` to make a session start safe to retry.
- **Errors** — v3 network failures raise `V3ConnectionError` or `V3TimeoutError` instead of `httpx` exceptions. HTTP errors raise `V3ApiError`, which is still an `ApiError`. Rejected input raises `V3ValidationError`, which is still a `ValueError`.
- **Generated base clients** — `Agora` and `AsyncAgora` in `agora_agent.client` no longer take `username` and `password`. Pass `authorization`.
- **Agora-managed MiniMax models** — `speech_2_6_turbo` and `speech_2_8_turbo` → `speech-2.6-turbo` and `speech-2.8-turbo`. The v3 API rejects the underscore spelling.

### Added

- **Saved agents** — `agent.save()`, `SavedAgent.get()`, `saved.update()` and `saved.delete()`, with async versions. Saved agents reference stored credentials with `secret_ref()`.
- **Phone calls** — `agent.call()` and `saved.call()` place outbound calls. `saved.assign_number()` answers inbound ones.
- **Campaigns, secrets and numbers** — `client.campaigns`, `client.secrets` and `client.numbers`.
- **Session actions** — `speak()` and `inject()`, with busy and interruption policies, and `history()` for the live conversation.
- **Session retrieval** — `AgentSession.get(client, session_id)` controls a running session after a restart.
- **Session options** — `values`, `labels`, `max_duration`, `idempotency_key`, `graceful_stop` and `data_policy`.
- **Variables** — `with_variable()` defines typed inputs and values to extract from the conversation.
- **Turn detection** — `manual` start and end of speech for push-to-talk, and `interrupt_duration_ms` and `prefix_padding_ms` for semantic start of speech.
- **Structured errors** — Every v3 error derives from `AgoraV3Error`. API errors expose `reason`, `detail` and `request_id`.
- **String user IDs in tokens** — `generate_convo_ai_token` accepts a string user account as well as a number.
- **Optional area** — `area` can be omitted when creating a client. It defaults to `Area.US`.
- **MIT license** — The packages now include a license.
- **Early access header** — The SDK adds the `agora-feature` header that an early access provider needs, for low-level `client.sessions.start_ephemeral()` calls too.

### Changed

- **User IDs** — AgentKit sends numeric RTC user IDs as decimal strings, such as `"1002"`, and leaves other IDs unchanged.
- **MiniMax TTS** — `voice_setting.speed` defaults to `1` when it isn't set.
- **Sarvam TTS** — The default model is `bulbul:v3`.
- **App credentials** — An App ID or App Certificate that contains spaces is rejected.
- **Debug logs** — Every value in nested `headers` maps is masked, and secret writes are never logged.
- **Session debug output** — `debug=True` on a session prints each API call it makes, not only the start request.

### Fixed

- **Failed stops** — A session whose `stop()` failed keeps its ID, so you can call `stop()` again. `stop()` and `client.stop_agent()` succeed when the session has already ended or is already stopping.
- **Duplicate sessions** — `start()` checks a previous session that might still be running before it starts another. It won't dial a phone number twice after an unclear failure unless the session has an `idempotency_key`.
- **Tencent TTS** — `secret_id` and `secret_key` are sent as credentials.
- **Gemini Live turn detection** — `START_SENSITIVITY_*` and `END_SENSITIVITY_*` values are accepted.
- **`Retry-After` handling** — The client now respects the `retry-after-ms` response header.
- **`Pool` export** — `from agora_agent import Pool` and `from agora_agent import *` work again.

## [v3.0.0-alpha.4] — 2026-11-06

- Add `generate_client_token` for front-end token routes. It grants RTC and RTM only, with no ConvoAI service, so client tokens cannot authenticate ConvoAI REST calls. It accepts a numeric UID or a string user account.
- Add a structured v3 error taxonomy shared with the Go and TypeScript SDKs. Every error raised by `client.v3.*` and the AgentKit stored-agent, session and number helpers now derives from `AgoraV3Error` and is exactly one of `V3ValidationError` (input rejected before any request; also `ValueError`), `V3ConfigurationError` (invalid origin, client headers or authentication setup; also `ValueError`), `V3ConnectionError` (also `ConnectionError`) with subtype `V3TimeoutError` (also `TimeoutError`), or `V3ApiError` (non-2xx responses and 2xx responses that violate the API contract; also `ApiError`). `V3ApiError` adds `raw_body`, `detail`, `reason`, `request_id` (`Agora-Request-Id`) and `violation`. `PreconditionFailedError` now subclasses `V3ApiError` and keeps `latest()`; `UnsupportedFieldError`, `SecretRefNotSupportedError` and `NumberNotFoundError` (still a `LookupError`) now subclass `V3ValidationError`. All are exported from `agora_agent.v3` and the package root. v2 and generated (non-v3) error behavior is unchanged.
  - **Migration:** `except ValueError`, `except ApiError` and `except PreconditionFailedError` keep working. Network failures and timeouts on v3 operations no longer leak raw `httpx` exceptions: replace `except httpx.TransportError` / `httpx.TimeoutException` with `except V3ConnectionError` / `V3TimeoutError` (the original `httpx` exception is `error.__cause__`). `str()` of a v3 HTTP error is now `v3 request failed with status <code>: <reason>: <detail> (request ID: <id>)` instead of the generated `headers: ..., status_code: ..., body: ...` dump; read `.status_code`, `.body`, `.reason`, `.detail` and `.request_id` instead of parsing the message. 2xx responses the SDK cannot use now raise `V3ApiError` with the real 2xx status and `.violation` set: a missing or repeated pagination cursor and a missing `ETag` before a guarded update (previously `ValueError`), a session start response without `agent_session_id` (previously `RuntimeError`), and a non-empty 2xx body that is not valid JSON (previously returned as the raw text); catch `V3ApiError` or `AgoraV3Error` instead.
- Treat a blank or whitespace-only `V3Options.base_url` or `AGORA_AGENTS_V3_BASE_URL` value as unset instead of raising an origin error, and ignore surrounding whitespace. This matches the Go and TypeScript SDKs.

## [v3.0.0-alpha.3] — 2026-10-30

- Support Basic REST authentication with `customer_id`/`customer_secret` alongside Token007 authentication in synchronous and asynchronous clients. Optional App Certificate signing remains available for RTC transport tokens.

- Include the ConvoAI service in SDK-generated authorization tokens by integrating the latest production token builder fix. Regression tests verify service grants, signatures and sync/async Platform session request headers.
- Preserve ASR provider language parameters for AssemblyAI, Google, Microsoft, Sarvam and Speechmatics, alongside the interaction language.
- Default Sarvam TTS to `bulbul:v3`, preserving explicit model overrides.
- Reject malformed App ID/certificate values, including whitespace.

## [v3.0.0-alpha.2] — 2026-10-29

- Correct Platform provider IDs, Gemini and Bedrock credentials, ASR language/keywords/endpoints, and HeyGen mapping. Managed OpenAI model availability is validated by the service.
- Add explicit ephemeral-session and outbound-call helpers, full inbound call policies, RTC token generation for fixed numeric UIDs, Azure resource names, optional session analysis and secret-key metadata.
- Fix Pydantic import configuration warnings and document Windows source checkout requirements.
- Preserve Gemini credentials during endpoint normalization and capture RTC signing identity per session. Retain generated RTC tokens across failed-start retries, refresh them for new unkeyed session lifecycles, and leave unsupported UIDs to server provisioning.

## [v3.0.0-alpha.1] — 2026-10-28

- Shared root OpenAPI JSON/YAML, local reproducible wire generator, sync/async/raw session PATCH, and cascaded-only preview contracts.
- Realtime/MLLM configurations and runtime updates are rejected by preview APIs before network access; existing inline MLLM sessions remain supported.
- BYOK `credential.fields` preserves vendor credential names; saved writes require explicit secret references, ephemeral sessions permit inline values.
- Optional RTC UID, inbound/voicemail end-call policies, SIP IPv4 allowlists, campaign create retention, 50,000-contact / 10 MiB limits. Removed campaign retry fields are rejected.
- Six idempotent POST operations use optional 1–256 visible ASCII keys, 24-hour replay and replay response headers. No automatic write retries or region availability gates.

### Preview rollout

The current stored-agent, session and campaign preview rollout is available in the US only (PM confirmation, 2026-10-27). Availability may expand as rollout progresses.

## [v2.21.0] — 2026-12-17

### Added

- **Rime Prism speech-to-speech** — Added `RimePrism` speech-to-speech MLLM (Rime Prism), served through Agora's preview endpoint. It sends `mllm.vendor: "rime"` and takes `api_key` (required; empty or whitespace-only is rejected). `voice` defaults to `aurora` and `url` to the Rime Prism realtime endpoint `wss://prism.api.rime.ai/v1/realtime` (`RIME_PRISM_URL`); an empty or whitespace-only `url` uses the default, and `voice` falls back to `params["voice"]` before `aurora`. `instructions` is optional and becomes the first `system` entry in `mllm.messages`, ahead of any `messages`. `turn_detection` defaults to `{"mode": "server_vad"}`. Optional `greeting_message`, `failure_message`, `params`, `tools`, and `mcp_servers` are also accepted; `params` entries are merged into `mllm.params` (typed options win). Prism waits for the caller to finish speaking: short backchannels such as "mm-hm" do not cut its reply, while an explicit interruption does. Each Rime API key supports one concurrent session.
- **Rime Prism routing** — A session goes to the preview endpoint with `agora-feature: avatar-actions` for its whole lifecycle whenever the resolved `mllm.vendor` is `rime`, so no extra setup is needed. `RimePrism` and hand-written configs route the same way. `RimeTTS` (`tts.vendor: "rime"`) stays on production.
- **`mllm_direct_audio` session parameter** — `with_parameters({"mllm_direct_audio": True})` (or `parameters={"mllm_direct_audio": True}`) streams caller audio straight to the speech-to-speech model for lower latency (about 250–300 ms lower in our measurements). It applies only with server VAD (`turn_detection` mode `server_vad`), mono audio, SAL off, and no SIP. It is set when the agent joins; an update cannot change it. The SDK never sets it automatically.
- **Gradium two-voice TTS** — `GradiumTTS` accepts `speakers`, a list of `GradiumSpeaker(name=..., voice_id=...)`, sent in order as `tts.params.speakers`. The LLM tags each turn with the speaker's name in braces, for example `{Harper} Hi! {Nolan} Hello.`; a tag sets the voice until the next tag, and each reply starts with the first speaker. `speakers` must be a non-empty list, each `name` and `voice_id` must be non-blank, names must be unique (case-sensitive) and must not contain `{` or `}`, and `voice_id` cannot be set at the same time; otherwise a validation error is raised.
- **Gradium two-voice routing** — A session goes to the preview endpoint with `agora-feature: avatar-actions` for its whole lifecycle whenever the resolved `tts.vendor` is `gradium` and `tts.params.speakers` is a non-empty list, so no extra setup is needed. Hand-written configs route the same way. Single-voice Gradium stays on production with no feature header.
- **New public constants** — `RimePrism`, `RIME_PRISM_URL`, `GradiumSpeaker`, `PreviewFeatures.RIME_PRISM` (`"avatar-actions"`), and `PreviewFeatures.GRADIUM_SPEAKERS` (`"avatar-actions"`). `SessionParamsInput` now includes `mllm_direct_audio`.

## [v2.20.0] — 2026-12-16

### Added

- **Gemini Live 1 preview model** — `GeminiLive` now supports `models/gemini-live-1` (`GeminiLiveModels.LIVE_1`, Gemini Live 1). It accepts `thinking_level` (`low`, `medium`, `high`) and routes to the preview endpoint with `agora-feature: gemini` from the model name alone. It is listed in `GEMINI_LIVE_MODEL_TABLE` and `GEMINI_PREVIEW_MLLM_MODELS`. Pass the ID with the `models/` prefix; the bare `gemini-live-1` is not recognized.
- **Gemini Live Duplex 1 preview model** — New `GeminiLiveDuplex` MLLM vendor for the Gemini Live Duplex 1 full-duplex voice model, which only works with the Interactions API and so cannot run on `GeminiLive`. It sends `mllm.vendor: "gemini_duplex"` with `mllm.url` defaulting to `wss://generativelanguage.googleapis.com/v1beta/interactions/live`, and takes `api_key` (required), `model` (default `GeminiLiveDuplexModels.LIVE_DUPLEX_1`, `models/gemini-live-duplex-1`), `url`, `voice`, `language`, `instructions`, `thinking_level`, `google_search`, `greeting_message` and `failure_message`. `thinking_level`, `google_search`, `voice`, `language` and `instructions` go in `mllm.params` and are omitted when unset. `turn_detection` is always sent as `{"mode": "server_vad"}`; any other mode is rejected. Limits: English (en-US) only, server VAD only, no conversation history or text input, prebuilt voices only.
- **Gemini Live Duplex routing** — Any session whose resolved `mllm.vendor` is `gemini_duplex`, including hand-written configs, goes to the preview endpoint with `agora-feature: gemini` for the whole session lifecycle, sync and async.
- **Guard** — `GeminiLive(model="models/gemini-live-duplex-1")` (or `gemini-live-duplex-1`) now raises an error that points to `GeminiLiveDuplex`.
- **New public constants** — `GeminiLiveDuplex`, `GeminiLiveDuplexModels` and `GEMINI_LIVE_DUPLEX_URL`.

## [v2.19.0] — 2026-12-16

### Added

- **Speko speech providers** — Added global `SpekoSTT` and `SpekoTTS` for Engine v2.17. Both require a Speko API key, and TTS also requires a sample rate. ASR language follows the agent's turn-detection configuration.
- **Speko LLM** — Added global `SpekoLLM` for the OpenAI-compatible Speko Router endpoint. It defaults to model `auto` with `reasoning_effort="none"`. The generated LLM configuration also accepts `reasoning_effort`.

## [v2.18.0] — 2026-12-15

### Added

- **Soniox Omnio** — Added `SonioxOmnio` speech-to-speech MLLM (Soniox Omnio). It sends `mllm.vendor: "soniox"` and takes `api_key` (required; empty or whitespace-only is rejected). `voice` defaults to `Emma`, `model` to `omnio-v1`, and `url` to `wss://interactions-rt.soniox.com/v1/interactions-websocket`; empty or whitespace-only values use these defaults. `instructions` is optional and becomes the first `system` entry in `mllm.messages`, ahead of any `messages`; `mllm.messages` is omitted when there is nothing to send. Optional `greeting_message`, `failure_message`, `single_language`, `initial_language`, `language_hints`, `speed` (`0.7` to `1.3`; Soniox rejects other values), `params`, `tools`, and `mcp_servers` are sent only when set. `params` entries are sent in `mllm.params` unchanged (typed options win), so other Soniox Omnio session fields such as `timezone` can be set there. Omnio decides end of turn and transcribes callers itself, so there is no `turn_detection` or `input_audio_transcription` option, and both are rejected inside `params`.
- **Soniox Omnio routing** — Soniox Omnio is served through Agora's preview endpoint. A session goes there with `agora-feature: avatar-actions` for its whole lifecycle whenever the resolved `mllm.vendor` is `soniox`, whatever the model. `SonioxOmnio` and hand-written configs route the same way.
- **New public constants** — `PreviewFeatures.SONIOX_OMNIO` (`"avatar-actions"`), `SonioxOmnioModels.V1` (`"omnio-v1"`), and `SONIOX_OMNIO_URL`.

## [v2.17.0] — 2026-12-14

### Added

- **Fish Audio Realtime-1 Mini (preview)** — New `FishAudioRealtime` MLLM vendor for Fish Realtime-1 Mini, a speech-to-speech model that speaks the OpenAI Realtime protocol. It takes `api_key` and `voice` (both required; a missing or empty `voice` raises a validation error) plus the same optional fields as `OpenAIRealtime`, except `input_audio_transcription`, which is not accepted. `model` defaults to `realtime-1-mini`, and `url` to `wss://api.fish.audio/v1/realtime`. Caller transcripts are on by default; Fish transcribes with its own model, and each caller transcript arrives once per completed turn. It still sends `mllm.vendor: "openai"`, so `to_config()` equals the body of `OpenAIRealtime(url=..., model=..., ...)` with the same fields, and `OpenAIRealtime` with the Fish URL keeps working unchanged.
- **Fish Audio preview routing** — A session goes to the preview endpoint with `agora-feature: fish-audio` when the resolved `mllm.vendor` is `openai`, `mllm.url` is exactly `wss://api.fish.audio/v1/realtime`, and `mllm.params.model` is `realtime-1-mini`. `FishAudioRealtime`, `OpenAIRealtime`, and hand-written configs that match route the same way. A custom URL or another model stays on production.
- **Gemini ASR preview models** — `GeminiSTT` models `gemini-transcribe-live-1` and `gemini-transcribe-1` (available as `GeminiSTTModels.TRANSCRIBE_LIVE_1` and `GeminiSTTModels.TRANSCRIBE_1`) route to the preview endpoint with `agora-feature: gemini`. The default `gemini-3.5-transcribe-live` and all other model IDs stay on production.
- **Whole-lifecycle routing** — Preview routing covers start, stop, say, interrupt, and history for the full session lifecycle, on both sync and async sessions and on hand-written configs.
- **New public constants** — `PreviewFeatures.FISH_AUDIO` (`"fish-audio"`), `FishAudioRealtimeModels.MINI` (`"realtime-1-mini"`), `GeminiSTTModels.TRANSCRIBE_LIVE_1`, `GeminiSTTModels.TRANSCRIBE_1`, and `FISH_AUDIO_REALTIME_URL`.

### Known limitations

- `client.stop_agent()` targets production only, so it cannot stop a preview agent by ID. Use `session.stop()`, or build clients with `create_preview_session_clients(client, [PreviewFeatures.FISH_AUDIO])` and stop through those.

## [v2.16.0] — 2026-12-03

### Added

- **Gemini Live preview models** — `GeminiLive` now supports `gemini-4-live` (`GeminiLiveModels.LIVE_4`) and `gemini-4-live-translate` (`GeminiLiveModels.LIVE_4_TRANSLATE`). They use the GA Gemini 3.8 Live builder and send the same body as `models/gemini-3.8-live`, apart from the model name. `gemini-4-live` accepts `thinking_level` (`low`, `medium`, `high`), sent as `mllm.params.thinking_level` as for `models/gemini-3.8-live-extended-thinking` and omitted when unset.
- **Gemini preview routing** — The model name alone routes these sessions, including hand-written configs, to the preview endpoint with `agora-feature: gemini` for the full session lifecycle. Other Gemini Live models keep production routing.
- **Gemini Live model table** — `GEMINI_LIVE_MODEL_TABLE` lists each Gemini Live model, its preview feature, and whether it accepts `thinking_level`, and drives both the builder choice and preview routing. `GEMINI_PREVIEW_MLLM_MODELS` and `PreviewFeatures.GEMINI` are derived from it.
- **Translation options** — `GeminiLive(translate_to=..., echo_target_language=...)`, used with `gemini-4-live-translate`, send `params.translate_to` and `params.echo_target_language` whenever set.

### Changed

- Start requests no longer serialize explicit `null` values for absent `asr`, `llm`, `tts`, `preset`, or `pipeline_id`. Those keys are now omitted, matching Go and TypeScript. This applies to all sessions, including GA MLLM sessions.
- Preview routing now targets `https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent`. The legacy `https://partner.ai.agora.io/preview/api/conversational-ai-agent` preview environment is deprecated.

### Fixed

- **RTM metrics missing in MLLM sessions** — MLLM sessions now enable MLLM with `advanced_features.enable_mllm: true` and no longer send `mllm.enable`. Live A/B tests showed that with `mllm.enable` in the start body, alone or together with `advanced_features.enable_mllm`, RTM `message.metrics` (such as ttfb) never arrived, while audio and transcripts worked. This applies to every MLLM vendor (Gemini Live GA and preview, OpenAI Realtime, OpenAI GPT Live, Azure OpenAI Realtime, xAI Grok, Vertex AI, Qwen Omni), in all areas and on both production and preview routes. `enable_mllm` is merged with any caller `advanced_features` such as `enable_rtm`. `mllm.enable` is dropped if a custom vendor config returns it. Cascading sessions never send `enable_mllm`, and a caller-set `enable_mllm` is dropped there. This is currently a known Conversational AI API bug, reported to the API team; the SDK may return to `mllm.enable` once it is fixed. Only Gemini Live was verified.
- **Session debug output** — `debug=True` now prints the start request as sent: the JSON body (no `appid`, and no `preset` or `pipeline_id` unless set), the URL with the project ID redacted, and the request headers, including `agora-feature`, with credentials redacted.

## [v2.15.0] — 2026-11-19

### Breaking Changes

- **Hume TTS support removed** — Hume retired its legacy TTS API on 2026-11-13. As a result, Agents SDK removes support for Hume TTS in AgentKit. Applications using Hume TTS must migrate to another supported TTS provider.

### Added

- **ElevenLabs ASR** — Added the global `ElevenLabsSTT` provider with a required API key and additional parameters for Engine v2.16.
- **Fish Audio ASR** — Added the global `FishAudioSTT` provider with a required API key and additional parameters.
- **Qwen ASR** — Added the mainland China `agora_agent.cn.QwenSTT` provider with a required API key and additional parameters. Generated ASR types, public exports, and regional vendor catalogs support all three providers. Recognition language follows the agent's turn-detection configuration.

### Fixed

- **Multi-language turn detection** — `turn_detection["language"]` rejected multiple languages, although the API supports them. It now accepts one language or a non-empty list, such as `["en-US", "es-ES"]`. AgentKit sends a list to `asr.language` and `turn_detection.language` as a comma-separated string, without duplicates. When the list has more than one language and `config.end_of_speech.mode` is unset, AgentKit sends `end_of_speech.mode: "vad"`. New exported types: `TurnDetectionLanguages`, `SemanticEndOfSpeechLanguage`, `TurnDetectionDict`, and `SemanticTurnDetectionDict`.
- **Semantic end-of-speech languages** — Semantic end of speech supports one English or Chinese language only (`en-US`, `en-IN`, `zh-CN`, `zh-HK`, `zh-TW`). With a list or any other language, the service silently used VAD instead, so the setting had no effect. AgentKit now raises `ValueError`. For dict configs, mypy and pyright also report these configs as type errors. Use one English or Chinese language, or set `end_of_speech.mode: "vad"`.

### Changed

- The dict form of `with_turn_detection()` and `Agent(turn_detection=...)` is typed with `TurnDetectionDict | SemanticTurnDetectionDict` instead of `Dict[str, Any]`. Runtime behavior is unchanged; a variable annotated `Dict[str, Any]` may now need a cast for type checkers.

## [v2.14.0] — 2026-11-11

### Added

- **Soniox TTS** — Added the global `SonioxTTS` AgentKit provider with typed streaming speech options, speed validation, additional parameters, and skip patterns. Only `api_key` is required; omitted options use provider defaults.
- **MiniMax Duplex TTS** — Added `agora_agent.cn.MiniMaxDuplexTTS` with voice, audio, pronunciation, and voice modification settings. BYOK credentials, a model, and `voice_id` are required; fractional voice multipliers and explicit `False` values are preserved.
- **StepFun ASR** — Added `agora_agent.cn.StepFunSTT` with `api_key` and additional parameters. Generated ASR/TTS types and regional vendor routing support all three new providers.

## [v2.13.1] — 2026-11-06

### Added

- `generate_client_token`, exported from `agora_agent` and `agora_agent.agentkit`, for front-end token routes. It grants RTC and RTM only, with no ConvoAI service, so client tokens cannot authenticate ConvoAI REST calls. `uid` accepts a numeric UID or a string user account.

## [v2.13.0] — 2026-10-29

### Added

- **RTZR global STT** — Added the global-only `RtzrSTT` AgentKit vendor with typed credentials, recognition options, vendor catalog registration, and generated request serialization.
- **Speak parameters** — Exposed the generated `SpeakConfig`/`ParametersSpeak` types through `SessionParams` so `parameters.speak.batch` can be configured with `Agent.with_parameters()`.

### Changed

- **Turn end playback metadata** — Turn analytics now expose optional `intended_playback_duration_ms` for interrupted turns. `playback_duration_ms` reports actual playback for both normal and interrupted turns. Session documentation and sync/async regression tests cover missing values, zero durations, and pagination.
- **Sarvam TTS v2.14 parameters** — Added `speech_sample_rate`, `enable_preprocessing`, `model`, and flattened `additional_params` support. The legacy `sample_rate` input remains supported as a deprecated alias.
 - **Generated SDK alignment** — Updated AgentKit exports, global vendor routing, request validation, avatar sample-rate handling, documentation, and feature-focused regression tests for the latest `engine-v2.14` generated API.

- **Gemini TTS production routing** — Synchronous and asynchronous `GeminiTTS` sessions, including raw configurations, now use the configured regional production endpoint without the `gemini-live` preview gate. The implementation is registered in the global TTS catalog, while package-root and historical preview imports remain aliases with the same v2.11.0 options, defaults, validation, optional `style`, and `tts.params` wire fields. Compatibility with the generated request schema no longer depends on preview routing.
- **Gemini TTS generated schema support** — The production vendor now uses the generated Gemini TTS shape and accepts `additional_params` and `skip_patterns` while keeping preview-era calls compatible.

- Tavus, Protoface, and LemonSlice are minimal GenericAvatar provider wrappers with default API URLs; explicit URL overrides and generic wire/session/token handling remain supported.
- LemonSlice defaults `avatar_id` to the vendor-recommended fixed value `lemonslice` (explicit overrides remain supported). Typed `agent_id`, `agent_image_url`, `agent_image_base64`, and `aspect_ratio` serialize directly in avatar params, overriding colliding additional params. Allowed ratios are `2x3`, `9x16`, and `1x1`; unset ratio is omitted (provider default `2x3`).
- Source compatibility: branded providers are no longer exact aliases of GenericAvatar. LemonSlice now requires exactly one nonempty string selector in effective merged params; malformed, missing, or multiple selectors and invalid ratios are rejected. Existing valid additional params selectors remain supported.

## [v2.12.0] — 2026-10-07

### Added

- **Tavus, Protoface, and LemonSlice avatars** — Added `Tavus`, `Protoface`, and `LemonSlice` as AgentKit aliases of `GenericAvatar`, exported from the package root, AgentKit, and vendor entrypoints. All retain the generic constructor, validation, session enrichment, and `vendor="generic"` wire configuration.

## [v2.11.0] — 2026-09-23

### Added

- **Gemini TTS preview** — Added the Agent Kit Gemini TTS provider with the `gemini-3.8-flash-tts` model, default `Puck` voice, and optional natural-language `style`. Credentials serialize inside `tts.params`.
- **Session-scoped TTS routing** — Gemini TTS selects the preview endpoint with `agora-feature: gemini-live` for the full session lifecycle, including raw TTS configs, without changing the shared client's production route. Gemini ASR, Gemini Live, and OpenAI GPT Live retain their production routing.

## [v2.10.0] — 2026-09-18

### Added

- **Smallest AI speech providers** — Added the global `SmallestAISTT` and `SmallestAITTS` AgentKit vendors with typed options, provider-specific parameter serialization, and vendor catalog registration.
- **MLLM tools and MCP servers** — Added inline REST `tools` and `mcp_servers` support to AgentKit MLLM vendors, including CN `QwenOmni`. Typed `McpServerConfig` values and dictionaries are supported; omitted MCP transports default to `streamable_http`, and tool execution still requires `Agent.with_tools()`.
- **Filler-word context limits** — Generated filler-word configuration now accepts `context_message_limit` and `history_character_limit` to bound the conversation context used for generated filler text.

### Changed

- **OpenAI GPT Live production routing** — Moved `OpenAIGPTLive` into the production MLLM vendor catalog and removed its preview-only registration. Existing imports from `agora_agent.agentkit.preview` remain compatible and now use the production implementation.
- **Gemini Live production routing and compatibility** — Gemini 3.8 sessions now use the normal production gateway without a preview feature header. Existing imports from `agora_agent.agentkit.preview` remain compatible and resolve to the production `GeminiLive` implementation and model constants.

## [v2.9.0] — 2026-09-15

### Added

- **Gemini 3.8 Live MLLM** — `GeminiLive` now supports `models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking`. The standard Live model is the default; Extended Thinking accepts `low`, `medium`, or `high` through `thinking_level`.

### Changed

- **Gemini Live routing and credentials** — Gemini 3.8 sessions use the preview gateway with `agora-feature: gemini-live`, send the Google credential as top-level `mllm.api_key`, and keep older Gemini Live model IDs on the production route.
- **Gemini Live documentation** — The vendor reference and MLLM guide document the existing `GeminiLive` API for both 3.8 models and the Extended Thinking level.

## [v2.8.1] — 2026-09-11

### Changed

- **OpenAI GPT Live production routing** — moved `OpenAIGPTLive` to the production MLLM vendors and removed its preview registration. Existing imports from `agora_agent.agentkit.preview` remain compatible and now route to Production automatically.
- **OpenAI GPT Live defaults** — `OpenAIGPTLive` now defaults to the shortened `gpt-live-1` model name and omits the alpha selector. Explicit `model` and `alpha_selector` options remain available for future preview contracts.

## [v2.8.0] — 2026-09-10

### Added

- **Inline REST LLM tools** — Global and CN LLM vendors now accept dictionary-based definitions or the exported typed `LlmToolConfig` models and serialize them to `llm.tools`. Added public `LlmToolConfig`, `LlmToolExecutionConfig`, `LlmToolFunctionConfig`, `LlmToolFunctionParametersConfig`, and `LlmToolServerConfig` aliases. Tool execution must be enabled explicitly with `Agent.with_tools()`.
- **Gemini ASR** — Added `GeminiSTT` to the standard AgentKit STT vendors using the Fern-generated `GeminiAsrParams` schema while retaining the preview API's `language_codes`, `custom_vocabulary`, default model, default sample rate, and validation behavior. The production API's optional `language` parameter is also available.
- **OpenAI GPT Live v3** — Added the preview `OpenAIGPTLive` MLLM vendor with session, audio, tool-delegation, endpoint, MCP, and passthrough options. It defaults to the `gpt-live-1-diamond-alpha` model and required `quicksilver=v3` contract selector while allowing raw `params` and explicit options to override defaults.

### Changed

- **Generated filler words configuration** — Generated filler word settings are now optional. The service can use default generator settings when `generated_config` is omitted, and `llm_provider`, `prompt`, and `fallback_strategy` may be omitted individually.
- **ASR hotwords** — `keywords` on `AresSTT` and `FengmingSTT` now serialize as top-level `asr.keywords`, matching the current OpenAPI schema. Vendor-specific `additional_params` remain under `asr.params`; nested `additional_params["keywords"]` is rejected to prevent ambiguous requests.
- **Gemini ASR routing** — Gemini ASR now uses the normal regional API endpoint and generated request validation. Existing `GeminiSTT` calls and imports from `agora_agent.agentkit.preview` remain compatible. The provider-agnostic preview client and session routing infrastructure remain available for future preview providers.
- **Gemini ASR language mapping** — Added `language_hints` for candidate transcription languages. Deprecated `language_codes` remains supported as an alias; `language_hints` takes precedence when both are provided.
- **Pydantic compatibility floor** — The declared runtime dependency now requires Pydantic `>=2.7.1,<3`. Earlier metadata allowed Pydantic 1.x even though it is outside the current generated SDK's supported and tested runtime; installation now rejects that unsupported combination instead of resolving to a broken environment.

### Fixed

- **GPT Live v3 contract selection** — `OpenAIGPTLive` now serializes `params.alpha_selector: "quicksilver=v3"` by default so preview workers consistently send the required OpenAI alpha header. Callers can still override the selector explicitly.

## [v2.7.2] — 2026-08-26

### Changed

- **Release metadata refresh** — Updated package and compatibility metadata for the `2.7.2` release line.

### Documentation

- **Changelog update** — Added release entry for `v2.7.2`.

## [v2.7.0] — 2026-08-26

### Added

- **Preview endpoint support** — `Agora` and `AsyncAgora` detect preview features from each resolved session body, then pin that session's requests to the preview gateway and `agora-feature` header without mutating the production client.
- **Gemini preview ASR** — `GeminiSTT` (`gemini-3.5-transcribe-live`), under `agora_agent.agentkit.preview`, a cascading ASR stage served only by the preview gateway.
- **Gemini ASR language selection** — `language_codes` serializes to `params.language_codes`, replacing the singular `params.language` this vendor previously sent. Omitted from the request when unset, which is how the provider spells auto-detect. `GeminiSTT` has no `language` argument: the top-level `asr.language` comes from turn detection, as it does for every STT vendor.
- **Gemini ASR custom vocabulary** — `custom_vocabulary` biases recognition toward supplied words and phrases via `params.custom_vocabulary`. Omitted from the request when unset.
- **Session-scoped routing** — GA sessions remain on the production regional endpoint, while preview session lifecycle calls use the preview endpoint. Top-level `stop_agent()` remains production-only.
- **Debug redaction** — `redact_secrets` replaces vendor API keys, RTC tokens, and the App ID with `[REDACTED]`. Empty strings stay visible so an unset environment variable remains diagnosable.

### Fixed

- **Gemini ASR parameter compatibility** — `word_timestamp` is now omitted unless explicitly set. Enabling it together with `custom_vocabulary` fails locally instead of sending a combination Gemini does not support.
- **Debug logging leaked credentials** — the httpx debug hook logged raw request bodies, so vendor API keys and RTC tokens reached the log unredacted. Bodies are now JSON-decoded and redacted; a non-JSON body is described by size rather than echoed.
- **Malformed credentials are rejected before signing** — the Python signing path HMACs whatever it is given, so an `app_id` or `app_certificate` with a trailing newline or a truncated paste produced a well-formed token that the gateway rejected with an error naming neither field. `generate_rtc_token` and `generate_convo_ai_token` now raise `ValueError` and say which field is the wrong length. Credential values are never included in the message.
- **Preview vendors reject an empty API key** — `GeminiSTT(api_key="")` previously accepted the empty string and sent it as a blank credential. It now fails at construction, matching the TypeScript and Go vendors.

### Changed

- **Preview configs bypass request validation** — the generated request models mirror what production serves, so `asr.vendor = "gemini"` fails validation. Configs that `required_preview_features()` recognises are now passed through unvalidated, with `None` entries stripped so the bypass puts the same bytes on the wire as the typed path. Production configs are unaffected.

### Documentation

- Added [Preview Endpoint](docs/guides/preview-endpoint.md), covering the gate header, intake-node failure signatures, the validation bypass, and how to add a future preview family.
- Documented every field `Agent.to_properties` injects into a vendor config, and why a preview provider must be verified against the resolved request body rather than the vendor class output — a value written under a spelling the route ignores fails silently.

## [v2.6.1] — 2026-08-19

### Fixed

- **Speechmatics credential field** — `SpeechmaticsSTT` now emits the REST-compatible `asr.params.key`. The `key` field is preferred; deprecated `api_key` remains supported, warns, and is normalized to `key`.

## [v2.6.0] — 2026-08-10

### Added

- **Azure OpenAI Realtime MLLM** — `AzureOpenAIRealtime` (`mllm.vendor`: `azure`), including `max_history` for caching conversation history messages.
- **Qwen Omni Realtime MLLM (CN)** — `QwenOmni` (`mllm.vendor`: `qwen_omni`), exported from `agora_agent.cn`.
- **MLLM support in AgentKit vendor namespaces** — Global and CN vendor catalogs now expose an `mllm` namespace, MLLM vendors are validated against the client area, and `CNAgent`/`GlobalAgent` expose typed `with_mllm()`.
- **Typecast TTS** — `TypecastTTS` (`tts.vendor`: `typecast`).
- **Configurable API base URL** — Setting `AGORA_AGENTS_API_BASE_URL` overrides regional domain selection; when set, the domain pool skips DNS-based domain selection and region cycling and always uses the configured base URL.

### Changed

- **AssemblyAI STT WebSocket URL** — `AssemblyAISTT.uri` and `AssemblyAiAsrParams.uri` are renamed to `ws_url`, and the field is serialized as `asr.params.ws_url`. This is a breaking rename for callers that set `uri`.
- **Generated model aliasing** — Wire-key aliases (`VoiceSelectionParams`, `AudioConfig`, `voiceId`, `modelId`, `appId`, `sceneList`) now use native pydantic field aliases with population by field name, instead of annotation-metadata conversion on every request and response.

## [v2.4.0] — 2026-06-30

### Added

- **Area-aware default ASR vendor selection** — The default ASR vendor is now chosen based on the client area, with updated documentation and tests.
- **New engine API vendors** — Adapted agentkit to the new engine API vendors, with refreshed vendor and regional routing guides.

### Changed

- **Gemini / Vertex LLM configuration** — Aligned Gemini and Vertex LLM config handling; the URL is now always included in Gemini and Vertex LLM configurations, and `project_id`, `location`, and `adc_credentials_string` are passed under `params` in the VertexAI configuration.

### Fixed

- **Avatar configurations** — `SenseTimeAvatar` now treats `sceneList` as optional, and `AnamAvatar` requires `avatar_id` instead of `persona_id`.

## [v2.3.0] — 2026-06-17

### Added

- **CN vendor support** — Area-aware `Agora`/`AsyncAgora` clients and `Agent` builders (`CNAgent`/`GlobalAgent`) with a CN vendor catalog and CN/global API routing. The bound client does not enforce area/vendor compatibility, so CN and global vendors can be mixed.
- **SenseTime avatar** — Added `SenseTimeAvatar` configuration and validation.

### Changed

- **`turn_detection` accepts a dict** — `Agent(turn_detection=...)` now also accepts a plain mapping in addition to the typed config; it is coerced into the request model when the start request is built.

### Fixed

- **Python 3.8 compatibility** — Replaced PEP 585 builtin generics (`list[...]`) in the new vendor models with `typing` equivalents so pydantic can build the models on Python 3.8.

## [v2.2.0] — 2026-06-05

### Added

- **Expanded provider surface** — Added generated API support for the latest Conversational AI vendors and configuration types, including Dify LLM and Generic Avatar.
- **Interaction language handling** — AgentKit now consistently derives REST `asr.language` from `turn_detection.language` while keeping provider-specific STT language values under `asr.params`.
- **Deepgram keyterm** — Added `keyterm` support on `DeepgramSTT`, serialized as `asr.params.keyterm`.

### Changed

- **MiniMax managed presets** — MiniMax preset-backed TTS now keeps the preset model as an internal hint while sending only supported partial TTS settings such as `voice_setting.voice_id`.
- **Vertex AI LLM routing** — `VertexAILLM` now keeps project and location in the generated endpoint URL instead of duplicating them in `llm.params`.

### Fixed

- **Provider wire keys** — Corrected alias-sensitive TTS payloads so Google TTS emits `VoiceSelectionParams` and `AudioConfig`, Rime TTS emits `modelId`, and Murf TTS preserves `voiceId`.
- **AgentKit request validation** — Start request validation now de-aliases REST-shaped provider dictionaries before constructing generated request models, while still allowing preset and pipeline-backed partial configs.
- **Request body coverage** — Added regression tests for BYOK, preset-backed, mixed preset/BYOK, and pipeline override request shapes across provider configurations.
- **Python docs examples** — Added a docs guard to keep Python examples on snake_case kwargs while allowing documented JSON wire keys.

## [v2.1.0] — 2026-06-02

### Added

- **Turn detection language** — AgentKit now manages Agora interaction language through `turn_detection.language`, validates it against the supported BCP-47 language list, and sends the default `en-US` when no language is provided.
- **Provider parameter parity** — ASR, LLM, MLLM, TTS, and avatar wrappers expose typed provider parameters plus passthrough fields where the generated core supports additional properties.

### Changed

- **Generated core refresh** — Regenerated core types from the v2.1 API schema.
- **Deepgram TTS passthrough** — `DeepgramTTS` now uses `additional_params` for passthrough fields and flattens them into `tts.params`; the removed nested `params.params` shape is no longer documented or emitted.
- **OpenAI TTS** — Docs and tests now reflect the generated core shape, including `instructions` and `speed` under `tts.params`.
- **TTS provider docs** — Updated TTS provider reference tables to match implemented wrapper fields and generated core params.

### Fixed

- **Managed-provider validation** — AgentKit validation now distinguishes preset-backed providers from BYOK providers so required provider fields are only required when credentials are caller-supplied.
- **Language placement** — Provider-specific STT language values remain under `asr.params`; the REST `asr.language` field is populated from `turn_detection.language`.

## [v2.0.0] — 2026-05-21

### Added

- **Type aliases** — `AsrConfig` (= `SttConfig`), `is_avatar_token_managed`, think type aliases (`ThinkOnListeningAction`, etc.), and think value constants.
- **`XaiGrok`** — New MLLM wrapper for xAI Grok (`mllm.vendor`: `"xai"`), including Realtime API URL, voice, language, sample rate, modalities, messages, and MLLM turn detection support.
- **`GenericAvatar`** — New generic avatar wrapper (`vendor: "generic"`) for custom avatar providers.
- **Avatar token enrichment** — `AgentSession.start()` now fills missing generic avatar `agora_appid` and `agora_channel` from the session and generates missing avatar `agora_token` values for HeyGen, LiveAvatar, and Generic avatars using each avatar's `agora_uid`.
- **Turn pagination** — `AgentSession.get_turns()` and `AsyncAgentSession.get_turns()` now accept `page_index` and `page_size`. New `get_all_turns()` helpers fetch and combine all pages.
- **Greeting interruption control** — LLM vendor `greeting_configs` now accepts the typed `LlmGreetingConfigs` shape, including v2.7 `interruptable`.
- **Type alias parity** — Added public aliases for v2.7 generated types such as `LlmConfig`, `TtsConfig`, `SttConfig`, `MllmConfig`, `AvatarConfig`, `AgentConfigUpdate`, `ConversationTurns`, `ConversationHistory`, `SessionInfo`, `Labels`, `SpeakPriority`, and `FillerWordsContentSelectionRule`.

### Changed

- **ConvoAI token options** — `generate_convo_ai_token()` now accepts an integer `uid` and handles the internal token string conversion for users, agents, and avatars.
- **Avatar token generation** — Removed the dedicated `generate_avatar_rtc_token()` wrapper; avatar RTC tokens use the existing ConvoAI token helper.
- **Avatar token gating** — Session enrichment uses `is_avatar_token_managed` (vendor-only); UID checks remain in session logic.
- **`XaiGrok` is the primary xAI MLLM class** — Matches the product name ([xAI Grok](https://docs.agora.io/en/conversational-ai/models/mllm/xai)) and the TypeScript/Go SDKs.
- **Package version** — Bumped to `v2.0.0` to match the Fern-generated SDK headers.
- **PyPI distribution rename** — The published package name is now `agora-agents` (formerly `agora-agent-server-sdk`). The Python import path remains `agora_agent`.
- **RTM data channel default** — When `advanced_features.enable_rtm=True`, AgentKit now defaults `parameters.data_channel` to `"rtm"` unless the caller explicitly sets a data channel.
- **Agent-level LLM overrides** — In the standard ASR + LLM + TTS pipeline, agent-level `greeting`, `failure_message`, and `max_history` now override vendor defaults, matching the TypeScript SDK. In MLLM mode, agent-level `greeting` and `failure_message` fill only missing fields.
- **MLLM core alignment** — MLLM wrappers no longer expose or emit unsupported `predefined_tools` or `max_history` fields because they are not present in the generated v2.7 core `mllm` type.
- **MLLM without TTS** — MLLM sessions no longer require separate TTS, STT, or LLM vendor configuration.
- **Avatar pipeline support** — Avatar vendors are now explicitly limited to the cascading ASR + LLM + TTS pipeline. Combining `with_avatar()` with `with_mllm()` is rejected at `Agent.to_properties()` and `AgentSession.start()` (matching the TypeScript SDK), with a disabled avatar (`enable=False`) still permitted alongside MLLM.
- **VertexAI parity** — `VertexAI.to_config()` now spreads `additional_params` first so explicit `model`, `project_id`, `location`, and `adc_credentials_string` fields always win, matching the TypeScript and Gemini Live wrappers.
- **Pagination guard parity** — `AgentSession.get_all_turns()` and `AsyncAgentSession.get_all_turns()` now raise `RuntimeError` if the server's pagination metadata is missing (`page_index`/`total_pages`/`is_last_page`) or if the next page does not advance, matching the TypeScript SDK.

### Migration notes

- **PyPI package rename** — Install `agora-agents` instead of `agora-agent-server-sdk` (`pip install agora-agents` or `poetry add agora-agents`). The import path is unchanged (`from agora_agent import ...`). The legacy PyPI distribution name remains available as a compatibility shim that re-exports the public API from `agora-agents`.
- **Deprecated aliases** — Use `LiveAvatarAvatar` instead of `HeyGenAvatar`, `is_avatar_token_managed` instead of `is_rtc_avatar`, and `ThinkOn*` / `ThinkResponse` instead of `AgentThinkRequestOn*` / `AgentThinkResponse`.

- **`think()` default** — The server default for `on_listening_action` changed from `inject` to `interrupt` in API v2.7. Pass `on_listening_action="inject"` explicitly to preserve the old behavior.
- **Turn analytics pagination** — Sessions with more than 50 turns must request additional pages via `get_turns(page_index=..., page_size=...)` or use `get_all_turns()`.
- **Error reasons** — API v2.7 adds status codes `401`, `429`, and `500`; `InvalidRequest` is split into `InvalidRequestBody`, `MissingRequiredField`, and `InvalidFieldValue`, with new reasons such as `ServiceNotEnabled`, `AccountSuspended`, and `ResourceAllocationFailed`.
- **Event `112`** — Webhook event `112 turns finished` can be used as an alternative batch delivery path for post-session turn data.

## [v1.4.1] — 2026-05-18

### Fixed

- **Release workflow** — Publish to PyPI with the `PYPI_API_TOKEN` secret.

## [v1.4.0] — 2026-05-13

### Added

- **`DeepgramTTS`** — New TTS vendor wrapper for Deepgram (Beta). Accepts `api_key`, `model`, `base_url`, `sample_rate`, `additional_params`, and `skip_patterns`.
- **`Agent.with_tools(enabled=True)`** — Dedicated builder method to enable MCP tool invocation (`advanced_features.enable_tools`). Replaces the raw `with_advanced_features(AdvancedFeatures(enable_tools=True))` call.
- **LLM vendors: `headers` field** — All four LLM vendors (`OpenAI`, `AzureOpenAI`, `Anthropic`, `Gemini`) now accept an optional `headers: Dict[str, str]` parameter. Use this to pass custom HTTP headers to the LLM provider (e.g., tenant identifiers, routing headers).
- **`AgentSession.think()` / `AsyncAgentSession.think()`** — Send a custom instruction to a running agent through the `agent_management` API.
- **`Agent.with_interruption()`** — Configure the new top-level `interruption` object for unified interruption control.
- **MLLM turn detection** — `OpenAIRealtime`, `GeminiLive`, and `VertexAI` now accept `turn_detection`, which maps to `mllm.turn_detection` and overrides top-level turn detection for MLLM sessions.
- **`audio_scenario` AgentKit support** — `SessionParams` and AgentKit request construction now expose the top-level `parameters.audio_scenario` field.
- **MLLM vendor parity** — `GeminiLive` is documented and exposed as the direct Google Gemini Live API wrapper.

### Fixed

- **MiniMax TTS preset stripping** — When a MiniMax reseller preset is inferred (`minimax_speech_2_6_turbo` or `minimax_speech_2_8_turbo`), the `group_id` and `url` fields are now correctly stripped from `tts.params` alongside `key` and `model`. Previously they were forwarded to the API, causing request failures.
- **MLLM enable flag** — `Agent.with_mllm()` now sets `mllm.enable = True` and removes the deprecated `advanced_features.enable_mllm` flag from generated requests.
- **MLLM wrapper shape** — MLLM vendors no longer emit removed fields such as `style`; docs and tests now reflect the v2.6 MLLM contract.
- **Preset-backed OpenAI TTS** — `OpenAITTS` no longer requires `api_key` when a reseller preset supplies credentials server-side.
- **AgentKit parity coverage** — Added regression coverage for interruption, MLLM turn detection, Deepgram TTS, LLM headers, and deprecated MLLM flag cleanup.

## [v1.3.0] — 2026-04-02

### Added

- **`AgentSession`** — Added `get_turns()` for turn analytics in both sync and async sessions.
- **`Agent` / `AgentSession`** — Added session-level `preset` and `pipeline_id` support, including preset normalization and automatic inference for supported reseller-backed models.
- **`AgentKit`** — Added preset constants and helper utilities for discoverable preset usage.
- **`AgentKit`** — Added missing public vendor surface for `GeminiLive`, `LiveAvatarAvatar`, and `AnamAvatar`.
- **Tests** — Added AgentKit parity and vendor regression coverage for presets, session behavior, and wrapper mappings.

### Changed

- **`OpenAI` / `OpenAITTS` / `MiniMaxTTS`** — Relaxed no-key preset paths so reseller-backed usage can be expressed without forcing credential fields.
- **`GeminiLive`** — Aligned wrapper output with the Agora low-level MLLM contract and kept `messages` at the top level.
- **`Avatar` wrappers** — Updated avatar handling for `LiveAvatar` and `Anam`, including sample-rate validation behavior.

### Fixed

- **`AgentKit` MLLM** — Removed unsupported wrapper-only fields so the Python surface stays aligned with the generated Agora API contract.
- **`pydantic_utilities`** — Updated Pydantic compatibility handling for Python 3.14-safe operation.
- **Mypy/test packaging** — Added explicit test package markers to avoid duplicate module resolution during type checking.

## [v1.2.0] — 2026-03-27

### Fixed

- **`AresSTT`** — Removed redundant `language` key from the `params` dict. Ares only selects the provider; AgentKit populates REST `asr.language` from `turn_detection.language`. `params` is only included when `additional_params` is provided.
- **`OpenAIRealtime` / `VertexAI` (MLLM)** — Agent-level `greeting` and `failure_message` defaults are now correctly applied when missing in MLLM mode. Previously these values were silently dropped.
- **`VertexAI` (MLLM)** — `messages` is emitted at the MLLM top level, matching the generated core SDK contract.

### Changed

- **`OpenAITTS`** — Renamed constructor parameter `key` → `api_key` to match the Agora server API expectation. ⚠️ **Breaking change.**
- **`CartesiaTTS`** — Renamed constructor parameter `key` → `api_key`. Voice is now serialized as `{"mode": "id", "id": "<voice_id>"}` instead of a flat `voice_id` string. ⚠️ **Breaking change.**
- **`HeyGenAvatar`** — Removed legacy fields `avatar_name`, `voice_id`, `language`, `version`. Added `agora_token`, `avatar_id`, `enable`, `disable_idle_timeout`, `activity_idle_timeout`. The config now includes a top-level `enable` field (defaults `true`). ⚠️ **Breaking change.**

### Added

- **`OpenAITTS`** — New optional parameters: `instructions` (str) and `speed` (float).
- **`CartesiaTTS`** — `voice_id` user-facing field is preserved; voice is serialized to the required nested object format automatically.
- **`RimeTTS`** — New optional parameters: `lang` (str), `sampling_rate` (int, serialized as `samplingRate`), `speed_alpha` (float, serialized as `speedAlpha`).
- **`OpenAIRealtime`** — New optional parameter: `failure_message` (str).
- **`VertexAI` (MLLM)** — New optional parameter: `failure_message` (str).
- **`HeyGenAvatar`** — New fields: `agora_token` (str, optional), `avatar_id` (str, optional), `enable` (bool, optional, default `True`), `disable_idle_timeout` (bool, optional), `activity_idle_timeout` (int, optional).

## [v1.1.0] — 2026-03-17

### Added

- `MurfTTS` vendor

### Fixed

- `MiniMaxTTS`: added required `group_id`, `url`, and correctly nested `voice_setting.voice_id` — previously missing, requiring users to bypass the SDK entirely
- `SarvamTTS`: corrected schema to `key` + `speaker` + `target_language_code` (was incorrectly using `api_key`, `voice_id`, `model`)
- All LLM vendors: added `max_history` field for conversation history caching
- `AzureOpenAI` LLM: added `params` escape hatch for passing arbitrary API parameters
- `Anthropic` LLM: added `url` for custom endpoints and `params` escape hatch
- `Gemini` LLM: added `url` for custom endpoints and `params` escape hatch; named model params (`temperature`, `top_p`, `top_k`, `max_output_tokens`) now take precedence over `params` dict
- `SpeechmaticsSTT`, `SarvamSTT`: added optional `model` field

## [v1.0.0] — 2026-03-11

Initial stable release of the Agora Agent Server SDK for Python.

### Added

- `Agent` builder with fluent API (`.with_llm()`, `.with_tts()`, `.with_stt()`, `.with_mllm()`, `.with_avatar()`)
- `AgentSession` and `AsyncAgentSession` for synchronous and async session lifecycle management
- Automatic token generation — pass `app_id` + `app_certificate` and tokens are handled internally
- Token utilities: `generate_rtc_token`, `generate_convo_ai_token`, `expires_in_hours`, `expires_in_minutes`
- Turn detection configuration via `TurnDetectionConfig` with nested `StartOfSpeechConfig` and `EndOfSpeechConfig`
- SAL (Selective Attention Locking) via `SalConfig` with `SalMode`
- Filler words support: `FillerWordsConfig`, `FillerWordsTrigger`, `FillerWordsContent`
- Session parameters: `SessionParams`, `SilenceConfig`, `FarewellConfig`, `ParametersDataChannel`
- Geofencing via `GeofenceConfig`
- Advanced features (MLLM mode) via `AdvancedFeatures`
- Type-safe constants: `DataChannel`, `SilenceActionValues`, `SalModeValues`, `GeofenceArea`, `FillerWordsSelectionRule`, `TurnDetectionTypeValues`
- Vendor integrations:
  - **LLM**: `OpenAI`, `AzureOpenAI`, `Anthropic`, `Gemini`, `VertexAI`
  - **MLLM**: `OpenAIRealtime`
  - **TTS**: `ElevenLabsTTS`, `MicrosoftTTS`, `OpenAITTS`, `CartesiaTTS`, `GoogleTTS`, `AmazonTTS`, `HumeAITTS`, `RimeTTS`, `FishAudioTTS`, `MiniMaxTTS`, `SarvamTTS`
  - **STT**: `DeepgramSTT`, `MicrosoftSTT`, `OpenAISTT`, `GoogleSTT`, `AmazonSTT`, `AssemblyAISTT`, `AresSTT`, `SarvamSTT`, `SpeechmaticsSTT`
  - **Avatar**: `HeyGenAvatar`, `AkoolAvatar`
