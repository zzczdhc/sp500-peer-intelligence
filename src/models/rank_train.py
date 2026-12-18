"""Historical disclosure recovery. Fit query-balanced classification and LambdaRank.

Candidate-stage misses remain misses. Never inject the label into the retrieved set.
Only the joined hit vector and group size affect optimization.
"""
import argparse, json, os, time
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from candidates import CACHE,features
from labels import labels
from snapshots import read,HERE
from statements import digest
from scope_rank import augment

ABLAT="structure language simple core dated no_codes numeric compact archive".split()
MAIN=["point","lambda","ensemble"]
OPTIONS=MAIN+ABLAT

def training_set(ref,years):
    parts=[];sizes=[];audit=[]
    f=read()
    for y in years:
        a=f[f.year==y].sort_values("idx")
        ciks=a.cik.to_numpy()
        table=pd.read_parquet(CACHE/f"peer_{y}.parquet")
        keep=[(i,k) for i,k in enumerate(ciks) if (y,k) in ref]
        active=table.loc[table.i.isin([i for i,_ in keep])].copy()
        active=active.sort_values(["i","j"]).reset_index(drop=True)
        assert active.i.nunique()==len(keep)
        counts=active.groupby("i",sort=True).size().to_numpy()
        n=len(ciks)
        positive={(int(i)*n+j) for i,k in keep for j in np.flatnonzero(np.isin(ciks,list(ref[y,k])))}
        id_pair=active.i.to_numpy(dtype="int64")*n+active.j.to_numpy()
        active["hit"]=np.isin(id_pair,list(positive)).astype("i")
        assert (active.i!=active.j).all()
        assert int(active.hit.sum())<=len(positive)
        sizes.extend(counts)
        audit.append(dict(year=int(y),queries=len(keep),pairs=len(active),actual=len(positive),retrieved=int(active.hit.sum())))
        parts.append(augment(active,a))
    frame=pd.concat(parts,ignore_index=True)
    assert sum(sizes)==len(frame) and len(sizes)>20
    return frame,np.asarray(sizes,dtype=np.int32),audit
def learn(frame,sizes,kind,objective,record,path):
    original=[c for c in frame if not c.startswith(("float_","staff_"))]
    base={"scope":"all","float":"all","numeric":"structure","compact":"simple","archive":"dated"}.get(kind,kind)
    cols=features(original,base)
    if kind in ("scope","float","numeric","compact","archive"):
        cols.extend([c for c in frame if c.startswith("float_")])
    if kind in ("scope","numeric","archive"):
        cols.extend([c for c in frame if c.startswith("staff_")])
    assert not set(cols).intersection({"i","j","cik","year","hit","peer","accession"})
    target=frame.hit.to_numpy()
    cfg=dict(n_estimators=125 if objective=="binary" else 95,learning_rate=.048,num_leaves=11,max_depth=5,
             min_child_samples=100,max_bin=127,reg_lambda=1.5,random_state=221,feature_fraction=.90,
             verbosity=-1,deterministic=True,force_col_wise=True,n_jobs=3,objective=objective)
    start=time.time()
    if objective=="binary":
        npos=np.add.reduceat(target,np.r_[0,np.cumsum(sizes[:-1])])
        nneg=sizes-npos
        # Use equal total weight for each list and prevent large lists dominating.
        weights=np.where(target>0,10/np.maximum(1,np.repeat(npos,sizes)),10/np.maximum(1,np.repeat(nneg,sizes)))
        estimator=lgb.LGBMClassifier(**cfg)
        estimator.fit(frame[cols],target,sample_weight=weights)
    else:
        estimator=lgb.LGBMRanker(**cfg,lambdarank_truncation_level=20,label_gain=[0,1],lambdarank_norm=True)
        estimator.fit(frame[cols],target,group=sizes,eval_at=[10])
    booster=estimator.booster_
    booster.save_model(str(path))
    gains=booster.feature_importance(importance_type="gain")
    record[path.stem]=dict(features=cols,objective=objective,gain={k:float(v) for k,v in zip(cols,gains)},sha256=digest(path))
    print(path.stem,len(cols),round(time.time()-start,1),[cols[i] for i in np.argsort(-gains)[:6]],flush=True)

def fit(years,refdir,root,ablations=True):
    root.mkdir(parents=True,exist_ok=True)
    s,l,ref=labels(refdir,upto=max(years))
    assert l.disclosed.max()<=f"{max(years)}-06-30"
    frame,sizes,stats=training_set(ref,years)
    print("Fit",years,stats,len(frame),len(sizes),frame.hit.mean(),flush=True)
    rec={}
    for label,kind,obj in [("point","all","binary"),("lambda","all","lambdarank"),
            ("scope","scope","binary"),("scope_lambda","scope","lambdarank"),("float","float","binary")]+([(m,m,"binary") for m in ABLAT] if ablations else []):
        learn(frame,sizes,kind,obj,rec,root/(label+".txt"))
    book=dict(years=list(map(int,years)),training=stats,train_firms=sorted(set(int(k) for (y,k) in ref if y in years)),
              models=rec,latest_disclosure=s.loc[s.year.isin(years),"disclosed"].max(),lightgbm=lgb.__version__)
    (root/"rank.json").write_text(json.dumps(book,indent=2))
    print("RANK_FIT_OK")

class Ranker:
    def __init__(self,root,keys=None):
        self.root=Path(root);spec=json.loads((self.root/"rank.json").read_text());self.meta=spec
        self.models={}
        if keys is not None and "ensemble" in keys:keys=set(keys)|{"point","lambda"}
        if keys is not None and "scope_ensemble" in keys:keys=set(keys)|{"scope","scope_lambda"}
        for k,info in spec["models"].items():
            if keys is not None and k not in keys:continue
            p=self.root/f"{k}.txt"
            assert digest(p)==info["sha256"]
            self.models[k]=lgb.Booster(model_file=str(p))
    def predict(self,df,threads=3):
        scores={}
        for k,b in self.models.items():
            cols=b.feature_name()
            scores[k]=b.predict(df[cols],raw_score=True,num_threads=threads)
        for token,left,right in [("ensemble","point","lambda"),("scope_ensemble","scope","scope_lambda")]:
            if left not in scores or right not in scores:continue
            # Average standardized per-query scores so logits cannot dominate by scale.
            parts=[]
            for k in [left,right]:
                raw=pd.Series(scores[k],index=df.index)
                g=raw.groupby(df.i)
                parts.append(((raw-g.transform("mean"))/g.transform("std").clip(lower=.01)).to_numpy())
            scores[token]=.5*(parts[0]+parts[1])
        return scores
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,nargs="+",required=True)
    p.add_argument("--folder",type=Path,default=HERE)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--small",action="store_true")
    a=p.parse_args()
    fit(a.years,a.folder,a.out,not a.small)

