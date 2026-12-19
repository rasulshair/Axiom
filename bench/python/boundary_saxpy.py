"""Matched repeated SAXPY; NumPy uses a preallocated scratch array."""
import sys
from time import perf_counter


def scalar(n, repeats):
    a = [float(i % 7 - 3) for i in range(n)]
    b = [float(i % 5 - 2) for i in range(n)]
    start = perf_counter()
    for _ in range(repeats):
        for i in range(n):
            b[i] = 3.0 * a[i] + b[i]
    return perf_counter() - start, b


def vector(n, repeats):
    import numpy as np
    a = (np.arange(n) % 7 - 3).astype(np.float64)
    b = (np.arange(n) % 5 - 2).astype(np.float64)
    scratch = np.zeros_like(a)
    start = perf_counter()
    for _ in range(repeats):
        np.multiply(a, 3.0, out=scratch)
        np.add(scratch, b, out=b)
    return perf_counter() - start, b


if __name__ == '__main__':
    mode, n, repeats = sys.argv[1:]
    duration, values = {'python': scalar, 'numpy': vector}[mode](int(n), int(repeats))
    print(format(duration, '.17g'))
    # Do not round or coerce to integers: the oracle must catch wrong floats.
    sys.stdout.write(''.join(format(v, '.17g') + '\n' for v in values))
