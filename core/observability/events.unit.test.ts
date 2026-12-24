import { InMemoryLogRecordExporter, LoggerProvider, SimpleLogRecordProcessor } from "@opentelemetry/sdk-logs";
import { expect, it } from "vitest";
import { createEventLogger, formatEvent, redact } from "./events.ts";

const SECRET = "s3cret-value"; // pragma: allowlist secret

function setup(reserve: () => boolean = () => true) {
  const exporter = new InMemoryLogRecordExporter();
  const provider = new LoggerProvider({ processors: [new SimpleLogRecordProcessor({ exporter })] });
  const lines: string[] = [];
  const writeLine = (line: string) => void lines.push(line);
  const logEvent = createEventLogger({
    provider,
    common: { build_sha: "abc" },
    secrets: [SECRET, "a"],
    writeLine,
    reserve,
  });
  return { lines, logEvent, records: () => exporter.getFinishedLogRecords() };
}

it("writes one line per event and quotes what is not a plain word", () => {
  expect(formatEvent("x", { a: 1, b: true, c: "two words", d: "a=b", e: "line\nbreak" })).toBe(
    String.raw`event=x a=1 b=true c="two words" d="a=b" e="line\nbreak"`,
  );
});

it("redacts by name and by value, but ignores very short secrets", () => {
  const fields = { api_key: "v", Password: "v", count: 3, note: `has ${SECRET}`, plain: "banana" };
  expect(redact(fields, [SECRET, "a"])).toEqual({
    api_key: "[redacted]",
    Password: "[redacted]",
    count: 3,
    note: "[redacted]",
    plain: "banana",
  });
});

it("sends the same redacted content to the record and to the line", () => {
  const { lines, logEvent, records } = setup();
  logEvent("tool_called", { tool: "x", detail: SECRET });
  expect(lines).toEqual(["event=tool_called build_sha=abc tool=x detail=[redacted]"]);
  const [record] = records();
  expect(record?.eventName).toBe("tool_called");
  expect(record?.body).toBe(lines[0]);
  expect(record?.attributes).toEqual({
    event: "tool_called",
    build_sha: "abc",
    tool: "x",
    detail: "[redacted]",
  });
});

it("reports lost records as soon as there is room", () => {
  let room = false;
  const { lines, logEvent, records } = setup(() => room);
  expect([logEvent("one"), logEvent("two")]).toEqual([false, false]);
  expect(records()).toHaveLength(0);
  expect(lines).toHaveLength(2);
  room = true;
  expect(logEvent("three")).toBe(true);
  expect(records().map((record) => record.eventName)).toEqual(["three", "export_records_dropped"]);
  expect(lines.at(-1)).toBe("event=export_records_dropped build_sha=abc count=2");
});
