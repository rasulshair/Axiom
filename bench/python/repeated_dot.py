"""Scalar/NumPy comparison for the exact integer-valued repeated dot cohort."""
import sys
from time import perf_counter

mode,n,repeats=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
if mode=='numpy':
    import numpy as np
    a=np.array([k%7-3 for k in range(n)],dtype=np.float64)
    b=np.array([k%11-5 for k in range(n)],dtype=np.float64)
else:
    if mode!='python':raise ValueError(mode)
    a=[float(k%7-3) for k in range(n)]
    b=[float(k%11-5) for k in range(n)]
total=0.0
start=perf_counter()
for rep in range(repeats):
    a[rep%n]+=1.0
    if mode=='numpy':
        dot=float(np.dot(a,b))
    else:
        dot=0.0
        for k in range(n):
            dot=dot+a[k]*b[k]
    total=total+dot
elapsed=perf_counter()-start
print(format(elapsed,'.17g'))
print(format(total,'.17g'))
for v in a:print(format(v,'.17g'))
