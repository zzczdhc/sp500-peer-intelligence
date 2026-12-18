"""Build a dated U.S. 10-K/10-Q store from SEC Financial Statement Data Sets.

Read every original submission independently. No last-observation-wins across
accessions. Preserve an amount only when the chosen tag and period are unique.
"""
import argparse, calendar, csv, hashlib, io, os, sys, zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd

HERE=Path("facts")
SEC=Path(os.environ["SEC"])
SRC=Path(os.environ["SRC"])
REV=["Revenues","RevenueFromContractWithCustomerExcludingAssessedTax","SalesRevenueNet","RevenueFromContractWithCustomerIncludingAssessedTax"]
BAL=dict(assets=["Assets"],liab=["Liabilities"],ppe=["PropertyPlantAndEquipmentNet"],
         current=["AssetsCurrent"],due=["LiabilitiesCurrent"],inv=["InventoryNet"],
         cash=["CashAndCashEquivalentsAtCarryingValue"],intang=["Goodwill"],ar=["AccountsReceivableNetCurrent"],
         ltd=["LongTermDebtNoncurrent","LongTermDebtAndCapitalLeaseObligations","LongTermDebtAndFinanceLeaseObligationsNoncurrent"])
FLOW=dict(rev=REV,op=["OperatingIncomeLoss"],ni=["NetIncomeLoss","ProfitLoss"],gp=["GrossProfit"],
          rd=["ResearchAndDevelopmentExpense"],sga=["SellingGeneralAndAdministrativeExpense"],
          cfo=["NetCashProvidedByUsedInOperatingActivities","NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
          capex=["PaymentsToAcquirePropertyPlantAndEquipment"],intcost=["InterestExpenseNonOperating","InterestExpense"])
TAGS={t.encode() for ts in list(BAL.values())+list(FLOW.values()) for t in ts}
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(2**20),b""): h.update(b)
    return h.hexdigest()
def source_url(cik,acc):
    return "https://www.sec.gov/Archives/edgar/data/{}/{}/{}-index.htm".format(cik,acc.replace("-",""),acc)

def process(path):
    key=path.stem
    dest=HERE/(key+".parquet")
    if dest.exists(): return
    vals=defaultdict(set)
    forms=defaultdict(set)
    with zipfile.ZipFile(path) as z:
        with z.open("sub.txt") as f:
            rows=[r for r in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig",errors="replace"),delimiter="\t")
                  if r["form"] in ("10-K","10-Q") and r["countryba"]=="US" and r["nciks"]=="1"
                  and r["sic"].isdigit() and r["accepted"] and len(r["period"])==8 and r["filed"].isdigit()
                  and r["fp"] in (["FY"] if r["form"]=="10-K" else ["Q1","Q2","Q3"])]
        keys={r["adsh"].encode() for r in rows}
        ann={r["adsh"].encode() for r in rows if r["form"]=="10-K"}
        assert len(keys)==len(rows)
        with z.open("num.txt") as f:
            assert next(f).split()[:9]==b"adsh tag version ddate qtrs uom segments coreg value".split()
            for line in f:
                if line[:20] not in keys: continue
                a,t,v,d,q,u,s,c,n,*_=line.split(b"\t")
                if t not in TAGS or s or c or not n or u!=b"USD" or not v.startswith(b"us-gaap/"): continue
                if q not in (b"0",b"4" if a in ann else b"1"):continue
                vals[a.decode(),t.decode(),int(d),int(q)].add(float(n))
        with z.open("pre.txt") as f:
            fields=next(f).split()
            assert fields[:8]==b"adsh report line stmt inpth rfile tag version".split()
            for line in f:
                if line[:20] not in ann: continue
                a,_,_,stmt,inpth,_,t,v,*_=line.split(b"\t")
                if stmt in [b"BS",b"IS",b"CF"] and inpth==b"0" and v.startswith(b"us-gaap/"):
                    forms[a.decode()].add((stmt+b"_"+t).decode())
    out=[]
    for r in rows:
        a=r["adsh"]; end=int(r["period"]); fq=4 if r["form"]=="10-K" else 1
        # FSDS ddate is the calendar month-end. sub.period is the period as filed.
        y,m=end//10000,end//100%100
        if m<1 or m>12 or y<1990 or y>2027:continue
        current=y*10000+m*100+calendar.monthrange(y,m)[1]
        last=(y-1)*10000+m*100+calendar.monthrange(y-1,m)[1]
        def val(t,d,q):
            s=vals.get((a,t,d,q),())
            return next(iter(s)) if len(s)==1 else np.nan
        rec=dict(cik=int(r["cik"]),name=r["name"],acc=a,form=r["form"],fp=r["fp"],sic=r["sic"].zfill(4),
                 filed=int(r["filed"]),accepted=r["accepted"][:19],period=end,month_end=current,
                 available=max(int(r["filed"]),int(r["accepted"][:10].replace("-",""))),
                 url=source_url(int(r["cik"]),a),tags=" ".join(sorted(forms[a])))
        for cols,q in ((BAL,0),(FLOW,fq)):
            for key_, ts in cols.items():
                t=next((x for x in ts if np.isfinite(val(x,current,q))),"")
                rec[key_]=val(t,current,q)
                if key_ in ("rev","assets","op","ni","liab","gp"):
                    rec[key_+"_prev"]=val(t,last,q)
                if key_ in ("rev","ni"): rec[key_+"_tag"]=t
        out.append(rec)
    d=pd.DataFrame(out)
    assert d.acc.is_unique
    d.to_parquet(dest.with_suffix(".tmp"),index=False)
    (HERE/(key+".sha")).write_text(digest(path))
    dest.with_suffix(".tmp").replace(dest)
    print(key,len(out),len(ann),int(d.rev.notna().sum()),flush=True)

def combine(paths):
    df=pd.concat([pd.read_parquet(HERE/(p.stem+".parquet")) for p in paths],ignore_index=True)
    # Correct a previously verified scaling issue at the individual accession.
    corrections=pd.read_csv(SRC/"data/source-corrections.csv")
    for r in corrections.itertuples():
        col=dict(assets_open="assets_prev",assets_close="assets",operating_income="op")[r.field]
        m=df.acc==r.accession
        if m.any():
            assert df.loc[m,col].isin([r.api_value,r.statement_usd]).all()
            df.loc[m,col]=r.statement_usd
    assert df.acc.is_unique
    assert not (df.available < df.filed).any()
    df=df.sort_values(["available","acc"]).reset_index(drop=True)
    # Never retain a later filing revision for an earlier snapshot.
    df.to_parquet(HERE/"filings.parquet",index=False)
    pd.DataFrame([dict(name=p.name,sha256=(HERE/(p.stem+".sha")).read_text().strip()) for p in paths]).to_csv(HERE/"fs_manifest.csv",index=False)
    print(df.groupby("form").agg({"cik":"nunique","acc":"size","rev":"count","op":"count","assets":"count"}))
    old=pd.read_csv(SRC/"data/universe.csv.gz")
    d=old[old.ready].merge(df,on=["acc","cik"],validate="1:1",suffixes=("_old",""))
    print("Reconciled:",len(d),int(old.ready.sum()),"Revenue differences:",sum(d.rev_old!=d.rev),
          "Asset differences:",sum(d.assets_close!=d.assets),"Operating income differences:",sum(d.op!=d.operating_income))
    assert len(d)==old.ready.sum() and (d.rev_old==d.rev).all() and (d.assets_close==d.assets).all() and (d.op==d.operating_income).all()
    print("STATEMENTS_OK")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--workers",default=3,type=int)
    ap.add_argument("--partial",action="store_true")
    args=ap.parse_args()
    paths=sorted(SEC.glob("20??q?.zip"))
    with ProcessPoolExecutor(args.workers) as pool:
        list(pool.map(process,paths))
    if not args.partial:
        assert len(paths)==39, (len(paths),str(SEC))
        combine(paths)

