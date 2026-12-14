"""One deterministic trial. Print a checksum followed by kernel time in seconds."""
import sys
from time import perf_counter

def pure(kind, n):
    if kind == 'matmul':
        a = [[float((i*n+j)%7) for j in range(n)] for i in range(n)]
        b = [[float((i*n+j)%5) for j in range(n)] for i in range(n)]
        c = [[0.0]*n for _ in range(n)]
        start = perf_counter()
        for i in range(n):
            ci = c[i]
            for k in range(n):
                x, bk = a[i][k], b[k]
                for j in range(n):
                    ci[j] += x*bk[j]
        elapsed = perf_counter()-start
        return sum(map(sum,c)), elapsed
    if kind == 'stencil':
        a = [[0.0]*n for _ in range(n)]
        b = [[0.0]*n for _ in range(n)]
        for i in range(1,n-1):
            for j in range(1,n-1):
                a[i][j] = float((i*n+j)%7)
        start = perf_counter()
        for _ in range(10):
            for i in range(1,n-1):
                up, row, down, out = a[i-1], a[i], a[i+1], b[i]
                for j in range(1,n-1):
                    out[j] = (4.0*row[j]+up[j]+down[j]+row[j-1]+row[j+1])*0.125
            a,b = b,a
        elapsed = perf_counter()-start
        return sum(map(sum,a)),elapsed
    a = [float(i%7) for i in range(n)]
    b = [float(i%5) for i in range(n)] if kind in ('dot','saxpy') else None
    s = 0.0
    start = perf_counter()
    if kind=='dot':
        for i in range(n):
            s += a[i]*b[i]
    elif kind=='saxpy':
        for i in range(n):
            b[i] = 3.0*a[i]+b[i]
    elif kind=='sum':
        for x in a:
            s += x
    elif kind=='max':
        for x in a:
            if x>s:
                s=x
    else:
        raise ValueError(kind)
    elapsed = perf_counter()-start
    return (sum(b) if kind=='saxpy' else s),elapsed

def numpy_trial(kind,n):
    import numpy as np
    count = n*n if kind in ('matmul','stencil') else n
    a = (np.arange(count)%7).astype('float64')
    if kind in ('matmul','dot','saxpy'):
        b = (np.arange(count)%5).astype('float64')
    if kind=='matmul':
        a,b = a.reshape(n,n),b.reshape(n,n)
        c = np.zeros_like(a)
    if kind=='stencil':
        a = a.reshape(n,n)
        a[[0,-1],:] = 0
        a[:,[0,-1]] = 0
        b = np.zeros_like(a)
    start = perf_counter()
    if kind=='matmul':
        np.matmul(a,b,out=c)
    elif kind=='dot':
        c=np.dot(a,b)
    elif kind=='saxpy':
        c=3.0*a+b
    elif kind=='sum':
        c=a.sum()
    elif kind=='max':
        c=a.max()
    elif kind=='stencil':
        for _ in range(10):
            b[1:-1,1:-1]=(4.0*a[1:-1,1:-1]+a[:-2,1:-1]+a[2:,1:-1]+a[1:-1,:-2]+a[1:-1,2:])*0.125
            a,b=b,a
        c=a
    else:
        raise ValueError(kind)
    elapsed = perf_counter()-start
    return float(c.sum()),elapsed

if __name__=='__main__':
    fn = pure if sys.argv[1]=='python' else numpy_trial
    result, duration = fn(sys.argv[2],int(sys.argv[3]))
    print(result,duration,sep='\n')
