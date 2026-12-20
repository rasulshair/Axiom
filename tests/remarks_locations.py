"""Check real vectorization source anchors and artifact transparency."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'bench'))
from boundary_bench import source, expected, parse_output

N = 32
REPEATS = 2048
COMMON = ['-O3', '-mavx2', '--unchecked']
GRAPH = [*COMMON, '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'direct': COMMON,
    'graph': GRAPH,
    'slp': [*GRAPH, '--ir-slp'],
    'late': [*GRAPH, '--ir-unroll=late'],
}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def run(command):
    return subprocess.run(command, capture_output=True, check=True, timeout=60)


def verify(compiler):
    compiler = compiler.resolve()
    rows = []
    with TemporaryDirectory(prefix='axiom remarks ') as tmp:
        work = Path(tmp)
        src = work/'source with spaces.ax'
        src.write_text(source(N, REPEATS))
        for mode, flags in MODES.items():
            ir = run([compiler, src, *flags, '--emit-llvm'])
            observed = run([compiler, src, *flags, '--remarks', '--emit-llvm'])
            assert not ir.stderr and ir.stdout == observed.stdout, 'remarks changed emitted LLVM IR'
            # Actual LLVM diagnostics from two different loops in the inlined main.
            lines = observed.stderr.decode().splitlines()
            assert any('Vectorized:' in line and '[source source with spaces.ax:7:9]' in line
                       for line in lines), 'initialization-loop remark lacks true source anchor'
            if mode == 'late':
                assert any('Vectorized:' in line and '[source source with spaces.ax:2:9]' in line
                           for line in lines), 'late kernel vectorization lacks true source anchor'
            else:
                assert any('CantReorderFPOps:' in line and '[source source with spaces.ax:2:38]' in line
                           for line in lines), 'kernel remark lacks true source anchor'
            # Every relevant diagnostic declares a real location or admits one is unavailable.
            for line in lines:
                assert re.search(r'\[source (?:source with spaces\.ax:\d+:\d+|unavailable)\]$', line), line
            asm = run([compiler, src, *flags, '--emit-asm'])
            located_asm = run([compiler, src, *flags, '--remarks', '--emit-asm'])
            assert asm.stdout == located_asm.stdout and not asm.stderr, 'remarks changed assembly'
            binaries = []
            for name, extra in [('plain', []), ('located', ['--remarks'])]:
                out = work/f'{mode}-{name}'
                run([compiler, src, *flags, *extra, '-o', out])
                binaries.append(digest(out.read_bytes()))
                result = run([out])
                assert not result.stderr
                parse_output(result.stdout, expected(N, REPEATS))
            assert binaries[0] == binaries[1], 'remarks changed executable'
            rows.append(dict(mode=mode,flags=flags,source_sha256=digest(src.read_bytes()),
                             llvm_sha256=digest(ir.stdout),asm_sha256=digest(asm.stdout),
                             binary_sha256=binaries[0],remarks=lines))
        # The generated worker callback is linked and executed, not merely
        # lowered. Its source anchor must be the original independent loop.
        fixture = ROOT/'examples/parallel.ax'
        flags = ['-O3', '-mavx2', '--via-ir', '--parallel-workers', '4']
        ir = run([compiler, fixture, *flags, '--emit-llvm'])
        located = run([compiler, fixture, *flags, '--remarks', '--emit-llvm'])
        assert ir.stdout == located.stdout and not ir.stderr
        assert re.search(r'ax\.parallel\.scaled_sum\.1 Vectorized:.*\[source parallel\.ax:2:9\]',
                         located.stderr.decode()), 'outlined worker remark lacks original loop anchor'
        worker = work/'worker'
        run([compiler, fixture, *flags, '--remarks', '-o', worker])
        got=run([worker])
        assert got.stdout == (ROOT/'examples/parallel.out').read_bytes() and not got.stderr
        rows.append(dict(mode='outlined-worker',flags=flags,source_sha256=digest(fixture.read_bytes()),
                         llvm_sha256=digest(ir.stdout),remarks=located.stderr.decode().splitlines(),
                         binary_sha256=digest(worker.read_bytes())))
        # Optimization is disabled at O0: no debug metadata or remarks should leak.
        a=run([compiler,src,'-O0','--emit-llvm'])
        b=run([compiler,src,'-O0','--remarks','--emit-llvm'])
        assert a.stdout==b.stdout and not a.stderr and not b.stderr
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--record',action='store_true')
    a = p.parse_args()
    rows = verify(a.compiler)
    if a.record:
        print(json.dumps(dict(schema=1,compiler_sha256=digest(a.compiler.read_bytes()),rows=rows),indent=2))
    else:
        print('Source-located vectorization remarks and artifact transparency PASS')
