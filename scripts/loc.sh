#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p metrics
tmp=$(mktemp metrics/loc.XXXXXXXX)
trap 'rm -f "$tmp"' EXIT
tokei src include tests runtime scripts bench playground -o json | python3 scripts/order_loc.py > "$tmp"
mv "$tmp" metrics/loc.json
