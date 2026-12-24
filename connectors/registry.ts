import type { Connector } from "#core/server/manifest.ts";

/** One line per connector. The import is lazy: a process loads the code of one connector only. */
export const registry: Readonly<Record<string, () => Promise<{ connector: Connector }>>> = {
  dummy: () => import("./dummy/connector.ts"),
};
