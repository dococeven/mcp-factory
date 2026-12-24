import { diag } from "@opentelemetry/api";
import { OTLPLogExporter } from "@opentelemetry/exporter-logs-otlp-http";
import {
  InMemoryLogRecordExporter,
  LoggerProvider,
  SimpleLogRecordProcessor,
  type LogRecordExporter,
} from "@opentelemetry/sdk-logs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FakeCollector, type Reply } from "../testing/harness.ts";
import { ConfirmingExporter, createPipeline, isDoubtful, type ExportOutcome } from "./exporter.ts";
import { Gate } from "./gate.ts";

let collector: FakeCollector;
beforeEach(async () => {
  collector = await new FakeCollector().start();
});
afterEach(() => collector.stop());

/** One export per record and no queue, so that several exports are in flight together. */
function setup(inner?: LogRecordExporter) {
  const outcomes: ExportOutcome[] = [];
  const official = new OTLPLogExporter({ url: `${collector.url}/v1/logs`, timeoutMillis: 1000 });
  const exporter = new ConfirmingExporter(
    inner ?? official,
    () => {},
    (outcome) => outcomes.push(outcome),
  );
  const logger = new LoggerProvider({
    processors: [new SimpleLogRecordProcessor({ exporter })],
  }).getLogger("test");
  const send = (eventName: string) => logger.emit({ eventName });
  return { outcomes, send };
}

const partial = (content: string): Reply => ({ body: `{"partialSuccess":${content}}` });

describe("one export", () => {
  it.each<[string, boolean, Reply]>([
    ["full success", true, { body: "{}" }],
    ["empty partial success", true, partial("{}")],
    ["warning with zero rejected", true, partial('{"rejectedLogRecords":"0","errorMessage":"careful"}')],
    ["warning without a count", true, partial('{"errorMessage":"careful"}')],
    ["one rejected, as text", false, partial('{"rejectedLogRecords":"1"}')],
    ["two rejected, as a number", false, partial('{"rejectedLogRecords":2}')],
    ["unreadable count", false, partial('{"rejectedLogRecords":"many"}')],
    ["count of a wrong type (false)", false, partial('{"rejectedLogRecords":false}')],
    ["count of a wrong type (list)", false, partial('{"rejectedLogRecords":[]}')],
    ["empty count", false, partial('{"rejectedLogRecords":""}')],
    ["reply that is not JSON", false, { body: "<html>" }],
    ["401", false, 401],
    ["503", false, 503],
    ["no answer", false, "hang"],
  ])("%s: confirmed=%s", async (_, confirmed, reply) => {
    collector.reply = () => reply;
    const { outcomes, send } = setup();
    send("a");
    await vi.waitFor(() => expect(outcomes).toEqual([{ confirmed, eventNames: ["a"] }]), 4000);
  });
});

describe("several exports in flight", () => {
  it("charges each rejection to its own export, whatever the order of the replies", async () => {
    const bad = partial('{"rejectedLogRecords":"1"}');
    collector.reply = async (body) => {
      const isBad = body.includes('"eventName":"bad');
      // Rejections overtake successes that left before them.
      await new Promise((resolve) => setTimeout(resolve, isBad ? 5 : 60));
      return isBad ? bad : { body: "{}" };
    };
    const { outcomes, send } = setup();
    const names = Array.from({ length: 10 }, (_, i) => (i % 2 === 0 ? `good${i}` : `bad${i}`));
    for (const name of names) send(name);
    await vi.waitFor(() => expect(outcomes).toHaveLength(names.length), 2000);
    for (const { confirmed, eventNames } of outcomes) {
      expect([eventNames[0], confirmed]).toEqual([eventNames[0], eventNames[0]?.startsWith("good")]);
    }
  });

  it("keeps the gate closed when server_started is rejected and another export succeeds", async () => {
    collector.reply = (body) =>
      body.includes("server_started") ? partial('{"rejectedLogRecords":"1"}') : { body: "{}" };
    const { outcomes, send } = setup();
    send("server_started");
    send("export_heartbeat");
    await vi.waitFor(() => expect(outcomes).toHaveLength(2));
    const gate = new Gate(1000, () => 0);
    for (const outcome of outcomes) gate.record(outcome);
    expect(outcomes.filter(({ confirmed }) => confirmed)).toHaveLength(1);
    expect(gate.isOpen()).toBe(false);
  });

  it("doubts every export in flight when a warning cannot be attributed", () => {
    const callbacks: (() => void)[] = [];
    const memory = new InMemoryLogRecordExporter();
    const { outcomes, send } = setup({
      export: (records, done) => void callbacks.push(() => memory.export(records, done)),
      forceFlush: () => Promise.resolve(),
      shutdown: () => Promise.resolve(),
    });
    send("a");
    send("b");
    diag.warn("anything");
    for (const finish of callbacks) finish();
    send("c");
    callbacks.at(-1)?.();
    expect(outcomes.map(({ confirmed }) => confirmed)).toEqual([false, false, true]);
  });
});

it("doubts a partial success whose detail cannot be read", () => {
  const message = "Received Partial Success response:";
  expect([undefined, "null", "{", "1"].map((detail) => isDoubtful(message, detail))).toEqual([
    true,
    true,
    true,
    true,
  ]);
});

it("refuses records beyond the queue instead of losing them silently", async () => {
  const { provider, reserve } = createPipeline({
    url: `${collector.url}/v1/logs`,
    headers: {},
    serviceName: "mcp-test",
    onOutcome: () => {},
  });
  const logger = provider.getLogger("test");
  let accepted = 0;
  for (let i = 0; i < 5000; i += 1) {
    if (!reserve()) continue;
    accepted += 1;
    logger.emit({ eventName: "flood" });
  }
  await provider.forceFlush();
  expect(accepted).toBeLessThan(5000);
  expect(collector.count("flood")).toBe(accepted);
  expect(collector.bodies[0]).toContain("mcp-test");
  expect(reserve()).toBe(true);
  await provider.shutdown();
});
