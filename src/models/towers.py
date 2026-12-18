"""Learn a full-list retrieval score from historical management disclosures.

An interpretable nonnegative kernel mixture is fitted by cross entropy over
the complete issuer universe. A shared nonlinear encoder with two projection
heads learns residual interactions. Positive mass is split evenly within a list.
This is a model of disclosed selections, not calibrated negative relevance.
"""
import argparse, json, os, time
from pathlib import Path
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
import torch
from torch import nn
import torch.nn.functional as F
from labels import labels
from snapshots import HERE
from statements import digest
from similarity import Universe,standardize,PROFILE,sorted_ids
from scope_rank import adaptive_inputs,extra

SIGNALS=["business","phrases","risk","mda","fsb","lsa","cbow","bge","bge_risk","bge_mda",
         "sic2","sic3","sic4","fund","profile","sales_close","assets_close","turnover_close",
         "larger","size_kernel","float_kernel","staff_kernel"]
def data(a,ii):
    n=a.n
    def centered(emb):
        return normalize(emb-emb.mean(axis=0,keepdims=True)).astype("f")
    bge={k:centered(v) for k,v in a.dense.items()}
    cbow=centered(np.load(HERE/"repr"/f"{a.year}_cbow_vec.npy"))
    nums=standardize(a.d,PROFILE+["log_sales","log_assets","tag_count"])
    rbf=np.linspace(16,28,15)
    sales=a.x["log_sales"];assets=a.x["log_assets"]
    sr=np.exp(-((sales[:,None]-rbf)**2)/1.5)
    ar=np.exp(-((assets[:,None]-rbf)**2)/1.5)
    public=extra(a.d)
    market=np.nan_to_num(np.exp(-((public[:,0,None]-rbf)**2)/1.5),nan=0.)
    staff=np.nan_to_num(np.exp(-((public[:,1,None]-np.linspace(3,14,12))**2)/1.5),nan=0.)
    attrs=np.column_stack([nums*.52,sr,ar,market,staff,cbow*3,bge["bge"]*4,bge["bge_risk"]*2,bge["bge_mda"]*2]).astype("f")
    fk,sk=adaptive_inputs(a,ii)
    k=a.compare(ii,include_rank=False)
    gap=lambda q:np.abs(q[ii,None]-q[None,:])
    s=[]
    for key in SIGNALS:
        if key in ("business","phrases","risk","mda"):b=np.sqrt(k[key].clip(0,1))
        elif key in ("fsb","lsa","sic2","sic3","sic4"):b=k[key]
        elif key in bge:b=bge[key][ii]@bge[key].T
        elif key=="cbow":b=cbow[ii]@cbow.T
        elif key=="sales_close":b=-gap(sales).clip(0,5)/2
        elif key=="assets_close":b=-gap(assets).clip(0,5)/2
        elif key=="turnover_close":b=-gap(a.x["log_turn"]).clip(0,4)/2
        elif key=="larger":b=np.tanh((sales[None,:]-sales[ii,None])/2.)
        elif key=="size_kernel":b=np.exp(.75*k["size"])
        elif key=="float_kernel":b=fk
        elif key=="staff_kernel":b=sk
        elif key in ("fund","profile"):b=np.exp(.35*k[key])
        else:raise KeyError(key)
        s.append(b.astype("f"))
    kernels=np.stack(s,axis=2)
    assert np.isfinite(attrs).all() and np.isfinite(kernels).all()
    return attrs,kernels
def sets(years,ref):
    for y in years:
        a=Universe(y,True,False)
        ii=np.asarray([i for i,k in enumerate(a.cik) if (y,k) in ref],dtype=int)
        assert len(ii)>0
        x,k=data(a,ii)
        target=np.zeros((len(ii),a.n),dtype="f")
        for r,i in enumerate(ii):
            names=ref[y,int(a.cik[i])]
            for c in names:target[r,a.lookup[c]]=1/len(names)
        pos=np.arange(len(ii)),ii
        assert target[pos].sum()==0 and np.allclose(target.sum(1),1)
        print("Listwise",y,len(ii),a.n,x.shape[1])
        yield x,k,target,ii
        del a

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

def train(years,refdir,root,epochs=28):
    torch.manual_seed(72);torch.set_num_threads(3);torch.use_deterministic_algorithms(True)
    root.mkdir(exist_ok=True,parents=True)
    s,l,ref=labels(refdir,upto=max(years))
    blocks=list(sets(years,ref))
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
    torch.save(model.state_dict(),root/"tower.pt")
    meta["sha256"]=digest(root/"tower.pt")
    (root/"tower.json").write_text(json.dumps(meta,indent=2))
    print("TOWER_OK",dict(sorted(meta["kernels"].items(),key=lambda p:-p[1])[:7]))

@lru_cache(maxsize=3)
def load_model(path):
    root=Path(path)
    meta=json.loads((root/"tower.json").read_text())
    assert meta["sha256"]==digest(root/"tower.pt")
    w=np.array([meta["kernels"][name] for name in SIGNALS],dtype="f")
    net=Twin(meta["width"])
    net.load_state_dict(torch.load(root/"tower.pt",weights_only=True,map_location="cpu"))
    net.eval()
    return w,net
@torch.no_grad()
def probabilities(a,ii,root):
    w,net=load_model(str(root))
    x,k=data(a,ii)
    z=k@w
    pred=net(torch.from_numpy(x),torch.from_numpy(ii)).numpy()
    z[np.arange(len(ii)),ii]=-1e5
    return {"kernels":z,"tower":z+pred}
def predict(a,ii,root,k=100):
    torch.set_num_threads(2)
    rankings={"kernels":[],"tower":[]}
    for start in range(0,len(ii),150):
        i=ii[start:start+150]
        logits=probabilities(a,i,root)
        for key,v in logits.items():
            rankings[key].append(sorted_ids(v,k,i))
    return {k:np.concatenate(v) for k,v in rankings.items()}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",nargs="+",type=int,required=True)
    p.add_argument("--folder",type=Path,default=HERE)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--epochs",type=int,default=28)
    a=p.parse_args()
    train(a.years,a.folder,a.out,a.epochs)

