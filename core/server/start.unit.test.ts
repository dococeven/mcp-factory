import { request } from "node:http";
import { afterEach, describe, expect, it, vi } from "vitest";
import { connector } from "../testing/connector.ts";
import { prepareStart, rawCall, rawHeaders, startHarness, TOKEN, type Harness } from "../testing/harness.ts";
import { startServer, StartupError } from "./start.ts";

const headers = rawHeaders(`Bearer ${TOKEN}`);
const body = rawCall("test_echo", { text: "hi" });

/** `fetch` does not let a caller choose the Host header. */
const statusWithHost = (url: string, host: string) =>
  new Promise<number | undefined>((resolve, reject) => {
    const req = request(url, { method: "POST", headers: { ...headers, host } }, (res) => {
      res.resume();
      resolve(res.statusCode);
    });
    req.on("error", reject);
    req.end(body);
  });

describe("a running server", () => {
  let harness: Harness | undefined;
  const start = async () => (harness = await startHarness(connector));
  afterEach(async () => {
    vi.useRealTimers();
    await harness?.stop();
    harness = undefined;
  });

  it("announces itself with the golden fields", async () => {
    const { lines, collector } = await start();
    expect(lines[0]).toBe(
      "event=server_started build_sha=0123456789abcdef0123456789abcdef01234567 " +
        "version=1.0.0 auth_mode=token upstream_access=none",
    );
    expect(collector.bodies[0]).toContain('"stringValue":"mcp-test"');
  });

  it("answers a call, and 404 outside its two paths", async () => {
    const { url } = await start();
    const res = await fetch(url, { method: "POST", headers, body });
    expect([res.status, await res.text()]).toEqual([200, expect.stringContaining("hi")]);
    expect((await fetch(new URL("/", url))).status).toBe(404);
    expect((await fetch(url, { headers })).status).toBe(405);
  });

  it("refuses a foreign Host or Origin before looking at the token", async () => {
    const { url } = await start();
    expect(await statusWithHost(url, "evil.invalid")).toBe(403);
    const evil = { ...headers, origin: "https://evil.invalid" };
    expect((await fetch(url, { method: "POST", headers: evil, body })).status).toBe(403);
    const own = { ...headers, origin: "https://127.0.0.1" };
    expect((await fetch(url, { method: "POST", headers: own, body })).status).toBe(200);
  });

  it("refuses a body over 1 MiB", async () => {
    const { url } = await start();
    const large = rawCall("test_echo", { text: "x".repeat(1024 * 1024) });
    expect((await fetch(url, { method: "POST", headers, body: large })).status).toBe(413);
  });

  it("reports refusals as one event per reason, with a count", async () => {
    const { url, server, lines } = await start();
    for (let i = 0; i < 3; i += 1) await fetch(url, { method: "POST", body });
    await fetch(url, { method: "POST", headers: rawHeaders("Bearer wrong"), body });
    expect(lines.filter((line) => line.startsWith("event=auth_rejected"))).toEqual([]);
    await server.close();
    const reported = lines.filter((line) => line.startsWith("event=auth_rejected"));
    expect(reported).toEqual([
      expect.stringMatching(/code=missing count=3$/),
      expect.stringMatching(/code=invalid count=1$/),
    ]);
    harness = undefined;
  });

  it("keeps the health endpoint at 200 when the gate closes", async () => {
    const { url, clock } = await start();
    const health = async (): Promise<unknown[]> => {
      const res = await fetch(new URL("/healthz", url));
      const state: unknown = await res.json();
      return [res.status, state];
    };
    expect(await health()).toEqual([200, { status: "ok", export: "ok" }]);
    clock.advance(30_000);
    expect(await health()).toEqual([200, { status: "ok", export: "degraded" }]);
  });

  it("sends one heartbeat at a time", async () => {
    const { server, collector } = await start();
    await Promise.all([server.heartbeat(), server.heartbeat()]);
    expect(collector.count("export_heartbeat")).toBe(1);
    await server.heartbeat();
    expect(collector.count("export_heartbeat")).toBe(2);
  });

  it("does not wait forever for a heartbeat that is never exported", async () => {
    const { server } = await start();
    await server.close();
    harness = undefined;
    // Once shut down, the exporter ignores records without a word.
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const done = vi.fn<() => void>();
    void server.heartbeat().then(done);
    await vi.advanceTimersByTimeAsync(9999);
    expect(done).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(done).toHaveBeenCalledOnce();
  });

  it("sends its last event before it stops", async () => {
    const { server, collector } = await start();
    await server.close();
    expect(collector.count("server_stopped")).toBe(1);
    harness = undefined;
  });
});

it("ignores a change of the system time", async () => {
  const { options } = await prepareStart(connector);
  const { now: _, ...withRealClock } = options;
  const server = await startServer(connector, withRealClock);
  vi.useFakeTimers({ toFake: ["Date"], now: Date.now() + 3_600_000 });
  const url = `http://127.0.0.1:${server.port}/mcp`;
  expect((await fetch(url, { method: "POST", headers, body })).status).toBe(200);
  vi.useRealTimers();
  await server.close();
});

it("does not start on a port already in use, or with an invalid connector", async () => {
  const other = await startHarness(connector);
  const { port } = other.server;
  const { options } = await prepareStart(connector);
  await expect(startServer(connector, { ...options, port })).rejects.toThrow(
    new StartupError("port_unavailable"),
  );
  await expect(startServer({ ...connector, tools: [] }, options)).rejects.toThrow(
    new StartupError("invalid_connector:no_tool"),
  );
  await other.stop();
});
