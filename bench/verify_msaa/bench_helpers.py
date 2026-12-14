import numpy as np,cv2
def bbox(m):
    y,x=np.nonzero(m)
    return None if not len(x) else [int(x.min()),int(y.min()),int(x.max()),int(y.max())]
def lcc(m):
    n,l,st,_=cv2.connectedComponentsWithStats(m.astype(np.uint8),connectivity=8)
    if n<=1: return m.copy(),0
    k=1+np.argmax(st[1:,4]); return l==k,n-1
