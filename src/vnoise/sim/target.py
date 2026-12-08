"""The official target of a window (FACTS F-02, F-03, F-28; SPEC AC3).

F-02: ``share_added_vessel`` = (sum of the added passage-reference energy) / (sum of
the total mixture energy), both sums over the same observed minute-band cells of the
25 bands, in linear energy units.
F-03: 2 units of added energy in a mixture of 10 units give 0.20; a target of zero
means nothing was added.
F-28: the numerator is the energy of the controlled addition as it is in the mixture,
ambient sound of the reference included; both sums run over the same observed cells.

A cell is observed when its mixture value is finite: a blank cell is a missing
observation, never silence (F-01), so it counts in neither sum.
"""

from __future__ import annotations

import numpy as np

# Relative tolerance for an observed added value above its mixture value: the mixture
# is background + added, so only floating-point rounding can push added above it.
_ABOVE_TOLERANCE = 1e-12


def _check(added: np.ndarray, mixture: np.ndarray) -> np.ndarray:
    if added.shape != mixture.shape:
        raise ValueError(f"added has shape {added.shape}, mixture has shape {mixture.shape}")
    if added.ndim < 2:
        raise ValueError("expected (..., minutes, bands) arrays")
    observed = np.isfinite(mixture)
    values = added[observed]
    if np.any(~np.isfinite(values)) or np.any(values < 0.0):
        raise ValueError("an observed added energy is negative or not finite")
    if np.any(values > mixture[observed] * (1.0 + _ABOVE_TOLERANCE)):
        raise ValueError("an observed added energy exceeds the mixture energy of its cell")
    return observed


def share(added: np.ndarray, mixture: np.ndarray) -> np.ndarray | float:
    """Share of added energy in the mixture over the observed cells (F-02, F-28).

    ``added`` and ``mixture`` hold linear energies with minutes and bands on the last
    two axes; leading axes are windows. A cell is observed when ``mixture`` is finite.
    Returns one value per window (a float for a single window): exactly 0.0 when no
    observed energy was added, NaN when the window has no observed cell.
    """
    added = np.asarray(added, dtype=np.float64)
    mixture = np.asarray(mixture, dtype=np.float64)
    observed = _check(added, mixture)
    numerator = np.where(observed, added, 0.0).sum(axis=(-2, -1))
    denominator = np.where(observed, mixture, 0.0).sum(axis=(-2, -1))
    any_observed = observed.any(axis=(-2, -1))
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(numerator > 0.0, numerator / denominator, 0.0)
    result = np.where(any_observed, ratio, np.nan)
    return float(result) if result.ndim == 0 else result


def added_present(added: np.ndarray, mixture: np.ndarray) -> np.ndarray | bool:
    """Whether a window holds observed added energy (the label scored by ROC AUC, F-04)."""
    added = np.asarray(added, dtype=np.float64)
    mixture = np.asarray(mixture, dtype=np.float64)
    observed = _check(added, mixture)
    present = np.where(observed, added, 0.0).sum(axis=(-2, -1)) > 0.0
    return bool(present) if present.ndim == 0 else present
