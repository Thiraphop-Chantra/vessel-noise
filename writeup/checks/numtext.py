"""Numbers in running text: rules shared by the PDF number check and the macro generator.

A *number* is a run of digits with an optional thousands separator, an optional decimal part
and an optional percent sign. Digits that belong to a name are not numbers (``c07``,
``v6-mix``, ``D-036``, ``M5``, ``61bb33c``, ``v1.3.2``). Dates and times are not numbers
either: they are compared verbatim. The rules follow ``writeup/code/check_numbers.py`` of
stage W1 with one difference: a hyphen between two numbers is read as a range
(``31.6-79.4 Hz``), so both ends count as numbers.

Matching is exact. A number is *in* a reference text when that text holds a number with the
same value and the same count of decimals; ``9.2%`` may also match the fraction ``0.092``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

MINUS = "−"
_HYPHENS = str.maketrans({"‐": "-", "‑": "-", "­": None})
WHEN = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?|\b\d{2}:\d{2}(?::\d{2})?Z?\b"
)
_NUMBER = re.compile(r"(?<![\w.,/])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(%?)(?![\w/]|[.,]\d)")
_CONTEXT = 28


@dataclass(frozen=True)
class Number:
    """One number of a text, as written."""

    text: str  # sign and percent sign included, for example "-0.0410" or "9.2%"
    value: Decimal
    decimals: int
    percent: bool
    context: str  # the characters around it, for messages
    start: int = -1  # offsets in the normalised text, when known
    end: int = -1


def normalise(text: str) -> str:
    """Compatibility form of a text: ligatures split, odd hyphens as ``-``, soft hyphens gone."""
    return unicodedata.normalize("NFKC", text).translate(_HYPHENS)


def _blank_whens(text: str) -> str:
    return WHEN.sub(lambda found: " " * len(found.group(0)), text)


def whens(text: str) -> list[str]:
    """Date and time strings of a text, in order."""
    return WHEN.findall(normalise(text))


def when_spans(text: str) -> list[tuple[int, int, str]]:
    """``(start, end, string)`` of every date or time in the normalised text."""
    return [(m.start(), m.end(), m.group(0)) for m in WHEN.finditer(normalise(text))]


def _sign(text: str, start: int) -> int:
    """-1 for a negative number, +1 for a positive one, 0 when the digits belong to a name."""
    before = text[start - 1] if start > 0 else ""
    if before == MINUS:
        return -1
    if before == "-":
        earlier = text[start - 2] if start > 1 else " "
        if earlier.isalpha():
            return 0  # D-036, F-42
        if earlier.isdigit() or earlier in ")]%":
            return 1  # a range such as 31.6-79.4
        return -1
    return 1


def numbers(text: str) -> list[Number]:
    """Numbers of a text, in order; dates, times and digits inside names are left out."""
    cleaned = _blank_whens(normalise(text))
    found_numbers = []
    for found in _NUMBER.finditer(cleaned):
        sign = _sign(cleaned, found.start())
        if sign == 0:
            continue
        whole, fraction, percent = found.group(1), found.group(2) or "", found.group(3)
        value = Decimal(whole.replace(",", "") + fraction) * sign
        low, high = max(found.start() - _CONTEXT, 0), found.end() + _CONTEXT
        found_numbers.append(
            Number(
                text=("-" if sign < 0 else "") + found.group(0),
                value=value,
                decimals=max(len(fraction) - 1, 0),
                percent=bool(percent),
                context=" ".join(cleaned[low:high].split()),
                start=found.start(),
                end=found.end(),
            )
        )
    return found_numbers


class Reference:
    """The numbers, dates and times of a reference text such as ``writeup/RESULTS.md``."""

    def __init__(self, text: str) -> None:
        self.text = normalise(text)
        self._keys = {(number.value, number.decimals) for number in numbers(text)}

    def __len__(self) -> int:
        return len(self._keys)

    def has(self, number: Number) -> bool:
        """True when the reference holds the same value with the same count of decimals."""
        if (number.value, number.decimals) in self._keys:
            return True
        if number.percent:
            return (number.value / 100, number.decimals + 2) in self._keys
        return False

    def has_when(self, when: str) -> bool:
        """True when the date or time string occurs verbatim."""
        return when in self.text
