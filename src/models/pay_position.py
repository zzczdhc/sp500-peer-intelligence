"""At March, estimate financial position against the group in the upcoming proxy."""
from pathlib import Path
import os,json,argparse
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression
from snapshots import read
from statements import digest
from intervals import paired
from continuity import share
from position import BUDGET
from context_cache import encode
from portable_build import write

OUT=Path("results/pay_position")
LOCK=OUT/"design.json"
PRINCIPAL="tower"
REFERENCE="scale_text"
ORDERED=[PRINCIPAL,REFERENCE,"kernels","compact","business","bge","fund"]
GROUP=["sic2","sic3","tnic"]
INPUTS=["pay_position.py","pay_position_plan.md","position.py","continuity.py",
     "pay/validation/lists.parquet","pay/dev/proxy_links.parquet","pay/lock.json","facts/snapshots.parquet"]
def prior_links(links,y):
    past=links[links.year==y-1]
    assert (past.disclosed<f"{y}-03-31").all()
    return {c:set(g.peer) for c,g in past.groupby("cik")}

def request(i,x,order,past):
    val=x[i]
    if not np.isfinite(val):return {}
    pool=np.isfinite(x);pool[i]=False
    q=100*((x<val)+.5*(x==val))
    avg=q[pool].mean()
    r=dict(level=val,market=avg)
    def scalar(key,ids):
        assert i not in ids
        usable=ids[pool[ids]]
        r[key+"_n"]=len(usable)
        r[key]=q[usable].mean() if len(usable)>=3 else avg
    scalar("prior",past)
    for key in GROUP:scalar(key,order[key])
    for key in ORDERED:
        ids=order[key];assert i not in ids and len(ids)==100
        n=pool[ids].cumsum()
        c=(q[ids]*pool[ids]).cumsum()
        for m in BUDGET:
            r[key+str(m)]=c[m-1]/n[m-1] if n[m-1]>=3 else avg
    return r

def measures(years,dev):
    folder=Path("pay/dev" if dev else "pay/final")
    ranks=Path("pay/validation" if dev else "pay/test")
    lists=pd.read_parquet(ranks/"lists.parquet",filters=[("method","in",ORDERED+GROUP)])
    hist=pd.read_parquet(folder/"proxy_links.parquet")
    audit=pd.read_parquet(folder/"proxy_audit.parquet")
    labels=audit.loc[audit.evaluable].set_index(["year","cik"])
    result=[]
    for y in years:
        d=read(y)
        idx=dict(zip(d.cik,d.idx))
        past=prior_links(hist,y)
        arrays={k:d[k].to_numpy(float) for k in ["margin","roa","rev"]}
        z=lists[lists.year==y]
        assert len(z)==len(ORDERED+GROUP)*sum(audit.evaluable&(audit.year==y))
        actual=hist[(hist.year==y)&hist.available&hist.evaluable]
        assert (actual.disclosed>f"{y}-03-31").all()
        targets={c:np.array([idx[k] for k in g.peer],int) for c,g in actual.groupby("cik")}
        if not dev:
            cached=np.load(f"materialized/{y}/pay.npz")
            assert np.array_equal(cached["ciks"],d.cik)
        for c,b in z.groupby("cik"):
            order={m.method:np.array([idx[int(s)] for s in m.peers.split()],int) for m in b.itertuples()}
            i=idx[c]
            if not dev:
                assert np.array_equal(order[PRINCIPAL],cached["model"][i])
                assert np.array_equal(order[REFERENCE],cached["fixed"][i])
            assert all(len(j)==len(set(j)) and i not in j for j in order.values())
            old=np.array(sorted(idx[k] for k in past.get(c,set()) if k in idx and k!=c),int)
            for name,x in arrays.items():
                # Potential estimates are complete before we look up outcomes.
                fields=request(i,x,order,old)
                r=labels.loc[y,c]
                target=targets[c]
                assert len(target)>=4 and i not in target
                obs=x[target]
                obs=obs[np.isfinite(obs)]
                valid=len(obs)>=5 and np.isfinite(x[i])
                truth=100*((obs<x[i]).mean()+.5*(obs==x[i]).mean()) if valid else np.nan
                result.append(dict(year=y,cik=c,metric=name,valid=valid,known=np.isfinite(x[i]),truth=truth,
                    total=len(target),n_ref=len(obs),clean=r.strong and not r.multiple,disclosed=r.disclosed,**fields))
        print("GROUPS",y,len(targets),flush=True)
    f=pd.DataFrame(result)
    assert not f.duplicated(["metric","year","cik"]).any()
    return f

def basic(x):
    return [x+str(k) for k in BUDGET]+["market"]
def estimate(f,p):
    g=f.copy()
    v=g.prior_n>=3;history=g.prior
    result={}
    for name in ORDERED:
        avg=g[basic(name)].to_numpy()@np.array(p["weights"][name])
        result[name+"_pooled"]=avg
    if p.get("mono"):
        ref=p["mono"]
        result["own"]=np.where(g.metric=="margin",np.interp(g.level,ref["x"],ref["y"]),np.nan)
    if p.get("share"):
        for k,w in p["share"].items():
            f0=result[k+"_pooled"] if k in ORDERED else g[k]
            result[k+"_fallback"]=np.where(v,history,f0)
            result[k+"_blend"]=np.where(v,history+w*(f0-history),f0)
    return g.assign(**result)
def develop():
    OUT.mkdir(exist_ok=True,parents=True)
    assert not LOCK.exists()
    s=json.loads(Path("pay/lock.json").read_text())
    assert s["selected"]==PRINCIPAL and s["fixed"]==REFERENCE
    h=measures([2023],True)
    h.to_parquet(OUT/"development.parquet",index=False)
    g=h[(h.metric=="margin")&h.valid]
    y=g.truth.to_numpy()
    spec=dict(weights={},year=2023,n=len(g),total=int(sum(h.metric=="margin")),history=int((g.prior_n>=3).sum()),
            sources={name:digest(Path(name)) for name in INPUTS})
    for name in ORDERED:
        x=g[basic(name)].to_numpy()/100;n=x.shape[1]
        def loss(v):return np.mean((x@v-y/100)**2)
        def deriv(v):return 2*x.T@(x@v-y/100)/len(g)
        fit=minimize(loss,np.ones(n)/n,jac=deriv,method="SLSQP",bounds=[(0.,1.)]*n,
          constraints=[dict(type="eq",fun=lambda u:u.sum()-1,jac=lambda u:np.ones(n))],options={"ftol":1.e-13})
        assert fit.success
        w=np.clip(fit.x,0.,1.);w/=w.sum()
        assert loss(w)<=min(map(loss,np.eye(n)))+1e-8
        spec["weights"][name]=w.tolist()
    iso=IsotonicRegression(y_min=0,y_max=100,out_of_bounds="clip").fit(g.level,y)
    spec["mono"]=dict(x=iso.X_thresholds_.tolist(),y=iso.y_thresholds_.tolist())
    a=estimate(g,spec)
    q=a[a.prior_n>=3]
    spec["share"]={}
    for name in ORDERED+GROUP+["market"]:
        model=name+"_pooled" if name in ORDERED else name
        spec["share"][name]=share(q.prior.to_numpy(),q[model].to_numpy(),q.truth.to_numpy(),np.ones(len(q))/len(q))
    E=estimate(g,spec)
    width={}
    for k in ["tower_pooled","tower_blend","scale_text_pooled","prior","sic3","own"]:
        width[k]=float(np.quantile(abs(E[k]-E.truth),.8))
    spec["band"]=width
    LOCK.write_text(json.dumps(spec,indent=2)+"\n")
    print("PAY_POSITION_DESIGN",len(g),len(q),spec["weights"]["tower"],spec["share"]["tower"],width,
          digest(LOCK),flush=True)
def spec():
    info=json.loads(LOCK.read_text())
    for key,value in info["sources"].items():assert digest(Path(key))==value,key
    return info

def score():
    config=spec()
    h=measures([2024,2025,2026],False)
    assert len(h)==3*1501
    d=estimate(h,config)
    w=json.loads(Path("results/position/recipe.json").read_text())["weights"]["conditioned"]["weight"]
    share0=json.loads(Path("results/position/continuity.json").read_text())["alpha"]["history_plus"]["same_issuer"]
    pred=d[basic(PRINCIPAL)].to_numpy()@w
    d["topic_transfer"]=np.where(d.year>=2025,pred,np.nan)
    d["topic_history"]=np.where(d.year<2025,np.nan,np.where(d.prior_n>=3,d.prior+share0*(pred-d.prior),pred))
    d.to_parquet(OUT/"cases.parquet",index=False)
    scores=[];tests=[];uncert=[]
    methods=["market","prior","own"]+GROUP+[j+str(k) for j in ORDERED for k in BUDGET]+[j+"_pooled" for j in ORDERED]+[
       j+end for j in ORDERED+GROUP+["market"] for end in ["_fallback","_blend"]]+["topic_transfer","topic_history"]
    for metric,q in d[d.valid].groupby("metric"):
        for label,t in [("all",q),("history",q[q.prior_n>=3]),("no_prior",q[q.prior_n<3]),("clean",q[q.clean]),
                ("matched_sic",q[q.sic3_n>=3]),("app",q[q.year>=2025])]+[(str(y),q[q.year==y]) for y in (2024,2025,2026)]:
            names=[k for k in methods if t[k].notna().all()]
            err=t[names].sub(t.truth,axis=0);loss=err.abs()
            head=dict(metric=metric,sample=label,queries=len(t),companies=t.cik.nunique())
            for key in names:
                scores.append(dict(**head,method=key,value=loss[key].mean(),median=loss[key].median(),bias=err[key].mean(),
                    within10=(loss[key]<=10).mean()))
            for model,refs in [("tower_pooled",["scale_text_pooled","tower10","kernels_pooled","compact_pooled","business_pooled",
                 "bge_pooled","fund_pooled","market","sic3","sic2","tnic","own","topic_transfer","prior"]),
                 ("tower_blend",["scale_text_blend","compact_blend","kernels_blend","prior","tower_fallback","tower_pooled",
                  "sic3_blend","sic3","own","topic_history","market_blend"]),
                 ("tower10",["scale_text10","sic3","fund10","bge10","kernels10","compact10"])]:
                if label not in ("all","app"):refs=[r for r in refs if r in ["prior","sic3","scale_text_pooled","scale_text_blend","tower_pooled","tower_fallback"]]
                for k in refs:
                    if k not in names:continue
                    v=loss[k]-loss[model]
                    tests.append(dict(**head,method=model,control=k,value=loss[model].mean(),reference=loss[k].mean(),
                         win=(v>1.e-8).mean(),**paired(v,t.cik)))
            for k,width in config["band"].items():
                if k not in names:continue
                flag=abs(t[k]-50)>width
                ok=flag&(t.truth!=50)
                right=(t[k]-50)*(t.truth-50)>0
                uncert.append(dict(**head,method=k,width=width,covered=(loss[k]<=width).mean(),issued=flag.mean(),
                        n_issued=int(flag.sum()),n_ties=int((flag&(t.truth==50)).sum()),accuracy=right[ok].mean()))
    for key,items in [("scores",scores),("contrasts",tests),("uncertainty",uncert)]:
        pd.DataFrame(items).to_csv(OUT/(key+".csv"),index=False)
    v=pd.DataFrame(tests)
    print(v[(v.metric=="margin")&(v["sample"]=="all")][["method","control","n","value","reference","delta","lo","hi"]].round(4).to_string(index=False))
    print("PAY_POSITION_COMPLETE",h[h.valid].groupby("metric").size().to_dict(),digest(OUT/"contrasts.csv"),flush=True)

def export():
    p=spec()
    for y in (2025,2026):
        d=read(y);s=np.load(f"materialized/{y}/pay.npz")
        assert np.array_equal(s["ciks"],d.cik)
        g=s["model"].astype(int)
        code=encode(g[:,20:],len(g))
        code["policy"]=dict(weights=p["weights"]["tower"],budget=BUDGET,alpha=p["share"]["tower"],
                width=p["band"]["tower_blend"],fit_year=2023,sha256=digest(LOCK))
        code["sales_order"]=d.rev.rank(method="dense").fillna(0).astype(int).tolist()
        print("PAY_POSITION_CACHE",y,write(f"y{y}",code),flush=True)

if __name__=="__main__":
    assert os.environ.get("SLURM_JOB_ID")
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["develop","score","export"])
    a=parser.parse_args()
    {"develop":develop,"score":score,"export":export}[a.action]()

