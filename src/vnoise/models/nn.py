"""A small network on the 15 x 25 window matrix with a missing-cell mask (stage S2).

``TFMixer`` embeds every cell (minute, band) from the fixed per-window inputs of
``vnoise.features.nn_inputs`` and stacks blocks that mix information along time
(the 15 minute positions), along frequency (the 25 bands) and across channels.
Missing cells are zeroed before every mixing step, so they pass nothing to the
observed cells. Two heads:

- per cell, ``fraction`` in [0, 1]: the predicted share of the cell's energy that was
  added. The window prediction is ``share = sum(fraction * weights)`` with the cell
  energy weights of ``vnoise.features.energy_weights``. That is the form of the
  official target, added over total energy on the same observed cells (FACTS F-02,
  F-28), so the prediction lies in [0, 1] by construction.
- per window, a presence logit from masked mean and max pooling; ``sigmoid(logit)``
  is the diagnostic score (F-04 gives it zero weight).

Training loss (``loss_terms``): squared error of the window share (the scored
quantity) + ``cell_weight`` x the energy-weighted squared error of the cell
fractions (dense supervision from the simulator's components; it bounds the window
error from above) + ``presence_weight`` x the binary cross-entropy of the presence
logit.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import torch
from torch import nn
from torch.nn import functional

N_MINUTES = 15
N_BANDS = 25
_MASKED_MAX = -1.0e4


@dataclass(frozen=True)
class MixerConfig:
    """Sizes of a ``TFMixer``."""

    channels_in: int = 5
    side_in: int = 2
    dim: int = 32
    blocks: int = 4
    time_hidden: int = 32
    band_hidden: int = 64
    channel_hidden: int = 64

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


class _MLP(nn.Sequential):
    def __init__(self, n_in: int, hidden: int, n_out: int):
        super().__init__(nn.Linear(n_in, hidden), nn.GELU(), nn.Linear(hidden, n_out))


class MixerBlock(nn.Module):
    """Time mixing, band mixing and channel mixing, each with a residual connection."""

    def __init__(self, config: MixerConfig):
        super().__init__()
        d = config.dim
        self.norm_time = nn.LayerNorm(d)
        self.mix_time = _MLP(N_MINUTES, config.time_hidden, N_MINUTES)
        self.norm_band = nn.LayerNorm(d)
        self.mix_band = _MLP(N_BANDS, config.band_hidden, N_BANDS)
        self.norm_channel = nn.LayerNorm(d)
        self.mix_channel = _MLP(d, config.channel_hidden, d)

    def forward(self, h: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        # h: [B, T, F, D]; mask: [B, T, F, 1] with 1 at observed cells
        y = self.norm_time(h) * mask
        h = h + self.mix_time(y.permute(0, 2, 3, 1)).permute(0, 3, 1, 2)
        y = self.norm_band(h) * mask
        h = h + self.mix_band(y.permute(0, 1, 3, 2)).permute(0, 1, 3, 2)
        return h + self.mix_channel(self.norm_channel(h))


class TFMixer(nn.Module):
    """Time-frequency mixer with a per-cell fraction head and a presence head."""

    def __init__(self, config: MixerConfig | None = None):
        super().__init__()
        self.config = config or MixerConfig()
        c = self.config
        self.embed = nn.Linear(c.channels_in, c.dim)
        self.side = nn.Linear(c.side_in, c.dim)
        self.blocks = nn.ModuleList(MixerBlock(c) for _ in range(c.blocks))
        self.norm = nn.LayerNorm(c.dim)
        self.cell_head = nn.Linear(c.dim, 1)
        self.presence_head = _MLP(2 * c.dim, c.dim, 1)

    def forward(
        self,
        cells: torch.Tensor,
        side: torch.Tensor,
        mask: torch.Tensor,
        weights: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Return ``(share [B], fraction [B, 15, 25], presence logit [B])``.

        ``cells`` [B, 15, 25, C], ``side`` [B, S], ``mask`` [B, 15, 25] (1 = observed),
        ``weights`` [B, 15, 25] (cell energy weights, 0 at missing cells).
        """
        m = mask.unsqueeze(-1)
        h = self.embed(cells) + self.side(side)[:, None, None, :]
        for block in self.blocks:
            h = block(h, m)
        h = self.norm(h)
        fraction = torch.sigmoid(self.cell_head(h).squeeze(-1)) * mask
        share = (fraction * weights).sum(dim=(1, 2))
        count = m.sum(dim=(1, 2)).clamp_min(1.0)
        mean = (h * m).sum(dim=(1, 2)) / count
        peak = torch.where(m > 0, h, torch.full_like(h, _MASKED_MAX)).amax(dim=(1, 2))
        logit = self.presence_head(torch.cat([mean, peak], dim=-1)).squeeze(-1)
        return share, fraction, logit


def loss_terms(
    share: torch.Tensor,
    fraction: torch.Tensor,
    logit: torch.Tensor,
    y_share: torch.Tensor,
    y_fraction: torch.Tensor,
    weights: torch.Tensor,
    y_added: torch.Tensor,
    *,
    cell_weight: float,
    presence_weight: float,
) -> tuple[torch.Tensor, dict[str, float]]:
    """Total training loss and its parts (see the module docstring)."""
    window = functional.mse_loss(share, y_share)
    cell = ((fraction - y_fraction) ** 2 * weights).sum(dim=(1, 2)).mean()
    presence = functional.binary_cross_entropy_with_logits(logit, y_added)
    total = window + cell_weight * cell + presence_weight * presence
    parts = {
        "window_mse": float(window.detach()),
        "cell_mse": float(cell.detach()),
        "presence_bce": float(presence.detach()),
    }
    return total, parts


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


def save(model: TFMixer, path: Any, extra: dict[str, Any] | None = None) -> None:
    """Weights and sizes in one file (``torch.save`` of plain tensors and dicts)."""
    torch.save(
        {"config": model.config.to_dict(), "state_dict": model.state_dict(), "extra": extra or {}},
        path,
    )


def load(path: Any) -> tuple[TFMixer, dict[str, Any]]:
    """The model saved by ``save``, on CPU in evaluation mode, and its ``extra`` record."""
    blob = torch.load(path, map_location="cpu", weights_only=True)
    model = TFMixer(MixerConfig(**blob["config"]))
    model.load_state_dict(blob["state_dict"])
    model.eval()
    return model, blob.get("extra", {})
