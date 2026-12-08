"""External-data declaration and the S0 stage check (SPEC AC4; S0 criterion C7)."""

import copy

import yaml
from conftest import ROOT, require_path

from vnoise.checks import s0
from vnoise.io import fetch, paths

DECLARATION = ROOT / "compliance" / "DECLARATION.md"
SOURCES = ROOT / "compliance" / "sources.yaml"

STATEMENT = "The scored windows are used for inference only."
EXTERNAL = {
    "id": "vtuad-v1.3.2",
    "kind": "external",
    "name": "Example Acoustic Dataset",
    "authors": ["Ada Example", "Bo Sample"],
    "doi": "10.5281/zenodo.23037895",
    "url": "https://zenodo.org/records/23037895",
    "version": "1.3.2",
    "licence": "CC BY 4.0",
    "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    "upstream": "Ocean Networks Canada, Oceans 3.0",
    "upstream_url": "https://doi.org/10.17616/R3RW43",
    "files": ["metadata.csv", "CITATION.cff"],
    "access": "Open access, direct download.",
    "preprocessing": ["Clips are verified.", "Clips are converted to band power."],
    "used_for": "Mixed into backgrounds to build training windows.",
    "local_path": "data/raw/vtuad",
}
TEXT = """# Declaration
Example Acoustic Dataset by Ada Example, Bo Sample. DOI 10.5281/zenodo.23037895,
https://zenodo.org/records/23037895, version 1.3.2, licence CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Upstream: Ocean Networks Canada, Oceans 3.0
(https://doi.org/10.17616/R3RW43). Files: metadata.csv, CITATION.cff.
Access: Open access, direct download.
1. Clips are verified.
2. Clips are converted to
   band power.
Use: Mixed into backgrounds to build training windows.
The scored windows are used for inference only.
"""


def _sources(**changes) -> dict:
    external = copy.deepcopy(EXTERNAL)
    external.update(changes)
    return {"test_inputs_statement": STATEMENT, "sources": [external]}


def test_check_declaration_accepts_a_complete_text():
    assert s0.check_declaration(TEXT, _sources()) == []


def test_check_declaration_reports_missing_field():
    problems = s0.check_declaration(TEXT.replace("version 1.3.2", "the latest version"), _sources())
    assert len(problems) == 1 and "version" in problems[0] and "1.3.2" in problems[0]


def test_check_declaration_reports_each_missing_item_by_name():
    text = TEXT.replace("Bo Sample", "B. S.").replace("CITATION.cff", "the citation file")
    problems = s0.check_declaration(text, _sources())
    assert any("authors" in p and "Bo Sample" in p for p in problems)
    assert any("files" in p and "CITATION.cff" in p for p in problems)


def test_check_declaration_requires_the_inference_only_statement():
    problems = s0.check_declaration(TEXT.replace(STATEMENT, ""), _sources())
    assert any("test_inputs_statement" in p for p in problems)


def test_check_declaration_reports_an_undeclared_url_or_doi():
    extra = TEXT + "Also see https://hearmyship.fer.hr/ and DOI 10.57760/sciencedb.13099.\n"
    problems = s0.check_declaration(extra, _sources())
    assert any("hearmyship.fer.hr" in p for p in problems)
    assert any("10.57760/sciencedb.13099" in p for p in problems)


def test_check_declaration_rejects_an_unknown_external_source():
    problems = s0.check_declaration(TEXT, _sources(id="hearmyship"))
    assert any("hearmyship" in p and "not an allowed" in p for p in problems)


def test_check_declaration_rejects_files_outside_f40():
    text = TEXT.replace("CITATION.cff.", "CITATION.cff, vtuad_wav_tug.zip.")
    problems = s0.check_declaration(text, _sources(files=[*EXTERNAL["files"], "vtuad_wav_tug.zip"]))
    assert any("vtuad_wav_tug.zip" in p and "F-40" in p for p in problems)


def test_check_declaration_reports_an_empty_required_field():
    problems = s0.check_declaration(TEXT, _sources(access=""))
    assert any("access" in p and "empty" in p for p in problems)


def test_declaration_contains_every_field_of_every_external_source():
    sources = yaml.safe_load(SOURCES.read_text())
    assert s0.check_declaration(DECLARATION.read_text(), sources) == []


def test_only_f40_source_is_declared():
    sources = yaml.safe_load(SOURCES.read_text())
    external = [source for source in sources["sources"] if source["kind"] == "external"]
    assert [source["id"] for source in external] == ["vtuad-v1.3.2"]
    (vtuad,) = external
    assert set(vtuad["files"]) == set(fetch.VTUAD_FILES)
    assert vtuad["version"] == "1.3.2" and vtuad["licence"] == "CC BY 4.0"
    assert vtuad["doi"] == "10.5281/zenodo.23037895"
    assert vtuad["url"] == "https://zenodo.org/records/23037895"
    assert {source["local_path"] for source in sources["sources"]} == {
        "data/raw/zindi",
        "data/raw/vtuad",
    }


def test_declaration_is_in_english_and_ready_to_post():
    text = DECLARATION.read_text()
    assert text.isascii()  # no Thai text and no typographic characters that break a post
    assert "TODO" not in text and "TBD" not in text


def test_s0_check_passes_on_the_built_stores():
    require_path(paths.VTUAD_BANK / "bank_index.parquet")
    require_path(paths.SA_BG / "windows_index.parquet")
    result = s0.run()
    assert result.ok, "\n".join(result.lines)
