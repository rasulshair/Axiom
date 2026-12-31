"""Check the saved generated-array corpus and its separately counted replay."""
import hashlib
import io
import re
import tarfile


def validate_array_replay(campaign, record, archive, log, *, kind="array"):
    limit = {"array": 16, "arrayrse": 8, "parallel": 5}[kind]
    directory = f"build/{kind}-corpus-replay"
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(record['schema'] == 1 and record['archive_sha256'] == hashlib.sha256(archive).hexdigest()
            and record['log_sha256'] == hashlib.sha256(log).hexdigest()
            and re.fullmatch(r'[0-9a-f]{64}', record['binary_sha256'])
            and re.fullmatch(r'[0-9a-f]{40}', record['compiler_revision'])
            and record['command'] == [f'build/fuzz/fuzz_{kind}', directory,
                                      '-runs=0', f'-max_len={limit}', '-timeout=10', '-print_final_stats=1']
            and record['returncode'] == 0 and record['included_in_campaign_totals'] is False
            and record['asan'] and record['ubsan'], 'invalid array replay provenance')
    if kind in ('arrayrse', 'parallel'):
        require(record['binary_sha256'] == campaign['binary_sha256']
                and record['compiler_revision'] == campaign['compiler_revision']
                and (kind != 'parallel' or (record['asan'], record['ubsan']) == (campaign['asan'], campaign['ubsan'])),
                'changed proof replay binary or base')
    seen = set()
    seeds = campaign['seeds']
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as bundle:
        for member in bundle:
            require(member.isfile() and 0 < member.size <= limit and member.name not in seen,
                    'invalid saved array corpus member')
            content = bundle.extractfile(member).read()
            require((member.name in seeds and content.hex() == seeds[member.name]) or
                    member.name == hashlib.sha1(content).hexdigest(), 'changed saved array corpus input')
            seen.add(member.name)
    require(seeds.keys() <= seen and len(seen) == record['corpus_files'] == campaign['corpus_files'],
            'incomplete saved array corpus')
    log = log.decode()
    counts = re.findall(r'^stat::number_of_executed_units:\s*(\d+)$', log, re.M)
    done = re.findall(r'^Done (\d+) runs in \d+ second\(s\)$', log, re.M)
    files = re.findall(rf'^INFO:\s+(\d+) files found in {re.escape(directory)}$', log, re.M)
    require(files == [str(len(seen))] and counts == done == [str(record['executions'])]
            and record['executions'] >= len(seen) and 'ERROR:' not in log and 'runtime error:' not in log,
            'incomplete or failed array corpus replay')
    return len(seen), record['executions']
