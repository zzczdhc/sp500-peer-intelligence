"""Encode original section windows on a Slurm GPU. Stable aggregate and offsets per issuer."""
import argparse, gzip, hashlib, json, os, platform, time
from pathlib import Path
import numpy as np
import torch
import transformers
from transformers import AutoTokenizer,AutoModel

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(2**20),b""):h.update(b)
    return h.hexdigest()
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-10)
def main():
    assert os.environ.get("SLURM_JOB_ID") and torch.cuda.is_available()
    src=Path(os.environ["BGE_PATH"])
    out=Path("facts/dense");out.mkdir(exist_ok=True)
    report=dict(job=os.environ["SLURM_JOB_ID"],gpu=torch.cuda.get_device_name(),torch=torch.__version__,
                transformers=transformers.__version__,model="BAAI/bge-small-en",sha256=sha(src/"model.safetensors"),
                tokenizer=sha(src/"tokenizer.json"))
    assert report["sha256"]=="3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad"
    (out/"model.json").write_text(json.dumps(report,indent=2))
    print(report)
    tokenizer=AutoTokenizer.from_pretrained(str(src),local_files_only=True,use_fast=True)
    encoder=AutoModel.from_pretrained(str(src),local_files_only=True,use_safetensors=True).eval().to("cuda",dtype=torch.bfloat16)
    started=time.monotonic();total=0
    with torch.inference_mode():
        for p in sorted(Path("facts/windows").glob("*.jsonl.gz")):
            name=p.name.split(".")[0]
            dest=out/(name+".npz")
            if dest.exists():continue
            acc=[];texts=[];boundaries=[0]
            with gzip.open(p,"rt") as f:
                for line in f:
                    key,wins=json.loads(line)
                    acc.append(key);texts.extend(w[2] for w in wins)
                    boundaries.append(len(texts))
            output=np.empty((len(texts),384),dtype=np.float32)
            # Dynamic padding, roughly equal string lengths for each batch.
            ix=np.argsort([len(s) for s in texts],kind="stable")
            for i in range(0,len(ix),256):
                idx=ix[i:i+256]
                batch=tokenizer([texts[j] for j in idx],padding=True,truncation=True,max_length=512,
                                return_tensors="pt",pad_to_multiple_of=8)
                emb=encoder(**batch.to("cuda")).last_hidden_state[:,0].float()
                output[idx]=torch.nn.functional.normalize(emb,p=2,dim=1).cpu().numpy()
            aggregate=unit(np.stack([output[l:r].mean(axis=0) if r>l else np.zeros(384,dtype="f")
                                     for l,r in zip(boundaries,boundaries[1:])]))
            assert np.isfinite(output).all() and len(set(acc))==len(acc)
            tmp=out/(name+".part")
            with tmp.open("wb") as f:
                np.savez(f,acc=np.array(acc),vector=aggregate,offsets=np.array(boundaries),windows=output.astype("f2"))
            tmp.replace(dest)
            total+=len(texts);print(name,len(texts),round(time.monotonic()-started,1),flush=True)
    assert len(list(out.glob("*.npz")))==27
    print("BGE_OK",total,"windows",torch.cuda.max_memory_allocated())
if __name__=="__main__":main()

