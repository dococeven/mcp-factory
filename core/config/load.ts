import { readFileSync } from "node:fs";

export type Env = Readonly<Record<string, string | undefined>>;

/** A configuration key declared by a connector. A secret may also come from `<NAME>_FILE`. */
export interface ConfigKey {
  readonly name: string;
  readonly secret: boolean;
}

export interface CoreConfig {
  readonly authMode: "token";
  readonly authToken: string;
  readonly publicBaseUrl: URL;
  readonly otlpLogsUrl: string;
  readonly otlpHeaders: Readonly<Record<string, string>>;
  readonly startupTimeoutMs: number;
  readonly failClosedAfterMs: number;
  readonly buildSha: string;
  readonly port: number;
  /** Values of the keys the connector declared, and nothing else. */
  readonly connector: Readonly<Record<string, string>>;
  /** Every loaded secret value, for redaction. */
  readonly secrets: readonly string[];
}

export interface ConfigProblem {
  readonly variable: string;
  readonly reason: string;
}

/** Carries variable names and reasons, never values (ADR-0007, invariant 1). */
export class ConfigError extends Error {
  readonly problems: readonly ConfigProblem[];
  constructor(problems: readonly ConfigProblem[]) {
    super("invalid configuration");
    this.name = "ConfigError";
    this.problems = problems;
  }
}

const LOOPBACK = new Set(["localhost", "127.0.0.1", "[::1]"]);

/** Standard variables this server does not read: set, they would be ignored in silence. */
const UNSUPPORTED = ["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", "OTEL_EXPORTER_OTLP_LOGS_HEADERS"];

class Reader {
  readonly problems: ConfigProblem[] = [];
  readonly #env: Env;
  constructor(env: Env) {
    this.#env = env;
  }

  fail(variable: string, reason: string): undefined {
    this.problems.push({ variable, reason });
    return undefined;
  }

  /** An empty variable counts as unset. */
  optional(name: string): string | undefined {
    const value = this.#env[name];
    return value === undefined || value === "" ? undefined : value;
  }

  required(name: string): string | undefined {
    return this.optional(name) ?? this.fail(name, "missing");
  }

  /** Reads `<name>` or `<name>_FILE`; both set is an error. */
  optionalSecret(name: string): string | undefined {
    const fileVariable = `${name}_FILE`;
    const plain = this.optional(name);
    const path = this.optional(fileVariable);
    if (path === undefined) return plain;
    if (plain !== undefined) return this.fail(name, "set_twice_with_file");
    let content: string;
    try {
      content = readFileSync(path, "utf8").replace(/\r?\n$/, "");
    } catch {
      return this.fail(fileVariable, "unreadable");
    }
    return content === "" ? this.fail(fileVariable, "empty") : content;
  }

  requiredSecret(name: string): string | undefined {
    const before = this.problems.length;
    const value = this.optionalSecret(name);
    if (value === undefined && this.problems.length === before) return this.fail(name, "missing");
    return value;
  }

  matching(name: string, pattern: RegExp, reason: string): string | undefined {
    const value = this.required(name);
    if (value === undefined || pattern.test(value)) return value;
    return this.fail(name, reason);
  }

  integer(name: string, min: number, max: number, fallback?: number): number | undefined {
    const value = fallback === undefined ? this.required(name) : this.optional(name);
    if (value === undefined) return fallback;
    const parsed = /^\d{1,6}$/.test(value) ? Number(value) : Number.NaN;
    return parsed >= min && parsed <= max ? parsed : this.fail(name, `not_between_${min}_and_${max}`);
  }

  url(name: string): URL | undefined {
    const value = this.required(name);
    if (value === undefined) return undefined;
    const url = URL.canParse(value) ? new URL(value) : undefined;
    if (url === undefined || !["http:", "https:"].includes(url.protocol)) {
      return this.fail(name, "not_an_http_url");
    }
    if (url.username !== "" || url.password !== "" || url.search !== "" || url.hash !== "") {
      return this.fail(name, "credentials_query_or_fragment_not_allowed");
    }
    return url;
  }
}

/** An HTTP token (RFC 9110). */
const HEADER_NAME = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;

/** Parses the OTEL_EXPORTER_OTLP_HEADERS format: `name=value,name=value`, values percent-encoded. */
function parseHeaders(raw: string): Record<string, string> | undefined {
  const headers: [string, string][] = [];
  for (const part of raw.split(",")) {
    const at = part.indexOf("=");
    const name = part.slice(0, Math.max(at, 0)).trim();
    if (!HEADER_NAME.test(name)) return undefined;
    try {
      headers.push([name, decodeURIComponent(part.slice(at + 1).trim())]);
    } catch {
      return undefined;
    }
  }
  // Unlike an assignment, this also keeps a name such as `__proto__`.
  return Object.fromEntries(headers);
}

function readAuth(reader: Reader): string | undefined {
  const mode = reader.required("AUTH_MODE");
  if (mode === "oauth") return reader.fail("AUTH_MODE", "mode_not_implemented");
  if (mode !== undefined && mode !== "token") return reader.fail("AUTH_MODE", "unknown_mode");
  const token = reader.requiredSecret("AUTH_TOKEN");
  if (token === undefined) return undefined;
  if (token.length < 32) return reader.fail("AUTH_TOKEN", "shorter_than_32_characters");
  // Anything else could never match an Authorization header.
  if (!/^[\x21-\x7e]+$/.test(token)) return reader.fail("AUTH_TOKEN", "not_printable_ascii");
  return token;
}

function readPublicUrl(reader: Reader): URL | undefined {
  const url = reader.url("PUBLIC_BASE_URL");
  if (url === undefined || url.protocol === "https:" || LOOPBACK.has(url.hostname)) return url;
  return reader.fail("PUBLIC_BASE_URL", "https_required");
}

function readOtlp(reader: Reader, serviceName: string) {
  const endpoint = reader.url("OTEL_EXPORTER_OTLP_ENDPOINT");
  const rawHeaders = reader.optionalSecret("OTEL_EXPORTER_OTLP_HEADERS");
  const headers = rawHeaders === undefined ? {} : parseHeaders(rawHeaders);
  if (headers === undefined) reader.fail("OTEL_EXPORTER_OTLP_HEADERS", "malformed");

  const name = reader.optional("OTEL_SERVICE_NAME");
  if (name !== undefined && name !== serviceName) reader.fail("OTEL_SERVICE_NAME", "not_mcp_connector_name");
  const protocol = reader.optional("OTEL_EXPORTER_OTLP_PROTOCOL");
  if (protocol !== undefined && protocol !== "http/json") {
    reader.fail("OTEL_EXPORTER_OTLP_PROTOCOL", "only_http_json");
  }
  for (const variable of UNSUPPORTED) {
    if (reader.optional(variable) !== undefined) reader.fail(variable, "not_supported");
  }
  const logsUrl = endpoint && `${endpoint.href.replace(/\/$/, "")}/v1/logs`;
  return { logsUrl, headers };
}

/** Loads and validates everything, or throws one ConfigError listing every problem. */
export function loadConfig(env: Env, connectorName: string, keys: readonly ConfigKey[]): CoreConfig {
  const reader = new Reader(env);
  const authToken = readAuth(reader);
  const publicBaseUrl = readPublicUrl(reader);
  const otlp = readOtlp(reader, `mcp-${connectorName}`);
  const startupTimeout = reader.integer("OBS_STARTUP_TIMEOUT_S", 5, 120);
  const failClosedAfter = reader.integer("OBS_FAIL_CLOSED_AFTER_S", 30, 600);
  const buildSha = reader.matching("BUILD_SHA", /^[0-9a-f]{40}$/, "not_40_hexadecimal_characters");
  const port = reader.integer("PORT", 1, 65_535, 8080);

  const connector: Record<string, string> = {};
  const secrets: string[] = [];
  for (const key of keys) {
    const value = key.secret ? reader.requiredSecret(key.name) : reader.required(key.name);
    if (value === undefined) continue;
    connector[key.name] = value;
    if (key.secret) secrets.push(value);
  }

  if (
    reader.problems.length > 0 ||
    authToken === undefined ||
    publicBaseUrl === undefined ||
    otlp.logsUrl === undefined ||
    otlp.headers === undefined ||
    startupTimeout === undefined ||
    failClosedAfter === undefined ||
    buildSha === undefined ||
    port === undefined
  ) {
    throw new ConfigError(reader.problems);
  }

  // A header value is often "<scheme> <credential>": the credential alone must be redacted too.
  const headerSecrets = Object.values(otlp.headers).flatMap((value) => [value, ...value.split(" ").slice(1)]);
  return {
    authMode: "token",
    authToken,
    publicBaseUrl,
    otlpLogsUrl: otlp.logsUrl,
    otlpHeaders: otlp.headers,
    startupTimeoutMs: startupTimeout * 1000,
    failClosedAfterMs: failClosedAfter * 1000,
    buildSha,
    port,
    connector,
    secrets: [authToken, ...headerSecrets, ...secrets],
  };
}
