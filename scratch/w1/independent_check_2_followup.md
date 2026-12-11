# Follow-up to the second independent check (stage W1, after the upload lines of 2026-12-11)

The report `scratch/w1/independent_check_2.md` was written by a read-only checker (Opus 5.5)
on the document at commit `e78a317`, after the public scores of the constant candidate and of
the write-up's model had been added. Scope: sections 9 and 10, one sentence of section 11 and
the description of the public-score figure in section 13. It ran 64 checks and found no
number, date, time, commit or count that disagrees with its source, and five wording points.
Each was checked against the ledger, the log archive and the result files before it was acted
on:

| point | verified | change |
|---|---|---|
| W1: the row `first_public_score` dated both uploads of 2026-12-08 at 15:39, while the log shows only the first one on the page at that time | yes (log archive: the second upload has no time) | every upload in a timeline row now carries its own time from the log, or "no time in the log" |
| W2: section 11 gave public scores to the twins, which are never uploaded | yes | the sentence now reads "candidates whose twins score high ..." |
| W3: the latest events were listed out of time order | yes | the sentence sorts the events by time; the time of the ledger lines is the commit time (12:04:04Z), which the ledger's own text rounds to 12:05 |
| W4: "they change the tables of sections 9 and 10 only" left out the changed sentence, description and figure | yes | the sentence names every part that changed and says that the tables of sections 0 to 8 are unchanged |
| W5: the validation range bar of one model crosses the dashed line of the constant | yes (c02 on v7-relchan, 0.7674) | the description says that the validation range of 1 of the 7 models reaches below the dashed line |

Tests for W1 to W4 are in `tests/test_writeup_code.py` (written first and seen to fail). After
the changes: `check_results.py` PASS, `check_numbers.py` PASS (3,223 numbers, dates and times),
`run_all.py` twice with all 71 files matching the manifest, 655 tests passed.

Not checked by the checker (its own list): the training times on the cards of two candidates,
the constant's validation values beyond the two files it read, FACTS F-42 itself, the origin of
the hypothesis of set B, the sources of the first two explanation rows, and whether the
held-out design was committed before its model was trained (the commit order c6b234a then
cb24b2b shows it; the model's run records name cb24b2b).
