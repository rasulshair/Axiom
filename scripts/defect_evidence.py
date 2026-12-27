"""Count documented defects and existing regression references per defect."""
import collections
from pathlib import Path
import re

FIELDS = ('Found by', 'Phase', 'Severity')
HEADER = re.compile(r'^### (BUG-\d+)\b.*$', re.M)


def test_reference(field, root):
    """Resolve the first documented path, either root-relative or Markdown."""
    link = re.match(r'^\[[^\]]+\]\(([^)\s]+)\)', field)
    if link:
        path = root/'docs'/link.group(1).split('#', 1)[0]
    else:
        match = re.match(r'^(?:`)?(tests/[^\s`]+)(?:`)?', field)
        if not match:
            return False
        path = root/match.group(1).split('#',1)[0]
    scope = (root/'tests').resolve()
    return path.resolve().is_relative_to(scope) and path.is_file()


def inventory(root=Path('.')):
    root = Path(root)
    log = (root/'docs/BUGS.md').read_text()
    entries = list(HEADER.finditer(log))
    if len({entry[1] for entry in entries}) != len(entries):
        raise ValueError('duplicate confirmed defect ID')
    counts = {key: collections.Counter() for key in FIELDS}
    with_test = 0
    for i, entry in enumerate(entries):
        body = log[entry.end():entries[i+1].start() if i+1 < len(entries) else len(log)]
        for field in FIELDS:
            values = re.findall(r'^- '+field+r': (\S+)', body, re.M)
            if len(values) != 1:
                raise ValueError(f'{entry[1]}: expected one {field} field')
            counts[field][values[0]] += 1
        fixed = bool(re.search(r'^- Fix: \S', body, re.M))
        refs = re.findall(r'^- Regression test: (.+)$', body, re.M)
        if fixed and any(test_reference(ref,root) for ref in refs):
            with_test += 1
    return {**{key: dict(counts[key]) for key in FIELDS},
            'entries': len(entries), 'fixes_with_test': with_test}
