"""Tests of the rules that read numbers out of running text (``numtext``)."""

from __future__ import annotations

from decimal import Decimal

import numtext
import pytest


def texts(text: str) -> list[str]:
    return [number.text for number in numtext.numbers(text)]


def test_numbers_keep_value_decimals_and_percent() -> None:
    found = numtext.numbers("0.9062 [0.8959, 0.9153] on 42,097 windows, 9.2% and 15 × 25")
    assert [n.text for n in found] == ["0.9062", "0.8959", "0.9153", "42,097", "9.2%", "15", "25"]
    assert found[0].value == Decimal("0.9062") and found[0].decimals == 4
    assert found[3].value == Decimal("42097") and found[3].decimals == 0
    assert found[4].percent and found[4].decimals == 1


@pytest.mark.parametrize(
    "text",
    [
        "c07-ens-nnrel-gbdt-v6mix and v8-mix-relchan",
        "decision D-036, facts F-33 to F-38, stage S2.4, plan change PC1",
        "a MacBook Air M5 prints A4 pages",
        "commits 61bb33c, 985cc31, 04525fe, 147bfa9, a1b0b30 and 1a405c4",
        "VTUAD v1.3.2",
        "log10 of the level",
    ],
)
def test_digits_inside_names_are_not_numbers(text: str) -> None:
    assert texts(text) == []


def test_minus_signs() -> None:
    assert [n.value for n in numtext.numbers("bias −0.0410 and (-0.0177)")] == [
        Decimal("-0.0410"),
        Decimal("-0.0177"),
    ]
    # A hyphen or a dash between two numbers is a range, not a sign.
    assert [n.value for n in numtext.numbers("bands 31.6-79.4 Hz and 1.0–2.5 kHz")] == [
        Decimal("31.6"),
        Decimal("79.4"),
        Decimal("1.0"),
        Decimal("2.5"),
    ]
    # A hyphen after a letter makes the digits part of a name.
    assert texts("entries D-101 to D-104") == []


def test_one_minus_rmse_is_the_number_one() -> None:
    assert texts("a 1 − RMSE of 0.9062 and a 1−RMSE of 0.8906") == ["1", "0.9062", "1", "0.8906"]


def test_dates_and_times_are_not_numbers() -> None:
    text = (
        "frozen at 2026-12-09T17:09:02Z, uploaded 2026-12-08 15:39, logged 08:56 UTC on 2026-12-11"
    )
    assert texts(text) == []
    assert numtext.whens(text) == [
        "2026-12-09T17:09:02Z",
        "2026-12-08 15:39",
        "08:56",
        "2026-12-11",
    ]


def test_reference_needs_the_same_value_and_decimals() -> None:
    reference = numtext.Reference("score 0.9062 [0.8959, 0.9153] on 42,097 windows; bias -0.0410")
    ok = numtext.numbers("0.9062 0.8959 42,097 42097 −0.0410")
    assert all(reference.has(number) for number in ok)
    bad = numtext.numbers("0.906 0.91 0.90620 0.0410 42,098")
    assert not any(reference.has(number) for number in bad)


def test_reference_percent_matches_the_fraction_of_the_same_value() -> None:
    reference = numtext.Reference("fraction 0.092, with a 95% CI and 20% of the blocks")
    assert all(reference.has(number) for number in numtext.numbers("9.2% 95% 95 20%"))
    assert not any(reference.has(number) for number in numtext.numbers("9.2 9.20% 9% 0.92"))


def test_reference_range_ends_count_as_numbers() -> None:
    reference = numtext.Reference("| bands 31.6-79.4 Hz | 0.0608 |\n| bands 100-251 Hz | 0.0212 |")
    assert all(reference.has(number) for number in numtext.numbers("31.6–79.4 Hz, 100–251 Hz"))


def test_reference_dates_must_be_verbatim() -> None:
    reference = numtext.Reference("| frozen | 2026-12-09T17:09:02Z | upload 2026-12-10 11:05 |")
    assert reference.has_when("2026-12-09T17:09:02Z")
    assert reference.has_when("2026-12-10 11:05")
    assert reference.has_when("2026-12-10")  # a date inside a longer time stamp
    assert not reference.has_when("2026-12-09T17:09:03Z")
    assert not reference.has_when("11:06")


def test_normalise_unifies_ligatures_and_hyphens() -> None:
    assert numtext.normalise("conﬁrmed non‑breaking so­ft") == "confirmed non-breaking soft"
