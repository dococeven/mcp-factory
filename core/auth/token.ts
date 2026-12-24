import { createHash, timingSafeEqual } from "node:crypto";

export type AuthResult = "ok" | "missing" | "malformed" | "invalid";

/** Hashing gives both sides the same length, which `timingSafeEqual` needs. */
const digest = (value: string) => createHash("sha256").update(value).digest();

/** Checks an `Authorization: Bearer <token>` header in constant time (ADR-0004). */
export function createTokenCheck(token: string): (header: string | undefined) => AuthResult {
  const expected = digest(token);
  return (header) => {
    if (header === undefined) return "missing";
    const presented = /^Bearer +([\x21-\x7e]+)$/i.exec(header)?.[1];
    if (presented === undefined) return "malformed";
    return timingSafeEqual(digest(presented), expected) ? "ok" : "invalid";
  };
}
