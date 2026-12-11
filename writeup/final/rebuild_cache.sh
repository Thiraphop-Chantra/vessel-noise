#!/bin/sh
# Rebuild the cache of the write-up (artifacts/writeup) from the data stores, then every table
# and figure. Run it from the root of the unpacked archive, after build_data.sh (which builds
# data/processed/sa_bg, data/processed/vtuad_bank and the frozen validation sets):
#
#     sh rebuild_cache.sh
#
# Everything runs on the CPU. The times in the comments are those of a MacBook Air (Apple M5);
# the whole script took 2 h 25 min there. A step whose output already exists is kept, so the
# script can be started again after an interruption.
#
# What it builds, in this order:
#   1. the retrained copies ("twins") of the uploaded candidates: each candidate's recipe
#      trained on the training split only (vnoise.train fit, vnoise.train ensemble), in the
#      folders that writeup/code/build_cache.py copies them from;
#   2. their scores on the sixteen frozen validation sets (vnoise.train_lovo evaluate);
#   3. the held-out model of the paper (build_cache.py train);
#   4. the controlled sets, the real windows and every prediction (build_cache.py all);
#   5. all tables, figures and RESULTS.md (run_all.py).
set -eu

fit() { # fit CONFIG VARIANT SEED FOLDER: one model on the training split
    if [ -f "$4/run.json" ]; then
        echo "kept $4"
    else
        ./run python -m vnoise.train fit --config "configs/models/$1.yaml" --variant "$2" \
            --split train --seed "$3" --out "$4"
    fi
}

ensemble() { # ensemble FOLDER MEMBER...: equal-weight ensemble of trained models
    folder=$1
    shift
    if [ -f "$folder/run.json" ]; then
        echo "kept $folder"
    else
        ./run python -m vnoise.train ensemble --members "$@" --out "$folder"
    fi
}

evaluate() { # evaluate RUN FOLDER [--no-grid]: scores on the sixteen frozen validation sets
    run=$1
    folder=$2
    shift 2
    if [ -f "$folder/evaluation.json" ]; then
        echo "kept $folder"
    else
        ./run python -m vnoise.train_lovo evaluate "$run" --out "$folder" "$@"
    fi
}

R1=scratch/s2r1/runs
R2=scratch/s2r2/runs
R3=scratch/s2r3/runs
R4=scratch/s2r4/runs
E3=scratch/s2r3/eval
E4=scratch/s2r4/eval

# 1. Twins. Tree models take one to three minutes each, a network about 30 minutes.
fit gbdt-hgb v6-mix 1 "$R1/gbdt-v6-mix-train-s1"            # twin of c04
fit gbdt-hgb-rel v6-mix 1 "$R2/gbdt-rel-v6-mix-train-s1"    # probe model, not a candidate
fit gbdt-hgb v7-relchan 1 "$R3/gbdt-v7-relchan-train-s1"    # twin of c05
fit gbdt-hgb v8-mix-relchan 1 "$R3/gbdt-v8-mix-relchan-train-s1" # twin of c06
for seed in 2 3 4 5; do                                      # members of the twin of c08
    fit gbdt-hgb v6-mix "$seed" "$R4/gbdt-v6-mix-train-s$seed"
done
fit nn-tfmixer v6-mix 1 "$R1/nn-v6-mix-train-s1"            # twin of c01
fit nn-tfmixer v4-prior 1 "$R1/nn-v4-prior-train-s1"        # twin of c02
fit nn-tfmixer-rel v6-mix 1 "$R2/nn-rel-v6-mix-train-s1"    # twin of c03
ensemble "$R4/ens-nnrel-gbdt-v6-mix-train" \
    "$R2/nn-rel-v6-mix-train-s1" "$R1/gbdt-v6-mix-train-s1" # twin of c07
ensemble "$R4/ens-gbdt-v6-mix-train-s5" "$R1/gbdt-v6-mix-train-s1" \
    "$R4/gbdt-v6-mix-train-s2" "$R4/gbdt-v6-mix-train-s3" \
    "$R4/gbdt-v6-mix-train-s4" "$R4/gbdt-v6-mix-train-s5"   # twin of c08

# 2. Validation scores of the twins. The first three were scored without the grid of the
#    shrink factor, as when their candidates were built.
evaluate "$R1/nn-v6-mix-train-s1" "$E3/ref-c01-nn-v6-mix" --no-grid
evaluate "$R1/nn-v4-prior-train-s1" "$E3/ref-c02-nn-v4-prior" --no-grid
evaluate "$R2/nn-rel-v6-mix-train-s1" "$E3/ref-c03-nn-rel-v6-mix" --no-grid
evaluate "$R1/gbdt-v6-mix-train-s1" "$E3/ref-c04-gbdt-v6-mix"
evaluate "$R3/gbdt-v7-relchan-train-s1" "$E3/gbdt-v7-relchan-train-s1"
evaluate "$R3/gbdt-v8-mix-relchan-train-s1" "$E3/gbdt-v8-mix-relchan-train-s1"
evaluate "$R4/ens-nnrel-gbdt-v6-mix-train" "$E4/ens-nnrel-gbdt-v6-mix-train"
evaluate "$R4/ens-gbdt-v6-mix-train-s5" "$E4/ens-gbdt-v6-mix-train-s5"

# 3. The held-out model, about 30 minutes. --allow-dirty skips the check for uncommitted
#    changes: that check needs the git history of the project, which the archive leaves out.
if [ -f artifacts/writeup/holdout/model/run.json ]; then
    echo "kept artifacts/writeup/holdout/model"
else
    ./run python writeup/code/build_cache.py train --allow-dirty
fi

# 4. Controlled sets, real windows, predictions and the list of cache files, about 6 minutes.
./run python writeup/code/build_cache.py all

# 5. Tables, figures and RESULTS.md, under a minute. run_all.py compares every output with
#    writeup/MANIFEST.csv and names the files that differ; after a rebuild these are the files
#    that record run times, dates and commits (see the README).
./run python writeup/code/run_all.py || echo "run_all.py: some outputs differ from writeup/MANIFEST.csv (listed above)"
