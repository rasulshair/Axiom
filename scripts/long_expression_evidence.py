"""Verify archived compiler regression results and current release coverage."""
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tests'))
from long_expressions import cases


def need(ok, reason):
    if not ok:
        raise ValueError('long expression evidence: '+reason)


def validate(record, detail):
    programs = list(cases())
    need(record.get('schema') == 1 and
         record.get('baseline_revision') == '6b66823e662e3121cee5b68529fbef9c97291a51' and
         record.get('toolchain') == 'Debian clang 18.1.8' and
         record.get('asan_options') == 'detect_leaks=0:halt_on_error=1' and
         record.get('ubsan_options') == 'halt_on_error=1:print_stacktrace=1' and
         record.get('programs') == len(programs), 'provenance')

    expected = []
    for name, source, answer in programs:
        digest = hashlib.sha256(source.encode()).hexdigest()
        for route in ('direct', 'graph'):
            for level in ('-O0', '-O3'):
                expected.append(dict(case=name, source_sha256=digest, route=route,
                                     level=level, expected=answer, compile_status=0,
                                     compile_stderr='', run_status=0, stdout=answer,
                                     stderr='', **{'pass': True}))
    need(record.get('candidate') == expected, 'candidate source, mode or exact output')
    baseline = record.get('baseline')
    need(isinstance(baseline, list) and len(baseline) == len(expected),
         'baseline observation inventory')
    failures = 0
    for row, want in zip(baseline, expected):
        if want['case'] != 'grouped-addition':
            need(row == want, 'baseline control result')
            continue
        diagnostic = row.get('compile_stderr', '')
        failure = {k: v for k, v in want.items()
                   if k not in ('run_status', 'stdout', 'stderr')}
        failure.update(compile_status=1, compile_stderr=diagnostic,
                       sanitizer_stack_overflow=True, **{'pass': False})
        need(row == failure and
             isinstance(diagnostic, str) and
             diagnostic.startswith('SUMMARY: AddressSanitizer: stack-overflow '),
             'baseline sanitizer diagnosis or failed mode')
        failures += 1

    names = {name for name, _, _ in programs}
    names_pattern = '|'.join(re.escape(name) for name in sorted(names))
    live = [line for line in detail.splitlines()
            if re.match(rf'^(?:{names_pattern}) ', line)]
    expected_live = [f"{r['case']} {r['route']} {r['level']} PASS" for r in expected]
    need(live == expected_live, 'missing, duplicate or inconsistent live release results')
    return len(programs), failures, len(expected)
