"""Build labels and evidence separately from recomputable rank features."""
import json, os, argparse, hashlib, csv
from pathlib import Path
import numpy as np
import pandas as pd
from snapshots import HERE, YEARS, read

def fetch(years=YEARS):
    for y in years:
        for p in sorted((HERE/"lists"/str(y)).glob("*.json")):
            yield json.loads(p.read_text())

def digest(value):
    return hashlib.sha256(str(value).encode("utf8")).hexdigest()
def assemble(years=YEARS,folder=HERE,force=False):
    df=read()
    issuer={(r.year,r.cik):r.name for r in df.itertuples()}
    focal={(r.year,r.cik) for r in df[df["query"]].itertuples()}
    rows=[];summary=[]
    for rec in fetch(years):
        y,cik,t=rec["year"],rec["cik"],rec["selected"]
        q=(y,cik) in focal
        n=t["reachable"] if t else 0
        key=rec["accession"]
        assert int(rec["disclosed"].replace("-",""))>y*10000+331
        keep=q and n>=4
        summary.append(dict(year=y,cik=cik,issuer=rec["issuer"],disclosed=rec["disclosed"],accession=key,url=rec["url"],
                            query=q,n_candidates=rec["n_candidates"],tables=rec["n_valid"],selected=t is not None,
                            identified=t["matched"] if t else 0,available=n,evaluable=keep,
                            strong=(t["strong"] if t else False),multiple=rec["n_valid"]>1,
                            review_order=digest("proxy-review-v1:"+key),sha256=rec["sha256"]))
        if not t:continue
        for hit in t["hits"]:
            assert hit["peer"]!=cik
            j=hit["peer"]
            assert ((y,j) in issuer)==hit["reachable"]
            rows.append(dict(year=y,cik=cik,peer=j,accession=key,disclosed=rec["disclosed"],
                        label=hit["label"],name=issuer.get((y,j),""),explicit=hit["explicit"],
                        available=hit["reachable"],evaluable=keep,source=rec["url"],table=t["order"],
                        strong=t["strong"],unique_table=rec["n_valid"]==1,review_order=digest("peer-review-v1:"+key+":"+str(j))))
    if not summary or not rows:raise ValueError("no labels")
    s=pd.DataFrame(summary).sort_values(["year","cik"])
    l=pd.DataFrame(rows).sort_values(["year","cik","peer"])
    assert not s.duplicated(["year","cik"]).any()
    assert not l.duplicated(["year","cik","peer"]).any()
    assert (l[l.available&l.evaluable].groupby(["year","cik"]).size()>=4).all()
    folder.mkdir(parents=True,exist_ok=True)
    s.to_parquet(folder/"proxy_audit.parquet",index=False)
    l.to_parquet(folder/"proxy_links.parquet",index=False)
    expected=pd.read_csv(HERE/"proxies.csv")
    table=s.groupby("year").agg(acquired=("cik","size"),parsed=("selected","sum"),identified=("identified","sum"),
                                   available=("available","sum"),usable=("evaluable","sum"))
    table.insert(0,"index_records",expected.groupby("year").size())
    table["usable_links"]=l[l.available&l.evaluable].groupby("year").size()
    table.to_csv(folder/"proxy_flow.csv")
    print(table.to_string())
    print("USABLE",s[s.evaluable].cik.nunique(),"focal issuers",l[l.available&l.evaluable].peer.nunique(),"unique peer issuers")
    return s,l

def references(s,l):
    positive=l[l.available & l.evaluable]
    assert (positive.year<=2026).all()
    return {(int(y),int(cik)):set(map(int,g.peer)) for (y,cik),g in positive.groupby(["year","cik"])}
def labels(folder=HERE,upto=2026):
    s=pd.read_parquet(folder/"proxy_audit.parquet",filters=[("year","<=",upto)])
    l=pd.read_parquet(folder/"proxy_links.parquet",filters=[("year","<=",upto)])
    return s,l,references(s,l)

def review(folder=HERE,n=25):
    s,l,ref=labels(folder)
    for r in s[s.evaluable].sort_values("review_order").head(n).itertuples():
        rec=json.loads((HERE/"lists"/str(r.year)/(r.accession+".json")).read_text())
        t=rec["selected"]
        print(str(r.year),r.cik,r.issuer[:27],t["matched"],t["reachable"],t["strong"],r.tables,
              t["context"][-160:],t["table"][:85],flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--years",nargs="+",type=int,default=YEARS)
    ap.add_argument("--folder",default="facts")
    ap.add_argument("--review",type=int,default=0)
    a=ap.parse_args()
    assemble(a.years,Path(a.folder))
    if a.review:review(Path(a.folder),a.review)

