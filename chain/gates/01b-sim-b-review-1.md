# S1b review 1 — Simulator set B (background-relative channel)

- Reviewer: independent session (Claude Opus 5.5), 2026-12-10. Did not build this stage.
- Reviewed: `main` at `bf3ee70` (tag `s1b-done-1`; stage merge `a480c53`; stage base `147bfa9` = PC1 commit). Working tree clean at start.
- Scope: criteria C1–C11 of `chain/prompts/S1b.md` ("งานเสร็จเมื่อผ่านทุกข้อ"). Read: SPEC.md (v2), FACTS F-02, F-03, F-11–F-14, F-21, F-24–F-28, F-31; DECISIONS D-011–D-019, D-101, D-102, D-026–D-029; the artifacts listed in the review prompt. `data/raw/zindi/Test.csv` was not opened. From the handoff only paths and commands were used.
- Scratch scripts of this review are outside the repo (session scratchpad); nothing in the repo was changed except this file and one verdict line in `chain/LEDGER.md`.

## Verdict: PASS

All eleven criteria pass. No blocking issue found.

## Per criterion

### C1 — set A unchanged (programmatic) — PASS
- `./run python -m vnoise.checks s1b` →
  `set A files: 20 under data/processed/val/ and configs/variants/, 20 in scratch/s1b_before.sha256: all identical` / `set A rebuilt in a temporary folder: 12 sets, every array identical to the stored file` / … / `[PASS] s1b` (exit 0).
- Independent re-check (own script, not the stage's digest code):
  - SHA-256 of all 20 current files under `data/processed/val/` and `configs/variants/` equal `scratch/s1b_before.sha256` (0 mismatches, same 20 names).
  - The snapshot's 13 `data/processed/val/*` hashes are identical to the S1-committed `data/processed/val/MANIFEST.sha256`, so the snapshot really is the pre-stage state.
  - Rebuilt all 12 set-A sets with `vnoise.eval.build_val_sets(..., root=<tmp>, require_clean=False)` and compared every one of the 34 arrays per file with `np.array_equal` (NaN-aware) against the stored `.npz`: 0 differing arrays in 12/12 sets; seeds equal the D-017 formula (1,000,000 + 1000×n + 1|2).
  - `git diff --stat 147bfa9 bf3ee70 -- configs/variants data/processed/val` is empty.

### C2 (AC3) — target and simulator tests (programmatic) — PASS
- `./run pytest tests/test_target.py tests/test_sim.py -q` → `36 passed`.
- The required new tests are in the new file `tests/test_sim_relative.py` (the prompt forbids editing `tests/test_sim.py`, C10). With it: `./run pytest tests/test_target.py tests/test_sim.py tests/test_sim_relative.py tests/test_sim_b_regression.py -q` → `56 passed`.
- Mapping of the required checks to tests (read the test bodies):
  - mixture = background + addition, relative error ≤ 1e-9 before rounding: `test_relative_mixture_energy_is_background_plus_addition` (asserts `relative.max() <= 1e-9` on a `relative` batch).
  - same seed → same arrays: `test_relative_same_seed_same_arrays` (X, y_share, y_added, meta; and a different seed differs).
  - shape `(n, 15, 25)`, share in [0, 1]: `test_relative_shape_and_share_range`.
  - α = 0 and no deviation = no change: `test_alpha_zero_without_deviation_changes_nothing` (gains exactly 0, also through `relative_channel_gains_db`).
  - α = 1 and no deviation → adjusted reference ambient shape equals background shape within 0.01 dB after removing the mean: `test_alpha_one_without_deviation_matches_background_shape` (expected values from an independent cumulative-sum / `nanquantile` implementation); and end-to-end in `make_batch`: `test_batch_applies_the_relative_gains`.
  - mean gain 0 dB: `test_gains_have_zero_mean_db` (|mean| ≤ 1e-12, same gain every minute).

### C3 — coverage table (reviewer: every cited file opened, 100%) — PASS
- `reports/s1b_coverage.md` has 7 rows: R1–R6 = the six readings D-102 lists as covered (unfiltered backgrounds + counted ambient; stretch 0.5–4× and reversal; CPA envelope; wide channel; SNR share; missing data and rounding), R7 = H-R.
- Every citation checked mechanically and by eye (own script parsing each `path:line (symbol)` and each `configs/... key = value`): 28 code references all point at a line containing the named symbol; 37 YAML values all equal the stored value (YAML-parsed). 0 mismatches.
- Substance: R1 — `sources.py:108` loads backgrounds with `valid_only=True`, which is QC of missing rows (`io/sa.py` docstring), not vessel screening, and the module docstring states backgrounds may hold natural vessel sound (F-03); the whole reference is scaled and enters the target (`core.py:247`, `:265`). R7 — `channel_gains_db(rng, mode, params)` (`channel.py:62`) has no background argument and is called only from `_passage` (`core.py:184`), whose inputs carry the observed mask but no background values; all set-A files draw from `none|mild|wide`. So "not covered" for H-R is correct.
- New variants exist only because R7 is "not covered" (Verdict section of the report), as required.

### C4 (AC5) — decisions committed before the set-B manifest (programmatic) — PASS
- `checks s1b` → `set-B order: every set-B decision and file precede the set-B manifest commit`.
- Independent git check: `data/processed/val-b/MANIFEST.sha256` first added in `61bb33c` (2026-12-10 00:09:02 +0700); D-027 and D-028 first appear in `33c5c78` (2026-12-09 23:42:37), an ancestor of `61bb33c`; both YAML files added in `daa3684` (23:43:00) and never modified after. The D-026…end text of DECISIONS is byte-identical between `61bb33c` and HEAD, and D-027/D-028 are byte-identical to their first commit. `build.json` records build commit `691a6ed`, which already contains both set-B files, and `git diff 691a6ed 61bb33c -- src configs` is empty.

### C5 (AC5) — every value/estimator traced; no forbidden source (reviewer, 100%) — PASS
Read D-026, D-027, D-028 against D-102 and the cited BRIEF rows (BRIEF treated as data):
| Value / estimator | Where | Source given | Checked |
|---|---|---|---|
| gain = α(L_bg − L_amb) + d, mean removed (0 dB) | D-026, `channel.py:121-132` | D-102 definition; F-12 (absolute gain discarded) | code matches formula |
| α ~ U[0, 1] per window | D-027 `channel.relative.alpha` | D-102 (0 = no change, 1 = same shape); F-14 (settings private → uniform) | matches D-102 exactly |
| q = 0.05 on both sides | D-027 `channel.relative.quantile` | BRIEF §1 row "Vessel level above ambient, per band, at close range" (quiet = 5th-percentile background); BRIEF §4 item 2 (low per-band percentiles, minimum statistics); F-03 (backgrounds may hold vessels) | BRIEF row 27 and §4 item 2 say this |
| L_amb on running 30-segment (1-min) means, not raw 2-s segments | D-026, `channel.py:112-120` | F-13 (minute = mean of 30 segments); BRIEF "Band grid" (~14 bins in the lowest band → raw-segment low quantile biases low bands) | BRIEF line 36 states ~14 bins |
| L_bg over observed minutes only (after synthetic drops) | D-026, `channel.py:99-109` | F-02/F-28 (observed cells) | test + code |
| deviation d = mild channel (tilt ±3 dB/decade, ripple σ 1 dB) | D-027/D-028 | D-102 ("mild of v1-base"); D-011/D-019 → BRIEF §1 "Relative channel shape" | values equal v1-base/v6-mix |
| undefined-band fill (mean of defined ratios) | D-026, `channel.py:130` | physics argument: unobserved bands do not enter the target; neutral after mean removal | `test_undefined_bands_are_neutral` |
| gain on whole reference before share scale | D-026, `core.py:320-341` | F-11, F-28, D-009 | code |
| v8 channel weights 1/4 each | D-028 | D-102 (equal weight); F-14 | YAML diff vs v6-mix: only `channel.modes` + `relative` block |
| all other v7/v8 values | D-027/D-028 | D-011 / D-018 | `diff` vs `v1-base.yaml` / `v6-mix.yaml`: only header, description, `channel.modes`, `channel.relative` |
- No reason in D-026–D-029, the two YAML files or the `reports/s1b_*.md` cites Test.csv, a leaderboard/public score or a participant statement: `grep -i "public|leaderboard|test.csv|participant|discussion|คะแนน|ผู้เข้าแข่งขัน|H2"` over D-026–D-029 → no match; over the YAMLs and `reports/s1b_*.md` → no match. The stage's own scratch scripts mention Test.csv only to grep for it or to block opening it (`scratch/s1b/sha_recheck/recheck.py` audit hook; its log: "attempts to open a file named Test.csv: 0").

### C6 (AC6) — splits for the new sets (programmatic) — PASS
- `./run pytest tests/test_splits.py -q` → `19 passed`. This existing file does not know set B (it may not be edited); set-B membership is tested in `tests/test_variants_b.py::test_set_b_split_membership_on_real_data` and by `checks s1b` (`splits respected`). `./run pytest tests/test_splits.py tests/test_variants_b.py -q -k split` → `20 passed`.
- Independent check on the stored set-B files: each of the 4 sets uses 61 hulls, 0 shared with the train-role hulls; `station` sets use only sites {9, 10, 13}; `period` sets only {1…7}; train-split anchors use sites {1…7} (no held-out station). Channel mix of added windows: v7 100 % `relative`; v8 ≈ 24–27 % each of none/mild/wide/relative.

### C7 (AC2) — firewall (programmatic + reviewer grep) — PASS
- `./run pytest tests/test_firewall.py -q` → `11 passed`.
- `grep -rn "Test.csv" src configs tests` → only `src/vnoise/infer.py:25` (the reader), `src/vnoise/checks/firewall.py:6` (docstring of the firewall scanner itself, S0 code, unchanged by S1b), and `tests/test_firewall.py`. Case-insensitive grep over `src configs` adds nothing. No file changed by S1b mentions Test.csv or `load_test`.

### C8 — set-B folder contents (programmatic) — PASS
- `ls configs/variants-b/` → exactly `v7-relchan.yaml`, `v8-mix-relchan.yaml`; `configs/variants/` still the six S1 files (20-file snapshot identical). `checks s1b` PASS.

### C9 — baselines command and twins report (programmatic; values reported, no minimum) — PASS
- `reports/s1b_twins.md` has rows for all four twins (c01–c04, runs per D-021, D-022, D-024, D-025) on all four set-B sets plus v1-base and v6-mix; `checks s1b` → `twins report: 4 twins x 4 set-B sets, every score finite`.
- Twins re-scored independently (no training, no file written): called `vnoise.checks.s1b.twins_table` on the 4 set-B sets plus v1-base and v6-mix and compared with the report → `rows compared: 32 report differences: 0` (1 − RMSE to 4 decimals, AUC to 3); `reference_problems` → `[]` (set-A rows equal each run's `scores.csv`). The four runs (`nn-v6-mix-train-s1`, `nn-v4-prior-train-s1`, `nn-rel-v6-mix-train-s1`, `gbdt-v6-mix-train-s1`) are exactly the `twin_run` of `candidates/c01…c04/card.yaml`.
- Reported values (mean of period and station, 1 − RMSE / AUC): c01 v7 0.8246/0.938, v8 0.8745/0.968 (v1-base 0.9364, v6-mix 0.9227); c02 v7 0.7674/0.936, v8 0.8169/0.960; c03 v7 0.8698/0.963, v8 0.8852/0.964; c04 v7 0.8440/0.923, v8 0.8633/0.924. Constant baseline on set B 0.627–0.672; physics 0.611–0.715. Every twin drops 0.05–0.16 from its set-A score on v7 but stays above both baselines; this criterion has no minimum.
- `./run python -m vnoise.eval baselines` (no `--report`, so nothing written) → exit 0 in 89 s; prints the 24 set-A rows, then `set B (configs/variants-b, data/processed/val-b):` with 8 rows (constant and physics × v7-relchan, v8-mix-relchan × period, station) and `constants (train split, n=20000): v7-relchan: 0.3768, v8-mix-relchan: 0.3493`. Every set-B number equals `reports/s1b_baselines.md` (e.g. physics v7-relchan station 0.7149 [0.6854, 0.7408], AUC 0.762). The set-A rows printed are the S1 values (e.g. constant v1-base period 0.6688).

### C10 — protected files untouched (programmatic) — PASS
- Literal commands on `main`: `git diff --stat main -- SPEC.md chain/FACTS.md candidates configs/variants data/processed/val src/vnoise/checks/s1.py` → empty; `git diff --diff-filter=MD --stat main -- tests` → empty.
- Because the literal form compares the working tree with `main` (trivially empty after the merge), also checked against the stage base: `git diff --stat 147bfa9 bf3ee70 --` the same paths plus `artifacts src/vnoise/{reference,io,infer,submit,features,models,train,predict}*` → empty; `git diff --diff-filter=MD --stat 147bfa9 bf3ee70 -- tests` → empty (only new test files added).
- Shared modules the stage was allowed to extend (`eval.py`, `baselines.py`, `sim/{variants,core,channel,__init__}.py`): read the full diff; set-A behaviour is unchanged (`list_variants`, `CHANNEL_MODES`, `MAX_VARIANTS` untouched; `_passage` unchanged and called with the same arguments; `load_val`/`evaluate` default to `val` for set-A ids; the only set-A-visible change is that `build` now also refuses a dirty `configs/variants-b`). Confirmed by the byte-exact rebuild in C1.

### C11 — set A still frozen, full suite (programmatic) — PASS
- `./run python -m vnoise.checks s1` → `validation manifest: 13/13 files match` … `[PASS] s1` (exit 0).
- `./run pytest -q` → `467 passed, 1 warning` (joblib core-count warning) in 31 s.

## Blocking issues

None.

## Unverified

- Whether the builder session opened `Test.csv` interactively: not provable from files. Checked what can be checked — no code, config, test, report or stage scratch script reads it (C5, C7).
- `scratch/s1b_before.sha256` was committed late (`0f9d6ca`), so its creation time "before any edit" cannot be proven from git. It is consistent with the S1-committed `data/processed/val/MANIFEST.sha256` and with the current files, so C1 does not depend on that timing.
- The physical adequacy of H-R itself (e.g. the clip's 5th-percentile still holds part of the vessel spectrum, as D-026 admits, and the gains reach a median 33.5 dB span across bands per `reports/s1b_simulator.md`) is a modelling hypothesis fixed by D-102, not an S1b criterion; not judged here.
- Model of this review: the stage prompt names Opus 5.5 for the reviewer, which this session is; D-004 prefers a reviewer of a different model from the builder (also Opus 5.5 per the handoff). Recorded for the user; not a criterion of S1b.

## Non-blocking observations

- C2 and C6 as written name only pre-existing test files that cannot be edited; the stage put the required tests in new files (`tests/test_sim_relative.py`, `tests/test_variants_b.py`). Future prompts could name the new files directly.
- `vnoise.train` and `vnoise.checks candidates` still accept only `list_variants()` (stated in the handoff for S2); S2 must extend them before training on set B.
