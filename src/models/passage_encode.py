"""Semantic Business passages on one Slurm GPU. Persist offsets and vectors, never labels."""
import argparse,json,os,gzip,time,hashlib
from pathlib import Path
import torch
import torch.nn.functional as F
import numpy as np
import transformers
from transformers import AutoTokenizer,AutoModel
from encoder_download import DIR,checksum

OUT=Path("themes/dense")
SRC=Path("themes/boundaries")
def load(which):
    p=DIR/which
    rec=json.loads((p/"manifest.json").read_text())
    for file,digest in rec["files"].items():assert checksum(p/file)==digest
    m=AutoModel.from_pretrained(str(p),local_files_only=True,use_safetensors=True,trust_remote_code=False)
    assert torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    return m.eval().to("cuda",dtype=torch.bfloat16)
@torch.inference_mode()
def encode(model,ids,spans):
    length=spans[:,1]-spans[:,0]
    assert length.min()>0 and length.max()<=510
    n=len(length);width=model.config.hidden_size
    y=np.empty((n,width),dtype=np.float16)
    order=np.argsort(length,kind="stable")
    pos=0
    grid=torch.arange(512,device="cuda")
    while pos<n:
        example=order[min(pos+383,n-1)]
        step=min(768,max(64,76000//(int(length[example])+2)))
        ix=order[pos:pos+step]
        b=len(ix)
        sz=int((length[ix].max()+9)//8*8)
        a=torch.as_tensor(spans[ix,0].astype("int64"),device="cuda")[:,None]
        c=torch.as_tensor(length[ix].astype("int64"),device="cuda")[:,None]
        col=grid[None,:sz]
        take=a+torch.minimum(torch.clamp(col-1,min=0),c-1)
        seq=ids[take]
        assert seq.shape==(b,sz)
        seq[:,0]=101
        seq=torch.where(col==c+1,102,seq)
        mask=col<c+2
        out=model(input_ids=seq.masked_fill(~mask,0),attention_mask=mask).last_hidden_state
        y[ix]=F.normalize(out[:,0].float(),dim=-1).half().cpu().numpy()
        pos+=b
    assert np.isfinite(y).all()
    return y
def group_units(units,similar):
    """Split at unusually large semantic changes, always honor the token budget."""
    if len(units)<=1:return units
    change=1.-similar
    threshold=np.quantile(change,.90)
    n=len(units)
    cuts=np.r_[0,np.flatnonzero(change>threshold)+1,n]
    whole=[]
    for i,j in zip(cuts,cuts[1:]):
        begin=units[i,0]
        for k in range(i,j):
            if units[k,1]-begin>510:
                whole.append([begin,units[k,0]])
                begin=units[k,0]
        whole.append([begin,units[j-1,1]])
    return np.asarray(whole,dtype="i")
def contexts(year,m):
    p=SRC/f"{year}.npz"
    with np.load(p) as a:
        tokens=a["ids"];units=a["segs"];starts=a["start"];acc=a["acc"];docs=a["docs"];chars=a["chars"]
    ids=torch.from_numpy(tokens).to("cuda",dtype=torch.long)
    n=len(acc)
    mark=time.time();offset=[0];loc=[]
    cache=OUT/f"context_{year}.npz"
    if not cache.exists():
        for index in range(0,n,160):
            # Bound peak memory and move outputs back to the CPU before segment selection.
            j=min(index+160,n)
            left,right=starts[index],starts[j]
            z=encode(m,ids,units[left:right,2:]).astype("f")
            norm=np.linalg.norm(z,axis=1,keepdims=True)
            z/=np.maximum(norm,1e-7)
            adj=np.einsum("ij,ij->i",z[1:],z[:-1])
            del z
            for i in range(index,j):
                l,r=starts[i],starts[i+1]
                a=group_units(units[l:r,:2],adj[l-left:r-left-1])
                assert a[0,0]==docs[i] and a[-1,1]==docs[i+1] and (a[1:,0]==a[:-1,1]).all()
                assert np.all((a[:,1]-a[:,0])<=510)
                loc.append(a);offset.append(offset[-1]+len(a))
            print("Context",year,j,n,right,offset[-1],round(time.time()-mark,1),flush=True)
        segments=np.concatenate(loc)
        off=np.asarray(offset,dtype="i")
        with cache.with_suffix(".part").open("wb") as f:np.savez(f,segments=segments,offsets=off,acc=acc)
        cache.with_suffix(".part").replace(cache)
    with np.load(cache) as a:
        segments=a["segments"];off=a["offsets"]
        assert np.array_equal(acc,a["acc"])
    vec=encode(m,ids,segments)
    char_ranges=np.column_stack([chars[segments[:,0],0],chars[segments[:,1]-1,1]])
    pooled=np.stack([vec[l:r].astype("f").mean(0) for l,r in zip(off,off[1:])])
    pooled/=np.linalg.norm(pooled,axis=1,keepdims=True).clip(.00001)
    dest=OUT/f"passage_{year}.npz"
    with dest.with_suffix(".part").open("wb") as h:
        np.savez(h,acc=acc,vector=vec,pooled=pooled,offsets=off,chars=char_ranges)
    dest.with_suffix(".part").replace(dest)
    print("PASSAGES",year,n,len(tokens),len(units),len(vec),round(time.time()-mark,2),flush=True)

@torch.inference_mode()
def finance(y,model,tokenizer):
    """FinBERT is an auxiliary pooled baseline, originally optimized for sentiment."""
    acc=[];texts=[];bounds=[0]
    with gzip.open(f"facts/windows/business_{y}.jsonl.gz","rt") as z:
        for line in z:
            a,w=json.loads(line);acc.append(a);texts.extend(t[2] for t in w);bounds.append(len(texts))
    out=np.empty((len(texts),768),dtype="f")
    order=np.argsort([len(t) for t in texts],kind="stable")
    for i in range(0,len(order),180):
        idx=order[i:i+180]
        b=tokenizer([texts[j] for j in idx],truncation=True,padding=True,max_length=512,pad_to_multiple_of=8,return_tensors="pt").to("cuda")
        h=model(**b).last_hidden_state
        q=b["attention_mask"].unsqueeze(-1)
        pooled=(h*q).sum(1,dtype=torch.float32)/q.sum(1)
        out[idx]=F.normalize(pooled,dim=1).cpu().numpy()
    z=np.stack([out[l:r].mean(0) for l,r in zip(bounds,bounds[1:])])
    z=z-z.mean(0,keepdims=True)
    z=z/np.maximum(1e-7,np.linalg.norm(z,axis=1,keepdims=True))
    assert np.isfinite(z).all()
    np.savez(OUT/f"finance_{y}.npz",acc=np.asarray(acc),vector=z)
    print("FINANCE",y,len(acc),len(texts),flush=True)

if __name__=="__main__":
    assert os.environ.get("SLURM_JOB_ID")
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,nargs="+",default=[2024,2025,2026])
    p.add_argument("--only",choices=["both","finance","passage"],default="both")
    arg=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    print(torch.__version__,transformers.__version__,torch.cuda.get_device_name(),flush=True)
    if arg.only in ("passage","both"):
        model=load("bge")
        for y in arg.years:
            if not (OUT/f"passage_{y}.npz").is_file():contexts(y,model)
        del model
        torch.cuda.empty_cache()
    if arg.only in ("finance","both"):
        model=load("finance");tok=AutoTokenizer.from_pretrained(str(DIR/"finance"),local_files_only=True)
        for y in arg.years:
            if not (OUT/f"finance_{y}.npz").is_file():finance(y,model,tok)
    print("THEME_GPU_OK",torch.cuda.max_memory_allocated())

