"""Isolate scalar constant propagation from the other Axiom and LLVM passes."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
from compare_dse import COMPILER, ROOT, sample

INPUTS = ('constant_slots', 'dead_store', 'loops', 'state')
MODES = {'off': [], 'cprop': ['--ir-cprop'], 'dse': ['--ir-dse'],
         'both': ['--ir-cprop', '--ir-dse']}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def graph(source, flags):
    data = subprocess.check_output([COMPILER, source, '--dump-ir', *flags], timeout=30)
    return dict(instructions=len(re.findall(rb'^  \S', data, re.M)),
                loads=len(re.findall(rb'^  %\d+: \w+ = load ', data, re.M)),
                stores=len(re.findall(rb'^  store ', data, re.M)), sha256=digest(data))


def measure(source, level):
    results = {}
    settings = list(MODES)
    # Warm every setting, then rotate the order to reduce timing order bias.
    for step in range(7):
        for setting in settings[step % 4:] + settings[:step % 4]:
            flags = MODES[setting]
            data, row = sample(source, flags, level)
            if not step:
                subprocess.run(['llvm-as-18', '-o', os.devnull], input=data, check=True, timeout=30)
                results[setting] = dict(graph=graph(source, flags),
                                        llvm_instructions=len(re.findall(rb'^  [^ ;\n]', data, re.M)),
                                        llvm_loads=len(re.findall(rb'^  %\S+ = load ', data, re.M)),
                                        llvm_stores=len(re.findall(rb'^  store ', data, re.M)),
                                        llvm_sha256=digest(data), samples=[])
            elif results[setting]['llvm_sha256'] != digest(data):
                raise ValueError(f'unstable LLVM output for {source} {level} {setting}')
            else:
                results[setting]['samples'].append(row)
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
