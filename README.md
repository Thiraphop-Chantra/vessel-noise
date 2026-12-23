<h1 align="center">vessel-noise</h1>

<p align="center">
  <b>How much of the sound in a hydrophone recording was added by a passing vessel?</b><br>
  Code, evidence and paper for the <a href="https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge">Underwater Vessel Noise Challenge</a> on Zindi
</p>

<p align="center">
  <a href="writeup/final/paper.pdf"><img alt="Read the paper (PDF)" src="https://img.shields.io/badge/paper-PDF-DD7F24"></a>
  <a href=".python-version"><img alt="Python 3.13" src="https://img.shields.io/badge/python-3.13-1F8C97"></a>
  <a href="uv.lock"><img alt="Environment locked with uv" src="https://img.shields.io/badge/environment-uv.lock-1F8C97"></a>
  <a href="https://doi.org/10.5281/zenodo.23037895"><img alt="Vessel passages from VTUAD v1.3.2" src="https://img.shields.io/badge/vessel_passages-VTUAD_v1.3.2-1F8C97"></a>
</p>

<p align="center">
  <a href="#results">Results</a> ·
  <a href="#the-leaderboard-gap">The leaderboard gap</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#repository-map">Repository map</a> ·
  <a href="#limits">Limits</a> ·
  <a href="#cite">Cite</a>
</p>

<img src="docs/assets/hero.svg" width="100%" alt="Sea sound plus a vessel passage gives the recorded window, the only thing the model sees. The model estimates the share of its energy that the passage added.">

<p align="center"><sub>Schematic with made-up values. Each panel is one window: 15 one-minute levels in 25 frequency bands.</sub></p>

Shipping is a main source of low-frequency sound in the sea, but a hydrophone records only the
total. This project trains a model on simulated mixtures of South African background sound and
recorded vessel passages. For each 15-minute window it estimates one number: the share of the
energy that the passage added.

## Results

| Question | Answer |
|---|---|
| Does the model recover known additions at stations, in weeks and from vessels it never saw? | **Yes.** It scores **0.906** (95% interval 0.896 to 0.915). Three simple baselines score 0.622 to 0.653. |
| What does it report on real recordings? | **Low shares:** 0.037 on average over 42,097 windows from ten stations. No window has a vessel label, so this is relative acoustic activity, not a verified detection. |
| Does it score well on the public leaderboard? | **No, and the cause is unknown.** Eight uploaded models score 0.650 to 0.688. A constant share of 0.1 scores 0.789. |

Every score is 1 − RMSE of the share: 1 is perfect, higher is better.

### Known additions on held-out data

<p align="center">
  <img src="writeup/figures/fig_controlled.png" width="760" alt="Three panels. Predicted shares follow the true shares closely. The model's error stays near 0.1 for small and large shares, below the baselines. On all eight simulator variants the model scores about 0.87 to 0.92 and the baselines about 0.55 to 0.70.">
</p>

<p align="center"><sub>(a) Predicted against true share. (b) Error by size of the true share. (c) Score on all eight simulator variants; the model was trained on one of them, v6-mix.</sub></p>

### Real recordings

<table>
  <tr>
    <td width="50%" valign="top"><a href="writeup/figures/fig_site_map.png"><img src="writeup/figures/fig_site_map.png" alt="Map of ten South African stations coloured by mean predicted share, with the share and the total received level of every station and their intervals."></a></td>
    <td width="50%" valign="top"><a href="writeup/figures/fig_case_studies.png"><img src="writeup/figures/fig_case_studies.png" alt="Six windows, each with its band levels over 15 minutes and the cells that drive the prediction. Two of the six are failures."></a></td>
  </tr>
  <tr>
    <td valign="top"><sub><b>Ten stations.</b> Mean predicted share per station, with total sound shown apart. Levels are uncalibrated and cannot be compared between recorders.</sub></td>
    <td valign="top"><sub><b>Six windows up close.</b> What the hydrophone recorded, and the minutes and bands behind each prediction. Cases 5 and 6 are failures.</sub></td>
  </tr>
</table>

## The leaderboard gap

Every model does well on this project's validation sets and poorly on the public leaderboard,
which scores synthetic additions made by the organisers. The paper reports what was tested to
explain the gap. No test looked at the values of the scored windows.

| Possible cause | Finding |
|---|---|
| Reading, writing or matching of the scored file | Ruled out |
| Level offsets, band sensitivity, missing cells, spliced windows | Ruled out |
| Order of the minutes in a window | Ruled out |
| A channel that shapes the passage towards the background | Not the main cause |
| A background that fluctuates from minute to minute | Not enough on its own |
| Additions without contrast inside the window | Reproduces the symptom. Whether the scored additions look like this is unknown |

<p align="center">
  <img src="writeup/figures/fig_public_vs_validation.png" width="760" alt="Seven models on two scales. On the public leaderboard they score 0.65 to 0.69 with an AUC near one half; on this project's validation sets they score 0.82 to 0.89 with an AUC above 0.9. The constant share scores 0.79 on the leaderboard.">
</p>

<p align="center"><sub>Public leaderboard (blue) against validation (white) for the first seven models. The eighth was uploaded after this figure was frozen.</sub></p>

<details>
<summary><b>Scores of every uploaded entry</b></summary>

<br>

Validation is a copy of the entry trained on the training split only, scored on the
`v8-mix-relchan` validation sets. AUC measures whether the entry separates windows with an
addition from windows without one; 0.5 is chance.

| Entry | Model | Trained on | Validation | Validation AUC | Public | Public AUC |
|---|---|---|--:|--:|--:|--:|
| c01 | Network | `v6-mix` | 0.875 | 0.968 | 0.650 | 0.506 |
| c02 | Network | `v4-prior` | 0.817 | 0.960 | 0.653 | 0.515 |
| c03 | Network, band-relative inputs | `v6-mix` | 0.885 | 0.964 | 0.665 | 0.543 |
| c04 | Boosted trees | `v6-mix` | 0.863 | 0.924 | 0.687 | 0.501 |
| c05 | Boosted trees | `v7-relchan` | 0.820 | 0.913 | 0.670 | 0.495 |
| c06 | Boosted trees | `v8-mix-relchan` | 0.878 | 0.923 | 0.673 | 0.503 |
| c07 | Mean of c03 and c04, the recipe the paper studies | `v6-mix` | 0.888 | 0.941 | 0.680 | 0.510 |
| c08 | Mean of five sets of boosted trees | `v6-mix` | 0.865 | 0.928 | 0.688 | 0.501 |
| c00 | Constant share of 0.1 | none | 0.551 | 0.500 | 0.789 | 0.500 |

</details>

## How it works

```mermaid
flowchart LR
  sa["South African background<br/>10 stations, no vessel labels"]:::sea --> sim
  vt["Recorded vessel passages<br/>VTUAD v1.3.2"]:::ship --> sim
  sim["Simulator, 8 variants<br/>windows with a known share"]:::step --> nn
  sim --> gb
  nn["Small network<br/>a share for every cell"]:::step --> out
  gb["Boosted trees<br/>about 200 window features"]:::step --> out
  out["Vessel share, 0 to 1<br/>mean of the two"]:::ship
  classDef sea fill:#17717B,stroke:#17717B,color:#ffffff
  classDef ship fill:#A4530E,stroke:#A4530E,color:#ffffff
  classDef step fill:#E3EFF1,stroke:#7FA9B3,color:#0C3242
```

- **Simulator.** Adds a recorded passage to a real background in linear energy, with a drawn time
  course, channel and share. Each of the eight variants was committed before any model was
  trained on it.
- **Model.** The equal-weight mean of a small PyTorch network and scikit-learn boosted trees. The
  network sees each band relative to itself, so the absolute level never reaches it. Training
  took about 41 minutes on the CPU of a MacBook Air (M5).
- **Test.** Two stations, a fifth of the weeks at four others and 37 vessels are held out.
  Intervals resample whole days and vessels, because windows are repeated observations.

## Run it

You need [uv](https://docs.astral.sh/uv/). It installs the exact package versions from `uv.lock`.

```sh
git clone https://github.com/Thiraphop-Chantra/vessel-noise.git
cd vessel-noise
uv sync --locked
```

**Check the paper.** These commands need no data, finish in seconds and end with `PASS`:

```sh
# 3,223 numbers of the results document against the result tables
./run python writeup/code/check_numbers.py

# every number printed in the paper against the results document
./run python writeup/checks/check_pdf_numbers.py writeup/final/paper.pdf
```

**Rebuild everything from the raw data.** Unpack [`writeup/final/code.zip`](writeup/final/code.zip)
outside this repository and follow [its README](writeup/final/PACKAGE_README.md): two scripts
build the data stores, the models, all tables and all figures. The last full test took about two
and a half hours, not counting the 4.6 GB download. It reproduced every model and 68 of the 71
output files exactly. The other three hold records of the run itself: training times, commits and
the list of cache files.

**Work on the code.** The full test suite needs the data stores. Without them, 58 of its 655 tests
are skipped and two fail.

```sh
./run pytest -q
./run ruff check .
```

## Safeguards

- **The scored inputs are used for inference only.** One module reads them,
  [`src/vnoise/infer.py`](src/vnoise/infer.py). `./run python -m vnoise.checks firewall` fails
  when code outside a short allow-list names the file or its reader.
- **No number in the paper is typed by hand.** Each one is inserted from the
  [results document](writeup/RESULTS.md) at compile time and checked again in the finished PDF.
- **Every output has a fingerprint.** `writeup/code/run_all.py` rebuilds all tables and figures
  and compares their SHA-256 with [`writeup/MANIFEST.csv`](writeup/MANIFEST.csv).
- **The order of events is on record.** Table A2 of the paper lists the one change of plan and the
  uploads around it, with times and commits.

## Repository map

| Path | What it holds |
|---|---|
| [`writeup/`](writeup) | The [paper](writeup/final/paper.pdf), the [results document](writeup/RESULTS.md), its tables and figures, and the code that builds and checks them |
| [`src/vnoise/`](src/vnoise) | The Python package: data stores, simulator, features, models, training, prediction, evaluation |
| [`configs/`](configs) | Model settings and the eight simulator variants |
| [`candidates/`](candidates) | One folder per uploaded entry: its recipe card and its predictions |
| [`reports/`](reports) | Reports of the simulator and of each modelling round |
| [`compliance/`](compliance) | The [declaration of external data](compliance/DECLARATION.md), the source list and checksums |
| [`tests/`](tests) | The test suite |
| [`SPEC.md`](SPEC.md), [`RUN.md`](RUN.md), [`chain/`](chain) | The project record, mostly in Thai: specification, plan, decisions with their reasons, reviews and log |

## Limits

- No released window has a vessel label, and AIS is not used. Predictions on real recordings
  cannot be scored, and an unlabelled window is not a confirmed negative.
- The output is relative acoustic activity. It is not a calibrated sound pressure, a probability,
  or a count or size of vessels.
- The target counts the whole added recording, including the ambient sound in it, so it is not
  ship-only energy.
- The model responds to contrast within a window. A vessel that stays steady for 15 minutes blends
  into the background, and another source that rises and falls like a passage can be taken for one.
- Validation here does not predict the leaderboard score.

## Data and licences

- **South African recordings.** Released for the challenge; get them from its data page. This
  repository holds only results derived from them.
- **Vessel passages.** VTUAD (rebuilt) v1.3.2 by Hao Yuan, Wenbo Wang, Tian Li, Guici Chen,
  Lingjiang Zeng and Sixian Liu, [doi:10.5281/zenodo.23037895](https://doi.org/10.5281/zenodo.23037895),
  CC BY 4.0, derived from [Ocean Networks Canada, Oceans 3.0](https://doi.org/10.17616/R3RW43).
  Not included here. No other external data is used.
- **Starter notebook.** `minute_band_power` in [`src/vnoise/reference.py`](src/vnoise/reference.py)
  is copied from the challenge's starter notebook.
- **This repository.** It has no licence yet, so default copyright applies to its code and text.

## Cite

```bibtex
@misc{chantra2026vesselnoise,
  author = {Chantra, Thiraphop},
  title  = {Added vessel energy in {South African} hydrophone data: held-out evidence
            and an unexplained leaderboard gap},
  year   = {2026},
  note   = {Research write-up for the Underwater Vessel Noise Challenge (Zindi), not peer reviewed},
  url    = {https://github.com/Thiraphop-Chantra/vessel-noise}
}
```

<sub>The code and the paper were prepared with the help of an AI coding assistant, as the paper's Reproducibility section states.</sub>
