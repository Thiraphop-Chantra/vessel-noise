#!/bin/sh
# Criteria C1 to C8 of round 5 (candidate c08-ens-gbdt-v6mix-s5) plus the whole-system checks.
# Run from the repository root: sh scratch/s2r5/verify.sh BASE  (BASE = commit to diff kept files against)
BASE=${1:-752ce29}
CID=c08-ens-gbdt-v6mix-s5
TMPF=${TMPDIR:-/tmp}/s2r5_verify.$$
# run CMD...: print the command's output without the sandbox's joblib/OpenMP noise, then its exit code
run() { "$@" > "$TMPF" 2>&1; rc=$?; quiet < "$TMPF"; echo "exit $rc"; }
quiet() { grep -v -e 'OMP: Warning' -e 'loky' -e 'warnings.warn' -e 'cpu_count' -e '^  File ' -e 'return int' -e 'invalid literal' -e 'Returning the number' -e '^    ' ; }
echo "== HEAD $(git rev-parse --short HEAD) on $(git rev-parse --abbrev-ref HEAD), $(date -u '+%Y-%m-%d %H:%M UTC')"
echo "== C1 ./run python -m vnoise.submit validate candidates/$CID/submission.csv"
run ./run python -m vnoise.submit validate candidates/$CID/submission.csv
echo "== C2 ./run python -m vnoise.checks.repro $CID"
run ./run python -m vnoise.checks.repro $CID
echo "== C3 ./run pytest tests/test_firewall.py -q"
./run pytest tests/test_firewall.py -q 2>&1 | tail -1
echo "== C4 C5 ./run python -m vnoise.checks candidates"
run ./run python -m vnoise.checks candidates
echo "== C4 commit order: decision D-035 heading before the card"
git log --format='%h %ad %s' --date=iso -S'### D-035' -- chain/DECISIONS.md | tail -1
git log --diff-filter=A --format='%h %ad %s' --date=iso -- candidates/$CID/card.yaml
echo "== C5 calibration of the card"
sed -n '/^calibration/,/^[a-z_]*:/p' candidates/$CID/card.yaml | head -12
grep -n "calibration_split" candidates/$CID/card.yaml
echo "== C6 reports/s2_r5.md"
grep -n "Criterion C6 (b)" reports/s2_r5.md | head -1
grep -n "C6 (a) for\|C6 (c) for\|| twin of c08 (ensemble 5 x gbdt-hgb, v6-mix) | v8-mix\|^| v6-mix | 0.8948" reports/s2_r5.md
echo "== C7 ./run python -m vnoise.checks deps"
run ./run python -m vnoise.checks deps
echo "== whole system: ./run pytest -q"
./run pytest -q > "$TMPF" 2>&1; rc=$?; tail -1 "$TMPF"; echo "exit $rc"
echo "== whole system: ./run python -m vnoise.checks all"
./run python -m vnoise.checks all > "$TMPF" 2>&1; rc=$?; grep '^\[' "$TMPF"; echo "exit $rc"
echo "== ruff"
./run ruff check src tests 2>&1 | tail -1
./run ruff format --check src tests 2>&1 | tail -1
echo "== kept files unchanged against $BASE"
git diff --stat $BASE -- SPEC.md chain/FACTS.md configs src tests data/processed/val data/processed/val-b candidates
echo "(end of diff)"
echo "== submission of $CID unchanged since round 4"
shasum -a 256 candidates/$CID/submission.csv
grep submission_sha256 candidates/$CID/card.yaml
rm -f "$TMPF"
