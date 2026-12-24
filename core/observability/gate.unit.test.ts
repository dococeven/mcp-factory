import { expect, it } from "vitest";
import { Gate } from "./gate.ts";

const start = { confirmed: true, eventNames: ["other", "server_started"] };
const other = { confirmed: true, eventNames: ["export_heartbeat"] };

function setup() {
  let time = 0;
  const gate = new Gate(100, () => time);
  return { gate, at: (ms: number) => void (time = ms) };
}

it("stays closed until server_started itself is confirmed, whatever else succeeds", () => {
  const { gate } = setup();
  expect(gate.isOpen()).toBe(false);
  gate.record({ ...start, confirmed: false });
  gate.record(other);
  expect([gate.isOpen(), gate.startupConfirmed]).toEqual([false, false]);
  gate.record(start);
  expect([gate.isOpen(), gate.startupConfirmed]).toEqual([true, true]);
});

it("closes by itself at the end of the grace period and reopens on a confirmed export", () => {
  const { gate, at } = setup();
  gate.record(start);
  at(99);
  expect(gate.isOpen()).toBe(true);
  at(100);
  expect(gate.isOpen()).toBe(false);
  gate.record({ ...other, confirmed: false });
  expect(gate.isOpen()).toBe(false);
  gate.record(other);
  expect(gate.isOpen()).toBe(true);
});
