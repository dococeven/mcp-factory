import { z } from "zod";
import { defineTool } from "#core/server/manifest.ts";

export const ping = defineTool({
  name: "dummy_ping",
  title: "Ping",
  description: "Answers pong. Checks that Claude reaches the server; reads nothing.",
  readOnly: true,
  input: z.strictObject({}),
  example: {},
  run: () => Promise.resolve({ pong: true }),
});
