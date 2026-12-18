"""Construct externally labeled thematic retrieval tasks. No model inputs from portfolios."""
import argparse,io,zipfile,json,hashlib,csv,re
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
from snapshots import read
from proxy_tables import nom,build_map,BAD
from statements import digest
BASE=Path("themes")
EXCLUDE=re.compile(r"\b(?:short|ultrashort|leveraged|bear|bull|[1234]x|inverse|managed floor|buffer|overlay|hedged|covered call|income|premium|spread|buywrite|option|swap|bond|yield|treasury|debt|muni|credit|fixed maturity|japan|china|india|korea|emerging markets|ex.?us|ex.?u\.s\.|canada|europe|international|k-?pop|preferred|ultra)\b",re.I)
def topics():
    t=pd.read_csv("topics.tsv",sep="\t",quoting=csv.QUOTE_NONE)
    assert t.topic.is_unique and not t.isna().any().any()
    return t
def holdout(topic):
    return int(hashlib.sha256(("nport-v1:"+topic).encode()).hexdigest()[:8],16)%4==0
def folds(topic):
    return int(hashlib.sha256(("theme-crossfit-v1:"+topic).encode()).hexdigest()[:8],16)%4
def classify(title,patterns):
    title=str(title).lower().replace("®","").replace("™","").replace("–","-")
    if not re.search(r"\betf\b|exchange traded fund",title):return "not_etf"
    # Reviewed 2024 titles before training. Ambiguous sponsor names, figurative uses
    # of an industry term and explicitly mixed mandates should not define relevance.
    if re.search(r"\b(?:copper place|data refiners?|engineering the future|future vehicles (?:&|and) technology|advertising (?:&|and) marketing technology|financial (?:&|and) technology|internet of things|ai and next gen|future cloud 5g|neuroscience and health|food and agtech)\b",title):return "ambiguous"
    if EXCLUDE.search(title):return "excluded"
    candidates=[name for name,rx in patterns if rx.search(title)]
    if len(candidates)==0:return "off_topic"
    if len(candidates)>1:return "ambiguous"
    return candidates[0]

def fund_info(z,year):
    def parse(k,cols):
        with z.open(k+".tsv") as f:
            return pd.read_csv(f,sep="\t",dtype=str,usecols=cols.split(),quoting=csv.QUOTE_NONE)
    a=parse("SUBMISSION","ACCESSION_NUMBER FILING_DATE SUB_TYPE REPORT_DATE")
    b=parse("FUND_REPORTED_INFO","ACCESSION_NUMBER SERIES_ID SERIES_NAME")
    c=parse("REGISTRANT","ACCESSION_NUMBER CIK")
    d=a.merge(b,on="ACCESSION_NUMBER",validate="1:1").merge(c,on="ACCESSION_NUMBER",validate="1:1")
    d.columns=[x.lower() for x in d]
    for k in ["report_date","filing_date"]:
        d[k]=pd.to_datetime(d[k],format="%d-%b-%Y",errors="coerce")
    period=d.report_date.between(pd.Timestamp(year,4,1),pd.Timestamp(year,8,31))
    valid=d.filing_date.between(pd.Timestamp(year,7,1),pd.Timestamp(year,9,30))
    d=d[(d.sub_type=="NPORT-P")&period&valid&(d.filing_date>=d.report_date)].dropna(subset=["series_id","series_name"]).copy()
    d["gap"]=(d.report_date-pd.Timestamp(year,6,30)).abs().dt.days
    d=d.sort_values(["gap","filing_date","accession_number"]).drop_duplicates("series_id")
    pats=[(r.topic,re.compile(r"(?<![a-z])(?:"+r.match+r")",re.I)) for r in topics().itertuples()]
    d["topic"]=d.series_name.map(lambda u:classify(u,pats))
    d["year"]=year
    d["heldout"]=d.topic.map(holdout)
    d["cv"]=d.topic.map(folds)
    d["source"]=[f"https://www.sec.gov/Archives/edgar/data/{int(k)}/{a.replace('-','')}/{a}-index.htm" for k,a in zip(d.cik,d.accession_number)]
    return d
def parse(y,prior):
    src=BASE/f"nport_{y}.zip"
    assert digest(src)==json.loads((BASE/f"nport_{y}.json").read_text())["sha256"]
    issuer=read(y)
    pool=dict(zip(issuer.cik,issuer.name))
    dictionary=build_map(prior,y)
    keyword=set(topics().topic)
    small=0
    with zipfile.ZipFile(src) as z:
        d=fund_info(z,y)
        names=d[d.topic.isin(keyword)].copy()
        print("Titles",y,len(d),len(names),names.topic.nunique(),d.topic.value_counts().head(4).to_dict(),flush=True)
        assert len(names)>20
        lookup={k.encode():k for k in names.accession_number}
        matched=[]
        with z.open("FUND_REPORTED_HOLDING.tsv") as f:
            header=next(f).decode("utf-8-sig").strip().split("\t")
            columns={k:i for i,k in enumerate(header)}
            for line in f:
                if line[:20] not in lookup:continue
                row=line.decode("utf8",errors="replace").rstrip("\r\n").split("\t")
                def get(k):return row[columns[k]].strip()
                if get("ASSET_CAT")!="EC" or get("PAYOFF_PROFILE").lower()!="long" or get("DERIVATIVE_CAT"):continue
                try:
                    if float(get("CURRENCY_VALUE"))<=0 or float(get("BALANCE"))<=0:continue
                except ValueError:continue
                label=get("ISSUER_NAME")
                key=nom(label)
                cik=dictionary.get(key) if key not in BAD and len(key)>3 else None
                # Prevent a short generic key or an ambiguous historical issuer from receiving credit.
                valid=cik in pool
                matched.append(dict(accession_number=lookup[line[:20]],holding=get("HOLDING_ID"),issuer=label,cik=cik,
                    reachable=valid,name=pool.get(cik,""),current_exact=bool(valid and nom(pool[cik])==key)))
    assert len(matched)>0
    m=pd.DataFrame(matched)
    counts=m.groupby("accession_number").agg(positions=("issuer","size"),linked=("reachable","sum"))
    links=m[m.reachable].drop_duplicates(["accession_number","cik"]).copy()
    links.cik=links.cik.astype(int)
    counts["n_ref"]=links.groupby("accession_number").size()
    info=names.merge(counts.fillna(0),left_on="accession_number",right_index=True,how="left")
    cols=["positions","linked","n_ref"]
    info[cols]=info[cols].fillna(0).astype(int)
    info["usable"]=info.n_ref.between(10,100)
    info=info.rename(columns={"cik":"fund_cik"})
    info.to_csv(BASE/f"groups_{y}.csv",index=False)
    links=links.merge(info[["year","accession_number","topic","series_id","heldout","cv","usable","report_date","filing_date","source"]],how="left",on="accession_number",validate="m:1")
    links.to_parquet(BASE/f"links_{y}.parquet",index=False)
    ok=info[info.usable]
    v=links[links.usable]
    print("Usable",y,len(ok),ok.topic.nunique(),"heldout",ok[ok.heldout].topic.nunique(),"queries",len(v),"issuers",v.cik.nunique(),"coverage",round(ok.linked.sum()/ok.positions.sum(),3),flush=True)
    print("Topics",y," ".join(sorted(set(v.topic))),flush=True)
def labels(year):
    d=pd.read_parquet(BASE/f"links_{year}.parquet")
    d=d[d.usable]
    assert not d.duplicated(["series_id","cik"]).any()
    assert (d.report_date>pd.Timestamp(year,3,31)).all()
    return d
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,nargs="+",default=[2024])
    a=p.parse_args()
    prior=pd.read_parquet("facts/filings.parquet",columns=["cik","available","name"])
    for year in a.years:parse(year,prior)
    print("THEME_LISTS_OK")

