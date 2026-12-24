"""The ASGI layer in front of the SDK application: /mcp behind host, origin, token and gate; /healthz."""

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import SplitResult, urlsplit

from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings

from core.auth.token import create_token_check
from core.observability.events import EventLog, Tally
from core.observability.gate import Gate

type Scope = MutableMapping[str, Any]
type Message = MutableMapping[str, Any]
type Receive = Callable[[], Awaitable[Message]]
type Send = Callable[[Message], Awaitable[None]]
type Asgi = Callable[[Scope, Receive, Send], Awaitable[None]]

MAX_BODY_BYTES = 1024 * 1024
REFUSAL_WINDOW_S = 10.0
_JSON = (b"content-type", b"application/json")


async def _answer(send: Send, status: int, body: object = None, *headers: tuple[bytes, bytes]) -> None:
    content = b"" if body is None else json.dumps(body).encode()
    all_headers = [(b"content-length", str(len(content)).encode()), *headers]
    await send({"type": "http.response.start", "status": status, "headers": all_headers})
    await send({"type": "http.response.body", "body": content})


def _values(scope: Scope, name: bytes) -> list[bytes]:
    return [value for key, value in scope["headers"] if key == name]


def _hostname(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def _is_own_host(values: list[bytes], public: SplitResult) -> bool:
    return len(values) == 1 and _hostname(f"//{values[0].decode('latin-1')}") == public.hostname


def _is_own_origin(values: list[bytes], public: SplitResult) -> bool:
    """A request without an Origin does not come from a web page."""
    if not values:
        return True
    origin = values[0].decode("latin-1")
    scheme = origin.partition("://")[0].lower()
    return len(values) == 1 and scheme == public.scheme and _hostname(origin) == public.hostname


class Application:
    def __init__(
        self, *, mcp: Server[Any], public: SplitResult, token: str, gate: Gate, log: EventLog
    ) -> None:
        self._public = public
        self._check_token = create_token_check(token)
        self._gate = gate
        self._refusals = Tally(log, "auth_rejected", REFUSAL_WINDOW_S)
        name = public.hostname or ""
        host = f"[{name}]" if ":" in name else name  # IPv6
        origin = f"{public.scheme}://{host}"
        # Stateless: nothing is kept between two requests. The SDK repeats the host and origin checks.
        self._mcp: Asgi = mcp.streamable_http_app(
            streamable_http_path="/mcp",
            json_response=True,
            stateless_http=True,
            max_request_body_size=MAX_BODY_BYTES,
            transport_security=TransportSecuritySettings(
                allowed_hosts=[host, f"{host}:*"], allowed_origins=[origin, f"{origin}:*"]
            ),
        )

    def report_refusals(self) -> None:
        self._refusals.report()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._mcp(scope, receive, send)
        elif scope["path"] == "/healthz":
            await self._health(send)
        elif scope["path"] != "/mcp":
            await _answer(send, 404)
        elif await self._admitted(scope, send):
            await self._mcp(scope, receive, send)

    async def _health(self, send: Send) -> None:
        if not self._gate.startup_confirmed:
            await _answer(send, 503, {"status": "starting"}, _JSON)
        else:
            # 200 even when the gate is closed: restarting a healthy process would not repair the export.
            export = "ok" if self._gate.is_open() else "degraded"
            await _answer(send, 200, {"status": "ok", "export": export}, _JSON)

    async def _admitted(self, scope: Scope, send: Send) -> bool:
        """Answers and returns False on the first refusal. The body has not been read yet."""
        if not _is_own_host(_values(scope, b"host"), self._public):
            self._refusals.add(code="host")
            await _answer(send, 403)
            return False
        if not _is_own_origin(_values(scope, b"origin"), self._public):
            self._refusals.add(code="origin")
            await _answer(send, 403)
            return False
        refusal = self._check_token(_values(scope, b"authorization"))
        if refusal is not None:
            self._refusals.add(code=refusal)
            await _answer(send, 401, None, (b"www-authenticate", b"Bearer"))
            return False
        if not self._gate.is_open():
            error = {"code": -32_000, "message": "Unavailable: the observability export is failing"}
            body = {"jsonrpc": "2.0", "error": error, "id": None}
            await _answer(send, 503, body, _JSON, (b"retry-after", b"30"))
            return False
        return True
