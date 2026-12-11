#!/bin/sh
# S2 round 4 (DECISIONS D-033): the table of the two-family ensemble and both twins.
# One job after another; run from anywhere:  caffeinate -i sh scratch/s2r4/run_tables_twins.sh
set -e
cd "$(dirname "$0")/../.."
R=scratch/s2r4
CFG=configs/models/gbdt-hgb.yaml
HELD="v7-relchan v1-base v2-trajectory v3-channel v4-prior v5-data"

echo "== $(date -u +%FT%TZ) rows of the two-family table (ensembles of the round-3 table models)"
for h in $HELD; do
  if [ ! -f "$R/lovo/ens-nnrel-gbdt/heldout-$h/run.json" ]; then
    ./run python -m vnoise.train ensemble \
      --members "scratch/s2r3/lovo/nn-tfmixer-rel/heldout-$h" "scratch/s2r3/lovo/gbdt-hgb/heldout-$h" \
      --out "$R/lovo/ens-nnrel-gbdt/heldout-$h"
  fi
done

echo "== $(date -u +%FT%TZ) scoring the table rows on the 16 frozen sets"
for h in $HELD; do
  if [ ! -f "$R/eval/lovo-ens-nnrel-gbdt/heldout-$h/evaluation.json" ]; then
    ./run python -m vnoise.train_lovo evaluate "$R/lovo/ens-nnrel-gbdt/heldout-$h" \
      --out-root "$R/eval/lovo-ens-nnrel-gbdt"
  fi
done
./run python -m vnoise.train_lovo table --family ens-nnrel-gbdt \
  --runs-root "$R/lovo/ens-nnrel-gbdt" --evals-root "$R/eval/lovo-ens-nnrel-gbdt" \
  --out "$R/lovo-ens-nnrel-gbdt.csv"

echo "== $(date -u +%FT%TZ) twin of the two-family ensemble (existing twins, split train)"
if [ ! -f "$R/runs/ens-nnrel-gbdt-v6-mix-train/run.json" ]; then
  ./run python -m vnoise.train ensemble \
    --members scratch/s2r2/runs/nn-rel-v6-mix-train-s1 scratch/s2r1/runs/gbdt-v6-mix-train-s1 \
    --out "$R/runs/ens-nnrel-gbdt-v6-mix-train"
fi

echo "== $(date -u +%FT%TZ) tree twins of seeds 2 to 5 (split train)"
for s in 2 3 4 5; do
  if [ ! -f "$R/runs/gbdt-v6-mix-train-s$s/run.json" ]; then
    ./run python -m vnoise.train fit --config "$CFG" --variant v6-mix --split train --seed "$s" \
      --out "$R/runs/gbdt-v6-mix-train-s$s"
  fi
done
if [ ! -f "$R/runs/ens-gbdt-v6-mix-train-s5/run.json" ]; then
  ./run python -m vnoise.train ensemble \
    --members scratch/s2r1/runs/gbdt-v6-mix-train-s1 "$R/runs/gbdt-v6-mix-train-s2" \
      "$R/runs/gbdt-v6-mix-train-s3" "$R/runs/gbdt-v6-mix-train-s4" "$R/runs/gbdt-v6-mix-train-s5" \
    --out "$R/runs/ens-gbdt-v6-mix-train-s5"
fi

echo "== $(date -u +%FT%TZ) scoring the twins on the 16 frozen sets"
for run in ens-nnrel-gbdt-v6-mix-train ens-gbdt-v6-mix-train-s5 gbdt-v6-mix-train-s2 \
           gbdt-v6-mix-train-s3 gbdt-v6-mix-train-s4 gbdt-v6-mix-train-s5; do
  if [ ! -f "$R/eval/$run/evaluation.json" ]; then
    ./run python -m vnoise.train_lovo evaluate "$R/runs/$run" --out-root "$R/eval"
  fi
done
echo "== $(date -u +%FT%TZ) done"
