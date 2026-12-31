#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
kind=${1:-frontend}
seconds=${2:-600}
case "$kind" in lexer|parser|frontend|logic|flow|execute|array|arrayrse|parallel) ;; *) exit 2;; esac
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
import gzip, json, pathlib, resource, subprocess, sys, time, re, os, hashlib
kind,seconds,work,stamp=sys.argv[1:]
path=pathlib.Path('metrics')/('fuzz-'+kind+'-'+stamp)
corpus=['tests/fuzz/corpus']
limit=4096
if kind in ('flow','execute','array'):
    corpus=[]
    limit=16
    seeds = ([8,6,3], [11,5,10,1], [12,13,9,14,15]) if kind=='flow' else ([8,6,3], [28,29,31], [24,26,12,19,17,30])
    if kind=='array':
        seeds = ([0,1,11,5,1], [4,9,4,9], [14,6,4], [98,7,5,1], [3,10,8,1])
    for i,seed in enumerate(seeds):
        (pathlib.Path(work)/f'seed-{i}').write_bytes(bytes(seed))
elif kind=='arrayrse':
    # Each seed selects a different proof or counterexample shape.
    corpus=[]
    limit=8
    for mode in range(10):
        (pathlib.Path(work)/f'seed-{mode}').write_bytes(bytes([5,mode,1,4,2,3,120,mode%2]))
elif kind=='parallel':
    # Direct seeds for each local-loop or borrowed-array proof shape.
    corpus=[]
    limit=5
    for mode in range(18):
        (pathlib.Path(work)/f'seed-{mode}').write_bytes(bytes([5,mode,4,120,mode%2]))
elif kind=='logic':
    # This target consumes expression descriptions, not Axiom source text.
    corpus=[]
    limit=128
    for i,seed in enumerate(([5,3,4,2], [6,0,5,1,2], [4,6,5,1,0,3])):
        (pathlib.Path(work)/f'seed-{i}').write_bytes(bytes(seed))
command=['build/fuzz/fuzz_'+kind,work,*corpus,'-max_total_time='+seconds,
         '-max_len='+str(limit),'-timeout=10','-print_final_stats=1','-artifact_prefix=tests/fuzz/corpus/regress/']
if any(path.with_suffix(ext).exists() for ext in ('.log.gz', '.json')):
    sys.exit(f'Refusing to overwrite {path}')
provenance={}
if kind in ('arrayrse','parallel'):
    sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    paths=[*pathlib.Path('src').rglob('*.cpp'),*pathlib.Path('include').rglob('*.hpp'),
           pathlib.Path('CMakeLists.txt'),pathlib.Path('CMakePresets.json'),
           *pathlib.Path('tests/fuzz').glob('*.hpp'),pathlib.Path(f'tests/fuzz/{kind}.cpp')]
    provenance=dict(
        compiler_revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        binary_sha256=sha(pathlib.Path(command[0])),
        seeds={p.name:p.read_bytes().hex() for p in sorted(pathlib.Path(work).iterdir())},
        source_sha256={p.as_posix():sha(p) for p in sorted(paths)},
    )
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
result.update(provenance)
path.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
sys.exit(p.returncode)
PY
