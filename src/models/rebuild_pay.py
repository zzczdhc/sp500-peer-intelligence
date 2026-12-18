"""Numerical replay of the selected pay model and the financial benchmark.

Use only the files in this archive and the dependencies listed in requirements.txt.
No external services or web downloads. Run on a Slurm CPU compute node.
"""
from pathlib import Path
import os,sys,json,hashlib,csv,platform,gc,argparse,time
if not os.environ.get("SLURM_JOB_ID"):
    raise SystemExit("Launch inside your HPC Slurm allocation")
if not __debug__:raise SystemExit("Run without -O. Assertions must remain active.")
os.environ.update(OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="2",NUMEXPR_NUM_THREADS="1")
import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits
import torch
from torch import nn
from torch.nn import functional as F

ROOT=Path(__file__).resolve().parent
DEPTHS=(5,10,20,40,80,100)
NAMES=("tower","scale_text")
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as r:
        for chunk in iter(lambda:r.read(4<<20),b""):h.update(chunk)
    return h.hexdigest()
def read(s):return json.loads((ROOT/s).read_text())
def atomic(path,obj):
    p=path.with_suffix(".part")
    p.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
    p.replace(path)
def table(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader();w.writerows(rows)
def check():
    manifest=read("manifest.json")
    for relative,digest in manifest.items():
        p=(ROOT/relative).resolve()
        if not p.is_relative_to(ROOT) or not p.is_file() or sha(p)!=digest:
            raise ValueError("Integrity check failed for "+relative)
    print("Verified",len(manifest),"files",flush=True)
    return sha(ROOT/"manifest.json")
def values(y):
    with np.load(ROOT/"features"/f"{y}.npz",allow_pickle=False) as t:
        x=t["attrs"];q=t["query"];firm=t["issuer"];avail=t["available"]
        k=np.ascontiguousarray(t["k"].transpose(1,2,0))
    assert x.shape==(len(firm),1321) and k.shape==(len(q),len(firm),22)
    assert (np.diff(q)>0).all() and (np.diff(firm)>0).all()
    assert avail.max()<=y*10000+331 and q.min()>=0 and q.max()<len(firm)
    assert np.isfinite(k).all() and np.isfinite(x).all()
    return x,k,q,firm
def observe(y,firm,q):
    with np.load(ROOT/"labels"/f"{y}.npz",allow_pickle=False) as file:
        t=file["target"].astype(np.float32)
        assert np.array_equal(file["focal"],firm[q])
        assert np.all(file["released"]>y*10000+331) and np.all(file["released"]<=y*10000+630)
    assert t.shape==(len(q),len(firm)) and t[np.arange(len(q)),q].sum()==0
    assert np.min(t.sum(1))>=4 and set(np.unique(t))<={0.,1.}
    return t
def batches(years):
    for y in years:
        x,k,q,firm=values(y)
        t=observe(y,firm,q)
        yield x,k,t/t.sum(1,keepdims=True),q
SIGNALS=["business","phrases","risk","mda","fsb","lsa","cbow","bge","bge_risk","bge_mda",
         "sic2","sic3","sic4","fund","profile","sales_close","assets_close","turnover_close",
         "larger","size_kernel","float_kernel","staff_kernel"]

def solve(blocks):
    count=sum(len(ii) for x,k,t,ii in blocks)
    def calc(w):
        value=0.;grad=np.zeros(len(w))
        for _,k,t,ii in blocks:
            m=k.reshape(-1,len(w))
            z=(m@w.astype("f")).reshape(t.shape)
            z[np.arange(len(ii)),ii]=-1e5
            logp=z-logsumexp(z,axis=1,keepdims=True)
            value-=np.sum(t*logp,dtype=np.float64)
            grad+=m.T@(np.exp(logp)-t).ravel()
        penalty=.0008
        return value/count+.5*penalty*np.dot(w,w),grad/count+penalty*w
    with threadpool_limits(limits=3):
        fit=minimize(calc,np.ones(len(SIGNALS)),method="L-BFGS-B",jac=True,bounds=[(0,12)]*len(SIGNALS),
                     options={"ftol":1e-8,"gtol":1e-5,"maxiter":110})
    assert np.isfinite(fit.x).all() and fit.nit>0
    print("Kernel",fit.message,fit.nit,fit.fun)
    return fit.x.astype("f")

class Twin(nn.Module):
    def __init__(self,dim):
        super().__init__()
        self.backbone=nn.Sequential(nn.Linear(dim,128),nn.LayerNorm(128),nn.GELU(),nn.Dropout(.14),nn.Linear(128,64))
        self.query=nn.Linear(64,48,bias=False)
        self.company=nn.Linear(64,48,bias=False)
        self.offset=nn.Sequential(nn.Linear(64,1),nn.Tanh())
    def forward(self,x,i):
        h=self.backbone(x)
        q=F.normalize(self.query(h[i]),dim=1)
        c=F.normalize(self.company(h),dim=1)
        return 2.*(q@c.T)+.85*self.offset(h).T


def learn(years,epochs=28):
    torch.manual_seed(72)
    torch.set_num_threads(3)
    torch.use_deterministic_algorithms(True)
    blocks=list(batches(years))
    w=solve(blocks);x=blocks[0][0]
    model=Twin(x.shape[1])
    opt=torch.optim.AdamW(model.parameters(),lr=.0025,weight_decay=.04)
    data=[]
    for a,k,t,i in blocks:
        z=k@w
        z[np.arange(len(i)),i]=-1e5
        data.append(tuple(torch.from_numpy(f) for f in (a,z,t,i)))
    meta=dict(years=[int(y) for y in years],width=x.shape[1],kernels={key:float(v) for key,v in zip(SIGNALS,w)},epochs=epochs,trace=[])
    del blocks
    for epoch in range(epochs):
        model.train()
        total=0.
        for a,z,t,i in data:
            opt.zero_grad()
            logp=F.log_softmax(z+model(a,i),dim=1)
            loss=-(t*logp).sum(1).mean()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),max_norm=1.)
            opt.step()
            total+=loss.item()/len(data)
        meta["trace"].append(total)
        if epoch%5==0:print(epoch,round(total,5))
    model.eval()
    return w,model,meta

def load_or_fit(tag,years,use_fitted,out):
    info=read("reference/"+tag+".json")
    assert list(years)==info["years"] and info["epochs"]==28
    saved=np.load(ROOT/"reference"/(tag+".npz"),allow_pickle=False)
    w0=np.array([info["kernels"][n] for n in SIGNALS],np.float32)
    kernel_error=net_error=trace_error=None
    if use_fitted:
        model=Twin(info["width"])
        model.load_state_dict({key:torch.from_numpy(saved[key]) for key in saved.files})
        model.eval()
        w=w0
    else:
        w,model,obj=learn(years)
        state={key:value.numpy() for key,value in model.state_dict().items()}
        kernel_error=float(abs(w0-w).max())
        net_error=float(max(abs(saved[key]-value).max() for key,value in state.items()))
        trace_error=float(max(abs(a-b) for a,b in zip(info["trace"],obj["trace"])))
        np.savez_compressed(out/(tag+".npz"),**state)
        atomic(out/(tag+".json"),obj)
        print("Deviation",tag,"weights",kernel_error,"network",net_error,"loss",trace_error,flush=True)
    saved.close()
    return w,model,dict(max_kernel_error=kernel_error,max_net_error=net_error,max_trace_error=trace_error)
@torch.no_grad()
def infer(y,w,net,out):
    torch.set_num_threads(2)
    x,k,q,firm=values(y)
    with np.load(ROOT/"evaluation"/f"{y}.npz",allow_pickle=False) as t:
        fixed=t["base"];old=t["previous"];filed=t["prior_filed"];amount=t["margin"]
    assert np.all(filed<y*10000+331) and not old[np.arange(len(q)),q].any()
    def top(scores,ids):
        scores[np.arange(len(ids)),ids]=-np.inf
        a=np.argsort(-scores,axis=1,kind="stable")[:,:100].copy()
        assert not np.any(a==ids[:,None]) and np.all(np.diff(np.sort(a,axis=1),axis=1)>0)
        return a
    ranks=[]
    for start in range(0,len(q),150):
        ii=q[start:start+150]
        logits=k[start:start+len(ii)]@w
        scores=logits+net(torch.from_numpy(x),torch.from_numpy(ii)).numpy()
        ranks.append(top(scores,ii))
    methods={"tower":np.concatenate(ranks),"scale_text":top(fixed,q)}
    # Persist every forecast before opening test references or comparison lists.
    pred=out/f"ordered_{y}.npz"
    np.savez_compressed(pred,cik=firm[q],**{name:firm[idx] for name,idx in methods.items()})
    print("Scored",y,len(q),"queries",len(q)*(len(firm)-1),"non-self pairs",flush=True)
    return dict(firm=firm,q=q,methods=methods,old=old,amount=amount,hash=sha(pred))
def judge(y,t):
    firm=t["firm"];q=t["q"];methods=t["methods"];old=t["old"]
    amount=t["amount"]
    truth=observe(y,firm,q)
    result=[]
    diagnostics={}
    with np.load(ROOT/"checks"/f"{y}.npz",allow_pickle=False) as file:
        for name,idx in methods.items():
            original=file["fixed" if name=="scale_text" else "tower"]
            ok=original==idx
            diagnostics[name]=[int(ok[:,:j].all(1).sum()) for j in (10,20,100)]
    for j,i in enumerate(q):
        row=dict(year=y,cik=int(firm[i]),positives=int(truth[j].sum()))
        for name,idx in methods.items():
            hits=int(truth[j,idx[j,:10]].sum())
            row[name+"_recall"]=hits/row["positives"];row[name+"_hits"]=hits
        valid=np.isfinite(amount);valid[i]=False
        target=amount[i]
        actual=truth[j].astype(bool)&valid
        x=100*((amount<target)+.5*(amount==target))
        row.update(value=target,measured=int(actual.sum()),usable=bool(np.isfinite(target) and actual.sum()>=5))
        p=old[j].astype(bool)&valid
        row.update(prior_n=int(p.sum()),prior=float(x[p].mean()) if p.sum()>=3 else np.nan)
        row["truth"]=float(x[actual].mean()) if row["usable"] else np.nan
        market=x[valid].mean()
        for name,idx in methods.items():
            cuts=idx[j]
            n=valid[cuts].cumsum()
            mass=(x[cuts]*valid[cuts]).cumsum()
            row[name+"_levels"]=[mass[k-1]/n[k-1] if n[k-1]>=3 else market for k in DEPTHS]+[market]
        result.append(row)
    print("Exact top 10 / 20 / 100",y,diagnostics,flush=True)
    return result,diagnostics
def fit_percentiles(rows):
    valid=[r for r in rows if r["usable"]]
    assert len(rows)==469 and len(valid)==464
    truth=np.array([r["truth"] for r in valid])
    prior=np.array([r["prior"] for r in valid])
    recipe={}
    for name in NAMES:
        table=np.array([r[name+"_levels"] for r in valid])
        x=table/100;n=x.shape[1]
        def fun(w):return np.mean((x@w-truth/100)**2)
        def jac(w):return 2*x.T@(x@w-truth/100)/len(x)
        fit=minimize(fun,np.ones(n)/n,jac=jac,method="SLSQP",bounds=[(0.,1.)]*n,
            constraints=[dict(type="eq",fun=lambda w:w.sum()-1,jac=lambda w:np.ones(n))],options={"ftol":1e-13})
        assert fit.success
        w=np.clip(fit.x,0,1);w/=w.sum()
        gap=table@w-prior
        eligible=np.isfinite(prior)&(np.abs(gap)>1e-12)
        slope=(truth[eligible]-prior[eligible])/gap[eligible]
        weight=np.abs(gap[eligible]);j=np.argsort(slope)
        alpha=float(np.clip(slope[j[np.searchsorted(weight[j].cumsum(),weight.sum()/2)]],0.,1.))
        recipe[name]=dict(weights=w.tolist(),search_weight_if_prior=alpha)
    return recipe
def stats(test,recipe,out):
    valid=[r for r in test if r["usable"]]
    assert len(test)==1501 and len(valid)==1481 and len({r["cik"] for r in valid})==671
    def records():
        for r in test:
            v={k:t for k,t in r.items() if not k.endswith("_levels")}
            for name,s in recipe.items():
                h=r["prior"];pred=np.dot(s["weights"],r[name+"_levels"])
                if not np.isfinite(r["value"]):pred=np.nan
                v[name+"_filing"]=pred
                v[name+"_history"]=h+s["search_weight_if_prior"]*(pred-h) if np.isfinite(h) else pred
            yield v
    rows=list(records())
    table(out/"issuer_year.csv",rows)
    data=[]
    def contrast(label,sample,col,forecast=False):
        chosen=[r for r in rows if not forecast or r["usable"]]
        if sample=="no_prior":chosen=[r for r in chosen if r["prior_n"]<3]
        keys=np.array([r["cik"] for r in chosen])
        def values(name):
            x=np.array([r[name+"_"+col] for r in chosen])
            if forecast:return abs(x-np.array([r["truth"] for r in chosen]))
            return x
        a=values("tower");b=values("scale_text")
        d=(a-b)*(-1 if forecast else 1)
        unique,ix=np.unique(keys,return_inverse=True)
        total=np.bincount(ix,weights=d);n=np.bincount(ix)
        order=np.random.default_rng(9018).integers(len(n),size=(4000,len(n)))
        q=total[order].sum(1)/n[order].sum(1)
        lo,hi=np.quantile(q,[.025,.975])
        rec=dict(metric=label,sample=sample,n=len(a),issuers=len(n),model=float(a.mean()),fixed=float(b.mean()),benefit=float(d.mean()),lo=float(lo),hi=float(hi))
        print(rec,flush=True);data.append(rec)
    contrast("Recall@10","all","recall")
    contrast("Hits@10","all","hits")
    contrast("Filing percentile MAE","all","filing",True)
    contrast("Prior first MAE","all","history",True)
    contrast("Filing percentile MAE","no_prior","filing",True)
    table(out/"comparison.csv",data)
    return data
def verify_headlines(metrics,weights):
    reference=read("reference/formula.json")
    for m in NAMES:
        np.testing.assert_allclose(weights[m]["weights"],reference["weights"][m],atol=1e-7,rtol=0)
        assert weights[m]["search_weight_if_prior"]==reference["share"][m]
    def select(name,conditions):
        with (ROOT/"reference"/name).open() as f:
            rows=[r for r in csv.DictReader(f) if all(r[k]==v for k,v in conditions.items())]
        assert len(rows)==1
        return rows[0]
    for index,col in enumerate(["recall10","hits10","tower_pooled","tower_blend"]):
        if index<2:
            r=select("retrieval.csv",dict(sample="all",metric=col,primary="tower",reference="scale_text"));base="control"
        else:
            r=select("contrasts.csv",dict(sample="all",metric="margin",method=col,control=col.replace("tower","scale_text")));base="reference"
        x=metrics[index]
        np.testing.assert_allclose([x["model"],x["fixed"],x["benefit"],x["lo"],x["hi"]],
               [float(r[k]) for k in ["value",base,"delta","lo","hi"]],rtol=0,atol=1e-6)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--fitted",action="store_true",help="Load stored parameters without refitting the kernel or network")
    args=p.parse_args()
    start=time.monotonic();manifest=check();out=args.output
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(manifest=manifest,python=sys.version.split()[0],python_arch=platform.machine(),torch=torch.__version__,
              scipy=scipy.__version__,numpy=np.__version__,mode="fitted" if args.fitted else "train",
              ordered={},deviation={},hashes={},status="started")
    dev=torch.manual_seed(72)
    w,net,meta["deviation"]["dev"]=load_or_fit("dev",range(2018,2023),args.fitted,out)
    val=infer(2023,w,net,out)
    ref,meta["ordered"]["2023"]=judge(2023,val)
    weights=fit_percentiles(ref)
    atomic(out/"fitted_weights.json",weights)
    del w,net,val,ref;gc.collect()
    w,net,meta["deviation"]["refit"]=load_or_fit("refit",range(2018,2024),args.fitted,out)
    later={y:infer(y,w,net,out) for y in (2024,2025,2026)}
    meta["hashes"]={y:v["hash"] for y,v in later.items()}
    claims=[];exact=0
    for y,b in later.items():
        d,diag=judge(y,b)
        meta["ordered"][str(y)]=diag
        claims+=d;exact+=sum(x[-1] for x in diag.values())
    meta.update(decisions=len(claims),exact_lists=exact,scope="two x 1,501 complete ordered test lists, 100 peers each")
    metrics=stats(claims,weights,out)
    meta["status"]="checking"
    atomic(out/"receipt.json",meta)
    verify_headlines(metrics,weights)
    assert exact==3002 and sum(x[-1] for x in meta["ordered"]["2023"].values())==938,meta["ordered"]
    meta.update(status="pass",seconds=time.monotonic()-start)
    atomic(out/"receipt.json",meta)
    print("PAY_NUMERIC_REPLAY_OK",meta["mode"],exact,meta["seconds"],flush=True)
if __name__=="__main__":main()

