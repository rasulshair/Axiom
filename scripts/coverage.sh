#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${CC:=clang-18}" "${CXX:=clang++-18}"
export CC CXX
cmake --preset coverage
cmake --build --preset coverage
mkdir -p metrics
work=$(mktemp -d "$PWD/build/coverage/records.XXXXXX")
export LLVM_PROFILE_FILE="$work/%p-%m.profraw"
ctest --preset coverage | sed "s|$PWD|.|g" | tee metrics/coverage-tests.log
llvm-profdata-18 merge -sparse "$work"/*.profraw -o "$work/project.profdata"
args=(build/coverage/axc -instr-profile="$work/project.profdata" -sources src)
llvm-cov-18 report "${args[@]}" | tee metrics/coverage.txt
llvm-cov-18 export -summary-only "${args[@]}" | python3 -c '
import json,os,sys
d=json.load(sys.stdin)
for item in d["data"][0]["files"]:
    item["filename"]=os.path.relpath(item["filename"])
json.dump(d,sys.stdout,indent=2)' > metrics/coverage.json
python3 -c 'import json,sys; sys.exit(json.load(open("metrics/coverage.json"))["data"][0]["totals"]["lines"]["percent"] < 85)'
