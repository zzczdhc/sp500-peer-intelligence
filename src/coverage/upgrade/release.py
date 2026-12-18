"""One two-source shortlist, with provenance and matched controls. Run only on existing NYU resources."""
import route as rt
from route import *
from corpus import getset
from mentions import lexicon,scan,securl
from collections import Counter,defaultdict
import re,struct
from datetime import date
base=here/'route'
dest=here/'release'
dest.mkdir(exist_ok=True)
tags=(*policy,'hybrid','mixed_classic','mixed_no_tree')
sha=lambda s:hashlib.sha256(s).hexdigest()
def evidence(y,asof):
    # Match on the original annual text and the same unambiguous company aliases.
    # Publish only dated SEC links and a compact matched extract for peers in the top 20.
    cache=here/f'proof-{y}.json.gz'
    if cache.exists():return {tuple(map(int,k.split(','))):v for k,v in load(cache).items()}
    match={}
    want={(int(q),int(p)) for q,ls in asof.items() for p in ls}
    for k in reversed(range(2021,y+1)):
        raw=pd.read_csv(FP/'tables'/f'present-{k}.csv')
        ls=defaultdict(dict)
        for r in raw.itertuples(index=False):
            if (r.from_cik,r.to_cik) in want and (r.from_cik,r.to_cik) not in match:ls[r.from_cik][r.to_cik]=r
        if not ls:continue
        d=getset(k);lex=lexicon(d);row={z['id']:z for z in d}
        for q,pairs in ls.items():
            b=row[q]
            for p,alias,token,snip in scan(b['text'],q,lex):
                if p not in pairs or (q,p) in match:continue
                r=pairs[p]
                assert securl(b)==r.source and b['filed']==r.date and r.date<=f'{y}-03-31'
                assert token in snip and snip in b['text'] and alias==r.alias
                acc=b['acc'].replace('-','')
                assert re.fullmatch('[0-9]{18}',acc)
                off=snip.index(token);left=max(0,min(off-80,len(snip)-185));right=min(len(snip),max(left+185,off+len(token)))
                bit=snip[left:right]
                assert token in bit
                compact=('…' if left else '')+bit+('…' if right<len(snip) else '')
                match[q,p]=[r.date,acc,token,compact]
    assert want==set(match),(len(want-set(match)),list(want-set(match))[:3])
    save(cache,{str(q)+','+str(p):v for (q,p),v in match.items()})
    return match
def screen_others(ids,known,i,m,allowed):
    """Recompute each view's rank within the actual universe."""
    jj=np.flatnonzero(allowed)
    jj=jj[jj!=i]
    votes=[]
    for tag in ('words','product_words','bge'):
        v=m[tag][i,jj]
        order=jj[np.lexsort((ids[jj],-v))]
        rank=np.full(len(ids),len(ids),int);rank[order]=np.arange(1,1+len(order))
        votes.append(rank)
    p=np.sort(np.array(votes),axis=0)[1]
    other=jj[~known[jj]]
    pool=other[np.lexsort((ids[other],p[other]))]
    return pool[:100],pool[100:],jj[known[jj]],votes
def source_order(ids,screen,raw,penalty):
    other,rest,named,_=screen
    other=other[np.lexsort((ids[other],-(raw[other]-penalty[other])))]
    named=named[np.lexsort((ids[named],-raw[named]))]
    lim=min(len(other),len(named))
    a,b=other[:lim],named[:lim]
    flip=(raw[b]>raw[a])|((raw[b]==raw[a])&(ids[b]<ids[a]))
    head=np.column_stack((np.where(flip,b,a),np.where(flip,a,b))).ravel()
    return np.concatenate((head,other[lim:],named[lim:],rest))
def buildmix(y):
    loaded=load(base/f'locked-{y}.json');assert loaded['ranks']==digest(base/f'ranks-{y}.npz')
    with np.load(base/f'ranks-{y}.npz') as z:c={k:z[k] for k in z.files}
    ids=c['ids'];n=len(ids)
    d,x,m,r=all_inputs(y);assert np.array_equal(ids,[z['id'] for z in d])
    human=study(y)['companies']
    sales=np.log([z['rev'] for z in human]);assets=np.log([z['assets'] for z in human])
    stored=pd.read_csv(out/f'peer-ids-{y}.csv.gz',float_precision='round_trip')
    assert np.array_equal(ids,stored['query'])
    lam=stored['lambda_scale'].to_numpy()
    h,age,names=memory_to(y)
    now=set(ids)
    eligible={q:h[q]&now for q in ids}
    prov=evidence(y,eligible)
    flag=np.isin(ids,c['eligible'])
    data={k:[] for k in tags[-3:]};sub={k+'_closed':[] for k in data}
    bits=[];audit=[];named_hits=Counter();proof=[]
    for i,q in enumerate(ids):
        known=np.isin(ids,list(eligible[q]));assert not known[i]
        dist=.5*(np.abs(sales-sales[i])+np.abs(assets-assets[i]));penalty=lam[i]*dist
        def raw(key):return m[key][i].astype('d')
        v=raw('focus_fit')
        protected=v-penalty;protected[i]=-np.inf
        seed=np.lexsort((ids,-protected))
        assert np.array_equal(ids[seed[:20]],c['protected'][i])
        assert np.array_equal(ids[r['focus_fit'][i]],c['focus_fit'][i])
        assert np.array_equal(ids[r['shipped'][i]],c['shipped'][i])
        screen=screen_others(ids,known,i,m,np.ones(n,bool))
        ordered=source_order(ids,screen,v,penalty)
        assert len(ordered)==n-1 and not (ordered==i).any() and (np.diff(np.sort(ordered))>0).all()
        assert set(ordered[:20]) <= (set(screen[0])|set(screen[2]))
        pos=ordered[:20];changes=[]
        for key in terms:
            counter=source_order(ids,screen,raw(key),penalty)
            rr=np.zeros(n,int);rr[counter]=np.arange(1,n)
            changes.append(rr[pos])
            if key=='focus_guard':no_lgb=counter
        old=raw('shipped');old[i]=-np.inf
        classic=np.lexsort((ids,-old))[:-1]
        assert np.array_equal(ids[classic[:20]],c['shipped'][i])
        mixed_old=source_order(ids,screen,old,np.zeros_like(penalty))
        if flag[i]:sm=screen_others(ids,known,i,m,flag)
        for key,arr in [('hybrid',ordered),('mixed_no_tree',no_lgb),('mixed_classic',mixed_old)]:
            data[key].append(ids[arr[:20]])
            if flag[i]:
                # Two streams on the industry-only candidate pool.
                rs=old if key=='mixed_classic' else raw('focus_guard') if key=='mixed_no_tree' else v
                subset=source_order(ids,sm,rs,np.zeros_like(penalty) if key=='mixed_classic' else penalty)
                sub[key+'_closed'].append(ids[subset[:20]])
        # Each item stores a public company index and 4 counterfactual ranks, with optional evidence inline.
        published=[]
        for k,j in enumerate(pos):
            e=[int(j),*[int(arr[k]) for arr in changes]]
            assert 1<=min(e[1:])<=max(e[1:])<n
            if known[j]:
                stamp,acc,name,quote=prov[q,ids[j]]
                assert stamp<=str(y)+'-03-31'
                e.extend([stamp,acc,name,quote])
                proof.append(dict(issuer=q,peer=ids[j],position=k+1,year=y,date=stamp,asof_name=name,
                    document=acc,filing=human[i]['name'],peer_name=human[j]['name']))
            e.append([int(x[j]) for x in screen[3]])
            published.append(e)
        named_hits[int(known[pos[:10]].sum())]+=1
        bits.append([int(q),published])
        audit.append(dict(q=q,ticker=human[i].get('ticker'),issuer=human[i]['name'],n_prior=int(known.sum()),
            h10=int(known[pos[:10]].sum()),changed=int(not np.array_equal(c['shipped'][i,:10],ids[pos[:10]])),
            old=' '.join(str(human[j].get('ticker') or ids[j]) for j in classic[:10]),
            new=' '.join(str(human[j].get('ticker') or ids[j])+('*' if known[j] else '') for j in pos[:10]),
            first5=' '.join(str(ids[j]) for j in pos[:5])))
    for key,v in {**data,**sub}.items():c[key]=np.asarray(v)
    mat=dest/f'ranks-{y}.npz'
    np.savez_compressed(mat,**c)
    pd.DataFrame(audit).to_csv(dest/f'cases-{y}.csv.gz',index=False)
    pd.DataFrame(proof).to_csv(dest/f'evidence-{y}.csv.gz',index=False)
    payload=dest/f'business{y%100}.txt'
    block=json.dumps(bits,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    payload.write_bytes(base64.b64encode(gzip.compress(block,compresslevel=9,mtime=0)))
    assert json.loads(gzip.decompress(base64.b64decode(payload.read_bytes())))==bits
    meta=dict(year=y,locked=loaded['ranks'],ranks=digest(mat),file=digest(payload),raw=sha(block),issuer_count=n,studied=digest(ASSETS/str(y)/'firms.bin'),
          prior_distribution=dict(named_hits),n_evidence=len(proof),source=digest(Path(__file__)),plan=digest(here/'release-plan.md'))
    save(dest/f'locked-{y}.json',meta)
    print('RELEASE SEALED',y,meta['file'],len(proof),payload.stat().st_size,flush=True)
def evalmix(y):
    rt.policy=tags;rt.u=dest;rt.run(y)
    raw=pd.read_csv(dest/f'comparison-{y}.csv')
    print(raw[(raw.base=='shipped')&(raw.metric=='recall10')&(raw.method=='hybrid')&raw.test.isin(['industry_all','incoming_new','later','historical_unnamed'])][['test','n','old','new','lower','upper']].round(4).to_string(index=False))
    # Matched 95% intervals for incremental scores, beyond retrieval from a disclosed list.
    q=pd.read_csv(dest/f'review-{y}.csv.gz')
    ind=pd.read_csv(FP/'tables'/f'queries-{y}.csv')
    labs=ind[ind.task=='industry_all'].set_index('q').cluster.to_dict()
    extra=[]
    for task,g in q.groupby('test'):
        g=g.sort_values('q')
        clusters=[str(labs[cid]) if task.startswith('industry') else str(cid) for cid in g.q]
        for cmp in ('lookup','mixed_classic','mixed_no_tree','pair','issuer','protected','focus_fit','shipped'):
            values={'shipped':(g[cmp]/g.n).to_numpy()[:,None],'hybrid':(g['hybrid']/g.n).to_numpy()[:,None]}
            extra+=stats(task,['recall10'],values,clusters,y,dict(base=cmp,links=int(g.n.sum())))
    pd.DataFrame(extra).to_csv(dest/f'additional-{y}.csv',index=False)
    with np.load(dest/f'ranks-{y}.npz') as f:c={k:f[k] for k in f.files}
    ids=c['ids'];index={int(q):i for i,q in enumerate(ids)};N=len(ids)
    d=study(y)['companies']
    s=np.log([z['rev'] for z in d]);a=np.log([z['assets'] for z in d]);m=np.array([z['margin'] for z in d],float)
    ok=~np.isin(ids,DEMO)
    sweep=[];ledger=[]
    for k in kset:
        vals={};sm={};marg={};detail={}
        for tag in tags:
            j=np.asarray([[index[v] for v in row[:k]] for row in c[tag]])
            b=np.abs(s[:,None]-s[j]);w=np.abs(a[:,None]-a[j]);gap=.5*(b+w)
            gross=np.maximum(b,w)
            follow=m[j];cnt=np.isfinite(follow).sum(1)
            med=pd.DataFrame(follow).median(axis=1).to_numpy()
            err=np.abs(m-med);err[cnt<math.ceil(k*.5)]=np.nan
            sm[tag]=np.column_stack([gap.mean(1),(gross<=np.log(3)).mean(1),(gross>np.log(10)).mean(1),cnt/k])
            marg[tag]=np.column_stack([err,np.minimum(err,100),err<=5])
            detail[tag]=(cnt,med,err)
        paired=ok & np.logical_and.reduce([np.isfinite(marg[t][:,0]) for t in ('shipped','hybrid')])
        sweep+=stats('size'+str(k),['mean_distance','both3','either10','margin_coverage'],{t:v[ok] for t,v in sm.items()},ids[ok],y)
        for baseline in ['shipped','lookup','mixed_classic','mixed_no_tree']:
            common=ok & np.isfinite(marg[baseline][:,0])&np.isfinite(marg['hybrid'][:,0])
            v={'shipped':marg[baseline][common],'hybrid':marg['hybrid'][common]}
            res=stats('margin'+str(k),['absolute_error_pp','capped100_pp','within5pp'],v,ids[common],y,dict(base=baseline))
            for z in res:
                if z['metric']=='absolute_error_pp':
                    z['med_old']=np.median(v['shipped'][:,0]);z['med_new']=np.median(v['hybrid'][:,0])
            sweep+=res
        if k==10:
            for i in range(N):
                item=dict(issuer=ids[i],eligible=int(paired[i]),focal_margin=m[i])
                for t in ['shipped','hybrid','mixed_classic','lookup']:
                    item[t+'_gap']=sm[t][i,0];item[t+'_large']=sm[t][i,2];item[t+'_covered']=int(detail[t][0][i])
                    item[t+'_median']=detail[t][1][i];item[t+'_error']=detail[t][2][i]
                ledger.append(item)
    pd.DataFrame(sweep).to_csv(dest/f'financials-{y}.csv',index=False)
    pd.DataFrame(ledger).to_csv(dest/f'margin-ledger-{y}.csv.gz',index=False)
def finish():
    files=[here/'release-plan.md',here/'release.py']+sorted(p for p in dest.glob('*') if p.is_file() and p.name!='checksums.json')
    save(dest/'checksums.json',{str(p.relative_to(here)):digest(p) for p in files})
    z=here.parent/'azalea-release-01.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
        for p in files+[dest/'checksums.json']:f.write(p,str(p.relative_to(here)))
    print('RELEASE COMPLETE',digest(z),flush=True)
if __name__=='__main__':
    print('RELEASE',os.environ['SLURM_JOB_ID'],digest(here/'release-plan.md'))
    if 'eval' not in sys.argv:
        for year in [2025,2026]:buildmix(year);gc.collect()
    for year in [2025,2026]:evalmix(year);gc.collect()
    finish()

