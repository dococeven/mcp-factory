import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { hostHeaderValidation, originValidation, toNodeHandler } from "@modelcontextprotocol/node";
import { createMcpHandler } from "@modelcontextprotocol/server";
import { createTokenCheck } from "../auth/token.ts";
import type { CoreConfig } from "../config/load.ts";
import { createMcpServer, type ToolRuntime } from "./tools.ts";

const MAX_BODY_BYTES = 1024 * 1024;
const REFUSAL_WINDOW_MS = 10_000;

export interface HttpServer {
  readonly server: Server;
  /** Reports the refusals counted so far. */
  readonly reportRefusals: () => void;
  readonly closeHandler: () => Promise<void>;
}

function sendJson(
  res: ServerResponse,
  status: number,
  body: unknown,
  headers: Record<string, string> = {},
): void {
  res.writeHead(status, { "content-type": "application/json", ...headers });
  res.end(JSON.stringify(body));
}

export function createHttpServer(runtime: ToolRuntime, config: CoreConfig): HttpServer {
  const { gate, logEvent } = runtime;
  const hosts = [config.publicBaseUrl.hostname];
  const hostIsValid = hostHeaderValidation(hosts);
  const originIsValid = originValidation(hosts);
  const checkToken = createTokenCheck(config.authToken);

  const reportError = () => logEvent("mcp_error");
  const handler = createMcpHandler(() => createMcpServer(runtime), {
    maxRequestBodySize: MAX_BODY_BYTES,
    onerror: reportError,
    // The default logger is the console, and its texts may quote a request (ADR-0008).
    logger: { warn: () => logEvent("mcp_sdk_warning") },
  });
  const serveMcp = toNodeHandler(handler, { maxRequestBodySize: MAX_BODY_BYTES, onerror: reportError });

  // Counted, not logged one by one: an anonymous flood must not push real events out of the queue.
  const refusals = new Map<string, number>();
  let window: NodeJS.Timeout | undefined;
  const reportRefusals = () => {
    clearTimeout(window);
    window = undefined;
    for (const [code, count] of refusals) logEvent("auth_rejected", { code, count });
    refusals.clear();
  };
  const refused = (code: string) => {
    refusals.set(code, (refusals.get(code) ?? 0) + 1);
    window ??= setTimeout(reportRefusals, REFUSAL_WINDOW_MS).unref();
  };

  const admitted = (req: IncomingMessage, res: ServerResponse): boolean => {
    // Both helpers answer 403 themselves.
    if (!hostIsValid(req, res)) return (refused("host"), false);
    if (!originIsValid(req, res)) return (refused("origin"), false);
    const auth = checkToken(req.headers.authorization);
    if (auth !== "ok") {
      refused(auth);
      res.writeHead(401, { "www-authenticate": "Bearer" }).end();
      return false;
    }
    if (!gate.isOpen()) {
      const error = { code: -32_000, message: "Unavailable: the observability export is failing" };
      sendJson(res, 503, { jsonrpc: "2.0", error, id: null }, { "retry-after": "30" });
      return false;
    }
    return true;
  };

  const server = createServer((req, res) => {
    const path = req.url?.split("?", 1)[0];
    if (path === "/healthz") {
      const state = gate.isOpen() ? "ok" : "degraded";
      if (gate.startupConfirmed) sendJson(res, 200, { status: "ok", export: state });
      else sendJson(res, 503, { status: "starting" });
    } else if (path !== "/mcp") {
      res.writeHead(404).end();
    } else if (admitted(req, res)) {
      void serveMcp(Object.assign(req, { method: req.method ?? "", url: req.url ?? "" }), res);
    }
  });
  server.headersTimeout = 10_000;
  server.requestTimeout = 30_000;
  return { server, reportRefusals, closeHandler: () => handler.close() };
}
