import pathlib, subprocess, sys, tempfile
for path in sorted((pathlib.Path(__file__).parent/'errors').glob(sys.argv[2]+'*.ax')):
    expected=path.read_text().splitlines()[0].split('// ERROR: ')[1]
    res=subprocess.run([sys.argv[1],'--check',path],text=True,capture_output=True,timeout=8)
    actual=res.stderr.splitlines()[0].partition(': error: ')[2] if res.stderr else ''
    if res.returncode!=1 or actual!=expected or '^' not in res.stderr:
        sys.exit(f'{path}: expected {expected!r}, got {res.returncode} {res.stderr}')
    # The experimental driver must reject the same invalid source before
    # emitting any output, including when the destination already exists.
    with tempfile.TemporaryDirectory() as directory:
        marker = pathlib.Path(directory) / 'existing'
        marker.write_bytes(b'keep')
        graph = subprocess.run([sys.argv[1], '--via-ir', path, '-o', marker],
                               text=True, capture_output=True, timeout=8)
        if (graph.returncode != 1 or graph.stdout or graph.stderr != res.stderr
                or marker.read_bytes() != b'keep'):
            sys.exit(f'{path}: graph diagnostic or output differed: {graph}')
    print(path.name,'PASS')
