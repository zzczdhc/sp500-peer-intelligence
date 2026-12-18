"""Add fiscal-year public float and approximate staffing to dated pay screening."""
from functools import lru_cache
import numpy as np
import pandas as pd
from snapshots import HERE

@lru_cache(maxsize=1)
def scale_table():
    return pd.read_parquet(HERE/"scale.parquet").set_index("acc")

def extra(d):
    a=scale_table().loc[d.acc]
    assert np.array_equal(a.cik,d.cik)
    assert np.all(a.available.to_numpy()<=int(d.year.iloc[0])*10000+331)
    return a[["log_float","log_employees"]].to_numpy(dtype="f")

def augment(df,d):
    v=extra(d)
    q=df.i.to_numpy()
    j=df.j.to_numpy()
    out=df.copy()
    for idx,name in enumerate(["float","staff"]):
        pair=v[j,idx]-v[q,idx]
        out[name+"_distance"]=np.abs(pair)
        out[name+"_signed"]=pair
        out[name+"_candidate"]=v[j,idx]
        out[name+"_focal"]=v[q,idx]
    return out

def scale_screen(a,ii,t):
    """A competitive transparent size and language baseline."""
    v=extra(a.d)
    size=t["size"].copy()
    for k,weight in [(0,.45),(1,.2)]:
        e=-np.abs(v[ii,k,None]-v[None,:,k])
        size=np.where(np.isfinite(e),(1-weight)*size+weight*e,size)
    return 3*t["sections"]+.15*t["sic3"]+.08*t["sic2"]+.115*size

def adaptive_inputs(a,ii):
    x=extra(a.d)
    a0=x[:,0];a1=x[:,1]
    floats=-np.abs(a0[ii,None]-a0[None,:])
    staff=-np.abs(a1[ii,None]-a1[None,:])
    return np.nan_to_num(floats,nan=-1.6).clip(-5,0)/2.,np.nan_to_num(staff,nan=-1.6).clip(-5,0)/2.

