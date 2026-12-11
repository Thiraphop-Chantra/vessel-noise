# Independent check of `writeup/RESULTS.md` against `writeup/results/`

Checker: independent session, read-only (only this file was written). Date: 2026-12-11. Document state: branch `chain/W1`, HEAD `a944b10`.

## Verdict

I checked every cell of every table in sections 0 to 10 against its source file. I looked each cell up by its keys (variant, tier, model, station, recorder, condition, bin, label, candidate, event), not by position, and compared it at the precision the document prints. That is about 2,650 cell comparisons. On top of that I checked about 130 prose numbers and claims (minima, maxima, counts, orders, "x of y", "below/above", cross-section agreement), the 11 commit hashes and UTC times of section 10 against `git show`, the variant-freeze claim against `git log`, and the case-selection rules and percentiles of section 4, recomputed from `heldout_windows_real.csv`.

No table cell disagrees with its source. Every label matches: tier, station, model, variant, interval belonging to the same row, 1 − RMSE versus RMSE, and AUC columns. Six statements disagree with the tables or are stronger than the tables support:
- one contradicts its own table: section 9, "no twin falls to an AUC of one half", while one twin's AUC is 0.490;
- three are wording or consistency problems of low to moderate weight;
- two are cosmetic.

There are also two observations that are not errors.

## Per-section checks

Legend: "all cells" means every cell of the table was compared by key. Counts are individual comparisons.

### Section 0

| check | source (keys -> column) | document | source | result |
|---|---|---|---|---|
| selection value of c07 twin, v8-mix-relchan | twin_validation.csv cid=c07 -> v8-mix-relchan_one_minus_rmse | 0.8883 | 0.888306808 | PASS |
| c07 is the highest v8 twin | twin_validation.csv, max over 8 cids | highest | c07 0.8883 > c03 0.8852 > c06 0.8783 | PASS |
| lambda | holdout_summary.json model.lambda | 1.0 | 1.0 | PASS |
| prior mean | model.prior_mean | 0.3506 | 0.350612603 | PASS |
| member rows (family, weight, windows, mean share, seconds, commit, dirty), 2 rows x 7 | model.members[*] | e.g. 2,560,000 / 0.3503 / 2386.8 / cb24b2b / no | 2560000 / 0.350288 / 2386.8 / cb24b2b / false | PASS (14/14) |
| total training time | model.total_train_seconds | 2475.5 | 2475.5 | PASS |
| commit cb24b2b is the held-out model training | git show cb24b2b | - | "training of the held-out model on the design's fit pools" | PASS |

### Section 1

| check | source | document | source | result |
|---|---|---|---|---|
| design table, all cells (10 rows x 8) | holdout_design.csv site_id -> fit_*, heldout_station+heldout_period, held_out_weeks, first/last day, heldout_guard_windows, selection_station+selection_period | e.g. 1 Richards Bay 618,307 (465), 128,303 (94), 22, 42,982, 148,921 (113) | identical | PASS (80/80) |
| hulls table (3 rows x 2) | holdout_summary.json clip_counts | 216/80, 144/37, 149/61 | 216/80, 144/37, 149/61 | PASS (6/6) |
| holdout_hulls.csv sums | heldout clips/hulls, fit clips | 144 / 37 / 216 | 144 / 37 / 216 | PASS |
| controlled sets table, all cells (16 rows x 9) | controlled_sets.csv variant,tier -> seed,n,zero_fraction,mean_share,stations,background_days,hulls | e.g. v6-mix weeks 0.299 / 0.342 / 153 | 0.2995 -> "0.299", 0.34208 | PASS (144/144) |
| 16 sets x 2,000 = 32,000 | heldout_windows_controlled.csv group sizes | 16 x 2,000 | 16 groups of 2000, 32000 rows | PASS |
| 42,097 real windows | real_sample_summary.csv tier=all | 42,097 | 42097 | PASS |
| 5,753 and 534 selection windows at stations 2, 6 | holdout_design.csv selection_period_windows | 5,753 / 534 | 5753 / 534 | PASS |
| at least 8 valid minutes, 20%, 24 h, 25% | constants.json | 8 / 20 / 24 / 25 | 8 / 20 / 24 / 25 | PASS |
| "two labels dominated by one hull with many clips" | holdout_hulls.csv heldout | - | other 24 clips/1 hull; passengership 33 clips/1 hull | PASS |
| real windows do not overlap | heldout_windows_real.csv min gap per recorder | - | 15 min, 0 gaps < 15 min | PASS |

### Section 2

| check | source | document | source | result |
|---|---|---|---|---|
| main table, all cells (24 rows x 7 values) | controlled_metrics.csv variant, tier (weeks=period, stations=station, mean=mean), model=held-out model | e.g. v6-mix stations 0.8984 [0.8824, 0.9134] 0.1016 0.926 [0.907, 0.943] 0.0156 | 0.89840.. [0.88238, 0.91337] 0.10160 0.9262 [0.9070, 0.9430] 0.01560 | PASS (168/168) |
| RMSE = 1 − (1 − RMSE) in every row | internal | - | - | PASS (24/24) |
| members table, all cells (6 x 6) | controlled_metrics.csv tier=mean, model | e.g. v6 tree 0.8851 [0.8738, 0.8953] | same | PASS (36/36) |
| by true share, all cells (10 x 8), incl. excess-energy and constant RMSE from rows of their own model | controlled_by_bin.csv variant, bin, model | e.g. v6 "0" 1,171 0.0889 / 0.4453 / 0.3496 | same | PASS (80/80) |
| by station, all cells (12 x 7) | controlled_by_station.csv variant, tier, site_id (name checked), model=held-out model | e.g. v8 stations 6 Riy Banks 310 0.8767 [0.8542, 0.8978] AUC 0.889 | same | PASS (84/84) |
| by label, all cells (11 x 6) | controlled_by_label.csv variant=v6-mix, label | e.g. tug 9 / 737 / 0.0935 | same | PASS (66/66) |
| calibration, all cells (6 x 5) | calibration_line.csv | e.g. v8 weeks slope 1.047 [1.032, 1.066], int −0.007 [−0.017, 0.004] | 1.04731 [1.03211, 1.06552], −0.00665 [−0.01688, 0.00401] | PASS (30/30) |
| largest errors, all cells (20 x 8), incl. addition text and error = predicted − true | controlled_largest_errors.csv tier, rank | e.g. stations rank 1: 2 Durban 2025-11-12T16:00:00 none 0.000 0.919 0.943 0.896 0.919 | same | PASS (160/160) |
| "2 of 10" / "7 of 10" without addition | count of "none" rows; controlled_no_addition.csv largest_errors_without_addition | 2 / 7 | 2 / 7 | PASS |
| no-addition table, all cells (3 x 8) | controlled_no_addition.csv | e.g. both 1,171 0.043 0.0889 0.116 0.017 0.006 0.919 | same | PASS (24/24) |
| selection-set comparison, all cells (8 x 5) | selection_sets_metrics.csv tier=mean, model=held-out model; cross-checked with selection_sets_comparison.csv and twin_validation.csv c07 | e.g. v8 0.8859 [0.8748, 0.8973] 0.935 / 0.8883 0.941 | same | PASS (64/64) |
| window counts add up (bins 4,000; stations 2,000 per tier; labels 4,000) | sums | - | all add up | PASS |
| 1,171 = 599 + 572 = (0.2995 + 0.286) x 2,000 | controlled_sets.csv | - | consistent | PASS |
| "1,000 resamples of background days and vessel hulls" | constants.json bootstrap_resamples; evidence_tables._set_weights | 1,000 | 1000, two-way bg_cluster x hull_id | PASS |

### Section 3

| check | source | document | source | result |
|---|---|---|---|---|
| summary table, all cells (5 x 11) | real_sample_summary.csv tier | e.g. held-out weeks 11,167 4 154 0.026 0.008 0.108 0.056 0.007 0.171 −0.012 0.031 | same | PASS (55/55) |
| tier totals = sums of per-station tiers (3,293; 11,167; 14,398; 13,239; days 45/154/180/192/571) | real_by_station.csv | - | add up | PASS |
| by station, all cells (10 x 12) | real_by_station.csv tier=all | e.g. 10 Sea Point 244 3 ... "no (fewer than 5 days)" | ci_reliable False | PASS (120/120) |
| by station and side, all cells (14 x 7), all 14 non-"all" source rows present | real_by_station.csv tier (held-out weeks=heldout_period etc.) -> physics, share_nn, share_gbdt | e.g. 6 Riy Banks 0.981 / 0.003 / 0.053 | same | PASS (98/98) |
| hour/weekday extremes, 8 stations x 5 (recomputed argmin/argmax) | real_by_hour.csv, real_by_weekday.csv | e.g. 13 Saldanha Bay: 0 (0.042), 11 (0.065), Sat (0.047), Thu (0.069) | same | PASS (40/40) |
| stations with at least 14 days | real_by_station.csv | 1, 2, 4, 5, 6, 7, 9, 13 | same | PASS |
| missing weekdays list | real_by_weekday.csv | 1 Mon,Tue; 4 Mon,Sun; 5 Mon,Tue; 6 Mon,Sun; 7 Mon,Tue | same | PASS |
| explanation "same two weekdays missing from every block" | holdout_days.csv design_role x weekday | - | see disagreement 6 | FAIL (wording) |
| station 6 has no day on Mon or Sun | holdout_days.csv | - | days on Tue-Sat only | PASS |

### Section 4

| check | source | document | source | result |
|---|---|---|---|---|
| case table, all cells (6 x 11) | case_studies.csv number | e.g. case 5: 1 Richards Bay 2019-09-22T13:30:00 15 0.472 0.059 0.885 0.438 n/a | same | PASS (66/66) |
| bullet numbers (24 values: loudest minute, hf burst, two percentiles per case; case 6: 5.1, 0.8, cargo, envelope, 22.9 before) | case_studies.csv peak_prominence_db, hf_burst_db, *_percentile_in_station, cpa_offset_min (negative = before) | e.g. case 2: 13.7, −0.1, 91.1, 56.4 | 13.719, −0.089, 91.06, 56.35 | PASS (28/28) |
| case 1 rule: highest share among complete windows of station 2 | heldout_windows_real.csv recomputed | 2025-11-12T16:00:00 | same, 0.9138 | PASS |
| case 2 rule: closest to 0.10 | same | 2025-11-26T02:45:00 | same, 0.09994 | PASS |
| case 4 rule: fewest valid minutes at station 6, highest share among ties | same | 2024-03-19T21:00:00, 13 | all 317 windows have 13 minutes; highest share 0.0750 | PASS |
| case 5 rule: largest member gap in held-out tiers | same | 2019-09-22T13:30:00 | same | PASS |
| percentiles recomputed (share and level, cases 1 to 5) | same, share of station windows <= value | 100.0/92.5, 91.1/56.4, 99.6/85.8, 100.0/57.4, 99.9/6.3 | identical | PASS (10/10) |
| case 5 ensemble = mean of members | (0.0594 + 0.8851)/2 | 0.472 | 0.4723 | PASS |
| case 6 = largest-error row 1 of the weeks set (S2) | controlled_largest_errors.csv | 0.852 / 0.091 / 0.157 / 0.024 | same | PASS |
| the original rule's window = case 1 recording and heads the S2 stations table | controlled_largest_errors.csv stations rank 1 | 2025-11-12T16:00:00, none | same | PASS |
| case 6 is the largest under-estimate over both v6 sets | inferred from the top-10 tables (weeks −0.761; every stations row with abs error < 0.761 is listed down to 0.505) | - | consistent | PASS (inferred) |
| case 1: level rises to the end, network share in the last minutes | case_windows.csv per-minute energy and nn_contribution | - | 102 to 128 dB; nn 0.778 of 0.945 in minute 15 | PASS |
| case 4: loud first minute | case_windows.csv | - | minute 1 125 dB, others about 93 dB | PASS |
| case 6: fades slowly, both members miss | case_windows.csv, case_studies.csv | - | 91 to 83 dB monotone-ish; members 0.157, 0.024 vs 0.852 | PASS |

### Section 5

| check | source | document | source | result |
|---|---|---|---|---|
| baseline table, all cells (12 x 10) | baseline_comparison.csv variant, tier -> ens/physics/level/constant one_minus_rmse, gain_over_* with low/high | e.g. v8 stations 0.8817 0.6426 0.6482 0.6248 0.2391 [0.2074, 0.2677] ... | same | PASS (120/120) |
| the same model columns against controlled_metrics.csv | controlled_metrics.csv | - | same | PASS (48/48) |
| gain = model − baseline (within rounding) | internal | - | - | PASS (36/36) |
| AUC table, all cells (6 x 3), against both files | controlled_metrics.csv auc; baseline_comparison.csv *_auc | e.g. v6 stations 0.926 0.691 0.608 | same | PASS (36/36) |
| constant AUC one half | controlled_metrics.csv model=constant | 0.5 | 0.5 | PASS |
| 20,000 windows, quantile 0.5, grid 0.0 to 0.5 | constants.json | same | same | PASS |
| ablation table, all cells (5 x 10) | ablations_mean.csv condition, model | e.g. low bands 0.7929 [0.7789, 0.8059] 0.769 ... 0.6153 | same | PASS (50/50) |
| perturbation table, all cells (9 x 10) | contrast_probe_heldout_mean.csv | e.g. flat matched 0.5191 [0.4943, 0.5516] 0.515 | same | PASS (90/90) |
| twin probe table, all cells (9 models x 7 x 2, plus best-constant row) | contrast_probe_mean.csv condition, model -> one_minus_rmse, auc, best_constant | e.g. c05 jitter 6: 0.5810 (0.490) | 0.58099, 0.49025 | PASS (133/133) |
| twin "unchanged" equals twin_validation v6-mix | twin_validation.csv | e.g. c07 0.9098 (0.941) | 0.90975, 0.94057 | PASS (16/16) |
| "unchanged" interval equals the section 2 interval of the same quantity | ablations_mean.csv vs controlled_metrics.csv | [0.8960, 0.9164] vs [0.8959, 0.9153] | differ | FAIL (consistency, disagreement 3) |
| two "minutes shuffled" rows agree | ablations_mean.csv vs contrast_probe_heldout_mean.csv | 0.8293 vs 0.8294 etc. | differ | FAIL (cosmetic, disagreement 4) |

### Section 6

| check | source | document | source | result |
|---|---|---|---|---|
| site table, all cells (10 x 13), incl. both coordinates of station 13 and role | site_map.csv site_id | e.g. 3 Cape Recife 115.5 [115.3, 115.5] 0.006 ... 0.03 [0.01, 0.05] | same | PASS (130/130) |
| site_map.csv equals real_by_station.csv tier=all (8 columns x 10) | both files | - | identical | PASS (80/80) |
| coverage table, all cells (24 x 5), all 24 source rows present | site_coverage.csv site_id, recorder, tier | e.g. 13 / ST500_5350 / 4,922 / 4,843 / 54 | same | PASS (120/120) |
| coverage sums equal station totals | site_coverage.csv | - | 18576, 2976, ... 8986 | PASS |
| 25 bands; cap 30 dB | constants.json | 25 / 30 | 25 / 30 | PASS |

### Section 7

| check | source | document | source | result |
|---|---|---|---|---|
| width table, all cells (4 x 3) and width = high − low | controlled_metrics.csv model=held-out model | e.g. v8 weeks 0.8996 [0.8795, 0.9155] 0.0360 | same | PASS (16/16) |
| 1,000 resamples, seed 20261211 | constants.json | same | same | PASS |
| only 10 Sea Point below 5 days (3) | real_by_station.csv | 3 days | only station 10 unreliable | PASS |
| same values as sections 2 and 5 | controlled_metrics.csv | - | same | PASS |

### Section 8

| check | source | document | source | result |
|---|---|---|---|---|
| 2,829 windows, median 0.978, 0.854 | interpret_summary.json | same | 2829, 0.97764, 0.85366 | PASS (3/3) |
| 2,829 = 4,000 − 1,171 | section 2 | - | consistent | PASS |
| band-group table, all cells (5 x 3): true = mean_true_contribution, network = mean_predicted_contribution | interpret_band_minute.csv kind=band group | e.g. 3.2-7.9 kHz 0.0680 / 0.0703 / 0.964 | same | PASS (15/15) |
| minute table, all cells (15 x 3) | kind=minute | e.g. minute 15 0.0325 / 0.0317 / 0.992 | same | PASS (45/45) |
| occlusion, all cells (20 x 6) | interpret_occlusion.csv held_out_model_*, network/tree *_increase | e.g. minute 7 0.0011 [−0.0011, 0.0035] 0.0026 0.0013 | same | PASS (120/120) |
| tree groups, all cells (11 x 4), order by descending rise | interpret_gbdt_groups.csv (weeks=period, stations=station) | descending | descending | PASS (44/44) |
| real band groups, all cells (10 x 6) | interpret_real_band_groups.csv | e.g. 13 Saldanha Bay 1,395 ... 0.011 | same | PASS (60/60) |
| real window counts with network share >= 0.1 | heldout_windows_real.csv recomputed | 586, 200, 14, 188, 31, 476, 13, 1,395 | same | PASS (8/8) |

### Section 9

| check | source | document | source | result |
|---|---|---|---|---|
| candidate table, all cells (6 x 12), public values also against public_scores.csv | public_vs_validation.csv cid | e.g. c05 0.8253 (0.904) 0.8898 (0.947) 0.8198 (0.913) 0.670460021 0.4948 −0.0834 0.1494 | same | PASS (102/102) |
| last column = validation v8 − public | internal | - | holds | PASS (6/6) |
| benchmark, 6 uploaded, 0 above | public_summary.json | 0.753867825 / 6 / 0 | same | PASS |
| public 0.6500 to 0.6866, AUC 0.495 to 0.543 | public_summary.json | same | 0.650030-0.686612, 0.4948-0.54327 | PASS (4/4) |
| twins 0.8169 to 0.8852, AUC 0.913 to 0.968 | public_summary.json | same | 0.81688-0.88522, 0.91315-0.96844 | PASS (4/4) |
| candidates without an upload line | public_summary.json | c00, c07, c08 | same | PASS |
| rank agreement, all cells (4 x 5), concordant/discordant recomputed from public_vs_validation.csv | rank_agreement.csv | 6/9, 10/5, 8/7, 5/10 | recomputed identical | PASS (24/24) |
| set B public 0.670 to 0.673; best earlier 0.686611885 | gap_explanations.csv / public_scores.csv | same | 0.67046, 0.67255; max(c01-c04) = c04 | PASS (3/3) |
| minute-shuffle twin AUC 0.893 to 0.977; "every twin still separates" | contrast_probe_mean.csv twins | same | 0.893-0.977 | PASS |
| jitter-6 AUC 0.490 to 0.939; "no twin falls to an AUC of one half" | contrast_probe_mean.csv | "no twin falls to ... one half" | c05 0.490 | FAIL (disagreement 1) |
| flat matched: 1 − RMSE 0.4954 to 0.5584, below 0.6302; AUC 0.344 to 0.529 | contrast_probe_mean.csv | same | same | PASS (5/5) |
| "every twin has an AUC near one half" | same | near one half | 0.344, 0.410 | FAIL (wording, disagreement 2) |

### Section 10

| check | source | document | source | result |
|---|---|---|---|---|
| timeline table, all cells (11 x 6) | pc1_timeline.csv event | - | identical | PASS (66/66) |
| commit hash and UTC time (9 distinct commits) | `git show -s` converted from +07:00 | e.g. 04525fe 2026-12-09T08:58:14Z | 2026-12-09T15:58:14+07:00 = 08:58:14Z | PASS (9/9) |
| public values in details agree with section 9 | public_scores.csv | 6 values | same | PASS (6/6) |
| freeze check: 0 / 0 / none / 0, 61bb33c 17:09:02Z, 1a405c4 11:21:02Z | variants_frozen_check.json; `git log 61bb33c..900cd0b -- configs/variants configs/variants-b`, `git log 1a405c4..900cd0b -- configs/variants` | 0, 0 | 0 commits, 0 commits | PASS (6/6) |
| outcome table, all cells (8 x 7), twin values also against twin_validation.csv | d102_outcome.csv cid | e.g. c08 0.8948 (0.932) 0.8465 (0.929) 0.8647 (0.928) n/a | same | PASS (104/104) |
| set B frozen before any model trained on it | timeline | 17:09:02Z on 12-09 < 10:27:09Z on 12-10 | holds | PASS |
| "no higher than best earlier; AUC near one half" | d102_outcome.csv | - | 0.6705/0.6725 < 0.6866; AUC 0.4948/0.5026 | PASS |

### Section 11

| check | source | document | source | result |
|---|---|---|---|---|
| most of the largest errors at held-out stations are no-addition windows | controlled_largest_errors.csv | most | 7 of 10 | PASS |
| excess-energy mean share at stations 3 and 6 | real_by_station.csv physics | 0.99 / 0.98 | 0.987 / 0.981 | PASS |
| every window at stations 3 and 6 has missing minutes | site_coverage.csv complete_windows | every | 0 of 120, 0 of 317 | PASS |
| 216/80 trained, 144/37 held out, more than 25% | holdout_summary.json | - | 144/360 = 40% of clips, 37/117 = 32% of hulls | PASS |
| station 10 fewer than 5 days; 2 + 4 stations | real_by_station.csv; holdout_design.csv | - | 3 days; 2 and 4 | PASS |

### Section 13

| check | source | document | source | result |
|---|---|---|---|---|
| fig_controlled (b) uses v6-mix; model RMSE 0.089 to 0.097 in every class | controlled_by_bin.csv (variant confirmed in evidence_figures.fig_controlled) | 0.089-0.097 | 0.0889-0.0973 | PASS |
| each baseline far higher in at least one class | controlled_by_bin.csv | - | max: excess 0.445, level 0.483, constant 0.522 | PASS |
| (c) model 0.87 to 0.92, baselines 0.55 to 0.70 | baseline_comparison.csv tier=mean | same | 0.8735-0.9159; 0.5540-0.6959 | PASS |
| (a) both curves close to the diagonal | calibration_curve.csv v6-mix | close | largest bin deviation 0.054 (stations), 0.041 (weeks) | PASS (judgement) |
| fig_real_station: mean shares 0.006 to 0.063 | real_by_station.csv tier=all | same | 0.0060-0.0634 | PASS |
| fig_real_time: hour and weekday differences small next to intervals at most stations | real_by_hour.csv, real_by_weekday.csv | small | hours: not small at most stations | FAIL (wording, disagreement 5) |
| fig_controls: 4 input changes and 5 mix changes | evidence_figures.CONDITION_LABELS | 4 / 5 | 4 / 5 | PASS |
| fig_controls: close to best constant (time average, constant addition); background-shaped AUC near or below one half for every model | ablations_mean / contrast_probe_heldout_mean / contrast_probe_mean | - | 0.6713, 0.6492 vs 0.6281; AUC 0.344-0.529 (held-out 0.515) | PASS |
| fig_interpretability: largest occlusion rise 31.6-79.4 Hz (0.061); largest tree group spectral shape (0.145) | interpret_occlusion.csv; interpret_gbdt_groups.csv | 0.061 / 0.145 | 0.0608 / 0.1451, both maxima | PASS |
| fig_public_vs_validation: public 0.65 to 0.69 below benchmark, validation 0.82 to 0.89 above; AUC 0.49 to 0.54 and 0.91 to 0.97 | public_vs_validation.csv | same | 0.6500-0.6866; 0.8169-0.8852; 0.4948-0.5433; 0.9132-0.9684 | PASS |
| fig_holdout_design: held-out stations have no training day, selection stations only selection days | holdout_days.csv / holdout_design.csv | - | stations 2, 6 fit 0; stations 9, 10, 13 selection_station only | PASS |
| fig_site_map (b, c) west to east | site_map.csv longitudes | - | 13, 10, 9, 7, 3, 5, 6, 4, 2, 1 | order in data OK; figure not seen |

## Disagreements

1. **Section 9, gap-explanations table, row "Background that fluctuates from minute to minute"** (line 598). Status "ruled out"; evidence: "a 6 dB minute-to-minute jitter of the background lowers the scores but no twin falls to an AUC of one half"; values: "AUC of the twins: 0.490 to 0.939". What I found: `contrast_probe_mean.csv`, condition `bg_minute_jitter_6`, model "twin of c05 (gbdt-hgb, v7-relchan)", auc = 0.490247312. The table in section 5 shows the same value: "0.5810 (0.490)". So one twin does fall to (below) one half, and the sentence contradicts the value printed in its own row. The next-lowest twins are c06 at 0.571 and c08 at 0.677. The sentence comes from the `evidence` column of `gap_explanations.csv`, built in `evidence_tables.py`. Severity: wording contradicted by the table. This is substantive because it supports the status "ruled out".

2. **Section 9, same table, row "Additions that leave no contrast..."** (line 599): "under this perturbation every twin has an AUC near one half". What I found: twin AUCs are 0.479, 0.410, 0.344, 0.517, 0.529, 0.502, 0.479 and 0.501 (`contrast_probe_mean.csv`, `flat_matched_addition`). c03 (0.344) and c02 (0.410) are well below one half, not near it. Section 13 words the same fact correctly as "near or below one half". Severity: wording stronger than the table supports, low.

3. **Section 5, two intervals for one quantity.** The "unchanged" row of the ablation table and of the perturbation table (lines 362 and 372) gives "0.9062 | [0.8960, 0.9164] | 0.934 | [0.921, 0.944]". Section 2 gives the same quantity (v6-mix, held-out model, mean of both tiers, lines 103 and 115) as "0.9062 | [0.8959, 0.9153] | ... | 0.934 | [0.922, 0.944]". Both match their own sources: `ablations_mean.csv` / `contrast_probe_heldout_mean.csv` and `controlled_metrics.csv`. From the code, `_heldout_mean` resamples with weights pooled over both sets (`_pooled(...)["weights"]` split by tier), while section 2 uses separate weights per set (`_set_weights`). The document never says the two differ, and section 7 says every interval follows one scheme. Severity: cross-section inconsistency, low (the upper bound differs by 0.0011).

4. **Section 5, two "minutes shuffled" rows.**
   - Ablation table, line 363: "0.8293 | [0.8125, 0.8461] | 0.926 | ... | 0.7636 | 0.8593".
   - Perturbation table, line 373: "0.8294 | [0.8140, 0.8447] | 0.925 | ... | 0.7634 | 0.8598".

   Both match their sources. They appear to be two separate random shuffles (`ablations` versus `probe_heldout` arrays; I inferred this from the code and did not check it). The document gives no note explaining why the same condition has two values. Severity: cosmetic.

5. **Section 13, `fig_real_time`** (line 681): "Differences between hours and between weekdays are small next to the intervals at most stations."
   - Hours: at 7 of the 8 stations, the range of the hourly means is larger than the median width of the hourly 95% intervals. Station 1: range 0.017, median width 0.009. Station 5: 0.034 vs 0.018. Station 9: 0.043 vs 0.022. Station 13 is the exception: 0.024 vs 0.027.
   - At 5 of 8 stations (1, 2, 5, 6, 9), the interval of the lowest hour and the interval of the highest hour do not overlap.
   - Weekdays: the claim holds. The range is at most the median interval width at 6 of 8 stations; the exception is station 2, at 0.043 vs 0.038.

   The comparison metric is my own choice (`real_by_hour.csv`, `real_by_weekday.csv`). Severity: the wording is stronger than the table supports for hours, moderate.

6. **Section 3, explanation of the missing weekdays** (line 279): "the first and the last day of each of those 7-day blocks are guard days that are not evaluated, so the same two weekdays are missing from every block". The list of missing weekdays itself is correct. But `holdout_days.csv` shows guard days on other weekdays too:
   - station 1: Sun 11, Mon 18, Tue 19 held-out guard days; Sun 15 selection guard days;
   - station 5: Sun 3 and Sun 5;
   - station 4: Sat 2 and Sun 3 held-out guard days; Sat 2 and Sun 1 selection guard days.

   At these stations evaluated days fall on Sat and Sun in other blocks, so not every block loses the same two weekdays. Caveat: I assumed that the `day` of `holdout_days.csv` is on the same clock as the weekdays of the real windows; I did not verify it. Severity: wording, low.

### Observations (not disagreements)

- Section 8 occlusion: "RMSE, nothing blanked" is 0.0941 (`interpret_occlusion.csv`, pooled over 4,000 windows). Section 2 gives the RMSE of the same model on the same sets as 0.0938, which is the mean of the two tiers. Both are correct for their own definitions, but the occlusion table does not say it is pooled. The same applies to the members: 0.1005 vs 0.1003 and 0.1151 vs 0.1149.
- Section 10, `first_set_b_model_trained`: commit `a1b0b30` (10:27:06Z) is the commit that declares D-031 and D-032, not a training commit, and it is dated 3 s before the stated training time of 10:27:09Z. This matches the source table. The "commit" column there means "related commit", not "the commit that recorded the event".
- Section 3 hour/weekday table: at several stations the extreme value is tied with another hour or weekday at 3 decimals (hours at stations 1, 6, 7; weekdays at stations 4, 6, 9). The document picks the true extreme at full precision, so this is correct.

## Claims I could not check

- Anything visual in the figures: colours, marker shapes (circle/diamond/square), hatching, inset, scale bar, the schematic coastline, panel layout, "attribution follows the true closely" as drawn, and the case narratives that read the figure ("short broadband bursts recur" in case 3).
- The definitions behind "loudest minute ... dB above the median minute" and "high-frequency burst measure". My per-minute energy sums from `case_windows.csv` agree only approximately (case 1 about 20.6, case 4 about 32.0 vs 31.9, case 6 about 5.0 vs 5.1); the exact formula was not reproduced.
- The case 3 rule (largest hf_burst_db over the held-out stations): `hf_burst_db` exists only for the six cases, not for all windows.
- The case 6 rule over all 4,000 windows: `heldout_windows_controlled.csv` has no predictions. I inferred it from the top-10 tables, which is sufficient for the maximum.
- Section 5: "The rows that the report of stage S2.4 showed are reproduced by this table". The report is outside `writeup/results/`.
- Section 9, gap rows 1 and 2 (ledger log, `reports/s2_r2.md`) and `D-105`: sources outside `writeup/results/`.
- Section 10: whether the ledger and upload-log times (15:39, 04:20, 13:00, 11:05) are UTC. They match `public_scores.csv` and `sources.json`, and 15:39 is consistent with commit c92f298 at 15:39:34Z, but the ledger itself was not opened. I did not check that the hypothesis and its values come from public statements and physics.
- Section 0/1: "committed before the held-out model was trained" (D-036 commit order), "Public scores played no part", training on CPU, and the coordinates' provenance in `stations.csv`. These are not in the results tables.
- Section 12: commands. Not run, by instruction.
