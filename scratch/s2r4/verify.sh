#!/bin/sh
# S2 round 4: the commands behind criteria C1 to C7 and the whole-repository checks.
# Usage: sh scratch/s2r4/verify.sh <base ref for the protected-path diff> > scratch/s2r4/verify.txt 2>&1
cd "$(dirname "$0")/../.."
BASE="${1:-main}"
C07=c07-ens-nnrel-gbdt-v6mix
C08=c08-ens-gbdt-v6mix-s5
T="${TMPDIR:-/tmp}/s2r4-verify.$$"
quiet() { grep -v "OMP: Warning\|LOKY_MAX_CPU_COUNT\|joblib/externals\|invalid literal for int\|warnings.warn\|Returning the number of logical\|cpu_count_physical\|return int(cpu_info)\|UserWarning: Could not find"; }
# show <command>: print the command, its output without the sandbox's core-count warnings, its exit code
show() { echo "\$ $*"; sh -c "$*" > "$T" 2>&1; code=$?; quiet < "$T"; echo "exit $code"; echo; }
# tailed <n> <command>: the same, keeping only the last n lines of the output
tailed() { n="$1"; shift; echo "\$ $*"; sh -c "$*" > "$T" 2>&1; code=$?; quiet < "$T" | tail -"$n"; echo "exit $code"; echo; }

echo "== $(date -u +%FT%TZ) branch $(git rev-parse --abbrev-ref HEAD) at $(git rev-parse --short HEAD); base $BASE = $(git rev-parse --short "$BASE")"
echo
echo "== C1"
show "./run python -m vnoise.submit validate candidates/$C07/submission.csv"
show "./run python -m vnoise.submit validate candidates/$C08/submission.csv"
echo "== C2"
show "./run python -m vnoise.checks.repro $C07 $C08"
show "./run python -m vnoise.checks repro"
echo "== C3"
tailed 2 "./run pytest tests/test_firewall.py -q"
echo "== C4, C5"
show "./run python -m vnoise.checks candidates"
echo "== C6 (lines of reports/s2_r4.md)"
show "grep -n 'Criterion C6 (b)\|^C6 (a) for\|^C6 (c) for\|| v8-mix-relchan/.* | yes |\$\|| v8-mix-relchan/.* | no |\$' reports/s2_r4.md"
echo "== C7"
show "./run python -m vnoise.checks deps"
echo "== whole repository"
tailed 2 "./run pytest -q"
echo "\$ ./run python -m vnoise.checks all   (verdict lines)"
./run python -m vnoise.checks all > "$T" 2>&1; code=$?
grep -E '^\[(PASS|FAIL)\]|^(PASS|FAIL) ' "$T"; echo "exit $code"; echo
show "./run ruff check src tests"
show "./run ruff format --check src tests"
echo "== protected paths against $BASE (no output = unchanged)"
show "git diff --stat $BASE -- SPEC.md chain/FACTS.md configs/variants configs/variants-b configs/models data/processed/val data/processed/val-b candidates/c00-constant candidates/c01-nn-v6mix candidates/c02-nn-v4prior candidates/c03-nnrel-v6mix candidates/c04-gbdt-v6mix candidates/c05-gbdt-v7relchan candidates/c06-gbdt-v8mixrel src/vnoise/reference.py src/vnoise/io src/vnoise/infer.py src/vnoise/submit.py src/vnoise/sim src/vnoise/splits.py src/vnoise/eval.py src/vnoise/baselines.py src/vnoise/checks/s1.py src/vnoise/checks/s1b.py src/vnoise/checks/__init__.py src/vnoise/checks/__main__.py src/vnoise/checks/deps.py src/vnoise/checks/firewall.py src/vnoise/checks/s0.py"
show "git diff --diff-filter=MD --stat $BASE -- tests"
show "git status --short"
rm -f "$T"
echo "== $(date -u +%FT%TZ) end"
