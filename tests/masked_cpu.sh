#!/usr/bin/env bash
# Run the compiler and its output under the same restricted CPU model.
# Requires qemu-x86_64 with EPYC-Genoa support and a release build of axc.
set -euo pipefail
cd "$(dirname "$0")/.."
ulimit -c 0
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
guest=(qemu-x86_64 -cpu EPYC-Genoa,-avx512f)
"${guest[@]}" "${1:-build/release/axc}" tests/lit/regress/bug002.ax \
    -O3 --unchecked -march=native -o "$work/program"
"${guest[@]}" "$work/program" > "$work/output"
diff -u <(printf '7\n') "$work/output"

"${guest[@]}" "${1:-build/release/axc}" examples/matmul.ax \
    --via-ir --ir-cprop --ir-dse -O3 --unchecked -march=native -o "$work/graph"
"${guest[@]}" "$work/graph" > "$work/output"
diff -u examples/matmul.out "$work/output"
