"""Set A must not change when stage S1b extends the simulator (S1b criterion C1).

The digests below were computed with the simulator as frozen by stage S1, before any
S1b change, on the small in-memory sources of ``simconfig.fake_sources`` and the
``MIXED`` configuration, which exercises every option of every set-A knob. Any change
in a draw, a dtype or a value of a set-A window changes a digest. The real frozen sets
are rebuilt and compared by ``./run python -m vnoise.checks.s1b rebuild``.
"""

import hashlib

import numpy as np
import pandas as pd
import pytest
from simconfig import MIXED, config, fake_sources

from vnoise.sim import channel, make_batch
from vnoise.sim.variants import parse_variant

SEEDS = (1, 2, 3)
N_WINDOWS = 64
ARRAYS = ("X", "y_share", "y_added", "background", "added", "mixture")


def _digest(array: np.ndarray) -> str:
    array = np.ascontiguousarray(array)
    digest = hashlib.sha256(f"{array.dtype.str}|{array.shape}|".encode())
    digest.update(array.tobytes())
    return digest.hexdigest()[:16]


def _frame_digest(frame: pd.DataFrame) -> str:
    digest = hashlib.sha256()
    for column in frame.columns:
        values = frame[column]
        if values.dtype == object or pd.api.types.is_string_dtype(values):
            array = values.astype(str).to_numpy(dtype=str)
        else:
            array = values.to_numpy()
        digest.update(f"{column}:{_digest(array)};".encode())
    return digest.hexdigest()[:16]


def batch_digests(seed: int) -> dict[str, str]:
    sources, _ = fake_sources()
    variant = parse_variant(config(**MIXED), source="test")
    batch = make_batch(variant, N_WINDOWS, "train", seed, components=True, sources=sources)
    digests = {name: _digest(getattr(batch, name)) for name in ARRAYS}
    digests["meta"] = _frame_digest(batch.meta)
    return digests


def gains_digest(mode: str) -> str:
    params = parse_variant(config(**MIXED), source="test").channel
    gains = [channel.channel_gains_db(np.random.default_rng(s), mode, params) for s in range(5)]
    return _digest(np.stack(gains))


GOLDEN_BATCHES = {
    1: {
        "X": "97863fb3f6f93307",
        "y_share": "cdf63d205d8939c7",
        "y_added": "15a6535ed754d1da",
        "background": "20a3d5b7c61b4476",
        "added": "61dbdbe7f3e32774",
        "mixture": "de4cad6cfd641cf6",
        "meta": "67db37f3623cd4a5",
    },
    2: {
        "X": "ca066c50722f429d",
        "y_share": "d77aee20a87204bb",
        "y_added": "ab281466db2e1a18",
        "background": "2ba5a8e7fb166da2",
        "added": "0a3c68c2715c1bf8",
        "mixture": "512ead864c66f00d",
        "meta": "a6acdcddc2a34c67",
    },
    3: {
        "X": "acd3d70aed4ce422",
        "y_share": "444ccfabbcf0ba31",
        "y_added": "a236238816bf6c9d",
        "background": "75054962e34d7074",
        "added": "25b77adce66b8394",
        "mixture": "f50a59c95476f82b",
        "meta": "8115abbc6439f40e",
    },
}
GOLDEN_GAINS = {"none": "1a833a37ca663adb", "mild": "bd990303d6c54c4c", "wide": "d42f9e753b2a71dc"}


@pytest.mark.parametrize("seed", SEEDS)
def test_set_a_batches_unchanged(seed):
    assert batch_digests(seed) == GOLDEN_BATCHES[seed]


@pytest.mark.parametrize("mode", sorted(GOLDEN_GAINS))
def test_channel_gains_unchanged(mode):
    assert gains_digest(mode) == GOLDEN_GAINS[mode]
