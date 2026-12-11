# Code of the research write-up

Underwater Vessel Noise Challenge (Zindi), research write-up
"Added vessel energy in South African hydrophone data: held-out evidence and an unexplained
leaderboard gap". This archive holds the code that produced every number, table, figure and
map of the paper, and the paper's source. It holds no raw data and no model weights.

## Contents

| Path | What it is |
|---|---|
| `writeup/code/` | Scripts of the evidence: `build_cache.py` (trains the held-out model, simulates the controlled sets, extracts the real windows, stores every prediction), `run_all.py` (rebuilds all tables, figures and `RESULTS.md` and compares them with `MANIFEST.csv`), `check_results.py`, `check_numbers.py`; see `writeup/code/README.md` |
| `src/vnoise/` | The Python package the scripts call: data stores (`io`), simulator (`sim`), splits, features, models, training, prediction, evaluation and the analysis of the write-up (`analysis`) |
| `configs/` | Model configurations and the frozen simulator variants (`variants/`, `variants-b/`) |
| `candidates/*/card.yaml` | Cards of the uploaded candidates (recipe, validation scores, calibration) |
| `writeup/RESULTS.md`, `writeup/results/`, `writeup/figures/` | The results document, its tables (CSV, JSON) and figures, as cited by the paper |
| `writeup/MANIFEST.csv`, `writeup/MODEL.txt` | SHA-256 of every output of `run_all.py`; the model of the write-up and the rule that chose it |
| `writeup/tex/` | LaTeX source of the paper; `make_macros.py` writes every number of the paper from `RESULTS.md` (keys in `paper_spec.py`), `build.py` compiles the PDF |
| `writeup/checks/` | Checks of the PDF: format (`check_pdf.py`) and numbers against `RESULTS.md` (`check_pdf_numbers.py`), with their tests; `show_pdf.py` prints the outline of a PDF with page numbers and writes its pages as images; `check_package.py` checks this archive and runs in the project repository |
| `compliance/DECLARATION.md`, `compliance/sources.yaml` | Declaration of the one external dataset, as posted on the challenge discussion board |
| `pyproject.toml`, `uv.lock`, `.python-version`, `run`, `DEPENDENCIES.txt` | The environment |

The two tables of window identifiers (`writeup/results/heldout_windows_real.csv` and
`heldout_windows_controlled.csv`) are in the archive when its size allows; `run_all.py`
writes them in any case.

## Dependency versions

Python 3.13 and [uv](https://docs.astral.sh/uv/). Every package is pinned with its hash in
`uv.lock`; `DEPENDENCIES.txt` lists the same versions in plain text, and
`writeup/code/requirements.txt` is a pip-style export made when the evidence was built.
Only open-source packages are used; there is no AutoML tool, paid service or external API.

Hardware used: MacBook Air (Apple M5), macOS, CPU only. Training the held-out model took
2475.5 s; `build_cache.py all` about 15 minutes; `run_all.py` under a minute.

## How to run

### 1. Rebuild every table and figure from the cache

Needs the cache `artifacts/writeup/` (212.5 MB: the held-out model, the simulated sets, the
real windows and all predictions; too large for this archive, built by step 2). Place or link
it at `artifacts/writeup`, then run from the root of the archive:

<!-- check:begin -->
```sh
uv sync --locked
./run python writeup/code/run_all.py
./run python writeup/code/check_results.py
./run python writeup/code/check_numbers.py
./run python writeup/tex/make_macros.py --check
```
<!-- check:end -->

`./run` is `uv run --locked`. Expected: `run_all.py` verifies every cache file against
`writeup/results/cache_manifest.csv`, rebuilds 51 tables, 9 figures and `RESULTS.md`, and
ends with `MANIFEST: all 71 files match writeup/MANIFEST.csv`; the two checks print `PASS`;
`make_macros.py --check` prints `OK` (the numbers of the paper equal the results document).
Every command exits with code 0.

### 2. Build the cache from the data (about one hour)

```sh
./run python -I -m vnoise.io.sa extract        # verify and unpack the competition archive
./run python -I -m vnoise.io.sa build          # data/processed/sa_bg
./run python -I -m vnoise.io.fetch vtuad       # download VTUAD v1.3.2 from Zenodo (4.6 GB)
./run python -I -m vnoise.io.vtuad verify-raw
./run python -I -m vnoise.io.vtuad assemble
./run python -I -m vnoise.io.vtuad extract
./run python -I -m vnoise.io.vtuad build-bank  # data/processed/vtuad_bank
./run python -m vnoise.eval build              # frozen validation sets, first set of variants
./run python -m vnoise.eval build-b            # frozen validation sets, second set
./run python writeup/code/build_cache.py train # held-out model, CPU
./run python writeup/code/build_cache.py all   # sets, windows, predictions
```

`build_cache.py` also copies the retrained copies ("twins") of the uploaded candidates into
the cache; each twin is one `./run python -m vnoise.train fit` run of the candidate's recipe on
the training split, and `build_cache.py` prints the command when a twin is missing. A cache
rebuilt on another machine can differ in the last digits of the model weights; `run_all.py`
then reports which cache files differ from `cache_manifest.csv`.

### 3. Build the paper (optional)

```sh
./run python writeup/tex/build.py
```

Needs [Tectonic](https://tectonic-typesetting.github.io) 0.17 (set `TECTONIC` to its path, or
have it on the `PATH`). The folder `writeup/tex/` holds the generated numbers, tables and
figures as well, and its source uses only standard packages of the organisers' template, so it
should also compile with pdfLaTeX (`latexmk -pdf main.tex`); that route was not tested. The
PDF is then checked with `./run python writeup/checks/check_pdf.py` and
`check_pdf_numbers.py`.

## Data

- **Competition data**: `South_African_Real_Acoustics.zip` and the other files of the
  challenge's Data page
  (https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge), placed
  in `data/raw/zindi/`. The scored input file of the challenge is read by one function only,
  at inference, and by no script of this archive's analysis.
- **External data**: VTUAD (rebuilt) v1.3.2 by Hao Yuan, Wenbo Wang, Tian Li, Guici Chen,
  Lingjiang Zeng and Sixian Liu, DOI 10.5281/zenodo.23037895
  (https://zenodo.org/records/23037895), licence CC BY 4.0, derived from Ocean Networks
  Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43). `vnoise.io.fetch` downloads the files
  named in `compliance/DECLARATION.md` and verifies their checksums. No other external data
  is used.

## Notes

- The scripts never read the scored windows of the challenge; `check_results.py` and the
  repository's firewall check enforce this.
- `run_all.py` takes upload scores and the timeline from snapshot files in `writeup/results/`
  (`public_scores.csv`, `pc1_timeline.csv`, `variants_frozen_check.json`, `sources.json`);
  reading them again from the project log needs the full project repository.
- The code and the paper were prepared with the help of an AI coding assistant; the author
  reviewed all of it and takes responsibility for it. The pipeline runs with the open-source
  tools above and does not need the assistant.
