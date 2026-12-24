import { request } from "node:http";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConfigError } from "../config/load.ts";
import { connectorProblems, type Connector } from "../server/manifest.ts";
import { startServer, StartupError } from "../server/start.ts";
import {
  ACCEPT,
  connectorSecrets,
  ERAS,
  HEADER_SECRET,
  instrument,
  PARTIAL,
  prepareStart,
  rawCall,
  rawHeaders,
  startHarness,
  TOKEN,
  validEnv,
  withClient,
  type Harness,
  type Reply,
} from "./harness.ts";

const GRACE_MS = 30_000;

/** Sends the headers and half of the body, then the rest once `beforeRest` is done. */
function callInTwoParts(url: string, body: string, beforeRest: () => Promise<void>): Promise<string> {
  return new Promise((resolve, reject) => {
    const headers = { ...rawHeaders(`Bearer ${TOKEN}`), "content-length": Buffer.byteLength(body) };
    const req = request(url, { method: "POST", headers }, (res) => {
      let text = "";
      res.on("data", (chunk: Buffer) => (text += chunk.toString()));
      res.on("end", () => resolve(text));
    });
    req.on("error", reject);
    req.write(body.slice(0, 20));
    beforeRest().then(() => req.end(body.slice(20)), reject);
  });
}

/** The rules every connector must obey, checked through real HTTP (ADR-0014, invariant 6). */
export function describeConnectorContract(connector: Connector): void {
  const [tool] = connector.tools;
  if (tool === undefined) throw new Error(`${connector.name} has no tool`);
  const required = Object.keys(validEnv(connector, "")).filter(
    (name) => name !== "OTEL_EXPORTER_OTLP_HEADERS",
  );

  describe(`contract of ${connector.name}`, () => {
    let harness: Harness | undefined;
    const start = async (served: Connector) => (harness = await startHarness(served));
    afterEach(async () => {
      await harness?.stop();
      harness = undefined;
    });

    it("declares valid, read-only, strict tools", () => {
      expect(connectorProblems(connector)).toEqual([]);
    });

    it.each(required)("refuses to start without %s", async (name) => {
      const { collector, options } = await prepareStart(connector);
      const failure = startServer(connector, { ...options, env: { ...options.env, [name]: undefined } });
      await expect(failure).rejects.toSatisfy(
        (error) => error instanceof ConfigError && error.problems.some(({ variable }) => variable === name),
      );
      expect(collector.bodies).toEqual([]);
    });

    it.each<[string, Reply]>([
      ["refused", 401],
      ["partially rejected", PARTIAL],
      ["left unanswered", "hang"],
    ])(
      "serves nothing and does not start when server_started is %s",
      async (_, reply) => {
        const served = instrument(connector);
        let duringStart: Promise<number[]> | undefined;
        const { collector, options } = await prepareStart(served.connector, {
          onListening: (port) => {
            const call = fetch(`http://127.0.0.1:${port}/mcp`, {
              method: "POST",
              headers: rawHeaders(`Bearer ${TOKEN}`),
              body: rawCall(tool.name, tool.example),
            });
            const health = fetch(`http://127.0.0.1:${port}/healthz`);
            duringStart = Promise.all([call, health]).then((all) => all.map((each) => each.status));
          },
        });
        // Answered only after both requests, which must find the gate closed.
        collector.reply = async () => {
          await duringStart;
          return reply;
        };
        await expect(startServer(served.connector, options)).rejects.toThrow(
          new StartupError("observability_not_confirmed"),
        );
        expect(await duringStart).toEqual([503, 503]);
        expect(served.calls).toEqual([]);
      },
      15_000,
    );

    it.each([
      ["no token", undefined],
      ["a wrong token", `Bearer ${TOKEN}x`],
      ["another scheme", `Basic ${TOKEN}`],
    ])("answers 401 without detail to %s", async (_, authorization) => {
      const served = instrument(connector);
      const { url } = await start(served.connector);
      const body = rawCall(tool.name, tool.example);
      const res = await fetch(url, { method: "POST", headers: rawHeaders(authorization), body });
      expect([res.status, res.headers.get("www-authenticate"), await res.text()]).toEqual([
        401,
        "Bearer",
        "",
      ]);
      expect(served.calls).toEqual([]);
    });

    describe.each(ERAS)("with the official client, %s", (era) => {
      it("lists the tools as read-only with strict schemas", async () => {
        const { url } = await start(connector);
        const { tools } = await withClient(url, era, (client) => client.listTools());
        expect(tools.map(({ name }) => name)).toEqual(connector.tools.map(({ name }) => name));
        for (const listed of tools) {
          expect(listed.title).toBeTruthy();
          expect(listed.annotations?.readOnlyHint).toBe(true);
          expect(listed.inputSchema["additionalProperties"]).toBe(false);
        }
      });

      it("calls every tool, with both events", async () => {
        const served = instrument(connector);
        const { url, server, collector } = await start(served.connector);
        await withClient(url, era, async (client) => {
          for (const { name, example } of connector.tools) {
            const args = example;
            const result = await client.callTool({ name, arguments: args });
            expect(result.isError ?? false).toBe(false);
          }
        });
        expect(served.calls).toEqual(connector.tools.map(({ name }) => name));
        await server.heartbeat();
        expect(collector.count("tool_called")).toBe(connector.tools.length);
        expect(collector.count("tool_completed")).toBe(connector.tools.length);
      });

      it("refuses an unknown input field, with both events", async () => {
        const served = instrument(connector);
        const { url, lines } = await start(served.connector);
        const args = { ...tool.example, not_a_field: 1 };
        const result = await withClient(url, era, (client) =>
          client.callTool({ name: tool.name, arguments: args }),
        );
        expect(result.isError).toBe(true);
        expect(served.calls).toEqual([]);
        const events = lines.filter((line) => line.startsWith("event=tool_"));
        expect(events).toHaveLength(2);
        expect(events[1]).toContain("outcome=error code=invalid_input");
      });

      it("stops when exports fail for too long, and resumes without a restart", async () => {
        const served = instrument(connector);
        const { url, server, collector, clock, lines } = await start(served.connector);
        const call = () =>
          withClient(url, era, (client) => client.callTool({ name: tool.name, arguments: tool.example }));
        collector.reply = () => 401;
        clock.advance(GRACE_MS);
        await expect(call()).rejects.toThrow(/503|observability export is failing/);
        await server.heartbeat();
        expect(served.calls).toEqual([]);
        expect(lines.filter((line) => line.startsWith("event=export_degraded"))).toHaveLength(1);

        collector.reply = () => ACCEPT;
        await server.heartbeat();
        await call();
        expect(served.calls).toEqual([tool.name]);
        expect(lines.filter((line) => line.startsWith("event=export_recovered"))).toHaveLength(1);
      });
    });

    it("runs no tool code when the gate closes after the request was admitted", async () => {
      const served = instrument(connector);
      const { url, server, clock } = await start(served.connector);
      const reads = clock.reads;
      const body = rawCall(tool.name, tool.example);
      const answer = await callInTwoParts(url, body, async () => {
        // The gate reads the clock once, on admission; the body is still incomplete.
        await vi.waitFor(() => expect(clock.reads).toBeGreaterThan(reads));
        clock.advance(GRACE_MS);
      });
      expect(answer).toContain("observability_unavailable");
      expect(served.calls).toEqual([]);

      await server.heartbeat();
      await callInTwoParts(url, body, () => Promise.resolve());
      expect(served.calls).toEqual([tool.name]);
    });

    it("never shows a secret in an event, a line or an answer", async () => {
      const markers = [TOKEN, HEADER_SECRET, ...Object.values(connectorSecrets(connector))];
      const served = instrument(connector, () => {
        throw new Error(`upstream said ${markers.join(" ")}`);
      });
      const { url, server, collector, lines } = await start(served.connector);
      const headers = rawHeaders(`Bearer ${TOKEN}`);
      const body = rawCall(tool.name, tool.example);
      const answer = await (await fetch(url, { method: "POST", headers, body })).text();
      const malformed = await (
        await fetch(url, { method: "POST", headers, body: `{"broken": "${TOKEN}` })
      ).text();
      await server.heartbeat();

      expect(answer).toContain("internal");
      expect(served.calls).toEqual([tool.name]);
      expect(collector.authorization).toBe(`Bearer ${HEADER_SECRET}`);
      const everything = [answer, malformed, ...lines, ...collector.bodies].join("\n");
      expect(markers.filter((marker) => everything.includes(marker))).toEqual([]);
    });
  });
}
