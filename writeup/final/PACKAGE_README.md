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
| `build_data.sh`, `rebuild_cache.sh` | The two scripts that build everything from the raw data (How to run, step 2) |
| `pyproject.toml`, `uv.lock`, `.python-version`, `run`, `DEPENDENCIES.txt` | The environment |

The two tables of window identifiers (`writeup/results/heldout_windows_real.csv` and
`heldout_windows_controlled.csv`) are in the archive when its size allows; `run_all.py`
writes them in any case.

## Dependency versions

Python 3.13 and [uv](https://docs.astral.sh/uv/). Every package is pinned with its hash in
`uv.lock`; `DEPENDENCIES.txt` lists the same versions in plain text, and
`writeup/code/requirements.txt` is a pip-style export made when the evidence was built.
Only open-source packages are used; there is no AutoML tool, paid service or external API.

Hardware used: MacBook Air (Apple M5, fanless), macOS, CPU only. In the run behind the paper,
training the held-out model took 2475.5 s; `run_all.py` takes under a minute. The times of a
full rebuild are given under step 2.

## How to run

### 1. Rebuild every table and figure from the cache

Needs the cache `artifacts/writeup/` (about 212 MB: the held-out model, the simulated sets, the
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

`./run` is `uv run --locked`. Expected with the cache behind the paper: `run_all.py` verifies
every cache file against `writeup/results/cache_manifest.csv`, rebuilds 51 tables, 9 figures
and `RESULTS.md`, and ends with `MANIFEST: all 71 files match writeup/MANIFEST.csv`; the two
checks print `PASS`; `make_macros.py --check` prints `OK` (the numbers of the paper equal the
results document). Every command exits with code 0. With a cache rebuilt by step 2, three of
the 71 files differ in the fields that record the run; step 2 says which and why.

### 2. Build the cache from the data

Two scripts, run from the root of the archive, build everything from the raw data. Every
command is written out in them.

```sh
sh build_data.sh       # data stores and frozen validation sets
sh rebuild_cache.sh    # models, scores, cache, tables and figures
```

`build_data.sh` needs `South_African_Real_Acoustics.zip` in `data/raw/zindi/` (see Data
below). It verifies and unpacks that archive, builds the background store
(`data/processed/sa_bg`), downloads VTUAD v1.3.2 from Zenodo (14 files, 4.6 GB), verifies
every file against the checksums of the Zenodo record, unpacks the 525 clips, builds their
band levels (`data/processed/vtuad_bank`) and builds the sixteen frozen validation sets
(`data/processed/val` and `val-b`). The download, the joined archive and the unpacked clips
take 17 GB under `data/raw/vtuad`. Apart from the download the script takes about two
minutes.

`rebuild_cache.sh` trains the retrained copies ("twins") of the uploaded candidates (each
candidate's recipe on the training split: three networks of about 30 minutes each and eight
tree models of one to three minutes), scores them on the sixteen frozen validation sets,
trains the held-out model of the paper (about 30 minutes), builds the controlled sets, the
real windows and all predictions (about 6 minutes), and ends with `run_all.py`. A step whose
output exists is kept, so the script can be started again after an interruption.

Both scripts leave out one check of the project repository. Before it builds validation sets
or trains the held-out model, the project's code asks git for uncommitted changes, so that
every result comes from a committed state. This archive has no git history, so
`build_data.sh` calls the function that builds the validation sets with that check off, and
`rebuild_cache.sh` runs `build_cache.py train --allow-dirty`.

**What a rebuild reproduces.** Both scripts were run on 11 December 2026 (UTC) in copies of
this archive unpacked outside the project repository.

`build_data.sh` started from the competition archive and the VTUAD files and built both data
stores and the sixteen validation sets identical byte for byte to those behind the paper. In
this test the four large VTUAD files (4.6 GB) were copies of the project's download, which
the script verified against the checksums of the Zenodo record; the ten small files were
downloaded.

`rebuild_cache.sh` ran from start to end in 2 h 25 min (exit code 0) on the project's data
stores. It was then started again on the stores built by `build_data.sh`: it kept every model
and score and rebuilt the cache, the tables and the figures, with the same result. Compared
with the files behind the paper:

- all eight tree models are identical byte for byte, and the three networks have identical
  weights (their files differ only in the record stored beside the weights);
- the scores of the eight twins on the sixteen validation sets are identical byte for byte;
- the held-out model, the controlled sets, the real windows and every prediction file are
  identical byte for byte;
- 68 of the 71 outputs of `run_all.py` are identical byte for byte: every figure and every
  table but the two named next. The three that differ are `writeup/RESULTS.md` (three lines:
  the training times and the columns "commit" and "uncommitted changes" of the model table
  in section 0), `writeup/results/holdout_summary.json` (the same fields) and
  `writeup/results/cache_manifest.csv` (the list of cache files, which holds the hashes of
  the run records and logs).

These differences come from the run itself: training times, dates, and the commit fields,
which read `unknown` and `yes` outside a git repository. The cache behind the paper also
holds twenty by-product files of earlier project steps (`by_station.csv`, `scores.csv`,
`stress.csv` and `val_predictions.npz` in the folders of five twins) that a rebuild does not
make and no script of this archive reads. After a rebuild `run_all.py` therefore names the
three files, prints `MANIFEST: 3 differences` and exits with code 1, and
`make_macros.py --check` reports that `generated/numbers.tex` is not up to date, because the
paper quotes the training time of the held-out model (key `h.train.seconds`), the only number
of the paper that changes. `check_results.py` and `check_numbers.py` print `PASS`. To take
the rebuilt state as the reference:

```sh
./run python writeup/code/run_all.py --write-manifest
./run python writeup/tex/make_macros.py
```

after which the block of step 1 passes.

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
