"""Cross-check the Boolean paths in the logic fixture against native execution."""
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile


def walk(text, inputs):
    """Follow only the operations used on reachable paths in this fixture."""
    blocks = {}
    for line in text.splitlines():
        if line.startswith('bb'):
            label = line.removesuffix(':')
            blocks[label] = []
        elif line.startswith('  '):
            blocks[label].append(line.split('@')[0].replace(',', '').split())

    params = iter(inputs)
    values = {}
    block = 'bb0'
    incoming = None
    # Acyclic graphs cannot visit more blocks than the dump contains.
    for _ in range(len(blocks)):
        for words in blocks[block]:
            if words[0] == 'br':
                block = words[2] if values[words[1]] else words[3]
                break
            if words[0] == 'goto':
                block = words[1]
                break
            if words[0] == 'jump':
                incoming = values[words[1]]
                block = words[2]
                break
            if words[0] == 'ret':
                return values[words[1]]
            name = words[0].removesuffix(':')
            if words[3] == 'param':
                values[name] = next(params)
            elif words[3] == 'join' and incoming is not None:
                values[name], incoming = incoming, None
            elif words[3] == 'const':
                values[name] = {'true': True, 'false': False, '0': 0, '1': 1}[words[4]]
            else:
                raise AssertionError(f'unexpected reachable operation in {block}: {words}')
        else:
            raise AssertionError(f'missing terminator in {block}')
    raise AssertionError('graph did not return')


def check(compiler, fixture):
    def run(*args):
        return subprocess.check_output(args, text=True, timeout=30)

    choose, main = run(compiler, '--dump-ir', fixture).split('fn main -> i64')
    if walk(main, ()) != 0:
        raise AssertionError('short-circuited main should return zero')
    expected = []
    calls = []
    for a, b, c in product((False, True), repeat=3):
        value = walk(choose, (a, b, c))
        if value is not (a or (b and c)):
            raise AssertionError((a, b, c, value))
        expected.append(str(value).lower())
        args = ', '.join(str(v).lower() for v in (a, b, c))
        calls.append(f'print(choose({args}));')
    # Compile the same definition with a harness using the direct backend.
    with tempfile.TemporaryDirectory() as tmp:
        src, binary = Path(tmp) / 'calls.ax', Path(tmp) / 'calls'
        src.write_text(fixture.read_text().split('fn main')[0] +
                       'fn main() -> i64 {\n' + '\n'.join(calls) + '\nreturn 0; }\n')
        for opt in ('-O0', '-O3'):
            run(compiler, src, opt, '--no-inline', '-o', binary)
            result = run(binary).splitlines()
            if result != expected:
                raise AssertionError((opt, result, expected))


if __name__ == '__main__':
    check(sys.argv[1], Path(sys.argv[2]))
