"""Cache year-local sparse and latent comparisons. No outcome or disclosure labels."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os, sys, argparse
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from sklearn.decomposition import TruncatedSVD
from snapshots import read, Sections, YEARS, SCOPES, HERE
from statements import digest
import pandas as pd

REPS=HERE/"repr"
def vec(sec):
    # Phrases and plain words use separate feature spaces.
    phrase=sec=="phrases"
    return TfidfVectorizer(stop_words="english",min_df=4 if phrase else 3,
                           max_df=.55,sublinear_tf=True,max_features=90000 if phrase else 44000,
                           ngram_range=(2,2) if phrase else (1,1),
                           token_pattern=r"(?u)\b[a-zA-Z]{3,}\b",dtype=np.float32)
def store(year,name,a):
    path=REPS/f"{year}_{name}.npy"
    assert np.isfinite(a).all()
    tmp=path.with_suffix(".tmp")
    with tmp.open("wb") as f: np.save(f,a.astype("f"))
    tmp.replace(path)

def load_kv():
    from gensim.models import KeyedVectors
    file=Path(os.environ.get("CBOW_PATH",str(Path(os.environ["ROOT"])/"runs/peer-diagnostics-55803/cbow2017.kv")))
    print("CBOW",digest(file))
    return KeyedVectors.load(str(file))
def text_repr(sec):
    firm=read()
    kv=load_kv() if sec=="business" else None
    with Sections(sec if sec!="phrases" else "business") as docs:
        for y,d in firm.groupby("year"):
            marker=REPS/f"{y}_{sec}.ready"
            if marker.is_file():continue
            corpus=[docs.read(a) for a in d.acc]
            tf=vec(sec)
            x=tf.fit_transform(corpus)
            del corpus
            sim=(x@x.T).toarray()
            store(y,sec,sim)
            print(y,sec,x.shape,x.nnz,int((sim.diagonal()>.95).sum()),flush=True)
            if sec=="business":
                # Reproducible, dated latent semantic analysis.
                model=TruncatedSVD(n_components=128,random_state=710,n_iter=5)
                z=normalize(model.fit_transform(x))
                store(y,"lsa",z@z.T)
                store(y,"lsa_vec",z)
                terms=tf.get_feature_names_out()
                w=np.zeros((len(terms),kv.vector_size),dtype="f")
                for i,t in enumerate(terms):
                    if t in kv:w[i]=kv.get_vector(t,norm=True)
                a=normalize(x@w)
                store(y,"cbow",a@a.T)
                store(y,"cbow_vec",a)
                # Sparse vectors and terms support exact query-time evidence.
                sparse.save_npz(REPS/f"{y}_lex.npz",x)
                np.savez_compressed(REPS/f"{y}_terms.npz",terms=terms.astype(str),idf=tf.idf_)
                np.save(REPS/f"{y}_acc.npy",d.acc.to_numpy(dtype=str))
            marker.write_text("ok\n")

def structure():
    firm=read()
    for y,d in firm.groupby("year"):
        tf=TfidfVectorizer(tokenizer=str.split,token_pattern=None,lowercase=False,binary=True,norm=None,
                           use_idf=False,dtype=np.float32)
        z=tf.fit_transform(d.tags)
        n=np.asarray(z.sum(axis=1)).ravel()
        both=(z@z.T).toarray()
        sim=both/np.maximum(n[:,None]+n[None,:]-both,1)
        store(y,"fsb",sim)
        print("Statement overlap",y,z.shape,flush=True)

if __name__=="__main__":
    REPS.mkdir(exist_ok=True)
    ap=argparse.ArgumentParser()
    ap.add_argument("--workers",type=int,default=3)
    ap.add_argument("--sections",nargs="+",default=list(SCOPES)+["phrases"])
    args=ap.parse_args()
    structure()
    with ProcessPoolExecutor(args.workers) as pool:list(pool.map(text_repr,args.sections))
    print("REPRESENTATIONS_OK")

