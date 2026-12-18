"""Parse business-scale signals from each matched 10-K itself.

The SEC public-float value is for non-affiliated shares and predates filing.
It is not full market capitalization. No ticker or current price is used.
"""
from pathlib import Path
import argparse, datetime as dt, hashlib, gzip, json, os, re, zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from snapshots import HERE, read, Sections
from statements import digest

NUM=r"(?:[1-9]\d{0,2}(?:,\d{3}){1,2}|[1-9]\d{1,6})"
HEAD=re.compile(r"(?<![$\w.,])(?P<n>"+NUM+r")\s+(?:(?:full[- ]time (?:equivalent )?(?:and part[- ]time )?|permanent |total |regular |global |worldwide |additional |direct ))?(?:employees|associates|team members|people|workers)\b",re.I)
QUAL=re.compile(r"\b(?:we (?:had|have|employ|employed)|our (?:global |total )?(?:workforce|headcount|employees|number of employees)|(?:company|group|corporation) (?:had|has|employed|employs)|we and our subsidiaries (?:had|have|employed)|employ(?:ed|s)? (?:approximately|about|nearly|over|more than))\b",re.I)
LOCAL=re.compile(r"(?:facilit(?:y|ies)|subsidiary|in the (?:U\.?S|United States)|in (?:Canada|China|Europe|India|North America|Asia|Mexico)|union|bargaining|represent(?:ed|s)|domestic|positions|layoff|hired|acquired|reduction|part[- ]time employees|covered by|terminated|independent contractor)",re.I)
def headcount(text):
    text=" ".join(text.split())
    hits=[]
    for m in HEAD.finditer(text):
        n=int(m["n"].replace(",",""))
        if (1900<=n<=2100 and "," not in m["n"]) or not 10<=n<=3_000_000:continue
        before=text[max(0,m.start()-108):m.start()]
        after=text[m.end():m.end()+54]
        if not QUAL.search(before) or LOCAL.search(before[-63:]+after[:30]):continue
        if re.search(r"(?:to|of (?:the|our)|by|new|nearly half of)\s*$",before,re.I):continue
        extra=bool(re.search(r"worldwide|globally|global workforce|around the world",before+after,re.I))
        hits.append((n,m.start(),m.end(),extra))
    if not hits:return np.nan,""
    if any(h[-1] for h in hits):hits=[h for h in hits if h[-1]]
    if max(h[0] for h in hits)>1.15*min(h[0] for h in hits):return np.nan,""
    n,start,end,_=hits[0]
    return n,text[max(0,start-75):end+42]
def employee():
    s=read()
    result=[]
    with Sections("business") as docs:
        for r in s.itertuples():
            n,proof=headcount(docs.read(r.acc))
            result.append((r.acc,n,proof))
    pd.DataFrame(result,columns=["acc","employees","employment_evidence"]).to_parquet(HERE/"staff.parquet",index=False)
    print("Staff",len(result),sum(bool(t[2]) for t in result))

def batch(job):
    p,chunk=job
    found=[]
    with zipfile.ZipFile(p) as z:
        for cik,accs in chunk:
            name=f"CIK{cik:010d}.json"
            if name not in z.NameToInfo:continue
            facts=json.loads(z.read(name)).get("facts",{})
            items=facts.get("dei",{}).get("EntityPublicFloat",{}).get("units",{}).get("USD",[])
            for r in items:
                if r.get("accn") in accs and r["form"]=="10-K":
                    found.append((int(cik),r["accn"],r.get("val"),r.get("end"),r.get("filed")))
    return found
def public(p):
    s=read()
    jobs=list((int(c),set(x.acc)) for c,x in s.groupby("cik"))
    parts=np.array_split(np.arange(len(jobs)),12)
    results=[]
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(batch,[(p,[jobs[i] for i in part]) for part in parts]):
            results.extend(r);print("float records",len(results),flush=True)
    t=pd.DataFrame(results,columns=["cik","acc","public_float","float_at","float_filed"]).drop_duplicates()
    t=t.loc[~t.duplicated("acc",False)]
    a=s[["year","cik","acc","available","period","assets","filed","rev"]].merge(t,on=["acc","cik"],how="left",validate="1:1")
    h=pd.to_datetime(a.period.astype(str))
    lag=(h-pd.to_datetime(a.float_at)).dt.days
    whole=a.public_float
    source=a.float_filed.str.replace("-","").astype(float)
    allow=source.le(a.available)&(source==a.filed)&lag.between(90,275)&whole.between(1e6,8e12)&(whole/a.assets).between(.0005,250)
    a["float_ok"]=allow
    a["float_lag"]=lag
    a["usable_float"]=a.public_float.where(allow)
    a.to_parquet(HERE/"float.parquet",index=False)
    (HERE/"float_source.sha").write_text(digest(p)+"  companyfacts.zip\n")
    print("public",a.public_float.count(),a.usable_float.count())
def combine():
    df=pd.read_parquet(HERE/"float.parquet").merge(pd.read_parquet(HERE/"staff.parquet"),on="acc",validate="1:1")
    # Avoid extreme unit errors and truncated counts from text.
    ok=(df.rev/df.employees).between(2000,20e6)
    df["employees_ok"]=df.employees.where(ok)
    df["log_employees"]=np.log(df.employees_ok)
    df["log_float"]=np.log(df.usable_float)
    print(df.groupby("year")[["cik","public_float","usable_float","employees","employees_ok"]].count().to_string())
    df.to_parquet(HERE/"scale.parquet",index=False)
    df.groupby("year")[["cik","public_float","usable_float","employees","employees_ok"]].count().to_csv("results/scale_coverage.csv")
    print("SCALE_OK")
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=["float","staff","combine"])
    ap.add_argument("--zip",default=Path(os.environ["LAB"])/"facts.zip",type=Path)
    a=ap.parse_args()
    if a.mode=="float":public(a.zip)
    elif a.mode=="staff":employee()
    else:combine()

