<!-- Report of the independent, read-only checker of S2 round 4 (subagent, Opus 5.5), saved as
     returned on 2026-12-11 by the stage session. Brief: scratch/s2r4/independent_check_brief.md.
     The untracked file the checker mentions at the end was the gate report the stage session
     was writing at the same time. -->

## Independent check of the S2 round 4 candidates (c07-ens-nnrel-gbdt-v6mix, c08-ens-gbdt-v6mix-s5)

All ten items pass. Criterion C6 (c) is met for c07 but not for c08: on v8-mix-relchan period its twin scores 0.8657, below the 0.8729 threshold. The report and D-035 both state this plainly.

| # | Item | Result | Evidence |
|---|---|---|---|
| 1 | Submissions validate | PASS | `PASS candidates/c07…/submission.csv rows=1500 sha256=88aa8c6e…1f62`; `PASS candidates/c08…/submission.csv rows=1500 sha256=eaf601b1…a2aa`. Both SHA-256 match `submission_sha256` in the cards. |
| 2 | Submissions regenerate | PASS | `vnoise.checks.repro`: c07 1500 rows, largest difference 0; c08 1500 rows, largest difference 0 (tolerance 1e-06); `[PASS] repro`. |
| 3 | Candidates check | PASS | c00 to c08 all PASS (c07 D-034 `ensemble(nn-tfmixer-rel + gbdt-hgb)`, c08 D-035 `ensemble(5 x gbdt-hgb)`); "ledger reads in code (src/), configuration (configs/) and cards: none"; cards checked: 9; `[PASS] candidates`. |
| 4 | Firewall tests | PASS | `tests/test_firewall.py`: 11 passed in 1.89s. |
| 5 | Members and weights | PASS | The SHA-256 of every member file equals both `run.json` `model_sha256` and card `weights[].sha256`. Weights are 0.5/0.5 for c07 and 0.2×5 for c08, each summing to 1.0. `cmp` shows the files are byte-identical to: c03 `model.pt` (f32c1fe6…), c04 `model.joblib` (cdf7fba5…) for c07 member 2 and c08 member 1, and `scratch/s2r4/finals/gbdt-v6-mix-all-s{2..5}/model.joblib` for c08 members 2 to 5. `MANIFEST.sha256` is OK for every file of both artifacts. |
| 6 | Ensemble = mean of members | PASS | On v6-mix/station (2000 windows), my weighted mean of members, then the shrink, against `load_predictor(artifacts/<cid>)`: largest share difference 0.0 and score vs unshrunk mean 0.0, for both candidates. No member `run.json` has a calibration. Twins rebuilt from their member folders give exactly the `scores16.csv` values: c07 twin v6-mix/station 0.902356, v8-mix-relchan/period 0.889952; c08 twin 0.886832 and 0.865742 (difference 0.0). |
| 7 | Calibration | PASS | Ensemble table: lambda* 1.0, mean 0.880566, mean at 0 0.658370, gain 0.222195 > half width 0.004577. gbdt-hgb table: lambda* 1.0, 0.877830, 0.658343, gain 0.219487 > 0.004541. Each table has 12 held-out sets per lambda, and its SHA-256 matches `calibration.table_sha256`. `prior_mean` equals the weighted mean of the members' `train_mean_share` exactly (0.35001889, 0.34998682). The recomputed row v2-trajectory/station from the round-3 npz files and `y_share` matches the table exactly at lambda 1.0, 0.5 and 0.0 (0.7887835783 at 1.0; difference 0), and so does the prior (0.3497798366). |
| 8 | Order of commits | PASS | The D-033 heading first appears in d1a5c47 and the D-034/D-035 headings in f8ee032. The cards were added in 6f80f9a, whose parent is f8ee032, so the headings came strictly first; `train_commit` is f8ee032. Tables: e82c6e1 and e25f921 are both ancestors of f8ee032, and d1a5c47 is an ancestor of e82c6e1. Every `run.json` from this round (twins, seed 2–5 twins, the 6 table rows, the 4 finals, the ensembles) records d1a5c47 or f8ee032, which contain D-033. The 4 new c08 members record `member_of` c08-ens-gbdt-v6mix-s5, `decision` D-035, `git_dirty` false. |
| 9 | Criterion C6 in `reports/s2_r4.md` | PASS (report matches the files) | (a) Baselines from the v6-mix rows of `s1_baselines.md`: constant 0.63015, physics 0.6180. The c07 twin scores 0.909750 and the c08 twin 0.894765, so both beat both baselines and (a) is met for both. (b) Matches item 7 and is met for both. (c) The reference from `scratch/s2r3/eval/gbdt-v8-mix-relchan-train-s1` gives thresholds of 0.872929 (period) and 0.857150 (station). c07: 0.889952 and 0.886662, met. c08: station 0.863732 is met, but period 0.865742 is below the threshold, so (c) is **not met** for c08. The report says "NOT MET" for c08, matching the files. |
| 10 | Protected paths, D-034/D-035 wording | PASS | `git diff --stat main -- <protected list>` printed nothing; `git diff --diff-filter=MD --stat main -- tests` printed nothing. I read D-034 and D-035 in full: no leaderboard, public score, other entrants, Zindi, Test.csv or scored-file reference, in English or Thai. A grep for those terms over both entries found nothing (exit 1). |

### Observations (non-blocking)
- **The shrink step was not really tested here.** lambda is 1.0 for both candidates and both twins, so the shrink is the identity. Items 6 and 7 confirm the formula through the table rows at lambda 0.5 and 0.0, but not through the exported candidates.
- **Some members carry commits older than D-033, and all are reused models.** These are c03/c04 (c1cd00d), the twins' seed-1 members (e8b9ca0, 0062a90) and the table-row members (84660bf). I confirmed by SHA-256 that each is a byte copy of an earlier-round model: `scratch/s2r3/lovo/{nn-tfmixer-rel,gbdt-hgb}/heldout-*`, `scratch/s2r1/runs/gbdt-v6-mix-train-s1` and `scratch/s2r2/runs/nn-rel-v6-mix-train-s1`. D-033 points 2 and 4 declare this reuse.
- **D-034 says the members were "trained on split all after the twin's validation scores".** For c07 this holds only in the sense that the reused c03/c04 weights were trained after their own earlier twins.
- **The c07 card lists `seeds: [1]` once.** Both members are seed 1.
- **The working tree was not clean at the end.** `git status --short` printed `?? chain/gates/02-model-r4-report.md`, an untracked file of 30,128 bytes, last modified 15:42:37, nine seconds before my final status call. I did not create it: my only writes were `/tmp/claude-501/item6.py`, `item7.py` and `item9.py` under $TMPDIR. It looks like the gate report the parent session was writing at the same time; please confirm it is yours.

### Not checked
- I did not read or compute anything from the values in `Test.csv` or in any `submission.csv`, as the firewall rule requires. Submission correctness rests on the project's own validate and repro output.
- I did not re-run the bootstrap intervals; I used the stored CI and `-mean.csv` half widths.
- I did not run the full `pytest` suite or `vnoise.checks all`, only the commands the brief lists.

### git status --short (at end)
```
?? chain/gates/02-model-r4-report.md
```
Branch chain/S2.4, HEAD 9335da9. There are no tracked changes.
