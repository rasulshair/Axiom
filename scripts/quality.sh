#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p metrics
scripts/tidy.sh
format=clang-format
if command -v clang-format-18 >/dev/null; then format=clang-format-18; fi
"$format" --dry-run --Werror include/axiom/*.hpp src/*/*.cpp runtime/*.c runtime/axiom_parallel.h tests/parallel_runtime.c tests/parallel_schedule_fallback.c tests/parallel_recursive_wrapper.c tests/heap_boundary_audit.c tests/{unit,fuzz}/*.cpp tests/fuzz/*.hpp bench/cpp/*
python3 - <<'PY'
from pathlib import Path
import json,re
data=Path('metrics/tidy.log').read_text()
diag=re.findall(r'^.*?:\d+:\d+: (?:error|warning): .*$',data,re.M)
out=dict(diagnostics=diag,translation_units=len(re.findall(r'Processing file ',data)),returncode=0)
Path('metrics/analysis.json').write_text(json.dumps(out,indent=2)+'\n')
if diag: raise SystemExit(1)
PY
