#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p metrics
tokei src include tests runtime scripts bench -o json > metrics/loc.json
