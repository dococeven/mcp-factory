import asyncio

import httpx2
import pytest

from core.server.http import MAX_BODY_BYTES
from core.testing.connector import sample
from core.testing.harness import (
    GRACE_S,
    TOKEN,
    Harness,
    headers,
    official_client,
    post,
    raw_call,
    spy_on,
    started,
)

CALL = raw_call("sample_echo", {"text": "hello"})


async def request(harness: Harness, method: str, path: str) -> httpx2.Response:
    async with httpx2.AsyncClient(trust_env=False) as client:
        url = f"http://127.0.0.1:{harness.running.port}{path}"
        return await client.request(method, url, headers=headers())


@pytest.mark.parametrize(
    ("changed", "status"),
    [
        ({"host": "127.0.0.1"}, 200),
        ({"host": "evil.example"}, 403),
        ({"host": "127.0.0.1.evil.example"}, 403),
        ({"host": "["}, 403),
        ({"origin": "http://127.0.0.1:8080"}, 200),
        ({"origin": "https://127.0.0.1"}, 403),
        ({"origin": "http://evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"origin": "http://["}, 403),
    ],
)
async def test_checks_host_and_origin_before_the_token(changed: dict[str, str], status: int) -> None:
    spy = spy_on(sample)
    async with started(spy.connector) as harness:
        with_token = await post(harness.url, json=CALL, with_headers=headers() | changed)
        without = await post(harness.url, json=CALL, with_headers=headers(None) | changed)
        assert with_token.status_code == status
        assert without.status_code == (401 if status == 200 else 403)
        assert len(spy.calls) == (1 if status == 200 else 0)


async def test_accepts_an_ipv6_public_address() -> None:
    changed = {"host": "[::1]:443", "origin": "https://[::1]"}
    async with started(sample, PUBLIC_BASE_URL="https://[::1]") as harness:
        assert (await post(harness.url, json=CALL, with_headers=headers() | changed)).status_code == 200


async def test_answers_a_refused_request_before_its_body_is_complete() -> None:
    async with started(sample) as harness:
        reader, writer = await asyncio.open_connection("127.0.0.1", harness.running.port)
        writer.write(b"POST /mcp HTTP/1.1\r\nhost: 127.0.0.1\r\ncontent-length: 1000\r\n\r\n{")
        status_line = await asyncio.wait_for(reader.readline(), 2)
        writer.close()
        assert status_line.split()[1] == b"401"


async def test_counts_the_refusals_in_one_event_per_reason() -> None:
    async with started(sample) as harness:
        for _ in range(3):
            await post(harness.url, json=CALL, with_headers=headers(None))
        await post(harness.url, json=CALL, with_headers=headers("Bearer wrong"))
        assert harness.events("auth_rejected") == []
    refused = harness.events("auth_rejected")
    assert [line.split("code=")[1] for line in refused] == ["missing count=3", "invalid count=1"]


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/", 404),
        ("POST", "/mcp/", 404),
        ("GET", "/other", 404),
        ("GET", "/mcp", 405),
        ("DELETE", "/mcp", 405),
    ],
)
async def test_serves_nothing_else(method: str, path: str, status: int) -> None:
    async with started(sample) as harness:
        assert (await request(harness, method, path)).status_code == status


async def test_refuses_a_body_over_the_limit() -> None:
    async with started(sample) as harness:
        assert (await post(harness.url, content=b" " * (MAX_BODY_BYTES + 1))).status_code == 413


async def test_health_stays_up_while_the_export_is_degraded() -> None:
    async with started(sample) as harness:
        healthy = await request(harness, "GET", "/healthz")
        harness.clock.advance(GRACE_S)
        degraded = await request(harness, "GET", "/healthz")
        assert (healthy.status_code, healthy.json()) == (200, {"status": "ok", "export": "ok"})
        assert (degraded.status_code, degraded.json()) == (200, {"status": "ok", "export": "degraded"})


async def test_an_unknown_tool_runs_nothing() -> None:
    spy = spy_on(sample)
    async with started(spy.connector) as harness, official_client(harness.url, "legacy") as client:
        result = await client.call_tool("sample_other", {})
        assert result.is_error
        assert "unknown_tool" in result.model_dump_json()
        assert spy.calls == []
        assert harness.events("tool_called") == []


async def test_a_token_in_the_path_is_not_a_token() -> None:
    async with started(sample) as harness:
        answer = await post(f"{harness.url}?token={TOKEN}", json=CALL, with_headers=headers(None))
        assert answer.status_code == 401
        assert TOKEN not in "\n".join(harness.lines)
