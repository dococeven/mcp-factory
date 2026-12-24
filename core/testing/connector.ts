import { z } from "zod";
import { defineTool, type Connector } from "../server/manifest.ts";

/** Smallest connector for the tests of the core, which cannot import a real one. */
export const connector: Connector = {
  name: "test",
  version: "1.0.0",
  upstreamAccess: "none",
  upstreamHosts: [],
  config: [],
  tools: [
    defineTool({
      name: "test_echo",
      title: "Echo",
      description: "Returns its input.",
      readOnly: true,
      input: z.strictObject({ text: z.string() }),
      example: { text: "hello" },
      run: ({ text }) => Promise.resolve({ text }),
    }),
  ],
};
