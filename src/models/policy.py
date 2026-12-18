"""Choose once on validation and seal the pay policy before final evaluation."""
from pathlib import Path
import argparse, json
import pandas as pd
import numpy as np
from retrieval_metrics import summarize
from statements import digest

FIXED="fund lsa cbow bge business risk mda phrases fsb size sic_size fusion operating scale_text screen sections profile scale_public".split()
SMALL="simple compact numeric".split()
CANDIDATES="point lambda ensemble scope scope_lambda scope_ensemble float dated archive tower kernels merge_point merge_ensemble merge_scope merge_scope_ensemble merge_float".split()
SENTINELS="sic2 sic3 tnic tnic_ranked fund bge business sic_size screen scale_text scale_public".split()
FILES="acquire.py labels.py proxy_tables.py policy.py rank_train.py similarity.py candidates.py scope_rank.py scale.py evaluate_lists.py towers.py intervals.py retrieval_metrics.py pay_report.py retrieval_lock.md protocol.md".split()
def choose(x,names):
    tab=x.loc[names].reset_index()
    assert tab.queries.nunique()==1
    return tab.sort_values(["recall10","ndcg10","method"],ascending=[False,False,True]).method.iloc[0]

def agree(sets):
    # Unlabeled cross-model agreement. Fixed parents intentionally ignore the selected variant.
    names=["scope","tower","compact","business"]
    if any(n not in sets for n in names):raise ValueError("Need all agreement rankers")
    lists=[set(sets[k][:10]) for k in names]
    assert all(len(l)==10 for l in lists)
    return sum(len(a&b) for i,a in enumerate(lists) for b in lists[:i])/60

def agreement(x):
    base=x.loc[x.method.isin(["scope","tower","compact","business"]),["year","cik","method","peers"]]
    z=base.pivot(index=["year","cik"],columns="method",values="peers")
    result=[]
    for (y,c),r in z.iterrows():
        a=agree({k:r[k].split() for k in z.columns})
        result.append(dict(year=y,cik=c,agreement=a))
    return pd.DataFrame(result)

def seal(batch,inputs,model,out):
    out.mkdir(exist_ok=True,parents=True)
    path=out/"lock.json"
    if path.exists():raise FileExistsError(path)
    d=pd.read_parquet(batch/"query_metrics.parquet")
    assert set(d.year)=={2023}
    meta=json.loads((model/"rank.json").read_text())
    assert meta["years"]==[2018,2019,2020,2021,2022]
    x=summarize(d)
    pick=choose(x,CANDIDATES)
    ref=choose(x,FIXED)
    small=choose(x,SMALL)
    z=agreement(pd.read_parquet(batch/"lists.parquet"))
    z=z.merge(d[d.method==pick],on=["year","cik"],validate="1:1")
    assert len(z)==len(d[d.method==pick])
    bounds=np.unique(np.quantile(z.agreement,[1/3,2/3],method="nearest")).tolist()
    z["tier"]=np.digitize(z.agreement,bounds)
    calibration=z.groupby("tier").agg(n=("cik","size"),agreement=("agreement","mean"),hits=("hits10","mean"),
                                      recall=("recall10","mean"),coverage=("one10","mean")).reset_index()
    calibration.to_csv(out/"agreement_validation.csv",index=False)
    sums={f:digest(Path(f)) for f in FILES}
    label_hashes={p.name:digest(p) for p in inputs.glob("proxy_*.parquet")}
    assert len(label_hashes)==2
    info=dict(selected=pick,fixed=ref,compact=small,agreement=bounds,bins=calibration.to_dict("records"),
              candidates=CANDIDATES,baselines=FIXED,trained_controls=SMALL,
              train=meta["years"],selection=[2023],test=[2024,2025,2026],
              development_labels=label_hashes,ranker=digest(model/"rank.json"),tower=digest(model/"tower.json"),
              validation=digest(batch/"query_metrics.parquet"),code=sums)
    path.write_text(json.dumps(info,indent=2))
    x.loc[list(dict.fromkeys([pick,ref,small]+SENTINELS+CANDIDATES+SMALL))].to_csv(out/"validation.csv")
    print("LOCKED",pick,ref,small,digest(path))
    print(x.loc[[pick,ref,small],["recall10","ndcg10","hits10"]])
    print(calibration.round(3).to_string(index=False))

def verify(path,dev=None,all_labels=None):
    r=json.loads(Path(path).read_text())
    for f,h in r["code"].items():assert digest(Path(f))==h, f
    if dev is not None:
        for f,h in r["development_labels"].items():
            assert digest(Path(dev)/f)==h
            if all_labels is not None:
                old=pd.read_parquet(Path(dev)/f).reset_index(drop=True)
                new=pd.read_parquet(Path(all_labels)/f,filters=[("year","<=",2023)]).reset_index(drop=True)
                pd.testing.assert_frame_equal(old,new)
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["freeze","verify"])
    p.add_argument("--batch",type=Path,default=Path("pay/validation"))
    p.add_argument("--inputs",type=Path,default=Path("pay/dev"))
    p.add_argument("--models",type=Path,default=Path("models/dev"))
    p.add_argument("--out",type=Path,default=Path("pay"))
    p.add_argument("--all-labels",type=Path)
    a=p.parse_args()
    if a.action=="freeze":seal(a.batch,a.inputs,a.models,a.out)
    else:verify(a.out/"lock.json",a.inputs,a.all_labels);print("POLICY_VERIFIED")

