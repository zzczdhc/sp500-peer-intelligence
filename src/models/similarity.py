"""One bounded all-pairs engine for research and serving. Stable ordering by CIK."""
from collections import defaultdict
from pathlib import Path
import gc, gzip, hashlib, os
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from scipy.spatial.distance import cdist
from snapshots import read, HERE, YEARS
from statements import SRC

TOKEN=["business","phrases","risk","mda","fsb","lsa","cbow"]
BGE=["bge","bge_risk","bge_mda"]
FUND="log_assets log_sales log_turn margin leverage growth fixed".split()
PROFILE="log_turn margin leverage growth fixed cashshare gross stock receivables opcf investment sga_pct rnd".split()

def standardize(d,cols):
    a=d[cols].to_numpy("f").copy()
    a=np.clip(a,*np.nanpercentile(a,[2,98],axis=0))
    a=(a-np.nanmean(a,axis=0))/np.maximum(.0001,np.nanstd(a,axis=0))
    return np.nan_to_num(a,nan=0)
def finite(s):
    return np.nan_to_num(s,nan=-1e6,posinf=1e6,neginf=-1e6)
def frac(score):
    """Higher is better. Average rank for tied peers."""
    return ((rankdata(finite(score),axis=-1,method="average")-.5)/score.shape[-1]).astype("f")

@lru_cache(maxsize=1)
def networks():
    result=defaultdict(list)
    with gzip.open(SRC/"data/network.txt.gz","rt") as f:
        for line in f:
            y,i,j=map(int,line.split())
            result[y].append((i,j))
    return {y:np.asarray(pairs,dtype=np.int32) for y,pairs in result.items()}

def edges(year,ciks):
    # Archive stops at 2023. No fabricated links beyond supported comparisons.
    t=networks().get(year)
    if t is None:return None
    idx=pd.Index(ciks)
    i=idx.get_indexer(t[:,0]);j=idx.get_indexer(t[:,1])
    valid=(i>=0)&(j>=0)&(i!=j)
    e=np.zeros((len(idx),len(idx)),dtype=bool)
    e[i[valid],j[valid]]=True
    return e|e.T

class Universe:
    """Rows are sorted by CIK. Inputs exclude all later outcomes and proxy lists."""
    def __init__(self,year,use_bge=True,tnic=True):
        d=self.d=read(year)
        self.year=year;self.n=len(d);self.cik=d.cik.values
        self.lookup=dict(zip(d.cik,d.idx))
        self.z=standardize(d,FUND)
        self.profile=standardize(d,PROFILE)
        assert len(set(d.cik))==len(d) and d.available.max()<=year*10000+331
        assert np.array_equal(d.acc,np.load(HERE/"repr"/f"{year}_acc.npy"))
        self.mat={k:np.load(HERE/"repr"/f"{year}_{k}.npy") for k in TOKEN}
        self.use_bge=use_bge
        self.dense={}
        if use_bge:
            for key,s in zip(BGE,["business","risk","mda"]):
                with np.load(HERE/"dense"/f"{s}_{year}.npz") as store:
                    assert np.array_equal(d.acc,store["acc"])
                    w=store["vector"]
                self.dense[key]=w
                self.mat[key]=w@w.T
        if tnic:self.tnic=edges(year,self.cik)
        else:self.tnic=None
        self.sic=d.sic.astype(int).to_numpy()
        self.x={col:d[col].to_numpy("f") for col in ["log_sales","log_assets","margin","log_turn","roa","leverage","fixed","growth","yoy","cashshare","stock","opcf","gross","rd","tag_count","fye_month","investment","rnd","netmargin","delta_margin"]}
    def compare(self,rows,cols=None,include_rank=True):
        """Use a candidate subset known by the comparison time. Exclude self separately."""
        if cols is None:cols=np.arange(self.n)
        pair=np.ix_(rows,cols)
        v={k:m[pair] for k,m in self.mat.items()}
        v["sic2"]=self.sic[rows,None]//100==self.sic[None,cols]//100
        v["sic3"]=self.sic[rows,None]//10==self.sic[None,cols]//10
        v["sic4"]=self.sic[rows,None]==self.sic[None,cols]
        if self.tnic is not None:v["tnic"]=self.tnic[pair]
        v["fund"]=-cdist(self.z[rows],self.z[cols]).astype("f")
        v["profile"]=-cdist(self.profile[rows],self.profile[cols]).astype("f")
        gap=lambda k:np.abs(self.x[k][rows,None]-self.x[k][None,cols])
        v["size"]=-.5*(gap("log_sales")+gap("log_assets"))
        # Lexicographic code match, then continuous size gap within ties.
        v["sic_size"]=100.*v["sic3"]+50.*v["sic2"]+np.maximum(-45,v["size"])
        v["margin_only"]=-np.nan_to_num(gap("margin"),nan=1e6)
        v["random"]=np.random.default_rng(7051+self.year+int(rows[0])).random(v["business"].shape,dtype=np.float32)
        v["sections"]=.55*v["business"]+.2*v["risk"]+.15*v["phrases"]+.1*v["mda"]
        v["operating"]=v["sections"]*3+.55*v["fsb"]+.14*v["sic3"]+.06*v["sic2"]+.032*v["fund"]+.016*v["size"]
        v["scale_text"]=v["sections"]*3+.15*v["sic3"]+.08*v["sic2"]+.115*v["size"]
        if include_rank:
            v["fusion"]=.7*frac(v["business"])+.3*frac(v["fund"])
        return v
    def blocks(self,rows=None,cols=None,width=120):
        if rows is None:rows=np.arange(self.n)
        if cols is None:cols=np.arange(self.n)
        for start in range(0,len(rows),width):
            ii=rows[start:start+width]
            yield ii,self.compare(ii,cols)

def sorted_ids(scores,kk,ban=None):
    a=finite(scores)
    if ban is not None:a[np.arange(len(a)),ban]=-np.inf
    return np.argsort(-a,axis=1,kind="stable")[:,:kk]

