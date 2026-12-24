import { describe, expect, it } from "vitest";
import { z } from "zod";
import { connectorProblems, defineTool, type Connector, type Tool } from "./manifest.ts";

const build = (
  input: z.ZodObject,
  example: Record<string, unknown> = {},
  changes: Partial<Tool> = {},
): Tool => ({
  ...defineTool({
    name: "demo_read",
    title: "Read",
    description: "Reads.",
    readOnly: true,
    input,
    example,
    run: () => Promise.resolve(null),
  }),
  ...changes,
});
const strict = z.strictObject({});
const connector = (tools: Tool[], changes: Partial<Connector> = {}): Connector => ({
  name: "demo",
  version: "1",
  upstreamAccess: "none",
  upstreamHosts: [],
  config: [],
  tools,
  ...changes,
});

describe("connectorProblems", () => {
  it("accepts a valid connector", () => {
    const input = z.strictObject({ tags: z.array(z.strictObject({ type: z.string() })).optional() });
    const config = [{ name: "DEMO_API_KEY", secret: true }];
    expect(connectorProblems(connector([build(input)], { config }))).toEqual([]);
  });

  it("does not take a default value for a schema", () => {
    const kind = z.strictObject({ type: z.literal("object") }).default({ type: "object" });
    expect(connectorProblems(connector([build(z.strictObject({ kind }))]))).toEqual([]);
  });

  it.each<[string, Tool]>([
    ["demo_read:input_not_strict", build(z.strictObject({ default: z.object({}).optional() }))],
    ["demo_read:input_not_strict", build(z.object({}))],
    ["demo_read:input_not_strict", build(z.strictObject({ in: z.object({ a: z.string() }) }))],
    ["demo_read:input_not_strict", build(z.strictObject({ in: z.array(z.looseObject({})) }))],
    ["demo_read:example", build(z.strictObject({ a: z.string() }))],
    ["other_read:name", build(strict, {}, { name: "other_read" })],
    ["demo_Read:name", build(strict, {}, { name: "demo_Read" })],
    [`demo_${"x".repeat(60)}:name`, build(strict, {}, { name: `demo_${"x".repeat(60)}` })],
    ["demo_read:title", build(strict, {}, { title: " " })],
    ["demo_read:description", build(strict, {}, { description: "" })],
  ])("reports %s", (problem, tool) => {
    expect(connectorProblems(connector([tool]))).toEqual([problem]);
  });

  it("refuses a tool that is not declared read-only, even past the type checker", () => {
    const tool = build(strict);
    Object.assign(tool, { readOnly: false });
    expect(connectorProblems(connector([tool]))).toEqual(["demo_read:read_only"]);
  });

  it("reports problems of the connector itself", () => {
    const tool = build(strict);
    const config = [{ name: "AUTH_TOKEN", secret: true }];
    expect(connectorProblems(connector([], { name: "Demo" }))).toEqual(["connector_name", "no_tool"]);
    expect(connectorProblems(connector([tool, tool], { config }))).toEqual([
      "duplicate_tool",
      "config_key:AUTH_TOKEN",
    ]);
  });
});

it("describes invalid input briefly", () => {
  const prepared = build(z.strictObject({ n: z.number() }), { n: 1 }).prepare({ n: "x", extra: 1 });
  expect(prepared.ok ? "" : prepared.problem).toMatch(/^n: .+; input: .*extra/);
});
