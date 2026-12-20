"""Validate the ten-run remeasurement without counting duplicate workloads."""
import math
from pathlib import Path
import re
import shlex
import statistics

from boundary_bench import ACCEPTED,CASES,MODES,THREADS,digest,expected,source,parse_output
from boundary_evidence import observation,sha
from boundary_hyperfine import HISTORICAL_SOURCES,order
from matvec_bench import CAPTURE,ROUNDS


def need(condition,message):
    if not condition:raise ValueError('boundary Hyperfine: '+message)


def validate(data, root=Path('.')):
    return validate_cohort(data,root,CASES,MODES,HISTORICAL_SOURCES,source,expected,order,
                           'boundary_saxpy.py',runner='bench/boundary_hyperfine.py',
                           require_matching_binary=True)


def validate_cohort(data,root,cases_spec,modes_spec,source_files,emit,oracle_for,
                    mode_order,python_filename,runner=None,require_matching_binary=False):
    need(type(data.get('schema')) is int and data['schema']==1 and
         data.get('accepted')==ACCEPTED and re.fullmatch('[0-9a-f]{40}',data.get('revision','')) and
         isinstance(data.get('utc'),str) and data['utc'].endswith('+00:00') and
         sha(data.get('compiler_sha256')) and sha(data.get('reference_sha256')),'provenance')
    sources=data.get('sources',{})
    need(set(sources)==set(source_files) and all(sources[p]==digest((root/p).read_bytes()) for p in sources)
         and (runner is None or data.get('runner_sha256')==digest((root/runner).read_bytes())),'source inventory')
    host=data.get('host',{})
    cpus=host.get('allowed_cpus')
    need(type(host.get('core')) is int and host['core']>=0 and host.get('threads')==THREADS and
         all(isinstance(host.get(k),str) and host[k] for k in ('cpu','os','clang','python','numpy')) and
         isinstance(host.get('simd'),list) and type(host.get('logical_cpus')) is int and host['logical_cpus']>0
         and isinstance(cpus,list) and all(type(c) is int and c>=0 for c in cpus)
         and cpus==sorted(set(cpus)) and len(cpus)<=host['logical_cpus'] and host['core'] in cpus
         and type(host.get('visible_mem_kib')) is int and host['visible_mem_kib']>0
         and isinstance(host.get('llvm'),str) and host['llvm'].startswith('18.')
         and isinstance(host.get('hyperfine'),str) and host['hyperfine'].startswith('hyperfine '),'complete host metadata')
    need(data.get('capture_source')==CAPTURE and data.get('capture_sha256')==digest(CAPTURE.encode()),'capture')
    need(data.get('modes')==modes_spec and list(data['modes'])==list(modes_spec)
         and data.get('rounds')==ROUNDS and data.get('warmups')==1,'mode inventory')
    cases=data.get('cases',[])
    need([(c.get('n'),c.get('repeats')) for c in cases]==list(cases_spec),'case inventory')
    rows=[]
    for ordinal,(case,(n,repeats)) in enumerate(zip(cases,cases_spec)):
        oracle=oracle_for(n,repeats);label=f'n={n}'
        need(case.get('source_sha256')==digest(emit(n,repeats).encode()) and
             case.get('expected_sha256')==digest(oracle),label+' source and oracle')
        binaries=case.get('binaries',{})
        need(set(binaries)==set(modes_spec)-{'python','numpy'} and all(sha(v) for v in binaries.values()),label+' binaries')
        ref=case.get('reference',{})
        need(sha(ref.get('binary_sha256')) and
             (not require_matching_binary or ref['binary_sha256']==binaries['direct-unchecked']),label+' accepted binary')
        observation(ref,oracle,label+' reference')
        runs=case.get('mode_runs',[])
        need([r.get('mode') for r in runs]==mode_order(ordinal),label+' mode order')
        times={}
        for run in runs:
            mode=run['mode'];hf=run.get('hyperfine',{});raw=hf.get('times',[])
            exits=hf.get('exit_codes',[])
            need(len(raw)==ROUNDS and all(type(t) in (float,int) and math.isfinite(t) and t>0 for t in raw)
                 and exits==[0]*ROUNDS and all(type(e) is int for e in exits),label+' Hyperfine samples')
            for key,want in [('mean',statistics.mean(raw)),('median',statistics.median(raw)),
                             ('stddev',statistics.stdev(raw)),('min',min(raw)),('max',max(raw))]:
                got=hf.get(key)
                need(type(got) in (float,int) and math.isclose(got,want,rel_tol=1e-9,abs_tol=1e-12),
                     label+' Hyperfine statistics')
            cmd=shlex.split(hf.get('command',''))
            need(cmd and Path(cmd[0]).name=='capture',label+' capture command')
            if mode in ('python','numpy'):
                need(len(cmd)==6 and Path(cmd[2]).name==python_filename
                     and cmd[3:]==[mode,str(n),str(repeats)],label+' Python command')
            else:
                need(len(cmd)==2 and Path(cmd[1]).name==mode,label+' native command')
            need(isinstance(run.get('hyperfine_stdout'),str) and isinstance(run.get('hyperfine_stderr'),str),label+' Hyperfine log')
            samples=run.get('samples',[])
            need([r.get('round') for r in samples]==list(range(-1,ROUNDS)),label+' observation inventory')
            warm=samples[0];elapsed=warm.get('kernel_seconds')
            need(isinstance(elapsed,str) and type(warm.get('returncode')) is int and warm['returncode']==0 and
                 warm.get('stderr_sha256')==digest(b'') and warm.get('output_sha256')==digest(oracle) and
                 'wall_ns' not in warm,label+' warmup')
            try:parse_output(elapsed.encode('ascii')+b'\n'+oracle,oracle)
            except (ValueError,UnicodeError) as e:raise ValueError('boundary Hyperfine: '+label+' warmup timing') from e
            need(warm.get('stdout_sha256')==digest(elapsed.encode('ascii')+b'\n'+oracle),label+' warmup output')
            kernel=[]
            for i,r in enumerate(samples[1:]):
                need(r.get('wall_ns')==round(raw[i]*1e9),label+' process timing')
                kernel.append(observation(r,oracle,label))
            times[mode]=dict(median=statistics.median(kernel),low=min(kernel),high=max(kernel),
                             stddev=statistics.stdev(kernel),process_ms=statistics.median(raw)*1e3,
                             process_min_ms=min(raw)*1e3,process_stddev_ms=statistics.stdev(raw)*1e3)
        rows.append(dict(n=n,repeats=repeats,times=times))
    return rows
