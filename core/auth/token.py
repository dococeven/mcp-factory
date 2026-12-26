"""Bearer token check (ADR-0004)."""

import hashlib
import hmac
from collections.abc import Callable, Sequence
from typing import Literal

type Refusal = Literal["missing", "malformed", "invalid"]


def create_token_check(expected: str) -> Callable[[Sequence[bytes]], Refusal | None]:
    """Returns a check of the Authorization headers of a request: None when they are valid."""
    # Digests have one length, so the comparison says nothing about the length of the token.
    expected_digest = hashlib.sha256(expected.encode()).digest()

    def check(headers: Sequence[bytes]) -> Refusal | None:
        if not headers:
            return "missing"
        scheme, _, token = headers[0].partition(b" ")
        if len(headers) > 1 or scheme.lower() != b"bearer" or not token:
            return "malformed"
        given_digest = hashlib.sha256(token).digest()
        return None if hmac.compare_digest(given_digest, expected_digest) else "invalid"

    return check
