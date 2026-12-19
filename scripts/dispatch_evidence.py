"""Validate a complete dispatch measurement without claiming new execution."""
import hashlib
from pathlib import Path
import statistics
import re

from graph_runtime_evidence import require, sha
from measure_parallel import (EXTENTS, FLAGS, ROUNDS, SOURCES, TRIALS, WORKERS,
                              checksum, parse_output)


def dispatch_table(rows):
    require(rows and rows[0].get('kind') == 'header', 'missing dispatch header')
    h = rows[0]
    require(h['schema'] == 1 and h['utc'] and h['flags'] == FLAGS and
            h['extents'] == list(EXTENTS) and h['rounds'] == ROUNDS and h['trials'] == TRIALS,
            'wrong dispatch protocol')
    require(re.fullmatch(r'[0-9a-f]{40}',h['revision'])
            and '18.1.8' in h['compiler'] and sha(h['binary_sha256'])
            and h['source_hashes'] == {p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                       for p in SOURCES}, 'wrong dispatch provenance')
    host = h['host']
    cpus = host['affinity']
    require(isinstance(cpus,list) and 2 <= len(cpus) <= 8
            and all(type(i) is int and i >= 0 for i in cpus)
            and cpus == sorted(set(cpus)) and cpus == host['available_cpus'][:8]
            and host['cpu'] and host['architecture'] and host['flags'] and host['ram']
            and host['system'] == 'Linux' and host['release']
            and {item['cpu'] for item in host['topology']} == set(cpus),
            'invalid dispatch host record')
    workers = [w for w in WORKERS if w <= len(cpus)]
    require(h['workers'] == workers and len(rows) == 1+len(EXTENTS)*ROUNDS*len(workers),
            'missing or extra dispatch observations')
    groups, index = {}, 1
    for n in EXTENTS:
        for round_no in range(ROUNDS):
            rotate = round_no % len(workers)
            for position, w in enumerate(workers[rotate:]+workers[:rotate]):
                row = rows[index]
                index += 1
                require(row['kind'] == 'sample' and row['n'] == n and
                        row['requested_workers'] == w and row['round'] == round_no
                        and row['position'] == position, 'wrong dispatch observation order')
                expected = parse_output(row['raw_stdout'])
                require(all(row[k] == v for k,v in expected.items()) and row['actual_workers'] == w
                        and row['checksum'] == checksum(n), 'wrong dispatch output or setup fallback')
                timers = [row['setup_ns'], row['first_ns'], *row['steady_ns'], row['teardown_ns']]
                require(type(row['wall_ns']) is int and len(row['steady_ns']) == TRIALS
                        and all(type(x) is int and x > 0 for x in timers)
                        and sum(timers) <= row['wall_ns'], 'invalid dispatch timing')
                groups.setdefault((n,w),[]).append(row)
    table = ['|Extent|Workers|Create μs|First dispatch μs|Reused μs (min–max)|Reused / serial|Destroy μs|',
             '|---:|---:|---:|---:|---:|---:|---:|']
    for n in EXTENTS:
        def steady(w):
            return [t/1000 for row in groups[n,w] for t in row['steady_ns']]
        baseline = statistics.median(steady(1))
        for w in workers:
            records = groups[n,w]
            setup, first, teardown = (statistics.median(r[key]/1000 for r in records)
                                        for key in ('setup_ns','first_ns','teardown_ns'))
            ts = steady(w)
            median=statistics.median(ts)
            table.append(f'|{n:,}|{w}|{setup:.3f}|{first:.3f}|{median:.3f} ({min(ts):.3f}–{max(ts):.3f})|{median/baseline:.3f}×|{teardown:.3f}|')
    return h, table


def validate_dispatch_race(record, raw):
    require(record['schema'] == 1 and '18.1.8' in record['compiler'] and
            record['flags'] == ['-std=c11','-g','-O1','-Wall','-Wextra','-Werror',
                                '-ffp-contract=off','-pthread','-fsanitize=thread','-I','runtime'] and
            record['settings'] == {'TSAN_OPTIONS':'halt_on_error=1'} and
            type(record['returncode']) is int and record['returncode'] == 0 and
            record['source_hashes'] == {p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                        for p in (*SOURCES,'tests/parallel_dispatch.py')},
            'wrong or failed numerical dispatch race check')
    require(raw == b'PASS nine full-output dispatch cases and eight rejected argument cases\n' and
            record['log_sha256'] == hashlib.sha256(raw).hexdigest(),
            'changed numerical dispatch race outcome')
