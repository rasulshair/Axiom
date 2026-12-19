#!/usr/bin/env bash
# Rebuild reports from tracked inputs only, leaving local measurements untouched.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive "${1:-HEAD}" | tar xf - -C "$work"
cd "$work"
files=(README.md metrics/{BENCHMARKS.md,RESULTS.md,bench.json,bugs.json,inventory.json,loc.json,summary.json,test-inventory.json})
tokei --version
if [[ -f tests/release_evidence.py ]]; then
    python3 tests/release_evidence.py
fi
sha256sum "${files[@]}" > tracked.sha
for pass in 1 2; do
    python3 bench/run_bench.py --stage report
    sha256sum "${files[@]}" > "$pass.sha"
done
diff -u 1.sha 2.sha
diff -u tracked.sha 1.sha
cat 1.sha
