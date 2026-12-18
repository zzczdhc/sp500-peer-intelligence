"""Live compensation list scoring. No current-year proxy records are loaded."""
from pathlib import Path
import time,json
from collections import defaultdict
import numpy as np
import pandas as pd
from candidates import capture,row_features,control
from similarity import Universe,sorted_ids
from rank_train import Ranker
from scope_rank import scale_screen,augment
from policy import agree
from snapshots import HERE
import torch

TOWER={"tower","kernels"}
def require(k):
    k=k.removeprefix("merge_")
    if k=="ensemble":return {"point","lambda"}
    if k=="scope_ensemble":return {"scope","scope_lambda"}
    return {k}
def merge(a,b):
    score=defaultdict(float)
    for s in [a,b]:
        for r,i in enumerate(s[:100]):score[int(i)]+=1/(21+r)
    return sorted(score,key=lambda i:(-score[i],i))[:100]
def serve_order(recommendations,past,mode="discover",k=10):
    d=list(map(int,recommendations))
    history=set(map(int,past))
    if mode=="discover":return d[:k]
    if mode=="additions":return [v for v in d if v not in history][:k]
    if mode=="refresh":
        priority={p:r for r,p in enumerate(d)}
        known=sorted(history,key=lambda x:(priority.get(x,10000),x))
        return (known+[v for v in d if v not in history])[:k]
    raise ValueError("mode must be discover, refresh or additions")

def past_only(a,folder):
    path=Path(folder)/"proxy_links.parquet"
    z=pd.read_parquet(path,filters=[("year","=",a.year-1)])
    assert not len(z) or (z.disclosed<f"{a.year}-03-31").all()
    meta={}
    for cik,g in z.groupby("cik"):
        keep=sorted((set(g.peer)&a.lookup.keys())-{int(cik)})
        meta[int(cik)]=dict(names=keep,source=g.source.iloc[0],date=g.disclosed.iloc[0],
                            identified=int(len(g)))
    return meta

class PaySearch:
    def __init__(self,universe,root,spec,with_support=True):
        self.a=universe;self.spec=spec;self.root=Path(root);self.support=with_support
        self.pick=spec["selected"];self.control=spec["fixed"];self.tiny=spec["compact"]
        self.wanted={self.pick,self.control,self.tiny}
        if with_support:self.wanted.update(["scope","tower","compact","business","bge","fund","scale_text"])
        self.parents=set().union(*(require(k) for k in self.wanted))
        if any(k.startswith("merge_") for k in self.wanted):self.parents.add("tower")
        self.model=Ranker(root,keys=self.parents)
        assert max(self.model.meta["years"])<universe.year
        assert self.model.meta["latest_disclosure"]<f"{universe.year}-03-31"
        torch.set_num_threads(2)
    def batch(self,ii,details=False):
        a=self.a;ii=np.asarray(ii,dtype=int)
        assert len(set(ii))==len(ii)
        t=a.compare(ii)
        keep=capture(a,ii,t)
        table=augment(row_features(a,ii,t,keep),a.d)
        rev=np.full(a.n,-1,dtype=int);rev[ii]=np.arange(len(ii))
        rows=rev[table.i.to_numpy()]
        cols=table.j.to_numpy()
        temp=self.model.predict(table,threads=2)
        logits={};score={}
        for name,pred in temp.items():
            m=np.full(keep.shape,-np.inf,dtype="f")
            m[rows,cols]=pred
            logits[name]=m
        if self.parents&TOWER:
            from towers import probabilities
            logits.update(probabilities(a,ii,self.root))
        if "scale_public" in self.wanted:t["scale_public"]=scale_screen(a,ii,t)
        for k in self.wanted:
            if k in t:score[k]=sorted_ids(t[k],100,ii)
        for k,m in logits.items():score[k]=sorted_ids(m,100,ii)
        if self.pick.startswith("merge_"):
            left=self.pick.removeprefix("merge_")
            score[self.pick]=[merge(u,v) for u,v in zip(score[left],score["tower"])]
        assert self.wanted<=set(score)
        if not details:return score
        return score,t,keep,table,logits
    def query(self,cik):
        if int(cik) not in self.a.lookup:raise KeyError("CIK is outside the snapshot pool")
        i=self.a.lookup[int(cik)]
        return {m:self.a.cik[ids[0]].tolist() for m,ids in self.batch([i]).items()}

