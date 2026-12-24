import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { onTestFinished } from "vitest";
import type { Env } from "../config/load.ts";
import { connectorProblems, type Connector, type ToolContext } from "../server/manifest.ts";
import { startServer, type RunningServer, type StartOptions } from "../server/start.ts";

export const TOKEN = "marker-auth-token-0123456789-abcdefghij"; // pragma: allowlist secret
export const HEADER_SECRET = "marker-collector-credential"; // pragma: allowlist secret
const HOST = "127.0.0.1";

export async function listen(server: Server): Promise<number> {
  await new Promise<void>((resolve) => {
    server.listen(0, HOST, resolve);
  });
  const address = server.address();
  if (address === null || typeof address === "string") throw new Error("no port");
  return address.port;
}

/** `hang` never answers; a number is a status; a string is the body of a 200. */
export type Reply = number | "hang" | { readonly body: string };
export const ACCEPT: Reply = { body: "{}" };
export const PARTIAL: Reply = { body: '{"partialSuccess":{"rejectedLogRecords":"1","errorMessage":"no"}}' };

/** A real HTTP collector: the official exporter is under test, not a stand-in. */
export class FakeCollector {
  readonly bodies: string[] = [];
  /** Chooses the answer from the batch received. */
  reply: (body: string) => Reply | Promise<Reply> = () => ACCEPT;
  authorization: string | undefined;
  readonly #server = createServer((req, res) => {
    let body = "";
    req.on("data", (chunk: Buffer) => (body += chunk.toString()));
    req.on("end", () => void this.#answer(body, req, res));
  });
  url = "";

  async #answer(body: string, req: IncomingMessage, res: ServerResponse): Promise<void> {
    this.bodies.push(body);
    this.authorization = req.headers.authorization;
    const reply = await this.reply(body);
    if (reply === "hang") return;
    res.writeHead(typeof reply === "number" ? reply : 200, { "content-type": "application/json" });
    res.end(typeof reply === "number" ? "{}" : reply.body);
  }

  async start(): Promise<this> {
    this.url = `http://${HOST}:${await listen(this.#server)}`;
    return this;
  }

  stop(): void {
    this.#server.closeAllConnections();
    this.#server.close();
  }

  count(event: string): number {
    return this.bodies.join("\n").split(`"eventName":"${event}"`).length - 1;
  }
}

/** A clock moved by hand. `reads` lets a test wait until the server looked at it. */
export class ManualClock {
  #time = 1000;
  reads = 0;
  readonly now = () => {
    this.reads += 1;
    return this.#time;
  };
  advance(ms: number): void {
    this.#time += ms;
  }
}

/** A connector whose tools do what the test says, with their real names and schemas. */
export function instrument(connector: Connector, behaviour: (context: ToolContext) => unknown = () => null) {
  const calls: string[] = [];
  const tools = connector.tools.map((tool) => ({
    ...tool,
    prepare: (raw: unknown) => {
      const prepared = tool.prepare(raw);
      if (!prepared.ok) return prepared;
      const run = async (context: ToolContext) => {
        calls.push(tool.name);
        await behaviour(context);
        return { ran: true };
      };
      return { ok: true as const, run };
    },
  }));
  const instrumented: Connector = { ...connector, tools };
  if (connectorProblems(instrumented).length > 0) throw new Error("the connector itself is invalid");
  return { connector: instrumented, calls };
}

/** Distinct, recognisable values for the keys of a connector. */
export const connectorSecrets = (connector: Connector) =>
  Object.fromEntries(connector.config.map(({ name }) => [name, `marker-value-of-${name.toLowerCase()}`]));

export function validEnv(connector: Connector, collectorUrl: string): Record<string, string> {
  return {
    AUTH_MODE: "token",
    AUTH_TOKEN: TOKEN,
    PUBLIC_BASE_URL: "https://127.0.0.1",
    OTEL_EXPORTER_OTLP_ENDPOINT: collectorUrl,
    OTEL_EXPORTER_OTLP_HEADERS: `Authorization=Bearer%20${HEADER_SECRET}`,
    OBS_STARTUP_TIMEOUT_S: "5",
    OBS_FAIL_CLOSED_AFTER_S: "30",
    BUILD_SHA: "0123456789abcdef0123456789abcdef01234567", // pragma: allowlist secret
    ...connectorSecrets(connector),
  };
}

export interface Harness {
  readonly collector: FakeCollector;
  readonly clock: ManualClock;
  readonly lines: string[];
  readonly server: RunningServer;
  readonly url: string;
  readonly stop: () => Promise<void>;
}

export type Overrides = Partial<StartOptions> & { readonly env?: Env };

/** Everything needed to start a server; the collector stops with the test, whatever its result. */
export async function prepareStart(connector: Connector, overrides: Overrides = {}) {
  const collector = await new FakeCollector().start();
  onTestFinished(() => collector.stop());
  const clock = new ManualClock();
  const lines: string[] = [];
  const options: StartOptions = {
    env: validEnv(connector, collector.url),
    writeLine: (line) => lines.push(line),
    now: clock.now,
    port: 0,
    ...overrides,
  };
  return { collector, clock, lines, options };
}

export async function startHarness(connector: Connector): Promise<Harness> {
  const { collector, clock, lines, options } = await prepareStart(connector);
  const server = await startServer(connector, options);
  return {
    collector,
    clock,
    lines,
    server,
    url: `http://${HOST}:${server.port}/mcp`,
    stop: () => server.close(),
  };
}

export type Era = "legacy" | "2026-07-28";
export const ERAS: readonly Era[] = ["legacy", "2026-07-28"];

/** Runs `use` with the official client, in one generation of the protocol. */
export async function withClient<T>(url: string, era: Era, use: (client: Client) => Promise<T>): Promise<T> {
  const options = era === "legacy" ? {} : { versionNegotiation: { mode: { pin: era } } };
  const client = new Client({ name: "contract", version: "1" }, options);
  const requestInit = { headers: { authorization: `Bearer ${TOKEN}` } };
  await client.connect(new StreamableHTTPClientTransport(new URL(url), { requestInit }));
  try {
    return await use(client);
  } finally {
    await client.close();
  }
}

/** One tool call as raw HTTP, for the cases a well-behaved client cannot produce. */
export const rawCall = (tool: string, input: unknown) =>
  JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: tool, arguments: input } });

export const rawHeaders = (authorization: string | undefined): Record<string, string> => ({
  "content-type": "application/json",
  accept: "application/json, text/event-stream",
  ...(authorization === undefined ? {} : { authorization }),
});
