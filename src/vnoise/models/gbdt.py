"""Gradient-boosted trees on per-window features (stage S2).

A thin wrapper around scikit-learn's ``HistGradientBoostingRegressor`` (open source,
handles NaN features natively). Hyperparameters come from ``configs/models/*.yaml``,
chosen by hand and declared in ``chain/DECISIONS.md``; there is no automatic search
(FACTS F-19). Predictions are clipped to [0, 1], the range of the target; the score
output of a tree model is its share prediction.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# joblib asks the operating system for the physical core count, which the sandbox of the
# development machine refuses (a noisy warning); give it the logical count instead.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import sklearn  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402

ALLOWED_PARAMS = frozenset(
    {
        "learning_rate", "max_iter", "max_leaf_nodes", "max_depth", "min_samples_leaf",
        "l2_regularization", "max_features", "max_bins", "early_stopping",
        "validation_fraction", "n_iter_no_change", "tol",
    }
)  # fmt: skip


@dataclass
class GBDTModel:
    """Squared-error boosted trees with declared parameters."""

    params: dict[str, Any]
    feature_names: list[str] = field(default_factory=list)
    estimator: HistGradientBoostingRegressor | None = None

    def __post_init__(self) -> None:
        unknown = sorted(set(self.params) - ALLOWED_PARAMS)
        if unknown:
            raise ValueError(f"unknown tree parameter(s): {unknown}")

    def fit(self, features: np.ndarray, target: np.ndarray, *, seed: int) -> GBDTModel:
        self.estimator = HistGradientBoostingRegressor(
            loss="squared_error", random_state=int(seed), **self.params
        )
        self.estimator.fit(np.asarray(features, dtype=np.float32), np.asarray(target))
        return self

    def predict(self, features: np.ndarray) -> np.ndarray:
        if self.estimator is None:
            raise RuntimeError("the model is not fitted")
        raw = self.estimator.predict(np.asarray(features, dtype=np.float32))
        return np.clip(raw, 0.0, 1.0)

    @property
    def n_iter(self) -> int:
        return int(self.estimator.n_iter_) if self.estimator is not None else 0

    def save(self, path: str | Path) -> None:
        joblib.dump(
            {
                "params": self.params,
                "feature_names": self.feature_names,
                "estimator": self.estimator,
                "sklearn": sklearn.__version__,
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path) -> GBDTModel:
        blob = joblib.load(path)
        if blob.get("sklearn") != sklearn.__version__:
            raise RuntimeError(
                f"model saved with scikit-learn {blob.get('sklearn')}, "
                f"this environment has {sklearn.__version__}"
            )
        return cls(blob["params"], blob["feature_names"], blob["estimator"])
