"""Construct March 31 cross-sections using only released inputs."""
import csv, gzip, hashlib, json, os, re, zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from statements import digest, SRC, HERE
LAB=Path(os.environ["LAB"])
YEARS=tuple(range(2018,2027))
SCOPES=("business","risk","mda")
def zipsec(sec):
    file="10-K_item"+{"business":"1","risk":"1A","mda":"7"}[sec]+".zip"
    p=LAB/file
    if not p.is_file():p=Path(os.environ["SECTIONS"])/file
    return p

class Sections:
    def __init__(self,sec):
        self.p=zipsec(sec)
        self.z=zipfile.ZipFile(self.p)
        self.locations=defaultdict(list)
        for n in self.z.namelist():
            if n.endswith(".txt") and not n.startswith("__MACOSX/"):
                self.locations[Path(n).stem].append(n)
    def read(self,acc):
        loc=self.locations.get(acc,())
        if len(loc)!=1: return ""
        return self.z.read(loc[0]).decode("utf8",errors="replace").strip()
    def __enter__(self):return self
    def __exit__(self,*args):self.z.close()

def make_snapshots():
    df=pd.read_parquet(HERE/"filings.parquet")
    k=df.loc[(df.form=="10-K")&(df.period<=df.available)].sort_values(["available","acc"])
    base=pd.read_csv(SRC/"data/universe.csv.gz")
    focal=set(base.loc[base.ready,"acc"])
    flow=[];parts=[]
    for y in YEARS:
        t=y*10000+331
        a=k.loc[(k.available<=t)&(k.available>(y-1)*10000+331)&(k.period>=(y-2)*10000+1001)].copy()
        a=a.drop_duplicates("cik",keep="last")
        a["year"]=y
        a["query"]=a.acc.isin(focal)&(a.period==(y-1)*10000+1231)
        a["eligible"]=~a.sic.str[0].eq("6")&(a.assets>=1e7)&(a.rev>=1e7)
        assert a.loc[a["query"],"eligible"].all()
        assert a.available.max()<=t
        flow.append(dict(year=y,eligible_filings=len(a),in_scope=int(a.eligible.sum()),
                         original_queries=int(((base.year==y)&base.ready).sum()),selected_queries=int(a["query"].sum())))
        parts.append(a.loc[a.eligible])
    f=pd.concat(parts,ignore_index=True).sort_values(["year","cik"]).reset_index(drop=True)
    assert f.acc.is_unique
    filelog=[]
    for sec in SCOPES:
        meta=[]
        with Sections(sec) as docs:
            for a in f.acc:
                d=docs.read(a)
                n=len(re.findall(r"[a-zA-Z]{2,}",d))
                meta.append([n,hashlib.sha256(d.encode()).hexdigest() if d else ""])
            filelog.append(dict(section=sec,file=docs.p.name,sha256=digest(docs.p)))
        f[[sec+"_words",sec+"_hash"]]=pd.DataFrame(meta)
        print(sec,len(f),int((f[sec+"_words"]>=100).sum()))
    pd.DataFrame(filelog).to_csv(HERE/"sections.csv",index=False)
    f=f[f.business_words>=100].copy()
    # Protect size and ratio features against arithmetic blowups without trimming future outcomes.
    def ratio(a,b):return a/b.where(b>0)
    f["log_sales"]=np.log(f.rev)
    f["log_assets"]=np.log(f.assets)
    f["log_turn"]=np.log(f.rev/f.assets)
    f["yoy"]=np.log(ratio(f.rev,f.rev_prev))
    f["growth"]=np.log(ratio(f.assets,f.assets_prev))
    f["roa"]=100*ratio(f.ni,.5*(f.assets+f.assets_prev))
    for name,num,den in [("margin","op","rev"),("leverage","liab","assets"),("fixed","ppe","assets"),
                         ("cashshare","cash","assets"),("rnd","rd","rev"),("sga_pct","sga","rev"),
                         ("gross","gp","rev"),("stock","inv","assets"),("receivables","ar","assets"),
                         ("investment","capex","rev"),("opcf","cfo","rev"),("netmargin","ni","rev"),
                         ("prior_margin","op_prev","rev_prev"),("goodwill","intang","assets"),
                         ("current_ratio","current","due"),("longdebt","ltd","assets")]:
        f[name]=(100 if name!="current_ratio" else 1)*ratio(f[num],f[den])
    f["delta_margin"]=f.margin-f.prior_margin
    f["tag_count"]=f.tags.str.split().str.len()
    f["fye_month"]=f.period//100%100
    f.replace([np.inf,-np.inf],np.nan,inplace=True)
    f["idx"]=f.groupby("year").cumcount()
    for record in flow:
        d=f[f.year==record["year"]]
        record.update(pool=len(d),focus=int(d["query"].sum()),all_sections=int(((d.risk_words>=100)&(d.mda_words>=100)).sum()))
        assert d.cik.is_unique and d.acc.is_unique and d.idx.to_list()==list(range(len(d)))
        print(record)
    pd.DataFrame(flow).to_csv("results/snapshots.csv",index=False)
    f.to_parquet(HERE/"snapshots.parquet",index=False)
    print("SNAPSHOTS_OK",len(f),f.cik.nunique())

def read(year=None):
    s=pd.read_parquet(HERE/"snapshots.parquet")
    if year is not None:return s[s.year==year].sort_values("idx").reset_index(drop=True)
    return s

if __name__=="__main__": make_snapshots()

