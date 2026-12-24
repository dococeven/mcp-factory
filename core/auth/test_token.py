import pytest

from core.auth.token import create_token_check
from core.testing.harness import TOKEN


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ([f"Bearer {TOKEN}"], None),
        ([f"bearer {TOKEN}"], None),
        ([], "missing"),
        ([""], "malformed"),
        (["Bearer"], "malformed"),
        ([f"Basic {TOKEN}"], "malformed"),
        ([TOKEN], "malformed"),
        ([f"Bearer {TOKEN}", f"Bearer {TOKEN}"], "malformed"),
        ([f"Bearer {TOKEN}x"], "invalid"),
        ([f"Bearer {TOKEN[:-1]}"], "invalid"),
        ([f"Bearer  {TOKEN}"], "invalid"),
        (["Bearer é"], "invalid"),
    ],
)
def test_checks_the_header(headers: list[str], expected: str | None) -> None:
    assert create_token_check(TOKEN)([header.encode() for header in headers]) == expected
