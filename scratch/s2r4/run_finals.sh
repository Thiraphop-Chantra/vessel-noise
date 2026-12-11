#!/bin/sh
# S2 round 4: final versions of the two ensemble candidates (DECISIONS D-033, D-034, D-035).
# Run only after D-034 and D-035 are committed and the tree is clean:
#   caffeinate -i sh scratch/s2r4/run_finals.sh
set -e
cd "$(dirname "$0")/../.."
R=scratch/s2r4
CFG=configs/models/gbdt-hgb.yaml
C07=c07-ens-nnrel-gbdt-v6mix
C08=c08-ens-gbdt-v6mix-s5

echo "== $(date -u +%FT%TZ) $C07: assembled from the weights trained under D-024 and D-025"
if [ ! -f "artifacts/$C07/run.json" ]; then
  ./run python -m vnoise.train ensemble --cid "$C07" \
    --members artifacts/c03-nnrel-v6mix artifacts/c04-gbdt-v6mix \
    --lovo-table "$R/lovo-ens-nnrel-gbdt.csv"
fi

echo "== $(date -u +%FT%TZ) $C08: tree members of seeds 2 to 5 on split all"
for s in 2 3 4 5; do
  if [ ! -f "$R/finals/gbdt-v6-mix-all-s$s/run.json" ]; then
    ./run python -m vnoise.train fit --config "$CFG" --variant v6-mix --split all --seed "$s" \
      --member-of "$C08" --out "$R/finals/gbdt-v6-mix-all-s$s"
  fi
done
if [ ! -f "artifacts/$C08/run.json" ]; then
  ./run python -m vnoise.train ensemble --cid "$C08" \
    --members artifacts/c04-gbdt-v6mix "$R/finals/gbdt-v6-mix-all-s2" \
      "$R/finals/gbdt-v6-mix-all-s3" "$R/finals/gbdt-v6-mix-all-s4" "$R/finals/gbdt-v6-mix-all-s5" \
    --lovo-table scratch/s2r3/lovo-gbdt-hgb.csv
fi

echo "== $(date -u +%FT%TZ) cards and submissions"
./run python -m vnoise.train card "$C07" --twin "$R/runs/ens-nnrel-gbdt-v6-mix-train" \
  --twin-eval "$R/eval/ens-nnrel-gbdt-v6-mix-train"
./run python -m vnoise.train card "$C08" --twin "$R/runs/ens-gbdt-v6-mix-train-s5" \
  --twin-eval "$R/eval/ens-gbdt-v6-mix-train-s5"

echo "== $(date -u +%FT%TZ) smoke of the final versions on the 16 frozen sets (not validation)"
./run python -m vnoise.train_lovo evaluate "artifacts/$C07" --out "$R/eval/final-$C07" --no-grid
./run python -m vnoise.train_lovo evaluate "artifacts/$C08" --out "$R/eval/final-$C08" --no-grid
echo "== $(date -u +%FT%TZ) done"
