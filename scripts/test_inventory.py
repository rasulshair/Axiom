"""A conservative, reproducible inventory of explicitly verified test identities."""
import hashlib
import gzip
import json
import os
from pathlib import Path
import re
import tempfile
import sys
from collections import Counter

# Axiom has no string literals or block comments. Keep every token, including
# invalid non-whitespace characters; do not concatenate adjacent tokens.
TOKEN = re.compile(r'//[^\n]*|[A-Za-z_][A-Za-z0-9_]*|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]*)?|->|\.\.|==|!=|<=|>=|&&|\|\||[^ \n\t\r]')
PASS_LINE = re.compile(r'^\s*\d+/\d+ Test\s*#\s*\d+:\s+(\S+)\s+\.+\s+Passed\s+', re.M)
PRIORITY = ('unit','golden','negative','example','scalar','constant','call','builtin','procedure','array','alias','parallel-generated','simd','tiling','row-blocks','matvec-fp','stencil-fp','array-rse','array-rse-generated')
UNIT = re.compile(r'\bTEST\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)')


def sha(value):
    return hashlib.sha256(value).hexdigest()


def token_id(source):
    return sha(json.dumps([t.group() for t in TOKEN.finditer(source) if not t.group().startswith('//')],
                          ensure_ascii=False,separators=(',',':')).encode())


def need(condition, detail):
    if not condition:
        raise ValueError('distinct test inventory: '+detail)


class Inventory:
    def __init__(self):
        self.entries={}

    def add(self, category, case_id, evidence, source_sha, expected_sha=None, expected_kind=None):
        record=dict(category=category, evidence=evidence, source_sha256=source_sha)
        if expected_sha is not None:
            need(re.fullmatch(r'[0-9a-f]{64}',expected_sha) and expected_kind,'invalid expected digest')
            record.update(expected_sha256=expected_sha,expected_kind=expected_kind)
        key=('unit:' if category=='unit' else 'axiom:')+case_id
        aliases=self.entries.setdefault(key,[])
        # Unit identities are never merged between duplicate definitions.
        need(not(category=='unit' and aliases), 'duplicate unit name '+case_id)
        if record not in aliases:aliases.append(record)

    def axiom(self, category, source, evidence, expected=None, expected_digest=None):
        need(expected is None or expected_digest is None,'ambiguous expected oracle')
        self.add(category,token_id(source),evidence,sha(source.encode()),
                 expected_digest if expected_digest is not None else sha(expected.encode()) if expected is not None else None,
                 'binary64-sequence' if expected_digest is not None else 'utf8-oracle' if expected is not None else None)

    def result(self):
        entries=[dict(id=k,primary_category=min((r['category'] for r in v),key=lambda c:(PRIORITY.index(c) if c in PRIORITY else len(PRIORITY),c)),
                      observations=sorted(v,key=lambda r:(r['category'],r['evidence'],r['source_sha256'],r.get('expected_sha256',''))))
                 for k,v in sorted(self.entries.items())]
        categories=Counter(entry['primary_category'] for entry in entries)
        return dict(schema=1, unique_test_identities=len(entries),
                    categories=dict(sorted(categories.items())), entries=entries,
                    scope='Conservative selected unit and Axiom input identities; excludes benchmark/fuzz runs, mode/configuration reruns and uncovered suites. Token identity is not proof of semantic inequivalence.')


def passing_groups(log,expected_count):
    groups=PASS_LINE.findall(log)
    need(len(groups)==len(set(groups))==expected_count and
         '100% tests passed, 0 tests failed' in log,'incomplete release results')
    return groups


def inventory(root=Path('.')):
    # Some existing historical validators intentionally resolve checked-in
    # file paths relative to project root; keep their context consistent.
    root=Path(root).resolve()
    for folder in ('bench','tests','scripts'):
        p=str(root/folder)
        if p not in sys.path:sys.path.insert(0,p)
    prior=Path.cwd()
    try:
        os.chdir(root)
        return _inventory(root)
    finally:
        os.chdir(prior)


def _inventory(root):
    from graph_evidence import (validate_scalar_paths, validate_constant_paths, validate_call_paths,
                                validate_builtin_paths, validate_procedure_paths,validate_array_paths,
                                validate_alias_paths)
    from parallel_generated_evidence import validate_parallel_generated
    from ir_native import cases as scalar_cases
    from ir_constants import cases as constant_cases, source_text
    from ir_calls import cases as call_cases
    from ir_builtins import cases as builtin_cases
    from ir_procedures import cases as procedure_cases
    from ir_arrays import cases as array_cases
    from ir_aliases import cases as alias_cases
    from parallel_generated import cases as parallel_cases, case, oracle_error
    from simd_evidence import simd_results
    from ir_simd import EXTENTS, expected as simd_expected, source_text as simd_source
    from tiling_evidence import read_tiling_rows, tiling_table, validate_tiling_correctness
    from row_blocks_evidence import read_row_blocks, row_blocks_tables, validate_row_blocks_correctness
    from ir_tiling import CASES as TILE_CASES, oracle as tile_oracle, output_digest
    from compare_tiling import generate as tile_source
    from row_blocks import row_source

    root=root.resolve(); verification=root/'metrics/verification'; inv=Inventory()
    release=verification/'release.log'; detail=(verification/'release-detail.log').read_text()
    matrix=json.loads((verification/'matrix.json').read_text())
    need(all(c['returncode']==0 for c in matrix['release']['commands']), 'release command failed')
    groups=passing_groups(release.read_text(),matrix['release']['ctest_count'])
    need({'golden','syntax','types','examples','ir_constants','parallel_generated','ir_tiling','ir_row_blocks'}<=set(groups), 'missing required test group')
    unit={}
    for f in sorted([*(root/'tests/unit').glob('*.cpp'),root/'tests/fuzz/logic.cpp']):
        text=f.read_text()
        for suite,name in UNIT.findall(text):
            key=suite+'.'+name
            need(key not in unit,'duplicate unit definition '+key)
            unit[key]=(f,sha(text.encode()))
    need(set(unit)=={n for n in groups if '.' in n},'unit definitions do not match actual pass inventory')
    for name,(f,fingerprint) in sorted(unit.items()):
        inv.add('unit',name,f.relative_to(root).as_posix()+'#'+name,fingerprint)
    lit=sorted((root/'tests/lit').rglob('*.ax'))
    need(f'Total Discovered Tests: {len(lit)}' in detail and re.search(rf'(?m)^\s*Passed:\s*{len(lit)}\s',detail),'lit count mismatch')
    for f in lit:
        text=f.read_text();need('// RUN:' in text, 'lit file without executable check')
        inv.axiom('golden',text,f.relative_to(root).as_posix())
    for f in sorted((root/'tests/errors').glob('*.ax')):
        text=f.read_text();need(text.startswith('// ERROR: ') and re.search(rf'(?m)^{re.escape(f.name)} PASS$',detail),'unverified negative case '+f.name)
        inv.axiom('negative',text,f.relative_to(root).as_posix(),text.splitlines()[0].removeprefix('// ERROR: '))
    for f in sorted((root/'examples').glob('*.ax')):
        text=f.read_text();out=f.with_suffix('.out').read_text()
        need(re.search(rf'(?m)^{re.escape(f.name)} .* PASS$',detail),'unverified example '+f.name)
        inv.axiom('example',text,f.relative_to(root).as_posix(),out)

    def read(name):return [json.loads(line) for line in (verification/name).read_text().splitlines()]
    def add_archive(category, filename, validator, generated):
        rows=read(filename);count=validator(rows)
        cases=list(generated)
        need(count==len(cases),'archive case count '+filename)
        for name,text,expected in cases:
            inv.axiom(category,text,'metrics/verification/'+filename+'#'+name,json.dumps(expected,separators=(',',':')))

    with tempfile.TemporaryDirectory() as tmp:
        def scalar():
            for p,ans in scalar_cases(root/'tests/lit/ir/native.ax',Path(tmp)):
                yield p.name,p.read_text(),ans
        add_archive('scalar','scalar-paths.jsonl',validate_scalar_paths,scalar())
    add_archive('constant','constant-paths.jsonl',validate_constant_paths,
                ((name,source_text(body),answer) for name,body,answer,_ in constant_cases()))
    for cat,filename,validator,generator,fixture in (
        ('call','call-paths.jsonl',validate_call_paths,call_cases,'calls.ax'),
        ('builtin','builtin-paths.jsonl',validate_builtin_paths,builtin_cases,'numerics.ax'),
        ('procedure','procedure-paths.jsonl',validate_procedure_paths,procedure_cases,'procedures.ax'),
        ('array','array-paths.jsonl',validate_array_paths,array_cases,'array_kernel.ax'),
        ('alias','alias-paths.jsonl',validate_alias_paths,alias_cases,'array_alias.ax')):
        add_archive(cat,filename,validator,generator(root/'tests/lit/ir'/fixture))
    rows=read('parallel-generated.jsonl');count,_,_,_=validate_parallel_generated(rows)
    generated=list(parallel_cases());need(len(generated)==count,'parallel inventory mismatch')
    for i,(kind,n) in enumerate(generated):
        src,output,_,trap=case(kind,n,i)
        inv.axiom('parallel-generated',src,f'metrics/verification/parallel-generated.jsonl#{kind}-{n}',
                  json.dumps([2 if trap else 0,output,oracle_error(src,n,trap)],separators=(',',':')))
    from parallel_generated_composed_evidence import validate as validate_generated_composed
    composed_generated=json.loads(gzip.decompress((verification/'parallel-generated-composed.json.gz').read_bytes()))
    count,_,_,_=validate_generated_composed(composed_generated,detail,root)
    need(count==len(generated) and 'parallel_generated_composed' in groups,'generated composition identity inventory')
    for i,(kind,n) in enumerate(generated):
        src,output,_,trap=case(kind,n,i)
        inv.axiom('parallel-generated',src,f'metrics/verification/parallel-generated-composed.json.gz#{kind}-{n}',
                  json.dumps([2 if trap else 0,output,oracle_error(src,n,trap)],separators=(',',':')))
    from parallel_multi_dispatch_evidence import validate as validate_multi_dispatch
    from parallel_multi_dispatch import CASES as MULTI_CASES, program as multi_program
    multi=json.loads(gzip.decompress((verification/'parallel-multi-dispatch.json.gz').read_bytes()))
    count,_,_,_=validate_multi_dispatch(multi,detail,root)
    need(count==len(MULTI_CASES) and 'parallel_multi_dispatch' in groups,'multi-dispatch identity inventory')
    for kind,n in MULTI_CASES:
        src,output,diagnostic=multi_program(kind,n)
        inv.axiom('parallel-multi-dispatch',src,f'metrics/verification/parallel-multi-dispatch.json.gz#{kind}-{n}',
                  json.dumps([2 if diagnostic else 0,output,diagnostic],separators=(',',':')))
    from parallel_recursive_evidence import validate as validate_recursive
    from parallel_recursive import CASES as RECURSIVE_CASES, program as recursive_program
    recursive=json.loads(gzip.decompress((verification/'parallel-recursive.json.gz').read_bytes()))
    count,_,_,_=validate_recursive(recursive,root,detail)
    need(count==len(RECURSIVE_CASES) and 'parallel_recursive' in groups,'recursive identity inventory')
    for kind,n,depth in RECURSIVE_CASES:
        src,output,diagnostic=recursive_program(kind,n,depth)
        inv.axiom('parallel-recursive',src,f'metrics/verification/parallel-recursive.json.gz#{kind}-{n}-{depth}',
                  json.dumps([2 if diagnostic else 0,output,diagnostic],separators=(',',':')))
    from parallel_inspection_evidence import validate as validate_inspection
    from verify_parallel_inspection import cases as inspection_cases
    inspect_raw=json.loads(gzip.decompress((verification/'parallel-inspection-native.json.gz').read_bytes()))
    validate_inspection(inspect_raw,root)
    need('parallel_inspection' in groups,'pass-selected inspection identity inventory')
    for name,src,answer,diagnostic in inspection_cases(root):
        inv.axiom('parallel-inspection',src,f'metrics/verification/parallel-inspection-native.json.gz#{name}',
                  json.dumps([2 if diagnostic else 0,answer,diagnostic],separators=(',',':')))
    # Count actual independently checked test source variants, not benchmark
    # timings or alternative compiler modes. The archived validators prove
    # the observations match the current generators and expected values.
    simd_rows=[json.loads(line) for line in gzip.decompress((verification/'simd-paths.jsonl.gz').read_bytes()).splitlines()]
    simd_count,_=simd_results(simd_rows)
    need(simd_count==len(EXTENTS),'SIMD case inventory mismatch')
    fixture=(root/'tests/lit/ir/simd_tails.ax').read_text()
    for n in EXTENTS:
        inv.axiom('simd',simd_source(fixture,n),f'metrics/verification/simd-paths.jsonl.gz#{n}',json.dumps(simd_expected(n)))
    th,_=tiling_table(read_tiling_rows(verification/'tiling-runtime'))
    rh,_,_=row_blocks_tables(read_row_blocks(verification/'row-blocks-runtime'))
    validate_tiling_correctness(json.loads((verification/'tiling-correctness.json').read_text()),
                                (verification/'tiling-correctness.log').read_bytes(),th)
    validate_row_blocks_correctness(json.loads((verification/'row-blocks-correctness.json').read_text()),
                                    (verification/'row-blocks-correctness.log').read_bytes(),rh)
    for n,tile in TILE_CASES:
        for pattern in ('ordinary','cancellation'):
            want=output_digest(tile_oracle(n,pattern))
            for tiled in (False,True):
                inv.axiom('tiling',tile_source(n,tile,pattern,tiled),
                          f'metrics/verification/tiling-correctness.log#{n}-{tile}-{pattern}-{tiled}',expected_digest=want)
            inv.axiom('row-blocks',row_source(n,tile,pattern,'row-k'),
                      f'metrics/verification/row-blocks-correctness.log#{n}-{tile}-{pattern}',expected_digest=want)
    from matvec_fp_evidence import validate as validate_matvec_fp
    from ir_matvec_fp import source as matvec_fp_source
    fp_record=json.loads((verification/'matvec-fp.json').read_text())
    count,_=validate_matvec_fp(fp_record)
    need(count==len(fp_record['cases']),'rectangular f64 case count')
    need('ir_matvec_fp' in groups,'missing rectangular f64 test group')
    for row in fp_record['cases']:
        rows,cols,pattern,column=(row[k] for k in ('rows','cols','pattern','column'))
        inv.axiom('matvec-fp',matvec_fp_source(rows,cols,pattern,column),
                  f'metrics/verification/matvec-fp.json#{rows}x{cols}-{pattern}-{column}',
                  json.dumps(row['expected'],separators=(',',':')))
    from stencil_fp_evidence import validate as validate_stencil_fp
    from ir_stencil_fp import source as stencil_fp_source
    stencil_fp=json.loads((verification/'stencil-fp.json').read_text())
    count,_=validate_stencil_fp(stencil_fp,root)
    need(count==len(stencil_fp['cases']),'precision stencil case count')
    need('ir_stencil_fp' in groups,'missing precision stencil test group')
    for row in stencil_fp['cases']:
        h,w,pattern,steps=(row[k] for k in ('h','w','pattern','steps'))
        inv.axiom('stencil-fp',stencil_fp_source(h,w,pattern,steps),
                  f'metrics/verification/stencil-fp.json#{h}x{w}-{pattern}-{steps}',
                  json.dumps(row['expected'],separators=(',',':')))
    from array_rse_evidence import validate_paths as validate_array_rse
    from ir_array_rse import cases as array_rse_cases
    count,_=validate_array_rse(json.loads((verification/'array-rse-paths.json').read_text()),root)
    generated=list(array_rse_cases())
    need(count==len(generated) and 'ir_array_rse' in groups,'array RSE identity inventory')
    for name,src,_,answer in generated:
        need(re.search(rf'(?m)^PASS {re.escape(name)}$',detail),'unverified array RSE case '+name)
        inv.axiom('array-rse',src,'metrics/verification/array-rse-paths.json#'+name,
                  json.dumps(answer,separators=(',',':')))
    from array_rse_generated_evidence import validate as validate_generated_rse
    from ir_array_rse_generated import SEEDS as RSE_SEEDS, generator as rse_source
    generated_rse=json.loads(gzip.decompress((verification/'array-rse-generated.json.gz').read_bytes()))
    count,_,_=validate_generated_rse(generated_rse,root)
    need(count==len(RSE_SEEDS) and 'ir_array_rse_generated' in groups,'generated array RSE inventory')
    for seed in RSE_SEEDS:
        text,out,_=rse_source(seed)
        need(re.search(rf'(?m)^PASS {seed} eight independent loop and mutation classes, all full outputs$',detail),
             'unverified generated array RSE source')
        inv.axiom('array-rse-generated',text,f'metrics/verification/array-rse-generated.json.gz#{seed}',
                  json.dumps((0,out,''),separators=(',',':')))
    from float_edges_evidence import validate as validate_float_edges
    from float_edges import cases as float_edge_cases
    float_edges=json.loads((verification/'float-edges.json').read_text())
    count,_=validate_float_edges(float_edges,detail,root)
    need(count==len(list(float_edge_cases())) and 'float_edges' in groups,'float edge identity inventory')
    for name,src,answer in float_edge_cases():
        inv.axiom('float-edges',src,'metrics/verification/float-edges.json#'+name,
                  json.dumps((0,answer,''),separators=(',',':')))
    from heap_boundaries_evidence import validate as validate_heap_boundaries
    from heap_boundaries import cases as heap_cases
    heap=json.loads((verification/'heap-boundaries.json').read_text())
    count,_,_=validate_heap_boundaries(heap,detail,root)
    need(count==len(list(heap_cases())) and 'heap_boundaries' in groups,'heap boundary identity inventory')
    for name,src,answer in heap_cases():
        inv.axiom('heap-boundary',src,'metrics/verification/heap-boundaries.json#'+name,
                  json.dumps(answer,separators=(',',':')))
    from variance_example_evidence import validate as validate_variance_example
    from variance_example import cases as variance_cases
    variance=json.loads((verification/'variance-example.json').read_text())
    count,_=validate_variance_example(variance,detail,root)
    need(count==len(list(variance_cases())) and 'variance_example' in groups,'variance example identity inventory')
    for name,src,answer in variance_cases():
        inv.axiom('variance-example',src,'metrics/verification/variance-example.json#'+name,
                  json.dumps(answer,separators=(',',':')))
    from long_expression_evidence import validate as validate_long_expressions
    from long_expressions import cases as expression_cases
    expressions=json.loads((verification/'long-expressions.json').read_text())
    count,_,_=validate_long_expressions(expressions,detail)
    need(count==len(list(expression_cases())) and 'long_expressions' in groups,'long expression identity inventory')
    for name,src,answer in expression_cases():
        inv.axiom('long-expression',src,'metrics/verification/long-expressions.json#'+name,
                  json.dumps((0,answer,''),separators=(',',':')))
    from right_expression_evidence import validate as validate_right_expressions
    from right_expressions import cases as right_cases
    count,_=validate_right_expressions(detail)
    need(count==len(list(right_cases())) and 'right_expressions' in groups,'right expression identity inventory')
    for name,src,answer in right_cases():
        inv.axiom('right-expression',src,'metrics/verification/release-detail.log#'+name,
                  json.dumps(answer,separators=(',',':')))
    from range_bounds_evidence import validate as validate_range_bounds
    from range_bounds import cases as range_cases
    bounds=json.loads((verification/'range-bounds.json').read_text())
    count,_=validate_range_bounds(bounds,detail,root)
    need(count==len(list(range_cases())) and 'range_bounds' in groups,'counted range identity inventory')
    for name,src,answer in range_cases():
        inv.axiom('range-bounds',src,'metrics/verification/range-bounds.json#'+name,
                  json.dumps(answer,separators=(',',':')))
    from parallel_float_evidence import validate as validate_parallel_float
    from parallel_float_edges import cases as parallel_float_cases
    float_record=json.loads(gzip.decompress((verification/'parallel-float-edges.json.gz').read_bytes()))
    count,_,_=validate_parallel_float(float_record,detail,root)
    need(count==len(list(parallel_float_cases())) and 'parallel_float_edges' in groups,
         'parallel float identity inventory')
    for name,src,answer,_ in parallel_float_cases():
        inv.axiom('parallel-float-edges',src,'metrics/verification/parallel-float-edges.json.gz#'+name,
                  json.dumps((0,answer,''),separators=(',',':')))
    from parallel_composed_evidence import validate as validate_parallel_composed
    composed_record=json.loads(gzip.decompress((verification/'parallel-composed.json.gz').read_bytes()))
    count,_,_=validate_parallel_composed(composed_record,detail,root)
    need(count==len(list(parallel_float_cases())) and 'parallel_float_composed' in groups,
         'composed parallel identity inventory')
    for name,src,answer,_ in parallel_float_cases():
        inv.axiom('parallel-float-edges',src,'metrics/verification/parallel-composed.json.gz#'+name,
                  json.dumps((0,answer,''),separators=(',',':')))
    result=inv.result()
    result['release_evidence']={name:sha((verification/name).read_bytes()) for name in
                                ('release.log','release-detail.log','matrix.json')}
    return result


def verify_snapshot(record, root=Path('.')):
    """Refuse a summary or case list that differs from verified inputs."""
    actual=inventory(root)
    need(record==actual,'saved identities differ from verified inputs')
    return actual['unique_test_identities']


if __name__=='__main__':
    print(json.dumps(inventory(Path(__file__).resolve().parents[1]),indent=2))
