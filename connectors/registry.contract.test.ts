import { expect, it } from "vitest";
import { describeConnectorContract } from "#core/testing/contract.ts";
import { registry } from "./registry.ts";

const loaded = await Promise.all(
  Object.entries(registry).map(async ([name, load]) => ({ name, connector: (await load()).connector })),
);

it.each(loaded)("registers $name under its own name", ({ name, connector }) => {
  expect(connector.name).toBe(name);
});

for (const { connector } of loaded) describeConnectorContract(connector);
