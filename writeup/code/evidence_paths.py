"""Locations used by the write-up scripts (stage W1)."""

from __future__ import annotations

from pathlib import Path

# writeup/code/evidence_paths.py -> code -> writeup -> repository root
ROOT = Path(__file__).resolve().parents[2]
WRITEUP = ROOT / "writeup"
CODE = WRITEUP / "code"
RESULTS = WRITEUP / "results"
FIGURES = WRITEUP / "figures"
RESULTS_MD = WRITEUP / "RESULTS.md"
MANIFEST = WRITEUP / "MANIFEST.csv"
MODEL_RECORD = WRITEUP / "MODEL.txt"

# The cache: slow, one-time products (models, simulated sets, predictions). Outside git.
CACHE = ROOT / "artifacts" / "writeup"
HOLDOUT = CACHE / "holdout"
HOLDOUT_MODEL = HOLDOUT / "model"
CONTROLLED = CACHE / "controlled"
REAL = CACHE / "real"
PREDICTIONS = CACHE / "predictions"
TWINS = CACHE / "twins"
TWINS_EVAL = CACHE / "twins_eval"
CACHE_MANIFEST = RESULTS / "cache_manifest.csv"
