"""Validate revision-pinned source-download and native-output observations."""
import hashlib
import json
import re

COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
MAPS = ('73bf3b9cd9e20aa1e1b037570bf90bbca3ee49dc9f52336063549d98f4073f56',
        'ecd814dd704d4141235d0023f02182d65cbc3692d40b2a446c6ca891f4786599')
SOURCE = 'ef12b89f12b295f27b59de1416b853591568dd4e0fa36584d45bebacf125516c'
LLVM = 'f16afcc3eec5ea5937b5dd32bd7b8b03d6b76ef678c11954b01978dd7008ba02'
FLAGS = (['-O3'], ['-O3','--via-ir','--ir-cprop','--ir-dse','--ir-slp'])


def validate(red, green, red_log, green_log):
    if red.get('browser') != green.get('browser'):
        raise ValueError('download browser unequal browsers')
    for idx,(record,log) in enumerate(((red,red_log),(green,green_log))):
        fingerprint = hashlib.sha256(json.dumps(record.get('source_hashes'),sort_keys=True,
                                                separators=(',',':')).encode()).hexdigest()
        browser = record.get('browser')
        if (record.get('compiler_sha256') != COMPILER or fingerprint != MAPS[idx] or
                not isinstance(browser,str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+',browser) or
                type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
                record.get('page_errors') != []):
            raise ValueError('download browser provenance or runtime failure')
        rows = record.get('observations',[])
        if len(rows) != 2:
            raise ValueError('download browser incomplete workflow')
        lines = ['Browser: '+browser]
        for row,(width,height) in zip(rows,((1280,850),(390,844)),strict=True):
            if ((row.get('width'),row.get('height')) != (width,height) or
                    row.get('source_sha256') != SOURCE or row.get('inspected_output_sha256') != LLVM or
                    row.get('available') is not bool(idx)):
                raise ValueError('download browser source, output or workflow mismatch')
            if idx:
                if (row.get('filename') != 'playground.ax' or row.get('download_sha256') != SOURCE or
                        type(row.get('download_bytes')) is not int or row['download_bytes'] != 706 or
                        type(row.get('requests_during_download')) is not int or row['requests_during_download'] != 0 or
                        row.get('reset_preserved_download') is not True):
                    raise ValueError('download browser changed source or made a request')
                runs = row.get('runs',[])
                if len(runs) != len(FLAGS):
                    raise ValueError('download browser missing native output')
                for result,flags in zip(runs,FLAGS,strict=True):
                    if (result.get('flags') != flags or result.get('stdout') != '12\n32\n52\n' or
                            result.get('stderr') != '' or type(result.get('exit')) is not int or result['exit'] != 0):
                        raise ValueError('download browser native output mismatch')
            elif any(k in row for k in ('download_sha256','runs','filename','download_bytes')):
                raise ValueError('download browser unexpected baseline download')
            lines.append(f"{width} {'PASS exact download and native output' if idx else 'FAIL no source download'}")
        lines.append('PASS source stays local and exact edited numerical output is reproducible' if idx else
                     'FAIL source download unavailable')
        if log != '\n'.join(lines)+'\n':
            raise ValueError('download browser log mismatch')
    return len(green['observations']),sum(len(row['runs']) for row in green['observations'])
