"""The README quick starts must reach a session start without editing the code."""
import json
import re
from pathlib import Path

import httpx
import pytest

import agora_agent
from agora_agent import Agora

README = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")
ENV = {
    "AGORA_APP_ID": "0" * 32,
    "AGORA_APP_CERTIFICATE": "1" * 32,
    "AGORA_USER_UID": "1001",
    "OPENAI_API_KEY": "test-openai-key",
}


def _block(marker: str) -> str:
    return next(block for block in re.findall(r"```python\n(.*?)```", README, re.S) if marker in block)


@pytest.mark.parametrize("marker", ["def start_conversation", "with_mllm(\n    OpenAIRealtime("])
def test_readme_quick_start_sends_a_session(monkeypatch, marker):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(201, json={"agent_session_id": "s", "status": "running", "create_ts": 1})

    def client(**kwargs):
        return Agora(httpx_client=httpx.Client(transport=httpx.MockTransport(handle)), **kwargs)

    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("AGORA_AGENTS_V3_BASE_URL", raising=False)
    monkeypatch.setattr(agora_agent, "Agora", client)
    namespace: dict = {}
    exec(_block(marker), namespace)
    if "start_conversation" in namespace:
        assert namespace["start_conversation"]() == "s"

    assert [str(r.url) for r in requests] == [
        f"https://agents.api.agora.io/v1/projects/{ENV['AGORA_APP_ID']}/sessions/ephemeral"
    ]
    assert json.loads(requests[0].content)["transport"]["subscribe_uids"] == ["1001"]


def test_readme_quick_start_requires_the_end_user_uid(monkeypatch):
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("AGORA_USER_UID")
    namespace: dict = {}
    exec(_block("def start_conversation"), namespace)
    with pytest.raises(KeyError, match="AGORA_USER_UID"):
        namespace["start_conversation"]()
