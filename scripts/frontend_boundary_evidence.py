"""Archive/replay the focused float-literal frontend corpus, excluding replay from fuzz totals."""
import argparse
import gzip
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REVISION = 'd30830cffd4601ab8cc975a77f221c6b9e588b86'
WRITABLE = ('tests/lit/regress/bug003.ax', 'tests/errors/type55.ax',
            'tests/errors/type56.ax', 'tests/errors/type57.ax')
FLOAT_SEEDS = ('float-decimal-rounding.ax', 'float-conversion-ties.ax',
               'float-signed-zero-join.ax', 'float-unordered-and-infinity.ax',
               'float-malformed-exponent.ax', 'float-out-of-range.ax')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError('frontend boundary campaign: ' + message)


def validate(campaign, record, raw, archive, replay_log, root=ROOT):
    pre = record['preflight']
    need(record['schema']==pre['schema']==1 and pre['revision']==REVISION and
         re.fullmatch(r'[0-9a-f]{64}',pre['binary_sha256']) and
         re.search(r'clang version 18\.1\.',pre['clang']) and
         all(re.fullmatch(r'[0-9a-f]{64}',d) for d in pre['source_sha256'].values()) and
         {'CMakeLists.txt','CMakePresets.json','src/lexer/lexer.cpp','src/parser/parser.cpp',
          'src/sema/sema.cpp','tests/fuzz/frontend.cpp'} <= pre['source_sha256'].keys(), 'pre-run provenance')
    corpus_sources = tuple('tests/fuzz/corpus/'+p for p in ('array.ax','bad.ax','small.ax',*FLOAT_SEEDS))
    keys = set(WRITABLE+corpus_sources)
    need(keys==pre['seed_sha256'].keys()==pre['seed_sources'].keys(), 'seed inventory')
    for key in keys:
        source=pre['seed_sources'][key].encode()
        need(sha(source)==pre['seed_sha256'][key], 'seed bytes')
        # The six new seeds are deliberately checked in; future source changes
        # must retain the exact measured seed version in the archive.
        if key in tuple('tests/fuzz/corpus/'+p for p in FLOAT_SEEDS):
            need((root/key).read_bytes()==source, 'checked-in boundary seed changed')
    name=record['campaign']
    need(re.fullmatch(r'frontend-\d{8}T\d{6}Z',name) and campaign['command']==[
        'build/fuzz/fuzz_frontend','build/corpus-'+name,'tests/fuzz/corpus','-max_total_time=180',
        '-max_len=4096','-timeout=10','-print_final_stats=1','-artifact_prefix=tests/fuzz/corpus/regress/'],
         'campaign command')
    need(sha(raw)==record['campaign_log_sha256'] and campaign['returncode']==0 and
         campaign['crash_artifacts']==[] and campaign['executions']>0 and
         campaign['asan']=='detect_leaks=0:halt_on_error=1' and
         campaign['ubsan']=='halt_on_error=1:print_stacktrace=1', 'campaign outcome')
    log=raw.decode(errors='replace')
    need(re.findall(r'^INFO:\s+(\d+) files found in build/corpus-'+name+r'$',log,re.M)==['4'] and
         re.findall(r'^INFO:\s+(\d+) files found in tests/fuzz/corpus$',log,re.M)==['9'] and
         re.findall(r'^stat::number_of_executed_units:\s*(\d+)$',log,re.M)==[str(campaign['executions'])] and
         re.findall(r'^Done (\d+) runs in \d+ second\(s\)$',log,re.M)==[str(campaign['executions'])] and
         re.findall(r'^INFO: Seed: (\d+)$',log,re.M)==[str(campaign['seed'])] and
         'ERROR:' not in log and 'runtime error:' not in log,'raw campaign completion')
    need(record['archive_sha256']==sha(archive) and record['replay_log_sha256']==sha(replay_log) and
         record['replay_binary_sha256']==pre['binary_sha256'] and record['replay_returncode']==0 and
         record['replay_command']==['build/fuzz/fuzz_frontend','build/frontend-boundary-replay',
                    '-runs=0','-max_len=4096','-timeout=10','-print_final_stats=1'] and
         record['included_in_campaign_totals'] is False,'replay identity')
    initial={Path(p).name:pre['seed_sources'][p].encode() for p in WRITABLE}
    seen=set()
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as bundle:
        for member in bundle:
            need(member.isfile() and 0<member.size<=4096 and member.name not in seen,
                 'invalid corpus member')
            data=bundle.extractfile(member).read()
            need(initial.get(member.name)==data or member.name==hashlib.sha1(data).hexdigest(),
                 'corpus member identity')
            seen.add(member.name)
    need(initial.keys()<=seen and len(seen)==campaign['corpus_files']==record['corpus_files'],'corpus inventory')
    log=replay_log.decode(errors='replace')
    need(re.findall(r'^INFO:\s+(\d+) files found in build/frontend-boundary-replay$',log,re.M)==[str(len(seen))] and
         re.findall(r'^Done (\d+) runs in \d+ second\(s\)$',log,re.M)==[str(record['replay_executions'])] and
         re.findall(r'^stat::number_of_executed_units:\s*(\d+)$',log,re.M)==[str(record['replay_executions'])] and
         record['replay_executions']>=len(seen) and 'ERROR:' not in log and 'runtime error:' not in log,
         'replay completion')
    return campaign['executions'],len(seen),record['replay_executions']


def capture(output):
    """Write seed/source hashes before launching the actual campaign."""
    need(not output.exists(), 'unused preflight path')
    paths=sorted([*Path('src').rglob('*.cpp'),*Path('include').rglob('*.hpp'),
                  Path('CMakeLists.txt'),Path('CMakePresets.json'),Path('tests/fuzz/frontend.cpp')])
    seeds=sorted([*Path('tests/fuzz/corpus').glob('*.ax'),*(Path(p) for p in WRITABLE)])
    record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),
                revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                binary_sha256=sha(Path('build/fuzz/fuzz_frontend').read_bytes()),
                clang=subprocess.check_output(['clang-18','--version'],text=True).splitlines()[0],
                source_sha256={str(p):sha(p.read_bytes()) for p in paths},
                seed_sha256={str(p):sha(p.read_bytes()) for p in seeds},
                seed_sources={str(p):p.read_text() for p in seeds})
    output.write_text(json.dumps(record,indent=2)+'\n')


def collect(campaign_path, preflight_path, prefix):
    campaign=json.loads(campaign_path.read_text())
    pre=json.loads(preflight_path.read_text())
    raw=gzip.decompress(campaign_path.with_suffix('.log.gz').read_bytes())
    name=campaign_path.stem.removeprefix('fuzz-')
    binary=Path(campaign['command'][0]); corpus=Path(campaign['command'][1])
    need(binary==Path('build/fuzz/fuzz_frontend') and corpus==Path('build/corpus-'+name) and
         sha(binary.read_bytes())==pre['binary_sha256'],'actual binary')
    for path,digest in {**pre['source_sha256'],**pre['seed_sha256']}.items():
        need(sha(Path(path).read_bytes())==digest,'source or seed changed: '+path)
    directory=Path('build/frontend-boundary-replay')
    paths=[Path(str(prefix)+suffix) for suffix in ('.tar.gz','-replay.log.gz','-replay.json')]
    need(not directory.exists() and not any(p.exists() for p in paths),'unused archive paths')
    directory.mkdir()
    tarbytes=io.BytesIO()
    with tarfile.open(fileobj=tarbytes,mode='w') as bundle:
        for p in sorted(corpus.iterdir()):
            need(p.is_file() and not p.is_symlink(),'regular corpus file')
            data=p.read_bytes(); (directory/p.name).write_bytes(data)
            info=tarfile.TarInfo(p.name); info.size=len(data); bundle.addfile(info,io.BytesIO(data))
    archive=gzip.compress(tarbytes.getvalue(),mtime=0)
    command=[str(binary),str(directory),'-runs=0','-max_len=4096','-timeout=10','-print_final_stats=1']
    result=subprocess.run(command,env=dict(os.environ,ASAN_OPTIONS=campaign['asan'],UBSAN_OPTIONS=campaign['ubsan']),
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
    log=result.stdout.replace(os.fsencode(Path.cwd())+b'/',b'./')
    counts=re.findall(rb'^stat::number_of_executed_units:\s*(\d+)$',log,re.M)
    record=dict(schema=1,campaign=name,preflight=pre,campaign_log_sha256=sha(raw),archive_sha256=sha(archive),
                replay_log_sha256=sha(log),replay_binary_sha256=sha(binary.read_bytes()),replay_returncode=result.returncode,
                replay_command=command,replay_executions=int(counts[0]) if len(counts)==1 else None,
                corpus_files=len(list(directory.iterdir())),included_in_campaign_totals=False)
    if result.returncode:
        (directory/'failed-replay.log').write_bytes(log)
        raise RuntimeError('replay failed; retain private failure')
    counts=validate(campaign,record,raw,archive,log)
    paths[0].write_bytes(archive);paths[1].write_bytes(gzip.compress(log,mtime=0));paths[2].write_text(json.dumps(record,indent=2)+'\n')
    print('Campaign executions, archived files, replay executions (excluded):',*counts)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('campaign',type=Path,nargs='?')
    p.add_argument('preflight',type=Path,nargs='?')
    p.add_argument('prefix',type=Path,nargs='?')
    p.add_argument('--capture',type=Path)
    a=p.parse_args()
    if a.capture and not any((a.campaign,a.preflight,a.prefix)):
        capture(a.capture)
    elif not a.capture and all((a.campaign,a.preflight,a.prefix)):
        collect(a.campaign,a.preflight,a.prefix)
    else:
        p.error('use --capture OUTPUT or CAMPAIGN PREFLIGHT PREFIX')
