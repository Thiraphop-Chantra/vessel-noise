# PLAN-STATE — chain-planner (Zindi Underwater Vessel Noise Challenge)

Updated: 2026-12-07 17:15 UTC (2026-12-08 00:15 ICT). Invocation language: Thai. Surface: claude_ai_chat (checked).
Skill dir: /root/.claude/skills/synced/f164da4a-98dd-44ac-925e-b54eb8cc45d4_a3124774-ba29-45a7-97d8-e670d3cd69f7/chain-planner
Workspace: /home/claude/vessel-noise-chain (drafts/, bundle/)

## Step status
- [x] 1 Intake (Info, Data, Leaderboard, Team, Submissions, discussion rulings read via Claude in Chrome)
- [x] 2 Provisional decision: CHAIN (multi-day, pause/resume; 3+ check types: LB score / reproducible code / write-up PDF; human gates at every upload)
- [ ] 3 Questions asked (one batch) -> waiting
- [ ] 4 Decision stated
- [ ] 6 Chain: spec, tiers, stages, rules, per-stage drafts, context plan, checkpoints
- [ ] 7 Wording loop with model-prompt-writer (one prompt at a time)
- [ ] 8 Assemble run document + starter files
- [ ] 9 Pre-delivery check -> drafts/pre-delivery-check.md

## User request (verbatim essentials)
- URL: https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge
- "/chain-planner ใช้ได้ทั้ง claude chat cluade mode research claude code ใช้ opus5.5 หรือ fable5.2 max ทำยังไงก็ได้ให้ชนะ"
- "นายสามารใช้ cluade in chome เพื่อเข้สเว็ปที่ฉัน login หรือ dowload ข้อมูลต่าง ๆ มาดูได้ทั้งหมด"
- Environments stated: Claude chat, Claude Research mode, Claude Code. Models stated: Opus 5.5 or Fable 5.2 ("max").
- Goal: win the competition.

## Account state (observed 2026-12-07 ~17:00 UTC)
- Logged in on zindi.world in user's Chrome. Solo (no team). Submissions used: 0 / 200.
- Public LB top: 1) 0.996142132 2) 0.99561826 3) 0.995009142 ... 10) 0.993689619; 20) 0.983333; 50) 0.956514; Benchmark 0.753867825. 1650 joined / 938 active.

## Competition facts (source: Info + Data tabs)
- Task: per 15-min window (15 minute positions x 25 deci-decade third-octave bands, centres ~31.6 Hz..7.94 kHz, dB, blanks = missing not silence), predict share_added_vessel (fraction of total measured energy contributed by the controlled added vessel-passage reference; sums over same observed minute-band cells, linear energy units) and score_added_vessel (evidence score, diagnostic ROC AUC only).
- Score = 1 - RMSE on share_added_vessel; each window equal. Public ~30%, private ~70%.
- Test.csv: 1,500 windows; columns ID + 375 features named like m01_TOL_31.6; random order; no station/timestamps/AIS; background periods used for test excluded from training release.
- Train: South_African_Real_Acoustics.zip (90.5 MB): 1,715,779 unlabelled records, ten sites, ~1-min resolution; one Parquet per site in acoustics/; stations.csv, recorders.csv, DATA_DICTIONARY.md; columns: site/recorder ids, t, dur, TOL_<freq>, quality flags. No labels. No synthetic training set.
- Other files: maritime_starter_notebook.ipynb (10.5 KB), sample_submission.csv (48.4 KB; Data tab text also calls it SampleSubmission.csv), Maritime_Research_Writeup_Template.docx, Maritime_Research_Writeup_Overleaf.zip.
- Test additions derive from recorded vessel passages (starter notebook names VTUAD-rebuilt v1.3.2, Zenodo 10.5281/zenodo.23037895, CC BY 4.0, ONC-derived); references from smaller craft and larger ships; reference may include ambient sound of its original recording; some windows have no addition (target 0).
- External data allowed if declared on the discussion board (source URLs, versions, preprocessing, access, licences): ONC, HearMyShip named; VTUAD v1.3.2 confirmed by staff.
- Limits: 2 submissions per day (reset 00:00 UTC), 200 overall. Choose 2 submissions for private LB.
- Deadlines: prediction uploads close 11:30 UTC on 13 December 2026; select two final submissions before 12:00 UTC same day; write-up PDF + runnable code by 11:30 UTC on 13 December 2026. Reveal 29 Jan 2027.
- Prizes: 1st $1,500 + ChangeNOW Summit 2027 invitation; 2nd $1,000; 3rd $500; best write-up 2 x $1,000 (independent of LB; same participant eligible for both).
- Rules: open-source languages/tools only; no paid services needed to run/reproduce; AutoML not permitted; pretrained models only if openly available; custom packages in notebook not accepted; seeds set; top 10 private LB code review within 48 h (must reproduce score; report training hardware/time, inference runtime, peak memory, model size; declare splits, preprocessing, seeds, nondeterminism); probabilities not to be thresholded/rounded; data leaks or practices compromising value can disqualify.
- Write-up: PDF 4-6 pages (up to 10), figures/tables count, references + brief appendix excluded; A4, one column, ~3 cm margins, 10-11 pt serif, near-single spacing, bold black headings; held-out SA stations or periods; baseline (received energy or other simple acoustic baseline); uncertainty accounting for repeated observations; pressure map (relative acoustic activity unless calibrated); failures; interpretability a plus; runnable code/notebook separate, <=10 MB per file, dependency versions + instructions; list external datasets with sources, versions, licences. Submitted via form (link on Info page).

## Staff rulings (discussion board; IDs = thread numbers)
- R1 #35368 (20 Oct): Test.csv inference-only. Excludes tuning generators against test distributions and adversarial-validation classifiers on test rows, even for diagnostics. Constant baselines allowed; reconstructing hidden targets or calibrating against test data is not.
- R2 #35370 (20 Oct): VTUAD (rebuilt) v1.3.2 audio permitted with CC BY 4.0 attribution (authors + ONC) and source declaration. Fixed global scaling coefficient allowed but calibrated on own training/validation data. Leaderboard probing for hidden targets prohibited.
- R3 #36407 (24 Nov): Do NOT match a test window to released recordings to identify or reconstruct its original background or added passage. Train on permitted declared data and apply a fixed prediction procedure to each window. Global scale/blend weights from own validation. May compare public scores for complete, compliant submissions when selecting final entries. Code review checks compliance + reproducibility.
- R4 #36366 (24 Nov): After validation, final model may be trained on all declared VTUAD v1.3.2 clips (report the validation split, attribution). Fixed similarity feature allowed if it does not identify or reconstruct a test window's original source; do not fit individual clips to recover the hidden passage. Compare complete compliant submissions by public score for final selection; calibration and blend weights on own validation.
- R5 #36438 (24 Nov): Numerator = energy of the controlled passage-reference addition in the mixture; reference may include ambient sound; both sums over same observed minute-band cells in linear energy. Target does not assume a fixed passage duration. Test generation settings are private.
- R6 #36195 (24 Nov): uploads close 11:30 UTC 13 Dec; final selection before 12:00 UTC; both prizes possible for same participant. (AI-coding-assistant sub-question NOT answered in this challenge.)
- R7 #36281 / #36420 (20-24 Nov): write-up form + deadline; two awards of US$1,000 each; no automated write-up score; site-level map acceptable; label uncalibrated estimates as relative acoustic activity; show observed signals supporting model/proxy on held-out SA sites or periods, with baseline and uncertainty.
- R8 TelcoRetrieve #36028 (16 Nov; a DIFFERENT Zindi challenge, staff meganomaly): paid-tools restriction applies to tools needed to run/reproduce the solution, not AI assistants used in development. AI coding assistants/agents (incl. paid, e.g. Claude) permitted provided: you review, understand and take responsibility for all AI-generated code; final solution complies with rules; submitted pipeline fully reproducible without paid services/external APIs/the agent; AutoML restrictions respected.
- R9 #35420 (20-21 Oct): daily quota resets 00:00 UTC; intent = thoughtful submissions backed by local validation, not leaderboard probing.
- Unanswered by staff (treat as NOT permitted unless answered): using 0.1 dB export precision (#35929); simulator settings inferred from Test inputs (#36503); choosing among pre-declared simulator variants by public score (#35693/#36732; closest ruling = R3/R4 "compare complete, compliant submissions").

## Community facts (participants' declarations; not official)
- VTUAD v1.3.2 files commonly used: vtuad_strict_wav_vessel.zip.part01-03 (3 x 1.2 GB), vtuad_strict_wav_background.zip (926 MB), metadata.csv, registry_anonymized.csv (hull_id for grouping), vtuad_wraparound_splice_clips_v1.csv (167 clips). 525 strict recordings = 509 vessel + 16 background; 32 kHz mono; ~56 h; record total 40.9 GB. Newer v1.3.3 = Zenodo 23773305.
- Starter notebook reference conversion (as described by participants): 2-s Hann periodograms -> 25 deci-decade bands -> linear mean over complete minutes; uncalibrated.
- Organisers said they "varied the time trajectory, relative channel and energy" (quoted by participants).
- HearMyShip: ScienceDB 10.57760/sciencedb.13099 V1 CC0; ~20-s CPA WAVs via https://hearmyship.fer.hr/ ; third-octave tables.
- Scores >0.99 were attributed by participants to retrieval/matching (ruled out by R3 on 24 Nov) and/or inferred generator settings; compliant ceiling unknown.

## Open decisions for the user (step 3)
Q1 where Claude Code stages run; Q2 scope (LB + write-up?); Q3 daily availability.
Defaults if unanswered: local Claude Code on user's computer; both prizes; two rounds per day.

## Answers from the user (2026-12-07 ~17:20 UTC, via question card)
- A1 Code stages run in: Claude Code on the user's own machine.
- A2 Prizes targeted: both (leaderboard + research write-up).
- A3 Availability 8-13 Dec: free almost all day -> finer stages, quick redirects.
- A4 Hardware: "Max book air m5" = MacBook Air, Apple M5 (macOS arm64; device name thiraphops-macbook-air-local). No NVIDIA GPU; PyTorch MPS possible; fanless -> keep training light.

## Intake additions (files downloaded via Chrome to ~/Downloads, access granted 17:50 UTC)
- /Users/thiraphopchantra/Downloads: South_African_Real_Acoustics.zip (94,916,719 B), maritime_starter_notebook.ipynb (10,782 B), Test.csv (2,829,614 B), sample_submission.csv (49,541 B), Maritime_Research_Writeup_Template.docx (40,668 B), Maritime_Research_Writeup_Overleaf.zip (4,466 B).
- Starter notebook: loads "SampleSubmission.csv" (actual file name sample_submission.csv); constant baseline 0.1/0.5; attribution cell: "audio was converted into minute-level frequency-band energy summaries; absolute digital gain was discarded; time trajectories, relative acoustic channel and energy were varied before combination with measured South African backgrounds"; reference conversion minute_band_power(samples, sample_rate_hz): non-overlapping 2-s segments, mean removed, one-sided PSD with Hann window (scipy.signal.periodogram, scaling="density"), band = [centre/10^0.05, centre*10^0.05), centres 10^(1.5+0.1k) k=0..24, sum*df, bands above fs/2 -> NaN, mean of 30 segments per complete minute, trailing incomplete minute dropped.
- SA zip: README.md, DATA_DICTIONARY.md, SHA256SUMS.txt, stations.csv, recorders.csv, acoustics/{01_Richards_Bay,02_Durban,03_Cape_Recife,04_Bird_Island,05_St_Croix_Island,06_Riy_Banks,07_St_Francis,09_Fish_Hoek,10_Sea_Point,13_Saldhana_Bay}.parquet. 74 columns: site, recorder, station_token, sample_rate_hz, file_kind, src_file, file_date, t (timestamp ms), dur (float), 62 TOL_* (0.8 Hz..288 kHz), qc_duration_ge55, qc_25band_finite, qc_25band_spread_ge6. 25 common bands TOL_31.6..TOL_7943.3 finite in released rows; values float32 at 0.1 dB steps; Richards Bay = 1,001,174 of 1,715,779 rows; README: withheld research stations and protected test-background periods are NOT in the package (test may include unseen stations).
- Test.csv header checked only (ID + 375 columns m01_TOL_31.6 .. m15_TOL_7943.3; 1,500 rows). No test value statistics computed (test firewall).

## Decision (step 4)
CHAIN. Reasons: must pause/resume across 6 days under a 2-per-UTC-day upload quota; deliverables need different checks (predictions file, reproducible code, write-up PDF, public declaration); human decisions midway (each upload, public posts, final selection).

## Chain map (draft v1)
R0 research brief (chat Research mode, Opus 5.5) || S0 setup+data (Claude Code, Fable 5.2) -> S1 simulator+validation harness -> [reviewer G1, Opus 5.5] -> S2 baselines+first models+candidates -> H upload -> S3 improvement rounds (x up to 4, same prompt) -> W1 real-data evidence -> W2 write-up PDF -> [reviewer GW] -> S5 repro package + final selection brief -> H final selection / form.
Producers: Fable 5.2 (max effort) in Claude Code on the Mac. Reviewers: Opus 5.5 fresh session. Prompts to word: RULES, R0, S0, S1, S2, S3, W1, W2, S5, REVIEW, FIX.

## Progress (2026-12-07 ~19:00 UTC)
- Starter files written in bundle/: SPEC.md, chain/{FACTS,LEDGER,DECISIONS}.md, chain/templates/*.
- Drafts written and draft-level pre-delivery check applied (file ownership fixed: checks package per stage, predict module, tests per stage; S1 C10 added): drafts/{RULES,R0,S0,S1,S2,W1,W2,S5,REVIEW,FIX}.md
- Human checkpoints: H0 approve; H1 post declaration (after S0); H2 upload per round; H3 submit write-up form (after W2 review PASS); H4 final selection (after S5).
- Wording loop order: RULES(Fable 5.2 @ Claude Code, CLAUDE.md) -> R0(Opus 5.5 @ Claude chat Research) -> S0 -> S1 -> S2 -> W1 -> W2 -> S5 (Fable 5.2 @ Claude Code) -> REVIEW(Opus 5.5 @ Claude Code) -> FIX(Fable 5.2 @ Claude Code).
- Wording done: (none yet)
- After wording: build chain/prompts/<ID>.md + RUN.md from drafts/<ID>.reply.md by script; write CLAUDE.md; PROMPT-LOG.md; copy bundle to ~/Downloads/vessel-noise (device); pre-delivery check file; deliver.
- Wording done: RULES
- Wording done: R0
- Wording done: S0
- Wording done: S1
- Wording done: S2
- Wording done: W1
- Wording done: W2
- Wording done: S5
- Wording done: REVIEW
- Wording done: FIX (all 10 prompts worded)
- Step 8 assembled RUN.md (build_run.py). Step 9 check found 3 wording fixes -> re-running loops for RULES (subagent line vs workflow final review), S0 and FIX (stop lists are additions to chain rules, not "only"). Also to do: Thai headings in RUN.md, heading glosses in SPEC/templates, defaults line in RUN §1, device copy to ~/Downloads/vessel-noise, pre-delivery-check.md.
- Step 9 done: drafts/pre-delivery-check.md (13/13 after fixes). RUN.md rebuilt. Remaining: copy bundle to ~/Downloads/vessel-noise (+ data/raw/zindi copies via device_bash), send RUN.md + zip to user, final message.
