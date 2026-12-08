"""Model families of stage S2: the network (vnoise.models.nn) and the tree wrapper."""

import numpy as np
import pytest
import torch

from vnoise.models import nn as network
from vnoise.models.gbdt import GBDTModel


def _inputs(batch=4, seed=0):
    generator = torch.Generator().manual_seed(seed)
    cells = torch.randn(batch, 15, 25, 5, generator=generator)
    side = torch.randn(batch, 2, generator=generator)
    mask = (torch.rand(batch, 15, 25, generator=generator) > 0.2).float()
    cells = cells * mask.unsqueeze(-1)
    weights = torch.rand(batch, 15, 25, generator=generator) * mask
    weights = weights / weights.sum(dim=(1, 2), keepdim=True)
    return cells, side, mask, weights


def test_forward_shapes_and_share_is_the_weighted_fraction():
    torch.manual_seed(0)
    model = network.TFMixer()
    cells, side, mask, weights = _inputs()
    share, fraction, logit = model(cells, side, mask, weights)
    assert share.shape == (4,) and fraction.shape == (4, 15, 25) and logit.shape == (4,)
    assert (share >= 0).all() and (share <= 1).all()
    torch.testing.assert_close(share, (fraction * weights).sum(dim=(1, 2)))
    assert (fraction[mask == 0] == 0).all()


def test_missing_cells_cannot_change_any_output():
    torch.manual_seed(0)
    model = network.TFMixer()
    model.eval()
    cells, side, mask, weights = _inputs()
    noisy = cells + torch.randn_like(cells) * (1 - mask).unsqueeze(-1) * 50.0
    with torch.no_grad():
        first = model(cells, side, mask, weights)
        second = model(noisy, side, mask, weights)
    for a, b in zip(first, second, strict=True):
        torch.testing.assert_close(a, b)


def test_loss_terms_parts_and_zero_window_error():
    torch.manual_seed(0)
    model = network.TFMixer()
    cells, side, mask, weights = _inputs()
    share, fraction, logit = model(cells, side, mask, weights)
    y_added = torch.tensor([0.0, 1.0, 1.0, 0.0])
    total, parts = network.loss_terms(
        share, fraction, logit, share.detach(), fraction.detach(), weights, y_added,
        cell_weight=1.0, presence_weight=0.05,
    )  # fmt: skip
    assert parts["window_mse"] == 0.0 and parts["cell_mse"] == 0.0
    assert total.item() == pytest.approx(0.05 * parts["presence_bce"], rel=1e-5)
    total.backward()
    assert all(p.grad is not None for p in model.presence_head.parameters())


def test_save_load_round_trip(tmp_path):
    torch.manual_seed(1)
    config = network.MixerConfig(dim=16, blocks=2, time_hidden=8, band_hidden=8, channel_hidden=8)
    model = network.TFMixer(config)
    network.save(model, tmp_path / "model.pt", extra={"seed": 1})
    loaded, extra = network.load(tmp_path / "model.pt")
    assert extra == {"seed": 1} and loaded.config == config
    cells, side, mask, weights = _inputs()
    model.eval()
    with torch.no_grad():
        for a, b in zip(
            model(cells, side, mask, weights), loaded(cells, side, mask, weights), strict=True
        ):
            torch.testing.assert_close(a, b, rtol=0, atol=0)
    assert network.count_parameters(loaded) == network.count_parameters(model)


def _toy(n=400, seed=0):
    rng = np.random.default_rng(seed)
    F = rng.normal(size=(n, 3)).astype(np.float32)
    F[rng.random((n, 3)) < 0.05] = np.nan
    y = np.clip(0.5 + 0.3 * np.nan_to_num(F[:, 0]), 0.0, 1.0)
    return F, y


def test_tree_model_predicts_in_range_and_round_trips(tmp_path):
    F, y = _toy()
    params = {"max_iter": 20, "min_samples_leaf": 5, "early_stopping": False}
    model = GBDTModel(params, ["a", "b", "c"]).fit(F, y, seed=3)
    predicted = model.predict(F)
    assert predicted.min() >= 0.0 and predicted.max() <= 1.0
    assert model.n_iter == 20
    model.save(tmp_path / "model.joblib")
    loaded = GBDTModel.load(tmp_path / "model.joblib")
    np.testing.assert_array_equal(loaded.predict(F), predicted)
    assert loaded.feature_names == ["a", "b", "c"]


def test_tree_model_rejects_unknown_parameters():
    with pytest.raises(ValueError, match="unknown tree parameter"):
        GBDTModel({"n_estimators": 10})
