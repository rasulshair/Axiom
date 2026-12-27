"""Validate historical red/green editor coordinate observations."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tests'))
from playground_coordinates_browser import VALID, cases, failures, sha

REVISION = '4d5f863666f89e73906b5612d581916b8c723bec'
COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
SOURCE_MAPS = ('3d3ad00d42bed25b6522d3ea713d07ee5e732a10eb1a20198ab28cfb7b10bdf1',
               'c59ce4309fb774c6c9c65b845774e98f73b1f3d85eb00298a093fd7b2b12b207')
REPAIRED = 'fac940f1cf9fa36f101cc8b00b5320f3e511742a051ea622c96d2b46a0ca3465'


def utf16_length(text):
    return len(text.encode('utf-16-le'))//2


def validate(red, green, red_log, green_log):
    counts = []
    for index, record in enumerate((red, green)):
        fingerprint = sha(json.dumps(record.get('source_hashes'), sort_keys=True,
                                     separators=(',', ':')).encode())
        browser = record.get('browser')
        if (record.get('compiler_revision') != REVISION or
                record.get('compiler_sha256') != COMPILER or fingerprint != SOURCE_MAPS[index] or
                not isinstance(browser, str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', browser) or
                type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
                record.get('page_errors') != [] or record.get('repaired_source') != VALID or
                not isinstance(record.get('repaired_output'), str) or
                sha(record['repaired_output'].encode()) != REPAIRED):
            raise ValueError('coordinate browser provenance, repair or runtime failure')
        expected = []
        for name, source, token, locations, position in cases():
            line, column, _ = locations[0]
            start = utf16_length(source[:source.index(token)]) if token else utf16_length(source)
            end = start + utf16_length(token)
            if token and index == 0:
                position = f'Line {line}, column {column}'
            expected.append(dict(case=name, source=source, clicks=[
                dict(label=f'{row}:{col} · error: {msg}',
                     selection=dict(start=start, end=end, token=token, atEnd=not token),
                     position=position) for row, col, msg in locations]))
        if record.get('observations') != expected:
            raise ValueError('coordinate browser incorrect diagnostic, selection or position')
        counts.append(len(failures(record)))
    if red['browser'] != green['browser'] or red['repaired_output'] != green['repaired_output']:
        raise ValueError('coordinate browser unequal comparison')
    expected_red_log = ('Browser: '+red['browser']+'\n'+'\n'.join(failures(red))+
                        '\nFAIL editor source coordinate presentation\n')
    expected_green_log = ('Browser: '+green['browser']+
                          '\nPASS exact EOF navigation, selected UTF-8 byte ranges, repaired LLVM and local-only requests\n')
    if counts != [6, 0] or red_log != expected_red_log or green_log != expected_green_log:
        raise ValueError('coordinate browser wrong red/green disposition')
    return len(green['observations']), sum(len(row['clicks']) for row in green['observations']), counts[0]
