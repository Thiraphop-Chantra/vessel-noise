# Independent check 2 of `writeup/RESULTS.md` (sections 9, 10, one sentence of 11, last entry of 13)

Checked at HEAD `e78a317`, 2026-12-11. Read-only, except this file.

## Verdict

I ran 64 checks. All 64 numbers, dates, times, commit hashes, counts and ranges agree with their sources at the precision the document prints, and every value sits under the right label. I found no numeric disagreement. I found four wording points where a sentence says a little more than, or something slightly different from, what the sources show (W1 to W4), plus one note on the figure description (W5). All are low weight. The most relevant is W1: the timeline row `first_public_score` gives 15:39 as the time when the scores of both c01 and c02 were known, but the ledger says c02 was not yet on the submissions page at 15:39. The document never calls the leaderboard benchmark value a constant. It says the opposite ("the benchmark row is not this constant").

## Checks

| # | item | what | where looked up | document value | source value | result |
|---|---|---|---|---|---|---|
| 1 | 1 | Section 9 table: 8 rows x 9 cells (family, trained on, 3 validation pairs, public, AUC, the two differences) | public_vs_validation.csv by cid, rounded by script | as printed | identical after rounding (4 and 3 decimals; public 9 decimals; AUC 4 decimals) | PASS |
| 2 | 1 | Public 1 − RMSE of the 8 candidates | `- H2` lines, LEDGER.md lines 39-54 | 0.650029874 ... 0.679822677 | identical | PASS |
| 3 | 1 | Public RMSE and AUC in the log entries (c01, c02 in log-archive; c03-c07, c00 in LEDGER Log) | log-archive.md lines 14 and 16; LEDGER.md lines 58, 62, 66 | AUC 0.5062, 0.5155, 0.5433, 0.5005, 0.4948, 0.5026, 0.5000, 0.5105 | 0.506188888, 0.515488888, 0.543266666, 0.500533333, 0.4948, 0.5026, 0.5, 0.510466666; 1 − RMSE = public for all 8 (largest difference 1e-9, from the 9-decimal rounding of the page) | PASS |
| 4 | 1 | public minus benchmark, recomputed | 0.753867825 subtracted | -0.1038 ... 0.0350 | identical | PASS |
| 5 | 1 | validation (v8) minus public, recomputed | pvv csv | 0.2245 ... -0.2379 | identical | PASS |
| 6 | 1 | twin values against a second table | twin_validation.csv (v6, v7, v8, set A mean) | as section 9 | identical for the 7 model rows (c00 is not in twin_validation.csv) | PASS |
| 7 | 2 | "Uploaded model candidates: 7" | pvv without c00; public_summary.json `uploaded_models` | 7 | 7 | PASS |
| 8 | 2 | "above the benchmark row: 0" | pvv; summary `models_above_benchmark` | 0 | 0 | PASS |
| 9 | 2 | public range of models | pvv | 0.6500 to 0.6866 | 0.650029874 to 0.686611885 | PASS |
| 10 | 2 | public AUC range of models | pvv | 0.495 to 0.543 | 0.4948 to 0.543266666 | PASS |
| 11 | 2 | twin v8 range | pvv | 0.8169 to 0.8883 | 0.816882564 to 0.888306808 | PASS |
| 12 | 2 | twin v8 AUC range | pvv | 0.913 to 0.968 | 0.91315404 to 0.968437551 | PASS |
| 13 | 2 | constant's share | candidates/c00-constant/card.yaml `infer_cmd` (`--share 0.1 --score 0.5`); summary `constant_share` | 0.1 | 0.1 | PASS |
| 14 | 2 | "a constant has an AUC of one half" | card `--score 0.5`; log: Score Added Vessel 0.5 | 0.500 | 0.5 | PASS |
| 15 | 2 | constant public | H2 line; summary | 0.7889 | 0.788895253 | PASS |
| 16 | 2 | constant above the benchmark row | summary `constant_minus_benchmark` | above | +0.0350 | PASS |
| 17 | 2 | "above all 7 uploaded models" | pvv; summary `models_above_constant` = 0 | 7 | all 7 below 0.788895253 | PASS |
| 18 | 2 | constant validation on v8 | pvv; summary `constant_validation` | 0.5510 | 0.550973794 | PASS |
| 19 | 2 | "far below every twin" | pvv | far below | lowest model twin on v8 is 0.8169, 0.2659 above | PASS |
| 20 | 2 | upload time of the latest uploads | LEDGER.md line 66 ("ราว 08:56 UTC"); pc1_timeline.csv | 2026-12-11 08:56 UTC | 08:56 | PASS |
| 21 | 2 | "ledger lines recorded at 2026-12-11T12:04:04Z" | `git log` aa0328d; LEDGER.md line 66 | 12:04:04Z | commit 2026-12-11T12:04:04Z; ledger text says 12:05 UTC | PASS on git; see W3 |
| 22 | 2 | held-out design committed | `git log` c6b234a | 2026-12-11T10:12:21Z | 2026-12-11T10:12:21Z | PASS |
| 23 | 2 | candidates without an upload line | `ls candidates/` (9 folders) minus the 8 H2 lines; sources.json | c08-ens-gbdt-v6mix-s5 | c08-ens-gbdt-v6mix-s5 | PASS |
| 24 | 2 | "Every candidate with an upload line ... at the time of the snapshot" | sources.json ledger/log-archive SHA-256 against the files now | 8 rows | SHA-256 of both files equal the snapshot; no ledger commit after aa0328d; 8 uploads | PASS |
| 25 | 3 | concordant/discordant pairs, v6-mix | recomputed from pvv (7 models, 21 pairs) | 10 / 11 / 0 | 10 / 11 / 0 | PASS |
| 26 | 3 | v7-relchan | recomputed | 12 / 9 / 0 | 12 / 9 / 0 | PASS |
| 27 | 3 | v8-mix-relchan | recomputed | 13 / 8 / 0 | 13 / 8 / 0 | PASS |
| 28 | 3 | mean of set A | recomputed from `validation_set_a_mean_one_minus_rmse` | 9 / 12 / 0 | 9 / 12 / 0 | PASS |
| 29 | 3 | rank_agreement.csv equals the table | rank_agreement.csv | as printed | identical | PASS |
| 30 | 4 | gap table: 6 rows (explanation, status, evidence, source) | gap_explanations.csv | as printed | identical text | PASS |
| 31 | 4 | set-B row values | pvv: c05, c06 public; best earlier c04 | 0.670 to 0.673 (best 0.686611885) | 0.670460021, 0.672549878; c04 0.686611885 is the best of c01-c04 | PASS |
| 32 | 4 | set-B row "public AUC still near one half" | pvv | near one half | 0.4948, 0.5026 | PASS |
| 33 | 4 | minute_shuffle AUC range of twins | contrast_probe_mean.csv, the 8 twin rows | 0.893 to 0.977 | 0.893130978 to 0.977239369 | PASS |
| 34 | 4 | bg_minute_jitter_6, tree twins, single family | c04, c05, c06 | 0.490 to 0.682 | 0.682389, 0.490247, 0.570816 | PASS |
| 35 | 4 | bg_minute_jitter_6, network twins | c01, c02, c03 | 0.901 to 0.939 | 0.938590, 0.930417, 0.900584 | PASS |
| 36 | 4 | public AUC of uploaded network candidates | pvv c01, c02, c03 | 0.506 to 0.543 | 0.506188888 to 0.543266666 | PASS |
| 37 | 4 | bg_minute_jitter_6 values column | contrast_probe_mean (all 8 twins) | 0.490 to 0.939 | 0.490247312 to 0.938590209 | PASS |
| 38 | 4 | flat_matched_addition AUC | contrast_probe_mean | 0.344 to 0.529 | 0.343747975 to 0.529223949 | PASS |
| 39 | 4 | flat_matched_addition 1 − RMSE | contrast_probe_mean | 0.4954 to 0.5584 | 0.495435411 to 0.55836216 | PASS |
| 40 | 4 | best constant of perturbed sets | contrast_probe_mean `best_constant` | 0.6302 | 0.63023943 | PASS |
| 41 | 4 | "every twin has an AUC near or below one half" | contrast_probe_mean | near or below 0.5 | max 0.529 | PASS |
| 42 | 5 | 13 timeline rows, every cell | pc1_timeline.csv | as printed | identical | PASS |
| 43 | 5 | commit times in UTC (c92f298, 04525fe, 147bfa9, 33c5c78, daa3684, 61bb33c, 985cc31, a1b0b30, e8bb2b1, aa0328d, c6b234a) | `TZ=UTC git log --date=iso-strict-local` | as printed | all 11 identical | PASS |
| 44 | 5 | c92f298 content | git show --stat | records c01 upload | message "H2 upload of c01-nn-v6mix"; LEDGER.md only | PASS |
| 45 | 5 | 04525fe content | git show | c03, c04 | H2 c03, c04 | PASS |
| 46 | 5 | 147bfa9 holds plan-change files; DECISIONS gains D-101 to D-104 | git show (new `### D-` headings) | D-101 to D-104 | new headings D-101, D-102, D-103, D-104 (D-002 heading edited); also FACTS, prompts, QUESTION-U2 | PASS |
| 47 | 5 | 33c5c78 gains D-026 to D-029 | git show | D-026 to D-029 | new headings D-026 to D-029 | PASS |
| 48 | 5 | daa3684 files | git show --stat | two variants-b yaml files | those two plus a test file | PASS |
| 49 | 5 | 61bb33c | git show --stat | val-b MANIFEST.sha256 | MANIFEST.sha256 and build.json | PASS |
| 50 | 5 | 985cc31 holds review file and ledger line | git show | review file and ledger line | `chain/gates/01b-sim-b-review-1.md`; ledger `+ S1b review: PASS 2026-12-10` | PASS |
| 51 | 5 | pc1_approved date, u2 13:00, s1b date | LEDGER gate lines; sources.json gate_events | 2026-12-09; 2026-12-09 13:00; 2026-12-10 | identical | PASS |
| 52 | 5 | public_scores_before_pc1 time | LEDGER line 58 ("ราว 04:20 UTC") | 04:20 | 04:20 | PASS |
| 53 | 5 | first_set_b_upload time; e8bb2b1 | LEDGER line 62 ("ราว 11:05 UTC"); git | 11:05; 11:16:24Z | identical | PASS |
| 54 | 5 | later_uploads row (08:56; aa0328d 12:04:04Z; c00 0.788895253, c07 0.679822677) | LEDGER 53, 54, 66; git | as printed | identical; aa0328d changes LEDGER.md and log-archive.md | PASS |
| 55 | 5 | evidence_design_declared (c6b234a gains D-036) | git show | D-036 | new heading D-036 | PASS |
| 56 | 5 | full-timestamp rows in time order | table | in order | 12-08 15:39 < 12-09 04:20 < 13:00 < 16:20:45 < 16:42:37 < 16:43:00 < 17:09:02 < 12-10 10:27:09 < 11:05 < 12-11 08:56 < 10:12:21 | PASS |
| 57 | 5 | "declared, committed and frozen before any model was trained on them" | timeline | before | freeze 2026-12-09T17:09:02Z, first set-B training 2026-12-10T10:27:09Z | PASS (training time from the csv only, see unchecked) |
| 58 | 5 | freeze check sentence (0, 0, none, 1a405c4 2026-12-08T11:21:02Z, 0) | variants_frozen_check.json; `git log -- configs/variants configs/variants-b` | as printed | json identical; git: only daa3684 (16:43:00, before 61bb33c), 0767a4c (11:19:35) and 027d88b (10:53:29), both before 1a405c4 (11:21:02); 1a405c4 time confirmed in git; nothing after aa0328d | PASS |
| 59 | 5 | outcome table (8 rows incl. c08 n/a) | d102_outcome.csv | as printed | identical after rounding; c08 public empty | PASS |
| 60 | 5 | outcome sentence | d102_outcome.csv | no higher than best earlier; AUC near one half | c05 0.6705, c06 0.6725 < c04 0.6866; AUC 0.4948, 0.5026 | PASS |
| 61 | 6 | section 11: twins below the benchmark row and below the constant, public AUC near one half | public_summary.json, pvv | as stated | models_above_benchmark 0, models_above_constant 0, AUC 0.4948 to 0.5433 | PASS on values; see W2 |
| 62 | 6 | section 11: "score high on every frozen validation set" | twin_validation.csv (8 variants, model rows) | high | lowest per-variant 1 − RMSE of a model twin is 0.7674 (c02, v7-relchan); lowest AUC over sets 0.869 | PASS (judgement on "high") |
| 63 | 6 | figure description: constant 0.79, models 0.65 to 0.69, validation 0.82 to 0.89, AUC public 0.49 to 0.54, validation 0.91 to 0.97, one row per uploaded model, ranges over three variants | public_summary.json, pvv, the PNG | as printed | 0.788895253; 0.6500 to 0.6866; 0.8169 to 0.8883; 0.4948 to 0.5433; 0.9132 to 0.9684; PNG has 7 rows c01 to c07 and a legend "range over v6-mix, v7-relchan, v8-mix-relchan" | PASS; see W5 |
| 64 | 7 | benchmark not called a constant | sections 9, 10, 11, 13 | "benchmark row" throughout | never called a constant | PASS |

## Wording points (no number is wrong)

W1, low to moderate weight. Section 10, row `first_public_score`: "First public scores of uploaded candidates are known | 2026-12-08 15:39 | ... | c01-nn-v6mix public 0.650029874; c02-nn-v4prior public 0.653424844". The log-archive entry (line 14) says the session read the submissions page at 15:39 UTC, found one entry (c01), and that c02 had not yet appeared. The upload of c02 is a later entry (line 16) with no time, and `public_scores.csv` has no time for c02. Commit c92f298 records c01 only. So at 15:39 only c01's score was known. Suggestion: "c01-nn-v6mix public 0.650029874 (read at 15:39); c02-nn-v4prior public 0.653424844 (later the same day, time not recorded)".

W2, low weight. Section 11: "twins that score high on every frozen validation set score below the benchmark row of the leaderboard and below a constant share ... with a public AUC near one half". In this document a twin is the copy retrained on the training split, and it is never uploaded. The public scores belong to the uploaded candidates, so the sentence gives public scores to the twins. Suggestion: "candidates whose twins score high on every frozen validation set score below ...".

W3, low weight. Section 9: "ledger lines recorded at 2026-12-11T12:04:04Z". This is the commit time of aa0328d (verified in git). The ledger's own log entry (LEDGER.md line 66) and its Current state (line 25) say the H2 lines were recorded at 12:05 UTC. The two sources differ by under a minute. The document follows git, which is the more exact source. Also, the sentence lists the events out of time order (08:56, 12:04, then 10:12), although it is headed "Order of the latest events". The times themselves are correct.

W4, low weight. Section 9: "they change the tables of sections 9 and 10 only". Read literally ("tables"), this holds. But the same refresh also changed prose in section 9, the sentence of section 11, the description in section 13 and the figure `fig_public_vs_validation` itself, which the reader may not take from "only".

W5, very low weight (a note). Section 13: "every validation score (0.82 to 0.89) above [both lines]" is true of the diamonds (v8-mix-relchan). In the PNG, the grey range bar of c02 starts at 0.7674 (v7-relchan) and crosses the dashed constant line at 0.789. The sentence names the diamond values, so it is not false.

## Not checked

- `public_scores.csv` `reported_time_utc` "15:39" for c01: this is the time the page was read, not the upload time. I verified it as a reading time only.
- `trained_utc` of c05 and c06 (2026-12-10T10:27:09Z, 10:29:59Z) and whether a1b0b30 is the code state they were trained from. These are in the candidate cards of c05 and c06, which I was told not to read.
- The constant's validation values (0.5516, 0.5723, 0.5510). The only sources I read are pvv and public_summary.json, and c00 is not in twin_validation.csv.
- "mean of set A (12 sets)": the set count, and the per-set means behind it.
- FACTS F-42 (benchmark 0.753867825). I took it from pvv and public_summary.json, not from FACTS.md.
- Section 10 prose: that the hypothesis "come[s] from the organisers' published statements and from physics, not from the scored data or from public scores". I did not read DECISIONS D-102 or the organiser statements.
- Gap rows 1 and 2 (ledger 2026-12-08, reports/s2_r2.md, D-023). I checked them against gap_explanations.csv only, not their underlying sources.
- Whether the D-036 design was declared "before its model was trained". I did not look up the training time of the held-out model.
