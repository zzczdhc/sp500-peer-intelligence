"""List metrics for incomplete references and tied, unranked peer networks."""
from collections import defaultdict
import math
import numpy as np
import pandas as pd
from intervals import paired

D=1/np.log2(np.arange(1,101)+1)
DD=np.r_[0,np.cumsum(D)]

def ordered(ids,relevant):
    """Recall denominator is *all* in-scope positives even when retrieval missed them."""
    n=len(relevant)
    if n==0:raise ValueError("reference is empty")
    hit=np.asarray([int(k in relevant) for k in ids[:100]],dtype=float)
    h=np.flatnonzero(hit[:10])
    z=dict(returned=min(10,len(ids)),recall5=hit[:5].sum()/n,hits10=hit[:10].sum(),
           recall10=hit[:10].sum()/n,recall20=hit[:20].sum()/n,recall50=hit[:50].sum()/n,recall100=hit[:100].sum()/n,
           ndcg10=(hit[:10]*D[:len(hit[:10])]).sum()/DD[min(n,10)],
           mrr10=1./(h[0]+1) if len(h) else 0.,one10=float(len(h)>0))
    return z

def tied(ids,relevant):
    """Expected metrics for uniform permutations within a group. Empty slots score zero."""
    n=len(relevant);m=len(ids)
    if n==0:raise ValueError("reference is empty")
    h=len(set(ids)&relevant);p=h/max(1,m)
    surv=1.;mrr=0.
    for r in range(1,min(m,10)+1):
        first=surv*h/(m-r+1)
        mrr+=first/r
        surv=max(0,surv-first)
    z=dict(returned=min(10,m),hits10=min(10,m)*p,mrr10=mrr,one10=1-surv,
           ndcg10=p*DD[min(m,10)]/DD[min(n,10)])
    z.update({f"recall{k}":min(k,m)*p/n for k in [5,10,20,50,100]})
    return z

def summarize(d):
    cols=["recall5","recall10","recall20","recall50","recall100","ndcg10","mrr10","hits10","one10","returned"]
    tab=d.groupby("method")[cols].mean()
    tab.insert(0,"issuers",d.groupby("method").cik.nunique())
    tab.insert(0,"queries",d.groupby("method").size())
    tab["per_name_recall"]=d.groupby("method").hits10.sum()/d.groupby("method").n_ref.sum()
    tab["positive_mapped_lower"]=d.assign(value=d.hits10/d.n_mapped).groupby("method").value.mean()
    return tab.sort_values("recall10",ascending=False)

def matched(df,method,targets=None,metric="recall10",sample="all",reps=4000):
    a=df[df.method==method][["cik","year","sector",metric]].rename(columns={metric:"score"})
    out=[]
    for k,g in df.groupby("method"):
        if method==k or (targets is not None and k not in targets):continue
        b=g.merge(a,on=["cik","year","sector"],validate="1:1").dropna(subset=["score",metric])
        if len(b)==0:continue
        gap=b.score-b[metric]
        res=paired(gap,b.cik,reps=reps)
        sector=paired(gap,b.sector,reps=min(reps,2500))
        out.append(dict(sample=sample,metric=metric,primary=method,reference=k,value=b.score.mean(),
                        control=b[metric].mean(),win=(gap>0).mean(),tie=(gap==0).mean(),
                        sector_lo=sector["lo"],sector_hi=sector["hi"],**res))
    return pd.DataFrame(out)

