# Code of the write-up evidence

These scripts build every number, table and figure that the research write-up cites, and
check them. The analysis functions they call live in the package `vnoise.analysis`
(`src/vnoise/analysis/`), with tests under `tests/`.

## What each file does

| File | Purpose |
|---|---|
| `build_cache.py` | The slow, one-time work: trains the held-out model, simulates the controlled sets, extracts the real windows, copies the earlier twin models, and stores every model prediction under `artifacts/writeup/` |
| `run_all.py` | Rebuilds all tables (`writeup/results/`), figures (`writeup/figures/`) and `writeup/RESULTS.md` from that cache, then compares their SHA-256 with `writeup/MANIFEST.csv` |
| `evidence_tables.py` | The tables: held-out design, controlled metrics, real-data summaries, case studies, controls, site map, interpretability, public scores, the PC1 timeline |
| `evidence_figures.py` | The figures, drawn from the tables only |
| `evidence_results_md.py` | Writes `writeup/RESULTS.md` from the tables; no number is typed by hand |
| `evidence_sources.py` | Reads the upload lines of the project ledger and the git history into snapshot files (public scores, PC1 timeline, check that no variant file changed after the freeze) |
| `check_results.py` | Checks that `RESULTS.md` holds every required part and that no file of the write-up names the scored input file |
| `check_numbers.py` | Checks that every number in `RESULTS.md` is in the result files its section cites |
| `evidence_paths.py` | Folder locations |
| `requirements.txt` | Exact package versions (exported from `uv.lock`) |

## How to run

From the repository root, with [uv](https://docs.astral.sh/uv/) installed:

```sh
uv sync --locked                                     # environment from uv.lock (Python 3.13)
./run python writeup/code/build_cache.py train       # held-out model, CPU, about 35 minutes
./run python writeup/code/build_cache.py all         # sets, windows, predictions, about 15 minutes
./run python writeup/code/run_all.py                 # tables, figures, RESULTS.md, a few minutes
./run python writeup/code/check_results.py
./run python writeup/code/check_numbers.py
./run pytest tests/test_writeup_holdout.py -q        # held-out design and the trained model
```

`./run` is `uv run --locked`. `run_all.py` exits with code 0 when every output equals the
file recorded in `writeup/MANIFEST.csv`. After a deliberate change, `run_all.py
--write-manifest` records the new files; `--refresh-sources` reads the ledger and the git
history again first (for example after a new upload line).

## Data

`build_cache.py` needs the two data stores of the project, built by the pipeline from
public sources:

- `data/processed/sa_bg/`: the released South African measurements
  (`South_African_Real_Acoustics.zip` of the competition's data page), built by
  `./run python -I -m vnoise.io.sa extract` and `build`
- `data/processed/vtuad_bank/`: band powers of the VTUAD v1.3.2 clips (Zenodo record
  23037895, CC BY 4.0), built by `vnoise.io.fetch` and `vnoise.io.vtuad`
- `data/processed/val/` and `data/processed/val-b/`: the frozen validation sets of the
  project (`./run python -m vnoise.eval build`, `build-b`), used only for the rows that are
  declared as selection sets

`run_all.py` needs only the cache `artifacts/writeup/` and the repository itself. The twin
models of the uploaded candidates are copied into the cache from the stage folders of the
project; if those are gone, each twin is one `./run python -m vnoise.train fit` run of the
recipe on split `train` (the run folders are named in `build_cache.py`).

The scored windows of the competition are never read by any script in this folder.

## Design in one paragraph

The write-up evaluates one declared recipe (see `writeup/MODEL.txt`). It is trained again
without two whole stations, without held-out weeks of four other stations and without the
vessel hulls held out label by label, at least a quarter of each label's clips
(`vnoise.analysis.holdout`, decision D-036). Known additions on
those held-out backgrounds give the controlled evidence; the same model's predictions on
real, unaugmented held-out windows give the real-data summaries, the case studies and the
site-level map. Intervals resample whole clusters of repeated observations: background days
and hulls for simulated windows, days within a station for real windows.
