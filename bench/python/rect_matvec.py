"""Matched exact integer-valued f64 data; NumPy uses its library matmul."""
import sys
from time import perf_counter


def scalar(rows, cols, repeats):
    a = [float(i % 7 - 3) for i in range(rows*cols)]
    x = [float(k % 11 - 5) for k in range(cols)]
    y = [float(i % 5 - 2) for i in range(rows)]
    start = perf_counter()
    for _ in range(repeats):
        for i in range(rows):
            for k in range(cols):
                y[i] += a[i*cols+k]*x[k]
    return perf_counter()-start, y


def vector(rows, cols, repeats):
    import numpy as np
    a = (np.arange(rows*cols) % 7 - 3).reshape(rows,cols).astype(np.float64)
    x = (np.arange(cols) % 11 - 5).astype(np.float64)
    y = (np.arange(rows) % 5 - 2).astype(np.float64)
    scratch = np.zeros_like(y)
    start = perf_counter()
    for _ in range(repeats):
        # Separate dot then add is equivalent for these bounded exact data,
        # not for arbitrary floating-point values. No reassociation claim.
        np.matmul(a,x,out=scratch)
        np.add(y,scratch,out=y)
    return perf_counter()-start, y


if __name__ == '__main__':
    mode, rows, cols, repeats = sys.argv[1:]
    elapsed, result = {'python':scalar,'numpy':vector}[mode](int(rows),int(cols),int(repeats))
    print(format(elapsed,'.17g'))
    sys.stdout.write(''.join(format(v,'.17g')+'\n' for v in result))
