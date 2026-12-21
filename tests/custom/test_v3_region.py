"""The client's region selects the v3 host."""

import asyncio
import inspect
from typing import Any, List

import httpx
import pytest
from test_v3_preview import OPERATIONS
from typing_extensions import Literal, assert_type

from agora_agent import Agent, Agora, Area, AsyncAgora, GeminiLive
from agora_agent.agentkit.vendors.region import allowed_vendors_for_scope
from agora_agent.cn import QwenOmni
from agora_agent.pool_client import CNAgora, CNAsyncAgora, GlobalAgoraClient, GlobalAsyncAgoraClient
from agora_agent.v3 import V3ConfigurationError, V3Options

HOST = "agents.api.agora.io"
MESSAGE = (
    "The v3 API supports global regions only, so Area.CN isn't available yet. Use SDK v2.21, or set a v3 base URL."
)


@pytest.fixture(autouse=True)
def no_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGORA_AGENTS_V3_BASE_URL", raising=False)


def client(seen: List[httpx.Request], async_: bool, **kwargs: Any) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"agent_session_id": "s", "status": "running", "create_ts": 1})

    transport = httpx.MockTransport(handler)
    http: Any = httpx.AsyncClient(transport=transport) if async_ else httpx.Client(transport=transport)
    cls: Any = AsyncAgora if async_ else Agora
    return cls(app_id="0" * 32, customer_id="id", customer_secret="secret", app_certificate="a" * 32,
               httpx_client=http, **kwargs)


def run(value: Any) -> Any:
    if not inspect.isawaitable(value):
        return value

    async def wait() -> Any:
        return await value

    return asyncio.run(wait())


def start(c: Any, mllm: Any) -> Any:
    agent = Agent(c).with_mllm(mllm)
    create: Any = agent.create_async_session if isinstance(c, AsyncAgora) else agent.create_session
    session = create(channel="room", agent_uid="1001", remote_uids=["1002"])
    return run(session.start())


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("area", [{}, {"area": None}, {"area": Area.US}, {"area": Area.EU}, {"area": Area.AP}])
def test_global_areas_use_the_global_host(async_: bool, area: Any) -> None:
    seen: List[httpx.Request] = []
    c = client(seen, async_, **area)
    assert isinstance(c, GlobalAsyncAgoraClient if async_ else GlobalAgoraClient)
    assert c.area == (area.get("area") or Area.US)
    assert c.area_scope == "global"
    start(c, GeminiLive(api_key="k"))
    assert [r.url.host for r in seen] == [HOST]


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("operation", OPERATIONS, ids=lambda op: f"{op[0]}.{op[1]}")
def test_cn_operations_fail_before_any_request(async_: bool, operation: Any) -> None:
    seen: List[httpx.Request] = []
    resource, method, kwargs, *_ = operation
    with pytest.raises(V3ConfigurationError) as error:
        run(getattr(getattr(client(seen, async_, area=Area.CN), resource), method)(**kwargs))
    assert str(error.value) == MESSAGE
    assert seen == []


@pytest.mark.parametrize("async_", [False, True])
def test_cn_session_fails_before_any_request(async_: bool) -> None:
    seen: List[httpx.Request] = []
    with pytest.raises(V3ConfigurationError) as error:
        start(client(seen, async_, area=Area.CN), QwenOmni(api_key="k", url="wss://qwen.example"))
    assert str(error.value) == MESSAGE
    assert seen == []


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("source", ["option", "environment"])
def test_cn_works_with_an_explicit_base_url(async_: bool, source: str, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: List[httpx.Request] = []
    options = {}
    if source == "option":
        options["v3"] = V3Options(base_url="https://cn.example")
    else:
        monkeypatch.setenv("AGORA_AGENTS_V3_BASE_URL", "https://cn.example")
    start(client(seen, async_, area=Area.CN, **options), QwenOmni(api_key="k", url="wss://qwen.example"))
    assert [r.url.host for r in seen] == ["cn.example"]
    assert b'"qwen_omni"' in seen[0].content


@pytest.mark.parametrize("cls", [CNAgora, CNAsyncAgora])
def test_cn_client_classes_default_to_cn(cls: Any) -> None:
    assert cls(app_id="project", app_certificate="a" * 32).area is Area.CN


def test_omitted_area_has_the_global_types() -> None:
    assert_type(Agora(app_id="project", app_certificate="a" * 32), Agora[Literal[Area.US, Area.EU, Area.AP]])
    assert_type(AsyncAgora(app_id="project", app_certificate="a" * 32), AsyncAgora[Literal[Area.US, Area.EU, Area.AP]])


def test_early_access_realtime_vendors_are_listed_as_realtime_models() -> None:
    vendors = allowed_vendors_for_scope("global")
    early_access = {"soniox", "rime", "gemini_duplex"}
    assert early_access <= set(vendors["mllm"])
    assert not early_access & set(vendors["asr"])
