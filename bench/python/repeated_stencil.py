"""Scalar and NumPy five-point stencils with fixed nonzero boundaries."""
import sys
from time import perf_counter

mode,n,steps=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
h,w=258,n+2
a=[[float((7*i+11*j+3*i*j)%13-6) for j in range(w)] for i in range(h)]
b=[[a[i][j] if i in (0,h-1) or j in (0,w-1) else 0.0
    for j in range(w)] for i in range(h)]
if mode=='numpy':
    import numpy as np
    a,b=np.array(a),np.array(b)
    def step(a,b):
        b[1:-1,1:-1]=(4.0*a[1:-1,1:-1]+a[:-2,1:-1]+a[2:,1:-1]+
                       a[1:-1,:-2]+a[1:-1,2:])*0.125
elif mode=='python':
    def step(a,b):
        for i in range(1,h-1):
            for j in range(1,w-1):
                b[i][j]=(4.0*a[i][j]+a[i-1][j]+a[i+1][j]+a[i][j-1]+a[i][j+1])*0.125
else:
    raise ValueError(mode)
start=perf_counter()
for _ in range(steps//2):
    step(a,b)
    step(b,a)
elapsed=perf_counter()-start
print(format(elapsed,'.17g'))
scale=8**steps
for row in a:
    for v in row:
        print(int(v*scale))
