"""Paired cluster uncertainty for repeated issuers, shared dates, and industries."""
import numpy as np
import pandas as pd
from scipy import stats

def paired(x,groups,reps=4000,seed=9018):
    d=pd.DataFrame({"diff":np.asarray(x,dtype=float),"unit":np.asarray(groups)}).dropna()
    q=d.groupby("unit").agg(total=("diff","sum"),count=("diff","size"))
    if not len(q):return dict(delta=np.nan,lo=np.nan,hi=np.nan,blocks=0,n=0)
    rng=np.random.default_rng(seed)
    v=q.total.to_numpy();n=q["count"].to_numpy();out=[]
    for i in range(0,reps,250):
        ix=rng.integers(0,len(q),size=(min(reps-i,250),len(q)))
        out.extend(v[ix].sum(axis=1)/n[ix].sum(axis=1))
    lo,hi=np.quantile(out,[.025,.975])
    return dict(delta=d["diff"].mean(),lo=lo,hi=hi,blocks=len(q),n=len(d))

def dual(x,issuer,time):
    """Conservative diagnostic with few dates. Two-way cluster sandwich with t critical."""
    a=pd.DataFrame(dict(diff=np.asarray(x),id=np.asarray(issuer),time=np.asarray(time))).dropna()
    a["u"]=a["diff"]-a["diff"].mean()
    def comp(cols):
        z=a.groupby(cols).u.sum()
        return len(z)/max(len(z)-1,1)*np.dot(z,z)/len(a)**2
    v=comp("id")+comp("time")-comp(["id","time"])
    df=min(a.id.nunique(),a.time.nunique())-1
    if v<0 or df<1:return dict(twoway_low=np.nan,twoway_high=np.nan)
    d=stats.t.ppf(.975,df)*np.sqrt(v)
    return dict(twoway_low=a["diff"].mean()-d,twoway_high=a["diff"].mean()+d)

