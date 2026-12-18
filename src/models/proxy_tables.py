"""Build inspectable reference lists, never input features for the ranker.

Names must fill a complete table cell, list item or line and resolve uniquely
after conservative normalization. No model output participates in labeling.
"""
from collections import defaultdict
from pathlib import Path
from functools import lru_cache
import argparse, csv, gzip, hashlib, json, os, re, unicodedata, time
import pandas as pd
from lxml import html, etree
from snapshots import HERE, read, YEARS

PROXY=Path(os.environ["PROXY"])
STATES=r"(?:A[LKSZR]|C[AOT]|DE|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|P[AR]|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|MD|NV|UNITED STATES|DELAWARE|CANADA|IRELAND|BERMUDA)"
LEGAL=r"(?:CORP(?:ORATION)?|INC(?:ORPORATED)?|LIMITED|LTD|COMPANY|CO|PLC|LLC|LP|LLP|(?:P L C|L P)|N V|AG|NV|S A|SA)"
BAD=set("industry industries group groups company companies peer peers median performance comparison average revenue target market international american technology technologies corp corporation compensation executive benchmark pay percentile total return financial capital systems services global summary base data earnings adjusted independent partners common energy holdings stock index growth equity research pharmaceuticals health public operating income net united management".upper().split())
def clean(s):
    return " ".join(s.replace("\u200b","").replace("\xad","").split())
def nom(s):
    s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().upper().strip()
    s=s.replace("&"," AND ").replace("+"," AND ").replace("'","").replace(".","")
    s=re.sub(r"\s*(?:/|\()"+STATES+r"(?:/|\))?\s*/?\s*$","",s)
    s=re.sub(r"[^A-Z0-9]+"," ",s).strip()
    s=re.sub("^THE ","",s)
    while True:
        t=re.sub(" "+LEGAL+"$","",s)
        if t==s:break
        s=t
    return s.replace(" ","")

def cell_name(s):
    s=re.sub(r"[\u2022\u00b7\u25aa\u25cf\u25e6\u2023\u2020\u2021*††®™]+","",s)
    s=re.sub(r"^\s*(?:\(\d{1,2}\)|\d{1,2}[.)])\s*","",s)
    s=re.sub(r"([a-zA-Z.])\s*\((?:\d{1,2}|[A-Z]{1,5}|(?:NYSE|NASDAQ)\s*:\s*[\w.]{1,8})\)\s*[,*.;]*$",r"\1",s)
    return clean(s).strip(" \t,.;:–—-")

def build_map(df,year):
    end=year*10000+331
    rows=df.loc[(df.available<=end)&(df.available>(year-3)*10000+331),["cik","name"]].drop_duplicates()
    owners=defaultdict(set)
    for cik,name in rows.itertuples(index=False):
        norm=nom(name)
        if len(norm)<3 or norm.isdigit():continue
        owners[norm].add(cik)
    return {n:next(iter(k)) for n,k in owners.items() if len(k)==1}

def derive_map(years):
    df=pd.read_parquet(HERE/"filings.parquet",columns=["cik","name","available"])
    return {y:build_map(df,y) for y in years}

def accepted_name(label,dictionary):
    label=cell_name(label)
    if not (3<=len(label)<=95):return None
    key=nom(label)
    if not key or key not in dictionary:return None
    explicit=bool(re.search(r"\b"+LEGAL+r"\b",label.upper().replace(".","")))
    if (key in BAD or len(key)<=3) and not explicit:return None
    return dict(peer=dictionary[key],label=label,explicit=explicit,key=key)

PEER=re.compile(r"\b(?:peers?|comparator(?:s)?|compar(?:ison|able) (?:group|companies)|benchmark(?:ing)? (?:companies|group))\b",re.I)
PAY=re.compile(r"\b(?:compensation|executive pay|base salar(?:y|ies)|pay levels?|competitive pay|pay practices|benchmarking pay|labor market|remuneration|talent|pay benchmarking)\b",re.I)
PERF=re.compile(r"\b(?:relative (?:tsr|total shareholder return)|(?:performance|tsr|shareholder return|stock performance|rtsr|tsr performance) (?:measurement |based )?(?:peer|compar|group)|(?:peer|group) (?:tsr|index)|compensation actually paid|pay (?:versus|vs\.?) performance|cumulative total return|tsr comparator)\b",re.I)
EXCLUDE=re.compile(r"\b(?:removed (?:from|companies)|companies removed|deleted companies|companies (?:we |that were )?excluded|no longer (?:included|in the)|peer group removals)\b",re.I)
POS=re.compile(r"(?:compensation|benchmarking|pay|executive|talent|labor market|salary|compensation benchmarking) (?:comparator |comparison )?(?:peer|group|comparator)|peer (?:group|companies).{0,65}(?:compensation|competitive pay|benchmarking|executive pay)",re.I)

def parse_tables(raw):
    # Keep cell and table boundaries in document order. A preceding context
    # is tied to the actual table position, even if the same issuer is named twice.
    tree=html.fromstring(raw,parser=html.HTMLParser(recover=True,remove_comments=True,huge_tree=False))
    for el in tree.xpath("//style|//script|//noscript|//head"):
        el.drop_tree()
    tables=[]
    buf=[];stack=[];nchar=0
    # Build text and table positions once. Split visible headings and cell lines.
    for action,el in etree.iterwalk(tree,events=("start","end")):
        if not isinstance(el.tag,str):continue
        if action=="start" and el.tag=="table":
            stack.append((el,len(buf)))
        value=el.text if action=="start" else el.tail
        if action=="end" and el.tag=="table":
            element,left=stack.pop()
            tables.append((left,len(buf),element))
        if value:
            value=clean(value)
            if value:buf.append(value)
    result=[]
    for order,(left,end,table) in enumerate(sorted(tables,key=lambda t:t[0])):
        if end-left<3 or end-left>1800:continue
        nearby=" ".join(buf[max(0,left-300):left])[-2400:]
        heading=" ".join(buf[left:min(end,left+18)])[:220]
        if not PEER.search(nearby[-1450:]+" "+heading): continue
        if not PAY.search(nearby+" "+heading):continue
        if len(" ".join(buf[left:end]))>8400:continue
        fields=[]
        for cell in table.xpath(".//td|.//th"):
            parts=[clean(x) for x in cell.itertext() if x.strip()]
            text=clean(" ".join(parts))
            if not text:continue
            if len(text)<106:fields.append(text)
            if any(x in text for x in "•▪●◦‣·"):
                fields.extend(x.strip() for x in re.split(r"[•▪●◦‣·]+",text) if 3<=len(x.strip())<105)
            # Preserve line and paragraph blocks for vertical lists.
            if len(parts)>1:
                for line in cell.xpath(".//li|.//p|.//div[not(.//div)]"):
                    piece=clean(" ".join(line.itertext()))
                    if 3<=len(piece)<=105 and piece!=text:fields.append(piece)
        result.append(dict(order=order,context=nearby,heading=heading,fields=list(dict.fromkeys(fields)),flat=" | ".join(buf[left:end])))
    return result

def choose_record(tables,cik,dic,pool,y):
    candidates=[]
    for t in tables:
        matches={}
        for s in t["fields"]:
            hit=accepted_name(s,dic)
            if hit and hit["peer"]!=cik and hit["peer"] not in matches:
                hit["reachable"]=hit["peer"] in pool
                matches[hit["peer"]]=hit
        if len(matches)<3:continue
        ctx=t["context"]; head=t["heading"]
        msg=ctx[-850:]+" "+head
        near=ctx[-360:]+" "+head
        strong=bool(POS.search(msg))
        anchor=bool(PEER.search(msg))
        # A group selected for a return hurdle is not necessarily a market-pay
        # benchmark. Drop ambiguous examples even when they occur inside CD&A.
        perf=bool(PERF.search(near) or re.search(
            r"\b(?:r[- ]?tsr|tsr|(?:relative|cumulative) (?:total )?(?:shareholder|stockholder) returns?|relative performance (?:measure|comparison|purposes)|performance (?:restricted stock|stock unit|share unit)|stock price performance)\b",
            ctx[-310:]+" "+head[:160],re.I))
        drop=bool(EXCLUDE.search(ctx[-155:]+" "+head[:110]))
        hits=sum(h["reachable"] for h in matches.values())
        haspay=bool(PAY.search(ctx[-1400:]+" "+head))
        valid=anchor and haspay and not perf and not drop and 4<=len(matches)<=50
        score=min(len(matches),28)+4*int(strong)+2*int(bool(PEER.search(near)))+2*int(str(y-1) in msg)
        candidates.append(dict(order=t["order"],valid=valid,score=score,strong=strong,reachable=hits,
                               matched=len(matches),cause=[anchor,haspay,perf,drop],hits=list(matches.values()),
                               context=ctx[-1600:],table=t["flat"]))
    accepted=[t for t in candidates if t["valid"]]
    chosen=sorted(accepted,key=lambda t:(-t["score"],t["order"]))[0] if accepted else None
    return chosen,len(accepted),len(candidates)

def extract(years,force=False,limit=None):
    f=read(); dic=derive_map(years)
    q=pd.read_csv(HERE/"proxies.csv")
    total=0
    for y in years:
        dest=HERE/"lists"/str(y)
        dest.mkdir(exist_ok=True,parents=True)
        pool=set(f.loc[f.year==y,"cik"])
        sample=q[q.year==y]
        out=[]
        for r in sample.itertuples():
            src=PROXY/str(y)/(r.accession+".html.gz")
            dst=dest/(r.accession+".json")
            if not src.with_suffix(".json").exists():continue
            if dst.exists() and not force:
                data=json.loads(dst.read_text())
            else:
                meta=json.loads(src.with_suffix(".json").read_text())
                raw=gzip.open(src).read()
                assert hashlib.sha256(raw).hexdigest()==meta["sha256"]
                tables=parse_tables(raw)
                t,n,nraw=choose_record(tables,r.cik,dic[y],pool,y)
                data=dict(year=y,cik=int(r.cik),issuer=r.issuer,disclosed=r.disclosed,accession=r.accession,**meta,
                          query=r.cik in pool,selected=t,n_valid=n,n_candidates=nraw)
                tmp=dst.with_suffix(".part")
                tmp.write_text(json.dumps(data,ensure_ascii=False));tmp.replace(dst)
                total+=1
            t=data["selected"]
            out.append((data["cik"],int(t is not None),int(bool(t) and t["reachable"]>=4 and data["query"]),t["reachable"] if t else 0))
            if limit and total>=limit:break
        print(y,len(out),[sum(a) for a in list(zip(*out))[1:]],"parsed",total,flush=True)
        if limit and total>=limit:return
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--years",nargs="+",type=int,default=YEARS)
    ap.add_argument("--force",action="store_true")
    ap.add_argument("--limit",type=int)
    a=ap.parse_args()
    extract(a.years,a.force,a.limit)

