"""A single overall shortlist with a symmetric product term and asymmetric size protection.
The live query uses no future statement, market outcome, industry crosswalk or hand-built pairs.
Keep explicit disclosures separate so that evaluation can distinguish new inference from lookup.
"""
import os
from corpus import *
from profiles import neighbors
from mentions import lexicon,scan
from collections import defaultdict
def declared(y,d):
    source=[{**r,'text':''} if r.get('omit') else r for r in d]
    sig=hsh('v1'+str(y)+digest(P/'mentions.py')+''.join(hsh(r['text']) for r in source))[:12]
    f=CACHE/('named-'+sig+'.json.gz')
    if not f.is_file():
        lookup=lexicon(source);found={}
        for r in source:
            for k,n,alias,text in scan(r['text'],r['id'],lookup):
                found.setdefault(str(r['id']),{}).setdefault(str(k),[alias,text])
        save(f,found)
    m=load(f);idx={r['id']:i for i,r in enumerate(d)}
    seen=np.zeros((len(d),len(d)),dtype=np.uint8)
    for q,v in m.items():
        for p in v:seen[idx[int(q)],idx[int(p)]]=1
    print('contemporaneous named mentions',y,len(m),int(seen.sum()))
    return seen,m
def more(y,d,m,raw):
    # Directional size gap prevents an e-commerce platform from being defined by micro-retailers.
    sales=np.asarray([z['sales'] for z in d],'f')
    asset=np.asarray([z['assets'] for z in d],'f')
    delta=sales[:,None]-sales
    gap=asset[:,None]-asset
    down=(np.maximum(delta,0)+np.maximum(gap,0))*.5
    up=(np.maximum(-delta,0)+np.maximum(-gap,0))*.5
    mat=m['words'].astype('f')
    phrase=np.load(HERE/'repr'/f'{y}_phrases.npy')
    focus=m['product_words']
    sic=m['product_unscaled']-focus+.15*neighbors(focus)[None,:]
    content=mat*.50+phrase*.08+focus*.42
    adjusted=content-.11*neighbors(content)[None,:]
    if 'bge' in m:
        g=m['bge']
        contextual=.32*(g-.50*neighbors(g)[None,:])
    else:contextual=0.
    anchor=adjusted+contextual+sic*.70
    # Stop penalizing distant peers once they are several log points apart.
    penalty=.029*np.minimum(down,5)+.006*np.minimum(up,4)
    m['balanced']=anchor-penalty
    m['balanced_nosic']=m['balanced']-sic*.70
    m['balanced_nobge']=m['balanced']-contextual
    m['balanced_unscaled']=anchor
    m['tempered']=adjusted+contextual+sic*.45-penalty*.65
    m['lex_size']=mat-penalty
    m['asym']=mat*.65+focus*.35+sic*.40-penalty
    m['damped']=adjusted+contextual+sic*.53-.033*np.minimum(down,5)-.002*np.minimum(up,5)
    # Separate lookup comparisons. A first-party declaration can only raise an already plausible candidate.
    direct=(raw.astype('f')+.36*raw.T)
    m['lex_named']=mat+1.01*raw.astype('f')
    m['named']=m['balanced']+.15*direct*np.clip(content/.065,0,1)
    m['named_nosic']=m['named']-.70*sic
    return m
