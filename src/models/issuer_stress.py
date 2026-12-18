"""Issuer-excluded refits and recovery among never-observed links."""
import argparse,json
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
from policy import verify
from blind import fold,FOLDS
from rank_train import training_set,learn
from towers import train as train_tower
from pay_inference import PaySearch,require,TOWER
from similarity import Universe
from labels import labels
from statements import digest
from intervals import paired
from retrieval_metrics import ordered
DEV=Path("pay/dev")
DEST=Path("models/issuer")
REPORT=Path("results/pay")
Y=list(range(2018,2024))
def fit(spec):
    s,l,ref=labels(DEV,upto=2023)
    wanted=set().union(*(require(spec[k]) for k in ["selected","compact"]))
    if spec["selected"].startswith("merge_"):wanted.add("tower")
    for k in range(FOLDS):
        path=DEST/str(k);path.mkdir(exist_ok=True,parents=True)
        ds=s[s.cik.map(fold)!=k].copy()
        dl=l[l.cik.map(fold)!=k].copy()
        ds.to_parquet(path/"proxy_audit.parquet",index=False)
        dl.to_parquet(path/"proxy_links.parquet",index=False)
        left={i:peers for i,peers in ref.items() if fold(i[1])!=k}
        frame,size,stats=training_set(left,Y)
        notes={}
        for name in sorted(wanted-TOWER):
            kind={"lambda":"all","point":"all","scope_lambda":"scope"}.get(name,name)
            obj="lambdarank" if name.endswith("lambda") else "binary"
            learn(frame,size,kind,obj,notes,path/f"{name}.txt")
        ids=sorted({int(cik) for _,cik in left});assert all(fold(cik)!=k for cik in ids)
        (path/"rank.json").write_text(json.dumps(dict(years=Y,training=stats,train_firms=ids,models=notes,latest_disclosure=ds.disclosed.max()),indent=2))
        del frame
        if wanted&TOWER:train_tower(Y,path,path)
        print("ISSUER EXCLUDED",k,len(ids),flush=True)
def report(spec):
    _,l,ref=labels(Path("pay/final"))
    d=pd.read_parquet("pay/test/query_metrics.parquet")
    a0=d[d.method==spec["selected"]]
    b=d[d.method==spec["fixed"]]
    scores=[]
    for y in [2024,2025,2026]:
        u=Universe(y,True,False)
        for k in range(FOLDS):
            r=PaySearch(u,DEST/str(k),spec,False)
            search=np.array([i for i,c in enumerate(u.cik) if fold(c)==k and (y,int(c)) in ref])
            assert not set(u.cik[search]).intersection(r.model.meta["train_firms"])
            for step in range(0,len(search),60):
                ii=search[step:step+60]
                orders=r.batch(ii)
                for pos,i in enumerate(ii):
                    c=int(u.cik[i]);truth=ref[y,c]
                    rec=lambda m:ordered(u.cik[orders[spec[m]][pos]],truth)["recall10"]
                    scores.append((y,c,k,rec("selected"),rec("fixed"),rec("compact")))
            print("Cold",y,k,len(search),flush=True)
        del u
    g=pd.DataFrame(scores,columns="year cik fold excluded fixed compact".split())
    keep=["year","cik"]
    g=g.merge(a0[keep+["recall10","first"]],on=keep,validate="1:1").rename(columns={"recall10":"regular"})
    g=g.merge(b[keep+["recall10"]],on=keep,validate="1:1")
    assert np.allclose(g.fixed,g.recall10) and len(g)==len(a0)
    g.to_csv(REPORT/"cold_scores.csv",index=False)
    total=[]
    for tag,x in [("all",g),("seen",g[~g["first"]]),("unseen",g[g["first"]])]:
        for k in ["fixed","compact","regular"]:
            total.append(dict(sample=tag,comparison=k,score=x.excluded.mean(),base=x[k].mean(),**paired(x.excluded-x[k],x.cik)))
    t=pd.DataFrame(total)
    t.to_csv(REPORT/"cold_contrasts.csv",index=False)
    print(t.round(4).to_string(index=False))
    print("ISSUER_STRESS_OK")
def novel(spec):
    _,l,truth=labels(Path("pay/final"))
    d=pd.read_parquet("pay/test/lists.parquet")
    m=spec["selected"];b=spec["fixed"];c=spec["compact"]
    sub=d[d.method.isin([m,b,c,"business"])].pivot(index=["year","cik"],columns="method",values="peers")
    out=[]
    for kind in ["train","all_prior"]:
        for y in [2024,2025,2026]:
            past=l[l.year<=(2023 if kind=="train" else y-1)]
            groups={cik:set(g.peer) for cik,g in past.groupby("cik")}
            for cik,r in sub.loc[y].iterrows():
                h=groups.get(cik,set());seen=truth[y,cik]&h;unseen=truth[y,cik]-h
                if not len(h) or not unseen:continue
                scores={"year":y,"cik":cik,"kind":kind,"novel":len(unseen),"repeat":len(seen)}
                for name in [m,b,c,"business"]:
                    ids=[int(j) for j in r[name].split()]
                    filtered=[j for j in ids if j not in h]
                    if len(filtered)<10:raise ValueError("Need deeper rankings")
                    scores[name]=ordered(filtered,unseen)["recall10"]
                out.append(scores)
    rows=[]
    for tag,g in pd.DataFrame(out).groupby("kind"):
        for k in [b,c,"business"]:
            rows.append(dict(history=tag,method=m,reference=k,value=g[m].mean(),base=g[k].mean(),
                        **paired(g[m]-g[k],g.cik)))
    t=pd.DataFrame(rows)
    t.to_csv(REPORT/"novel_history.csv",index=False)
    print(t.round(4).to_string(index=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=["fit","score"]);args=p.parse_args()
    spec=verify("pay/lock.json",DEV)
    if args.step=="fit":fit(spec)
    else:
        report(spec);novel(spec)

