#!/usr/bin/env python3
"""Diagnose first writes in the timed loop. Run separately from the throughput suite."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from trials import host

# These wrappers observe a separate executable. Timed trials never include them.
WRAP = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
static long faults(void) {
    struct rusage r;
    if (getrusage(RUSAGE_SELF, &r) != 0) abort();
    return r.ru_minflt;
}
#ifdef __cplusplus
#include "kernels.hpp"
#include <iomanip>
#include <iostream>
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    reference::Input in(argv[1], std::stoull(argv[2]));
    auto initial = faults();
    in.run();
    auto delta = faults() - initial;
    std::cout << std::setprecision(17) << in.checksum() << "\n";
    std::cerr << delta << "\n";
}
#else
double __real_ax_clock(void);
double __wrap_ax_clock(void) {
    static long initial;
    static int started;
    if (!started) {
        initial = faults();
        started = 1;
    } else {
        fprintf(stderr, "%ld\n", faults() - initial);
    }
    return __real_ax_clock();
}
#endif
'''

def profile(command, core):
    counts = []
    sums = set()
    for _ in range(5):
        p = subprocess.run(['taskset', '-c', str(core), *command],
                           check=True, capture_output=True, text=True)
        counts.append(int(p.stderr))
        sums.add(float(p.stdout.splitlines()[0]))
    if len(sums) != 1:
        raise ValueError('inconsistent output')
    return dict(minor_faults=counts, checksum=sums.pop())

def run(core, work):
    results = dict(host=host(core), page_size=os.sysconf('SC_PAGESIZE'), cases={})
    cpp, c, ref = work/'sample.cpp', work/'sample.c', work/'ref'
    cpp.write_text(WRAP)
    c.write_text(WRAP)
    subprocess.run(['clang++-18', '-std=c++20', '-march=native', '-O3',
                    '-Ibench/cpp', cpp, '-o', ref], check=True)
    for kind, n, output in [('stencil', 512, 'b'), ('stencil', 1024, 'b'), ('matmul', 1024, 'c')]:
        source = Path('bench/kernels', kind + '.ax').read_text()
        extent = re.search(r'\[f64;\s*(\d+)', source)[1]
        source = re.sub(r'\b' + extent + r'\b', str(n), source)
        key = f'{kind}-{n}'
        cases = results['cases'][key] = dict(cpp=profile([ref, kind, str(n)], core))
        # Compare identical code with and without an explicit pre-timer zero fill.
        init = f'    for i in 0..{n} {{ for j in 0..{n} {{ {output}[i,j] = 0.0; }} }}\n'
        start = '    let start = clock();'
        if source.count(start) != 1:
            raise ValueError('unexpected timing block')
        original = source.replace(init, '')
        for variant, text in [('implicit', original), ('explicit', original.replace(start, init+start))]:
            src, obj, exe = work/'sample.ax', work/'sample.o', work/'ax'
            src.write_text(text)
            subprocess.run(['build/release/axc', src, '-O3', '--unchecked', '-march=native',
                            '-c', '-o', obj], check=True)
            subprocess.run(['clang-18', '-O2', c, obj, 'build/release/libaxiom_rt.a',
                            '-Wl,--wrap=ax_clock', '-lm', '-o', exe], check=True)
            cases[variant] = profile([exe], core)
            if cases[variant]['checksum'] != cases['cpp']['checksum']:
                raise ValueError(f'wrong result for {key} {variant}')
        print(key, {k: v['minor_faults'] for k, v in cases.items()})
    return results

if __name__ == '__main__':
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    with tempfile.TemporaryDirectory() as td:
        result = run(parser.parse_args().core, Path(td))
    Path('metrics').mkdir(exist_ok=True)
    Path('metrics/first-touch.json').write_text(json.dumps(result, indent=2)+'\n')
