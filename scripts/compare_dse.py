"""Measure graph dead store elimination separately from syntax-tree and LLVM passes."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
COMPILER = 'build/release/axc'
INPUTS = ('dead_store', 'liveness', 'loops', 'state')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def graph(source, flags):
    data = subprocess.check_output([COMPILER, source, '--dump-ir', *flags], timeout=30)
    return dict(instructions=len(re.findall(rb'^  \S', data, re.M)),
                stores=len(re.findall(rb'^  store ', data, re.M)), sha256=digest(data))


def sample(source, flags, level):
    command = [COMPILER, str(source), '--via-ir', '--no-fold', '--no-dce', *flags,
               level, '--time-passes', '--emit-llvm']
    start = time.monotonic_ns()
    run = subprocess.run(command, check=True, capture_output=True, timeout=30)
    elapsed = time.monotonic_ns() - start
    phases = dict((name, int(ns)) for name, ns in
                  re.findall(r'^(\w+) (\d+) ns$', run.stderr.decode(), re.M))
    if not {'irgen', 'llvm', 'emit'} <= phases.keys():
        raise ValueError('missing phase measurements')
    return run.stdout, dict(wall_ns=elapsed, irgen_ns=phases['irgen'], llvm_ns=phases['llvm'])


def measure(source, level):
    results = {}
    # Warm each option once and alternate the order of the measured pairs.
    for step in range(7):
        for enabled in ((False, True) if step % 2 == 0 else (True, False)):
            flags = ['--ir-dse'] if enabled else []
            data, row = sample(source, flags, level)
            key = 'on' if enabled else 'off'
            if step == 0:
                subprocess.run(['llvm-as-18', '-o', os.devnull], input=data, check=True, timeout=30)
                # The selected scalar fixtures emit single-line instructions.
                results[key] = dict(graph=graph(source, flags),
                                    llvm_instructions=len(re.findall(rb'^  [^ ;\n]', data, re.M)),
                                    llvm_stores=len(re.findall(rb'^  store ', data, re.M)),
                                    llvm_sha256=digest(data), samples=[])
            elif results[key]['llvm_sha256'] != digest(data):
                raise ValueError(f'unstable LLVM output for {source} {level} {key}')
            else:
                results[key]['samples'].append(row)
    return results


def main():
    os.chdir(ROOT)
    core = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {core})
    cpu = next(line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
               if line.startswith('model name'))
    result = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  version=subprocess.check_output([COMPILER, '--version'], text=True).strip(),
                  compiler_sha256=digest(Path(COMPILER).read_bytes()), cpu=cpu, core=core,
                  os=platform.platform(), inputs={})
    for name in INPUTS:
        source = Path('tests/lit/ir') / (name + '.ax')
        result['inputs'][str(source)] = dict(sha256=digest(source.read_bytes()),
                                             modes={level: measure(source, level)
                                                    for level in ('-O0', '-O2')})
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
