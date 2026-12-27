"""Validate revision-pinned long-output browser comparisons from measured geometry."""
import hashlib
import json
import math
import re

COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
MAPS = ('79169e2ff7d9a65c59fc9bc5b46e9549ce3889d060e08cbbbaaf022e60eff895',
        'd6f0220a5b8e90b4383ab24f1b0b9c88d9740979ea0ff897052425a71e1cf94b')


def number(value):
    return type(value) in (int,float) and math.isfinite(value)


def validate(red, green, red_log, green_log):
    if red.get('browser') != green.get('browser'):
        raise ValueError('layout browser unequal browsers')
    counts = []
    outputs = {}
    for idx,(record,log) in enumerate(((red,red_log),(green,green_log))):
        fingerprint = hashlib.sha256(json.dumps(record.get('source_hashes'),sort_keys=True,
                                                separators=(',',':')).encode()).hexdigest()
        browser = record.get('browser')
        if (record.get('compiler_sha256') != COMPILER or fingerprint != MAPS[idx] or
                not isinstance(browser,str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+',browser) or
                type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
                record.get('page_errors') != []):
            raise ValueError('layout browser provenance or runtime failure')
        rows = record.get('observations',[])
        expected = [(w,h,mode,level) for w,h in ((1280,850),(1024,768),(390,844))
                    for mode,level in (('llvm',3),('asm',0))]
        if len(rows) != len(expected):
            raise ValueError('layout browser incomplete observations')
        lines = ['Browser: '+browser]
        failures = 0
        for row,(width,height,mode,level) in zip(rows,expected,strict=True):
            if (row.get('width'),row.get('height'),row.get('mode'),row.get('level')) != (width,height,mode,level):
                raise ValueError('layout browser wrong workflow')
            size,digest = row.get('output_bytes'),row.get('output_sha256')
            if type(size) is not int or size <= 3000 or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest):
                raise ValueError('layout browser invalid output identity')
            if outputs.setdefault(mode,(size,digest)) != (size,digest):
                raise ValueError('layout browser changed compiler output')
            b,a = row.get('before',{}),row.get('after',{})
            for geometry in (b,a):
                for key in ('viewport','documentHeight','editorHeight','editorScrollHeight','outputHeight',
                            'outputScrollHeight','controlTop','controlBottom','scrollY'):
                    if not number(geometry.get(key)) or geometry[key] < 0:
                        raise ValueError('layout browser invalid geometry')
                if (geometry['viewport'] != height or geometry['editorHeight'] <= 0 or
                        geometry['editorScrollHeight'] < geometry['editorHeight'] or
                        geometry['outputScrollHeight'] < geometry['outputHeight'] or
                        geometry['controlBottom'] <= geometry['controlTop']):
                    raise ValueError('layout browser invalid dimensions')
            stable = abs(a['editorHeight']-b['editorHeight']) <= 2
            bounded = (a['documentHeight'] <= height+48 and a['editorHeight'] <= height and
                       a['controlTop'] >= 0 and a['controlBottom'] <= height) if width > 850 else (
                       a['outputHeight'] <= 780 and a['editorHeight'] <= height)
            scroll = row.get('scroll',{})
            offset = scroll.get('offset')
            if not number(offset) or offset < 0:
                raise ValueError('layout browser invalid scroll')
            at_end = abs(offset+a['outputHeight']-a['outputScrollHeight']) <= 1
            visible = a['outputHeight'] >= 120 and offset > 0 and at_end
            if (scroll.get('atEnd') is not at_end or row.get('stable_editor') is not stable or
                    row.get('bounded') is not bounded or row.get('visible_output') is not visible):
                raise ValueError('layout browser geometry claims mismatch')
            remark = row.get('remark')
            if mode == 'llvm':
                if not isinstance(remark,dict) or remark.get('selected') != '+' or any(
                        not number(remark.get(k)) for k in ('scrollTop','clientHeight','rowTop','rowBottom',
                                                          'screenTop','screenBottom')):
                    raise ValueError('layout browser invalid remark selection')
                rv = (remark['rowTop'] >= remark['scrollTop']-1 and
                      remark['rowBottom'] <= remark['scrollTop']+remark['clientHeight']+1 and
                      remark['screenTop'] >= -1 and remark['screenBottom'] <= height+1)
                if (remark.get('visible') is not rv or not rv or remark['clientHeight'] != a['editorHeight'] or
                        remark['rowBottom'] <= remark['rowTop'] or remark['screenBottom'] <= remark['screenTop']):
                    raise ValueError('layout browser remark target not visible')
            elif remark is not None:
                raise ValueError('layout browser unexpected remark')
            passed = stable and bounded and visible
            if passed is not (idx == 1 or width == 390):
                raise ValueError('layout browser comparison does not reproduce regression')
            failures += not passed
            lines.append(f"{mode} {width} {b['editorHeight']} {a['editorHeight']} {a['documentHeight']} "
                         f"{a['outputHeight']} {offset} {'PASS' if passed else 'FAIL'}")
        lines.append('FAIL inspection layout is unbounded' if idx == 0 else
                     'PASS all six long-output inspections remain bounded')
        if log != '\n'.join(lines)+'\n':
            raise ValueError('layout browser log mismatch')
        counts.append(failures)
    return len(green['observations']),counts[0]
