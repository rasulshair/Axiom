#!/usr/bin/env python3
"""Measure team creation, cold dispatch, reused dispatch and teardown independently."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('runtime/axiom_parallel.c', 'runtime/axiom_parallel.h',
           'bench/cpp/parallel_dispatch.c', 'bench/measure_parallel.py')
FLAGS = ['-std=c11', '-O3', '-DNDEBUG', '-Wall', '-Wextra', '-Werror',
         '-ffp-contract=off', '-pthread', '-I', 'runtime']
EXTENTS = (1024, 1000000)
WORKERS = (1, 2, 4, 8)
ROUNDS = 4
TRIALS = 5


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checksum(n):
    # The input pair repeats over exactly 35 elements.
    period = [i % 7 + 2*(i % 5) for i in range(35)]
    blocks, tail = divmod(n, len(period))
    return blocks * sum(period) + sum(period[:tail])


def parse_output(raw):
    values = [int(line) for line in raw.splitlines()]
    if len(values) != TRIALS+5:
        raise ValueError('invalid dispatch output length')
    return dict(actual_workers=values[0], setup_ns=values[1],
                first_ns=values[2], steady_ns=values[3:3+TRIALS],
                teardown_ns=values[-2], checksum=values[-1])


def host_info(cpus, available):
    cpu = Path('/proc/cpuinfo').read_text()
    model = next(line.split(':',1)[1].strip() for line in cpu.splitlines()
                 if line.startswith('model name'))
    topology = []
    for block in cpu.split('\n\n'):
        fields = dict((key.strip(), value.strip()) for key, value in
                      (line.split(':',1) for line in block.splitlines() if ':' in line))
        if 'processor' in fields and int(fields['processor']) in cpus:
            topology.append(dict(cpu=int(fields['processor']), package=fields.get('physical id'),
                                 core=fields.get('core id')))
    flags = next(line.split(':',1)[1].strip().split() for line in cpu.splitlines()
                 if line.startswith('flags'))
    ram = next(line.split(':',1)[1].strip() for line in Path('/proc/meminfo').read_text().splitlines()
               if line.startswith('MemTotal:'))
    return dict(cpu=model, system=platform.system(), release=platform.release(),
                architecture=platform.machine(), affinity=cpus, available_cpus=available,
                topology=topology, flags=flags, ram=ram)


def measure(output):
    os.chdir(ROOT)
    available = sorted(os.sched_getaffinity(0))
    cpus = available[:8]
    workers = [w for w in WORKERS if w <= len(cpus)]
    if len(workers) < 2:
        raise RuntimeError('at least two available CPUs required')
    with tempfile.TemporaryDirectory(prefix='axiom-parallel-bench-') as work:
        binary = Path(work)/'dispatch'
        subprocess.run(['clang-18', *FLAGS, 'runtime/axiom_parallel.c',
                        'bench/cpp/parallel_dispatch.c', '-o', str(binary)], check=True)
        os.sched_setaffinity(0, cpus)
        rows = [dict(kind='header', schema=1, utc=datetime.now(timezone.utc).isoformat(),
                     revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                     compiler=subprocess.check_output(['clang-18','--version'],text=True).splitlines()[0],
                     flags=FLAGS, source_hashes={p:digest(p) for p in SOURCES},
                     binary_sha256=digest(binary), host=host_info(cpus, available), extents=list(EXTENTS),
                     workers=workers, rounds=ROUNDS, trials=TRIALS)]
        for n in EXTENTS:
            for round_no in range(ROUNDS):
                rotate = round_no % len(workers)
                for position, w in enumerate(workers[rotate:]+workers[:rotate]):
                    start = time.monotonic_ns()
                    result = subprocess.run([str(binary),str(n),str(w),str(TRIALS)],
                                            capture_output=True,text=True,timeout=120,check=True)
                    wall = time.monotonic_ns()-start
                    if result.stderr:
                        raise RuntimeError(result.stderr)
                    parsed = parse_output(result.stdout)
                    if parsed['actual_workers'] != w:
                        raise RuntimeError('unexpected setup fallback during benchmark')
                    if parsed['checksum'] != checksum(n):
                        raise RuntimeError('independent checksum mismatch')
                    rows.append(dict(kind='sample', n=n, requested_workers=w, round=round_no,
                                     position=position, wall_ns=wall, raw_stdout=result.stdout, **parsed))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as f:
        for row in rows:
            f.write(json.dumps(row,separators=(',',':'))+'\n')
    print(f'{len(rows)-1} verified process observations saved to {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    measure(args.output.resolve())
