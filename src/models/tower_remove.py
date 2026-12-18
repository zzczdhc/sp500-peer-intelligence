"""Retrain whole-list ablations under the locked family without reading new labels."""
import argparse,os,json,gc
from pathlib import Path
import torch
import numpy as np
import pandas as pd
from contextlib import contextmanager
from threadpoolctl import threadpool_limits
import towers
from tower_explain import GROUPS
from similarity import PROFILE,Universe,sorted_ids
from cache_pay import fit_info,pay_path
from labels import labels
from retrieval_metrics import ordered
from intervals import paired
from statements import digest

UNITS={"no_language":["Business text","Risk and MD&A"],"no_level":["Operating scale","Float and staffing"],
       "no_codes":["Industry codes"],"no_float_staff":["Float and staffing"],"no_bge":[],"no_filing_text_or_codes":["Business text","Risk and MD&A","Industry codes"]}
# FSB indicates a financial statement tag overlap. It is retained in no-language comparisons.
ROOT=Path("models/tower_remove")
OUT=Path("results/pay")
ORIGINAL=towers.data
Y=list(range(2018,2024))
def modify(a,ii,name):
    x,k=ORIGINAL(a,ii)
    rm=sum([GROUPS[unit] for unit in UNITS[name]],[])
    n0=len(PROFILE)+3
    sales=n0;float0=n0+30;cbow=n0+57
    bge=x.shape[1]-sum(v.shape[1] for v in a.dense.values())
    assert 0<cbow<bge and x.shape[1]==1321
    if name=="no_bge":
        rm+=["bge","bge_mda","bge_risk"];x[:,bge:]=0
    if name in ["no_language","no_filing_text_or_codes"]:x[:,cbow:]=0
    if name=="no_level":
        x[:,len(PROFILE):len(PROFILE)+2]=0
        x[:,sales:cbow]=0
        # The broad financial distance includes sales and asset amounts.
        # Retain the scale-free profile and turnover dimensions.
        rm.append("fund")
    if name=="no_float_staff":x[:,float0:cbow]=0
    k[:,:,[towers.SIGNALS.index(v) for v in rm]]=0
    assert np.isfinite(x).all()
    return x,k
@contextmanager
def without(name):
    # Patch in this process only. The original training module remains sealed on disk.
    assert towers.data is ORIGINAL
    towers.data=lambda a,ii:modify(a,ii,name)
    try:yield
    finally:towers.data=ORIGINAL
def train():
    m,spec=fit_info()
    assert spec["selected"]=="tower"
    ROOT.mkdir(parents=True,exist_ok=True)
    for name in ["replay",*UNITS]:
        dst=ROOT/name
        signature={"policy":digest(Path("pay/lock.json")),"script":digest(Path(__file__)),"notes":digest(Path("tower_decomposition.md"))}
        stamp=dst/"signature.json"
        if stamp.exists():
            v=json.loads(stamp.read_text());assert v==signature
            continue
        if name=="replay":
            towers.train(Y,Path("pay/dev"),dst)
            a=json.loads((dst/"tower.json").read_text());b=json.loads((m/"tower.json").read_text())
            assert a["kernels"]==b["kernels"] and np.allclose(a["trace"],b["trace"],atol=1e-6,rtol=1e-6)
            a=towers.load_model(str(dst))[1].state_dict()
            b=towers.load_model(str(m))[1].state_dict()
            err=max(float(torch.max(torch.abs(a[k]-b[k]))) for k in a)
            print("REPLAY DIFF",err,flush=True);assert err<1e-5
        else:
            with without(name):towers.train(Y,Path("pay/dev"),dst)
        stamp.write_text(json.dumps(signature))
        gc.collect()
        print("REFITTED",name,flush=True)
    print("ALL_TOWER_VARIANTS_FIT")
def infer():
    root,spec=fit_info()
    for y in (2024,2025,2026):
        a=Universe(y,True,False)
        reference=np.load(pay_path(y))
        ids=np.arange(a.n)
        scores={}
        for name in ["replay",*UNITS]:
            with (without(name) if name!="replay" else threadpool_limits(limits=2)):
                result=towers.predict(a,ids,ROOT/name,k=20)
            scores[name]=result["tower"].astype("u2")
            if name=="replay":
                assert np.array_equal(scores["replay"],reference["model"][:,:20])
                scores["kernels"]=result["kernels"].astype("u2")
            print("BUILT ABLATION",y,name,flush=True)
        np.savez_compressed(ROOT/f"rank_{y}.npz",**scores,ciks=a.cik,signature=digest(Path(__file__)))
        del a;gc.collect()
    print("TOWER_ABLATIONS_AVAILABLE",flush=True)
def score():
    _,spec=fit_info()
    d=pd.read_parquet("pay/test/query_metrics.parquet")
    s,l,ref=labels(Path("pay/final"))
    rows=[]
    for y in [2024,2025,2026]:
        data=np.load(ROOT/f"rank_{y}.npz")
        assert data["signature"].item()==digest(Path(__file__))
        ids=data["ciks"]
        ranks={k:ids[data[k]] for k in list(UNITS)+["replay","kernels"]}
        for i,c in enumerate(ids):
            if (y,c) not in ref:continue
            for k,lists in ranks.items():
                a=ordered(lists[i],ref[y,c])
                rows.append(dict(year=y,cik=c,method=k,hits10=a["hits10"],recall10=a["recall10"],ndcg10=a["ndcg10"]))
    t=pd.DataFrame(rows)
    result=[]
    for key in ["recall10","hits10","ndcg10"]:
        data=t.pivot(index=["year","cik"],columns="method",values=key)
        for k in ["tower","kernels"]:
            r=d[d.method==k].set_index(["year","cik"])[key]
            assert len(r)==len(data) and np.allclose(data["replay" if k=="tower" else k],r.loc[data.index])
        for name in list(UNITS)+["kernels"]:
            for scope,w in [("all",data),*[(str(y),g) for y,g in data.groupby(level=0)]]:
                result.append(dict(scope=scope,metric=key,model="tower",ablation=name,value=w.replay.mean(),control=w[name].mean(),
                    **paired(w.replay-w[name],w.index.get_level_values("cik"))))
    r=pd.DataFrame(result)
    t.to_parquet(OUT/"signal_scores.parquet",index=False)
    r.to_csv(OUT/"signal_removals.csv",index=False)
    print(r[(r.scope=="all")&(r.metric=="recall10")].round(4).to_string(index=False))
    print("TOWER_SIGNAL_REMOVALS_OK")
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("stage",choices=["train","infer","score"])
    args=a.parse_args()
    with threadpool_limits(limits=2):{"train":train,"infer":infer,"score":score}[args.stage]()

