"""Pack verifiable shared word spans and independent, versioned lookup blocks."""
from peers import *
from focus import legal,goods
from functools import lru_cache
from itertools import islice
from collections import defaultdict
from datetime import date
import csv,os,re,time
contact=re.compile(r'@|private key|/scratch/|/Users/|(?:Bearer |ghp_)[a-zA-Z0-9_]{16,}|[A-Za-z]+://|\bwww\.|(?:1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|\(\d{3}\) ?\d{3}[-. ]\d{4}|\b(?:tel(?:ephone)?|fax|email|contact us|zipcode|zip code|phone)\s*[:(]|\b(?:\d{3}-\d{2}-\d{4})\b|[0-9]{8,}',re.I)
weak=re.compile(r'\b(?:act|filings?|environmental|forward|information|disclosure|consolidated|interest|commission|government|reports?|annual|receivable|revenues?|activities|law|estimates|employees?|including|performance|securities|shareholders?|period|accounting|cautionary|pursuant|competitors|uncertaint\w*|discussion|december|statements?|unknown|obligation|competition|reference|provisions|contractual|rating|included|pages?|delaware|relating|dates?|method|exchange|agreement|authority|registered|director|personnel|conditions|capitalization|amounts|terms|requirement|legal|other|directors?|senior|officers?|trustee|registrants?|incorporated|incentive|incorporation|executive|wages?|compensation|titled|subsidiaries|companies|corporation|items?|sec|stock|corporate|pension|executives?|ceo|address|offices?|registrar|certified|notice|listed|current|quarter|taxes|laws|intangible|patents|discussed|subsequent|forth)\b',re.I)
noise=re.compile(r'(?i)\b(?:table of contents|risk factors|filing with|subject to|must comply|principal office|incorporated by reference|forward.looking|such as our|risk management|safe harbor|company website|united states securities|annual report|please refer|this form|trademarks?|new york stock|employment agreements?|compensation committee|operating results|competitive landscape|disclosures?|patent applications|exposure to)\b')
reject=re.compile(r'(?:[<>]|\\u00|\.zip\b|your request originates|(?:\d+[.\s/$%]){6,})',re.I)
def overlap(mat,i,j,terms,limit):
    a=slice(mat.indptr[i],mat.indptr[i+1]);b=slice(mat.indptr[j],mat.indptr[j+1])
    v,m,n=np.intersect1d(mat.indices[a],mat.indices[b],assume_unique=True,return_indices=True)
    product=mat.data[a][m]*mat.data[b][n]
    idx=np.argsort(-product,kind='stable')[:limit]
    return [(str(terms[v[o]]),float(product[o])) for o in idx if not weak.search(str(terms[v[o]])) and not contact.search(str(terms[v[o]]))]
@lru_cache(maxsize=32768)
def pattern(term):return re.compile(r'(?<![a-zA-Z0-9])'+re.escape(term)+r'(?![a-zA-Z0-9])')
def best_passage(i,key,acc):
    text=TEXT[i]; low=LOW[i]
    matches=pattern(key).finditer(low,0,56000)
    best=None
    for m in islice(matches,32):
        L=m.start();end=m.end()
        start=max(0,L-93)
        while start>0 and text[start-1]!=' ' and start<L:start+=1
        for x in ('. ','! ','? '):
            p=text.rfind(x,start,L)
            if p>=0 and L-p>19:start=p+2
        right=min(len(text),start+215)
        if right<=end+30:right=min(len(text),end+76)
        if right<len(text):
            k=text.rfind(' ',end+16,right)
            if k>0:right=k
        n=text.find('. ',end+23,right)
        if n>0 and n-start>=96:right=n+1
        x=text[start:right].strip()
        if (len(x)<75 or len(x)>280 or len(x.split())<11 or not pattern(key).search(x.lower())
            or contact.search(x) or reject.search(x) or max(len(tok) for tok in x.split())>44):continue
        qual=(1.15 if L<4600 else 0)+(1.5 if re.search(r'(?i)\b(?:we|our|provide|develop|manufacture|offer|operate|design|sell|serves|provides|serving|delivers|operates|focused)\b',x) else 0)
        qual+=.6*sum(int(t in x.lower()) for t in acc[:6] if t!=key)
        qual+=1.4*bool(goods.search(x))-4*bool(legal.search(x))
        qual-=3*int(bool(noise.search(x)))+.045*sum(c.isdigit() for c in x)+.4*min(3,x.count('|')+x.count('•'))
        qual+=.45*int(x.endswith('.'))+.25*int(x[0].isupper())
        qual-=2.25*int(bool(re.search(r'\b\w{17,}\b|\b(?:may not|if we are|are subject to|regulatory|testing requirements|stress test|press release|regulation|statutory)\b',x,re.I)))
        if not best or qual>best[0]:best=(qual,x)
        if qual>=3.72 and not re.search(r'[a-z][A-Z][a-z]{5,}',x):break
    return best[1] if best and best[0]>-1.4 else ''
def find_pair(i,j,W,B,words,bigrams):
    a=overlap(W,i,j,words,17);b=overlap(B,i,j,bigrams,10)
    candidates=sorted(a+[(p,s*1.45) for p,s in b],key=lambda v:-v[1])
    acc=[key for key,_ in candidates if len(key)>=3 or key in ('ai','ev','pc','vr','5g','ic')]
    if not acc:return None
    for z,key in enumerate(acc[:10]):
        u=best_passage(i,key,acc)
        if not u:continue
        v=best_passage(j,key,acc)
        if not v:continue
        hints=[key]
        for m in acc:
            if len(hints)==3:break
            if not any(m in k or k in m for k in hints) and pattern(m).search(LOW[i]) and pattern(m).search(LOW[j]):hints.append(m)
        assert u in TEXT[i] and v in TEXT[j] and not any(contact.search(kw) for kw in hints)
        return hints,u,v
    return None
def make():
    global TEXT,LOW
    names=json.loads((D/'extended.json').read_text());start=time.time()
    firms,TEXT,source_data=collect(names)
    W,B,words,bigrams,ranks=compute(firms,TEXT,source_data);LOW=[t.lower() for t in TEXT]
    print('EVIDENCE_START',round(time.time()-start))
    print('CORPUS_READY',len(firms),flush=True)
    hashes={f['c']:hashlib.sha256(t.encode()).hexdigest() for f,t in zip(firms,TEXT)}
    snapshot=hashlib.sha256((digest(D/'focus.py')+digest(Path(__file__))+digest(D/'peers.py')+digest(D/'extended.json')+str([(k,v['acc'],v['sec'],hashes[k]) for k,v in source_data.items()])).encode()).hexdigest()
    checkpoint=D/('excerpts-'+snapshot[:16]+'.json.gz')
    pair_cache={};allpeers={}; skipped=Counter()
    def save_phrases():
        tmp=checkpoint.with_suffix('.tmp')
        with gzip.open(tmp,'wt',compresslevel=2) as g:json.dump(by_acc,g,ensure_ascii=False)
        tmp.replace(checkpoint)
    by_acc={}
    if checkpoint.exists():
        with gzip.open(checkpoint,'rt') as g: by_acc=json.load(g)
    def resolve(i,j):
        p,q=sorted((i,j))
        k=(p,q)
        if k not in pair_cache:
            key=source_data[firms[p]['c']]['acc']+'~'+source_data[firms[q]['c']]['acc']
            entry=by_acc.get(key)
            if not entry or not all(isinstance(e,str) and not contact.search(e) for e in [*entry[0],*entry[1:]]):
                entry=find_pair(p,q,W,B,words,bigrams)
            elif entry[1] not in TEXT[p] or entry[2] not in TEXT[q]:
                entry=find_pair(p,q,W,B,words,bigrams)
            by_acc[key]=entry
            pair_cache[k]=entry
        x=pair_cache[k]
        if x and i==q:return x[0],x[2],x[1]
        return x
    for i,c in enumerate(firms):
        a=[]; top=ranks[i]
        for j,z,word,pair,head,ind in top:
            if len(a)==10:break
            e=resolve(i,j)
            if not e:skipped['weak_or_no_anchor']+=1;continue
            keys,u,v=e
            rc= firms[j]['c']
            assert rc!=c['c'] and not (rc in c['related']) and family(firms[j]['sic'])==family(c['sic'])
            assert math.isclose(z,word*.52+pair*.24+head*.14+ind,abs_tol=2e-7)
            a.append([rc,keys,u,v,[round(row*10000) for row in (word,pair,head,ind)]])
        assert len(set(v[0] for v in a))==len(a)
        if a:allpeers[str(c['c'])]=a
        if i%500==0:print('text',i,round(time.time()-start),dict(skipped))
    save_phrases()
    sig=snapshot[:12]
    parent=D/'worksets'/sig
    parent.mkdir(parents=True,exist_ok=True)
    buckets=defaultdict(dict)
    for i,k in enumerate(sorted(allpeers,key=int)):
        b=i//85;names[k]['bucket']=b
        buckets[b][k]=allpeers[k]
    for b,pack in buckets.items():
        save_bin(parent/('p'+str(b)+'.bin'),pack)
    meta=format_index(names,source_data,parent,allpeers,sig)
    example={}
    for cik in EXAMPLES:
        e=str(cik);entry=names[e];pe=allpeers.get(e,[])
        example[e]={'ticker':entry['sym'][:1],'date':source_data.get(cik,{}).get('date','-'),'industry':entry['sic'],'n':len(pe),'rank':[]}
        for k,keys,u,v,score in pe:
            r=names[str(k)]
            example[e]['rank'].append([r['sym'][:1],r['name'],r['sic'],keys,u,v,score])
        print('LIVE',entry['sym'][0], ' '.join((names[str(p[0])]['sym'] or ['-'])[0] for p in pe))
    put('examples.json',example)
    sizes=sum(p.stat().st_size for p in parent.glob('*.bin'))
    print('PACKS',sig,len(buckets),sizes,'in',round(time.time()-start),'s')
    (D/'candidate.txt').write_text(sig+'\n')
    print('MATERIALS_OK')
if __name__=='__main__':make()
