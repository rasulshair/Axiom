"""Compare constant propagation's compiler memory and latency on sequential branches.

Linux reports child max RSS in KiB. The baseline and candidate optimized dumps must be
byte-identical for each generated program. This measures compiler
execution only, not generated program runtime.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile
import time


SIZES = (100, 300, 600, 1000)
SAMPLES = 5
MODES = ('baseline', 'candidate', 'raw')


def source(n):
    return ('fn f(flag:bool)->i64 {let mut x=1;\n' +
            n * 'print(x); if flag {x=1;} else {x=1;}\n' +
            'return x;} fn main()->i64{return 0;}\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def measure(compiler, program, output, propagation):
    args = [str(compiler), '--dump-ir']
    if propagation:
        args.append('--ir-cprop')
    args.append(str(program))
    start = time.monotonic_ns()
    pid = os.posix_spawn(args[0], args, os.environ, file_actions=[
        (os.POSIX_SPAWN_OPEN, 1, str(output), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)])
    _, status, usage = os.wait4(pid, 0)
    elapsed = time.monotonic_ns() - start
    if os.waitstatus_to_exitcode(status) != 0:
        raise RuntimeError(f'Failed dump: {args}')
    return dict(wall_ns=elapsed, max_rss_kib=usage.ru_maxrss, dump_sha256=sha(output))


def compare(baseline, candidate, cpu):
    baseline, candidate = Path(baseline).resolve(), Path(candidate).resolve()
    os.sched_setaffinity(0, {cpu})
    cpuinfo = Path('/proc/cpuinfo').read_text()
    model = next(line.split(':', 1)[1].strip() for line in cpuinfo.splitlines()
                 if line.startswith('model name'))
    report = dict(machine=platform.machine(), kernel=platform.release(), cpu=cpu, cpu_model=model,
                  binaries={'baseline': sha(baseline), 'candidate': sha(candidate)}, cases={})
    with tempfile.TemporaryDirectory() as tmp:
        program, output = Path(tmp) / 'input.ax', Path(tmp) / 'graph.txt'
        for n in SIZES:
            program.write_text(source(n))
            modes = dict.fromkeys(MODES)
            for mode in MODES:
                modes[mode] = dict(samples=[])
            for repetition in range(-1, SAMPLES):
                # One unrecorded warmup per variant, then rotate order to
                # reduce systematic effects from host activity and caches.
                k = (repetition + 1) % len(MODES)
                for mode in MODES[k:] + MODES[:k]:
                    binary = baseline if mode == 'baseline' else candidate
                    row = measure(binary, program, output, mode != 'raw')
                    if repetition >= 0:
                        modes[mode]['samples'].append(row)
            optimized = {row['dump_sha256'] for mode in ('baseline', 'candidate')
                         for row in modes[mode]['samples']}
            raw = {row['dump_sha256'] for row in modes['raw']['samples']}
            if len(optimized) != 1 or len(raw) != 1 or optimized == raw:
                raise ValueError(f'Unexpected graph identity at {n} branches')
            report['cases'][str(n)] = dict(source_sha256=sha(program), modes=modes)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('candidate')
    parser.add_argument('--cpu', type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    print(json.dumps(compare(args.baseline, args.candidate, args.cpu), indent=2))
