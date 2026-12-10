# S2.3 round plan (modelling round 3, first round after PC1)

Written at the start check, 2026-12-10 09:17 UTC. Approved plan: Claude plan file of this session
(copied in spirit here; the chain record is this file, the handoff and the gate report).

## Start check
1. Ledger line "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" present;
   committed on main as written by the reviewer at 985cc31.
2. ./run python -m vnoise.checks candidates -> c00-constant, c01-nn-v6mix, c02-nn-v4prior,
   c03-nnrel-v6mix, c04-gbdt-v6mix PASS (scratch/s2r3/start_candidates.txt);
   ./run pytest -q -> 467 passed (scratch/s2r3/start_pytest.txt).
   The ledger already holds "S2.2 script gate: PASS 2026-12-09", so no new line (prompt: "ถ้ายังไม่มี").
3. Upload lines (I6): c01 0.650029874, c02 0.653424844, c03 0.664866347, c04 0.686611885;
   c00-constant not uploaded.
4. Quota (F-15, F-16) at 2026-12-10 09:17 UTC: none used on 10 Dec UTC; remaining 8 =
   2 (10 Dec UTC) + 2 (11 Dec) + 2 (12 Dec) + 2 (13 Dec until 11:30 UTC).
   The Zindi submit page showed a later close time in browser time (ledger); F-16 is kept.

## Round number and ids
- n = 3 (chain/handoffs/02-model-r1.md and -r2.md exist); candidates c05 and c06.
- Cap: 2 candidates (this round runs on 10 Dec 2026, Thai time).

## Method (to be declared as D-030 before any training)
- Leave-one-variant-out table (D-103) for gbdt-hgb (full budget) and nn-tfmixer-rel (1,000 of 5,000 steps).
- Held-out h: v7-relchan, v1-base, v2-trajectory, v3-channel, v4-prior, v5-data.
- Family F = higher LOVO mean at its own lambda*.
- Pair (user's choice): c05 = F on v7-relchan; c06 = F on v6-mix unless lambda*_F = 1.0, then F on v8-mix-relchan.

## Budget
- At most 60 minutes per training, 4 hours in total including the LOVO runs.
