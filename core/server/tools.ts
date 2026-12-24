import { randomUUID } from "node:crypto";
import { McpServer, type CallToolResult, type StandardSchemaWithJSON } from "@modelcontextprotocol/server";
import type { LogEvent } from "../observability/events.ts";
import type { Clock, Gate } from "../observability/gate.ts";
import { ToolError, type Connector, type Json, type Tool } from "./manifest.ts";

export interface ToolRuntime {
  readonly connector: Connector;
  readonly config: Readonly<Record<string, string>>;
  readonly gate: Gate;
  readonly logEvent: LogEvent;
  readonly now: Clock;
}

const text = (value: Json): CallToolResult => ({ content: [{ type: "text", text: JSON.stringify(value) }] });

const failure = (code: string, message: string): CallToolResult => ({
  ...text({ error: { code, message } }),
  isError: true,
});

/**
 * Publishes the schema of the tool but accepts any value. Left to the SDK, a refused input would
 * never reach the wrapper, and the call would leave no event (ADR-0008, invariant 2).
 */
function publishOnly(tool: Tool): StandardSchemaWithJSON {
  const standard = tool.input["~standard"];
  return {
    "~standard": {
      version: standard.version,
      vendor: standard.vendor,
      jsonSchema: standard.jsonSchema,
      validate: (value) => ({ value }),
    },
  };
}

/** Class names are safe to log; messages are not. */
const errorName = (error: unknown) =>
  error instanceof Error && /^[A-Za-z]{1,40}$/.test(error.name) ? error.name : "unknown";

export async function callTool(
  runtime: ToolRuntime,
  tool: Tool,
  raw: unknown,
  signal: AbortSignal,
): Promise<CallToolResult> {
  const { gate, logEvent, now } = runtime;
  const call = { tool: tool.name, request_id: randomUUID() };
  const startedAt = now();
  const complete = (result: CallToolResult, fields: Record<string, string>) => {
    logEvent("tool_completed", { ...call, duration_ms: Math.round(now() - startedAt), ...fields });
    return result;
  };
  const refuse = (code: string, message: string, extra: Record<string, string> = {}) =>
    complete(failure(code, message), { outcome: "error", code, ...extra });

  logEvent("tool_called", call);
  try {
    const prepared = tool.prepare(raw);
    if (!prepared.ok) return refuse("invalid_input", prepared.problem);
    // Checked again here, with nothing asynchronous before the connector's code: the gate may have
    // closed since the request was admitted (ADR-0013, invariant 2).
    if (!gate.isOpen()) {
      return refuse("observability_unavailable", "The observability export is failing. Try again later.");
    }
    const result = await prepared.run({ config: runtime.config, signal });
    return complete(text(result), { outcome: "ok" });
  } catch (error) {
    if (error instanceof ToolError) return refuse(error.code, error.message);
    return refuse("internal", "The tool failed unexpectedly.", { error_type: errorName(error) });
  }
}

/** One MCP server per request: nothing is kept between two requests. */
export function createMcpServer(runtime: ToolRuntime): McpServer {
  const { connector } = runtime;
  const server = new McpServer({ name: `mcp-${connector.name}`, version: connector.version });
  for (const tool of connector.tools) {
    server.registerTool(
      tool.name,
      {
        title: tool.title,
        description: tool.description,
        inputSchema: publishOnly(tool),
        annotations: { title: tool.title, readOnlyHint: true, destructiveHint: false },
      },
      (raw, context) => callTool(runtime, tool, raw, context.mcpReq.signal),
    );
  }
  return server;
}
