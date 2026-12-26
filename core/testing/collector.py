"""A collector on loopback that answers what the test decides."""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Self

from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import (
    ExportLogsServiceRequest,
    ExportLogsServiceResponse,
)

PROTOBUF = "application/x-protobuf"


@dataclass(frozen=True, slots=True)
class Reply:
    status: int = 200
    body: bytes = b""
    content_type: str | None = PROTOBUF
    # Announces more bytes than it sends.
    truncated: bool = False
    # Reads the request and never answers.
    silent: bool = False
    # Sends its body one byte at a time, for ever.
    dripping: bool = False
    chunked: bool = False


def partial(rejected: int, message: str = "") -> Reply:
    reply = ExportLogsServiceResponse()
    reply.partial_success.rejected_log_records = rejected
    reply.partial_success.error_message = message
    return Reply(body=reply.SerializeToString())


ACCEPTED = Reply()
SILENT = Reply(silent=True)
DRIPPING = Reply(dripping=True)

# Replies that prove the acceptance of every record.
VALID_REPLIES = {
    "empty": ACCEPTED,
    "zero_rejected": Reply(body=b"\x0a\x00"),
    "warning_only": partial(0, "deprecated field"),
    "chunked": Reply(body=b"\x0a\x00", chunked=True),
    "content_type_with_parameter": Reply(content_type="Application/X-Protobuf; charset=utf-8"),
}
# Replies that prove nothing, or the contrary. The official exporter calls most of them a success.
INVALID_REPLIES = {
    "one_rejected": partial(1, "refused"),
    "negative_count": partial(-1),
    "unreadable": Reply(body=b"<html>"),
    "json_text_as_protobuf": Reply(body=b"[]"),
    "unknown_field": Reply(body=b"\x08\x01"),
    "unknown_nested_field": Reply(body=b"\x0a\x02\x18\x01"),
    "truncated": Reply(body=b"\x0a", truncated=True),
    "json": Reply(body=b"{}", content_type="application/json"),
    "html": Reply(body=b"<html></html>", content_type="text/html"),
    "no_content_type": Reply(content_type=None),
    "accepted_202": Reply(status=202),
    "no_content_204": Reply(status=204),
    "redirect_302": Reply(status=302),
    "unauthorized_401": Reply(status=401),
}


@dataclass(slots=True)
class Received:
    names: list[str]
    raw: bytes
    authorization: str | None


@dataclass(slots=True)
class FakeCollector:
    # Asked for each request; the default accepts everything.
    reply: Callable[[Received], Reply | Awaitable[Reply]] = lambda _: ACCEPTED
    received: list[Received] = field(default_factory=list)
    url: str = ""
    _server: asyncio.Server | None = None
    _connections: set[asyncio.Task[None]] = field(default_factory=set)

    async def __aenter__(self) -> Self:
        self._server = await asyncio.start_server(self._accept, "127.0.0.1", 0)
        self.url = f"http://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"
        return self

    async def __aexit__(self, *_: object) -> None:
        for connection in self._connections:
            connection.cancel()
        if self._server is not None:
            self._server.close()

    def names(self) -> list[str]:
        return [name for each in self.received for name in each.names]

    def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        connection = asyncio.create_task(self._serve(reader, writer))
        self._connections.add(connection)
        connection.add_done_callback(self._connections.discard)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        # The exporter gives up on its own in some tests.
        with contextlib.suppress(asyncio.IncompleteReadError, ConnectionError), contextlib.closing(writer):
            head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
            headers = {k.lower(): v.strip() for k, _, v in (line.partition(":") for line in head[1:])}
            raw = await reader.readexactly(int(headers["content-length"]))
            request = ExportLogsServiceRequest.FromString(raw)
            names = [
                record.event_name
                for resource in request.resource_logs
                for scope in resource.scope_logs
                for record in scope.log_records
            ]
            received = Received(names, raw, headers.get("authorization"))
            self.received.append(received)
            answer = self.reply(received)
            reply = answer if isinstance(answer, Reply) else await answer
            if reply.silent:
                await asyncio.Event().wait()
            body = reply.body
            if reply.chunked:
                length = "transfer-encoding: chunked"
                body = b"%x\r\n%b\r\n0\r\n\r\n" % (len(body), body)
            else:
                missing = 1_000_000 if reply.truncated or reply.dripping else 0
                length = f"content-length: {len(body) + missing}"
            lines = [f"HTTP/1.1 {reply.status} X", length, "connection: close"]
            if reply.content_type is not None:
                lines.append(f"content-type: {reply.content_type}")
            writer.write("\r\n".join([*lines, "", ""]).encode() + body)
            while reply.dripping:
                writer.write(b"\x0a")
                await writer.drain()
                await asyncio.sleep(0.05)
            await writer.drain()
