"""Derive query features from dated disclosures without consulting target portfolios."""
import argparse,os,time,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.preprocessing import normalize
from sklearn.feature_extraction.text import CountVectorizer
from threadpoolctl import threadpool_limits
from snapshots import read,Sections,HERE
from represent import vec
from theme_lists import topics
from encoder_download import checksum,DIR
from scope_rank import extra
BASE=Path("themes")
OUT=BASE/"features"
INSTRUCTION="Represent this sentence for searching relevant passages: "
SMALL=Path(os.environ.get("BGE_PATH",Path(os.environ["ROOT"])/"models/bge-small-5c38ec7c"))

def queries(t,where=None):
    import torch
    import torch.nn.functional as F
    from transformers import AutoModel,AutoTokenizer
    torch.set_num_threads(3)
    phrases=t.description.tolist()
    result={"keys":t.topic.to_numpy(dtype=str)}
    for model,root in [("base",DIR/"bge"),("small",SMALL)]:
        expected=json.loads((root/"manifest.json").read_text())["files"]["model.safetensors"] if model=="base" else "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad"
        assert checksum(root/"model.safetensors")==expected
        tokenizer=AutoTokenizer.from_pretrained(str(root),local_files_only=True,use_fast=True)
        encoder=AutoModel.from_pretrained(str(root),local_files_only=True,use_safetensors=True).eval()
        items=phrases+[INSTRUCTION+a for a in phrases]+[INSTRUCTION+a for a in t.title]
        b=tokenizer(items,padding=True,max_length=256,truncation=True,return_tensors="pt")
        with torch.inference_mode():
            z=F.normalize(encoder(**b).last_hidden_state[:,0],dim=-1).numpy()
        result[model]=z.reshape((3,len(t),-1))
        del encoder,tokenizer
    if where:np.savez(where,**result)
    return result

def bm25(tf,n_lens,q):
    # Okapi BM25, no parameter fitting on future language.
    n=tf.shape[0]
    df=tf.getnnz(axis=0)
    idf=np.log(1+(n-df+.5)/(df+.5))
    mat=tf.tocoo().astype(np.float32)
    k,b=1.2,.75
    value=mat.data*(k+1)/(mat.data+k*(1-b+b*n_lens[mat.row]/n_lens.mean()))
    out=sparse.csr_matrix((value*idf[mat.col],(mat.row,mat.col)),shape=tf.shape)
    return (q.sign()@out.T).toarray().astype("f")
def business_words(y,d,t,custom=False):
    path=OUT/f"bm25_{y}.npz"
    x=sparse.load_npz(HERE/"repr"/f"{y}_lex.npz")
    w=np.load(HERE/"repr"/f"{y}_terms.npz")
    vocab=dict(zip(w["terms"],range(len(w["terms"]))))
    if not path.exists():
        bow=CountVectorizer(vocabulary=vocab,analyzer=vec("business").build_analyzer(),dtype=np.int32)
        with Sections("business") as sec:
            counts=bow.transform(sec.read(key) for key in d.acc)
        sparse.save_npz(path,counts)
    else:counts=sparse.load_npz(path)
    bow=CountVectorizer(vocabulary=vocab,analyzer=vec("business").build_analyzer(),dtype=np.int32)
    b=bow.transform(t.description.tolist()+t.title.tolist())
    q=b.astype("f")
    q.data=1+np.log(q.data)
    q=normalize(q.multiply(w["idf"]))
    results=(q@x.T).toarray().astype("f")
    bm=bm25(counts,np.asarray(counts.sum(axis=1)).ravel(),b)
    return dict(words=results[:len(t)],title_words=results[len(t):],bm25=bm[:len(t)],title_bm25=bm[len(t):])
def fraction(z):
    from scipy.stats import rankdata
    return np.asarray((rankdata(z,axis=1,method="average")-.5)/z.shape[1],dtype="f")
def pooled(vectors,offsets,q,top3=True):
    # All companies have a defined output, including empty risk disclosures.
    out={}
    scores=q@vectors.astype("f").T
    result=np.zeros((len(q),len(offsets)-1),dtype="f")
    indices=np.full(result.shape,-1,dtype=int)
    alt=result.copy();gaps=result.copy()
    for k,(l,r) in enumerate(zip(offsets,offsets[1:])):
        if r<=l:continue
        s=scores[:,l:r]
        loc=s.argmax(axis=1)
        indices[:,k]=l+loc
        result[:,k]=s[np.arange(len(q)),loc]
        if top3:
            v=np.partition(s,-min(3,r-l),axis=1)[:,-3:]
            alt[:,k]=v.mean(axis=1)
            gaps[:,k]=result[:,k]-s.mean(axis=1)
    return result,indices,alt,gaps
def query_features(y,t,q,d):
    keys=t.topic.to_numpy(dtype=str)
    assert np.array_equal(keys,q["keys"])
    tab=business_words(y,d,t)
    loc={}
    with np.load(BASE/f"dense/passage_{y}.npz") as z:
        assert np.array_equal(z["acc"],d.acc)
        vectors=z["vector"]
        ends=z["offsets"];centroid=z["pooled"]
        n=len(t)
        norm=normalize(vectors.astype("f"))
        s,ix,alt,gaps=pooled(norm,ends,q["base"].reshape(3*n,-1))
        assert ix.min()>=0
        tab.update(q_plain=s[:n],q_sem=s[n:2*n],short_sem=s[2*n:],q_top3=alt[n:2*n],
                   q_contrast=gaps[n:2*n],q_full=q["base"][1]@centroid.T)
        loc["plain"]=ix[:n];loc["attended"]=ix[n:2*n]
        loc["q_char"]=z["chars"][ix[n:2*n]]
        del norm,vectors
    for sec in ["business","risk","mda"]:
        with np.load(HERE/f"dense/{sec}_{y}.npz") as z:
            assert np.array_equal(z["acc"],d.acc)
            s,ix,alt,g=pooled(z["windows"],z["offsets"],q["small"][1])
            tab[sec+"_peak"]=s;tab[sec+"_top"]=alt
            tab[sec+"_doc"]=q["small"][1]@z["vector"].T
            loc[sec]=ix
    n=len(d)
    f={k:v for k,v in tab.items()}
    for k,m in tab.items():
        f["pct_"+k]=fraction(m)
        den=np.maximum(m.std(axis=1,keepdims=True),1e-7)
        f["z_"+k]=np.clip((m-m.mean(axis=1,keepdims=True))/den,-5,12)
    # Broad document coverage and multiple domain evidence instead of count alone.
    f["coverage"]=.36*f["pct_q_top3"]+.20*f["pct_words"]+.18*f["pct_bm25"]+.11*f["pct_risk_top"]+.09*f["pct_mda_top"]+.06*f["pct_title_bm25"]
    f["search"]=.43*f["pct_q_sem"]+.23*f["pct_q_top3"]+.15*f["pct_bm25"]+.10*f["pct_words"]+.09*f["pct_short_sem"]
    a=extra(d)
    for k,v in dict(sales=d.log_sales.to_numpy(),assets=d.log_assets.to_numpy(),public=a[:,0],
            staff=a[:,1],length=np.log1p(d.business_words.to_numpy()),
            tags=np.log1p(d.tag_count.to_numpy()),staff_ratio=a[:,1]-d.log_sales.to_numpy()).items():
        f["level_"+k]=np.broadcast_to(v.astype("f"),(len(t),n))
    f["capacity"]=fraction(np.where(np.isfinite(f["level_public"]),f["level_public"],f["level_assets"]))
    f["size_search"]=.88*f["search"]+.12*f["capacity"]
    return {k:np.asarray(v,dtype="f") for k,v in f.items()},loc
def run(y):
    t=topics()
    with np.load(OUT/"queries.npz") as q:
        f,loc=query_features(y,t,q,read(y))
    np.savez_compressed(OUT/f"queries_{y}.npz",**f)
    np.savez_compressed(OUT/f"loc_{y}.npz",**loc)
    print("THEME_FEATURES",y,len(t),len(f),f["coverage"].shape,flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("step",choices=["encode","terms","features"])
    a.add_argument("--years",type=int,nargs="+",default=[2024,2025,2026])
    p=a.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=3):
        if p.step=="encode":
            queries(topics(),OUT/"queries.npz");print("TOPIC_QUERIES_OK")
        elif p.step=="terms":
            for y in p.years:
                table=business_words(y,read(y),topics())
                print(y,table["words"].shape,int((table["words"].max(1)>0).sum()),flush=True)
        else:
            for y in p.years:run(y)

