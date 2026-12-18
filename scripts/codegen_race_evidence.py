"""Fail-closed validation of instrumented compiled parallel callback records."""
import hashlib
import json
from pathlib import Path
import re

from graph_runtime_evidence import require, sha
from verify_compiled_parallel import CASES, FLAGS, SOURCES, program, callback


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_codegen_race(folder):
    require({p.name for p in folder.iterdir()}=={'header.json',*(f'{n}-{w}-o{level}.json' for n,w,level in CASES)},
            'wrong compiled race evidence inventory')
    h=json.loads((folder/'header.json').read_text())
    require(h['kind']=='header' and h['schema']==1 and h['utc'] and
            re.fullmatch(r'[0-9a-f]{40}',h['revision']) and sha(h['compiler_sha256'])
            and '18.1.8' in h['compiler_version'] and '18.1.8' in h['clang'] and
            h['flags']==FLAGS and h['settings']=={'TSAN_OPTIONS':'halt_on_error=1'} and
            h['cases']==[list(c) for c in CASES] and
            h['source_hashes']=={p:digest(Path(p).read_bytes()) for p in SOURCES},
            'wrong compiled race provenance')
    total=0
    for n,w,level in CASES:
        r=json.loads((folder/f'{n}-{w}-o{level}.json').read_text())
        require(r['kind']=='case' and (r['n'],r['workers'],r['level'])==(n,w,level) and
                r['source_sha256']==digest(program(n).encode()) and
                all(sha(r[k]) for k in ('raw_ir_sha256','marked_ir_sha256','instrumented_ir_sha256','binary_sha256')),
                'wrong compiled race identity')
        require(type(r['returncode']) is int and r['returncode']==0 and not r['stderr'],
                'failed compiled race run')
        body=r['callback_ir']
        require(r['callback_sha256']==digest(body.encode()) and callback(body)==body,
                'changed instrumented callback')
        output=r['output'].encode()
        expected=''.join(f'{i%7+2*(i%5)}\n' for i in range(n)).encode()
        require(output==expected and r['output_sha256']==digest(output),'wrong instrumented native output')
        total+=n
    return len(CASES),total
