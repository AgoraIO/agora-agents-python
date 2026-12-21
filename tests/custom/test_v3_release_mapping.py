"""Mapping of AgentKit builders onto saved-agent and session requests."""
import pytest
from test_v3_preview import configured, make_client

from agora_agent.agentkit.v3 import UnsupportedFieldError, build_body, replacement_patch


def test_tts_vendor_change_clears_params_model_only():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1", "voice": "alloy"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "microsoft", "params": {"voice_name": "en-US-AvaNeural"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts["params"] == {"voice_name": "en-US-AvaNeural", "model": None, "voice": None}
    assert "model" not in tts


def test_tts_read_only_model_is_not_patched_when_params_model_is_kept():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "params": {"model": "tts-1-hd"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts == {"vendor": "openai", "params": {"model": "tts-1-hd"}}
