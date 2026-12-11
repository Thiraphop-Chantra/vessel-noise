"""Tests of the generator of the paper's numbers and tables (``writeup/tex/make_macros.py``)."""

from __future__ import annotations

import make_macros as mm
import pytest

DOCUMENT = """# Title

Intro with a 15-minute window.

## 2. Controlled evidence

Text before. The median correlation is 0.978, and 0.854 of the windows are above.

| variant | tier | 1 − RMSE | 95% CI | bias |
|---|---|---|---|---|
| v6-mix | held-out weeks | 0.9141 | [0.9022, 0.9255] | 0.0016 |
| v6-mix | mean of both | 0.9062 | [0.8959, 0.9153] | -0.0086 |

Between the tables.

| bands | rise |
|---|---|
| 31.6-79.4 Hz | 0.0608 |

Sources: `writeup/results/controlled_metrics.csv`

## 10. Timeline

| event | time (UTC) | commit |
|---|---|---|
| `set_b_validation_frozen` | 2026-12-09T17:09:02Z | `61bb33c` |
"""


def test_parse_finds_sections_and_tables() -> None:
    sections = mm.parse(DOCUMENT)
    assert set(sections) == {"preamble", "2", "10"}
    assert len(sections["2"].tables) == 2
    table = sections["2"].tables[0]
    assert table.headers == ["variant", "tier", "1 − RMSE", "95% CI", "bias"]
    assert table.cell({"variant": "v6-mix", "tier": "mean of both"}, "1 − RMSE") == "0.9062"
    assert sections["10"].tables[0].rows[0][2] == "`61bb33c`"


def test_cell_needs_exactly_one_row_and_a_known_column() -> None:
    table = mm.parse(DOCUMENT)["2"].tables[0]
    with pytest.raises(mm.SpecError, match="2 rows"):
        table.cell({"variant": "v6-mix"}, "bias")
    with pytest.raises(mm.SpecError, match="no row"):
        table.cell({"variant": "v9"}, "bias")
    with pytest.raises(mm.SpecError, match="column"):
        table.cell({"tier": "mean of both"}, "RMSE")


def test_sources_resolve_cells_and_prose() -> None:
    sections = mm.parse(DOCUMENT)
    cell = mm.T("2", 0, "95% CI", variant="v6-mix", tier="mean of both")
    assert cell.resolve(sections) == "[0.8959, 0.9153]"
    assert (
        mm.T("2", 0, "95% CI", part=1, variant="v6-mix", tier="mean of both").resolve(sections)
        == "0.9153"
    )
    assert mm.X("2", r"median correlation is ([\d.]+)").resolve(sections) == "0.978"
    assert mm.X("preamble", r"a (\d+)-minute window").resolve(sections) == "15"
    with pytest.raises(mm.SpecError, match="not found"):
        mm.X("2", r"no such sentence ([\d.]+)").resolve(sections)


def test_tex_escapes_and_typesets_signs() -> None:
    assert mm.tex("-0.0086") == r"\textminus{}0.0086"
    assert mm.tex("[0.8959, 0.9153]") == "[0.8959, 0.9153]"
    assert mm.tex("31.6-79.4 Hz") == "31.6--79.4 Hz"
    assert mm.tex("1 − RMSE") == r"1\,\textminus\,RMSE"
    assert mm.tex("public 1 - RMSE of 95% & more") == r"public 1\,\textminus\,RMSE of 95\% \& more"
    assert mm.tex("2026-12-09T17:09:02Z") == r"\mbox{2026-12-09T17:09:02Z}"
    assert mm.tex("`61bb33c`") == r"\texttt{61bb33c}"
    assert mm.tex("`first_public_score`") == r"\texttt{first\_public\_score}"
    assert mm.tex("held-out weeks of v6-mix") == "held-out weeks of v6-mix"
    assert mm.tex("15 × 25 cells, share ≥ 0.1") == r"15\,$\times$\,25 cells, share $\geq$ 0.1"


def test_tex_refuses_characters_it_cannot_typeset() -> None:
    with pytest.raises(mm.SpecError, match="character"):
        mm.tex("naïve ☃")


def test_verify_stops_a_value_that_is_not_in_the_results_document() -> None:
    mm.verify({"a": "0.9062", "b": "[0.8959, 0.9153]", "c": "2026-12-09T17:09:02Z"}, DOCUMENT)
    with pytest.raises(mm.SpecError, match="0.906"):
        mm.verify({"a": "0.906"}, DOCUMENT)
    with pytest.raises(mm.SpecError, match="2026-12-10"):
        mm.verify({"a": "2026-12-10"}, DOCUMENT)


def test_numbers_file_defines_every_key() -> None:
    text = mm.numbers_file({"ctl.omr": "0.9062", "ctl.bias": "-0.0086"}, "abc123")
    assert r"\definenum{ctl.bias}{\textminus{}0.0086}" in text
    assert r"\definenum{ctl.omr}{0.9062}" in text
    assert "abc123" in text


def test_lint_finds_numbers_typed_by_hand() -> None:
    source = r"""
\documentclass[10pt,a4paper]{article}
\usepackage[hmargin=32.5mm,vmargin=30mm]{geometry}
\begin{document}
The model reaches \num{ctl.omr} on v6-mix (candidate c07). % a comment with 123
A typed value 0.5 and a typed count of 42,097 windows appear here.
\includegraphics[width=0.9\linewidth]{figures/fig_controlled.pdf}
\vspace{2pt}\begin{tabular}{@{}p{30mm}l@{}} a & b \end{tabular}
See Figure~\ref{fig:one} and Table~\ref{tab:two} \citep{kunsch1989}.
Data: VTUAD v1.3.2 under CC BY 4.0.
\end{document}
"""
    found = mm.lint(source, allowed={"4.0"})
    assert [item.text for item in found] == ["0.5", "42,097"]
    assert mm.lint(source, allowed={"4.0", "0.5", "42,097"}) == []


def test_used_keys_lists_the_keys_of_a_source() -> None:
    assert mm.used_keys(r"a \num{x.y} b \num{z-1} c % \num{commented}") == ["x.y", "z-1"]


def test_pct_writes_a_fraction_as_a_percentage() -> None:
    sections = mm.parse(
        "## 3. Real\n\n| a | fraction |\n|---|---|\n| x | 0.092 |\n| y | 0.0160 |\n"
    )
    assert mm.Pct(mm.T("3", 0, "fraction", a="x")).resolve(sections) == "9.2%"
    assert mm.Pct(mm.T("3", 0, "fraction", a="y")).resolve(sections) == "1.60%"
    mm.verify({"k": "9.2%"}, "| x | 0.092 |")
    with pytest.raises(mm.SpecError):
        mm.Pct(mm.X("3", r"\| (x) \|")).resolve(sections)
