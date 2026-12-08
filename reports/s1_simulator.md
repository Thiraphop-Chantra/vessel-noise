# S1 simulator: official statements and the code that implements them

This report maps each official statement about the target and about how the scored windows were built (`chain/FACTS.md` F-02, F-03, F-11, F-12, F-13, F-28) to the code that implements it and to the test that pins it. Code references are `path:line` (`symbol on that line`); `tests/test_s1_reports.py` checks that every reference still points at its symbol and that every named test exists. The simulator uses only the released South African measurements (store I2) and the declared VTUAD v1.3.2 clips (bank I1). No scored window was opened to design or tune it.

## Pipeline of one window (`make_batch`, `src/vnoise/sim/core.py:193` (`make_batch`))

1. Background: draw a weighting and a valid-minute threshold, then a real window of the split's pool (`src/vnoise/sim/core.py:230` (`draw`)); load it from the store, NaN where a minute has no QC-passing row (`src/vnoise/sim/sources.py:108` (`load_windows`)).
2. Missing cells: optional synthetic pattern on top of the natural gaps (`src/vnoise/sim/core.py:240` (`drop`)).
3. Addition (most windows): a vessel clip, a time course on a 450-slot grid of 2-second segments, minute means, a relative channel, then the scale that gives the drawn share (`src/vnoise/sim/core.py:247` (`ref_energy`)).
4. Mixture in linear energy (`src/vnoise/sim/core.py:257` (`mixture`)), back to dB, then the 0.1 dB grid (`src/vnoise/sim/core.py:262` (`GRID_DECIMALS`)) or a dither (`src/vnoise/sim/core.py:264` (`dither`)) chosen independently of whether anything was added (`src/vnoise/sim/core.py:249` (`rounding`)).
5. Target and label (`src/vnoise/sim/core.py:265` (`y_share`), `src/vnoise/sim/core.py:266` (`y_added`)).

## Statements and code

| ID | Official statement (restated from FACTS) | Code that implements it | Test |
|---|---|---|---|
| F-02a | `share_added_vessel` = sum of the added passage-reference energy / sum of the total mixture energy | `src/vnoise/sim/target.py:38` (`share`); used for every window at `src/vnoise/sim/core.py:265` (`y_share`) | `tests/test_target.py::test_two_units_in_ten_give_point_two`, `tests/test_sim.py::test_share_equals_target_before_rounding` |
| F-02b | both sums run over the same observed minute-band cells | one mask for both sums: `src/vnoise/sim/target.py:29` (`isfinite`); a cell is observed when the mixture is finite, and the mixture is NaN wherever the background or a synthetic pattern is missing: `src/vnoise/sim/core.py:236` (`isfinite`), `src/vnoise/sim/core.py:240` (`drop`) | `tests/test_target.py::test_missing_cells_count_in_neither_sum`, `tests/test_sim.py::test_missing_cells_are_nan_and_excluded` |
| F-02c | over the 25 bands of the windows | backgrounds carry the store's 25 common bands `src/vnoise/io/sa.py:51` (`BAND_COLS`); passages carry the bank's 25 bands of the reference conversion `src/vnoise/reference.py:83` (`segment_band_power`); every array is `[n, 15, 25]` | `tests/test_sim.py::test_shape_and_share_range` |
| F-02d | in linear energy units | dB to linear before any sum: `src/vnoise/sim/core.py:234` (`background_db`); the mixture is summed in linear units `src/vnoise/sim/core.py:257` (`mixture`) | `tests/test_sim.py::test_mixture_energy_is_background_plus_addition`, `tests/test_sim.py::test_real_background_matches_store` |
| F-02e | `score_added_vessel` is a continuous evidence score that an addition is present | label = observed energy was added `src/vnoise/sim/target.py:58` (`added_present`); scored by ROC AUC `src/vnoise/eval.py:105` (`roc_auc`) | `tests/test_eval.py::test_auc_matches_brute_force_with_ties_and_weights` |
| F-03a | 2 units of added energy in a mixture of 10 units give 0.20 | `src/vnoise/sim/target.py:38` (`share`) | `tests/test_target.py::test_two_units_in_ten_give_point_two` (error at most 1e-12) |
| F-03b | a target of zero means nothing was added | windows without an addition keep zero added energy: `src/vnoise/sim/core.py:242` (`zero_prob`); a zero numerator gives exactly 0.0 in `src/vnoise/sim/target.py:38` (`share`) | `tests/test_target.py::test_no_addition_gives_exactly_zero`, `tests/test_sim.py::test_zero_windows_are_exactly_zero` |
| F-03c | the background can still hold natural vessel sound | backgrounds are real, unlabelled windows used as they are; nothing in the background is filtered or counted as added: `src/vnoise/sim/sources.py:108` (`load_windows`) | `tests/test_sim.py::test_real_background_matches_store` (background energy equals the store's values) |
| F-11a | each scored window is a real South African background | `src/vnoise/sim/sources.py:112` (`load_sources`) builds the pool from the store (I2) through `src/vnoise/splits.py:168` (`background_anchors`) | `tests/test_sim.py::test_real_background_matches_store` |
| F-11b | plus a controlled addition derived from recorded vessel passages | passages are clips of the archive's vessel folder only: `src/vnoise/splits.py:131` (`vessel`); their segments come from the bank (I1): `src/vnoise/sim/sources.py:116` (`load_clip_segments`) | `tests/test_splits.py::test_every_vessel_clip_has_a_role_and_background_clips_are_unused` |
| F-11c | some windows have no addition | `src/vnoise/sim/core.py:242` (`zero_prob`) | `tests/test_sim.py::test_zero_probability_is_respected` |
| F-11d | references come from smaller craft and larger ships | every vessel label stays in the pools, split by hull: `src/vnoise/splits.py:121` (`clip_roles`); clips drawn by clip or by hull: `src/vnoise/sim/sources.py:85` (`draw`) | `tests/test_splits.py::test_no_hull_in_both_train_and_validation`, `tests/test_sim.py::test_split_pools_respected` |
| F-11e | a reference can carry ambient sound from its own recording, and that sound counts as added energy | the whole clip band power is added and counted; nothing is denoised: `src/vnoise/sim/core.py:247` (`reference`) | `tests/test_sim.py::test_mixture_energy_is_background_plus_addition` |
| F-12a | the added components derive from VTUAD v1.3.2 | the bank (I1) holds the v1.3.2 strict-interval clips (S0, D-003, D-006): `src/vnoise/io/vtuad.py:310` (`load_clip_segments`) | `tests/test_vtuad_bank.py` (S0) |
| F-12b | audio turned into minute-level band-energy summaries | the reference conversion per 2-second segment `src/vnoise/reference.py:83` (`segment_band_power`); a window minute is the linear mean of its 30 slots `src/vnoise/sim/passage.py:88` (`to_minutes`) | `tests/test_passage.py::test_place_and_minutes_use_linear_mean` |
| F-12c | the absolute digital gain was discarded | the clip's own level cancels: the scale g = s·B/((1 − s)·A) is set by the drawn share s, the background energy B and the passage energy A on observed cells: `src/vnoise/sim/core.py:247` (`ref_energy`) | `tests/test_sim.py::test_share_equals_target_before_rounding` |
| F-12d | time trajectories were varied | time stretch or the recorded course `src/vnoise/sim/core.py:163` (`stretch_factor`), `src/vnoise/sim/passage.py:47` (`stretch_slots`); random start with partial passages `src/vnoise/sim/core.py:171` (`start`); CPA level curve `src/vnoise/sim/core.py:158` (`envelope_slots`), `src/vnoise/sim/passage.py:135` (`spreading`) | `tests/test_passage.py::test_stretch_length_and_mean_energy`, `tests/test_passage.py::test_start_range_guarantees_overlap`, `tests/test_passage.py::test_envelope_follows_spreading_law` |
| F-12e | the relative acoustic channel was varied | `src/vnoise/sim/channel.py:62` (`channel_gains_db`) applied at `src/vnoise/sim/core.py:184` (`channel_gains_db`); low-frequency roll-off `src/vnoise/sim/channel.py:57` (`loss`) | `tests/test_passage.py::test_wide_rolloff_only_below_corner`, `tests/test_passage.py::test_drift_changes_last_minute_only_when_enabled` |
| F-12f | the energy was varied | the share drawn from the variant's prior `src/vnoise/sim/core.py:136` (`_share_target`) | `tests/test_sim.py::test_logit_snr_prior_maps_snr_to_share` |
| F-12g | then mixed with measured South African backgrounds | linear addition of minute energies: `src/vnoise/sim/core.py:257` (`mixture`) | `tests/test_sim.py::test_mixture_energy_is_background_plus_addition` |
| F-13a | reference conversion: 2-second Hann periodograms, band k centred at 10^(1.5+0.1k) Hz covering [c/10^0.05, c·10^0.05), band power = PSD sum × bin width | the organisers' function copied verbatim `src/vnoise/reference.py:49` (`minute_band_power`) and its per-segment sibling `src/vnoise/reference.py:83` (`segment_band_power`), which built the bank | `tests/test_reference.py` (S0) |
| F-13b | each complete minute is the linear mean of its 30 segments | `src/vnoise/sim/passage.py:93` (`mean`) | `tests/test_passage.py::test_place_and_minutes_use_linear_mean` |
| F-13c | a band above fs/2 is NaN | the conversion rule `src/vnoise/reference.py:121` (`fs / 2`); the VTUAD clips are 32 kHz, so no band is NaN (`scratch/s1/brief_vs_data.txt`); the synthetic top-band pattern mimics band-limited recorders `src/vnoise/sim/core.py:126` (`top_bands`) | `tests/test_sim.py::test_missing_cells_are_nan_and_excluded` |
| F-28a | the numerator is the energy of the controlled addition as it is in the mixture | the added energy after time course, channel and scale is what enters the target: `src/vnoise/sim/core.py:247` (`reference`), `src/vnoise/sim/core.py:265` (`y_share`) | `tests/test_sim.py::test_share_equals_target_before_rounding` |
| F-28b | the reference's ambient sound is included | as F-11e: `src/vnoise/sim/core.py:247` (`reference`) | `tests/test_sim.py::test_mixture_energy_is_background_plus_addition` |
| F-28c | both sums over the same observed cells, in linear units | `src/vnoise/sim/target.py:29` (`isfinite`) | `tests/test_target.py::test_missing_cells_count_in_neither_sum` |

## Where the simulator is finer than the statements

- F-13 turns a recording into complete-minute summaries and drops a trailing partial minute. The simulator works one level finer, on the 2-second segments of the same conversion (stored by S0, D-006), so a passage can start at any 2-second slot and its first and last window minutes can be partly covered. A window minute is still the linear mean of 30 segments, as F-13 defines it. Segments after a clip's last complete minute are used (D-009).
- The statements do not say how much a channel, a time course or an energy changes, nor how often a window has no addition (F-14). Those choices are the declared variants below.

## Variants (frozen with the S1 gate, DECISIONS D-002)

| variant | decision | what differs from v1-base |
|---|---|---|
| `v1-base` | D-011 | central reading: stretch 0.5–3×, mild channel, share ~ U(0.001, 0.999), 25% without addition, stations weighted equally, ≥ 12 valid minutes, 0.1 dB grid |
| `v2-trajectory` | D-012 | half recorded course, half CPA level curve over the whole window |
| `v3-channel` | D-013 | wide channel: roll-off 0–30 dB below 30–300 Hz, tilt ±10 dB/decade, ripple 3 dB, drift |
| `v4-prior` | D-014 | 50% without addition; share from a window SNR uniform in −25..+25 dB |
| `v5-data` | D-015 | backgrounds by data volume, ≥ 8 valid minutes, synthetic missing cells in half the windows, ±0.05 dB dither |
| `v6-mix` | D-018 (supersedes D-016) | combined: every option drawn per window; stretch 0.5–4× |

Core choices shared by all variants: D-009 (mixing, target, sources, seeds). Splits: D-010. Validation protocol and baselines: D-017. Decisions taken after the independent review, before the freeze: D-019 (background sampling kept with per-station scores; `ripple_db` is a per-band standard deviation; truthful missing-cell labels).
