import { SeverityNumber } from "@opentelemetry/api";
import type { LoggerProvider } from "@opentelemetry/sdk-logs";

export type FieldValue = string | number | boolean;
export type Fields = Readonly<Record<string, FieldValue>>;
/** Answers false when the export queue is full: the event is then on stdout only. */
export type LogEvent = (name: string, fields?: Fields) => boolean;
export type WriteLine = (line: string) => void;

const REDACTED = "[redacted]";
const SENSITIVE_NAME = /password|secret|token|key|credential/i;
/** Shorter values would match ordinary text and hide it. */
const MIN_SECRET_LENGTH = 6;

/** Redacts by attribute name (ADR-0013, invariant 7) and by value. */
export function redact(fields: Fields, secrets: readonly string[]): Record<string, FieldValue> {
  const known = secrets.filter((secret) => secret.length >= MIN_SECRET_LENGTH);
  return Object.fromEntries(
    Object.entries(fields).map(([name, value]) => {
      const text = String(value);
      const hidden = SENSITIVE_NAME.test(name) || known.some((secret) => text.includes(secret));
      return [name, hidden ? REDACTED : value];
    }),
  );
}

/** One line, `event=<name> key=value` (ADR-0008). A value that is not a plain word is quoted. */
export function formatEvent(name: string, fields: Fields = {}): string {
  const parts = Object.entries(fields).map(([key, value]) => {
    const text = String(value);
    return `${key}=${/^[\w.:/[\]-]+$/.test(text) ? text : JSON.stringify(text)}`;
  });
  return [`event=${name}`, ...parts].join(" ");
}

export interface EventLoggerOptions {
  readonly provider: LoggerProvider;
  /** Fields added to every event. */
  readonly common: Fields;
  readonly secrets: readonly string[];
  readonly writeLine: WriteLine;
  /** Asks for room in the export queue; false means that the record would be lost. */
  readonly reserve: () => boolean;
}

/** The only way to log: an OpenTelemetry record, mirrored on stdout. */
export function createEventLogger(options: EventLoggerOptions): LogEvent {
  const logger = options.provider.getLogger("core");
  let dropped = 0;

  const record = (name: string, fields: Fields): boolean => {
    if (!options.reserve()) return false;
    const attributes = { event: name, ...fields };
    logger.emit({
      eventName: name,
      severityNumber: SeverityNumber.INFO,
      severityText: "INFO",
      body: formatEvent(name, fields),
      attributes,
    });
    return true;
  };

  const emit = (name: string, fields: Fields): boolean => {
    const safe = redact({ ...options.common, ...fields }, options.secrets);
    options.writeLine(formatEvent(name, safe));
    const accepted = record(name, safe);
    if (!accepted) dropped += 1;
    return accepted;
  };

  return (name, fields = {}) => {
    const accepted = emit(name, fields);
    if (dropped === 0) return accepted;
    // The loss is itself an event, sent as soon as there is room for it.
    const lost = redact({ ...options.common, count: dropped }, options.secrets);
    if (record("export_records_dropped", lost)) {
      options.writeLine(formatEvent("export_records_dropped", lost));
      dropped = 0;
    }
    return accepted;
  };
}
