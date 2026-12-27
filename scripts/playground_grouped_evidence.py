"""Validate the archived, revision-pinned grouped-edit browser workflow."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tests'))
from playground_grouped_browser import cases, sha

# This is a historical observation of the specified verified compiler and
# browser sources, not a claim that every later viewer revision was tested.
REVISION = '5c0cd8f29cbc6725afa44b6dc0ad8a7b31e4c470'
SOURCE_MAP = 'edb7fd9967661d39f121dd51514ee9ff7ecd10b36a097fc018feeaae2527f3c2'
COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
REPAIRED_IR = '860a0551656a7272a7837deb6111b0a1f0534a48c3bda649946f31645727b3ff'


def validate(record, log):
    fingerprint = sha(json.dumps(record.get('source_hashes'), sort_keys=True,
                                  separators=(',', ':')).encode())
    browser = record.get('browser', '')
    if (record.get('compiler_revision') != REVISION or
            record.get('compiler_sha256') != COMPILER or fingerprint != SOURCE_MAP or
            not isinstance(browser, str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', browser) or
            log != f'Browser: {browser}\nPASS exact grouped-expression diagnostic clicks, repaired LLVM output and local-only requests\n' or
            type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
            record.get('page_errors') != []):
        raise ValueError('grouped browser provenance or runtime failure')
    programs = list(cases())
    observed = record.get('observations', [])
    if len(observed) != 1+2*len(programs):
        raise ValueError('grouped browser missing observations')
    output = observed[0].get('output', '')
    if (not isinstance(output, str) or sha(output.encode()) != REPAIRED_IR or
            'define' not in output or '@ax_print_i64(i64 4207)' not in output):
        raise ValueError('grouped browser incorrect repaired LLVM')
    expected = [dict(case='initial', source_sha256=sha(programs[0][3].encode()),
                     ok=True, output=output)]
    for name, source, diagnostics, valid in programs:
        expected.append(dict(case=name, source_sha256=sha(source.encode()), ok=False,
                             diagnostics=diagnostics))
        expected.append(dict(case=name+'-repaired', source_sha256=sha(valid.encode()),
                             ok=True, output=output))
    if observed != expected:
        raise ValueError('grouped browser incorrect diagnostic or repaired output')
    return len(observed), sum(len(d[2]) for d in programs)
