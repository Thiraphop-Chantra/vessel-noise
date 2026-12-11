# Fresh-reader report on the paper (stage W2)

One subagent (Claude Opus 5.5, read-only) read the nine page images of the compiled PDF
(`scratch/w2/pages/reader/page-0N.png`, PDF SHA-256 starting `666e32e889a7664b`) on
2026-12-11 as a first-time reader, with no other file of the repository. Its findings are
summarised below in its order (most serious first), each with what stage W2 did about it.
The subagent wrote no part of the paper.

| # | Finding of the reader | What was done |
|---|---|---|
| 1 | Two accounts of how c07 was chosen (validation rule on p.2, public scores on p.5) read as a contradiction | The paragraph "Candidates and names" now orders the steps: assembled from the recipes of c04 and c03 because of their public scores, then chosen for this study by the validation rule |
| 2 | The target counts the clip's own ambient sound as added, against the "vessel energy" framing; domain gap between Canadian and South African sites | Stated in "Simulator", in "Interpretation and limitations" and in "What would establish..." |
| 3 | Durban and Riy Banks are "held out whole" although some of their days were backgrounds of the earlier validation sets | Stated in "Held-out design" with the two window counts |
| 4 | Too many names for models and sets; "tier" undefined | New paragraph "Candidates and names"; "tier" defined; one name per object throughout |
| 5 | Project-internal names (stage names, decision numbers, "the user approves") | Timeline table reworded for readers (times, commits and numbers unchanged); the table of explanations became the paragraph "What was tested", which covers its six rows; "results document" explained |
| 6 | "Ruled out" verdicts stronger than the evidence | Paragraph now says what each test shows and ends with "they do not show that the scored data lack any of these effects" |
| 7 | The constant 0.1 and the benchmark row are unexplained; share prior as a possible cause | Origin and timing of the constant stated; benchmark row described as unknown; the paper says that nothing is inferred from the constant's score and why (D-038) |
| 8 | "Best constant" has three values; baseline numbers read as AUCs | Each constant named; sentence reordered |
| 9 | AUC never defined | Defined in "Data" |
| 10 | Network vs tree evidence (static spectrum; jitter) | Tree member's inputs stated; member scores under time-averaging given; jitter sentence explains the tree member |
| 11 | "median of 0.978 (Fig. A2)" not shown by the figure | Sentence says what the number is and what the figure shows |
| 12 | Real-window wording ("predicted" missing; answer "(ii) yes"; "does not simply follow loudness") | All three reworded |
| 13 | Case 5 a "failure" without truth; case 6 not linked to the hypothesis; rules and the changed rule not stated | Rules stated per case; case 5 reasoning given; case 6 linked; the changed rule described |
| 14 | Fig. 2 colour scales (non-linear, saturating); whose share | Caption says so |
| 15 | No whole-sample summary next to the cases | The cases are placed as percentiles of their stations' samples, next to the sample summary |
| 16 | Fig. 3 hollow marker has two meanings; why two positions | Caption and text explain |
| 17 | Day counts of Durban and Riy Banks differ between table and map | Checked against `writeup/results/holdout_days.csv` (one guard day of the earlier split each); the caption of the design table explains |
| 18 | Station numbering and names; "share a recorder" | "numbered as in the archive"; "one recorder" |
| 19 | Fig. A1 legend "eight candidate models"; diamond below chance | Caption explains |
| 20 | "close to the best constant" | Reworded |
| 21 | Undefined data terms on p.1 | Reworded |
| 22 | Reproducibility gaps (location of the code, versions, sizes) | Code package named as submitted with the paper; training sizes given; versions stay in the package (numbers outside RESULTS.md are not typed into the paper) |
| 23 | Citation placement ([12], [14]) | Moved |
| 24 | Fig. 1 caption "bars" for panel (a); excess energy worse than the constant not commented | That figure is no longer in the paper: its scores are now Table 1 and its file stays in the code package; one sentence on excess energy added |
| 25 | Typos and style ("There an", "(iii) why", "our", "0 later commits", nine-digit scores) | Fixed; four-decimal scores in the text, nine digits only in the table |

Not changed: the figures themselves (they are the files of stage W1; a histogram of predicted
shares, a different marker for Sea Point and larger case headers would need new figures, which
is outside this stage); the spelling "Riy Banks" (the name of the released station table).

Layout after these changes: the body holds the table of scores on the controlled sets, the six cases, the map and the table of public scores; the supplement holds the design table, the table of events, the controls figure and the interpretability figure. The design table moved to the supplement to make room for the explanations the reader asked for.
