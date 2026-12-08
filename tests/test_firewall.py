"""Test firewall scanner (SPEC AC2, S0 criterion C5).

This file is on the scanner's allow-list because it has to spell the forbidden
file name, Test.csv, and the reader's name, load_test, to test the scanner.
"""

from conftest import ROOT

from vnoise.checks import firewall


def _tree(root, files: dict[str, str]):
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def _violations(root):
    return [finding for finding in firewall.scan(root) if not finding.allowed]


def test_repo_has_no_violations():
    assert _violations(ROOT) == []


def test_repo_scan_sees_the_allowed_reader():
    allowed = {finding.path for finding in firewall.scan(ROOT) if finding.allowed}
    assert "src/vnoise/infer.py" in allowed


def test_scanner_flags_literal_in_other_code(tmp_path):
    root = _tree(
        tmp_path,
        {"src/evil.py": 'import pandas as pd\nframe = pd.read_csv("data/raw/zindi/Test.csv")\n'},
    )
    (finding,) = _violations(root)
    assert (finding.path, finding.rule, finding.line) == ("src/evil.py", "literal", 2)


def test_scanner_is_case_insensitive(tmp_path):
    root = _tree(tmp_path, {"a.py": 'X = "TEST.CSV"\n', "b.py": "y = 'zindi/test.csv'\n"})
    assert sorted(finding.path for finding in _violations(root)) == ["a.py", "b.py"]


def test_scanner_ignores_other_names(tmp_path):
    text = 'A = "manifest_test.csv"\nB = "latest.csv"\nC = "contest.csv"\nD = "my-test.csv"\n'
    root = _tree(tmp_path, {"names.py": text, "list.json": '{"key": "manifest_test.csv"}'})
    assert firewall.scan(root) == []


def test_scanner_flags_load_test_in_unlisted_module(tmp_path):
    root = _tree(
        tmp_path,
        {
            "src/vnoise/features.py": "from vnoise.infer import load_test\nids, x = load_test()\n",
            "src/vnoise/sneaky.py": 'import vnoise.infer as i\nf = getattr(i, "_TEST_FILE")\n',
        },
    )
    found = _violations(root)
    assert {(finding.path, finding.rule) for finding in found} == {
        ("src/vnoise/features.py", "reader"),
        ("src/vnoise/sneaky.py", "reader"),
    }
    assert sorted(f.line for f in found if f.path == "src/vnoise/features.py") == [1, 2]


def test_allowlisted_paths_pass(tmp_path):
    reader = '_TEST_FILE = "data/raw/zindi/Test.csv"\ndef load_test():\n    return _TEST_FILE\n'
    root = _tree(
        tmp_path,
        {
            "src/vnoise/infer.py": reader,
            "release/code/src/vnoise/infer.py": reader,  # a packaged copy keeps its suffix
            "src/vnoise/predict.py": "from vnoise.infer import load_test\n",
            "tests/test_infer.py": "from vnoise.infer import load_test\n",
            "compliance/sources.yaml": "files: [Test.csv]  # read by load_test only\n",
        },
    )
    assert len(firewall.scan(root)) > 0
    assert _violations(root) == []


def test_inference_module_may_call_the_reader_but_not_name_the_file(tmp_path):
    root = _tree(
        tmp_path,
        {"src/vnoise/predict.py": 'from vnoise.infer import load_test\nP = "Test.csv"\n'},
    )
    (finding,) = _violations(root)
    assert (finding.path, finding.rule, finding.line) == ("src/vnoise/predict.py", "literal", 2)


def test_scanner_skips_data_and_environment_directories(tmp_path):
    leak = 'open("Test.csv")\n'
    root = _tree(
        tmp_path,
        {
            "data/raw/x.py": leak,
            "scratch/y.py": leak,
            "artifacts/z.py": leak,
            ".venv/lib/site.py": leak,
            "src/vnoise/data/inner.py": leak,  # only the top-level data/ is skipped
        },
    )
    assert [finding.path for finding in _violations(root)] == ["src/vnoise/data/inner.py"]


def test_scanner_reads_notebooks_configs_and_scripts(tmp_path):
    root = _tree(
        tmp_path,
        {
            "analysis.ipynb": '{"cells": [{"source": ["pd.read_csv(\\"Test.csv\\")"]}]}',
            "configs/run.yaml": "input: data/raw/zindi/Test.csv\n",
            "run": "#!/bin/sh\ncat data/raw/zindi/Test.csv\n",
            "notes.md": "Prose may mention Test.csv; Markdown is not code.\n",
        },
    )
    assert sorted(finding.path for finding in _violations(root)) == [
        "analysis.ipynb",
        "configs/run.yaml",
        "run",
    ]


def test_firewall_check_passes_and_lists_allowed_files():
    result = firewall.run()
    assert result.ok, "\n".join(result.lines)
    text = "\n".join(result.lines)
    assert "ALLOWED" in text and "src/vnoise/infer.py" in text
    assert "VIOLATION" not in text
