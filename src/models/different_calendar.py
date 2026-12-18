"""Run from the frozen research workspace in an active CPU allocation."""
from pathlib import Path
import hashlib,os,csv,json,re,zipfile,time,sys,gzip
import numpy as np
import pandas as pd
from statements import digest
from snapshots import read,HERE
from filing_links import SRC as BULK
from proxy_tables import choose_record,parse_tables,derive_map,PROXY
from intervals import paired
from retrieval_metrics import ordered
from pay_position import spec,BUDGET
OUT=Path("results/different_calendar")
PLAN=OUT/"sealed.json"
METHODS={"tower":"model","scale_text":"fixed","compact":"compact","fund":"fund","business":"text"}
FINAL=Path("pay/final")
KNOWN=Path("results/pay_position")
KEYS=[5,10,20,40,80,100]
assert list(BUDGET)==KEYS
def inputs(s):
    columns=["margin","log_sales","log_assets","log_turn","growth","yoy","leverage","fixed","cashshare","rnd"]
    z=s[columns].copy()
    z["division"]=s.sic.str[:2].astype(int)
    return z
def training():
    import lightgbm as lgb
    cfg=spec()
    v=pd.read_parquet(KNOWN/"development.parquet")
    v=v[v.valid&v.metric.eq("margin")].copy()
    s=read(2023).set_index("cik").loc[v.cik]
    assert len(v)==464 and v.year.eq(2023).all() and s.available.max()<=20230331
    z=inputs(s)
    for k in ["market","sic2","sic3"]:z[k]=v[k].values
    zp=z.copy()
    zp["retrieved"]=v[["tower"+str(k) for k in KEYS]+["market"]].values@cfg["weights"]["tower"]
    result={}
    for j,table in [("issuer",z),("augmented",zp)]:
        reg=lgb.LGBMRegressor(objective="regression_l1",n_estimators=80,num_leaves=7,min_child_samples=25,
            learning_rate=.045,random_state=711,n_jobs=2,reg_lambda=2.,deterministic=True,force_col_wise=True,verbosity=-1)
        reg.fit(table,v.truth.to_numpy(),categorical_feature=["division"])
        reg.booster_.save_model(str(OUT/(j+".txt")))
        result[j]=reg
    return result

def sample():
    prior=pd.read_csv(HERE/"proxies.csv")
    forbidden=set(prior.cik)
    existing=set(prior.accession)
    for key in ("pay_calendar","pay_extended"):
        df=pd.read_csv(Path("results")/key/"directory.csv")
        assert set(df.cik)<=forbidden
        existing.update(df.accession)
    seen=set(pd.read_parquet("pay/dev/proxy_links.parquet").peer)
    d=read()
    possible=d[(d.year>=2024)&(d.fye_month!=12)&~d.cik.isin(forbidden)]
    print("SNAPSHOTS",possible.groupby("year").size().to_dict(),flush=True)
    rows=[];missing=[]
    with zipfile.ZipFile(BULK) as z:
        for cik,g in possible.groupby("cik"):
            years=set(g.year);name=f"CIK{int(cik):010d}.json"
            if name not in z.NameToInfo:
                missing.append(int(cik));continue
            group=json.loads(z.read(name))["filings"]
            def use(s):
                for acc,form,date in zip(s["accessionNumber"],s["form"],s["filingDate"]):
                    if form!="DEF 14A" or date<"2024-04-01":continue
                    y=int(date[:4])
                    if y not in years or not ("04-01"<=date[5:]<="11-30"):continue
                    assert re.fullmatch(r"\d{10}-\d{2}-\d{6}",acc)
                    assert acc not in existing
                    rows.append(dict(year=y,cik=int(cik),accession=acc,disclosed=date,known_candidate=cik in seen,
                         source=f"edgar/data/{cik}/{acc}.txt"))
            use(group["recent"])
            for old in group["files"]:
                if old["name"] in z.NameToInfo and old["filingTo"]>="2024-04-01":use(json.loads(z.read(old["name"])))
    q=pd.DataFrame(rows).sort_values(["year","cik","disclosed","accession"]).drop_duplicates(["year","cik"])
    assert not (set(q.cik)&forbidden) and q.accession.is_unique
    print("DIRECTORY",len(q),q.cik.nunique(),"missing",len(missing),"by year",q.groupby("year").size().to_dict(),flush=True)
    q.to_csv(OUT/"frame.csv",index=False)
    (OUT/"flow.json").write_text(json.dumps(dict(candidates=len(possible),issuers=possible.cik.nunique(),missing=missing,
            years=possible.groupby("year").size().to_dict(),after=len(q),after_issuers=q.cik.nunique()),indent=2,default=int))
    return q

def before():
    assert not PLAN.exists()
    cfg=spec();models=training()
    q=sample()
    pred=[];ranks=[]
    for y,g in q.groupby("year"):
        s=read(y);index=pd.Series(s.idx.values,index=s.cik)
        assert s.available.max()<=y*10000+331
        p=np.load(f"materialized/{y}/pay.npz")
        assert np.array_equal(s.cik,p["ciks"])
        x=s.margin.to_numpy()
        codes=s.sic.values
        money=inputs(s)
        for r in g.itertuples():
            i=index[r.cik];mask=np.isfinite(x);mask[i]=False
            percentile=100*((x<x[i])+.5*(x==x[i]))
            m=percentile[mask].mean()
            level=x[i]
            def frac(ids):return percentile[ids].mean() if len(ids)>=3 else m
            z=dict(year=y,cik=r.cik,margin=level,metric_available=np.isfinite(level),market=m,
              own=np.interp(level,cfg["mono"]["x"],cfg["mono"]["y"]),yearend=int(s.period.iloc[i]),issuer=s.name.iloc[i],
              available=int(s.available.iloc[i]),annual_url=s.url.iloc[i])
            for k in [2,3]:
                ids=np.flatnonzero(mask&(s.sic.str[:k].to_numpy()==codes[i][:k]))
                z["sic"+str(k)]=frac(ids)
            for name,key in METHODS.items():
                idx=p[key][i].astype(int)
                assert len(idx)==len(set(idx))==100 and i not in idx
                ranks.append(dict(year=y,cik=r.cik,method=name,peers=" ".join(map(str,s.cik.iloc[idx]))))
                values=[frac(a[mask[a]]) for a in [idx[:k] for k in KEYS]]+[m]
                z[name]=np.dot(values,cfg["weights"][name])
                z[name+"10"]=values[1]
            t=money.iloc[[i]].copy()
            for k in ["market","sic2","sic3"]:t[k]=z[k]
            z["issuer_features"]=np.clip(models["issuer"].predict(t)[0],0,100)
            t["retrieved"]=z["tower"]
            z["augmented"]=np.clip(models["augmented"].predict(t)[0],0,100)
            if not np.isfinite(level):
                for col in list(METHODS)+[k+"10" for k in METHODS]+["issuer_features","augmented","sic2","sic3","market","own"]:z[col]=np.nan
            pred.append(z)
    pd.DataFrame(ranks).to_parquet(OUT/"lists.parquet",index=False)
    pd.DataFrame(pred).to_parquet(OUT/"predictions.parquet",index=False)
    paths=[OUT/f for f in ["frame.csv","flow.json","lists.parquet","predictions.parquet","issuer.txt","augmented.txt"]]
    paths+=[Path(p) for p in ["different_calendar.md","different_calendar.py","pay_position.py","snapshots.py","proxy_tables.py",
           "retrieval_metrics.py","intervals.py","acquire.py","pay/lock.json","facts/snapshots.parquet","facts/proxies.csv",
           "pay/dev/proxy_links.parquet","results/pay_position/design.json","results/pay_position/development.parquet"]]
    assert not (OUT/"observed.csv").exists()
    PLAN.write_text(json.dumps(dict(frozen_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
         data={str(f):digest(f) for f in paths},upstream={str(y):digest(Path("materialized")/str(y)/"pay.npz") for y in [2024,2025,2026]},
         sec_directory=digest(BULK)),indent=2)+"\n")
    print("PREDICTIONS_FROZEN",len(pred),len(ranks),digest(PLAN),flush=True)

def check():
    for k,v in json.loads(PLAN.read_text())["data"].items():assert digest(Path(k))==v,k
    return pd.read_csv(OUT/"frame.csv")
def acquire():
    from acquire import retrieve
    import requests
    d=check()
    failed=0
    with (OUT/"acquisition.csv").open("a",buffering=1) as h:
        w=csv.writer(h)
        for n,r in enumerate(d.itertuples(),1):
            try:state=retrieve(r)
            except (requests.RequestException,OSError) as ex:
                state=type(ex).__name__;time.sleep(5)
            w.writerow([n,r.year,r.cik,r.accession,state])
            failed=failed+1 if state not in ("ok","cached") else 0
            if failed>=5:raise RuntimeError("Repeated SEC source failures")
            if n%40==0 or n==len(d):print(time.strftime("%T"),n,len(d),state,flush=True)
    print("TRANSFER_CACHE_READY",flush=True)

def extract():
    d=check();data=[];maps=derive_map([2024,2025,2026])
    pools={int(y):set(g.cik) for y,g in read().groupby("year")}
    for n,r in enumerate(d.itertuples(),1):
        src=PROXY/str(r.year)/(r.accession+".html.gz")
        meta=src.with_suffix(".json")
        output=dict(year=r.year,cik=r.cik,accession=r.accession,disclosed=r.disclosed,
            downloaded=meta.exists(),matched="",members="",identified=0,size=0,evaluable=False,strong=False,multiple=False,table=-1)
        if meta.exists():
            info=json.loads(meta.read_text())
            raw=gzip.open(src).read()
            assert hashlib.sha256(raw).hexdigest()==info["sha256"]
            t,nt,_=choose_record(parse_tables(raw),r.cik,maps[r.year],pools[r.year],r.year)
            output.update(url=info["url"],sha256=info["sha256"])
            if t:
                all_ids=sorted({x["peer"] for x in t["hits"]})
                names=sorted({x["peer"] for x in t["hits"] if x["reachable"]})
                assert r.cik not in all_ids and len(names)==t["reachable"]
                output.update(matched=" ".join(map(str,all_ids)),members=" ".join(map(str,names)),
                      identified=len(all_ids),size=len(names),evaluable=len(names)>=4,strong=t["strong"],multiple=nt>1,table=t["order"])
        data.append(output)
        if n%100==0:print("Extraction",n,len(d),flush=True)
    observed=pd.DataFrame(data)
    observed.to_csv(OUT/"observed.csv",index=False)
    print("TRANSFER_REFERENCES",len(observed),observed.downloaded.sum(),observed.evaluable.sum(),flush=True)

def analyze():
    d=check()
    observed=pd.read_csv(OUT/"observed.csv",keep_default_na=False)
    x=d.merge(observed,on=["year","cik","accession","disclosed"],validate="1:1")
    assert len(x)==len(d)
    refs=x[x.evaluable].copy()
    assert (refs.disclosed>refs.year.astype(str)+"-03-31").all()
    pred=pd.read_parquet(OUT/"predictions.parquet")
    refs=refs.merge(pred,on=["year","cik"],validate="1:1")
    lists=pd.read_parquet(OUT/"lists.parquet")
    seq={(r.year,r.cik,r.method):list(map(int,r.peers.split())) for r in lists.itertuples()}
    values={(s.year,s.cik):s.margin for s in read().itertuples()}
    metrics=[];records=[]
    for r in refs.itertuples():
        target=set(map(int,r.members.split()))
        assert r.cik not in target and len(target)==r.size and r.size>=4
        for method in METHODS:
            ranked=seq[r.year,r.cik,method]
            measures=ordered(ranked,target)
            metrics.append(dict(year=r.year,cik=r.cik,method=method,known=r.known_candidate,clean=r.strong and not r.multiple,
                       size=r.size,**measures))
        level=values[r.year,r.cik]
        assert np.isfinite(level)==r.metric_available
        x0=np.array([values[r.year,k] for k in target])
        x0=x0[np.isfinite(x0)]
        if len(x0)<5 or not np.isfinite(level):continue
        p=100*((x0<level).mean()+.5*(x0==level).mean())
        records.append(dict(year=r.year,cik=r.cik,known=r.known_candidate,clean=r.strong and not r.multiple,measured=len(x0),reference=p))
    metric=pd.DataFrame(metrics)
    h=pd.DataFrame(records).merge(pred,on=["year","cik"],validate="1:1")
    metric.to_parquet(OUT/"retrieval.parquet",index=False)
    h.to_parquet(OUT/"position.parquet",index=False)
    tests=[]
    def contrast(task,x,method,control,benefit):
        for label,z in [("all",x),("strong",x[x.clean]),("seen_as_peer",x[x.known]),("unseen_as_peer",x[~x.known])]+[(str(y),v) for y,v in x.groupby("year")]:
            if len(z)==0:continue
            a=z[method];b=z[control]
            v=(a-b)*benefit
            stats=paired(v,z.cik)
            assert stats["n"]==len(z)
            a1=b1=None
            if label=="all" and task in ("recall10","mae") and method=="tower" and control=="scale_text":
                q=pd.DataFrame({"cik":z.cik,"d":v}).groupby("cik").agg(total=("d","sum"),n=("d","size"))
                block=np.random.default_rng(9018).integers(len(q),size=(4000,len(q)))
                bt=q.total.values[block].sum(1)/q.n.values[block].sum(1)
                a1,b1=np.quantile(bt,[.0125,.9875])
            tests.append(dict(metric=task,sample=label,method=method,control=control,value=a.mean(),baseline=b.mean(),
                        lo975=a1,hi975=b1,**stats))
    for m in ["recall10","hits10","ndcg10","recall5","recall20"]:
        wide=metric.pivot(index=["year","cik","known","clean"],columns="method",values=m).reset_index()
        for k in METHODS:
            if k!="tower":contrast(m,wide,"tower",k,1)
    alt=["own","market","sic3","sic2","tower10","scale_text10","scale_text","compact","business","fund","issuer_features","augmented"]
    loss=h.copy()
    for key in ["tower"]+alt:loss[key]=(h[key]-h.reference).abs()
    for key in alt:contrast("mae",loss,"tower",key,-1)
    contrast("mae",loss,"augmented","issuer_features",-1)
    t=pd.DataFrame(tests)
    t.to_csv(OUT/"comparisons.csv",index=False)
    summary=dict(directory=len(d),downloaded=int(x.downloaded.sum()),named=int((x.identified>=4).sum()),evaluated=len(refs),
          firms=refs.cik.nunique(),eligible_margin=len(h),margin_firms=h.cik.nunique(),references=int(refs["size"].sum()),
          already_peer=int(refs.known_candidate.sum()),strict=int((refs.strong&~refs.multiple).sum()),
          label_hash=digest(OUT/"observed.csv"),predictions_lock=digest(PLAN),statistics=digest(OUT/"comparisons.csv"))
    (OUT/"metrics.json").write_text(json.dumps(summary,indent=2,default=int)+"\n")
    print(summary)
    print(t[t["sample"].eq("all")&t.metric.isin(["mae","hits10","recall10","ndcg10"])].round(4).to_string(index=False))
    print("TRANSFER_COMPLETE",flush=True)
if __name__=="__main__":
    assert os.environ.get("SLURM_JOB_ID")
    OUT.mkdir(exist_ok=True)
    for arg in sys.argv[1:]:
        {"before":before,"acquire":acquire,"extract":extract,"analyze":analyze}[arg]()

