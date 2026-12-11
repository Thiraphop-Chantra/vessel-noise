"""Stage S2 round 4: assembling ensemble runs and their candidate cards (vnoise.train)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from s2fixtures import write_gbdt_candidate, write_nn_candidate

from vnoise import predict, train
from vnoise.io.checksums import file_digest

TREES = {"config_name": "gbdt-hgb", "config_path": "configs/models/gbdt-hgb.yaml",
         "config_sha256": "a" * 64}  # fmt: skip
NETWORK = {"config_name": "nn-tfmixer", "config_path": "configs/models/nn-tfmixer.yaml",
           "config_sha256": "b" * 64}  # fmt: skip


def _member(root, name, kind="gbdt", **changes):
    """A saved small model whose record carries what a real run records."""
    if kind == "gbdt":
        folder = write_gbdt_candidate(root, name)
        recipe = TREES
    else:
        folder = write_nn_candidate(root, name, seed=3)
        recipe = NETWORK
    record = json.loads((folder / "run.json").read_text())
    record.update(recipe)
    record.update(
        {
            "run_id": name, "variant": "v6-mix", "variants": ["v6-mix"], "split": "train",
            "seed": 1, "n_windows": 300, "train_mean_share": 0.35, "seconds": 2.0,
            "peak_rss_mb": 10.0, "git_commit": "f" * 40, "git_dirty": False, "cid": None,
            "decision": None, "device": "cpu", "hardware": "test",
        }
    )  # fmt: skip
    record.update(changes)
    record = {key: value for key, value in record.items() if value != "<drop>"}
    (folder / "run.json").write_text(json.dumps(record))
    return folder


def _windows(n=30, seed=5):
    rng = np.random.default_rng(seed)
    return rng.uniform(60.0, 100.0, size=(n, 15, 25)).astype(np.float32)


def _read(folder):
    return json.loads((Path(folder) / "run.json").read_text())


def test_assemble_copies_the_members_and_records_the_recipe(tmp_path):
    a = _member(tmp_path / "runs", "trees-s1", train_mean_share=0.30)
    b = _member(tmp_path / "runs", "net-s1", kind="nn", train_mean_share=0.40)
    out = train.assemble_ensemble([a, b], out=tmp_path / "ens")
    record = _read(out)
    assert record["family"] == "ensemble" and record["split"] == "train"
    assert record["variants"] == ["v6-mix"] and record["variant"] == "v6-mix"
    assert record["seed"] == [1, 1] and record["weights"] == [0.5, 0.5]
    assert record["train_mean_share"] == pytest.approx(0.35)
    assert record["config_name"] == "ensemble(gbdt-hgb + nn-tfmixer)"
    assert record["config_sha256"] == ["a" * 64, "b" * 64]
    assert record["n_windows"] == 600 and "calibration" not in record
    assert record["cid"] is None and record["decision"] is None
    assert [m["name"] for m in record["members"]] == ["01-trees-s1", "02-net-s1"]
    for member, source in zip(record["members"], (a, b), strict=True):
        copied = out / member["dir"] / member["model_file"]
        assert file_digest(copied) == file_digest(source / member["model_file"])
        assert member["model_sha256"] == file_digest(copied)
        assert (out / member["dir"] / "run.json").read_text() == (source / "run.json").read_text()
        assert member["train_mean_share_source"] == "run.json"
    X = _windows()
    share, score = predict.load_predictor(out)(X)
    share_a, _ = predict.load_predictor(a)(X)
    share_b, _ = predict.load_predictor(b)(X)
    assert np.allclose(share, 0.5 * share_a + 0.5 * share_b, atol=1e-12)
    assert np.array_equal(score, share)
    manifest = (out / "MANIFEST.sha256").read_text()
    assert "  run.json" in manifest and "members/01-trees-s1/model.joblib" in manifest
    assert "members/02-net-s1/model.pt" in manifest


def test_seeds_of_one_recipe_get_a_counted_name_and_equal_weights(tmp_path):
    members = [_member(tmp_path / "runs", f"trees-s{seed}", seed=seed) for seed in (1, 2, 3)]
    out = train.assemble_ensemble(members, out=tmp_path / "ens")
    record = _read(out)
    assert record["config_name"] == "ensemble(3 x gbdt-hgb)"
    assert record["seed"] == [1, 2, 3]
    assert sum(record["weights"]) == pytest.approx(1.0, abs=1e-12)
    assert record["weights"] == [m["weight"] for m in record["members"]]
    predict.load_predictor(out)(_windows(5))


def test_members_trained_on_different_variants_give_their_union_in_registry_order(tmp_path):
    a = _member(tmp_path / "runs", "a", variant="v7-relchan", variants=["v7-relchan"])
    b = _member(tmp_path / "runs", "b", variant="v1-base+v6-mix", variants=["v1-base", "v6-mix"])
    record = _read(train.assemble_ensemble([a, b], out=tmp_path / "ens"))
    assert record["variants"] == ["v1-base", "v6-mix", "v7-relchan"]
    assert record["variant"] == "v1-base+v6-mix+v7-relchan"


def test_an_old_network_member_gets_its_training_mean_from_the_replay(tmp_path, monkeypatch):
    a = _member(tmp_path / "runs", "trees", train_mean_share=0.30)
    b = _member(tmp_path / "runs", "net", kind="nn", train_mean_share="<drop>")
    seen = []

    def replay(record, **kwargs):
        seen.append(record["run_id"])
        return 0.42

    monkeypatch.setattr(train, "nn_training_mean_share", replay)
    record = _read(train.assemble_ensemble([a, b], out=tmp_path / "ens"))
    assert seen == ["net"]
    assert record["members"][1]["train_mean_share"] == 0.42
    assert record["members"][1]["train_mean_share_source"].startswith("replayed")
    assert record["train_mean_share"] == pytest.approx(0.36)


def test_assemble_refuses_what_it_cannot_average(tmp_path):
    a = _member(tmp_path / "runs", "a")
    b = _member(tmp_path / "runs", "b", split="all")
    c = _member(tmp_path / "runs", "c")
    with pytest.raises(ValueError, match="split"):
        train.assemble_ensemble([a, b], out=tmp_path / "e1")
    with pytest.raises(ValueError, match="sum to 1"):
        train.assemble_ensemble([a, c], out=tmp_path / "e2", weights=[0.7, 0.7])
    with pytest.raises(ValueError, match="one weight per member"):
        train.assemble_ensemble([a, c], out=tmp_path / "e3", weights=[1.0])
    with pytest.raises(ValueError, match="--out"):
        train.assemble_ensemble([a, c])
    with pytest.raises(ValueError, match="lovo-table"):
        train.assemble_ensemble([a, c], out=tmp_path / "e4", lovo_table=tmp_path / "t.csv")
    with pytest.raises(ValueError, match="at least two"):
        train.assemble_ensemble([a], out=tmp_path / "e5")
    ensemble = train.assemble_ensemble([a, c], out=tmp_path / "e6")
    with pytest.raises(ValueError, match="tree model or a network"):
        train.assemble_ensemble([ensemble, a], out=tmp_path / "e7")
    with pytest.raises(RuntimeError, match="never overwritten"):
        train.assemble_ensemble([a, c], out=tmp_path / "e6")


def _declared(monkeypatch, tmp_path, decision="D-034", lam=0.9):
    table = tmp_path / "table.csv"
    table.write_text("held_out,split,lambda,one_minus_rmse\n")
    monkeypatch.setattr(train, "ARTIFACTS", tmp_path / "artifacts")
    monkeypatch.setattr(train, "require_declared", lambda cid: (decision, "c" * 40))
    monkeypatch.setattr(train, "committed_table", lambda path: (Path(path), "scratch/t.csv"))
    monkeypatch.setattr("vnoise.train_lovo.lambda_from_table", lambda path: lam)
    return table


def _final_members(tmp_path):
    a = _member(tmp_path / "finals", "c04", split="all", cid="c04-x", decision="D-025",
                train_mean_share=0.30)  # fmt: skip
    b = _member(tmp_path / "finals", "c03", kind="nn", split="all", cid="c03-x",
                decision="D-024", train_mean_share=0.40)  # fmt: skip
    return a, b


def test_final_ensemble_needs_the_declaration_and_declared_members(tmp_path, monkeypatch):
    table = _declared(monkeypatch, tmp_path)
    a, b = _final_members(tmp_path)
    out = train.assemble_ensemble([a, b], cid="c07-ens-test", lovo_table=table)
    assert out == tmp_path / "artifacts" / "c07-ens-test"
    record = _read(out)
    assert record["cid"] == "c07-ens-test" and record["decision"] == "D-034"
    assert record["git_commit"] == "c" * 40 and record["split"] == "all"
    assert record["calibration"] == {
        "lambda": 0.9,
        "prior_mean": pytest.approx(0.35),
        "table_path": "scratch/t.csv",
        "table_sha256": file_digest(table),
        "rule": "D-030",
    }
    assert record["calibration"]["prior_mean"] == record["train_mean_share"]
    assert [m["decision"] for m in record["members"]] == ["D-025", "D-024"]
    with pytest.raises(RuntimeError, match="never overwritten"):
        train.assemble_ensemble([a, b], cid="c07-ens-test", lovo_table=table)
    loose = _member(tmp_path / "finals", "loose", split="all")
    with pytest.raises(RuntimeError, match="declared"):
        train.assemble_ensemble([a, loose], cid="c08-ens-test", lovo_table=table)
    dirty = _member(tmp_path / "finals", "dirty", split="all", decision="D-025", git_dirty=True)
    with pytest.raises(RuntimeError, match="uncommitted"):
        train.assemble_ensemble([a, dirty], cid="c08-ens-test", lovo_table=table)
    twin = _member(tmp_path / "finals", "twin", decision="D-025")
    twin2 = _member(tmp_path / "finals", "twin2", decision="D-025")
    with pytest.raises(RuntimeError, match="split all"):
        train.assemble_ensemble([twin, twin2], cid="c08-ens-test", lovo_table=table)


def test_a_refused_declaration_stops_the_final_ensemble(tmp_path, monkeypatch):
    _declared(monkeypatch, tmp_path)

    def refuse(cid):
        raise RuntimeError("commit first")

    monkeypatch.setattr(train, "require_declared", refuse)
    a, b = _final_members(tmp_path)
    with pytest.raises(RuntimeError, match="commit first"):
        train.assemble_ensemble([a, b], cid="c07-ens-test")
    assert not (tmp_path / "artifacts" / "c07-ens-test").exists()


def _tiny_config(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "name": "tiny-gbdt", "family": "gbdt",
                "data": {"windows": 300, "chunk": 150, "seed_base": 0, "seed_stride": 1000},
                "params": {"max_iter": 5, "min_samples_leaf": 5, "early_stopping": False},
            }
        )
    )  # fmt: skip
    return path


def test_fit_member_of_checks_the_declaration_and_records_it(tmp_path, monkeypatch):
    path = _tiny_config(tmp_path)

    def stub(config, variant, split, seed, out_dir, log, **kwargs):
        (out_dir / "model.joblib").write_bytes(b"model")
        return {"model_file": "model.joblib", "n_windows": 300, "train_mean_share": 0.4}

    monkeypatch.setattr(train, "fit_gbdt", stub)
    monkeypatch.setattr(train, "require_declared", lambda cid: ("D-035", "d" * 40))
    out = train.fit(path, "v6-mix", "all", 2, out=tmp_path / "m2", member_of="c08-ens-test")
    record = _read(out)
    assert record["member_of"] == "c08-ens-test" and record["decision"] == "D-035"
    assert record["cid"] is None and record["git_commit"] == "d" * 40
    plain = _read(train.fit(path, "v6-mix", "train", 2, out=tmp_path / "plain"))
    assert plain["member_of"] is None and plain["decision"] is None
    with pytest.raises(ValueError, match="member-of"):
        train.fit(path, "v6-mix", "all", 2, cid="c08-ens-test", member_of="c08-ens-test")
    with pytest.raises(ValueError, match="--out"):
        train.fit(path, "v6-mix", "all", 2, member_of="c08-ens-test")

    def refuse(cid):
        raise RuntimeError("commit first")

    monkeypatch.setattr(train, "require_declared", refuse)
    with pytest.raises(RuntimeError, match="commit first"):
        train.fit(path, "v6-mix", "all", 3, out=tmp_path / "m3", member_of="c08-ens-test")
    assert not (tmp_path / "m3" / "run.json").exists()


def _evaluation(folder, prior=0.36):
    folder.mkdir()
    (folder / "evaluation.json").write_text(json.dumps({"prior_mean": prior}))
    sets = [("v6-mix", "period"), ("v8-mix-relchan", "station")]
    pd.DataFrame(
        [{"variant": v, "split": s, "one_minus_rmse": 0.9, "ci_low": 0.88, "ci_high": 0.92,
          "auc": 0.95} for v, s in sets]
    ).to_csv(folder / "scores16.csv", index=False)  # fmt: skip
    pd.DataFrame(
        [{"variant": v, "split": s, "lambda": lam, "prior_mean": prior,
          "one_minus_rmse": 0.5 + 0.4 * lam, "ci_low": 0.1, "ci_high": 0.2}
         for v, s in sets for lam in (0.8, 0.9, 1.0)]
    ).to_csv(folder / "scores_lambda.csv", index=False)  # fmt: skip
    return folder


def test_write_card_of_an_ensemble_lists_every_member(tmp_path, monkeypatch):
    table = _declared(monkeypatch, tmp_path)
    a, b = _final_members(tmp_path)
    cid = "c07-ens-test"
    final = train.assemble_ensemble([a, b], cid=cid, lovo_table=table)
    twin_a = _member(tmp_path / "twins", "trees-train", train_mean_share=0.31)
    twin_b = _member(tmp_path / "twins", "net-train", kind="nn", train_mean_share=0.41)
    twin = train.assemble_ensemble([twin_a, twin_b], out=tmp_path / "twin-ens")
    evaluation = _evaluation(tmp_path / "eval")
    artifacts, candidates = tmp_path / "artifacts", tmp_path / "candidates"

    def fake_predict(cid, artifacts, candidates):
        return {"sha256": "1" * 64, "seconds": 0.5, "peak_rss_mb": 2.0}

    card = train.write_card(cid, twin, twin_eval=evaluation, artifacts=artifacts,
                            candidates=candidates, predict=fake_predict)  # fmt: skip
    assert card["cid"] == cid and card["decision"] == "D-034"
    assert card["family"] == "ensemble(gbdt-hgb + nn-tfmixer)"
    assert card["seeds"] == [1] and card["variant_ids"] == ["v6-mix"]
    assert card["train_commit"] == "c" * 40 and card["submission_sha256"] == "1" * 64
    assert card["calibration"]["lambda"] == 0.9
    assert card["calibration_split"].startswith("data/processed/val")
    assert card["val_scores"]["lambda"] == 0.9
    assert card["val_scores"]["sets"]["v6-mix/period"]["one_minus_rmse"] == pytest.approx(0.86)
    record = _read(final)
    assert len(card["weights"]) == 2
    for listed, member in zip(card["weights"], record["members"], strict=True):
        assert listed["sha256"] == member["model_sha256"]
        assert listed["path"].endswith(f"{member['dir']}/{member['model_file']}")
    assert [m["weight"] for m in card["members"]] == [0.5, 0.5]
    assert [m["decision"] for m in card["members"]] == ["D-025", "D-024"]
    assert card["config"] == [TREES["config_path"], NETWORK["config_path"]]
    written = yaml.safe_load((candidates / cid / "card.yaml").read_text())
    assert written["members"][1]["family"] == "nn-tfmixer"
    other = train.assemble_ensemble(
        [twin_a, _member(tmp_path / "twins", "net-s2", kind="nn", seed=2)], out=tmp_path / "other"
    )
    with pytest.raises(RuntimeError, match="same recipe"):
        train.write_card(cid, other, twin_eval=evaluation, artifacts=artifacts,
                         candidates=candidates, predict=fake_predict)  # fmt: skip
    with pytest.raises(RuntimeError, match="same recipe"):
        train.write_card(cid, twin_a, twin_eval=evaluation, artifacts=artifacts,
                         candidates=candidates, predict=fake_predict)  # fmt: skip


def test_ensemble_command_writes_the_run(tmp_path, capsys):
    a = _member(tmp_path / "runs", "a")
    b = _member(tmp_path / "runs", "b", seed=2)
    out = tmp_path / "ens"
    code = train.main(["ensemble", "--members", str(a), str(b), "--out", str(out)])
    assert code == 0 and _read(out)["family"] == "ensemble"
    assert "ensemble written" in capsys.readouterr().out
