"""Build historical numeric similarity features independently by year before fitting."""
from pool import *
from mentions import discover
import sys
if __name__=='__main__':
    groups=[int(v) for v in sys.argv[1:]]
    print('preparing',groups)
    for y in sorted(set(groups+[y+1 for y in groups])):
        d=getset(y)
        print('training history',y,len(d))
    for y in groups:
        print('EXTRACT',y)
        discover(y)
        x=field_cache(getset(y),y)
        print('FEATURES',y,x[0].shape)
        del x
        gc.collect()
    print('READY',groups)
