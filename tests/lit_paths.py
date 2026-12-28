"""Exercise actual lit shell substitutions in a checkout path containing spaces."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

lit, axc, check = sys.argv[1:]
root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix="axiom lit %s ' path ") as tmp:
    work = Path(tmp)
    test_root = work / 'tests'
    shutil.copytree(root, test_root, ignore=shutil.ignore_patterns('__pycache__'))
    # Tokens cover %s, arithmetic executes %t, and aliasing invokes a
    # Python helper via %S/../../ (suffix concatenates with the quoted path).
    # Reuse the real fixtures, rather than count them as new programs.
    selected = ['lex/tokens.ax', 'run/arithmetic.ax', 'ir/array_alias.ax']
    subprocess.run([lit, '-sv', '-j', '2', f'-Daxc={axc}', f'-Dcheck={check}',
                    f'-Dout={work / "build output" / "lit"}',
                    *(test_root / 'lit' / name for name in selected)],
                   check=True, timeout=90)
