# Brief of the independent check (stage W1)

One read-only subagent (Opus 5.5), allowed by the stage prompt for checking the numbers of
`writeup/RESULTS.md` against their sources. Its task, as given:

- Goal: verify that the numbers and statements of `writeup/RESULTS.md` agree with the tables in
  `writeup/results/`: not only that a number occurs (the script `check_numbers.py` covers that)
  but that it is the value of the row, column, variant, tier, station, model and unit that the
  document says, and that the sentences say what the tables say.
- Read: `writeup/RESULTS.md`, the files under `writeup/results/`, and excerpts of
  `writeup/code/evidence_tables.py` and `evidence_results_md.py` for the meaning of a column.
- Limits: read-only apart from its report `scratch/w1/independent_check.md`; nothing under
  `data/`, `artifacts/`, `candidates/` or `.env`; the scored input file never; no `run_all.py`,
  `build_cache.py`, training, state-changing git command, network or installation.
- Method: per section, table cells looked up by key; every number and every claim of the kind
  "largest", "x of y", "from a to b", "below/above" in the prose recomputed; the same quantity
  in two sections compared; the figure descriptions of section 13 checked against the tables;
  the times and commits of section 10 checked against `git show`.
- Report: verdict, a table of checks per section, every disagreement with the quoted text, the
  value found and its weight, and the claims it could not check.
