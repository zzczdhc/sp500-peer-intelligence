"""Source-anchored, equally spaced word windows for a transparent dense baseline."""
import gzip, hashlib, json, os, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from snapshots import Sections, read, YEARS, SCOPES, HERE
import numpy as np

BUDGET={"business":10,"risk":5,"mda":5}
WIDTH=165

def windows(doc,count):
    # Deterministic character positions in the original section. Normalize
    # whitespace for encoding only, retaining word offsets to reconstruct evidence.
    words=doc.split()
    if len(words)<70:return []
    length=min(WIDTH,len(words))
    n=min(count,max(1,len(words)//length))
    starts=np.linspace(0,len(words)-length,n).astype(int)
    return [[int(i),int(i+length)," ".join(words[i:i+length])] for i in starts]
def prepare(sec):
    f=read()
    folder=HERE/"windows"
    folder.mkdir(exist_ok=True)
    with Sections(sec) as docs:
        for y,d in f.groupby("year"):
            out=folder/f"{sec}_{y}.jsonl.gz"
            cnt=0
            if out.exists():continue
            tmp=out.with_suffix(".tmp")
            with gzip.open(tmp,"wt",compresslevel=2) as w:
                for r in d.itertuples():
                    doc=docs.read(r.acc)
                    expected=getattr(r,sec+"_hash")
                    assert not doc or hashlib.sha256(doc.encode()).hexdigest()==expected
                    win=windows(doc,BUDGET[sec])
                    cnt+=len(win)
                    w.write(json.dumps([r.acc,win],ensure_ascii=False)+"\n")
            tmp.replace(out)
            print(y,sec,cnt,flush=True)
if __name__=="__main__":
    with ProcessPoolExecutor(3) as pool: list(pool.map(prepare,SCOPES))
    print("WINDOWS_OK")

