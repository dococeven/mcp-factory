import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, describe, expect, it } from "vitest";
import { ConfigError, loadConfig, type ConfigKey, type Env } from "./load.ts";

const TOKEN = "t".repeat(32);
const valid: Env = {
  AUTH_MODE: "token",
  AUTH_TOKEN: TOKEN,
  PUBLIC_BASE_URL: "https://example.invalid",
  OTEL_EXPORTER_OTLP_ENDPOINT: "http://collector.invalid:4318/",
  OBS_STARTUP_TIMEOUT_S: "10",
  OBS_FAIL_CLOSED_AFTER_S: "60",
  BUILD_SHA: "a".repeat(40),
};
const KEYS: ConfigKey[] = [
  { name: "DEMO_API_KEY", secret: true },
  { name: "DEMO_USER", secret: false },
];

function problems(changes: Env, keys: ConfigKey[] = []): string[] {
  try {
    loadConfig({ ...valid, ...changes }, "demo", keys);
  } catch (error) {
    if (error instanceof ConfigError) return error.problems.map((each) => `${each.variable}:${each.reason}`);
    throw error;
  }
  return [];
}

describe("loadConfig", () => {
  const dir = mkdtempSync(join(tmpdir(), "mcp-config-"));
  afterAll(() => rmSync(dir, { recursive: true }));
  const file = (name: string, content: string) => {
    const path = join(dir, name);
    writeFileSync(path, content);
    return path;
  };

  it("loads a valid configuration", () => {
    const config = loadConfig(valid, "demo", []);
    expect(config).toMatchObject({
      otlpLogsUrl: "http://collector.invalid:4318/v1/logs",
      startupTimeoutMs: 10_000,
      failClosedAfterMs: 60_000,
      port: 8080,
      connector: {},
      secrets: [TOKEN],
    });
  });

  it.each<[string, Env]>([
    ["AUTH_MODE:missing", { AUTH_MODE: "" }],
    ["AUTH_MODE:mode_not_implemented", { AUTH_MODE: "oauth" }],
    ["AUTH_MODE:unknown_mode", { AUTH_MODE: "none" }],
    ["AUTH_TOKEN:shorter_than_32_characters", { AUTH_TOKEN: "t".repeat(31) }],
    ["AUTH_TOKEN:not_printable_ascii", { AUTH_TOKEN: `${TOKEN} ${TOKEN}` }],
    ["PUBLIC_BASE_URL:https_required", { PUBLIC_BASE_URL: "http://example.invalid" }],
    ["PUBLIC_BASE_URL:not_an_http_url", { PUBLIC_BASE_URL: "example" }],
    [
      "OTEL_EXPORTER_OTLP_ENDPOINT:credentials_query_or_fragment_not_allowed",
      { OTEL_EXPORTER_OTLP_ENDPOINT: "http://collector.invalid/?a=b" },
    ],
    ["OTEL_EXPORTER_OTLP_HEADERS:malformed", { OTEL_EXPORTER_OTLP_HEADERS: "no-equal-sign" }],
    ["OTEL_EXPORTER_OTLP_HEADERS:malformed", { OTEL_EXPORTER_OTLP_HEADERS: "a=%zz" }],
    ["OTEL_SERVICE_NAME:not_mcp_connector_name", { OTEL_SERVICE_NAME: "other" }],
    ["OTEL_EXPORTER_OTLP_PROTOCOL:only_http_json", { OTEL_EXPORTER_OTLP_PROTOCOL: "grpc" }],
    [
      "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT:not_supported",
      { OTEL_EXPORTER_OTLP_LOGS_ENDPOINT: "http://example.invalid" },
    ],
    ["OBS_STARTUP_TIMEOUT_S:not_between_5_and_120", { OBS_STARTUP_TIMEOUT_S: "4" }],
    ["OBS_FAIL_CLOSED_AFTER_S:not_between_30_and_600", { OBS_FAIL_CLOSED_AFTER_S: "1e2" }],
    ["BUILD_SHA:not_40_hexadecimal_characters", { BUILD_SHA: "abc" }],
    ["PORT:not_between_1_and_65535", { PORT: "70000" }],
  ])("reports %s", (expected, changes) => {
    expect(problems(changes)).toEqual([expected]);
  });

  it("accepts http on loopback, the right service name and the supported protocol", () => {
    const changes = {
      PUBLIC_BASE_URL: "http://localhost:8080",
      OTEL_SERVICE_NAME: "mcp-demo",
      OTEL_EXPORTER_OTLP_PROTOCOL: "http/json",
    };
    expect(problems(changes)).toEqual([]);
  });

  it("reports every problem at once, without any value", () => {
    const changes = { AUTH_TOKEN: "short-secret", BUILD_SHA: "wrong-value", DEMO_USER: "" };
    const found = problems(changes, KEYS);
    expect(found).toHaveLength(4);
    expect(found.join(" ")).not.toMatch(/short-secret|wrong-value/);
  });

  it("reads secrets from files, without the final newline", () => {
    const config = loadConfig(
      {
        ...valid,
        AUTH_TOKEN: undefined,
        AUTH_TOKEN_FILE: file("token", `${TOKEN}\n`),
        OTEL_EXPORTER_OTLP_HEADERS_FILE: file("headers", "Authorization=Basic%20abcdef,X_Org.Id=one"),
        DEMO_API_KEY_FILE: file("key", "key-value"),
        DEMO_USER: "42",
        OTHER_SECRET: "never passed on", // pragma: allowlist secret
      },
      "demo",
      KEYS,
    );
    expect(config.authToken).toBe(TOKEN);
    expect(config.otlpHeaders).toEqual({ Authorization: "Basic abcdef", "X_Org.Id": "one" });
    expect(config.connector).toEqual({ DEMO_API_KEY: "key-value", DEMO_USER: "42" }); // pragma: allowlist secret
    expect(config.secrets).toEqual([TOKEN, "Basic abcdef", "abcdef", "one", "key-value"]);
  });

  it("keeps a header whose name means something to JavaScript", () => {
    const config = loadConfig({ ...valid, OTEL_EXPORTER_OTLP_HEADERS: "__proto__=value" }, "demo", []);
    expect(Object.entries(config.otlpHeaders)).toEqual([["__proto__", "value"]]);
  });

  it("refuses a secret given twice, an unreadable file and an empty one", () => {
    const token = file("token2", TOKEN);
    expect(problems({ AUTH_TOKEN_FILE: token })).toEqual(["AUTH_TOKEN:set_twice_with_file"]);
    const absent = { AUTH_TOKEN: "", AUTH_TOKEN_FILE: join(dir, "absent") };
    expect(problems(absent)).toEqual(["AUTH_TOKEN_FILE:unreadable"]);
    const empty = { AUTH_TOKEN: "", AUTH_TOKEN_FILE: file("empty", "\n") };
    expect(problems(empty)).toEqual(["AUTH_TOKEN_FILE:empty"]);
  });
});
