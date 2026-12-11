## Supplementary: twins on perturbed copies of v6-mix/period and v6-mix/station

Written by `./run python scratch/s2r4/contrast_probe.py` (DECISIONS D-033 item 10); full rows in `scratch/s2r4/contrast_probe.csv`. Not a criterion and not used to choose anything: the frozen sets are perturbed in memory, the target is computed again from the stored background and added energies, and only inference runs. Each number is the mean of the two sets (2,000 windows each). 'Best constant' is 1 - RMSE of predicting the perturbed set's own mean target, an upper bound for any constant.

Conditions: `minute_shuffle` puts the 15 minutes in a random order; `bg_minute_jitter_s` scales the background of each minute by a Normal(0, s dB) gain common to all bands; `bg_cell_jitter_s` does so per cell; `flat_addition` spreads the addition evenly over the observed minutes of each band (the clip's spectrum is kept); `flat_matched_addition` replaces the addition by a constant multiple of the background's median spectrum with the same total added energy, so the addition leaves no contrast inside the window.

### none (mean target 0.354; best constant 0.6302)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.9227 | 0.983 | 0.490 | 0.023 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8985 | 0.964 | 0.487 | 0.033 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8935 | 0.929 | 0.489 | 0.039 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.8479 | 0.881 | 0.486 | 0.088 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.8845 | 0.916 | 0.496 | 0.058 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.9098 | 0.941 | 0.488 | 0.036 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8948 | 0.932 | 0.489 | 0.040 |

### minute_shuffle (mean target 0.354; best constant 0.6302)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.9040 | 0.977 | 0.471 | 0.023 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.7812 | 0.912 | 0.368 | 0.025 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8696 | 0.924 | 0.442 | 0.041 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.7787 | 0.873 | 0.360 | 0.058 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.8659 | 0.915 | 0.448 | 0.053 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.8409 | 0.930 | 0.405 | 0.033 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8712 | 0.926 | 0.443 | 0.042 |

### bg_minute_jitter_1 (mean target 0.351; best constant 0.6311)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.9032 | 0.966 | 0.498 | 0.054 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8934 | 0.957 | 0.485 | 0.045 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8771 | 0.897 | 0.500 | 0.084 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.8205 | 0.816 | 0.499 | 0.176 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.8449 | 0.847 | 0.517 | 0.158 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.9002 | 0.916 | 0.493 | 0.065 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8790 | 0.899 | 0.500 | 0.084 |

### bg_minute_jitter_3 (mean target 0.336; best constant 0.6366)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.8526 | 0.949 | 0.504 | 0.117 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8576 | 0.926 | 0.470 | 0.096 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8139 | 0.824 | 0.515 | 0.186 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.7822 | 0.740 | 0.504 | 0.266 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.7492 | 0.740 | 0.550 | 0.321 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.8526 | 0.848 | 0.493 | 0.141 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8159 | 0.827 | 0.517 | 0.186 |

### bg_minute_jitter_6 (mean target 0.289; best constant 0.6564)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.7820 | 0.939 | 0.478 | 0.189 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8192 | 0.901 | 0.425 | 0.156 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.6973 | 0.682 | 0.532 | 0.354 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.7058 | 0.587 | 0.489 | 0.393 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.6055 | 0.571 | 0.583 | 0.520 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.7799 | 0.731 | 0.478 | 0.255 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.6907 | 0.677 | 0.535 | 0.364 |

### bg_cell_jitter_1 (mean target 0.351; best constant 0.6312)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.9083 | 0.962 | 0.497 | 0.044 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8370 | 0.891 | 0.509 | 0.136 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8791 | 0.905 | 0.495 | 0.074 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.7900 | 0.791 | 0.516 | 0.228 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.8631 | 0.880 | 0.507 | 0.118 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.8723 | 0.884 | 0.502 | 0.105 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8818 | 0.909 | 0.494 | 0.073 |

### bg_cell_jitter_3 (mean target 0.333; best constant 0.6385)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.8905 | 0.947 | 0.491 | 0.063 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.8524 | 0.865 | 0.487 | 0.095 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.8684 | 0.884 | 0.461 | 0.089 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.7413 | 0.741 | 0.521 | 0.313 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.8444 | 0.840 | 0.480 | 0.158 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.8744 | 0.892 | 0.474 | 0.092 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.8689 | 0.883 | 0.462 | 0.092 |

### flat_addition (mean target 0.354; best constant 0.6302)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.7882 | 0.920 | 0.350 | 0.023 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.5154 | 0.178 | 0.033 | 0.033 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.7688 | 0.875 | 0.334 | 0.039 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.5095 | 0.440 | 0.043 | 0.087 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.7446 | 0.814 | 0.312 | 0.058 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.6605 | 0.839 | 0.183 | 0.036 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.7673 | 0.873 | 0.329 | 0.040 |

### flat_matched_addition (mean target 0.354; best constant 0.6302)

| model | 1 - RMSE | AUC | mean prediction, added | mean prediction, not added |
|---|---|---|---|---|
| twin of c01 (nn-tfmixer, v6-mix) | 0.5062 | 0.479 | 0.026 | 0.023 |
| twin of c03 (nn-tfmixer-rel, v6-mix) | 0.4954 | 0.344 | 0.021 | 0.033 |
| twin of c04 (gbdt-hgb, v6-mix) | 0.5271 | 0.517 | 0.054 | 0.039 |
| gbdt-hgb-rel on v6-mix (round 2, not a candidate) | 0.4899 | 0.371 | 0.045 | 0.087 |
| twin of c06 (gbdt-hgb, v8-mix-relchan) | 0.5465 | 0.502 | 0.085 | 0.058 |
| twin of c07 (ensemble nn-tfmixer-rel + gbdt-hgb) | 0.5134 | 0.479 | 0.037 | 0.036 |
| twin of c08 (ensemble 5 x gbdt-hgb) | 0.5267 | 0.501 | 0.053 | 0.040 |

