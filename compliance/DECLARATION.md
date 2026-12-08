# External data declaration: VTUAD v1.3.2

This post declares the external data used in my solution to the French Embassy Underwater Vessel Noise Challenge, with the URL, version, preprocessing and access requirements that the rules ask for. One external source is used. No other external data is used.

## Source

- Dataset: VTUAD: An AIS-Auto-Labeled Vessel-Type Underwater Acoustic Dataset Reconstructed from Ocean Networks Canada Archives
- Authors: Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng, Sixian Liu
- DOI: 10.5281/zenodo.23037895
- URL: https://zenodo.org/records/23037895
- Version: 1.3.2
- Licence: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)
- Upstream data: Ocean Networks Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43)
- Access: Open access. Direct HTTPS download from Zenodo; no registration, approval or payment is required.

## Files used

Fourteen files of the record, about 4.6 GB in total.

Audio, the strict-interval clips only (525 clips):

- vtuad_strict_wav_vessel.zip.part01
- vtuad_strict_wav_vessel.zip.part02
- vtuad_strict_wav_vessel.zip.part03
- vtuad_strict_wav_background.zip

Clip tables:

- registry_anonymized.csv
- metadata.csv
- clip_acoustic_stats.csv
- vtuad_wraparound_splice_clips_v1.csv

Documentation and checksum lists:

- vtuad_wraparound_splice_clips_v1_README.md
- dataset_card.md
- SHA256SUMS.txt
- strict_interval_wav_SHA256SUMS.txt
- README_vtuad_strict_wav_vessel_parts.txt
- CITATION.cff

Not used: the per-class WAV archives and the log-mel feature stores of the same record, HearMyShip, and any other Ocean Networks Canada data.

## Preprocessing

1. The three parts of vtuad_strict_wav_vessel.zip are concatenated in order as the record's README describes, and the restored archive is checked against the size and SHA-256 stated there.
2. Both strict-interval archives are extracted and every WAV clip is verified against the record's per-clip SHA-256 list.
3. Each clip (32 kHz, one channel) is read as full-scale floating-point samples and converted with the reference conversion of the challenge's starter notebook (function minute_band_power): non-overlapping 2-second segments, removal of each segment's mean, a one-sided power spectral density with a Hann window, and summation into the 25 deci-decade bands with centres from 31.6 Hz to 7.94 kHz.
4. The band power of every complete 2-second segment is kept, and minute values are the linear mean of 30 consecutive segments. No calibration to acoustic pressure is applied; the digital gain of the recordings is treated as arbitrary.
5. From registry_anonymized.csv the clip label, the pseudonymous hull_id, the UTC interval, the class code, the length and the beam are used. Clips are grouped by hull_id so that a hull never appears on both sides of a validation split. Vessel identifiers (MMSI) are not used.

## Use

The band-energy summaries of these clips are mixed, with our own augmentation, into the released South African background measurements to build simulated training and validation windows with known targets.

## Test inputs

Test.csv is used for inference only. It is not used for training, fitting, calibration, pseudo-labelling, validation, simulator design or matching against any recording.

## Attribution

VTUAD (rebuilt) v1.3.2 by Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng and Sixian Liu, licensed under CC BY 4.0, derived from data of Ocean Networks Canada, Oceans 3.0. The audio was converted into band-energy summaries as described under Preprocessing. No original audio is redistributed.
