"""Validate the focused counted-range frontend campaign and its separate corpus replay."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from range_bounds import cases

REFERENCE = '335af5c861ccd492dab78af153d3ee6e44ff3a23'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError('range frontend campaign: '+message)


def seed_summary(raw, label, count):
    text = raw.decode()
    need(re.findall(r'^INFO: +([0-9]+) files found in build/range-seed-'+label+'$',text,re.M)==[str(count)] and
         re.findall(r'^INFO: Seed: (\d+)$',text,re.M)==['142857'] and
         re.findall(r'^Done (\d+) runs in \d+ second\(s\)$',text,re.M)==[str(count+1)] and
         'ERROR:' not in text and 'runtime error:' not in text,
         'seed initialization '+label)
    final=re.findall(r'^#\d+\s+DONE\s+cov: (\d+) ft: (\d+) ',text,re.M)
    need(len(final)==1,'missing seed coverage summary')
    return tuple(map(int,final[0]))


def validate(campaign, record, raw, original, augmented, archive, replay, root=ROOT):
    pre=record['preflight']
    need(record.get('schema')==1 and pre.get('schema')==1 and pre.get('compiler_revision')==REFERENCE and
         re.fullmatch(r'[0-9a-f]{64}',pre['binary_sha256']) and 'clang version 18.1.' in pre['clang'] and
         {'CMakeLists.txt','CMakePresets.json','tests/fuzz/frontend.cpp','src/parser/parser.cpp','src/sema/sema.cpp'}
         <= pre['sources'].keys() and all(re.fullmatch(r'[0-9a-f]{64}',v) for v in pre['sources'].values()),
         'preflight provenance')
    range_seeds={'tests/fuzz/corpus/range-'+name+'.ax':source for name,source,_ in cases()}
    existing={'tests/fuzz/corpus/'+name+'.ax' for name in
              ('array','bad','small','float-decimal-rounding','float-conversion-ties','float-signed-zero-join',
               'float-unordered-and-infinity','float-malformed-exponent','float-out-of-range')}
    existing.update(('tests/lit/regress/bug003.ax',*(f'tests/errors/type{i}.ax' for i in (55,56,57))))
    need(pre['seeds'].keys()==existing|range_seeds.keys(),'seed inventory')
    for path,item in pre['seeds'].items():
        data=item['source'].encode()
        need(sha(data)==item['sha256'],'seed digest')
        if path in range_seeds:
            need(data==range_seeds[path].encode() and data==(root/path).read_bytes(),'range seed mismatch')
    old=seed_summary(original,'original',len(existing))
    new=seed_summary(augmented,'augmented',len(pre['seeds']))
    need(record['seed_coverage']=={'original':list(old),'augmented':list(new)} and new[0]>old[0],
         'seed coverage discrepancy')
    name=record['campaign']
    need(re.fullmatch(r'frontend-\d{8}T\d{6}Z',name) and campaign['command']==[
        'build/fuzz/fuzz_frontend','build/corpus-'+name,'tests/fuzz/corpus','-max_total_time=180',
        '-max_len=4096','-timeout=10','-print_final_stats=1','-artifact_prefix=tests/fuzz/corpus/regress/'],
         'campaign command')
    log=raw.decode(errors='replace')
    count=campaign['executions']
    need(sha(raw)==record['campaign_log_sha256'] and type(count) is int and count>0 and
         campaign['returncode']==0 and campaign['crash_artifacts']==[] and
         campaign['asan']=='detect_leaks=0:halt_on_error=1' and campaign['ubsan']=='halt_on_error=1:print_stacktrace=1' and
         re.findall(r'^INFO: +([0-9]+) files found in build/corpus-'+name+'$',log,re.M)==['4'] and
         re.findall(r'^INFO: +([0-9]+) files found in tests/fuzz/corpus$',log,re.M)==['15'] and
         re.findall(r'^stat::number_of_executed_units:\s*(\d+)$',log,re.M)==[str(count)] and
         re.findall(r'^Done (\d+) runs in \d+ second\(s\)$',log,re.M)==[str(count)] and
         re.findall(r'^INFO: Seed: (\d+)$',log,re.M)==[str(campaign['seed'])] and
         'ERROR:' not in log and 'runtime error:' not in log,'actual campaign outcome')
    need(record['archive_sha256']==sha(archive) and record['replay_log_sha256']==sha(replay) and
         record['seed_log_sha256']=={'original':sha(original),'augmented':sha(augmented)} and
         record['replay_binary_sha256']==pre['binary_sha256'] and record['replay_returncode']==0 and
         record['replay_command']==['build/fuzz/fuzz_frontend','build/range-replay','-runs=0',
                                    '-seed=142857','-max_len=4096','-timeout=10','-print_final_stats=1'] and
         record['included_in_campaign_totals'] is False,'replay provenance')
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as tar:
        members=tar.getmembers()
        need(all(m.isfile() and re.fullmatch(r'[a-f0-9]{64}\.input',m.name) for m in members) and
             len(members)==len({m.name for m in members}),'duplicate or invalid archive member')
        need({item['sha256']+'.input' for item in pre['seeds'].values()} <= {m.name for m in members},
             'missing initial seed in replay archive')
        for member in members:
            data=tar.extractfile(member).read()
            need(sha(data)+'.input'==member.name,'changed corpus bytes')
    text=replay.decode(errors='replace')
    n=len(members)
    need(n==record['replay_files'] and n>=campaign['corpus_files'] and
         re.findall(r'^INFO: +([0-9]+) files found in build/range-replay$',text,re.M)==[str(n)] and
         re.findall(r'^Done (\d+) runs in \d+ second\(s\)$',text,re.M)==[str(n+1)] and
         re.findall(r'^stat::number_of_executed_units:\s*(\d+)$',text,re.M)==[str(n+1)] and
         'ERROR:' not in text and 'runtime error:' not in text,'incomplete independent replay')
    return old,new,n,n+1
