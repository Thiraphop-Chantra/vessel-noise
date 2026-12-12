# S2.5 round plan (modelling round 5, third round after PC1)

Written at the start check, 2026-12-12 06:10 UTC (13:10 Thai time). The chain record is this
file, the handoff `chain/handoffs/02-model-r5.md` and the gate report
`chain/gates/02-model-r5-report.md`.

## Before the start check
0. The pasted prompt asked to commit `chain/LEDGER.md` and `chain/gates/01b-sim-b-review-1.md`
   as the reviewer of S1b wrote them. Both were committed in round 3 (985cc31, "docs(gates): S1b
   review 1 PASS and its ledger line") and the working tree on `main` was clean, so there was
   nothing to commit.

## Start check
1. Line "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" is present.
2. ./run python -m vnoise.checks candidates -> c00-constant, c01-nn-v6mix, c02-nn-v4prior,
   c03-nnrel-v6mix, c04-gbdt-v6mix, c05-gbdt-v7relchan, c06-gbdt-v8mixrel,
   c07-ens-nnrel-gbdt-v6mix, c08-ens-gbdt-v6mix-s5 PASS, exit 0
   (scratch/s2r5/start_candidates.txt); ./run pytest -q -> 655 passed, exit 0
   (scratch/s2r5/start_pytest.txt). The verdict line of the previous round already exists
   ("S2.4 script gate: PASS 2026-12-11", written by the start check of W1), so no line is added.
3. Upload lines (I6): c01 0.650029874, c02 0.653424844, c03 0.664866347, c04 0.686611885,
   c05 0.670460021, c06 0.672549878, c00-constant 0.788895253, c07 0.679822677.
   c08-ens-gbdt-v6mix-s5 has no upload line, so it counts as not uploaded.
4. Quota (F-15, F-16) at 2026-12-12 06:10 UTC: 8 of 200 used (two each on 8, 9, 10 and 11 Dec
   UTC); none on 12 Dec UTC. Remaining 4 = 2 (12 Dec UTC, until 00:00 UTC of 13 Dec = 07:00 Thai
   time) + 2 (13 Dec UTC, until the upload close at 11:30 UTC = 18:30 Thai time).

## Round number, ids and cap
- n = 5 (chain/handoffs/02-model-r1.md to -r4.md exist).
- Cap: 4 candidates (this round runs on 12 Dec 2026, Thai time).
- No new candidate id is used: the round builds no new candidate (see below).

## Opening condition and the user's choice
- D-105 item 1 and RUN.md open S2.5 only when c07 or c08 scores about 0.01 above c04
  (0.686611885) on the public board. c07 scored 0.679822677 (below c04) and c08 has no upload
  line, so the condition is not met. The user opened the round with the S2 prompt.
- The session asked the user in chat (2026-12-12, before any work of the round) how many new
  candidates the round should build, with the options "c08 only (recommended)", "c08 + 1-3 new
  tree models" and "c08 + networks (full budget)". The user chose "c08 อย่างเดียว (แนะนำ)".

## Method (to be declared as D-042 before the report is written)
- No model is trained. The round proposes the declared and complete candidate c08 (D-035): the
  5-seed extension of the gbdt-hgb recipe of c04, the model with the highest public score.
- The round report `reports/s2_r5.md` is generated with `vnoise.train_lovo report` from the
  evaluation folders of rounds 1 to 4 (no new evaluation): the three tables of leave-one-variant-out
  already committed, c08's twin as the round's twin, every earlier twin as reference, C6 (c)
  against the twin of c07 (best candidate after PC1 on v8-mix-relchan: period >= 0.8726,
  station >= 0.8721).
- C6 (c) for c08 is expected not to be met (0.8657 and 0.8637); the gate report gives the reason
  from the public scores under D-002 (c08 extends c04, the best model on the public board; c07, the
  reference, scored lower than c04).
- D-104 status for the gate report: models above 0.753867825 = 0 of 7; c00-constant is already
  uploaded, so no 13 Dec quota is reserved for it.

## Budget
- Training: none. Evaluation: none (the report reads stored evaluations).
- Checks C1 to C8 on the branch and again on main after the merge.
