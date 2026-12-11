# SOURCES

Downloads other than Python packages (those are pinned in `uv.lock`). The machine-readable
list that the pipeline and the compliance check use is `compliance/sources.yaml`; the
post-ready declaration is `compliance/DECLARATION.md`.

| What | Saved at | Source | Date | Licence / terms |
|---|---|---|---|---|
| VTUAD (rebuilt) v1.3.2, 14 files: strict-interval WAV archives (525 clips) and clip tables, documentation, checksum lists (4.64 GB) | `data/raw/vtuad/` | https://zenodo.org/records/23037895 (DOI 10.5281/zenodo.23037895) | 2026-12-08 | CC BY 4.0, attribution to Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng, Sixian Liu; upstream Ocean Networks Canada, Oceans 3.0 |
| Zenodo record metadata of the same record (file list, sizes, MD5, licence) | `compliance/evidence/zenodo_record_23037895.json` | https://zenodo.org/api/records/23037895 | 2026-12-08 | Record metadata, kept as evidence of the licence and checksums at retrieval |
| Tectonic 0.17.0, the LaTeX engine that compiles the research write-up: `tectonic-0.17.0-aarch64-apple-darwin.tar.gz` (21.7 MB, SHA-256 `a3f1cac7c5678f01661a92212f58480ae3b0634115d880dbc59e2953ded45667`, equal to the digest GitHub publishes for the release asset). Not part of the modelling pipeline | `.cache/tools/tectonic-0.17.0/` | https://github.com/tectonic-typesetting/tectonic/releases/tag/tectonic%400.17.0 | 2026-12-11 | MIT licence |
| TeX support files that Tectonic fetches on demand from its default bundle (a TeX Live 2022 snapshot): the LaTeX format, packages and fonts loaded by the write-up and by the warm-up documents in `scratch/w2/warmup/` (54 MB) | `.cache/tectonic/` | https://relay.fullyjustified.net/default_bundle_v33.tar (redirects to https://data1b.fullyjustified.net/tlextras-2022.0r0.tar) | 2026-12-11 | TeX Live packages under their own free licences (mostly LPPL); fonts: URW Nimbus (GPL/AFPL-compatible free licence) and Latin Modern (GUST Font License) |

Not downloaded by any session: the six competition files in `data/raw/zindi/` were placed
there by the user from the competition's Data page (competition terms apply).
