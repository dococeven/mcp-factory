import { once } from "node:events";
import { ConfigError, loadConfig, type CoreConfig, type Env } from "../config/load.ts";
import { createEventLogger, formatEvent, type LogEvent, type WriteLine } from "../observability/events.ts";
import { createPipeline, type ExportOutcome } from "../observability/exporter.ts";
import { Gate, STARTUP_EVENT, type Clock } from "../observability/gate.ts";
import { createHttpServer } from "./http.ts";
import { connectorProblems, type Connector } from "./manifest.ts";

const SHUTDOWN_GRACE_MS = 10_000;
/** Longer than an export may take, and no longer than the shortest interval between heartbeats. */
const HEARTBEAT_WAIT_MS = 10_000;

/** A reason to stop before serving. It carries identifiers only, never a value. */
export class StartupError extends Error {
  readonly reason: string;
  constructor(reason: string) {
    super(reason);
    this.name = "StartupError";
    this.reason = reason;
  }
}

export interface StartOptions {
  readonly env: Env;
  readonly writeLine: WriteLine;
  readonly now?: Clock;
  /** Overrides PORT; tests pass 0 to get a free one. */
  readonly port?: number;
  /** Called once the port is open, while the gate is still closed. */
  readonly onListening?: (port: number) => void;
}

export interface RunningServer {
  readonly port: number;
  /** Sends a heartbeat and waits until its export succeeded or failed. */
  readonly heartbeat: () => Promise<void>;
  readonly close: () => Promise<void>;
}

/** Tells the outcome of the next export that contains a given event; one waiter per event name. */
class OutcomeWaiter {
  readonly #waiting = new Map<string, (confirmed: boolean) => void>();

  next(eventName: string): Promise<boolean> {
    return new Promise((resolve) => this.#waiting.set(eventName, resolve));
  }

  settle(outcome: ExportOutcome): void {
    for (const name of new Set(outcome.eventNames)) {
      this.#waiting.get(name)?.(outcome.confirmed);
      this.#waiting.delete(name);
    }
  }
}

function withTimeout(confirmation: Promise<boolean>, ms: number): Promise<boolean> {
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve(false), ms);
    void confirmation.then((confirmed) => {
      clearTimeout(timer);
      resolve(confirmed);
    });
  });
}

/** Watches the gate and says when it closes and reopens. */
function createWatch(gate: Gate, logEvent: LogEvent): () => void {
  let degraded = false;
  return () => {
    if (!gate.startupConfirmed || gate.isOpen() !== degraded) return;
    degraded = !degraded;
    if (degraded) logEvent("export_degraded", { since_s: Math.round(gate.silentForMs() / 1000) });
    else logEvent("export_recovered");
  };
}

/** Starts one connector, or throws: ConfigError or StartupError. */
export async function startServer(connector: Connector, options: StartOptions): Promise<RunningServer> {
  const problems = connectorProblems(connector);
  if (problems.length > 0) throw new StartupError(`invalid_connector:${problems.join(",")}`);

  const config: CoreConfig = loadConfig(options.env, connector.name, connector.config);
  const now = options.now ?? (() => performance.now());
  const gate = new Gate(config.failClosedAfterMs, now);
  const outcomes = new OutcomeWaiter();
  let watch = () => {};

  const { provider, reserve } = createPipeline({
    url: config.otlpLogsUrl,
    headers: config.otlpHeaders,
    serviceName: `mcp-${connector.name}`,
    onOutcome: (outcome) => {
      gate.record(outcome);
      outcomes.settle(outcome);
      watch();
    },
  });
  const logEvent = createEventLogger({
    provider,
    reserve,
    common: { build_sha: config.buildSha },
    secrets: config.secrets,
    writeLine: options.writeLine,
  });
  watch = createWatch(gate, logEvent);

  const http = createHttpServer({ connector, config: config.connector, gate, logEvent, now }, config);
  const { server } = http;
  const stopListening = async () => {
    const closed = once(server, "close");
    server.close();
    const force = setTimeout(() => server.closeAllConnections(), SHUTDOWN_GRACE_MS);
    await closed;
    clearTimeout(force);
    await http.closeHandler();
  };

  server.listen(options.port ?? config.port);
  try {
    await once(server, "listening");
  } catch {
    await provider.shutdown();
    throw new StartupError("port_unavailable");
  }
  const address = server.address();
  const port = typeof address === "object" && address !== null ? address.port : config.port;

  const confirmation = outcomes.next(STARTUP_EVENT);
  logEvent(STARTUP_EVENT, {
    version: connector.version,
    auth_mode: config.authMode,
    upstream_access: connector.upstreamAccess,
  });
  void provider.forceFlush();
  options.onListening?.(port);
  if (!(await withTimeout(confirmation, config.startupTimeoutMs))) {
    server.closeAllConnections();
    await stopListening();
    void provider.shutdown();
    throw new StartupError("observability_not_confirmed");
  }

  let pending: Promise<unknown> | undefined;
  const heartbeat = async () => {
    watch();
    // One at a time: a second one would take the outcome of the first for its own.
    if (pending === undefined) {
      // A record refused by a full queue will never be exported, so there is nothing to wait for.
      if (!logEvent("export_heartbeat")) return;
      // Bounded: a wait that never ended would stop all later heartbeats, and close the gate for good.
      const sent = withTimeout(outcomes.next("export_heartbeat"), HEARTBEAT_WAIT_MS);
      pending = sent.finally(() => {
        pending = undefined;
      });
      void provider.forceFlush();
    }
    await pending;
  };
  const timer = setInterval(() => void heartbeat(), config.failClosedAfterMs / 3);

  const close = async () => {
    clearInterval(timer);
    await stopListening();
    http.reportRefusals();
    logEvent("server_stopped");
    await provider.shutdown();
  };
  return { port, heartbeat, close };
}

/** Entry point of the process: runs until SIGTERM or SIGINT, exits with 1 when it cannot start. */
export async function runConnector(connector: Connector): Promise<void> {
  const writeLine: WriteLine = (line) => process.stdout.write(`${line}\n`);
  let running: RunningServer | undefined;
  // Installed first: as process 1 of a container, Node would ignore a signal it does not handle.
  const stop = () => {
    if (running === undefined) process.exit(0);
    void running.close().then(() => process.exit(0));
  };
  process.once("SIGTERM", stop);
  process.once("SIGINT", stop);
  try {
    running = await startServer(connector, { env: process.env, writeLine });
  } catch (error) {
    if (error instanceof ConfigError) {
      for (const { variable, reason } of error.problems) {
        writeLine(formatEvent("config_invalid", { variable, reason }));
      }
      refuseStart("invalid_configuration");
    } else {
      refuseStart(error instanceof StartupError ? error.reason : "internal");
    }
  }
}

/** Says why on stdout, then exits with 1 once the line is written. */
export function refuseStart(reason: string): void {
  process.stdout.write(`${formatEvent("server_start_refused", { reason })}\n`, () => process.exit(1));
}
