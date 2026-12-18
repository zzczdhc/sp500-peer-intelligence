"""Paired relevance diagnostics. The scores, labels, and release selections are separate.
Only labels that can be recovered from the evaluation-time candidate pool are counted.
"""
from pool import *
import itertools,hashlib
from collections import Counter,defaultdict
import csv
def assess_order(order,positive,k=5):
    seq=list(map(int,order[:10]))
    assert len(set(seq))==len(seq) and len(positive)>0
    hits=np.array([int(j in positive) for j in seq]+[0]*(10-len(seq)),dtype=int)
    n=len(positive);c=hits.cumsum()
    return (np.sum(c[:k]*hits[:k]/np.arange(1,k+1))/min(k,n),int(hits[0]),int(c[4]>0),int(c[4]),float(c[4]/n),int(c[9]),float(c[9]/n),int(c[9]>0),len(seq[:5]))
FIELD=['map5','top1','hit5','hits5','recall5','hits10','recall10','hit10','listed5']
def roster(year):
    p=CACHE/f'industry-{year}.csv';info=load(CACHE/f'industry-{year}.json')
    assert info['digest']==digest(p)
    rows=defaultdict(set)
    for x in csv.DictReader(p.open(encoding='utf-8-sig')):
        if x['GICS Sub-Industry'] and x['GICS Sector']:
            rows[int(x['CIK'])].add((x['GICS Sector'].strip(),x['GICS Sub-Industry'].strip()))
    return {k:list(v)[0] for k,v in rows.items() if len(v)==1},info
def common(year,d,m,r,add):
    ref,meta=roster(year);ids=np.array([z['id'] for z in d])
    cohort=np.flatnonzero(np.isin(ids,list(ref)));positive=defaultdict(set)
    for i in cohort:positive[ref[ids[i]][1]].add(i)
    print('COVER',year,'reference',len(ref),'intersection',len(cohort),'with peers',sum(len(a) for a in positive.values() if len(a)>1),'groups',len(positive))
    for i in cohort:
        if ids[i] in DEMO:continue
        sector,sub=ref[ids[i]];pp=positive[sub]-{i}
        if not pp:continue
        for method,a in r.items():
            add(i,'industry_all',sub,pp,method,a[i])
        if year!='latest':
            idx=cohort[cohort!=i]
            for method,a in m.items():
                row=a[i,idx]
                seq=idx[np.lexsort((ids[idx],-row))[:10]]
                add(i,'industry_closed',sub,pp,method,seq)
def mentions(year,d,r,add):
    p=R/f'mentions-{year}.csv'
    if not p.exists():
        print('Missing mentions',year);return
    t=pd.read_csv(p)
    idx={z['id']:i for i,z in enumerate(d)}
    t=t.loc[~t['query'].isin(DEMO)]
    outputs=[]
    for test,w in [('disclosed_all',t),('disclosed_new',t[t.mentioned_before==0]),('disclosed_not_previously_listed',t[t.previously_declared==0])]:
        for query,z in w.groupby('query'):
            i=idx[query];pp=set(map(idx.get,z.candidate))
            assert None not in pp and i not in pp
            for method,a in r.items():add(i,test,str(query),pp,method,a[i])
        print(test,year,len(w),w['query'].nunique())
    for s in t.itertuples(index=False):
        i,j=idx[s.query],idx[s.candidate]
        a=s._asdict()
        for tag,order in r.items():
            loc=np.flatnonzero(np.array(order[i][:10])==j)
            a['rank10_'+tag]=int(loc[0]+1) if len(loc) else ''
        outputs.append(a)
    pd.DataFrame(outputs).to_csv(R/f'mention_checks-{year}.csv',index=False)
def test_all():
    p={1,2}
    assert assess_order([1,3,2,4],p)==((1+2/3)/2,1,1,2,1,2,1,1,4)
    assert assess_order([],{3})==(0,0,0,0,0,0,0,0,0)
    assert assess_order([2,4,3,5,6,7],{1,2,3,4,5,6,7})[0]==1.
def bootstrap(A,cluster,iters=4000,seed=15679):
    # One query per issuer. Keep members of an industry together in the industry diagnostic.
    un,c=np.unique(np.array(cluster).astype(str),return_inverse=True)
    c=c.reshape(-1);g=len(un)
    if g<2:return np.array([[np.nan]*A.shape[1]]*2)
    sums=np.zeros((g,A.shape[1]),float);np.add.at(sums,c,A)
    sizes=np.bincount(c)
    rnd=np.random.default_rng(seed)
    w=rnd.multinomial(g,np.ones(g)/g,size=iters)
    t=(w@sums)/(w@sizes)[:,None]
    return np.percentile(t,[2.5,97.5],axis=0)
def export_summary(t,y,refs=('shipped','words','bge')):
    overall=[];paired=[]
    for name,b in t.groupby('test'):
        by={k:a.sort_values('issuer') for k,a in b.groupby('method')}
        for k,v in by.items():
            assert v.issuer.is_unique
            item=dict(year=y,test=name,method=k,n=len(v),clusters=v.cluster.nunique(),positives=int(v.n_refs.sum()))
            overall.append({**item,**v[FIELD].mean().to_dict(),'pooled_recall5':v.hits5.sum()/v.n_refs.sum(),'pooled_recall10':v.hits10.sum()/v.n_refs.sum()})
        for ref in refs:
            if ref not in by:continue
            base=by[ref];names=[k for k in by if k!=ref];u=[]
            for k in names:
                v=by[k];assert np.array_equal(v.issuer,base.issuer)
                u.append(v[FIELD].to_numpy()-base[FIELD].to_numpy())
            if not len(u):continue
            a=np.hstack(u)
            lim=bootstrap(a,base.cluster.to_numpy())
            for j,(key,col) in enumerate(itertools.product(names,FIELD)):
                v=a[:,j];code=np.sign(v)
                paired.append(dict(year=y,test=name,method=key,base=ref,metric=col,n=len(v),delta=v.mean(),lower=lim[0,j],upper=lim[1,j],better=int((v>0).sum()),flat=int((v==0).sum()),worse=int((v<0).sum())))
    agg=pd.DataFrame(overall);paired=pd.DataFrame(paired)
    agg.to_csv(R/f'summary-{y}.csv',index=False);paired.to_csv(R/f'paired-{y}.csv',index=False)
    return agg,paired
def report(agg,paired,y,show=('shipped','words','bge','product','blend','balanced','tempered','product_nosic','sic_size','damped','asym','named','balanced_nosic','lex_named')):
    for test in ['industry_closed','industry_all','disclosed_all','disclosed_new']:
        w=agg.loc[agg.test.eq(test)&agg.method.isin(show)]
        if not len(w):continue
        print('TABLE',y,test,w.n.iloc[0],w.positives.iloc[0], 'MAP@5 / Top1 / any5 / hits5 / Recall5 / Recall10')
        for t in w.itertuples():
            print('  ',t.method,' '.join('%0.4f'%v for v in [t.map5,t.top1,t.hit5,t.hits5,t.recall5,t.recall10]))
    key=paired.loc[(paired.base=='shipped')&paired.method.isin(['product','blend','balanced','tempered','named'])&(
        ((paired.test=='industry_closed') & (paired.metric=='map5'))|((paired.test=='industry_all') & (paired.metric=='hits5'))|
        ((paired.test=='disclosed_all') & (paired.metric=='recall5')))]
    for o in key.itertuples():print('DIFF',y,o.test,o.method,o.metric,*['%.4f'%v for v in [o.delta,o.lower,o.upper]])
def bench(y,d,m,r,refs=('shipped','words','bge')):
    rows=[];ids=[s['id'] for s in d]
    def add(i,test,cluster,pp,k,a):
        assert i not in a and i not in pp and ids[i] not in DEMO
        rows.append([y,test,ids[i],d[i]['ticker'],cluster,len(pp),k,*assess_order(a,pp)])
    common(y,d,m,r,add)
    if y!='latest':mentions(y,d,r,add)
    z=pd.DataFrame(rows,columns=['year','test','issuer','ticker','cluster','n_refs','method']+FIELD)
    z.to_csv(R/f'queries-{y}.csv',index=False)
    return export_summary(z,y,refs)
def run(y):
    test_all()
    d,x,m,r=compute(y)
    examples(y,d,r)
    agg,paired=bench(y,d,m,r)
    report(agg,paired,y)
    save(CACHE/f'orders-{y}.json.gz',{k:{z['id']:[d[j]['id'] for j in a[i][:10]] for i,z in enumerate(d)} for k,a in r.items()})
    print('COMPLETE',y)
if __name__=='__main__':
    for v in sys.argv[1:]:
        run(int(v) if v!='latest' else 'latest')
        gc.collect()
