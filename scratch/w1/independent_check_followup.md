# Follow-up to the independent check of `writeup/RESULTS.md` (stage W1)

The report `scratch/w1/independent_check.md` was written by a read-only checker (Opus 5.5) on
the document at commit `a944b10`. It found no table cell that disagrees with its source
(about 2,650 cells compared by key) and six statements that disagree with the tables or are
worded more strongly than the tables support. Every finding was checked against the result
files before it was acted on. What was done:

| finding | verified | change |
|---|---|---|
| 1. Section 9: "no twin falls to an AUC of one half" under a 6 dB background jitter, while one twin has 0.490 | yes (`contrast_probe_mean.csv`, twin of c05) | status of the row is now "not sufficient on its own"; the evidence gives the tree twins (0.490 to 0.682), the network twins (0.901 to 0.939) and the public AUC of the uploaded network candidates (0.506 to 0.543); the status follows from the lowest twin AUC (`RULED_OUT_AUC = 0.75`) |
| 2. Section 9: "every twin has an AUC near one half" (0.344 to 0.529) | yes | wording is now "near or below one half" |
| 3. Section 5: the unchanged condition carried another interval than the same quantity in section 2 | yes: the control tables resampled both sets with one pooled set of weights | the control tables now use the per-set resamples of `controlled_metrics.csv`; the rows agree to the last digit |
| 4. Section 5: two "minutes shuffled" rows with slightly different values | yes: the ablation and the probe draw their own random order | a sentence says so |
| 5. Section 13: "differences between hours ... are small next to the intervals" | yes for hours: the intervals of the lowest and the highest hour are apart at 5 of 8 stations | new table `real_time_extremes.csv` and `real_time_summary.json`; sections 3 and 13 state the counts and that the two cells are picked after the means are known |
| 6. Section 3: guard days on other weekdays in `holdout_days.csv` | the sentence was right: whole guard days fall on the same two weekdays in every block of a station; the other rows are the few windows of the day before that reach into a guard day (median 14 anchors) | the sentence now says so |
| observation: occlusion RMSE 0.0941 against 0.0938 | yes: pooled windows against the mean of the two sets | a sentence says so |
| observation: the commit of `first_set_b_model_trained` is not a training commit | yes: it is the code state named on the candidate card | the introduction of the timeline explains the commit column |

Regression tests for findings 1, 3 and 5 are in `tests/test_writeup_code.py` (written first and
seen to fail). After the changes: `check_results.py` PASS, `check_numbers.py` PASS (3,171
numbers, dates and times), `run_all.py` twice with all 71 files matching the manifest.

Not checked by the checker (its own list): anything visual in the figures, the case measures'
exact formulas, sources outside `writeup/results/`, and the reproduction commands.
