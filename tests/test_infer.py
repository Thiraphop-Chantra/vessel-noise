"""The single reader of the scored windows (SPEC AC2). Synthetic files only, plus one
schema-only check of the competition file that never loads a feature value."""

import numpy as np
import pandas as pd
import pytest
from conftest import require_path

from vnoise import infer
from vnoise.io import paths
from vnoise.reference import BAND_LABELS


def _header(labels=BAND_LABELS) -> list[str]:
    return ["ID"] + [f"m{minute:02d}_TOL_{label}" for minute in range(1, 16) for label in labels]


def _write(path, header, rows) -> None:
    lines = [",".join(header)] + [",".join(str(cell) for cell in row) for row in rows]
    path.write_text("\n".join(lines) + "\n")


def _rows(n: int) -> list[list]:
    return [[f"id{r:03d}"] + [r * 1000 + c + 0.5 for c in range(375)] for r in range(n)]


def test_load_test_synthetic_roundtrip(tmp_path):
    rows = _rows(4)
    rows[1][1 + 0] = ""  # minute 1, first band
    rows[2][1 + 14 * 25 + 24] = ""  # minute 15, last band
    source = tmp_path / "windows.csv"
    _write(source, _header(), rows)

    ids, x = infer.load_test(source)
    assert ids.tolist() == ["id000", "id001", "id002", "id003"]
    assert x.shape == (4, 15, 25) and x.dtype == np.float32
    assert np.isnan(x[1, 0, 0]) and np.isnan(x[2, 14, 24])
    assert int(np.isnan(x).sum()) == 2
    assert x[0, 0, 0] == 0.5 and x[0, 0, 24] == 24.5  # bands run along the last axis
    assert x[0, 1, 0] == 25.5 and x[3, 14, 24] == 3374.5  # minutes along the middle axis


def test_load_test_accepts_another_spelling_of_the_same_centre(tmp_path):
    labels = ["100.0" if label == "100" else label for label in BAND_LABELS]
    source = tmp_path / "windows.csv"
    _write(source, _header(labels), _rows(2))
    ids, x = infer.load_test(source)
    assert x.shape == (2, 15, 25)


def _drop_last(header):
    return header[:-1]


def _swap_two(header):
    header[1], header[2] = header[2], header[1]
    return header


def _rename_id(header):
    header[0] = "id"
    return header


def _wrong_minute(header):
    header[1 + 25] = "m03_TOL_31.6"  # should be minute 02
    return header


def _wrong_band(header):
    header[1] = "m01_TOL_32.5"  # 2.8 % away from the 31.6 Hz centre
    return header


def _not_a_feature(header):
    header[5] = "station"
    return header


@pytest.mark.parametrize(
    "damage", [_drop_last, _swap_two, _rename_id, _wrong_minute, _wrong_band, _not_a_feature]
)
def test_load_test_rejects_bad_header(tmp_path, damage):
    header = damage(_header())
    source = tmp_path / "windows.csv"
    _write(source, header, [row[: len(header)] for row in _rows(2)])
    with pytest.raises(ValueError):
        infer.load_test(source)
    with pytest.raises(ValueError):
        infer.load_test(source, values=False)  # the header is checked before any row is read


def test_load_test_rejects_duplicate_ids(tmp_path):
    rows = _rows(3)
    rows[2][0] = rows[0][0]
    source = tmp_path / "windows.csv"
    _write(source, _header(), rows)
    with pytest.raises(ValueError, match="duplicate"):
        infer.load_test(source)


def test_load_test_rejects_missing_id(tmp_path):
    rows = _rows(3)
    rows[1][0] = ""
    source = tmp_path / "windows.csv"
    _write(source, _header(), rows)
    with pytest.raises(ValueError, match="missing"):
        infer.load_test(source)


def test_load_test_checks_expected_ids(tmp_path):
    source = tmp_path / "windows.csv"
    _write(source, _header(), _rows(3))
    ids, _ = infer.load_test(source, expected_ids=["id002", "id000", "id001"])  # order is free
    assert ids.tolist() == ["id000", "id001", "id002"]
    with pytest.raises(ValueError, match="IDs"):
        infer.load_test(source, expected_ids=["id000", "id001", "other"])
    with pytest.raises(ValueError, match="IDs"):
        infer.load_test(source, expected_ids=["id000", "id001"])


def test_load_test_values_false_reads_ids_only(tmp_path):
    rows = _rows(3)
    rows[1][7] = "not-a-number"
    source = tmp_path / "windows.csv"
    _write(source, _header(), rows)
    ids, x = infer.load_test(source, values=False)
    assert x is None and ids.tolist() == ["id000", "id001", "id002"]
    with pytest.raises(ValueError):
        infer.load_test(source)  # loading values does parse the bad cell


def test_competition_file_schema():
    # Schema only (allowed by SPEC): header, row count and IDs. No feature value is loaded.
    require_path(infer._TEST_FILE)
    ids, x = infer.load_test(values=False)
    assert x is None
    assert len(ids) == 1500
    sample = pd.read_csv(paths.SAMPLE_SUBMISSION, usecols=["ID"], dtype={"ID": str})["ID"]
    assert set(ids.tolist()) == set(sample.tolist())
