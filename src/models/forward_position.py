"""Next-year margin forecasts on the original, frozen search results.

No access to next-year groups or accounting numbers inside produce().
Training has its own time slice. score() alone joins test-year labels.
See forward_position.md for the research choices and limitations.
"""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import os,json,sys
import numpy as np
import pandas as pd
from intervals import paired

R=Path("results")
D=R/"forward_position"
F=Path("facts/snapshots.parquet")
DEV=R/"pay_position/development.parquet"
DESIGN=R/"pay_position/design.json"
ALT=R/"different_calendar"
SEAL=D/"seal.json"
INDEX=["year","cik"]
RAW=["margin","log_sales","log_assets","log_turn","growth","yoy","leverage","fixed","cashshare","rnd"]
CONTEXT=["division","sic2","sic3","market"]
FEATURES={"raw":RAW,"context":RAW+CONTEXT,"peer":RAW+CONTEXT+["tower"],"screen":RAW+CONTEXT+["scale_text"]}
LEVELS=["margin","position"]
CARRY=["tower","scale_text","market","sic2","sic3"]
WITH_PRIOR=["archive_model","archive_screen"]
def sha(path):
    h=sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):h.update(block)
    return h.hexdigest()
def check(files):
    for name,digest in files.items():assert sha(name)==digest,name
def snapshot(y):
    # Date filters are applied in the Parquet reader.
    t=pd.read_parquet(F,filters=[("year","=",y)])
    assert len(t)>1000 and t.cik.is_unique and t.year.eq(y).all()
    assert (t.period<=t.available).all() and t.available.max()<=y*10000+331
    return t.set_index("cik")
def group_names(y,cohort):
    if cohort=="other":
        assert y in (2024,2025)
        a=pd.read_csv(ALT/"observed.csv",keep_default_na=False)
        return {r.cik:(r.disclosed,list(map(int,r.members.split()))) for r in a[a.year.eq(y)&a.evaluable].itertuples()}
    folder=Path("pay/dev" if y==2023 else "pay/final")
    z=pd.read_parquet(folder/"proxy_links.parquet",filters=[("year","=",y)])
    z=z[z.evaluable&z.available]
    assert not z.duplicated(["cik","peer"]).any()
    return {ci:(q.disclosed.iloc[0],sorted(q.peer)) for ci,q in z.groupby("cik")}
def follow(y,cohort):
    today=snapshot(y);future=snapshot(y+1)
    t0=y*10000+331
    f=future.reindex(today.index)
    a=pd.to_datetime(today.period.astype(str),format="%Y%m%d")
    b=pd.to_datetime(f.period.astype("Int64").astype(str),format="%Y%m%d",errors="coerce")
    ok=(f.available>t0)&(f.period>t0)&(f.acc!=today.acc)&((b-a).dt.days.between(280,455))&np.isfinite(f.margin)
    actual=f.margin.where(ok).dropna().to_dict()
    rows=[]
    for ci,(date,peers) in group_names(y,cohort).items():
        assert ci in today.index and ci not in peers and len(peers)==len(set(peers))>=4
        assert f"{y}-03-31"<date<f"{y+1}-01-01" and set(peers)<=set(today.index)
        use=sorted(j for j in peers if j in actual)
        row=dict(cik=ci,year=y,disclosed=date,cohort=cohort,n_members=len(peers),n_measured=len(use),
            members=" ".join(map(str,peers)),measured=" ".join(map(str,use)),status="ok",
            next_margin=np.nan,next_position=np.nan,below=0,ties=0,follow_end=0,follow_available=0)
        if not np.isfinite(today.at[ci,"margin"]):row["status"]="missing_current"
        elif ci not in actual:
            if ci not in future.index:row["status"]="no_next_filing_in_universe"
            elif not np.isfinite(f.at[ci,"margin"]):row["status"]="missing_next_margin"
            else:row["status"]="timing"
        elif len(use)<5:row["status"]="insufficient_group"
        else:
            x=np.array([actual[j] for j in use])
            lower=int((x<actual[ci]).sum());ties=int((x==actual[ci]).sum())
            row.update(next_margin=actual[ci],next_position=(100*lower+50*ties)/len(x),
                below=lower,ties=ties,follow_end=int(f.at[ci,"period"]),follow_available=int(f.at[ci,"available"]))
        rows.append(row)
    return pd.DataFrame(rows).sort_values(INDEX)

def features(y,cohort):
    s=snapshot(y)
    if y==2023:
        assert cohort=="main"
        d=pd.read_parquet(DEV)
        v=d[d.metric.eq("margin")&d.level.notna()].set_index("cik")
        assert v.year.eq(y).all() and v.index.is_unique
        p=json.loads(DESIGN.read_text())["weights"]
        t=v[["market","sic2","sic3"]].copy()
        for method in ("tower","scale_text"):
            t[method]=v[[method+str(k) for k in (5,10,20,40,80,100)]+["market"]].values@np.asarray(p[method])
    elif cohort=="main":
        t=pd.read_csv(R/f"worklist/march_{y}.csv",float_precision="round_trip").set_index("cik")
        assert t.year.eq(y).all() and t.index.is_unique
        assert set(t.index)==set(s[s["query"]&s.margin.notna()].index)
        assert t.prior_date.dropna().lt(f"{y}-03-31").all()
        t=t[["sic2","sic3","tower","scale_text"]+WITH_PRIOR].copy()
        m=s.margin.dropna()
        t["market"]=((m.rank(method="average")-1)*100/(len(m)-1)).loc[t.index]
    elif cohort=="other":
        t=pd.read_parquet(ALT/"predictions.parquet",filters=[("year","=",y)])
        t=t[t.metric_available].set_index("cik")[CARRY].copy()
        assert t.index.is_unique
    else:raise ValueError(cohort)
    x=s.loc[t.index,RAW].copy()
    x["division"]=s.loc[t.index,"sic"].astype(str).str[:2].astype(int)
    x=x.join(t,validate="one_to_one")
    assert x[CARRY].notna().all().all() and (x[CARRY].max()<=100.000001).all()
    x["cohort"]=cohort;x["year"]=y
    x["available"]=s.loc[t.index,"available"]
    x["period"]=s.loc[t.index,"period"]
    return x.reset_index().sort_values(INDEX)

def fit():
    import lightgbm as lgb
    e=follow(2023,"main")
    t=features(2023,"main")
    data=e[e.status.eq("ok")].merge(t,on=INDEX+["cohort"],how="left",validate="1:1")
    assert data.margin.notna().all() and data.follow_available.max()<=20240331
    assert len(data)>100 and data.year.eq(2023).all()
    data.to_parquet(D/"training.parquet",index=False)
    fits={}
    for target in LEVELS:
        for k,cols in FEATURES.items():
            model=lgb.LGBMRegressor(objective="regression_l1",n_estimators=80,num_leaves=7,min_child_samples=25,
                learning_rate=.045,random_state=711,n_jobs=2,reg_lambda=2.,deterministic=True,force_col_wise=True,verbosity=-1)
            model.fit(data[cols],data["next_"+target],categorical_feature=["division"] if "division" in cols else [])
            model.booster_.save_model(str(D/f"{target}_{k}.txt"))
            fits[(target,k)]=model
    print("DEVELOPMENT",len(data),data.follow_available.max(),flush=True)
    return fits

def produce():
    assert not SEAL.exists()
    fits=fit()
    pieces=[]
    for cohort in ["main","other"]:
        for y in [2024,2025]:
            z=features(y,cohort)
            for (target,k),model in fits.items():
                p=model.predict(z[FEATURES[k]])
                z[target+"_"+k]=np.clip(p,0,100) if target=="position" else p
            pieces.append(z)
    pp=pd.concat(pieces,ignore_index=True)
    assert not pp.duplicated(INDEX).any()
    # One firm changed fiscal year-end. It is eligible for a December queue
    # but never for the original proxy collection. Both dated forecasts stay.
    # Disjointness is a property of potential scored lists, checked again below.
    alt=set(pp.loc[pp.cohort.eq("other"),"cik"])
    shared=sorted(alt.intersection(pp.loc[pp.cohort.eq("main"),"cik"]))
    assert alt.isdisjoint(pd.read_csv("facts/proxies.csv").cik)
    assert alt.isdisjoint(pd.read_parquet(D/"training.parquet",columns=["cik"]).cik)
    print("CROSS_CALENDAR_FORECAST_ONLY",shared,flush=True)
    assert pp.available.le(pp.year*10000+331).all()
    pp.to_parquet(D/"predictions.parquet",index=False)
    src=[Path(k) for k in ("forward_position.md","forward_position.py","intervals.py","pay/lock.json",
            "pay/dev/proxy_links.parquet","results/worklist/seal.json","results/different_calendar/sealed.json")]
    src+=[DEV,DESIGN,F,ALT/"predictions.parquet",D/"training.parquet",D/"predictions.parquet"]
    src+=[Path("facts/proxies.csv"),Path("calendar_note.md")]
    src.extend([R/f"worklist/march_{y}.csv" for y in (2024,2025)])
    src.extend(sorted(D.glob("*.txt")))
    stamp=dict(utc=datetime.now(timezone.utc).isoformat(),rows=len(pp),feature_order=FEATURES,files={str(p):sha(p) for p in src})
    SEAL.write_text(json.dumps(stamp,indent=2)+"\n")
    print("FORWARD_PREDICTIONS",len(pp),sha(SEAL),flush=True)

def lossdiff(v,ids):
    z=paired(v,ids)
    x=pd.DataFrame({"v":np.array(v),"id":np.asarray(ids)}).groupby("id").v.agg(["sum","count"])
    rng=np.random.default_rng(9018)
    take=rng.integers(len(x),size=(4000,len(x)))
    samples=x["sum"].values[take].sum(1)/x["count"].values[take].sum(1)
    a,b,c,d=np.quantile(samples,[.0125,.025,.975,.9875])
    assert np.isclose(b,z["lo"]) and np.isclose(c,z["hi"])
    return dict(**z,lo975=a,hi975=d)

def summarize(data):
    rows=[];pairs=[]
    for cohort,group in data.groupby("cohort"):
        for year,h in [("all",group),*[(str(y),g) for y,g in group.groupby("year")]]:
            for target in LEVELS:
                base=dict(cohort=cohort,period=year,endpoint=target)
                p={key:h[target+"_"+key].to_numpy() for key in FEATURES}
                if target=="position":
                    for key in CARRY+(WITH_PRIOR if cohort=="main" else []):p[key]=h[key].to_numpy()
                else:p["persistence"]=h.margin.to_numpy()
                y=h["next_"+target].to_numpy()
                losses={}
                for method,u in p.items():
                    assert np.all(np.isfinite(u)) and np.all(np.isfinite(y))
                    v=np.abs(u-y);losses[method]=v
                    row=dict(**base,method=method,n=len(h),companies=h.cik.nunique(),mae=v.mean(),median=np.median(v),
                        p90=np.quantile(v,.90))
                    if target=="position":
                        low=y<=25;mark=u<=25
                        row.update(positives=low.sum(),flagged=mark.sum(),coverage=mark.mean(),
                            true_positive=int((low&mark).sum()),accuracy=(low==mark).mean(),
                            always_high=(~low).mean(),precision=low[mark].mean() if mark.any() else np.nan,
                            recall=mark[low].mean() if low.any() else np.nan)
                    rows.append(row)
                tests=[("peer",k) for k in ("context","screen","raw")]+[("screen","context")]
                if target=="position":
                    tests.extend([("tower",k) for k in ["scale_text","sic2","sic3","market","peer","context"]])
                    if cohort=="main":tests.extend([("archive_model","archive_screen"),("archive_model","tower")])
                else:tests.extend([("peer","persistence"),("context","persistence")])
                for winner,ref in tests:
                    ours=losses[winner];theirs=losses[ref]
                    pairs.append(dict(**base,model=winner,control=ref,value=ours.mean(),baseline=theirs.mean(),
                        win=(ours<theirs).mean(),**lossdiff(theirs-ours,h.cik)))
    pd.DataFrame(rows).to_csv(D/"summary.csv",index=False)
    df=pd.DataFrame(pairs)
    df.to_csv(D/"paired.csv",index=False)
    selected=df[df.period.eq("all")&((df.model.eq("tower")&df.control.eq("scale_text"))|
          (df.model.eq("peer")&df.control.isin(["context","screen"])))]
    print(selected.round(4).to_string(index=False),flush=True)

def score():
    stamp=json.loads(SEAL.read_text());check(stamp["files"])
    p=pd.read_parquet(D/"predictions.parquet")
    eligible=pd.concat([follow(y,k) for y in (2024,2025) for k in ("main","other")],ignore_index=True)
    status=eligible.groupby(["cohort","year","status"]).size().rename("count")
    assert set(eligible[eligible.cohort.eq("main")].cik).isdisjoint(eligible[eligible.cohort.eq("other")].cik)
    status.reset_index().to_csv(D/"flow.csv",index=False)
    eligible.to_parquet(D/"coverage.parquet",index=False)
    use=eligible[eligible.status.eq("ok")]
    data=use.merge(p,on=INDEX+["cohort"],how="left",validate="1:1")
    assert data.margin.notna().all() and len(data)==len(use)
    assert (data.follow_end>data.year*10000+331).all() and (data.available<data.follow_end).all()
    assert (data.follow_end<=data.follow_available).all()
    assert (data.follow_available<=(data.year+1)*10000+331).all()
    data.to_parquet(D/"scored.parquet",index=False)
    summarize(data)
    print("FUTURE_STUDY_COMPLETE",len(data),sha(SEAL),flush=True)
if __name__=="__main__":
    if not os.environ.get("SLURM_JOB_ID") or not __debug__:raise RuntimeError("Slurm with assertions required")
    D.mkdir(exist_ok=True,parents=True)
    for action in sys.argv[1:]:{"fit":produce,"score":score}[action]()

