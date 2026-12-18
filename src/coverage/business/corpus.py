"""Read the sealed search data, with a strict boundary between dated and broad filing sets."""
from pathlib import Path
from check_inputs import P,CACHE,ASSETS,read,HERE,Sections,digest
from peers import collect, family
import os,re,csv,gzip,hashlib,json
import numpy as np
from functools import lru_cache
import pandas as pd
from extra_text import compact
assert os.environ.get('SLURM_JOB_ID') and __debug__
R=P/'results';R.mkdir(exist_ok=True)
DEMO=(1065280,320187,1018724)
D=Path('coverage')
def load(p):
    return json.loads(gzip.decompress(p.read_bytes())) if str(p).endswith(('.gz','.bin')) else json.loads(p.read_text())
def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    b=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    tmp=p.with_suffix('.tmp'+str(os.getpid()))
    tmp.write_bytes(gzip.compress(b,compresslevel=4,mtime=0) if str(p).endswith(('.gz','.bin')) else b)
    tmp.replace(p)
def hsh(t):
    return hashlib.sha256(t.encode()).hexdigest()
def consume(y,k):
    return load(ASSETS/str(y)/(str(k)+'.bin'))
@lru_cache(None)
def study(y):
    return consume(y,'firms')
def prior(y):
    u=study(y);n=u['n']
    units=[item for j in range(0,n,u['rows']) for item in consume(y,'r'+str(j//u['rows']))]
    assert len(units)==n and all(v['i']==i for i,v in enumerate(units))
    return np.asarray([u['ref'] for u in units]),np.asarray([u['rank'] for u in units])
def current():
    sig=(D/'candidate.txt').read_text().strip()
    assert sig=='36f2da7c44e6'
    directory=D/'worksets'/sig
    return load(directory/'issuer.bin'),{int(k):v for p in directory.glob('p*.bin') for k,v in load(p).items()}
def convert(y):
    if y=='latest':
        firms,texts,src=collect(load(D/'extended.json'))
        u=[]
        for r,t in zip(firms,texts):
            k=int(r['c']);file=src[r['c']];assert file['date']<='2026-12-15'
            u.append(dict(id=k,name=r['name'],ticker=(r['sym'] or [''])[0],sic=r['sic'],acc=file['acc'],filed=file['date'],sec=file['sec'],related=r.get('related',[]),text=compact(t)))
    else:
        f=read(y)
        ids=study(y)['companies'] if y>=2025 else None
        assert f.available.max()<=y*10000+331
        u=[]
        with Sections('business') as raw:
            for i,z in enumerate(f.itertuples()):
                if ids is not None:
                    rec=ids[i]
                    assert int(rec['cik'])==int(z.cik)
                    name=rec['name']
                    ticker=rec.get('ticker','')
                else:
                    name=str(getattr(z,'name',getattr(z,'company',str(z.cik))))
                    ticker=''
                text=compact(raw.read(z.acc))
                assert text and len(text)>105
                u.append(dict(id=int(z.cik),name=name,ticker=ticker,sic=str(z.sic).zfill(4),acc=z.acc,sec='Item 1',
                  filed=str(z.available)[:4]+'-'+str(z.available)[4:6]+'-'+str(z.available)[6:],related=[],text=text[:100000],
                  sales=float(z.log_sales),assets=float(z.log_assets)))
    return u
def getset(y):
    p=CACHE/(str(y)+'-records.json.gz')
    if not p.is_file():save(p,convert(y))
    u=load(p)
    assert len(set(r['id'] for r in u))==len(u)
    if y!='latest':assert all(r['filed']<=str(y)+'-03-31' for r in u)
    else:
        fixes=CACHE/'latest-patches.json.gz'
        if fixes.is_file():
            patches=load(fixes)
            for r in u:
                fix=patches.get(str(r['id']))
                if fix:
                    assert r['acc']==fix['acc'] and hsh(r['text'])==fix['old']
                    if fix.get('omit'):r['omit']=True
                    else:r['text']=fix['text']
    return u
def check(y):
    u=getset(y)
    print('records',y,len(u),min(len(z['text']) for z in u))
    for z in u:
        if z['id'] in DEMO:
            t=z['text']
            print(y,z['id'],z['acc'],z['ticker'],len(t),t.lower().count('cybersecurity'),t.lower().count('footwear'),t[:90],t[-85:])
    if y!='latest' and y>=2025:
        rank,pay=prior(y);assert rank.shape==(len(u),100)
        print('historic',y,rank.shape,'ids',[u[j]['id'] for j in rank[0,:3]])
    if y=='latest':
        base,orders=current()
        print('current',len(base['entries']),len(orders),len(u))
if __name__=='__main__':
    import sys
    for v in sys.argv[1:]:check(v if v=='latest' else int(v))
