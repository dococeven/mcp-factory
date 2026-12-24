import { expect, it } from "vitest";
import { ping } from "../src/tools/ping.ts";

it("answers pong", async () => {
  const prepared = ping.prepare({});
  expect(prepared.ok && (await prepared.run({ config: {}, signal: new AbortController().signal }))).toEqual({
    pong: true,
  });
});
