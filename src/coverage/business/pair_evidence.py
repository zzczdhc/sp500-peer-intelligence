"""Read-only explanation of fixed lists. Every shared tag has text on both sides.
Select literal passages without reranking, suppress contact data and avoid inventing role labels.
"""
from snips import *
from pool import field_cache
from topic_adapter import PACK
from time import monotonic
from pathlib import Path
import sys,gc
FROZEN=P/'fixed'
def tag_scores(i,j,x):
    w,a,b,v,h=x
    scores=Counter()
    for factor,mat,words,n in ((.61,w,v,26),(.20,a,v,18),(.19,b,h,14)):
        for key,value in overlap(mat,i,j,words,n):
            if acceptable(key):scores[key]+=float(value*factor)
    # Favour a precise multiword phrase for display. The score itself is unchanged.
    specific=[(word,p*(1.45 if ' ' in word else 1)) for word,p in scores.items()]
    return sorted(specific,key=lambda p:(-p[1],p[0]))[:15]
def proof(u,v,pairs):
    items=[]
    for key,w in pairs:
        a=u.get(key);b=v.get(key)
        if not a or not b:continue
        s=w*(1+.13*min(a[0],b[0])+.04*(a[0]+b[0]))
        items.append((s,key,a[1],b[1]))
    if not items:return [],'',''
    items.sort(key=lambda p:(-p[0],p[1]))
    _,first,u0,v0=items[0]
    keys=[first]
    for _,k,q,t in items[1:]:
        if len(keys)>=3:break
        if not any(k in s or s in k or s.rstrip('s')==k.rstrip('s') for s in keys):keys.append(k)
    def candidate(col):
        best=-999;chosen=''
        for _,k,a,b in items:
            if k!=first and not pattern(first).search((a if col==2 else b).lower()):continue
            t=a if col==2 else b
            rating=sum(bool(pattern(q).search(t.lower())) for q in keys)+(.2 if k==first else 0)
            if rating>best:chosen=t;best=rating
        return chosen
    return keys,candidate(2),candidate(3)
def mention(z,t):
    if not z:return []
    alias,phrase=z
    if phrase not in t or alias not in phrase:return []
    k=phrase.index(alias)
    q=window(phrase,k,k+len(alias),words=22,before=13)
    if not q or alias not in q or q not in t:return []
    if not re.search(r'\b(?:competitors?|compete[sd]?|competition|competing)\b',q,re.I):return []
    return [alias,q]
def packpairs(y):
    d=getset(y)
    for z in d:
        if z.get('omit'):z['text']=''
    table=load(FROZEN/f'shortlist-{y}.json.gz')
    meta=load(FROZEN/f'index-{y}.json')
    assert meta['sha256']==digest(FROZEN/f'shortlist-{y}.json.gz')
    assert set(table)=={str(s['id']) for s in d}
    x=field_cache(d,y)
    t0=monotonic();chosen=[];keys=[set() for _ in d]
    memo={};groups=[]
    for i,s in enumerate(d):
        band=[]
        for j,cid,position,named in table[str(s['id'])]:
            assert j!=i and cid==d[j]['id']
            z=min(i,j),max(i,j)
            if z not in memo:memo[z]=tag_scores(i,j,x)
            a=memo[z]
            keys[i].update(w for w,p in a);keys[j].update(w for w,p in a)
            band.append([j,cid,position,named,a])
        groups.append(band)
        if i and i%2500==0:print('pair words',i,round(monotonic()-t0,1))
    print('checking',y,len(d),len(memo),sum(map(len,keys)),round(monotonic()-t0,1))
    docs=[];short=[]
    for i,(q,words) in enumerate(zip(d,keys)):
        text=q['text']
        a,h=docscan(text,keys=words,per=8)
        for k,(_,t,_) in a.items():
            assert k in t.lower() and t in text and len(t.split())<=22
        docs.append(a)
        if i and i%2000==0:print('excerpts',y,i,round(monotonic()-t0,1))
    count=Counter();lookups=[];accepted=0;rows=44
    for i,(s,band) in enumerate(zip(d,groups)):
        subset=[]
        for j,cid,position,named,word in band:
            k,u,v=proof(docs[i],docs[j],word)
            assert not k or (k[0] in u.lower() and k[0] in v.lower() and u and v)
            assert u in s['text'] and v in d[j]['text']
            assert all(q in s['text'].lower() and q in d[j]['text'].lower() for q in k)
            assert len(u.split())<=22 and len(v.split())<=22
            ref=mention(named,s['text'])
            count[len(k)]+=1;accepted+=bool(ref)
            subset.append([cid,k,u,v,position,ref])
        assert [z[0] for z in subset]==[z[1] for z in table[str(s['id'])]]
        if s['id'] in DEMO or s['id']==1679788:
            print('EXAMPLE',y,s['ticker'],[(int(cid),k) for cid,k,*_ in subset[:5]])
            if subset:print('TEXT',s['ticker'],subset[0][2],'=>',subset[0][3])
        lookups.append(subset)
    for i in range(0,len(lookups),rows):
        save(PACK/f'b{y}_{i//rows}.bin',lookups[i:i+rows])
    if y=='latest':
        save(PACK/'latest.bin',[[z['id'],z['filed'],z['acc'],z['sec'],len(v),int(z.get('omit',False))] for z,v in zip(d,lookups)])
    report=dict(year=y,rows=rows,companies=len(d),with_results=sum(bool(v) for v in lookups),total=sum(count.values()),proofs=sum(count.values())-count[0],tags=dict(count),named=accepted,
                rank_hash=meta['sha256'])
    assert report['total']==meta['nranked'] and report['with_results']==meta['eligible']
    save(R/f'coverage-proof-{y}.json',report)
    print('VERIFIED',report,'time',round(monotonic()-t0,1))
if __name__=='__main__':
    for v in sys.argv[1:]:
        packpairs(v if v=='latest' else int(v))
        gc.collect()
