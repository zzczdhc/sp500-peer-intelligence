"""Time-safe disclosure routing. Run within the pre-existing research checkout in a Slurm allocation only."""
import os
assert os.getenv('SLURM_JOB_ID') and __debug__
from check import *
from bench import roster
from collections import defaultdict
FP=Path('coverage/pu')
u=here/'route'
u.mkdir(exist_ok=True)
policy=('shipped','focus_fit','protected','issuer','pair','lookup')
def memory_to(y):
    history=defaultdict(set)
    periods=defaultdict(int)
    candidates=defaultdict(set)
    for yr in range(2021,y+1):
        current=pd.read_csv(FP/'tables'/f'present-{yr}.csv')
        assert current.date.max()<=f'{yr}-03-31'
        for cid in pd.read_csv(FP/'intermediate'/f'index-{yr}.csv').id:periods[cid]+=1
        for row in current.itertuples(index=False):history[row.from_cik].add(row.to_cik)
        # Only as-of alias presence, never next-eligible or future links.
        for a,b in load(FP/'intermediate'/f'links-{yr}.json.gz')['current_name']:candidates[a].add(b)
    return history,periods,candidates
def build(y):
    keys=load(out/f'seal-{y}.json')
    assert keys['scores']==digest(out/f'scores-{y}.npz')
    with np.load(out/f'scores-{y}.npz') as z:c={k:z[k] for k in z.files}
    ids=c['ids'];N=len(ids)
    d,x,m,r=all_inputs(y)
    assert list(ids)==[z['id'] for z in d]
    assert np.array_equal(c['focus_fit'],ids[r['focus_fit']])
    assert np.array_equal(c['shipped'],ids[r['shipped']])
    h,age,names=memory_to(y)
    asof=study(y)['companies']
    sub=set(map(int,c['eligible']));in_sub=np.isin(ids,c['eligible'])
    lists={t:[] for t in ('issuer','pair','lookup')}
    closed={t+'_closed':[] for t in lists}
    counts=[]
    for i,cid in enumerate(ids):
        is_known=np.isin(ids,list(h[cid]))
        assert not is_known[i]
        has=bool(h[cid])
        # Retain the supplied classic top 20 verbatim even if a tie in a score reconstruction differs.
        def full(tag):
            value=m[tag][i].copy()
            value[i]=-np.inf
            order=np.lexsort((ids,-value))[:-1]
            assert i not in order
            first=r[tag][i]
            if not np.array_equal(first,order[:20]):
                order=np.r_[first,order[~np.isin(order,first)]]
            rank=np.empty(N,dtype=int);rank[i]=N;rank[order]=np.arange(1,N)
            return rank
        b=full('shipped');g=full('focus_fit')
        row={'issuer':np.argsort(g if has else b),'pair':np.lexsort((ids,np.where(is_known,g,b))),
            'lookup':np.lexsort((b,~is_known))}
        for key,ix in row.items():
            assert ix[-1]==i and len(ix)==len(set(ix))
            lists[key].append(ids[ix[:20]])
            if int(cid) in sub:closed[key+'_closed'].append(ids[ix[in_sub[ix]][:20]])
        counts.append(dict(query=cid,name=asof[i]['name'],ticker=asof[i].get('ticker'),years=age[cid],
            has_list=int(has),named=len(h[cid]),eligible=int(is_known.sum()),
            in_classic=int((b[is_known]<=10).sum()),
            in_enhanced=int((g[is_known]<=10).sum()),in_pair=int(is_known[row['pair'][:10]].sum())))
    for tag,arr in {**lists,**closed}.items():c[tag]=np.asarray(arr)
    for t in policy:
        assert c[t].shape==(N,20) and np.isin(c[t],ids).all()
        assert not (c[t]==ids[:,None]).any() and (np.diff(np.sort(c[t],axis=1),axis=1)>0).all()
        assert not (c[t+'_closed']==c['eligible'][:,None]).any()
    info=pd.DataFrame(counts)
    info.to_csv(u/f'history-{y}.csv',index=False)
    assert np.array_equal(c['issuer'],np.where(info.has_list.to_numpy()[:,None],c['focus_fit'],c['shipped']))
    p=u/f'ranks-{y}.npz'
    np.savez_compressed(p,**{k:a for k,a in c.items() if k in policy or k.split('_closed')[0] in policy or k in ('ids','eligible')})
    save(u/f'locked-{y}.json',dict(snapshot=y,coverage=int(info.has_list.sum()),n=N,ranks=digest(p),plan=digest(here/'route-plan.md'),code=digest(Path(__file__))))
    print('SEALED ROUTES',y,int(info.has_list.sum()),N,digest(p),flush=True)
def controls(y,t,ids,rows):
    rows=pd.DataFrame(rows)
    for k in kset:
        vals={}
        for tag in policy:
            j=t[tag][:,:k]
            ss=np.array([z['rev'] for z in study(y)['companies']],float);aa=np.array([z['assets'] for z in study(y)['companies']],float)
            s=np.log(ss);a=np.log(aa)
            gaps=np.abs(s[:,None]-s[j]);gapa=np.abs(a[:,None]-a[j]);worst=np.maximum(gaps,gapa)
            margin=np.array([z['margin'] for z in study(y)['companies']],float)
            pv=margin[j];mid=pd.DataFrame(pv).median(axis=1).to_numpy()
            err=np.abs(margin-mid);err[np.isfinite(pv).sum(1)<math.ceil(.5*k)]=np.nan
            vals[tag]=np.column_stack([.5*(gaps+gapa).mean(1),(worst<=np.log(3)).mean(1),(worst>np.log(10)).mean(1),
                gaps.mean(1),gapa.mean(1),err])
        ok=~np.isin(ids,DEMO)
        valid=ok & np.logical_and.reduce([np.isfinite(x[:,-1]) for x in vals.values()])
        for tag,v in vals.items():
            e=v[valid,5]
            rows.loc[len(rows)]=[y,tag,k,int(ok.sum()),int(valid.sum()),np.exp(v[ok,0].mean()),v[ok,1].mean(),v[ok,2].mean(),
               np.exp(v[ok,3].mean()),np.exp(v[ok,4].mean()),e.mean(),np.median(e),np.mean(e<=5)]
    rows.to_csv(u/f'scale-margin-{y}.csv',index=False)
def run(y):
    h,age,names=memory_to(y)
    p=u/f'ranks-{y}.npz'
    assert load(u/f'locked-{y}.json')['ranks']==digest(p)
    with np.load(p) as z:c={k:z[k] for k in z.files}
    ids=c['ids'];idx={int(v):i for i,v in enumerate(ids)};idxC={int(v):i for i,v in enumerate(c['eligible'])}
    firm=study(y)['companies']
    ix={tag:np.asarray([[idx[int(j)] for j in line] for line in c[tag]]) for tag in policy}
    controls(y,ix,ids,pd.DataFrame(columns='year method k n margin_n factor both3 either10 sales assets mae median within5'.split()))
    raw=pd.read_csv(FP/'tables'/f'queries-{y}.csv',dtype={'peers':str,'cluster':str})
    tests=defaultdict(list)
    for z in raw.itertuples(index=False):
        if z.task not in ('industry_all','industry','industry_silent','industry_silent_all','later','later_new','incoming_new','incoming_no_list','later_cold'):continue
        assert z.q not in DEMO
        refs=set(map(int,z.peers.split()))
        def add(task,rel):
            if rel:tests[task].append((z.q,z.cluster,rel,z.scope=='restricted'))
        add(z.task,refs)
        if z.task=='later':
            add('historical_named',refs&h[z.q])
            add('historical_unnamed',refs-h[z.q])
            add('historical_absent_alias',refs-names[z.q]-h[z.q])
            add('issuer_prior' if h[z.q] else 'issuer_no_history',refs)
            if age[z.q]>=3:
                add('absent_three_plus',refs-names[z.q]-h[z.q])
                if not h[z.q]:add('issuer_none_three_plus',refs)
        if z.task in ('industry_all','incoming_new'):
            add(z.task+('_has_history' if h[z.q] else '_no_history'),refs)
    results=[];cases=[];RANK=['hits1','hits3','hits5','hits10','hits20','map5','hit10','recall1','recall3','recall5','recall10','recall20']
    for key,items in tests.items():
        if not items:continue
        records={tag:[] for tag in policy}
        for cid,cluster,refs,closed in sorted(items):
            fields=dict(q=cid,company=firm[idx[cid]]['name'],ticker=firm[idx[cid]].get('ticker'),test=key,n=len(refs),
                positives=' '.join(map(str,sorted(refs))),years=age[cid],history=int(bool(h[cid])))
            at=idxC if closed else idx
            for tag in policy:
                order=c[tag+('_closed' if closed else '')][at[cid]]
                hits=np.isin(order,list(refs)).astype(int).cumsum()
                k=[0,2,4,9,19];ap=assess_order(order,refs)[0]
                records[tag].append([*hits[k],ap,int(hits[9]>0),*(hits[k]/len(refs))])
                fields[tag]=int(hits[9]);fields[tag+'_hits']=' '.join(map(str,[p for p in order[:10] if p in refs]))
            cases.append(fields)
        cl=[x[1] for x in sorted(items)]
        values={k:np.array(v) for k,v in records.items()}
        extra=dict(links=sum(len(x[2]) for x in items))
        for base in ('shipped','focus_fit','protected'):
            if base!='shipped' and key not in ['later','historical_named','historical_unnamed','historical_absent_alias','industry_all','incoming_new','issuer_no_history','later_new']:continue
            adjusted={k:vs for k,vs in values.items() if k!=base}
            if base!='shipped':adjusted['classic']=adjusted.pop('shipped')
            adjusted['shipped']=values[base]
            for rec in stats(key,RANK,adjusted,cl,y,extra):
                if rec['method']=='classic':rec['method']='shipped'
                rec['base']=base;results.append(rec)
    df=pd.DataFrame(results)
    df.to_csv(u/f'comparison-{y}.csv',index=False)
    pd.DataFrame(cases).to_csv(u/f'review-{y}.csv.gz',index=False)
    print(df.loc[(df.metric=='recall10')&(df.test=='later')&(df.base=='shipped'),['method','n','old','new','delta','lower','upper']].round(4).to_string(index=False))
    for row in pd.read_csv(out/f'paired-{y}.csv').itertuples():
        if row.test not in ('later','later_new','incoming_new','industry_all','industry') or row.method not in policy or row.metric not in RANK:continue
        res=df[(df.base=='shipped')&(df.metric==row.metric)&(df.test==row.test)&(df.method==row.method)].iloc[0]
        assert max(abs(res.old-row.old),abs(res.new-row.new))<1e-9,(row.metric,row.test,row.method)
def save_route():
    files=[here/'route-plan.md',here/'route.py']+sorted(p for p in u.glob('*') if p.is_file() and p.name!='checksums.json')
    save(u/'checksums.json',{str(p.relative_to(here)):digest(p) for p in files})
    z=here.parent/'azalea-routes-01.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
        for p in files+[u/'checksums.json']:f.write(p,str(p.relative_to(here)))
    print('ROUTE COMPLETE',digest(z))
if __name__=='__main__':
    print('ROUTE',os.getenv('SLURM_JOB_ID'),digest(here/'route-plan.md'))
    if 'eval' not in sys.argv:
        for y in (2025,2026):build(y);gc.collect()
    for y in (2025,2026):run(y);gc.collect()
    save_route()
