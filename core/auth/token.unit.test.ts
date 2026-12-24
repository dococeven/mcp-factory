import { expect, it } from "vitest";
import { createTokenCheck } from "./token.ts";

const TOKEN = "a".repeat(40);

it.each([
  ["ok", `Bearer ${TOKEN}`],
  ["ok", `bearer ${TOKEN}`],
  ["missing", undefined],
  ["malformed", ""],
  ["malformed", TOKEN],
  ["malformed", `Basic ${TOKEN}`],
  ["malformed", `Bearer ${TOKEN} extra`],
  ["invalid", `Bearer ${TOKEN}a`],
  ["invalid", `Bearer ${TOKEN.slice(1)}`],
])("answers %s to %j", (expected, header) => {
  expect(createTokenCheck(TOKEN)(header)).toBe(expected);
});
