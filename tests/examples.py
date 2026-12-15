import pathlib, subprocess, sys, tempfile
with tempfile.TemporaryDirectory(prefix='axiom ') as tmp:
    dest=pathlib.Path(tmp)/'native example'
    for path in sorted((pathlib.Path(__file__).parents[1]/'examples').glob('*.ax')):
        for flags in (['-O0'],['-O3'],['-O2','--unchecked']):
            subprocess.run([sys.argv[1],path,'-o',dest,*flags],check=True,timeout=30)
            actual=subprocess.check_output([dest],text=True,timeout=20)
            expected=path.with_suffix('.out').read_text()
            if actual!=expected:
                sys.exit(f'{path} {flags}: {actual!r} != {expected!r}')
            print(path.name,flags,'PASS')
