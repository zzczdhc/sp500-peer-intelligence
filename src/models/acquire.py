"""Cache official SEC originals. Single connection, no blind retries or identity rotation."""
import argparse, csv, gzip, hashlib, io, json, os, random, re, time, zipfile
from pathlib import Path
import requests
import pandas as pd

A = Path(os.environ["SEC"])
P = Path(os.environ["PROXY"])
S = Path(os.environ["SRC"])
session = requests.Session()
session.headers.update({"User-Agent": os.environ["SEC_AGENT"], "Accept-Encoding":"gzip, deflate"})
last = 0.
def get(url, spacing=.72):
    global last
    time.sleep(max(0, last + spacing-time.monotonic()))
    last = time.monotonic()
    r = session.get(url, timeout=(15, 85), stream=True)
    if r.status_code in (403,429,401):
        r.close()
        raise SystemExit(f"Stopped on status {r.status_code}. Review fair access guidance.")
    r.raise_for_status()
    return r

def cache_zip(url, dest):
    if not dest.exists():
        tmp = dest.with_suffix(".part")
        with get(url, 2) as r, tmp.open("wb") as w:
            for c in r.iter_content(1024*1024):
                w.write(c)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:
                raise ValueError(f"corrupt archive {dest}")
        tmp.replace(dest)
    return dest

def financials():
    for y in range(2017,2027):
        for q in range(1,5):
            if y==2026 and q>3: break
            name = f"{y}q{q}.zip"
            if (S/name).is_file() and not (A/name).exists():
                (A/name).symlink_to((S/name).resolve())
            dest = cache_zip("https://www.sec.gov/files/dera/data/financial-statement-data-sets/"+name, A/name)
            print("financials", dest.name, dest.stat().st_size)

def frame():
    # Define the query universe before examining any proxy lists. The candidate
    # universe also includes non-December and off-cycle annual reports.
    f = pd.read_csv(S/"data/universe.csv.gz")
    elig = f[f.ready & f.year.between(2018,2026)]
    rows=[]
    for y,g in elig.groupby("year"):
        names = set(g.cik)
        path=P/f"master-{y}Q2.zip"
        if y==2025 and Path("sample-master.zip").exists() and not path.exists():
            path.write_bytes(Path("sample-master.zip").read_bytes())
        d=cache_zip(f"https://www.sec.gov/Archives/edgar/full-index/{y}/QTR2/master.zip",path)
        with zipfile.ZipFile(d) as z:
            for line in z.open("master.idx"):
                if b"|DEF 14A|" not in line: continue
                id_, name, form, date, path = line.decode("latin-1").strip().split("|")
                cik = int(id_)
                if cik not in names: continue
                assert re.fullmatch(r"edgar/data/\d+/\d{10}-\d{2}-\d{6}\.txt",path)
                rows.append(dict(year=y,cik=cik,issuer=name,disclosed=date,accession=Path(path).stem,source=path))
    q=pd.DataFrame(rows).sort_values(["year","cik","disclosed","accession"]).drop_duplicates(["year","cik"])
    assert q.accession.is_unique
    q.to_csv("facts/proxies.csv",index=False)
    print("Eligible Q2 DEF 14A originals",len(q),q.groupby("year").size().to_dict())
    return q

def retrieve(row):
    # Only the first document is read. No images or secondary exhibits are needed.
    folder=P/str(row.year)
    folder.mkdir(exist_ok=True)
    dest=folder/(row.accession+".html.gz")
    if dest.exists() and dest.with_suffix(".json").exists(): return "cached"
    data=bytearray()
    u="https://www.sec.gov/Archives/"+row.source
    with get(u) as r:
        for c in r.iter_content(65536):
            data.extend(c)
            if b"</DOCUMENT>" in data[-len(c)-16:]: break
            if len(data)>30_000_000: return "oversize"
    first=bytes(data).split(b"</DOCUMENT>",1)[0]
    if b"<TYPE>DEF 14A" not in first[:30000] or b"</TEXT>" not in first: return "structure"
    m=re.search(br"<FILENAME>([^\r\n<]+)",first[:30000])
    if not m: return "filename"
    name=m.group(1).decode().strip()
    if not re.fullmatch(r"[-.a-zA-Z0-9_]+",name): return "invalid"
    html=first.partition(b"<TEXT>")[2].rsplit(b"</TEXT>",1)[0].strip()
    if not html: return "empty"
    url=f"https://www.sec.gov/Archives/edgar/data/{row.cik}/{row.accession.replace('-','')}/{name}"
    rec={"url":url,"sha256":hashlib.sha256(html).hexdigest(),"bytes":len(html),"source_url":u}
    tmp=dest.with_suffix(".part")
    with gzip.open(tmp,"wb",compresslevel=3) as w: w.write(html)
    tmp.replace(dest)
    dest.with_suffix(".json").write_text(json.dumps(rec))
    return "ok"

def proxies(years,limit):
    q=frame() if not Path("facts/proxies.csv").exists() else pd.read_csv("facts/proxies.csv")
    rng=random.Random(607)
    total=0
    with open("logs/proxy_status.csv","a",buffering=1) as w:
        writer=csv.writer(w)
        for y in years:
            sub=list(q[q.year==y].itertuples())
            rng.shuffle(sub)
            counts={}
            consecutive=0
            for i,row in enumerate(sub):
                try:
                    state=retrieve(row)
                except (requests.RequestException,OSError) as e:
                    state=type(e).__name__
                    print(y,i,state,str(e)[:120])
                    time.sleep(5)
                if state!="cached":
                    writer.writerow([row.year,row.cik,row.accession,state])
                    total+=1
                counts[state]=counts.get(state,0)+1
                consecutive=0 if state in ("ok","cached") else consecutive+1
                if consecutive>=8: raise SystemExit("Paused for repeated failures")
                if i%50==0 or i+1==len(sub): print(time.strftime("%T"),y,i+1,len(sub),counts)
                if limit and total>=limit: return
    print("PROXIES_DONE")
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=["proxies","financials","frame"])
    ap.add_argument("--years",type=int,nargs="+",default=[2022,2021,2023,2020,2019,2018,2024,2025,2026])
    ap.add_argument("--limit",type=int)
    args=ap.parse_args()
    if args.mode=="financials": financials()
    elif args.mode=="frame": frame()
    else: proxies(args.years,args.limit)

