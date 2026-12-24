import type { Connector } from "#core/server/manifest.ts";
import { ping } from "./src/tools/ping.ts";

/** Reference connector without a vendor: tells a fault of the core from a fault of a connector. */
export const connector: Connector = {
  name: "dummy",
  version: "0.1.0",
  upstreamAccess: "none",
  upstreamHosts: [],
  config: [],
  tools: [ping],
};
