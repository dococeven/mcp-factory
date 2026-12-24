import { AsyncLocalStorage } from "node:async_hooks";
import { diag, DiagLogLevel } from "@opentelemetry/api";
import { OTLPLogExporter } from "@opentelemetry/exporter-logs-otlp-http";
import { resourceFromAttributes } from "@opentelemetry/resources";
import { BatchLogRecordProcessor, LoggerProvider, type LogRecordExporter } from "@opentelemetry/sdk-logs";

type Records = Parameters<LogRecordExporter["export"]>[0];
type ResultCallback = Parameters<LogRecordExporter["export"]>[1];

export interface ExportOutcome {
  /** True only when the collector accepted every record of the batch. */
  readonly confirmed: boolean;
  readonly eventNames: readonly string[];
}

interface ExportState {
  doubtful: boolean;
}

const EXPORT_TIMEOUT_MS = 5000;
const MAX_QUEUE_SIZE = 2048;

/**
 * The official exporter reports a partial rejection as a success and only writes a warning on the
 * OpenTelemetry diagnostic logger. Each export runs in its own async context, so that a warning is
 * charged to the export that caused it.
 */
const current = new AsyncLocalStorage<ExportState>();
const active = new Set<ExportState>();

/** Whether this diagnostic leaves the acceptance of the batch in doubt. */
export function isDoubtful(message: string, detail: unknown): boolean {
  if (!message.startsWith("Received Partial Success response") || typeof detail !== "string") return true;
  try {
    const reply: unknown = JSON.parse(detail);
    if (typeof reply !== "object" || reply === null) return true;
    const rejected = "rejectedLogRecords" in reply ? reply.rejectedLogRecords : 0;
    // The count is a 64-bit integer, written as text or as a number.
    return rejected !== 0 && !(typeof rejected === "string" && /^0+$/.test(rejected));
  } catch {
    return true;
  }
}

function onWarning(message: string, ...details: unknown[]): void {
  if (!isDoubtful(message, details[0])) return;
  const state = current.getStore();
  // A warning that cannot be attributed puts every export in flight in doubt.
  for (const each of state === undefined ? active : [state]) each.doubtful = true;
}

function listenToDiagnostics(): void {
  const ignore = () => {};
  // Texts are never logged: they may quote headers or a collector's reply. Failures reach the gate
  // through the export result.
  diag.setLogger(
    { error: ignore, warn: onWarning, info: ignore, debug: ignore, verbose: ignore },
    { logLevel: DiagLogLevel.WARN, suppressOverrideMessage: true },
  );
}

/** Passes everything to the official exporter and reports what became of each batch. */
export class ConfirmingExporter implements LogRecordExporter {
  readonly #inner: LogRecordExporter;
  readonly #onStart: (records: number) => void;
  readonly #onOutcome: (outcome: ExportOutcome) => void;

  constructor(
    inner: LogRecordExporter,
    onStart: (records: number) => void,
    onOutcome: (outcome: ExportOutcome) => void,
  ) {
    listenToDiagnostics();
    this.#inner = inner;
    this.#onStart = onStart;
    this.#onOutcome = onOutcome;
  }

  export(records: Records, callback: ResultCallback): void {
    const state: ExportState = { doubtful: false };
    const eventNames = records.map((record) => record.eventName ?? "");
    active.add(state);
    this.#onStart(records.length);
    current.run(state, () => {
      this.#inner.export(records, (result) => {
        active.delete(state);
        // 0 is ExportResultCode.SUCCESS, whose package is not a direct dependency.
        const code: number = result.code;
        this.#onOutcome({ confirmed: code === 0 && !state.doubtful, eventNames });
        callback(result);
      });
    });
  }

  forceFlush(): Promise<void> {
    return this.#inner.forceFlush();
  }

  shutdown(): Promise<void> {
    return this.#inner.shutdown();
  }
}

export interface Pipeline {
  readonly provider: LoggerProvider;
  readonly reserve: () => boolean;
}

export interface PipelineOptions {
  readonly url: string;
  readonly headers: Readonly<Record<string, string>>;
  readonly serviceName: string;
  readonly onOutcome: (outcome: ExportOutcome) => void;
}

export function createPipeline(options: PipelineOptions): Pipeline {
  // The batch processor drops records without a word when its queue is full, so the queue is
  // counted here and a full one is refused before it is reached.
  let queued = 0;
  const exporter = new ConfirmingExporter(
    new OTLPLogExporter({
      url: options.url,
      headers: { ...options.headers },
      timeoutMillis: EXPORT_TIMEOUT_MS,
    }),
    (records) => {
      queued -= records;
    },
    options.onOutcome,
  );
  const provider = new LoggerProvider({
    resource: resourceFromAttributes({ "service.name": options.serviceName }),
    processors: [
      new BatchLogRecordProcessor({
        exporter,
        maxQueueSize: MAX_QUEUE_SIZE,
        maxExportBatchSize: 512,
        scheduledDelayMillis: 1000,
        exportTimeoutMillis: EXPORT_TIMEOUT_MS * 2,
      }),
    ],
  });
  const reserve = () => {
    if (queued >= MAX_QUEUE_SIZE) return false;
    queued += 1;
    return true;
  };
  return { provider, reserve };
}
