#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
kind=${1:-frontend}
seconds=${2:-600}
case "$kind" in lexer|parser|frontend) ;; *) exit 2;; esac
work="build/corpus-$kind"
mkdir -p "$work" metrics tests/fuzz/corpus/regress
export ASAN_OPTIONS="${ASAN_OPTIONS:-halt_on_error=1}"
export UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"
python3 - "$kind" "$seconds" "$work" <<'PY'
import gzip, json, pathlib, resource, subprocess, sys, time, re, os
kind,seconds,work=sys.argv[1:]
path=pathlib.Path('metrics')/('fuzz-'+kind)
command=['build/fuzz/fuzz_'+kind,work,'tests/fuzz/corpus','-max_total_time='+seconds,
         '-max_len=4096','-timeout=10','-print_final_stats=1','-artifact_prefix=tests/fuzz/corpus/regress/']
start=time.monotonic()
with path.with_suffix('.log').open('w') as log:
    p=subprocess.run(command,stderr=log,stdout=log)
use=resource.getrusage(resource.RUSAGE_CHILDREN)
raw=path.with_suffix('.log').read_bytes().replace(os.fsencode(pathlib.Path.cwd())+b'/',b'./')
path.with_suffix('.log.gz').write_bytes(gzip.compress(raw,compresslevel=9,mtime=0))
text=raw.decode(errors='replace')
count=re.search(r'number_of_executed_units:\s*(\d+)',text)
result=dict(command=command,returncode=p.returncode,seconds=time.monotonic()-start,
            cpu_seconds=use.ru_utime+use.ru_stime,executions=int(count[1]) if count else None,
            corpus_files=len(list(pathlib.Path(work).iterdir())),asan=os.environ.get('ASAN_OPTIONS'),
            crash_artifacts=[f.name for f in pathlib.Path('tests/fuzz/corpus/regress').glob('crash-*')])
path.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
sys.exit(p.returncode)
PY
