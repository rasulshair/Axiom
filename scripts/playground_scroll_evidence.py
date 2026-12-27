"""Validate revision-pinned real-browser scroll and source-selection evidence."""
import hashlib
import json
import math
import re

COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
MAPS = ('2714b55e1d2a6f401aacb01af621cffc69167c5225867dad5bfb8f3281d9dcdc',
        '8f906a080d3798c0235eec5248860d90456bc1e87e4837ee9389d04c19d54e52')
# The scroll fixtures have known diagnostic locations, selection and baseline
# visibility. A later viewer app revision must not relabel this comparison.
EXPECTED = (
    ('vertical', '103:10 · error: expected i64, got bool', 't', False),
    ('vertical', '2:13 · error: expected i64, got bool', 't', True),
    ('horizontal', '3:230 · error: expected i64, got bool', 't', False),
    ('horizontal', '2:13 · error: expected i64, got bool', 't', True),
    ('eof', "2:568 · error: expected '}'", '', False),
    ('empty-eof', '2:230 · error: expected expression', ';', False),
    ('empty-eof', "3:1 · error: expected '}'", '', True),
)


def validate(red, green, red_log, green_log):
    if red.get('browser') != green.get('browser'):
        raise ValueError('scroll browser unequal browsers')
    counts = []
    for idx, (record, log) in enumerate(((red, red_log), (green, green_log))):
        fingerprint = hashlib.sha256(json.dumps(record.get('source_hashes'), sort_keys=True,
                                                separators=(',', ':')).encode()).hexdigest()
        browser = record.get('browser')
        if (record.get('compiler_sha256') != COMPILER or fingerprint != MAPS[idx] or
                not isinstance(browser,str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', browser) or
                type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
                record.get('page_errors') != []):
            raise ValueError('scroll browser provenance or runtime failure')
        rows = record.get('observations', [])
        expected = [(width, *case) for width in (1280, 390) for case in EXPECTED]
        if len(rows) != len(expected):
            raise ValueError('scroll browser incomplete observations')
        lines = ['Browser: '+browser]
        failing = 0
        for row, (viewport, name, label, token, before_visible) in zip(rows, expected, strict=True):
            if ((row.get('viewport'), row.get('case'), row.get('label'), row.get('selected')) !=
                    (viewport, name, label, token) or row.get('eof') is not (not token)):
                raise ValueError('scroll browser wrong source selection')
            for k in ('top','left','width','height','rowTop','rowBottom','x'):
                if type(row.get(k)) not in (int,float) or not math.isfinite(row[k]) or row[k] < 0:
                    raise ValueError('scroll browser invalid measured geometry')
            if not row['width'] or not row['height'] or row['rowBottom'] <= row['rowTop']:
                raise ValueError('scroll browser invalid measured geometry')
            visible = (row['rowTop'] >= row['top']-1 and
                       row['rowBottom'] <= row['top']+row['height']+1 and
                       row['x'] >= row['left']-1 and row['x'] <= row['left']+row['width']+1)
            if row.get('visible') is not visible or visible is not (before_visible if idx == 0 else True):
                raise ValueError('scroll browser target visibility mismatch')
            failing += not visible
            lines.append(f"{name} {viewport} {label} {'PASS' if visible else 'FAIL'} scroll {row['top']} {row['left']}")
        lines.append('FAIL diagnostic target not visible' if idx == 0 else 'PASS all source targets visible')
        if log != '\n'.join(lines)+'\n':
            raise ValueError('scroll browser log mismatch')
        counts.append(failing)
    return len(green['observations']), counts[0]
