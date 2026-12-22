"""Validate red/green streamed ELF bytes and the real link-and-run observations."""
import hashlib
from pathlib import Path
import re

PASS = ('Object pipe: direct and graph O0/O3 ELF streams match '
        'named/seekable/append/positioned output; ENOSPC is diagnosed PASS')
SAMPLES = ('dot.ax', 'matmul.ax')
LEVELS = ('-O0', '-O3')
ROUTES = ([], ['--via-ir'])
STREAMS = ('pipe', 'seekable', 'append-empty', 'append-prefix', 'positioned', 'full')
PREFIX = b'object stream prefix\n'


def validate(record, detail, root=Path('.')):
    def need(ok, why):
        if not ok:
            raise ValueError('object stream evidence: '+why)

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    def hexhash(v, n=64):
        return isinstance(v, str) and re.fullmatch('[0-9a-f]{'+str(n)+'}', v) is not None

    need(isinstance(record, dict) and type(record.get('schema')) is int and record['schema']==1 and
         hexhash(record.get('baseline_revision'),40) and
         all(hexhash(record.get(k)) for k in ('baseline_sha256','candidate_sha256','candidate_source_sha256')) and
         record['baseline_sha256'] != record['candidate_sha256'] and
         record.get('test_sha256') == digest((root/'tests/object_stream.py').read_bytes()), 'source and compiler identity')
    old, new = record.get('red_test'), record.get('green_test')
    need(isinstance(old, dict) and old.get('returncode')==1 and
         isinstance(old.get('log'), str) and 'AssertionError:' in old['log'] and 'cannot write output' in old['log'],
         'red test')
    need(isinstance(new, dict) and new.get('returncode')==0 and new.get('log')==PASS+'\n' and
         detail.splitlines().count(PASS)==1, 'green test')
    rows=record.get('rows')
    want=[]
    for name in SAMPLES:
        want.extend((name,level,route,revision,stream) for level in LEVELS for route in ROUTES
                    for revision in ('baseline','candidate') for stream in STREAMS)
        want.append((name,None,None,None,'linked-pipe'))
    need(isinstance(rows,list) and all(isinstance(r,dict) for r in rows) and
         [(r.get('case'),r.get('level'),r.get('route'),r.get('revision'),r.get('stream')) for r in rows]==want,
         'observation inventory')
    names={name:digest((root/'examples'/name).read_bytes()) for name in SAMPLES}
    oracles={}
    mismatches=0
    good=0
    errors=0
    linked=0
    for row in rows:
        name, stream=row['case'], row['stream']
        need(row.get('source_sha256')==names[name] and type(row.get('returncode')) is int and
             isinstance(row.get('stderr'),str), 'source or result identity')
        if stream=='linked-pipe':
            need(row['returncode']==0 and not row['stderr'] and
                 row.get('stdout')==(root/'examples'/Path(name).with_suffix('.out')).read_text() and
                 row.get('object_sha256')==oracles[(name,'-O3',(),False)][0], 'linked object or expected program output')
            linked+=1
            continue
        if stream=='full':
            need(row['returncode']==1 and 'cannot write output' in row['stderr'], 'ENOSPC disposition')
            errors+=1
            continue
        need(all(hexhash(row.get(k)) for k in ('sha256','expected_sha256')) and
             all(type(row.get(k)) is int and row[k]>0 for k in ('bytes','expected_bytes')) and
             type(row.get('match')) is bool, 'object byte record')
        actual=(row['sha256'],row['bytes'])
        expected=(row['expected_sha256'],row['expected_bytes'])
        need(row['match']==(actual==expected), 'byte comparison')
        prefixed=stream in ('append-prefix','positioned')
        key=(name,row['level'],tuple(row['route']),prefixed)
        previous=oracles.setdefault(key,expected)
        need(previous==expected,'cohort named object identity')
        if prefixed:
            need(expected[1]==oracles[(name,row['level'],tuple(row['route']),False)][1]+len(PREFIX),'prefix length')
        if row['revision']=='candidate' or stream=='seekable':
            need(row['returncode']==0 and row['match'] and not row['stderr'],'successful stream')
            if row['revision']=='candidate':
                good+=1
        else:
            # The old pipe returned an error after writing bytes. Append and
            # positioned files silently reported success with incorrect bytes.
            need(not row['match'],'baseline mismatch')
            if stream=='pipe':
                need(row['returncode']==1 and 'cannot write output' in row['stderr'],'baseline pipe error')
            else:
                need(row['returncode']==0 and not row['stderr'],'baseline silent corruption')
            mismatches+=1
    return good,mismatches,errors,linked
