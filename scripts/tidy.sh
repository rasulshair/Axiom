#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p metrics
if command -v clang-tidy-18 > /dev/null; then tidy=clang-tidy-18; else tidy=clang-tidy; fi
"$tidy" --version | grep 'version 18\.'
"$tidy" -p build/release --quiet $(find src -name '*.cpp' | sort) 2>&1 | sed "s|$PWD/||g" | tee metrics/tidy.log
