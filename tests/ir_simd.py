"""Check SIMD boundaries using independent element-by-element expected outputs."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

# Shorter than four lanes, exactly four/eight lanes, both tail boundaries,
# and multiple vector iterations. The odd row strides also challenge
# vector-alignment assumptions without introducing unsupported slices.
EXTENTS = (1, 3, 4, 5, 7, 8, 9, 17, 33, 65)
GRAPH = ['--via-ir', '--ir-cprop', '--ir-dse']
REFERENCE = {'reference-o0': ['-O0'], 'reference-avx2': ['-O3', '-mavx2', '--no-inline']}
MODES = {
    'direct-o0': ['-O0'],
    'direct-avx2': ['-O3', '-mavx2', '--no-inline'],
    'graph-o0': ['-O0', *GRAPH],
    'graph-avx2': ['-O3', '-mavx2', '--no-inline', *GRAPH],
    'graph-avx2-unchecked': ['-O3', '-mavx2', '--no-inline', '--unchecked', *GRAPH],
    'graph-native': ['-O3', '-march=native', '--no-inline', *GRAPH],
}


def expected(n):
    matrix = [
        sum(((i*5+k)%7-3)*((k*n+j)%11-5) for k in range(5))
        for i in range(3) for j in range(n)
    ]
    scale = [-7 + (2 if j == n-1 else 4)*matrix[i*n+j]
             for i in range(3) for j in range(n)]
    start = [i*3-2 for i in range(n)]
    disjoint = [-9] + [v+1 for v in start[:-1]]
    # When a and b are identical, every next iteration reads the previous
    # store rather than the original input. Noalias would be unsound.
    overlapping = [start[0]+i for i in range(n)]
    terms = [1e20, 1.0, -1e20, 1.0]
    total = 0.0
    for i in range(n):
        total += terms[i%4]
    return matrix + scale + disjoint + overlapping + [total]


def validate_codegen(scale, shift, reduction, remarks, assembly):
    if (scale.splitlines()[0].count('noalias') != 2 or
        'noalias' in shift.splitlines()[0] or
        not re.search(r'load <4 x double>[^\n]*align 8', scale) or
        not re.search(r'store <4 x double>[^\n]*align 8', scale) or
        not re.search(r'f(?:add|mul) <4 x double>', scale) or
        'loop-vectorize ax.scale Vectorized: vectorized loop (vectorization width: 4,' not in remarks):
        raise ValueError('expected safe four-lane scale loop and conservative overlapping shift')
    if not re.search(r'fadd double', reduction) or re.search(
            r'fadd (?:fast|reassoc)|llvm\.vector\.reduce\.fadd', reduction):
        raise ValueError('ordered reduction was reassociated')
    if not (re.search(r'(?m)^\s*vmovupd\s+.*%ymm', assembly)
            and re.search(r'(?m)^\s*v(?:add|mul)pd\s+.*%ymm', assembly)):
        raise ValueError('expected unaligned packed AVX2 load/store and arithmetic')


def check_codegen(compiler, source, evidence):
    flags = MODES['graph-avx2-unchecked']
    result = subprocess.run([compiler, source, *flags, '--emit-llvm', '--remarks'],
                            text=True, capture_output=True, check=True, timeout=40)

    def function(name):
        match = re.search(r'(?ms)^define [^\n]*@ax\.' + name + r'\([^\n]*\{\n.*?^}', result.stdout)
        if not match:
            raise ValueError(f'missing hot function {name}')
        return match.group()

    scale, shift, reduction = (function(name) for name in ('scale', 'shift', 'ordered_sum'))
    asm = subprocess.run([compiler, source, *flags, '--emit-asm'], text=True,
                         capture_output=True, check=True, timeout=40)
    assembly = re.search(r'(?ms)^ax\.scale:.*?^\s*\.size\s+ax\.scale,.*?$', asm.stdout).group()
    validate_codegen(scale, shift, reduction, result.stderr, assembly)
    if evidence:
        print(json.dumps(dict(kind='codegen', extent=65, route='graph-avx2-unchecked', flags=flags,
                              source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                              scale=scale, shift=shift, reduction=reduction, remarks=result.stderr,
                              assembly=assembly)))
    else:
        print('PASS simd codegen extent=65 route=graph-avx2-unchecked width=4 alignment=8 ordered-reduction=scalar')


def source_text(template, n):
    return re.sub(r'\b17\b', str(n), template)


def verify(compiler, fixture, evidence=False, reference=None):
    template = fixture.read_text()
    if evidence:
        if reference is None:
            raise ValueError('recorded comparison requires the accepted reference compiler')
        print(json.dumps(dict(kind='header', schema=1,
                              compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
                              reference_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
                              compiler_version=subprocess.check_output([compiler, '--version'], text=True).strip(),
                              reference_version=subprocess.check_output([reference, '--version'], text=True).strip())))
    with TemporaryDirectory(prefix='axiom-simd-') as tmp:
        work = Path(tmp)
        for n in EXTENTS:
            source = work / f'tail-{n}.ax'
            source.write_text(source_text(template, n))
            want = [float(v) for v in expected(n)]
            modes = {**REFERENCE, **MODES} if reference else MODES
            for route, flags in modes.items():
                binary = work / 'program'
                subprocess.run([reference if route in REFERENCE else compiler, source, *flags, '-o', binary],
                               check=True, timeout=40)
                result = subprocess.run([binary], check=True, text=True,
                                        capture_output=True, timeout=30)
                # The only non-small expected output is a possible positive
                # 1e20 result, whose decimal formatting can vary.
                actual = [float(line) for line in result.stdout.splitlines()]
                if result.stderr or actual != want:
                    raise ValueError(f'{n}/{route}: {result.stdout!r} != {want!r}')
                if evidence:
                    print(json.dumps(dict(kind='native', extent=n, route=route, flags=flags,
                                          source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                          status=result.returncode, stdout=result.stdout, stderr=result.stderr)))
                else:
                    print(f'PASS simd extent={n} route={route} values={len(want)}')
            if n == 65:
                check_codegen(compiler, source, evidence)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--evidence', action='store_true')
    parser.add_argument('--reference', type=Path)
    args = parser.parse_args()
    verify(args.compiler.resolve(), args.fixture, args.evidence, args.reference.resolve() if args.reference else None)
