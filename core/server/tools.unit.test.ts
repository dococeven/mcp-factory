import { expect, it } from "vitest";
import { z } from "zod";
import type { Fields } from "../observability/events.ts";
import { Gate } from "../observability/gate.ts";
import { defineTool, ToolError, type Json, type ToolContext } from "./manifest.ts";
import { callTool } from "./tools.ts";

async function call(
  run: (input: { n: number }, context: ToolContext) => Promise<Json>,
  raw: unknown = { n: 1 },
) {
  const tool = defineTool({
    name: "demo_read",
    title: "Read",
    description: "Reads.",
    readOnly: true,
    input: z.strictObject({ n: z.number() }),
    example: { n: 1 },
    run,
  });
  let time = 0;
  const now = () => (time += 5);
  const gate = new Gate(1000, () => 0);
  gate.record({ confirmed: true, eventNames: ["server_started"] });
  const events: [string, Fields][] = [];
  const result = await callTool(
    {
      connector: {
        name: "demo",
        version: "1",
        upstreamAccess: "none",
        upstreamHosts: [],
        config: [],
        tools: [],
      },
      config: { DEMO_USER: "42" },
      gate,
      logEvent: (name, fields = {}) => void events.push([name, fields]),
      now,
    },
    tool,
    raw,
    new AbortController().signal,
  );
  const [content] = result.content;
  const body: unknown = JSON.parse(content?.type === "text" ? content.text : "null");
  return { isError: result.isError ?? false, body, events };
}

it("passes parsed input and the connector's configuration, and returns compact JSON", async () => {
  const { isError, body, events } = await call(({ n }, { config }) => Promise.resolve({ n, config }));
  expect([isError, body]).toEqual([false, { n: 1, config: { DEMO_USER: "42" } }]);
  const request_id = events[0]?.[1]["request_id"];
  expect(request_id).toMatch(/^[0-9a-f-]{36}$/);
  expect(events).toEqual([
    ["tool_called", { tool: "demo_read", request_id }],
    ["tool_completed", { tool: "demo_read", request_id, duration_ms: 5, outcome: "ok" }],
  ]);
});

it("shows the message of a ToolError and logs only its code", async () => {
  const { isError, body, events } = await call(() =>
    Promise.reject(new ToolError("not_found", "No such item.")),
  );
  expect([isError, body]).toEqual([true, { error: { code: "not_found", message: "No such item." } }]);
  expect(events[1]?.[1]).toMatchObject({ outcome: "error", code: "not_found" });
  expect(JSON.stringify(events)).not.toContain("No such item");
});

it.each([
  ["TypeError", new TypeError("private detail")],
  ["unknown", "private detail"],
  ["unknown", Object.assign(new Error("private detail"), { name: "private detail" })],
])("hides an unexpected failure (%s)", async (error_type, thrown) => {
  const { body, events } = await call(() => {
    throw thrown;
  });
  expect(body).toEqual({ error: { code: "internal", message: "The tool failed unexpectedly." } });
  expect(events[1]?.[1]).toMatchObject({ outcome: "error", code: "internal", error_type });
  expect(JSON.stringify([body, events])).not.toContain("private detail");
});
