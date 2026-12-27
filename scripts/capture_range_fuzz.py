"""Capture the completed focused range frontend campaign without counting seed/replay runs."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

from range_fuzz_evidence import seed_summary, validate, sha


def capture(campaign_path, preflight_path, original_path, augmented_path, out):
    campaign = json.loads(campaign_path.read_text())
    preflight = json.loads(preflight_path.read_text())
    raw = gzip.decompress(campaign_path.with_suffix('.log.gz').read_bytes())
    original, augmented = original_path.read_bytes(), augmented_path.read_bytes()
    binary = Path(campaign['command'][0])
    if sha(binary.read_bytes()) != preflight['binary_sha256']:
        raise ValueError('instrumented binary changed after preflight')
    for group, records in (('sources',preflight['sources']),('seeds',preflight['seeds'])):
        for name, item in records.items():
            expected=item if group=='sources' else item['sha256']
            if sha(Path(name).read_bytes()) != expected:
                raise ValueError('preflight input changed: '+name)
    # Preserve every distinct mutated input plus the initial read-only seeds,
    # including any seed that was not retained in the fuzzer's working corpus.
    contents={}
    for path in [*Path(campaign['command'][1]).iterdir(),*[Path(n) for n in preflight['seeds']]]:
        if path.is_file():
            data=path.read_bytes()
            contents[sha(data)+'.input']=data
    work=Path('build/range-replay')
    work.mkdir()
    packed=io.BytesIO()
    with tarfile.open(fileobj=packed,mode='w') as tar:
        for name,data in sorted(contents.items()):
            (work/name).write_bytes(data)
            member=tarfile.TarInfo(name)
            member.size=len(data); member.mode=0o644; member.mtime=0
            tar.addfile(member,io.BytesIO(data))
    archive=gzip.compress(packed.getvalue(),compresslevel=9,mtime=0)
    cmd=[str(binary),str(work),'-runs=0','-seed=142857','-max_len=4096','-timeout=10','-print_final_stats=1']
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    replay=result.stdout
    record=dict(schema=1,campaign=campaign_path.stem.removeprefix('fuzz-'),preflight=preflight,
                campaign_log_sha256=sha(raw),seed_log_sha256={'original':sha(original),'augmented':sha(augmented)},
                seed_coverage={'original':list(seed_summary(original,'original',13)),
                               'augmented':list(seed_summary(augmented,'augmented',19))},
                archive_sha256=sha(archive),replay_log_sha256=sha(replay),
                replay_binary_sha256=sha(binary.read_bytes()),replay_returncode=result.returncode,
                replay_command=cmd,replay_files=len(contents),included_in_campaign_totals=False)
    validate(campaign,record,raw,original,augmented,archive,replay)
    out.mkdir()
    (out/'range-fuzz-replay.json').write_text(json.dumps(record,indent=2)+'\n')
    (out/'range-fuzz-corpus.tar.gz').write_bytes(archive)
    (out/'range-fuzz-replay.log.gz').write_bytes(gzip.compress(replay,compresslevel=9,mtime=0))
    (out/'range-fuzz-original.log').write_bytes(original)
    (out/'range-fuzz-augmented.log').write_bytes(augmented)
    print(json.dumps({k:v for k,v in record.items() if k!='preflight'},indent=2))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('campaign','preflight','original','augmented','output'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    capture(args.campaign,args.preflight,args.original,args.augmented,args.output)
