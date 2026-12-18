"""NYU only. Replay two fixed research snapshots and compare to live v6. No fit."""
import os,sys,gc,hashlib,zipfile,math,base64
from pathlib import Path
assert os.getenv('SLURM_JOB_ID') and __debug__
sys.path[:0]=['coverage/business','coverage','.', 'coverage/pu']
from finalists import all_inputs
from corpus import study,prior,load,save,CACHE,P,DEMO,R,digest,ASSETS
from bench import bootstrap,assess_order,FIELD
import pandas as pd
import numpy as np
import csv,json,gzip
here=Path(__file__).parent
out=here/'results'
out.mkdir(exist_ok=True)
kset=(5,10,20)
methods=('shipped','focus_fit','protected')
terms=['focus_guard','focus_fit_nobge_term','focus_fit_nosic_bonus','focus_fit_noscale_penalty']
def protect(raw,dist,ids,old):
    n=len(ids);lam=np.zeros(n);keep=np.zeros((n,20),int);ii=np.asarray(kset)-1
    for i in range(n):
        b=dist[i]
        limits=b[old[i]].cumsum()[ii]
        v=raw[i].astype('d').copy()
        v[i]=-np.inf
        def solve(c):
            vals=v-c*b
            a=np.argpartition(-vals,19)[:20]
            if np.count_nonzero(vals>=vals[a].min())>20:a=np.arange(n)
            pp=a[np.lexsort((ids[a],-vals[a]))[:20]]
            return (b[pp].cumsum()[ii]<=limits+1.e-10).all(),pp
        ok,p=solve(0.)
        if not ok:
            lo=0.;hi=1.
            while not solve(hi)[0]:
                hi*=2
                assert hi<=1.e8
            for _ in range(24):
                mid=.5*(lo+hi)
                if solve(mid)[0]:hi=mid
                else:lo=mid
            ok,p=solve(hi)
            lam[i]=hi
        assert ok
        keep[i]=p
    return keep,lam
def export(y,ids,m,r,dist,coef,key):
    # Array of uint16 [query index, top20 peers, 4 ranks per peer].
    # Re-evaluate each counterfactual holding the size surcharge fixed.
    n=len(ids);data=np.empty((n,101),dtype='<u2');assert n<65536
    for i in range(n):
        a=r[key][i]
        data[i,0]=i;data[i,1:21]=a
        for z,t in enumerate([key]+terms):
            s=m['focus_fit' if t=='protected' else t][i].astype('d')-coef[i]*dist[i]
            s[i]=-np.inf
            order=np.lexsort((ids,-s))
            assert i==order[-1]
            if not z:
                assert np.array_equal(order[:20],a)
                continue
            inv=np.empty(n,int);inv[order]=np.arange(1,1+n)
            data[i,20+z::4]=inv[a]
    b=gzip.compress(data.tobytes(),compresslevel=9,mtime=0)
    (out/f'{key}-{y}.txt').write_bytes(base64.b64encode(b))
def stats(label,names,values,cluster,y,extra=None):
    base=values['shipped'];records=[]
    for m in [k for k in values if k!='shipped']:
        v=values[m]
        assert v.shape==base.shape and np.isfinite(v).all()
        diff=v-base
        low,high=bootstrap(diff,cluster)
        for j,col in enumerate(names):
            a=base[:,j];b=v[:,j];d=diff[:,j]
            records.append(dict(year=y,test=label,n=len(d),clusters=len(set(cluster)),metric=col,method=m,
                old=a.mean(),new=b.mean(),delta=d.mean(),lower=low[j],upper=high[j],
                better=int((d>1e-10).sum()),tie=int((abs(d)<=1e-10).sum()),worse=int((d< -1e-10).sum()),
                total_old=a.sum(),total_new=b.sum(),**(extra or {})))
    return records
def rankings(y):
    protocol=load(P/'fixed'/'protocol.json')
    assert all(digest(P/f)==sig for f,sig in protocol['files'].items())
    assert digest(P/'trial'/'historical.lgb')==protocol['weights']
    sealed=P/'fixed'/f'shortlist-{y}.json.gz'
    assert digest(sealed)==load(P/'fixed'/f'index-{y}.json')['sha256']
    d,x,m,r=all_inputs(y)
    ids=np.array([q['id'] for q in d],int)
    n=len(d);assert len(set(ids))==n
    stored=load(sealed)
    firms=study(y)['companies']
    old=prior(y)[0][:,:20]
    assert np.array_equal(old,r['shipped'])
    assert list(ids)==[int(q['cik']) for q in firms]
    assert all([a[1] for a in stored[str(k)]]==ids[r['focus_fit'][i,:10]].tolist() for i,k in enumerate(ids))
    for t,nm in [('sales','rev'),('assets','assets')]:
        assert np.allclose([q[t] for q in d],np.log([q[nm] for q in firms]),atol=.0001)
    s=np.log([q['rev'] for q in firms]);a=np.log([q['assets'] for q in firms])
    gapS=np.abs(s[:,None]-s);gapA=np.abs(a[:,None]-a);dist=.5*(gapS+gapA)
    diff=np.maximum(gapS,gapA)
    print('MATCHED',y,n,'frozen 10 and archived 20, guard running',flush=True)
    r['protected'],lam=protect(m['focus_fit'],dist,ids,old)
    flags={};details=[];marg=[];scale=[]
    ok=~np.isin(ids,DEMO)
    margins=np.array([z['margin'] for z in firms],float)
    for tag in methods:
        seq=r[tag]
        assert seq.shape==(n,20) and not (seq==np.arange(n)[:,None]).any()
        assert not (np.diff(np.sort(seq,axis=1),axis=1)==0).any()
        if tag!='shipped':
            export(y,ids,m,r,dist,lam if tag=='protected' else np.zeros(n),tag)
        freq=np.bincount(seq[ok,:10].ravel(),minlength=n)
        for k in kset:
            idx=np.arange(n)[:,None]
            j=seq[:,:k];b=dist[idx,j];w=diff[idx,j]
            orig=dist[idx,old[:,:k]].mean(1)
            slack=b.mean(1)-orig
            num=int((slack>1.e-8).sum())
            if tag=='protected':assert not num
            flags[f'{tag}_{k}']=num
            scale.append(dict(year=y,method=tag,k=k,n=int(ok.sum()),all_rows_worse=num,
                mean_gap=b[ok].mean(),typical_factor=np.exp(b[ok].mean()),median_factor=np.exp(np.median(b[ok])),
                rev_factor=np.exp(gapS[idx,j][ok].mean()),asset_factor=np.exp(gapA[idx,j][ok].mean()),
                both3=(w[ok]<=np.log(3)).mean(),either10=(w[ok]>np.log(10)).mean(),
                p90_worst=np.exp(np.quantile(w[ok],.9)),num_size_adjustments=int((lam>0).sum()) if tag=='protected' else 0,
                top10_unique=int((freq>0).sum()),max_top10_uses=int(freq.max())))
    print('GUARD',y,flags,flush=True)
    for k in kset:
        valid=ok&np.isfinite(margins);results={}
        for tag in methods:
            peer=margins[r[tag][:,:k]]
            valid &= np.isfinite(peer).sum(1)>=k//2+(k%2)
            mid=pd.DataFrame(peer).median(axis=1).to_numpy()
            err=np.abs(margins-mid)
            results[tag]=np.column_stack([err,np.minimum(err,100),err<=5])
        den=int(valid.sum());assert den
        for tag in methods:results[tag]=results[tag][valid]
        a=stats(f'margin{k}',['absolute_error_pp','capped100_pp','within5pp'],results,ids[valid],y)
        for z in a:
            if z['metric']=='absolute_error_pp':
                z['median_old']=np.median(results['shipped'][:,0]);z['median_new']=np.median(results[z['method']][:,0])
        marg.extend(a)
    for i,q in enumerate(ids):
        row=dict(query=q,ticker=firms[i].get('ticker'),name=firms[i]['name'],lambda_scale=lam[i],demo=int(not ok[i]))
        for t in methods:
            row[t]=' '.join(map(str,ids[r[t][i]]))
            for k in kset:row[t+'_d'+str(k)]=dist[i,r[t][i,:k]].mean()
        details.append(row)
    pd.DataFrame(details).to_csv(out/f'peer-ids-{y}.csv.gz',index=False)
    pd.DataFrame(scale).to_csv(out/f'scale-{y}.csv',index=False)
    pd.DataFrame(marg).to_csv(out/f'margins-{y}.csv',index=False)
    # Freeze all orders before evaluation. Export a copy filtered to eligible industry peers for the industry-only task.
    from bench import roster
    ref,_=roster(y)
    cohort=np.flatnonzero(np.isin(ids,list(ref)))
    aux={'ids':ids,'eligible':ids[cohort]}
    for t in (*methods,'focus_guard','words','bge','learned','focus_fit_nobge_term','sic_size'):
        aux[t]=ids[r[t]]
        sub=[]
        for i in cohort:
            jj=cohort[cohort!=i]
            v=m['focus_fit' if t=='protected' else t][i,jj].astype('d')
            if t=='protected':v-=lam[i]*dist[i,jj]
            sub.append(ids[jj[np.lexsort((ids[jj],-v))[:20]]])
        aux[t+'_closed']=np.asarray(sub)
    np.savez_compressed(out/f'scores-{y}.npz',**aux)
    meta=dict(year=y,pool=n,weights=protocol['weights'],verified_top10=n,verified_classic_top20=n,
        archived=digest(sealed),firms=digest(ASSETS/str(y)/'firms.bin'),flags=flags,
        plan=digest(here/'plan.md'),scoring=digest(Path(__file__)),scores=digest(out/f'scores-{y}.npz'))
    save(out/f'seal-{y}.json',meta)
    print('SEALED',y,meta['scores'],flush=True)

def evaluate(y):
    seal=load(out/f'seal-{y}.json')
    assert digest(out/f'scores-{y}.npz')==seal['scores']
    qtab=Path('coverage/pu/tables')/f'queries-{y}.csv'
    targets=pd.read_csv(qtab,dtype={'peers':str,'cluster':str})
    assert not targets.q.isin(DEMO).any()
    f=R/f'audit-{y}.csv'
    audit=pd.read_csv(f)
    byid=study(y)['companies']
    tick={int(z['cik']):z.get('ticker','') for z in byid}
    review=[];results=[]
    with np.load(out/f'scores-{y}.npz') as z:
        ids=z['ids'];n=len(ids)
        idx={q:i for i,q in enumerate(ids)}
        restricted={q:i for i,q in enumerate(z['eligible'])}
        name=[k for k in z.files if k not in ('ids','eligible') and not k.endswith('_closed')]
        data={k:z[k] for k in z.files}
    assert all(np.isin(data[t],ids).all() for t in name)
    for task,b in targets.groupby('task'):
        if task not in ['later','later_new','later_cold','industry','industry_all','incoming','incoming_no_list','incoming_new','industry_silent','industry_silent_all','industry_unsampled','later_reverse_cold']:continue
        b=b.sort_values('q');assert b.q.is_unique
        subset=b.scope.iloc[0]=='restricted'
        index=restricted if subset else idx
        scores={k:[] for k in name}
        for row in b.itertuples(index=False):
            refs=set(map(int,str(row.peers).split()))
            assert row.q not in refs and len(refs)==row.n and refs<=index.keys()
            if task=='later':
                assert set(audit.loc[audit['query']==row.q,'candidate'])==refs
            rec=dict(task=task,issuer=row.q,ticker=tick[row.q],n=len(refs),links=' '.join(map(str,sorted(refs))))
            for tag in name:
                order=data[tag+('_closed' if subset else '')][index[row.q]]
                a=assess_order(order,refs)
                count20=len(set(order[:20]) & refs)
                scores[tag].append([*a,count20/len(refs),count20])
                if tag in methods:
                    rec[tag]=a[6];rec[tag+'_at5']=a[4];rec[tag+'_map']=a[0]
                    rec[tag+'_hits']=' '.join(map(str,[p for p in order[:10] if p in refs]))
            review.append(rec)
        vals={k:np.asarray(v) for k,v in scores.items()}
        results+=stats(task,FIELD+['recall20','hits20'],vals,b.cluster.to_numpy(),y,dict(links=int(b.n.sum())))
    df=pd.DataFrame(results)
    df.to_csv(out/f'paired-{y}.csv',index=False)
    pd.DataFrame(review).to_csv(out/f'cases-{y}.csv.gz',index=False)
    # Reconcile earlier published locked metrics independently.
    v=pd.read_csv(R/f'summary-{y}.csv')
    for old,new in [('disclosed_all','later'),('industry_all','industry_all'),('industry_closed','industry'),('disclosed_new','later_new')]:
        for col in ('recall5','hit10','map5','recall10'):
            reference=v[v.test==old].set_index('method')[col]
            pair=df[(df.test==new)&(df.metric==col)&(df.method=='focus_fit')].iloc[0]
            assert abs(pair.old-reference['shipped'])<1e-9 and abs(pair.new-reference['focus_fit'])<1e-9,(old,col,pair.old,pair.new,reference['focus_fit'])
    print(df[(df.test.isin(['later','industry_all','incoming_new']))&(df.method.isin(methods))&(df.metric=='recall10')][['test','method','n','old','new','delta','lower','upper']].round(4).to_string(index=False))
    tables=[]
    for row in audit.itertuples(index=False):
        if row.query in DEMO:continue
        entry={k:getattr(row,k) for k in ['query','company','candidate','peer','filed','accession','mentioned_before','window']}
        for t in methods:
            root=data[t][idx[row.query]].tolist()
            entry[t]=root.index(row.candidate)+1 if row.candidate in root else None
        tables.append(entry)
    pd.DataFrame(tables).to_csv(out/f'filing-checks-{y}.csv',index=False)

def pack():
    years=(2025,2026)
    base=[load(out/f'seal-{y}.json') for y in years]
    test=pd.concat([pd.read_csv(out/f'paired-{y}.csv') for y in years])
    method='focus_fit' if all(not s['flags'][f'focus_fit_{k}'] for s in base for k in kset) else 'protected'
    flags={}
    for y in years:
        short=test[(test.year==y)&(test.method==method)&(test.metric=='recall10')].set_index('test')
        flags['later_'+str(y)]=bool(short.loc['later','lower']>0)
        flags['industry_all_'+str(y)]=bool(short.loc['industry_all','delta']>=0)
        if y==2026:flags['incoming_new_2026']=bool(short.loc['incoming_new','delta']>0)
        for k in kset:flags[f'size_{y}_{k}']=not base[y-2025]['flags'][method+'_'+str(k)]
    gate=dict(candidate=method,passed=all(flags.values()),checks=flags)
    print('GATE',gate)
    save(out/'gate.json',gate)
    files=[here/'plan.md',here/'check.py',here/'run.sh']+sorted(f for f in out.glob('*') if f.is_file() and f.name!='checksums.json')
    sums={str(p.relative_to(here)):digest(p) for p in files}
    save(out/'checksums.json',sums)
    with zipfile.ZipFile(here.parent/'azalea-business-check-01.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in files+[out/'checksums.json']:z.write(p,str(p.relative_to(here)))
    print('COMPLETE',digest(here.parent/'azalea-business-check-01.zip'),flush=True)
if __name__=='__main__':
    print('BEGIN',os.environ['SLURM_JOB_ID'],digest(here/'plan.md'),flush=True)
    if 'eval' not in sys.argv:
        for y in (2025,2026):rankings(y);gc.collect()
    for y in (2025,2026):evaluate(y);gc.collect()
    pack()
