#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
kind=${1:-frontend}
seconds=${2:-600}
case "$kind" in lexer|parser|frontend) ;; *) exit 2;; esac
[[ $seconds =~ ^[1-9][0-9]*$ ]] || { echo 'Expected a positive duration in seconds' >&2; exit 2; }
stamp=$(date -u +%Y%m%dT%H%M%SZ)
work="build/corpus-$kind-$stamp"
mkdir -p build metrics tests/fuzz/corpus/regress
mkdir "$work"
if [[ $kind == frontend ]]; then
    cp tests/lit/regress/bug003.ax tests/errors/type{55,56,57}.ax "$work/"
fi
export ASAN_OPTIONS="${ASAN_OPTIONS:-halt_on_error=1}"
export UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"
python3 - "$kind" "$seconds" "$work" "$stamp" <<'PY'
import gzip, json, pathlib, resource, subprocess, sys, time, re, os
kind,seconds,work,stamp=sys.argv[1:]
path=pathlib.Path('metrics')/('fuzz-'+kind+'-'+stamp)
command=['build/fuzz/fuzz_'+kind,work,'tests/fuzz/corpus','-max_total_time='+seconds,
         '-max_len=4096','-timeout=10','-print_final_stats=1','-artifact_prefix=tests/fuzz/corpus/regress/']
if any(path.with_suffix(ext).exists() for ext in ('.log.gz', '.json')):
    sys.exit(f'Refusing to overwrite {path}')
start=time.monotonic()
with path.with_suffix('.log').open('x') as log:
    p=subprocess.run(command,stderr=log,stdout=log)
use=resource.getrusage(resource.RUSAGE_CHILDREN)
raw=path.with_suffix('.log').read_bytes().replace(os.fsencode(pathlib.Path.cwd())+b'/',b'./')
path.with_suffix('.log.gz').write_bytes(gzip.compress(raw,compresslevel=9,mtime=0))
text=raw.decode(errors='replace')
count=re.search(r'number_of_executed_units:\s*(\d+)',text)
seed=re.search(r'^INFO: Seed: (\d+)$',text,re.M)
result=dict(command=command,seed=int(seed[1]) if seed else None,ubsan=os.environ['UBSAN_OPTIONS'],
            returncode=p.returncode,seconds=time.monotonic()-start,
            cpu_seconds=use.ru_utime+use.ru_stime,executions=int(count[1]) if count else None,
            corpus_files=len(list(pathlib.Path(work).iterdir())),asan=os.environ.get('ASAN_OPTIONS'),
            crash_artifacts=[f.name for f in pathlib.Path('tests/fuzz/corpus/regress').glob('crash-*')])
path.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
sys.exit(p.returncode)
PY
