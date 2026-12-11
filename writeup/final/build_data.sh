#!/bin/sh
# Build the data stores and the frozen validation sets that rebuild_cache.sh needs. Run it from
# the root of the unpacked archive, with the competition file
# South_African_Real_Acoustics.zip placed in data/raw/zindi/ (see the README, Data):
#
#     sh build_data.sh
#
# It downloads VTUAD v1.3.2 from Zenodo (14 files, 4.6 GB; a file that is already in
# data/raw/vtuad with the right size and MD5 is not downloaded again). The download, the joined
# archive and the unpacked clips take 17 GB under data/raw/vtuad. Apart from the download the
# script takes about two minutes on a MacBook Air (Apple M5).
#
# What it builds, in this order:
#   1. data/processed/sa_bg: the South African background store;
#   2. data/processed/vtuad_bank: band levels of the 525 reference clips;
#   3. data/processed/val and data/processed/val-b: the sixteen frozen validation sets.
set -eu

# 1. South African background store.
./run python -I -m vnoise.io.sa extract        # verify and unpack the competition archive
./run python -I -m vnoise.io.sa build          # data/processed/sa_bg

# 2. Reference clips of VTUAD.
./run python -I -m vnoise.io.fetch vtuad       # download, verify size and MD5 of every file
./run python -I -m vnoise.io.vtuad verify-raw  # SHA-256 lists of the Zenodo record
./run python -I -m vnoise.io.vtuad assemble    # join the three parts of the vessel archive
./run python -I -m vnoise.io.vtuad extract     # unpack and verify the 525 clips
./run python -I -m vnoise.io.vtuad build-bank  # data/processed/vtuad_bank

# 3. Frozen validation sets. In the project repository these are built with
#    "python -m vnoise.eval build" and "build-b", which first ask git whether the simulator has
#    uncommitted changes. The archive leaves the git history out, so the same function is
#    called here with that check off. Frozen sets that exist are kept.
if [ -f data/processed/val/MANIFEST.sha256 ]; then
    echo "kept data/processed/val"
else
    ./run python -c "
from vnoise import eval as ev
record = ev.build_val_sets(require_clean=False)
print(len(record['sets']), 'validation sets written to', ev.VAL_ROOT)
"
fi
if [ -f data/processed/val-b/MANIFEST.sha256 ]; then
    echo "kept data/processed/val-b"
else
    ./run python -c "
from vnoise import eval as ev
record = ev.build_val_sets(ev.registry.list_variants_b(), root=ev.VAL_B_ROOT, require_clean=False)
print(len(record['sets']), 'validation sets written to', ev.VAL_B_ROOT)
"
fi
