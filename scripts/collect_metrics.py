#!/usr/bin/env python3
"""Regenerate results from real tool output. Stop on missing or inconsistent evidence."""
import collections
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / 'bench'))
from run_bench import MODES, materialize
from trials import SIZES, stats

METRICS = Path('metrics')


def read(name):
    return json.loads((METRICS / name).read_text())


def write(name, value):
    (METRICS / name).write_text(json.dumps(value, indent=2) + '\n')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def enum(header, name):
    source = Path('include/axiom', header + '.hpp').read_text()
    body = re.search('enum class ' + name + r'[^{]*\{([^}]*)}', source)[1]
    return [item.strip() for item in body.split(',') if item.strip()]


def inventory():
    subprocess.run(['bash', 'scripts/loc.sh'], check=True)
    loc = collections.Counter()
    for language, data in read('loc.json').items():
        if language == 'Total':
            continue
        for entry in data['reports']:
            p = Path(entry['name'])
            component = p.parent.as_posix() if p.parts[0] == 'src' else p.parts[0]
            loc[component] += entry['stats']['code']
    # Tokei does not recognize .ax. Count nonblank lines after removing comments.
    ax = {folder: sum(bool(line.split('//')[0].strip())
                      for path in Path(folder).rglob('*.ax') for line in path.read_text().splitlines())
          for folder in ('tests', 'bench', 'examples')}
    # Count distinct constant prefixes, not every interpolation of a dynamic message.
    cpp = '\n'.join(f.read_text() for f in sorted(Path('src').rglob('*.cpp')))
    prefixes = sorted(set(re.findall(r'\b(?:error|fail)\([^;]*?"([^"]+)"', cpp)))
    data = dict(tokei=dict(sorted(loc.items())), axiom_lines=ax,
                source=sum(v for k, v in loc.items() if k.startswith('src/') or k == 'include'),
                ast=enum('ast', 'Tag'), tokens=enum('lexer', 'Kind'), diagnostic_prefixes=prefixes)
    write('inventory.json', data)
    return data


def defect_counts():
    log = Path('docs/BUGS.md').read_text()
    counts = {key: dict(collections.Counter(re.findall(r'^- ' + key + r': (\S+)', log, re.M)))
              for key in ['Found by', 'Phase', 'Severity']}
    counts['entries'] = len(re.findall(r'^### BUG-\d+', log, re.M))
    counts['fixes_with_test'] = sum(Path(f).is_file() for f in re.findall(
        r'^- Regression test: (\S+)', log, re.M))
    write('bugs.json', counts)
    return counts


def fuzz_campaigns():
    samples = {}
    for kind in ('lexer', 'parser', 'frontend'):
        prefix = 'fuzz-' + kind
        run = read(prefix + '.json')
        log = gzip.decompress((METRICS / (prefix + '.log.gz')).read_bytes()).decode(errors='replace')
        count = re.search(r'number_of_executed_units:\s*(\d+)', log)
        require(count and int(count[1]) == run['executions'] and run['returncode'] == 0
                and f"Done {run['executions']} runs" in log and 'ERROR:' not in log,
                f'incomplete {kind} campaign')
        samples[kind] = run
    return samples


def validate_trials():
    rows = read('bench.json')
    indexed = {(row['kernel'], row['n']): row for row in rows}
    cases = {(k, n) for k, sizes in SIZES.items() for n in sizes}
    require(set(indexed) == cases and len(rows) == len(cases), 'missing or duplicate benchmark')
    with tempfile.TemporaryDirectory() as td:
        for (kernel, n), row in indexed.items():
            source = materialize(kernel, n, Path(td))
            expected_hash = hashlib.sha256(source.read_bytes()).hexdigest()
            for mode in ('cpp', 'python', 'numpy', *MODES):
                name = f'trials/{kernel}-{n}-{mode}.json'
                t = read(name)
                if mode in MODES:
                    require(t['input_sha256'] == expected_hash, f'stale input in {name}')
                require(math.isclose(t['checksum'], row['checksum'], rel_tol=1e-9), name)
                for kind, times in [('kernel', t['kernel_seconds']), ('process', t['hyperfine']['times'])]:
                    require(len(times) >= 10 and all(math.isfinite(x) and x > 0 for x in times), name)
                    require(stats(times) == row['times'][mode][kind] == t[kind], 'wrong statistics ' + name)
                require(row['ms'][mode] == t['kernel']['median_ms'], 'wrong median ' + name)
            require(row['ratio'] == row['ms']['axiom'] / row['ms']['cpp'], 'wrong C++ ratio')
    return rows


def change(before, after):
    return 100 * (before - after) / before if before else 0


def report():
    matrix = read('verification/matrix.json')
    for mode in ['release', 'debug', 'gccrelease', 'gccdebug', 'asan']:
        result = matrix[mode]
        require(result['ctest_count'] and all(c['returncode'] == 0 for c in result['commands'])
                and '100% tests passed' in (METRICS / 'verification' / (mode + '.log')).read_text(),
                'missing passing matrix record for ' + mode)
    release = matrix['release']
    coverage = read('coverage.json')['data'][0]['totals']
    quality = read('analysis.json')
    require(quality['returncode'] == 0 and quality['translation_units'] > 0, 'static analysis missing')
    ir = read('ir.json')
    bugs = defect_counts()
    fuzz = fuzz_campaigns()
    rows = validate_trials()
    inv = inventory()
    cpu = sum(t['cpu_seconds'] for t in fuzz.values()) / 3600
    executions = sum(t['executions'] for t in fuzz.values())
    crashes = {f for t in fuzz.values() for f in t['crash_artifacts']}
    ratios = [item['ratio'] for item in rows]
    passed = sum(r <= 1.3 for r in ratios)
    hot = sum(bool(t['hot_widths']) for t in ir['kernels'].values())
    total = len(ir['kernels'])
    ab = ir['ab']
    fold = statistics.mean(change(d['raw'], d['folded']) for d in ab.values())
    dce = statistics.mean(change(d['folded'], d['both']) for d in ab.values())
    line = coverage['lines']['percent']
    branch = coverage['branches']['percent']
    median = statistics.median(ratios)
    write('summary.json', dict(source=inv['source'], checks=release['checks'], line_coverage=line,
          branch_coverage=branch, fuzz_executions=executions, fuzz_cpu_hours=cpu, crash_files=len(crashes),
          hot_loops=total, vectorized=hot, mean_fold_percent=fold, mean_dce_percent=dce,
          within_target=passed, cases=len(rows), median_ratio=median))
    lines = ['# Axiom verification results', '',
             f'**{passed} of {len(rows)} cases** met the 1.3× C++ kernel time target. '
             f'The median of the per-case ratios was {median:.3f}×. '
             'See the [method](../bench/README.md), [full statistics](BENCHMARKS.md) and [raw trials](trials).', '',
             '## Kernel timings', '',
             'Medians in milliseconds. O3 keeps bounds checks. The last two comparisons use unchecked O3. '
             'Process times, dispersion, NumPy and GFLOP/s are included in the full statistics.', '',
             '|Kernel|Extent|O0|O2|O3|O0 / O3|O3 unchecked|C++|Axiom / C++|Python / Axiom|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        m = r['ms']
        lines.append(f"|{r['kernel']}|{r['n']:,}|{m['o0']:.4f}|{m['o2']:.4f}|{m['checked']:.4f}|"
                     f"{r['o3_over_o0']:.2f}×|{m['axiom']:.4f}|{m['cpp']:.4f}|{r['ratio']:.3f}×|"
                     f"{r['python_speedup']:.1f}×|")
    lines += ['', '### Output storage and the timer', '',
              'The first run used implicitly zeroed output storage. The next run explicitly zeroed the matrix '
              'and stencil outputs before timing both implementations. The numerical kernels are unchanged. '
              'The columns below show both sets of native medians. They include run-to-run variability. '
              '[Initial trials](initial) · [Separate page fault measurements](first-touch.json)', '',
              '|Case|Initial Axiom ms|Initial C++ ms|Initial ratio|Pre-filled Axiom ms|Pre-filled C++ ms|Pre-filled ratio|',
              '|---|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        key = f"{row['kernel']}-{row['n']}"
        file = METRICS / 'initial' / (key + '.json')
        if file.is_file():
            old = json.loads(file.read_text())
            a, c = (old[k]['kernel']['median_ms'] for k in ('axiom', 'cpp'))
            require(math.isclose(old['axiom']['checksum'], row['checksum'], rel_tol=1e-9), key)
            lines.append(f"|{key}|{a:.4f}|{c:.4f}|{a/c:.3f}×|{row['ms']['axiom']:.4f}|"
                         f"{row['ms']['cpp']:.4f}|{row['ratio']:.3f}×|")
    lines += ['', '## Builds and tests', '',
              f"The [recorded configurations](verification/matrix.json) each passed {release['ctest_count']} CTest entries. "
              f"The release configuration ran {release['checks']} checks. Example and differential checks include multiple flag combinations and do not count distinct programs.",
              '', '|Group|Checks|', '|---|---:|']
    for group in ('unit', 'lit', 'negative', 'differential', 'examples', 'driver', 'inventory', 'version'):
        if group == 'inventory' and group not in release:  # Archived matrices predate the inventory regression.
            continue
        lines.append(f'|{group}|{release[group]}|')
    lines += ['', f"Coverage of src/ reached {line:.2f}% of lines and {branch:.2f}% of branches. "
              f"Clang-tidy reported {len(quality['diagnostics'])} actionable project diagnostics across "
              f"{quality['translation_units']} translation units. The progress log includes suppressed header diagnostics.",
              '', '[Tests](verification) · [Coverage](coverage.txt) · [Static analysis](analysis.json)', '',
              'The sanitizer matrix completed without an ASan or UBSan report. '
              'Check the [recorded options](verification/matrix.json) for local settings. '
              'Leak detection was disabled for the original local sandbox. Hosted CI uses its own settings.',
              '', '## Fuzz campaigns', '',
              '|Target|Seconds|CPU seconds|Executions|Saved files|Exit|',
              '|---|---:|---:|---:|---:|---:|']
    for name, f in fuzz.items():
        lines.append(f"|[{name}](fuzz-{name}.json)|{f['seconds']:.1f}|{f['cpu_seconds']:.1f}|"
                     f"{f['executions']:,}|{f['corpus_files']}|{f['returncode']}|")
    lines += ['', f"{executions:,} executions in approximately {cpu:.3f} CPU-hours. "
              f"Unique crash artifacts recorded across the campaigns numbered {len(crashes)}. "
              'Each archived log covers the compiler at that milestone. '
              'The metadata records any reconstruction of rounded measurements. '
              'Saved files count the corpus on disk at exit, which can differ from the live queue.',
              '', f"The [defect register](../docs/BUGS.md) contains {bugs['entries']} confirmed "
              f"compiler defect(s) and {bugs['fixes_with_test']} regression test(s) for fixes. "
              '[Breakdown by discovery method, phase and severity](bugs.json).', '',
              '## Code inventory', '',
              f"{inv['source']:,} C++ code lines across src/ and include/. Tests have "
              f"{inv['tokei']['tests']} lines recognized by tokei and {inv['axiom_lines']['tests']} "
              f"additional Axiom lines. The frontend has {len(inv['ast'])} AST node kinds, "
              f"{len(inv['tokens'])} token categories and {len(inv['diagnostic_prefixes'])} distinct "
              'diagnostic string prefixes. [Inventory](inventory.json) · [File statistics](loc.json)', '',
              '|Component|Code lines|', '|---|---:|']
    lines.extend(f'|{key}|{count}|' for key, count in inv['tokei'].items())
    front = ir['frontend']
    lines += ['', '## Compilation', '',
              f"On {front['lines']:,} generated lines the median sum of the lexer, parser and type checker "
              f"times yielded {front['lines_per_sec']:,.0f} lines per second. Wall times for compilation "
              'include process launch and linking, with one invocation at each level.', '',
              f"LLVM reported vectorization for {hot}/{total} hot loops ({100*hot/total:.1f}%) in the "
              'no-inline probe. Inlining is enabled in timed builds. A dash indicates no successful loop '
              'vectorization remark for the kernel. [Phase data, widths and remarks](ir.json)', '',
              '|Case|O0 ms|O2 ms|O0 bytes|O2 bytes|Double lanes|', '|---|---:|---:|---:|---:|---:|']
    for name, t in ir['kernels'].items():
        a, b = t['-O0'], t['-O2']
        lines.append(f"|{name}|{a['wall_ns']/1e6:.2f}|{b['wall_ns']/1e6:.2f}|{a['bytes']}|"
                     f"{b['bytes']}|{max(t['hot_widths'], default='—')}|")
    lines += ['', '## Handwritten passes', '',
              f"Folding reduced instruction counts by {fold:.2f}% on average before LLVM optimization. "
              f"DCE removed a further {dce:.2f}% relative to the folded programs. Both values are arithmetic "
              'means of per-program reductions and include test inputs. Code size and runtime are measured separately.',
              '', '|Input|Raw IR|Folded|Reduction|After DCE|Reduction|', '|---|---:|---:|---:|---:|---:|']
    for name, v in ab.items():
        x, y, z = v['raw'], v['folded'], v['both']
        lines.append(f'|{name}|{x}|{y}|{change(x, y):.2f}%|{z}|{change(y, z):.2f}%|')
    (METRICS / 'RESULTS.md').write_text('\n'.join(lines) + '\n')
    readme = Path('README.md')
    start, end = '<!-- benchmark-start -->', '<!-- benchmark-end -->'
    if readme.exists() and start in readme.read_text():
        original = readme.read_text()
        require(original.count(start) == original.count(end) == 1, 'bad README markers')
        table = ['|Kernel|Extent|Axiom ms|C++ ms|Axiom / C++|', '|---|---:|---:|---:|---:|']
        for r in rows:
            m = r['ms']
            table.append(f"|{r['kernel']}|{r['n']:,}|{m['axiom']:.4f}|{m['cpp']:.4f}|{r['ratio']:.3f}×|")
        readme.write_text(original.split(start)[0] + start + '\n\n' + '\n'.join(table) +
                          '\n\n' + end + original.split(end)[1])


if __name__ == '__main__':
    report()
