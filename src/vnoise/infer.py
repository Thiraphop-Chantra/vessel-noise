"""The single reader of the scored windows (test firewall, SPEC AC2, FACTS F-21).

``load_test`` is the only function in this project that opens the competition's
test inputs, and it exists for inference. Nothing here computes, prints, logs or
stores any statistic of the feature values, and no other module may read that
file: ``python -m vnoise.checks firewall`` enforces both the file name and the
use of this function.

What is checked is the schema only, as SPEC allows: the column names, the row
count and that the IDs are those of ``sample_submission.csv``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from vnoise.io.paths import RAW_ZINDI, SAMPLE_SUBMISSION
from vnoise.reference import BAND_CENTRES_HZ, BAND_LABELS, N_BANDS

_TEST_FILE = RAW_ZINDI / "Test.csv"

N_MINUTES = 15
N_WINDOWS = 1500
_FEATURE = re.compile(r"^m(\d{2})_TOL_(\d+(?:\.\d+)?)$")


def _check_header(columns: Sequence[str]) -> list[str]:
    """Validate the column names; return the 375 feature names in file order.

    Expected: ``ID`` first, then ``mNN_TOL_<centre>`` for minute 01..15 and, within
    each minute, the 25 bands in ascending frequency (FACTS F-06). Centres are
    compared as numbers, so ``TOL_100`` and ``TOL_100.0`` are the same band.
    """
    columns = list(columns)
    if not columns or columns[0] != "ID":
        raise ValueError("the first column must be 'ID'")
    features = columns[1:]
    if len(features) != N_MINUTES * N_BANDS:
        raise ValueError(f"expected {N_MINUTES * N_BANDS} feature columns, found {len(features)}")
    for position, name in enumerate(features):
        minute, band = divmod(position, N_BANDS)
        expected = f"m{minute + 1:02d}_TOL_{BAND_LABELS[band]}"
        match = _FEATURE.match(name)
        if match is None:
            raise ValueError(f"column {position + 2} is {name!r}, expected {expected!r}")
        centre = float(match.group(2))
        off_band = abs(centre - BAND_CENTRES_HZ[band]) / BAND_CENTRES_HZ[band] >= 0.005
        if int(match.group(1)) != minute + 1 or off_band:
            raise ValueError(f"column {position + 2} is {name!r}, expected {expected!r}")
    return features


def load_test(
    path: str | Path | None = None,
    *,
    values: bool = True,
    expected_ids: Sequence[str] | None = None,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Read the scored windows for inference.

    Returns ``(ids, x)``: ``ids`` holds the window IDs in file order and ``x`` has
    shape ``[n, 15, 25]`` (window, minute position, band), float32 dB, with NaN
    for a blank cell (a missing observation, never silence).

    ``path=None`` reads the competition file and additionally requires 1,500 rows
    whose IDs are exactly those of ``sample_submission.csv``. ``expected_ids``
    replaces that ID list. ``values=False`` reads only the header and the ID
    column and returns ``(ids, None)``: a schema check that loads no feature value.
    """
    competition = path is None
    source = _TEST_FILE if competition else Path(path)
    features = _check_header(pd.read_csv(source, nrows=0).columns)

    if values:
        frame = pd.read_csv(source, dtype={"ID": str})
    else:
        frame = pd.read_csv(source, usecols=["ID"], dtype={"ID": str})
    ids = frame["ID"]
    if ids.isna().any():
        raise ValueError("missing ID in at least one row")
    if not ids.is_unique:
        raise ValueError("duplicate IDs")

    if competition and expected_ids is None:
        sample = pd.read_csv(SAMPLE_SUBMISSION, usecols=["ID"], dtype={"ID": str})
        expected_ids = sample["ID"].tolist()
        if len(ids) != N_WINDOWS:
            raise ValueError(f"expected {N_WINDOWS} rows, found {len(ids)}")
    if expected_ids is not None and (
        len(ids) != len(expected_ids) or set(ids) != set(expected_ids)
    ):
        raise ValueError("the IDs do not match the expected IDs")

    id_array = np.array(ids.tolist(), dtype=object)
    if not values:
        return id_array, None
    try:
        x = frame[features].to_numpy(dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ValueError("a feature cell is not a number") from exc
    return id_array, x.reshape(len(frame), N_MINUTES, N_BANDS)
