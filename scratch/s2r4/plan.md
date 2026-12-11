# S2.4 round plan (modelling round 4, second round after PC1)

Written at the start check, 2026-12-11 07:55 UTC. Approved plan: the Claude plan file of this
session (approved by the user in plan mode); the chain record is this file, the handoff and
the gate report.

## Start check
0. The reviewer's files of S1b were committed in round 3 (985cc31); the working tree was clean,
   so there was nothing to commit before the start check.
1. Line "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" is present.
2. ./run python -m vnoise.checks candidates -> c00-constant, c01-nn-v6mix, c02-nn-v4prior,
   c03-nnrel-v6mix, c04-gbdt-v6mix, c05-gbdt-v7relchan, c06-gbdt-v8mixrel PASS
   (scratch/s2r4/start_candidates.txt); ./run pytest -q -> 504 passed
   (scratch/s2r4/start_pytest.txt). Verdict line "S2.3 script gate: PASS 2026-12-11" added.
3. Upload lines (I6): c01 0.650029874, c02 0.653424844, c03 0.664866347, c04 0.686611885,
   c05 0.670460021, c06 0.672549878; c00-constant has no upload line, so it counts as not uploaded.
4. Quota (F-15, F-16) at 2026-12-11 07:55 UTC: 6 used (two each on 8, 9 and 10 Dec UTC), none on
   11 Dec UTC; remaining 6 = 2 (11 Dec UTC) + 2 (12 Dec) + 2 (13 Dec until 11:30 UTC).
   The close time of F-16 is kept (the submit page showed a later one, see the log of round 3).

## Round number and ids
- n = 4 (chain/handoffs/02-model-r1.md, -r2.md and -r3.md exist); candidates c07 and c08.
- Cap: 2 candidates (this round runs on 11 Dec 2026, Thai time).

## Exploration during planning (read-only; nothing trained, nothing written, no scored window read)
- Stored twin predictions on the 16 frozen sets: the equal-weight mean of the twins of the
  nn-tfmixer-rel and gbdt-hgb recipes on v6-mix scores 0.9082 against 0.9033 and 0.8884; the mean
  of the three gbdt-hgb twins (v6-mix, v7-relchan, v8-mix-relchan) scores 0.8902 against 0.8887 for
  the best single one.
- Inference of five stored twins on perturbed copies of v6-mix/period and v6-mix/station: an
  addition that is constant over the 15 minutes and has the spectral shape of the window's
  background takes every family to AUC 0.34-0.52 and 1 - RMSE 0.49-0.55 (constant 0.63); shuffled
  minutes, background minute jitter up to 6 dB and a constant addition with the clip's own
  spectrum do not. To be reproduced by scratch/s2r4/contrast_probe.py.

## The user's choices in planning (2026-12-11)
- Pair of the round: "two families + 5 seeds".
- Upload order to propose in the gate report: c00-constant today.

## Method (to be declared as D-033 before any training or table of the round)
- An ensemble is a run whose record lists member models; its share is the equal-weight mean of
  the members' raw shares, shrunk as D-103 with its own lambda and prior mean; its score is the
  unshrunk mean share.
- c07 = nn-tfmixer-rel on v6-mix seed 1 + gbdt-hgb on v6-mix seed 1 (the weights already trained
  under D-024 and D-025; no new training). lambda from a new table of the two-family mean built
  from the table models of round 3 (network members at the reduced 1,000-step budget).
- c08 = gbdt-hgb on v6-mix, seeds 1 to 5 (seed 1 = the weights trained under D-025).
  lambda from scratch/s2r3/lovo-gbdt-hgb.csv (reduced budget: one seed of five).
- A candidate is proposed only if C6 (a) and (b) pass; C6 (c) compares with the twin of the best
  candidate built after PC1 on v8-mix-relchan (period >= 0.8729, station >= 0.8572).

## Budget
- At most 60 minutes per training, 4 hours in total. Planned: eight tree fits (about 15 minutes),
  two replays of the network's training mean (about 8 minutes), evaluations (about 20 minutes).
