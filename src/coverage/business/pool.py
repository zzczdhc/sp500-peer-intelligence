"""Frozen candidate matrices. Reuse expensive computations within the NYU allocation only."""
from profiles import *
from scipy.sparse import save_npz,load_npz
from time import monotonic
from pathlib import Path
import sys
def field_cache(d,y):
    sig=hsh(digest(P/'profiles.py')+''.join([hsh(z['text'])+str(z.get('omit',False)) for z in d]))[:16]
    cp=Path(os.environ['LAB'])/('biz'+str(y)+'-'+sig)
    cp.mkdir(exist_ok=True)
    path=[cp/(n+'.npz') for n in ('body','intro','bigram')]
    termpath=cp/'terms.json.gz'
    if termpath.is_file():
        names=load(termpath)
        return tuple(load_npz(p) for p in path)+tuple(np.array(x,dtype=object) for x in names)
    x=matrices(d)
    for i,p in enumerate(path):save_npz(p,x[i],compressed=True)
    save(termpath,[x[3].tolist(),x[4].tolist()])
    return x
def get_scores(y,d,x):
    m=scores(d,x)
    if y!='latest':
        m.update(fixed(d,y))
        if 'bge' in m:
            g=m['bge'].astype('f')
            assert np.isfinite(g).all() and (abs(np.diag(g)-1)<.025).mean()>.99
            m['blend']=m['product']+.38*(g-.5*neighbors(g)[None,:])
            m['blend_nosic']=m['product_nosic']+.38*(g-.5*neighbors(g)[None,:])
            m['blend_unscaled']=m['product_unscaled']+.38*(g-.5*neighbors(g)[None,:])
        from candidates import declared,more
        raw,_=declared(y,d)
        m=more(y,d,m,raw)
    else:
        ids=np.array([z['id'] for z in d])
        fam=np.array([family(z['sic']) for z in d])
        omit=np.array([z.get('omit',False) for z in d])
        # Same threshold as original: skip near-zero raw text links in the broad directory.
        g=m['product_words']
        for i,point in enumerate(d):
            bad=(fam!=fam[i])|omit|omit[i]|(g[i]<.048)
            if point['related']:bad=bad|np.isin(ids,point['related'])
            for mat in m.values():mat[i,bad]=-np.inf
    return m
def compute(y):
    t=monotonic();d=getset(y)
    for r in d:
        if r.get('omit'):r['text']=''
    x=field_cache(d,y)
    m=get_scores(y,d,x)
    ids=np.array([z['id'] for z in d])
    r={}
    if y=='latest':
        at={k:i for i,k in enumerate(ids)}
        old=current()[1]
        r['shipped']=[np.array([at[int(a[0])] for a in old.get(int(k),[])],dtype=int) for k in ids]
        print('archived full',len(d),len(old))
    for k,w in m.items():
        a=sorted_rows(w,ids,20)
        if y=='latest':
            a=[z[np.isfinite(w[i,z]) & (w[i,z]>0)] for i,z in enumerate(a)]
        if k=='shipped' and y in (2025,2026):
            archive=prior(y)[0][:,:20]
            test=(archive==a).all(axis=1)
            print('Original ranking exact matches',len(archive),test.sum(),np.mean(archive==a))
            assert test.mean()>=.99
            a=archive
        r[k]=a
    print('scored',y,len(d),'seconds',round(monotonic()-t,1))
    return d,x,m,r
def examples(y,d,r):
    for i,z in enumerate(d):
        if z['id'] in DEMO:
            for k,a in r.items():
                if k in ('shipped','blend','product','bge','product_unscaled','words'):
                    print(y,z['ticker'],k,' '.join(str(d[j]['ticker'] or d[j]['id']) for j in a[i][:10]))
def assess(y):
    d,x,m,r=compute(y)
    examples(y,d,r)
    del d,x,m,r
    gc.collect()
if __name__=='__main__':
    for tag in sys.argv[1:]:assess(int(tag) if tag!='latest' else tag)
