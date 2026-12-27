"""Record exact range seed inputs and compare initial target coverage before mutation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from range_fuzz_evidence import REFERENCE, seed_summary


def capture(out):
    out.mkdir()
    source_paths=sorted([*Path('src').rglob('*.cpp'),*Path('include').rglob('*.hpp'),
                         Path('tests/fuzz/frontend.cpp'),Path('CMakeLists.txt'),Path('CMakePresets.json')])
    seeds=sorted([*Path('tests/fuzz/corpus').glob('*.ax'),Path('tests/lit/regress/bug003.ax'),
                  *(Path(f'tests/errors/type{i}.ax') for i in (55,56,57))])
    sha=lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if revision!=REFERENCE or len(seeds)!=19:
        raise ValueError('use the pinned historical checkout and exact 19 seed inputs')
    for path in source_paths:
        if subprocess.check_output(['git','show',f'{revision}:{path.as_posix()}']) != path.read_bytes():
            raise ValueError('historical compiler source changed: '+str(path))
    record=dict(schema=1,compiler_revision=revision,binary_sha256=sha(Path('build/fuzz/fuzz_frontend')),
                clang=subprocess.check_output(['clang-18','--version'],text=True).splitlines()[0],
                sources={p.as_posix():sha(p) for p in source_paths},
                seeds={p.as_posix():{'sha256':sha(p),'source':p.read_text()} for p in seeds},
                purpose='Targeted mutation of ordered range-bound calls, zero-trip and shadowed scopes, signed boundaries and trapping expressions. Frontend only; native correctness is a separate oracle.')
    (out/'preflight.json').write_text(json.dumps(record,indent=2)+'\n')
    for label,subset in [('original',[p for p in seeds if not p.name.startswith('range-')]),('augmented',seeds)]:
        folder=Path('build')/('range-seed-'+label)
        folder.mkdir()
        for i,p in enumerate(subset):
            (folder/f'{i}.ax').write_bytes(p.read_bytes())
        command=['build/fuzz/fuzz_frontend',str(folder),'-runs=0','-seed=142857','-max_len=4096',
                 '-timeout=10','-print_final_stats=1']
        with (out/(label+'.log')).open('xb') as log:
            subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
        print(label,seed_summary((out/(label+'.log')).read_bytes(),label,len(subset)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    capture(parser.parse_args().output)
