## Public score against validation (twins on split train; constant on the sets)

| cid | public 1 - RMSE | public AUC | set A (12) | v6-mix | v7-relchan | v8-mix-relchan | 16 sets | min AUC |
|---|---|---|---|---|---|---|---|---|
| c00-constant (share 0.1) | 0.7889 | 0.500 | 0.5723 | 0.5516 | 0.5723 | 0.5510 | 0.5696 | — |
| c04-gbdt-v6mix | 0.6866 | 0.501 | 0.8999 | 0.8935 | 0.8440 | 0.8633 | 0.8884 | 0.881 |
| c07-ens-nnrel-gbdt-v6mix | 0.6798 | 0.510 | 0.9179 | 0.9098 | 0.8698 | 0.8883 | 0.9082 | 0.896 |
| c06-gbdt-v8mixrel | 0.6725 | 0.503 | 0.8926 | 0.8845 | 0.8752 | 0.8783 | 0.8887 | 0.869 |
| c05-gbdt-v7relchan | 0.6705 | 0.495 | 0.8664 | 0.8253 | 0.8898 | 0.8198 | 0.8635 | 0.877 |
| c03-nnrel-v6mix | 0.6649 | 0.543 | 0.9118 | 0.8985 | 0.8698 | 0.8852 | 0.9033 | 0.936 |
| c02-nn-v4prior | 0.6534 | 0.515 | 0.8966 | 0.8722 | 0.7674 | 0.8169 | 0.8705 | 0.921 |
| c01-nn-v6mix | 0.6500 | 0.506 | 0.9274 | 0.9227 | 0.8246 | 0.8745 | 0.9080 | 0.912 |
| c08-ens-gbdt-v6mix-s5 (not uploaded) | — | — | 0.9020 | 0.8948 | 0.8465 | 0.8647 | 0.8904 | 0.889 |

## Rank agreement of the 7 uploaded models (21 pairs)

| validation column | order by validation | pairs in the same order as public |
|---|---|---|
| v1-base | c01 > c07 > c02 > c03 > c04 > c06 > c05 | 7 |
| v2-trajectory | c01 > c07 > c03 > c04 > c06 > c02 > c05 | 10 |
| v3-channel | c01 > c07 > c03 > c04 > c06 > c05 > c02 | 11 |
| v4-prior | c02 > c01 > c07 > c03 > c04 > c06 > c05 | 7 |
| v5-data | c01 > c02 > c07 > c03 > c04 > c06 > c05 | 6 |
| v6-mix | c01 > c07 > c03 > c04 > c06 > c02 > c05 | 10 |
| v7-relchan | c05 > c06 > c03 > c07 > c04 > c01 > c02 | 12 |
| v8-mix-relchan | c07 > c03 > c06 > c01 > c04 > c05 > c02 | 13 |
| set A (12) | c01 > c07 > c03 > c04 > c02 > c06 > c05 | 9 |
| set B (4) | c07 > c03 > c06 > c05 > c04 > c01 > c02 | 14 |
| 16 sets | c07 > c01 > c03 > c06 > c04 > c02 > c05 | 10 |
| public (upload lines) | c04 > c07 > c06 > c05 > c03 > c02 > c01 | — |
