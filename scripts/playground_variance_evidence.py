"""Validate revision-pinned real-server variance example observations."""
import hashlib
import json
import re

COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
MAPS = ('c7ebec5bd920d532f7b096f24f00077a8a5754aaefde44a26607a26236f1c0ca',
        'd77a025a84172253ab5f4f50b96f05878c18e1c140798677e636f9070c242d44')
EXAMPLES = ['mean', 'parallel', 'fit', 'matvec']
CASES = (
    ('original','8b1f54c34c163de63bf2ec939b17b82822b9aa1d396063ff2d0824f1ff3f1180',
     '25238fa6b92fb2c7b47b0ffac2166cf7b3f40015e93c31fa14e4219936e8584e','1000000000004\n5\n'),
    ('edited','7da66382337dfab8cfd9be2880596465fa75dc32204bde1766d14d519d12bf5b',
     '4b7043a13f2c298d30942477a53bd9a1247fab7aa1c8f5ca53cfca82d23413dd','1000000000005\n14\n'))
FLAGS = (['-O3'], ['-O3','--via-ir','--ir-cprop','--ir-dse'])


def validate(red, green, red_log, green_log):
    if red.get('browser') != green.get('browser'):
        raise ValueError('variance viewer browsers differ')
    for idx, (record, log) in enumerate(((red,red_log),(green,green_log))):
        fingerprint = hashlib.sha256(json.dumps(record.get('source_hashes'),sort_keys=True,
                                                separators=(',',':')).encode()).hexdigest()
        browser = record.get('browser')
        if (record.get('compiler_sha256') != COMPILER or fingerprint != MAPS[idx] or
                not isinstance(browser,str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+',browser) or
                type(record.get('external_requests')) is not int or record['external_requests'] != 0 or
                record.get('page_errors') != []):
            raise ValueError('variance viewer provenance or runtime failure')
        if record.get('examples') != EXAMPLES+(['variance'] if idx else []) or record.get('available') is not bool(idx):
            raise ValueError('variance viewer example inventory changed')
        rows = record.get('observations')
        if not isinstance(rows,list) or len(rows) != (len(CASES) if idx else 0):
            raise ValueError('variance viewer incomplete workflow')
        if idx:
            for row,(case,source,llvm,expected) in zip(rows,CASES,strict=True):
                if (row.get('case'),row.get('source_sha256'),row.get('llvm_sha256'),row.get('expected')) != (case,source,llvm,expected):
                    raise ValueError('variance viewer source, output or oracle mismatch')
                runs = row.get('runs',[])
                if len(runs) != len(FLAGS):
                    raise ValueError('variance viewer missing native run')
                for result,flags in zip(runs,FLAGS,strict=True):
                    if (result.get('flags') != flags or result.get('stdout') != expected or
                            result.get('stderr') != '' or type(result.get('exit')) is not int or result['exit'] != 0):
                        raise ValueError('variance viewer native run mismatch')
        outcome = ('PASS real local variance example, inspectable loop, exact original and edited native results, narrow reset'
                   if idx else 'FAIL variance example unavailable or browser failed')
        if log != f'Browser: {browser}\n{outcome}\n':
            raise ValueError('variance viewer archive log mismatch')
    return len(green['observations']),sum(len(row['runs']) for row in green['observations'])
