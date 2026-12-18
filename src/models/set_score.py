"""Score existing-list completion after 2023 selection and immutable inference."""
from collections import defaultdict
from pathlib import Path
import os,time,json,sys
import numpy as np
import pandas as pd
from intervals import paired
from statements import digest
from snapshots import read
from set_fit import R,TMP,CHOICE,FINAL,paths,load,ranked,h

SCOPE=Path("results/prior_library/scope.parquet")
OTHER=Path("results/different_calendar/observed.csv")
LOCK=R/"predictions.json"
QKEY=["sample","year","cik"]
def people(y):
    p=pd.read_parquet(SCOPE,filters=[("year","=",y)])
    assert set(p.cik)==set(read(y).loc[lambda d:d["query"],"cik"])
    march=set(read(y).cik)
    pools={"main":{r.cik:set(map(int,r.union.split())) for r in p.itertuples() if r.any_eligible>=4}}
    if y>=2025:
        cols=["year","cik","disclosed","matched"]
        seen=pd.read_csv(OTHER,keep_default_na=False,usecols=cols)
        # Prior years only. All recipients of earlier groups who are in the
        # current pool are included, regardless of any new filing.
        seen=seen[seen.year<y]
        assert seen.disclosed.lt(f"{y}-03-31").all()
        v=defaultdict(set)
        for r in seen.itertuples():
            if r.cik in march:v[r.cik].update(set(map(int,r.matched.split()))&march)
        pools["other"]={ci:z for ci,z in v.items() if len(z)>=4}
    return pools

def pack(v):return " ".join(map(str,v))
def forecast():
    assert not LOCK.exists()
    load(CHOICE);spec=load(FINAL)
    sources=[CHOICE,FINAL,SCOPE,OTHER,"set_score.py","intervals.py","facts/snapshots.parquet"]
    rows=[]
    for y in (2024,2025,2026):
        p=R/f"matrices_{y}.npz"
        u=Path(f"materialized/{y}/pay.npz")
        sources.extend([p,u])
        with np.load(p,allow_pickle=False) as f,np.load(TMP/f"fp_{y}.npz",allow_pickle=False) as fp:
            c=f["cik"].copy();a,b=f["first"],f["second"]
            full=fp["first"],fp["second"]
            assert str(f["model"])==digest(FINAL)
            assert a.shape==b.shape==(len(c),len(c)) and a.dtype==b.dtype==np.dtype("<i2")
            assert np.array_equal(c,read(y).cik)
        ix={ci:i for i,ci in enumerate(c)}
        with np.load(u,allow_pickle=False) as old:
            assert np.array_equal(c,old["ciks"])
            tower=old["model"];fixed=old["fixed"]
        for pop,groups in people(y).items():
            seq=sorted(groups,key=lambda j:h("foil-v1:"+str(y)+":"+str(j)))
            assert len(seq)>=2
            for r,ci in enumerate(seq):
                prev=groups[ci];i=ix[ci]
                assert len(prev)>=4 and prev<=set(ix) and ci not in prev
                j=seq[(r+1)%len(seq)]
                placebo=groups[j]-{ci}
                ind={ix[t] for t in prev}
                blind={ix[t] for t in placebo}
                assert ci!=j and blind
                # Score all candidates, then remove all previously supplied names.
                ids=ranked((a,b),i,ind)
                same=ranked((a,b),i,set(reversed(sorted(ind))))
                assert np.array_equal(ids,same)
                high=ranked(full,i,ind)
                wrong=ranked((a,b),i,blind,ban=ind)
                def filtered(m):
                    v=[int(z) for z in m[i] if z not in ind]
                    assert len(v)>=20
                    return v[:20]
                record=dict(sample=pop,year=y,cik=ci,previous=pack(sorted(prev)),context_n=len(prev),control_cik=j)
                for name,order in [("set_model",ids),("unrounded",high),("mismatch",wrong),
                                   ("tower",filtered(tower)),("scale_text",filtered(fixed))]:
                    assert len(set(order))==20 and i not in order and not set(order)&ind
                    record[name]=pack(c[order])
                rows.append(record)
            print("GENERATED",pop,y,len(groups),flush=True)
    df=pd.DataFrame(rows).sort_values(QKEY)
    assert not df.duplicated(QKEY).any()
    df.to_parquet(R/"predictions.parquet",index=False)
    LOCK.write_text(json.dumps(dict(n=len(df),files=paths(sources+[R/"predictions.parquet"]),
        created=time.strftime("%FT%TZ",time.gmtime()),method=spec["method"]),indent=2)+"\n")
    print("EXPANSION_LOCK",digest(LOCK),flush=True)

def positive():
    d=pd.read_parquet("pay/final/proxy_links.parquet")
    d=d[(d.year>=2024)&d.evaluable&d.available]
    ref={(("main",y,ci)):set(g.peer) for (y,ci),g in d.groupby(["year","cik"])}
    alt=pd.read_csv(OTHER,keep_default_na=False)
    for r in alt[alt.evaluable&alt.year.ge(2025)].itertuples():
        ref["other",r.year,r.cik]=set(map(int,r.members.split()))
    return ref

def score():
    load(LOCK)
    d=pd.read_parquet(R/"predictions.parquet")
    ref=positive()
    records=[]
    for r in d.itertuples():
        t=r.sample,r.year,r.cik
        if t not in ref:continue
        prior=set(map(int,r.previous.split()))
        new=ref[t]-prior
        for k in (5,10,20):
            for name in ["tower","scale_text","mismatch","unrounded","set_model"]:
                selected=list(map(int,getattr(r,name).split()))[:k]
                count=len(new.intersection(selected))
                records.append(dict(sample=r.sample,year=r.year,cik=r.cik,method=name,k=k,added=len(new),
                       previous=len(prior),hits=count,any=int(count>0),precision=count/k,
                       recall=count/len(new) if new else np.nan,
                       same10=len(set(r.set_model.split()[:10])&set(r.unrounded.split()[:10]))/10,
                       lead=pack(selected),target=pack(sorted(new))))
    rows=pd.DataFrame(records)
    # The original study's denominator and two frozen baselines must replicate.
    original=pd.read_parquet("results/prior_library/additional.parquet")
    old=original[original.method.isin(["tower","scale_text"])]
    test=rows[rows["sample"].eq("main")&rows.method.isin(["tower","scale_text"])]
    z=test.merge(old,on=["year","cik","method","k"],validate="1:1",suffixes=["","_orig"])
    assert len(z)==len(old)==len(test)==1393*6
    assert z.hits.eq(z.hits_orig).all() and z.new.eq(z.added).all()
    rows.to_parquet(R/"outcomes.parquet",index=False)
    summary=[];comp=[]
    for (sample,k),section in rows.groupby(["sample","k"]):
        for part,v in [("all",section),("added",section[section.added>0])]:
            for period,u in [("pooled",v),*[(str(y),a) for y,a in v.groupby("year")]]:
                frame=dict(sample=sample,k=k,part=part,period=period)
                for name,g in u.groupby("method"):
                    summary.append(dict(**frame,method=name,n=len(g),issuers=g.cik.nunique(),
                        observed=(g.added>0).sum(),total=g.added.sum(),matched=g.hits.sum(),
                        hits=g.hits.mean(),any=g["any"].mean(),precision=g.precision.mean(),
                        recall=g.recall.mean() if part=="added" else np.nan,overlap10=g.same10.mean()))
                if k!=10 and period!="pooled":continue
                for metric in (["hits","any","recall"] if part=="added" else ["hits","any"]):
                    f=u.pivot(index=["year","cik"],columns="method",values=metric)
                    for ctrl in ["tower","scale_text","mismatch","unrounded"]:
                        left=f.set_model;right=f[ctrl]
                        comp.append(dict(**frame,metric=metric,control=ctrl,value=left.mean(),baseline=right.mean(),
                           win=(left>right).sum(),loss=(left<right).sum(),**paired(left-right,f.index.get_level_values("cik"))))
    s=pd.DataFrame(summary);q=pd.DataFrame(comp)
    s.to_csv(R/"summary.csv",index=False);q.to_csv(R/"paired.csv",index=False)
    print(q[q.period.eq("pooled")&q.k.eq(10)&q.metric.eq("recall")].round(4).to_string(index=False),flush=True)
    print("EXPANSION_COMPLETE",len(rows),len(s),len(q),flush=True)
if __name__=="__main__":
    assert os.environ.get("SLURM_JOB_ID") and __debug__
    for a in sys.argv[1:]:{"freeze":forecast,"score":score}[a]()

