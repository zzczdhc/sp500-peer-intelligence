"""Train a conditional company-set model. The test lists are absent from fitting."""
from pathlib import Path
from collections import defaultdict
import hashlib,os,json,time,sys,math,gc
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits
from statements import digest
from snapshots import read
from similarity import Universe
import towers
import torch

R=Path("results/set_expansion")
TMP=Path("set_work")
CHOICE=R/"validation_choice.json"
FINAL=R/"selected.json"
SRC=Path("pay/dev/proxy_links.parquet")
FEATURES=towers.SIGNALS
TYPES=["observed","masked","both"]
NAMES=["mean_neural"]+[f"{f}_{s}" for f in TYPES for s in ("only","blend")]
BASE_INPUTS=["set_expansion.md","set_fit.py","towers.py","scope_rank.py","similarity.py",
    "pay/dev/proxy_links.parquet","pay/dev/proxy_audit.parquet","pay/lock.json",
    "facts/snapshots.parquet","facts/scale.parquet","models/dev/tower.json","models/dev/tower.pt"]
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def paths(names):return {str(v):digest(Path(v)) for v in names}
def load(lock):
    d=json.loads(Path(lock).read_text())
    for p,v in d["files"].items():assert digest(Path(p))==v,p
    return d
def prepare():
    if not os.environ.get("SLURM_JOB_ID") or not __debug__:raise RuntimeError("Slurm and assertions required")
    R.mkdir(exist_ok=True,parents=True)
    TMP.mkdir(exist_ok=True,parents=True)
    torch.set_num_threads(3)

def kernels(y):
    a=Universe(y,True,False)
    assert np.all(np.diff(a.cik)>0) and (a.d.available<=y*10000+331).all()
    arr=np.empty((a.n,a.n,len(FEATURES)),dtype="f")
    for j in range(0,a.n,128):
        ix=np.arange(j,min(a.n,j+128))
        x,arr[ix]=towers.data(a,ix)
    assert np.isfinite(arr).all()
    return a,x,arr

@torch.no_grad()
def neural(y,x,k):
    w,net=towers.load_model("models/dev" if y==2023 else "models/pay")
    m=k@w
    for n in range(0,len(k),128):
        ix=np.arange(n,min(n+128,len(k)))
        m[ix]+=net(torch.from_numpy(x),torch.from_numpy(ix)).numpy()
    assert np.isfinite(m).all() and abs(m).max()<120
    return m

def natural(y):
    links=pd.read_parquet(SRC,filters=[("year","<=",y)])
    assert links.year.max()<=y and y<=2023
    prev=links[links.year.lt(y)]
    assert prev.disclosed.lt(f"{y}-03-31").all()
    now=links[links.year.eq(y)&links.evaluable&links.available]
    assert now.disclosed.gt(f"{y}-03-31").all()
    pool=set(read(y).cik)
    groups={c:set(z.peer)&pool for c,z in prev.groupby("cik")}
    truth={c:set(z.peer) for c,z in now.groupby("cik")}
    assert all(g<=pool and len(g)>=4 and c not in g for c,g in truth.items())
    return groups,truth

def examples(y):
    previous,truth=natural(y)
    d=read(y)
    output=[]
    for c,g in sorted(truth.items()):
        names=sorted(g,key=lambda j:h(f"Azalea instruction v1/{y}/{c}/{j}"))
        b=max(3,min(len(g)-1,3*len(g)//5))
        context=set(names[:b])
        output.append(("masked",c,context,g-context))
        old=previous.get(c,set())
        if len(old)>=4 and g-old:output.append(("observed",c,old,g-old))
    return output

def features(y):
    # Never ingest a test disclosure here.
    assert y<=2023 and not CHOICE.exists()
    examples_y=examples(y)
    a,x,k=kernels(y)
    dim=2*len(FEATURES)
    X=np.empty((len(examples_y),len(x),dim),dtype="f")
    Y=np.zeros((len(X),len(x)),np.float32)
    E=np.zeros_like(Y,dtype=bool);kind=[];checks=[]
    for m,(typ,c,p,g) in enumerate(examples_y):
        assert p and g and not p&g and c not in p|g
        i=a.lookup[c]
        j=[a.lookup[v] for v in sorted(p)]
        t=[a.lookup[v] for v in sorted(g)]
        X[m,:,:22]=k[i]
        X[m,:,22:]=k[j].mean(0,dtype=np.float64)
        E[m,[i]+j]=True
        Y[m,t]=1./len(t);kind.append(typ)
        checks.append(dict(year=y,cik=c,case=typ,context=" ".join(map(str,sorted(p))),
                           target=" ".join(map(str,sorted(g))),size=len(p),hidden=len(g)))
    assert np.array_equal(E&Y.astype(bool),np.zeros_like(E))
    np.testing.assert_allclose(Y.sum(1),1,atol=1e-6)
    np.savez(TMP/f"sets_{y}.npz",X=X,Y=Y,E=E,kind=np.array(kind))
    pd.DataFrame(checks).to_csv(R/f"train_{y}.csv",index=False)
    print("TRAIN_SETS",y,X.shape,len(truth:=set(c for typ,c,p,g in examples_y if typ=="masked")),len(X)-len(truth),flush=True)

def blocks(last):
    result=[]
    for year in range(2018,last+1):
        with np.load(TMP/f"sets_{year}.npz",allow_pickle=False) as s:
            result.append([s[name] for name in ["X","Y","E","kind"]])
    return result

def fit(frames,source):
    subset=[(x[b],y[b],e[b],j[b]) for x,y,e,j in frames
        for b in [np.ones(len(j),bool) if source=="both" else j==source] if np.any(b)]
    nm=sum(int((v[3]=="masked").sum()) for v in subset)
    no=sum(int((v[3]=="observed").sum()) for v in subset)
    pieces=[]
    for x,y,e,j in subset:
        weight=np.where(j=="masked",1/max(1,nm),1/max(1,no)).astype("f")
        weight/=2 if source=="both" else 1
        pieces.append((x.reshape(-1,44),y,e,weight[:,None]))
    assert abs(sum(t[3].sum() for t in pieces)-1)<1e-5
    def obj(w):
        value=0.;grad=np.zeros(44)
        for x,y,e,weights in pieces:
            z=(x@w.astype("f")).reshape(y.shape)
            z[e]=-1e6
            z-=logsumexp(z,axis=1,keepdims=True)
            value-=np.sum(weights*y*z,dtype=np.float64)
            grad+=x.T@((np.exp(z)-y)*weights).ravel()
        penalty=.0008
        return value+.5*penalty*w.dot(w),grad+penalty*w
    print("FITTING",source,nm,no,flush=True)
    with threadpool_limits(limits=3):
        ans=minimize(obj,np.ones(44)*.5,method="L-BFGS-B",bounds=[(0,12)]*44,jac=True,
                     options={"ftol":1e-8,"gtol":1e-5,"maxiter":110})
    assert np.isfinite(ans.x).all() and ans.nit>=1
    print("SET_MODEL",source,ans.nit,ans.message,ans.fun,flush=True)
    return dict(method=source,masked=nm,observed=no,objective=float(ans.fun),steps=int(ans.nit),
                converged=bool(ans.success),stop=str(ans.message),weights=list(ans.x))

def encode(matrix):
    # Row constants do not alter a query's ranking.
    m=matrix.astype("d")
    m-=m.mean(1,keepdims=True)
    assert abs(m).max()<127
    return np.rint(m*256).astype("<i2")
def ready(A,B):
    a,b=encode(A),encode(B)
    return a,b
def matrices(rules,k,net,weights):
    if rules=="mean_neural":return .75*net,.25*net
    w=np.array(weights["weights"],"f")
    first=k@w[:22];second=k@w[22:]
    if rules.endswith("_only"):return first,second
    assert rules.endswith("_blend")
    return .5*net+.5*first,.5*second
def ranked(q,i,old,k=20,ban=None):
    idx=np.asarray(sorted(old),int);avoid=idx if ban is None else sorted(ban)
    assert len(idx)
    # All operating scores fit within a signed 32-bit integer.
    a,b=q
    if a.dtype.kind=="i":score=a[i].astype(np.int64)*len(idx)+b[idx].sum(axis=0,dtype=np.int64)
    else:score=a[i].astype("d")*len(idx)+b[idx].sum(axis=0,dtype=np.float64)
    order=np.argsort(-score,kind="stable")
    mask=np.ones(len(score),bool);mask[i]=False;mask[avoid]=False
    return order[mask[order]][:k]

def select():
    assert not CHOICE.exists()
    f=blocks(2022)
    specs={typ:fit(f,typ) for typ in TYPES}
    del f;gc.collect()
    old,truth=natural(2023)
    a,x,k=kernels(2023);n=neural(2023,x,k)
    rows=[];candidates={}
    for method in NAMES:
        params=specs.get(method.split("_")[0])
        base=matrices(method,k,n,params)
        table=ready(*base);out=[]
        for c,g in truth.items():
            p=old.get(c,set())
            if len(p)<4 or not g-p:continue
            context={a.lookup[j] for j in p}
            order=ranked(table,a.lookup[c],context)
            full=ranked(base,a.lookup[c],context)
            assert not set(a.cik[order])&p
            target=g-p;hits=len(set(a.cik[order[:10]])&target)
            out.append(dict(method=method,cik=c,matches=hits,fresh=len(target),recall=hits/len(target),
                    agreement=len(set(order[:10])&set(full[:10]))/10))
        candidates[method]=np.mean([z["recall"] for z in out])
        rows+=out
    selected=min(candidates,key=lambda z:(-candidates[z],z))
    inputs=BASE_INPUTS+[R/f"train_{y}.csv" for y in range(2018,2024)]
    pd.DataFrame(rows).to_csv(R/"development.csv",index=False)
    info=dict(scores=candidates,methods=specs,selected=selected,features=FEATURES,development=len(out),
            files=paths(inputs+[R/"development.csv"]),utc=time.strftime("%FT%TZ",time.gmtime()))
    CHOICE.write_text(json.dumps(info,indent=2)+"\n")
    print("CONTEXT_CHOICE",selected,candidates,len(out),flush=True)
def refit():
    v=load(CHOICE);method=v["selected"]
    assert not FINAL.exists()
    source=method.split("_")[0]
    w=fit(blocks(2023),source) if source!="mean" else None
    seal=dict(method=method,fit=w,utc=time.strftime("%FT%TZ",time.gmtime()),
        files=paths([CHOICE,Path("models/pay/tower.pt"),Path("models/pay/tower.json")]))
    FINAL.write_text(json.dumps(seal,indent=2)+"\n")
    print("RETRAINED",method,digest(FINAL),flush=True)
def export(y):
    assert 2024<=y<=2026
    load(CHOICE);p=load(FINAL)
    a,x,k=kernels(y);net=neural(y,x,k)
    base=matrices(p["method"],k,net,p["fit"])
    first,second=ready(*base)
    z=R/f"matrices_{y}.npz"
    np.savez_compressed(z,cik=a.cik,first=first,second=second,model=np.asarray(digest(FINAL)))
    np.savez(TMP/f"fp_{y}.npz",first=base[0],second=base[1])
    print("EXPANSION_DATA",y,len(a.cik),z.stat().st_size,flush=True)
if __name__=="__main__":
    prepare()
    for s in sys.argv[1:]:
        if s.startswith("train_"):features(int(s[-4:]))
        elif s.startswith("export_"):export(int(s[-4:]))
        elif s=="select":select()
        elif s=="refit":refit()
        else:raise ValueError(s)

