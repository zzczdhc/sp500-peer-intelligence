#!/usr/bin/env python3
"""Rebuild two trained rankers and check held-out rankings on numerical features.

This file has no dependency on the original environment or retrieval scripts.
No network connection, raw 10-K corpus or encoder weights are used. Supports
CPU training on a Slurm compute node. Records are researched as of March 31.
"""
import sys,os,json,argparse,hashlib,time,tempfile
from pathlib import Path
import pandas as pd
import numpy as np
import lightgbm as lgb

HERE=Path(__file__).resolve().parent
TRAIN=["topic_model","conditioned"]
METHODS=TRAIN+["joint_fixed","attended75"]
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(2**20),b""):h.update(b)
    return h.hexdigest()
def model(root,name,out,fitted):
    ref=root/"models"/(name+".txt")
    sealed=json.loads((root/"models/selection.json").read_text())["files"]["models/theme/"+name+".txt"]
    assert sha(ref)==sealed
    baseline=lgb.Booster(model_file=str(ref))
    if fitted:return baseline,dict(loaded=True,original=sealed)
    d=pd.read_parquet(root/"train"/(name+".parquet"))
    y=d.pop("__label").to_numpy(dtype=int)
    weight=d.pop("__weight").to_numpy()
    fold=d.pop("__fold")
    assert set(fold)=={0,1,2,3} and (weight>0).all() and set(y)=={0,1}
    assert list(d)==baseline.feature_name() and not any(k.startswith("__") for k in d)
    print(f"Training {name} with {len(d):,} rows, {len(d.columns)} columns, {int(y.sum()):,} stated positives.",flush=True)
    clf=lgb.LGBMClassifier(n_estimators=84,learning_rate=.055,num_leaves=9,max_depth=4,
            min_child_samples=95,reg_lambda=3.,max_bin=96,feature_fraction=.78,random_state=463,
            force_col_wise=True,deterministic=True,n_jobs=3,verbosity=-1)
    clf.fit(d,y,sample_weight=weight)
    b=clf.booster_
    path=out/(name+".txt")
    b.save_model(str(path))
    rebuilt=sha(path)
    print(name,"matching model file",rebuilt==sealed)
    return b,dict(rows=int(len(d)),columns=len(d.columns),positives=int(y.sum()),original=sealed,rebuilt=rebuilt,matching_hash=rebuilt==sealed)

def table(q,x,cols):
    seed=x["__seed"].to_numpy(dtype=int)
    cand=x["__candidate"].to_numpy(dtype=int)
    assert np.all(seed!=cand)
    f={}
    for key in cols:
        if key.startswith("firm_"):f[key]=x[key].to_numpy()
        elif key.startswith("absdiff_"):
            u=q[key[8:]].to_numpy()
            f[key]=np.abs(u[seed]-u[cand])
        elif key.startswith("focal_"):f[key]=q[key[6:]].to_numpy()[seed]
        else:f[key]=q[key].to_numpy()[cand]
    return pd.DataFrame(f,columns=cols)
def rank_year(root,y,models,quick):
    yr=root/str(y)
    catalog=json.loads((yr/"topics.json").read_text())
    u=pd.read_parquet(yr/"universe.parquet")
    cik=u.cik.to_numpy()
    assert (np.diff(cik)>0).all() and u.available.max()<=y*10000+331
    contexts=pd.read_parquet(yr/"context.parquet")
    example=pd.read_parquet(yr/"example.parquet") if quick else None
    rankings={};total=0
    for j,k in enumerate(catalog):
        q=contexts.loc[contexts["__topic"]==j].reset_index(drop=True)
        assert np.array_equal(q["__entity"],np.arange(len(cik)))
        question=models["topic_model"]
        qscore=question.predict(q[question.feature_name()],raw_score=True,num_threads=3)
        qorder=np.argsort(-qscore,kind="stable")
        if quick:x=example[example["__topic"]==j].reset_index(drop=True)
        else:x=pd.read_parquet(yr/"pairs"/(k+".parquet"))
        assert x["__topic"].eq(j).all()
        seeds=x["__seed"].to_numpy(dtype=int)
        candidates=x["__candidate"].to_numpy(dtype=int)
        assert (seeds!=candidates).all()
        conditional=models["conditioned"]
        cols=conditional.feature_name()
        xx=x[cols] if quick else table(q,x,cols)
        learned=conditional.predict(xx,raw_score=True,num_threads=3).astype("f")
        scores={"conditioned":learned,"joint_fixed":xx["firm_joint_fixed"].to_numpy(),"attended75":xx["firm_attended75"].to_numpy()}
        for i,ix in x.groupby("__seed",sort=False).indices.items():
            assert (np.diff(candidates[ix])>0).all()
            output={name:cik[candidates[ix[np.argsort(-v[ix],kind="stable")[:20]]]].tolist() for name,v in scores.items()}
            output["topic_model"]=cik[qorder[qorder!=i][:20]].tolist()
            for values in output.values():assert len(set(values))==20 and cik[i] not in values
            rankings[k,int(cik[i])]=output
        total+=len(x)
    print("Scored",y,len(rankings),"company-topic requests across",total,"candidate rows",flush=True)
    return rankings,total

def evaluate(root,y,rankings,quick):
    # Only here do we consult post-snapshot portfolio membership and saved ranks.
    yr=root/str(y)/"checks"
    links=pd.read_parquet(yr/"labels.parquet")
    assert links.report_date.min()>pd.Timestamp(y,3,31)
    assert (links.filing_date>=links.report_date).all()
    reference=pd.read_parquet(yr/"certified.parquet")
    expected={(r.series,r.cik,r.method):r.top20 for r in reference.itertuples()}
    records=[];dcg=1/np.log2(np.arange(2,12))
    for (topic,sid),g in links.groupby(["topic","series_id"]):
        members=set(g.cik)
        assert len(members)==len(g)
        for company in members:
            if quick and (topic,company) not in rankings:continue
            for method,choices in rankings[topic,company].items():
                target=members-{company}
                ok=list(map(int,expected[sid,company,method].split()))
                if choices!=ok:raise RuntimeError(f"Top 20 divergence: {y} {topic} {company} {method}")
                hits=np.array([c in target for c in choices[:10]])
                records.append([y,topic,sid,company,method,hits.sum(),hits.mean(),hits.sum()/len(target),
                                (hits@dcg)/dcg[:min(10,len(target))].sum()])
    assert quick or len(records)==len(links)*len(METHODS)
    return pd.DataFrame(records,columns="year topic series cik method hits10 overlap_fraction recall10 ndcg10".split())
def report(d):
    metrics=["hits10","recall10","ndcg10"]
    fund=d.groupby(["method","topic","year","series"])[metrics].mean()
    year=fund.groupby(level=[0,1,2]).mean()
    topic=year.groupby(level=[0,1]).mean()
    tab=topic.groupby(level=0).mean().sort_values("recall10",ascending=False)
    out=[]
    for baseline in ["joint_fixed","topic_model","attended75"]:
        for key in metrics:
            v=topic[key].loc["conditioned"]-topic[key].loc[baseline]
            b=np.random.default_rng(9018).choice(v.values,size=(4000,len(v)),replace=True).mean(1)
            lo,hi=np.quantile(b,[.025,.975])
            out.append(dict(control=baseline,metric=key,delta=float(v.mean()),low=float(lo),high=float(hi),wins=int((v>0).sum()),topics=len(v)))
    return tab,pd.DataFrame(out)
def run(root,out,quick,fitted):
    began=time.monotonic()
    receipt={"quick":quick,"version":lgb.__version__,"models":{},"slates":{}}
    specs=json.loads((root/"manifest.json").read_text())
    for path,tag in specs.items():
        if quick and "/pairs/" in path:continue
        if fitted and path.startswith("train/"):continue
        if sha(root/path)!=tag:raise ValueError("Input file checksum failed for "+path)
    out.mkdir(parents=True,exist_ok=True)
    if out.resolve() in [(root/k).resolve() for k in ["models","train","2025","2026"]]:
        raise ValueError("Use a separate output directory")
    m={}
    for k in TRAIN:m[k],receipt["models"][k]=model(root,k,out,fitted)
    prod={}
    for y in [2025,2026]:
        prod[y],n=rank_year(root,y,m,quick)
        receipt["slates"][str(y)]=dict(requests=len(prod[y]),candidates=n)
    d=pd.concat([evaluate(root,y,t,quick) for y,t in prod.items()],ignore_index=True)
    tab,changes=report(d)
    receipt["matched_top20_lists"]=len(d)
    print("Exact 20-name matches",len(d))
    print(tab.round(7).to_string())
    if not quick:
        assert len(d)==46716
        assert abs(tab.at["conditioned","recall10"]-.2732914579254497)<1e-10
        assert abs(tab.at["joint_fixed","hits10"]-4.850808770764596)<1e-10
        assert abs(tab.at["topic_model","ndcg10"]-.5460583412717139)<1e-10
        print(changes.round(7).to_string(index=False))
    else:print("Smoke sample only. Do not cite scores from this subset.")
    tab.to_csv(out/"recomputed.csv")
    changes.to_csv(out/"paired.csv",index=False)
    receipt["runtime_s"]=round(time.monotonic()-began,2)
    receipt["verified"]=True
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2))
    print("REPLAY_VERIFIED",receipt,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--quick",action="store_true",help="Score only one example per topic-year")
    p.add_argument("--fitted",action="store_true",help="Skip fitting and load the archived rankers")
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--output",type=Path,default=Path("new_results"))
    a=p.parse_args()
    if not os.getenv("SLURM_JOB_ID"):sys.exit("Please run inside a Slurm allocation.")
    run(a.data,a.output,a.quick,a.fitted)
