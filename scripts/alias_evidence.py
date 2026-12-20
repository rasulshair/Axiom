"""Audit paired alias timings and the preserved kernel code-generation evidence."""
import hashlib
import re
import statistics
from pathlib import Path

from compare_graph_alias import MODES, SAMPLES, FLAGS
from compare_alias_codegen import CASES
from graph_runtime_evidence import require, sha, validate_samples
from run_bench import specialized_source
from trials import SIZES


def alias_runtime_table(rows):
    require(rows and rows[0].get('kind') == 'alias_header', 'missing alias runtime header')
    h = rows[0]
    a, b = h['before_sources'], h['after_sources']
    require(h['schema'] == 1 and h['flags'] == MODES and h['samples'] == SAMPLES
            and sha(h['before_sha256']) and sha(h['after_sha256'])
            and h['before_sha256'] != h['after_sha256']
            and a.keys() == b.keys()
            and all(sha(x) for x in (*a.values(), *b.values()))
            and {k for k in a if a[k] != b[k]} == {'src/irgen/lower.cpp'}
            and h['cpp_source_sha256'] == hashlib.sha256(Path('bench/cpp/reference.cpp').read_bytes()).hexdigest(),
            'wrong alias compiler provenance')
    require(type(h['host']['core']) is int and h['host']['core'] >= 0
            and h['host']['cpu'] and h['host']['flags'] and h['host']['os']
            and h['compiler_version'] and h['cxx_version'], 'missing alias runtime host')
    times = validate_samples(rows, MODES, SAMPLES)
    lines = ['|Kernel|Extent|Checked before ms|Checked after / before|Unchecked before ms|Unchecked after / before|',
             '|---|---:|---:|---:|---:|---:|']
    for kernel, sizes in SIZES.items():
        for n in sizes:
            t = {mode: statistics.median(times[kernel, n, mode])*1000 for mode in MODES}
            lines.append(f'|{kernel}|{n:,}|{t["before_checked"]:.4f}|'
                         f'{t["after_checked"]/t["before_checked"]:.3f}×|{t["before_unchecked"]:.4f}|'
                         f'{t["after_unchecked"]/t["before_unchecked"]:.3f}×|')
    return h, lines


def alias_codegen_table(record, header):
    require(record['compilers'] == dict(before=header['before_sha256'], after=header['after_sha256']),
            'alias codegen compiler mismatch')
    expected = {(kernel, n, setting, mode) for kernel, n in CASES
                for setting in ('checked', 'unchecked') for mode in ('before', 'after')}
    seen = {}
    for row in record['cases']:
        key = row['kernel'], row['n'], row['setting'], row['mode']
        require(key in expected and key not in seen, 'unexpected or duplicate alias codegen case')
        kernel, n, setting, mode = key
        flags = FLAGS + ['--no-inline'] + (['--unchecked'] if setting == 'unchecked' else [])
        require(row['flags'] == flags and
                row['source_sha256'] == hashlib.sha256(specialized_source(kernel, n).encode()).hexdigest()
                and sha(row['ir_sha256']) and sha(row['asm_sha256']), 'wrong alias codegen source or flags')
        ir, asm = row['llvm_kernel'], row['assembly_kernel']
        require(ir.startswith('define ') and '@ax.kernel(' in ir.splitlines()[0]
                and ir.endswith('\n}') and asm.startswith('ax.kernel:')
                and re.search(r'(?m)^\s*\.size\s+ax\.kernel,', asm), 'missing preserved hot kernel')
        require(row['kernel_ir_sha256'] == hashlib.sha256(ir.encode()).hexdigest()
                and row['kernel_asm_sha256'] == hashlib.sha256(asm.encode()).hexdigest(),
                'changed preserved hot kernel')
        params = ir.splitlines()[0]
        attrs = len(re.findall(r'\bnoalias\b', params))
        before_or_after = 0 if mode == 'before' else (3 if kernel == 'matmul' else 2)
        require(attrs == before_or_after, 'wrong hot kernel alias attribute count')
        widths = re.findall(r'loop-vectorize ax\.kernel Vectorized: .*?width: (\d+)', row['remarks'])
        checks = len(re.findall(r'icmp u(?:lt|gt|le|ge) ptr ', ir))
        packed = len(re.findall(r'(?m)^\s*v(?:add|mul|fmadd)[^\s]*pd\s', asm))
        seen[key] = (attrs, checks, ','.join(widths) or '—', packed)
    require(seen.keys() == expected, 'missing alias codegen case')
    lines = ['|Kernel|Bounds|Noalias params before → after|Pointer-order comparisons before → after|'
             'LLVM hot-loop width before → after|Packed FP arithmetic instructions before → after|',
             '|---|---|---:|---:|---:|---:|']
    for kernel, n in CASES:
        for setting in ('checked', 'unchecked'):
            before, after = seen[kernel, n, setting, 'before'], seen[kernel, n, setting, 'after']
            values = '|'.join(f'{a} → {b}' for a, b in zip(before, after))
            lines.append(f'|{kernel} {n:,}|{setting}|{values}|')
    return lines
