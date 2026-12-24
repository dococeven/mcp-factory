import { z } from "zod";
import type { ConfigKey } from "../config/load.ts";

export type Json = string | number | boolean | null | readonly Json[] | { readonly [key: string]: Json };

export interface ToolContext {
  /** Values of the keys the connector declared. */
  readonly config: Readonly<Record<string, string>>;
  readonly signal: AbortSignal;
}

type Run = (context: ToolContext) => Promise<Json>;

export interface ToolDefinition<Input extends z.ZodObject> {
  readonly name: string;
  readonly title: string;
  readonly description: string;
  /** Every tool is read-only until a write lot is asked for (ADR-0005). */
  readonly readOnly: true;
  /** Built with `z.strictObject`, also when the tool takes no input. */
  readonly input: Input;
  /** A valid input, used by the contract tests. */
  readonly example: z.input<Input>;
  readonly run: (input: z.output<Input>, context: ToolContext) => Promise<Json>;
}

/** A tool whose input type is sealed inside `prepare`, so that tools of any input fit one list. */
export interface Tool {
  readonly name: string;
  readonly title: string;
  readonly description: string;
  readonly readOnly: true;
  readonly input: z.ZodObject;
  readonly example: Readonly<Record<string, unknown>>;
  readonly prepare: (raw: unknown) => { ok: true; run: Run } | { ok: false; problem: string };
}

/** Which fields are wrong and why, short enough for a tool result. */
const describe = (error: z.ZodError) =>
  error.issues
    .map((issue) => `${issue.path.join(".") || "input"}: ${issue.message}`)
    .join("; ")
    .slice(0, 500);

export function defineTool<Input extends z.ZodObject>(definition: ToolDefinition<Input>): Tool {
  const { name, title, description, readOnly, input, example, run } = definition;
  return {
    name,
    title,
    description,
    readOnly,
    input,
    example,
    prepare: (raw) => {
      const parsed = input.safeParse(raw);
      if (!parsed.success) return { ok: false, problem: describe(parsed.error) };
      return { ok: true, run: (context) => run(parsed.data, context) };
    },
  };
}

/** An expected failure. The message reaches the client: only a fixed sentence written in this
 * repository, never an upstream error, an exception message, user input or a configuration value. */
export class ToolError extends Error {
  readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.name = "ToolError";
    this.code = code;
  }
}

export interface Connector {
  readonly name: string;
  readonly version: string;
  /** What the upstream credential allows (ADR-0005, invariant 4). */
  readonly upstreamAccess: "none" | "read_only" | "read_write";
  readonly upstreamHosts: readonly string[];
  readonly config: readonly ConfigKey[];
  readonly tools: readonly Tool[];
}

/** Keywords holding named schemas: the names are free, so `default` there is a field, not data. */
const SCHEMA_MAPS = new Set(["properties", "patternProperties", "$defs", "definitions"]);
/** Keywords holding data, which may look like a schema without being one. */
const DATA = new Set(["default", "examples", "const", "enum"]);

/** Whether every object of a JSON Schema refuses unknown fields. Unknown keywords are searched. */
function isStrict(node: unknown): boolean {
  if (typeof node !== "object" || node === null) return true;
  if ("type" in node && node.type === "object") {
    if (!("additionalProperties" in node) || node.additionalProperties !== false) return false;
  }
  return Object.entries<unknown>({ ...node }).every(([keyword, value]) => {
    if (DATA.has(keyword)) return true;
    if (!SCHEMA_MAPS.has(keyword)) return isStrict(value);
    return typeof value !== "object" || Object.values<unknown>({ ...value }).every(isStrict);
  });
}

function toolProblems(connector: string, tool: Tool): string[] {
  const problems: string[] = [];
  if (!tool.name.startsWith(`${connector}_`) || !/^[a-z0-9_]{1,64}$/.test(tool.name)) problems.push("name");
  if (tool.title.trim() === "") problems.push("title");
  if (tool.description.trim() === "") problems.push("description");
  if (!tool.readOnly) problems.push("read_only");
  // `io: "input"` matters: the default view shows a lenient object as strict.
  if (!isStrict(z.toJSONSchema(tool.input, { io: "input" }))) problems.push("input_not_strict");
  else if (!tool.prepare(tool.example).ok) problems.push("example");
  return problems.map((problem) => `${tool.name}:${problem}`);
}

/** Checks made at load; any problem stops the process. */
export function connectorProblems(connector: Connector): string[] {
  const problems: string[] = [];
  if (!/^[a-z][a-z0-9]{0,30}$/.test(connector.name)) problems.push("connector_name");
  if (connector.tools.length === 0) problems.push("no_tool");
  if (new Set(connector.tools.map((tool) => tool.name)).size !== connector.tools.length) {
    problems.push("duplicate_tool");
  }
  // The prefix keeps a connector away from the keys of the core.
  const prefix = `${connector.name.toUpperCase()}_`;
  for (const { name } of connector.config) {
    if (!name.startsWith(prefix) || !/^[A-Z0-9_]+$/.test(name)) problems.push(`config_key:${name}`);
  }
  return [...problems, ...connector.tools.flatMap((tool) => toolProblems(connector.name, tool))];
}
