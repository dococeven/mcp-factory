import type { ExportOutcome } from "./exporter.ts";

export const STARTUP_EVENT = "server_started";

/** Milliseconds of a monotonic clock. */
export type Clock = () => number;

/**
 * Decides whether tools may run (ADR-0013, invariants 1 and 2). Open only when the batch holding
 * `server_started` was confirmed, and when some export was confirmed within the grace period.
 * It closes by itself: no event has to arrive for that.
 */
export class Gate {
  readonly #graceMs: number;
  readonly #now: Clock;
  #startupConfirmed = false;
  #lastConfirmedAt: number | undefined;

  constructor(graceMs: number, now: Clock) {
    this.#graceMs = graceMs;
    this.#now = now;
  }

  get startupConfirmed(): boolean {
    return this.#startupConfirmed;
  }

  record(outcome: ExportOutcome): void {
    if (!outcome.confirmed) return;
    this.#lastConfirmedAt = this.#now();
    if (outcome.eventNames.includes(STARTUP_EVENT)) this.#startupConfirmed = true;
  }

  /** Time since the last confirmed export. */
  silentForMs(): number {
    return this.#lastConfirmedAt === undefined ? Infinity : this.#now() - this.#lastConfirmedAt;
  }

  isOpen(): boolean {
    return this.#startupConfirmed && this.silentForMs() < this.#graceMs;
  }
}
