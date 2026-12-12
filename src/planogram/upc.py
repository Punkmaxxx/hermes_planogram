"""GTIN/UPC normalisation and check digits.

Catalogue UPCs are stored as 11 digits with the check digit missing, and the
recovery report carries a GTIN-14 case indicator on some rows and wrong check
digits on others. Everything funnels through parse() so a stored value is
always 12-digit UPC-A or 13-digit EAN-13 that passes its own check digit.
"""

from __future__ import annotations

from dataclasses import dataclass

UPC_LEN = 12
EAN_LEN = 13
EAN8_LEN = 8
GTIN14_LEN = 14

DIGITS = frozenset("0123456789")


@dataclass(frozen=True, slots=True)
class Parsed:
    """A normalised GTIN plus what had to be done to get it."""

    value: str
    valid: bool
    corrected: bool
    indicator: bool


def _digits(raw: str) -> str:
    return "".join(ch for ch in raw if ch in DIGITS)


def gtin_check(body: str) -> str:
    """Check digit for a body given without one. Weights run 3,1 from the right."""
    if not body or not set(body) <= DIGITS:
        raise ValueError(f"body must be non-empty digits, got {body!r}")
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return str((10 - total % 10) % 10)


def with_check(body: str) -> str:
    return body + gtin_check(body)


def parse(raw: str) -> Parsed | None:
    """Normalise to UPC-A or EAN-13, or None when unusable.

    A 12-digit value is read as UPC-A even though it could be an EAN-13 body;
    a leading zero on 13 digits is stripped first so the common case never
    hits that ambiguity.
    """
    s = _digits(raw)
    if not s:
        return None

    indicator = False
    ok14 = None
    if len(s) == GTIN14_LEN:
        if s[0] not in "012345678":
            return None
        # Verified before the indicator is stripped: the 14-digit check covers
        # the indicator, so it is not the same digit as the unit's own check.
        ok14 = gtin_check(s[:-1]) == s[-1]
        indicator = True
        s = s[1:]
    if len(s) == EAN_LEN and s[0] == "0":
        s = s[1:]

    if len(s) in (UPC_LEN, EAN_LEN, EAN8_LEN):
        want = gtin_check(s[:-1])
        value = s[:-1] + want
        if ok14 is not None:
            return Parsed(value, ok14, not ok14, indicator)
        return Parsed(value, want == s[-1], want != s[-1], indicator)
    if len(s) in (UPC_LEN - 1, EAN_LEN - 1):
        return Parsed(with_check(s), False, False, indicator)
    return None


def is_valid(raw: str) -> bool:
    """True when the value carries its own correct check digit."""
    parsed = parse(raw)
    return parsed is not None and parsed.valid
