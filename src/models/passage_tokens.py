"""Sentence and subword spans with original character offsets in the preparsed Business text."""
import argparse,os,json,re,hashlib,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from tokenizers import Tokenizer
from snapshots import Sections, read
from encoder_download import DIR,checksum
TOK=Path("themes/boundaries")
SPLIT=re.compile(r'''(?<=[.!?])(?:["”’')\]]*)\s+(?=[A-Z0-9"'“(])|\n\s*\n+''')
ABBR=re.compile(r"(?:\b(?:co|corp|inc|ltd|mr|mrs|ms|dr|vs|no|approx|st|jr|sr|fig|etc|ex|e\.g|i\.e)|(?:\b[A-Za-z]\.)+[A-Za-z]|\b[A-Z])\.$",re.I)
def units(text,offsets):
    """Greedy fallback for tables and legal clauses longer than a BERT context."""
    n=len(offsets);starts=offsets[:,0]
    cuts=[]
    for m in SPLIT.finditer(text):
        if "\n" not in m.group() and ABBR.search(text[max(m.start()-14,0):m.start()]):continue
        cuts.append(m.end())
    bounds=np.unique(np.r_[0,np.searchsorted(starts,cuts),n]).astype(int)
    ends=[];prev=0
    for edge in bounds[1:]:
        if edge-prev<8 and edge!=n:continue
        while edge-prev>508:
            # Prefer clause breaks after the halfway point.
            window=text[starts[prev+275]:starts[prev+506]]
            j=max(window.rfind("; "),window.rfind(", "),window.rfind(": "))
            sub=np.searchsorted(starts,starts[prev+275]+j+1) if j>0 else prev+505
            ends.append(sub);prev=sub
        ends.append(edge);prev=edge
    return np.array([0]+ends,dtype="i")
def triples(b):
    left=b[np.maximum(0,np.arange(len(b)-1)-1)]
    high=b[np.minimum(len(b)-1,np.arange(len(b)-1)+2)]
    a=b[:-1];h=b[1:]
    spare=510-(h-a)
    before=np.minimum(a-left,spare//2)
    after=np.minimum(high-h,spare-before)
    before=np.minimum(a-left,spare-after)
    l=a-before;r=h+after
    assert (l>=0).all() and (r<=b[-1]).all() and ((r-l)<=510).all() and ((r-l)>0).all()
    return l,r
def produce(y):
    start=time.time()
    src=DIR/"bge"/"tokenizer.json"
    assert checksum(src)==json.loads((src.parent/"manifest.json").read_text())["files"][src.name]
    tokenizer=Tokenizer.from_file(str(src))
    tokenizer.no_truncation();tokenizer.no_padding()
    assert tokenizer.token_to_id("[CLS]")==101 and tokenizer.token_to_id("[SEP]")==102
    d=read(y)
    tokens=[];offset=[];mini=[];bases=[0];nwin=[0]
    with Sections("business") as archive:
        for index,r in enumerate(d.itertuples()):
            text=archive.read(r.acc)
            assert hashlib.sha256(text.encode()).hexdigest()==r.business_hash
            z=tokenizer.encode(text,add_special_tokens=False)
            ids=np.asarray(z.ids,dtype=np.int32);o=np.asarray(z.offsets,dtype=np.int32)
            assert len(ids)>0 and (o[:,1]<=len(text)).all()
            b=units(text,o)
            before,after=triples(b)
            t=np.column_stack([b[:-1],b[1:],before,after]).astype("i")+bases[-1]
            tokens.append(ids);offset.append(o);mini.append(t)
            bases.append(bases[-1]+len(ids));nwin.append(nwin[-1]+len(t))
            if index%600==0:print(y,index,bases[-1],nwin[-1],round(time.time()-start,1),flush=True)
    path=TOK/f"{y}.npz"
    with path.with_suffix(".part").open("wb") as fp:
        np.savez(fp,ids=np.concatenate(tokens),chars=np.concatenate(offset),segs=np.concatenate(mini),
             docs=np.asarray(bases,dtype="i"),start=np.asarray(nwin,dtype="i"),acc=d.acc.to_numpy(dtype=str))
    path.with_suffix(".part").replace(path)
    print("TOKENIZED",y,len(d),bases[-1],nwin[-1],round(time.time()-start,1),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,nargs="+",default=[2024,2025,2026])
    a=p.parse_args()
    os.environ["TOKENIZERS_PARALLELISM"]="false"
    TOK.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:list(pool.map(produce,a.years))

