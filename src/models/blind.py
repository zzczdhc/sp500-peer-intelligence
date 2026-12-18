"""Operating comparables with a strict numerical earnings mask.

No current or earlier income, expense magnitudes or cash from operations enter
this selection function. The matching and ranking stages share the allowlist.
"""
import argparse, hashlib, os
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.ensemble import ExtraTreesRegressor
from similarity import Universe, sorted_ids, frac, standardize, finite
from snapshots import YEARS,HERE,read

FOLDS=4
ASSETS=["log_sales","log_assets","log_turn","growth","yoy","leverage","fixed","cashshare",
        "stock","receivables","investment","goodwill","longdebt","current_ratio"]
CORE=["log_sales","log_assets","log_turn","growth","leverage","fixed"]
TREE=ASSETS+["tag_count","has_rd","sic2","sic3","inventory_item","tangible_item","intang_item"]
IDS=["year","idx","cik","acc","sic"]
MASK=IDS+ASSETS+["tag_count","has_rd","sic2","sic3","inventory_item","tangible_item","intang_item"]
BLOCKED={"op","op_prev","ni","ni_prev","gp","gp_prev","rd","rnd","sga","sga_pct","cfo","opcf","roa","margin","prior_margin","delta_margin","netmargin","gross"}
assert BLOCKED.isdisjoint(MASK)
def fold(cik):
    return int.from_bytes(hashlib.sha256(("mask-v1:"+str(int(cik))).encode()).digest()[:4],"little")%FOLDS

def allow(df):
    d=df[IDS+ASSETS+["tag_count"]].copy()
    d["has_rd"]=df.tags.str.contains("ResearchAndDevelopmentExpense",regex=False).astype("f")
    d["inventory_item"]=d.stock.notna().astype("f")
    d["tangible_item"]=d.fixed.notna().astype("f")
    d["intang_item"]=d.goodwill.notna().astype("f")
    d["sic2"]=d.sic.str[:2].astype(int)
    d["sic3"]=d.sic.str[:3].astype(int)
    assert set(d.columns)==set(MASK)
    return d
def clean(x):
    return np.nan_to_num(x[TREE].to_numpy(dtype="f"),nan=-99999,posinf=99999,neginf=-99999)

def fit_trees(history,root):
    """Fit once through 2022. For each query, exclude every label of its issuer fold."""
    import joblib
    assert history.year.max()<=2022
    x=allow(history);y=history.margin.to_numpy()
    g=x.cik.map(fold).to_numpy()
    root.mkdir(exist_ok=True)
    for v in range(FOLDS):
        ok=np.isfinite(y)&(v!=g)
        model=ExtraTreesRegressor(n_estimators=144,criterion="squared_error",max_features=.65,
                                  min_samples_leaf=18,max_depth=16,n_jobs=3,random_state=17+v)
        model.fit(clean(x[ok]),np.arcsinh(y[ok]/10))
        joblib.dump(model,root/f"leaves_{v}.joblib",compress=3)
        print("tree",v,int(ok.sum()))
def tree_sim(d,indices,candidates,root):
    import joblib
    assert set(d.columns)==set(MASK)
    f=d.cik.map(fold).to_numpy()[indices]
    sim=np.empty((len(indices),len(candidates)),dtype="f")
    prox=np.empty_like(sim)
    qscale=np.empty(len(indices),dtype="f")
    for k in np.unique(f):
        m=joblib.load(root/f"leaves_{k}.joblib")
        m.n_jobs=2
        a=clean(d)
        level=m.predict(a)
        nodes=m.apply(a)
        ii=indices[f==k]
        p=np.abs(level[ii,None]-level[None,candidates])
        # Similarity equals the fraction of trees sharing the same terminal region.
        sim[f==k]=1-cdist(nodes[ii],nodes[candidates],"hamming")
        prox[f==k]=p
        qscale[f==k]=level[ii]
    return sim,prox,qscale

def comparisons(d,mat,queries,cands,root):
    assert set(d.columns)==set(MASK)
    assert not set(mat).difference({"business","risk","fsb","phrases","lsa","cbow","bge"})
    pair=np.ix_(queries,cands)
    x={k:a[pair] for k,a in mat.items()}
    q=queries;j=cands
    code=d.sic.to_numpy().astype(int)
    for k,factor in [(2,100),(3,10),(4,1)]:
        x["sic"+str(k)]=code[q,None]//factor==code[None,j]//factor
    z=standardize(d,CORE)
    x["fund"]=-cdist(z[q],z[j]).astype("f")
    z=standardize(d,ASSETS)
    x["assets"]=-cdist(z[q],z[j]).astype("f")
    rev=d.log_sales.to_numpy(dtype="f")
    size=d.log_assets.to_numpy(dtype="f")
    x["size"]=-.5*(np.abs(rev[q,None]-rev[None,j])+np.abs(size[q,None]-size[None,j]))
    x["sic_size"]=100.*x["sic3"]+50.*x["sic2"]+x["size"]
    x["fusion"]=.7*frac(x["business"])+.3*frac(x["fund"])
    x["screen"]=2.*(np.abs(rev[q,None]-rev[None,j])<=np.log(2.5))+.14*x["sic3"]+.06*x["sic2"]+x["business"]
    x["random"]=np.random.default_rng(2700+int(d.year.iloc[0])).random(x["fund"].shape,dtype=np.float32)
    x["physical"]=2*x["business"]+.6*x["phrases"]+.4*x["risk"]+.6*x["fsb"]+.1*x["sic3"]+.1*x["assets"]
    leaf,dist,qscale=tree_sim(d,q,j,root)
    x["leaf"]=leaf
    x["level"]=-dist
    x["leaf_text"]=leaf+.35*x["business"]+.15*x["fsb"]+.08*x["risk"]-.07*dist
    x["leaf_struct"]=leaf+.05*x["business"]-.24*dist+.035*x["assets"]
    return x,qscale

BASELINES="random sic2 sic3 tnic fund assets lsa cbow bge business risk phrases fsb fusion sic_size screen physical".split()
LEARNED="leaf level leaf_text leaf_struct".split()
STRONG="fund assets lsa cbow bge business risk phrases fsb fusion sic_size screen physical".split()
MODEL_DIR=Path("models")/"masked"

def top_indices(x,eligible,banned,k=20):
    n=len(x)
    values=finite(x).copy()
    values[banned]=-np.inf
    ids=np.argsort(-values,axis=1,kind="stable")[:,:k]
    assert not banned[np.arange(n)[:,None],ids].any()
    return eligible[ids]

def generate(year,folder,all_queries=False):
    universe=Universe(year,True,True)
    full=universe.d
    safe=allow(full)
    ii=np.arange(len(safe)) if all_queries else np.flatnonzero(full["query"])
    jj=np.flatnonzero(np.isfinite(full.margin))
    masked={k:universe.mat[k] for k in ["business","phrases","risk","lsa","cbow","bge","fsb"]}
    x,qscale=comparisons(safe,masked,ii,jj,MODEL_DIR)
    banned=ii[:,None]==jj[None,:]
    if universe.tnic is not None:x["tnic"]=universe.tnic[np.ix_(ii,jj)]
    out=[]
    stats=[]
    for key in BASELINES+LEARNED:
        if key not in x:continue
        if key not in ("sic2","sic3","tnic"):
            order=top_indices(x[key],jj,banned,k=20)
            for i,peers in zip(ii,order):
                out.append((i,key,peers))
        else:
            for i,row in zip(ii,x[key]&~banned):
                out.append((i,key,jj[row]))
    # Outcome data become accessible only after all blind lists have been fixed.
    marg=full.margin.to_numpy()
    for i,peers in zip(ii,top_indices(-np.abs(marg[ii,None]-marg[None,jj]),jj,banned,k=20)):
        out.append((i,"margin_oracle",peers))
    details=pd.DataFrame(out,columns=["i","method","peers"])
    details.to_parquet(folder/f"sets_{year}.parquet",index=False)
    pd.DataFrame({"i":ii,"predicted_asinh":qscale}).to_parquet(folder/f"nuisance_{year}.parquet",index=False)
    print("Blind",year,len(ii),len(jj),len(details),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--years",nargs="+",type=int,default=[2023,2024,2025,2026])
    ap.add_argument("--fit",action="store_true")
    a=ap.parse_args()
    folder=HERE/"blind"
    folder.mkdir(parents=True,exist_ok=True)
    if a.fit:
        f=read()
        fit_trees(f[f.year<=2022].copy(),MODEL_DIR)
    for y in a.years:generate(y,folder)
    print("MASKED_OK")

