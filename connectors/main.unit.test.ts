import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { expect, it, onTestFinished, vi } from "vitest";
import { FakeCollector, validEnv } from "#core/testing/harness.ts";
import { connector } from "./dummy/connector.ts";

const MAIN = fileURLToPath(new URL("main.ts", import.meta.url));

/** Runs the real process, and sends it SIGTERM once `ready` is done. */
function run(
  env: Record<string, string>,
  ready?: () => Promise<unknown>,
): Promise<{ code: number | null; output: string }> {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [MAIN], { env });
    let output = "";
    child.stderr.on("data", (chunk: Buffer) => (output += chunk.toString()));
    child.stdout.on("data", (chunk: Buffer) => (output += chunk.toString()));
    // The process is stopped in both cases, and a failure to become ready is the failure reported.
    const waited = Promise.resolve(ready?.()).then(
      () => undefined,
      (error: unknown) => ({ error }),
    );
    if (ready !== undefined) void waited.then(() => child.kill("SIGTERM"));
    child.on("close", (code) => {
      void waited.then((failure) => {
        if (failure === undefined) resolve({ code, output });
        else reject(failure.error);
      });
    });
  });
}

it.each([{}, { CONNECTOR: "unknown" }, { CONNECTOR: "constructor" }])("exits with 1 for %j", async (env) => {
  expect(await run(env)).toEqual({
    code: 1,
    output: "event=server_start_refused reason=CONNECTOR_missing_or_unknown\n",
  });
});

it("names every missing variable, then exits with 1", async () => {
  const { code, output } = await run({ CONNECTOR: "dummy" });
  expect(code).toBe(1);
  expect(output).toContain("event=config_invalid variable=AUTH_MODE reason=missing\n");
  expect(output).toMatch(/event=server_start_refused reason=invalid_configuration\n$/);
});

it("exits with 1 when no collector answers", async () => {
  const env = { ...validEnv(connector, "http://127.0.0.1:1"), CONNECTOR: "dummy", PORT: "38471" };
  const { code, output } = await run(env);
  expect(code).toBe(1);
  expect(output).toMatch(/event=server_start_refused reason=observability_not_confirmed\n$/);
}, 15_000);

/** Stops with the test, whatever its result. */
async function startCollector(): Promise<FakeCollector> {
  const collector = await new FakeCollector().start();
  onTestFinished(() => collector.stop());
  return collector;
}

const statusOf = async (port: string) => (await fetch(`http://127.0.0.1:${port}/healthz`)).status;

it("starts, then stops cleanly on SIGTERM", async () => {
  const collector = await startCollector();
  const env = { ...validEnv(connector, collector.url), CONNECTOR: "dummy", PORT: "38472" };
  const { code, output } = await run(env, () =>
    vi.waitFor(async () => expect(await statusOf(env.PORT)).toBe(200), 5000),
  );
  expect([code, output.includes("event=server_stopped")]).toEqual([0, true]);
}, 15_000);

it("stops at once on SIGTERM while it is still starting", async () => {
  const collector = await startCollector();
  collector.reply = () => "hang";
  const env = { ...validEnv(connector, collector.url), CONNECTOR: "dummy", PORT: "38473" };
  const { code, output } = await run(env, () =>
    vi.waitFor(async () => expect(await statusOf(env.PORT)).toBe(503), 4000),
  );
  expect([code, output.includes("server_start_refused")]).toEqual([0, false]);
}, 15_000);
