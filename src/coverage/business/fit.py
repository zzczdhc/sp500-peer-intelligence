"""Additional historical retrieval trial, independent of industry evaluation labels.
Only scalar pair comparisons enter this learner. No CIK, name tokens, sector names,
disclosure matching, market variables, fund portfolios or pay data enter its features.
"""
from bench import *
from scipy.special import expit
import lightgbm as lgb
OUT=P/'trial'
OUT.mkdir(exist_ok=True)
MODEL=OUT/'historical.lgb'
ENCODING='pair-2021-23-model-a'
def matrices_for_learning(y,d,x,m):
    v={k:m[k] for k in ['words','bge','product_words']}
    for k in ['phrases','risk','mda']:v[k]=np.load(HERE/'repr'/f'{y}_{k}.npy',mmap_mode='r')
    v['intro']=(x[1]@x[1].T).toarray()
    v['product_phrase']=(x[2]@x[2].T).toarray()
    for k in ('words','bge','product_words','risk','phrases','intro'):
        q=v[k];h=q.copy();np.fill_diagonal(h,-np.inf)
        a=np.partition(h,-8,axis=1)[:,-8:];mu=a.mean(axis=1)
        v[k+'_q']=q-mu[:,None]
        v[k+'_c']=q-mu[None,:]
    s=np.asarray([int(z['sic']) for z in d])
    v['same4']=(s[:,None]==s).astype('f')
    v['same3']=(s[:,None]//10==s//10).astype('f')
    v['same2']=(s[:,None]//100==s//100).astype('f')
    for key in ['sales','assets']:
        col=np.array([z[key] for z in d],dtype='f')
        v['delta_'+key]=np.clip(col-col[:,None],-7.,7.)
        v['distance_'+key]=abs(v['delta_'+key])
    leverage=np.array([z['sales']-z['assets'] for z in d],'f')
    v['asset_turnover_dist']=np.minimum(abs(leverage[:,None]-leverage),4.)
    return v
def training_rows(y,d,m,v):
    addresses={r['id']:i for i,r in enumerate(d)}
    ids=np.array(list(addresses))
    lab=pd.read_csv(R/f'mentions-{y}.csv')
    assert lab['filed'].min()>f'{y}-03-31' and lab['filed'].max()<=f'{y+1}-03-31'
    lab=lab.loc[~lab['query'].isin(DEMO)&~lab.candidate.isin(DEMO)].copy()
    masks=~np.isin(ids,DEMO)
    rows=[];target=[];weights=[];groups=[]
    rnd=np.random.default_rng(594+y)
    for cid,t in lab.groupby('query'):
        i=addresses[cid]
        pos=np.array([addresses[k] for k in t.candidate])
        pool=set(pos)
        for key in ('words','product','damped','bge','shipped'):
            top=np.argpartition(-m[key][i],90)[:90]
            pool.update(top)
        pool.update(rnd.choice(len(d),120,replace=False))
        jj=np.array([p for p in sorted(pool) if masks[p] and p!=i])
        labels=np.isin(jj,pos)
        assert labels.sum()==len(pos) and masks[i]
        rows.append(np.column_stack([a[i,jj] for a in v.values()]))
        target.extend(labels)
        weights.extend(np.where(labels,10./np.sqrt(len(pos)),1.0))
        groups.append(len(jj))
    print('training inputs',y,len(groups),sum(target),len(target))
    return np.vstack(rows),np.array(target),np.array(weights,'f'),np.array(groups),list(v)
def train_year(y):
    p=OUT/(ENCODING+str(y)+'.npz')
    if not p.exists():
        d=getset(y);x=field_cache(d,y)
        m=scores(d,x);m.update(fixed(d,y))
        from candidates import more
        m=more(y,d,m,np.zeros((len(d),len(d)),dtype='u1'))
        v=matrices_for_learning(y,d,x,m)
        X,Y,W,g,names=training_rows(y,d,m,v)
        np.savez_compressed(p,X=X,Y=Y,W=W,g=g,names=names)
    with np.load(p) as src:return {n:src[n] for n in src.files}
def train():
    tables=[train_year(y) for y in (2021,2022,2023)]
    names=list(tables[0]['names'].astype(str))
    assert all(list(z['names'])==names for z in tables)
    assert len(set(names))==len(names)
    X,Y,W,g=[np.concatenate([a[k] for a in tables]) for k in ['X','Y','W','g']]
    assert len(g)>760 and Y.sum()>1700 and X.shape==(len(Y),len(names)) and g.sum()==len(Y)
    weights=(W/W.mean()).astype('f')
    dataset=lgb.Dataset(X,label=Y.astype(int),weight=weights,feature_name=names)
    config=dict(objective='binary',learning_rate=.075,num_leaves=12,max_depth=5,min_data_in_leaf=150,
      feature_fraction=.85,lambda_l2=8.0,seed=1069,deterministic=True,force_col_wise=True,num_threads=3,
      verbosity=-1,max_bin=84)
    fit=lgb.train(config,dataset,num_boost_round=90)
    fit.save_model(str(MODEL))
    sums=dict(sorted(zip(names,list(map(float,fit.feature_importance('gain')))),key=lambda t:-t[1]))
    save(OUT/'fit.json',dict(years=[2021,2022,2023],queries=len(g),positives=int(Y.sum()),pairs=len(Y),features=names,
       features_count=len(names),artifacts=[digest(OUT/(ENCODING+str(y)+'.npz')) for y in (2021,2022,2023)],
       model=digest(MODEL),entry=digest(Path(__file__)),config=config,rounds=fit.current_iteration(),gain=sums))
    print('trained',len(g),Y.sum(),len(Y),len(names),list(sums)[:10],digest(MODEL))
def predict(y,d,x,m):
    assert y in (2024,2025,2026)
    spec=load(OUT/'fit.json')
    assert digest(MODEL)==spec['model'] and max(spec['years'])<y
    p=OUT/f'learn-{y}-{spec["model"][:9]}.npz'
    if p.is_file():
        with np.load(p) as z:
            assert np.array_equal(z['cik'],[a['id'] for a in d])
            return z['score']
    learner=lgb.Booster(model_file=str(MODEL))
    v=matrices_for_learning(y,d,x,m)
    assert list(v)==learner.feature_name()==spec['features']
    n=len(d);b=np.empty((n,n),'f')
    for i in range(0,n,72):
        j=min(n,i+72)
        X=np.column_stack([a[i:j].ravel() for a in v.values()])
        b[i:j]=learner.predict(X,raw_score=True,num_threads=3).reshape(j-i,n)
    np.savez_compressed(p,cik=[a['id'] for a in d],score=b)
    return b
def learned(y,d,x,m,r):
    a=predict(y,d,x,m)
    # The fitted model optimizes named competition. Limit its influence on the general search.
    m['learned']=a
    m['rerank']=m['damped']+.036*a
    m['combined']=m['balanced']+.019*a
    m['factor']=m['blend']+.030*a
    m['lexlearner']=m['words']+.028*a
    ids=np.asarray([z['id'] for z in d])
    for key in ('learned','rerank','combined','factor','lexlearner'):
        r[key]=sorted_rows(m[key],ids)
    return m,r
def examine(y):
    d,x,m,r=compute(y)
    m,r=learned(y,d,x,m,r)
    agg,paired=bench(y,d,m,r)
    show=['shipped','words','bge','damped','balanced','blend','learned','rerank','combined','factor','lexlearner']
    for test in ['industry_closed','industry_all','disclosed_all','disclosed_new']:
        b=agg[agg.test.eq(test)].set_index('method')
        if len(b):print('RESULT',y,test,len(b),b.n.iloc[0],*(s+' '+str(round(b.loc[s,'map5' if test=='industry_closed' else 'hits5' if test=='industry_all' else 'recall5'],4)) for s in show))
    for i,z in enumerate(d):
        if z['id'] in DEMO:
            for k in ['learned','rerank','factor','combined','damped']:
                print('CASE',y,k,z['id'],' '.join([str((d[j]['ticker'] or d[j]['name'][:12]).split(' ')[0]) for j in r[k][i][:10]]))
    save(CACHE/f'orders-{y}.json.gz',{k:{z['id']:[d[j]['id'] for j in a[i][:10]] for i,z in enumerate(d)} for k,a in r.items()})
    print('FINISHED',y)
if __name__=='__main__':
    for key in sys.argv[1:]:
        if key=='fit':train()
        else:examine(int(key))
        gc.collect()
