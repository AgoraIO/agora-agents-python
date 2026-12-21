"""retry-after-ms must be parsed from its string header value and applied."""

import asyncio
import email.utils
import time

import httpx
import pytest

from agora_agent.core import http_client as http_module
from agora_agent.core.http_client import AsyncHttpClient, HttpClient, _parse_retry_after, _retry_timeout


def _headers(**values: str) -> httpx.Headers:
    return httpx.Headers({key.replace("_", "-"): value for key, value in values.items()})


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"retry_after_ms": "1500"}, 1.5),
        ({"retry_after_ms": " 250 "}, 0.25),
        ({"retry_after_ms": "1500.5"}, 1.5005),
        ({"retry_after_ms": "1500", "retry_after": "9"}, 1.5),
        ({"retry_after_ms": "0"}, 0),
        ({"retry_after_ms": "-5"}, 0),
        ({"retry_after_ms": "garbage", "retry_after": "9"}, 9.0),
        ({"retry_after_ms": "nan", "retry_after": "9"}, 9.0),
        ({"retry_after_ms": "inf", "retry_after": "9"}, 9.0),
        ({"retry_after_ms": "garbage"}, None),
        ({"retry_after": "9"}, 9.0),
        ({}, None),
    ],
)
def test_parse_retry_after_ms(headers, expected):
    assert _parse_retry_after(_headers(**headers)) == expected


def test_parse_retry_after_past_date_is_zero():
    past = email.utils.formatdate(time.time() - 60, usegmt=True)
    assert _parse_retry_after(_headers(retry_after=past)) == 0


def test_retry_timeout_uses_retry_after_ms_without_jitter():
    response = httpx.Response(429, headers={"retry-after-ms": "1500", "retry-after": "9"})
    assert _retry_timeout(response, retries=0) == 1.5


def test_retry_timeout_far_future_retry_after_ms_falls_back_to_backoff():
    response = httpx.Response(429, headers={"retry-after-ms": "600000"})
    delay = _retry_timeout(response, retries=0)
    assert 0 < delay <= http_module.INITIAL_RETRY_DELAY_SECONDS


def _handler(calls):
    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after-ms": "1500", "retry-after": "9"})
        return httpx.Response(200, json={"ok": True})

    return handle


def test_sync_client_sleeps_retry_after_ms(monkeypatch):
    sleeps: list = []
    monkeypatch.setattr(http_module.time, "sleep", sleeps.append)
    calls: list = []
    client = HttpClient(
        httpx_client=httpx.Client(transport=httpx.MockTransport(_handler(calls))),
        base_timeout=lambda: 5,
        base_headers=lambda: {"Authorization": "agora token=test-token"},
        base_url=lambda: "https://example.test",
    )
    response = client.request("x", method="GET", request_options={"max_retries": 1}, retries=0)
    assert response.status_code == 200
    assert len(calls) == 2
    assert sleeps == [1.5]


def test_async_client_sleeps_retry_after_ms(monkeypatch):
    sleeps: list = []

    async def fake_sleep(delay):
        sleeps.append(delay)

    monkeypatch.setattr(http_module.asyncio, "sleep", fake_sleep)
    calls: list = []
    client = AsyncHttpClient(
        httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(_handler(calls))),
        base_timeout=lambda: 5,
        base_headers=lambda: {"Authorization": "agora token=test-token"},
        base_url=lambda: "https://example.test",
    )
    response = asyncio.run(client.request("x", method="GET", request_options={"max_retries": 1}, retries=0))
    assert response.status_code == 200
    assert len(calls) == 2
    assert sleeps == [1.5]
