"""Check the saved clean-checkout viewer/launcher smoke evidence."""
import hashlib
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from playground_clean import source_paths


def validate(record, root=ROOT):
    expected='PASS clean test-disabled checkout: five examples, edited matrix-vector and variance sources, SLP LLVM output, source-located remarks, loopback server'
    valid=(type(record.get('schema')) is int and record['schema']==3 and
           record.get('build_testing_off') is True and record.get('server_log')==expected and
           record.get('examples')==['fit','matvec','mean','parallel','variance'] and
           record.get('stdout')==(root/'examples/matvec.out').read_text() and
           record.get('variance_stdout')==(root/'examples/variance.out').read_text() and
           isinstance(record.get('os'),str) and bool(record['os']) and
           isinstance(record.get('clang'),str) and '18.' in record['clang'] and
           isinstance(record.get('llvm'),str) and record['llvm'].startswith('18.') and
           all(isinstance(record.get(k),str) and re.fullmatch('[0-9a-f]{64}',record[k])
               for k in ('compiler_sha256','edited_output_sha256','remarks_output_sha256','variance_edited_output_sha256')) and
           isinstance(record.get('remark_locations'),list) and
           [2,38] in record['remark_locations'] and [7,9] in record['remark_locations'] and
           record.get('source_hashes')=={p:hashlib.sha256((root/p).read_bytes()).hexdigest()
                                        for p in source_paths(root)})
    if not valid:raise ValueError('wrong clean playground evidence')
