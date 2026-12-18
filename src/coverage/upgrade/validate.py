"""Rebuild rankings and primary figures from the actual website payload, independent of model scoring."""
import gzip,csv,io,json,zipfile,base64,os,sys,hashlib,statistics,math,re
from collections import defaultdict
from pathlib import Path
assert os.getenv('SLURM_JOB_ID') and __debug__
here=Path(__file__).parent
rel=here/'release'
audit=here/'verification'
audit.mkdir(exist_ok=True)
def read(p):
    return list(csv.DictReader((gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig')))
def gh(b):return hashlib.sha256(b).hexdigest()
def table(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def equal(a,b):
    assert abs(float(a)-float(b))<=1.e-8,(a,b)
def freq(f,a):return sum(f(v) for v in a)/len(a)
def validate(y):
    import numpy as np
    s=Path('web-product/dist/data')/str(y)
    raw=(s/'firms.bin').read_bytes()
    idx=json.loads(gzip.decompress(raw))
    primary=idx['companies']
    ids=[int(a['cik']) for a in primary];n=len(ids)
    d={cid:c for cid,c in zip(ids,primary)}
    demo={1065280,320187,1018724}
    later=read(here/'results'/f'filing-checks-{y}.csv')
    day=str(y)+'-03-31'
    assert max(c['available'] for c in primary)<=day
    declared=defaultdict(dict)
    for yr in range(2021,y+1):
        for row in read(Path('coverage/pu/tables')/f'present-{yr}.csv'):
            assert row['date']<=str(yr)+'-03-31'<=day
            declared[int(row['from_cik'])][int(row['to_cik'])]=row
    targets=defaultdict(lambda:defaultdict(set))
    for row in later:
        q,c=int(row['query']),int(row['candidate'])
        assert day<row['filed']<=str(y+1)+'-03-31' and q in d and c in d and q!=c and q not in demo
        targets['later'][q].add(c)
        targets['historical_named' if c in declared[q] else 'historical_unnamed'][q].add(c)
        if not declared[q]:targets['issuer_no_history'][q].add(c)
        if row['mentioned_before']=='0':targets['later_new'][q].add(c)
    compare=read(rel/f'comparison-{y}.csv')
    pub=json.loads(gzip.decompress(base64.b64decode((rel/f'business{y%100}.txt').read_bytes())))
    with np.load(rel/f'ranks-{y}.npz') as z:
        assert ids==z['ids'].tolist()
        calc=z['hybrid'].tolist();previous=z['shipped'].tolist()
        lookup=z['lookup'].tolist();pools={k:z[k].tolist() for k in ['pair','issuer','mixed_classic','mixed_no_tree','protected','focus_fit']}
    orders={'shipped':{},'hybrid':{},'lookup':{},**{k:{} for k in pools}}
    outrows=[];hits=0;duplicate_ev=0;missing_evidence=0;roll=[];links=0
    flagged=[];seen_prior=set()
    for i,(q,ls) in enumerate(pub):
        assert q==ids[i] and len(ls)==len(set(r[0] for r in ls))==20
        if i%idx['rows']==0:chunk=json.loads(gzip.decompress((s/f"r{i//idx['rows']}.bin").read_bytes()))
        old=[ids[j] for j in chunk[i%idx['rows']]['ref'][:20]]
        assert previous[i]==old
        new=[ids[r[0]] for r in ls];assert all(0<=r[0]<n for r in ls)
        assert new==calc[i] and q not in old and q not in new
        orders['shipped'][q]=old;orders['hybrid'][q]=new;orders['lookup'][q]=lookup[i]
        for k in pools:orders[k][q]=pools[k][i]
        observed=[]
        for rank,r in enumerate(ls):
            c=ids[r[0]];hist=c in declared[q]
            assert len(r)==(10 if hist else 6)
            assert all(1<=j<n for j in r[1:5]+r[-1]) and len(r[-1])==3
            if hist:
                assert len(r[6])==18 and r[6].isdigit() and r[7] in r[8]
                a=declared[q][c]
                assert r[5]==a['date']<=day and '/'+r[6]+'/' in a['source']
                if re.search(r'([\w.+-]+@[\w.-]+\.\w+)|(\d{3}-\d\d-\d{4})|https?://',r[8]):flagged.append([q,c,rank])
                links+=1
            observed.append(hist)
        count=len(set(declared[q])&d.keys())
        assert sum(observed[:10])==min(count,5)
        for pair in range(min(count,10)):assert sum(observed[2*pair:2*pair+2])==1
        outrows.append(dict(cik=q,ticker=d[q].get('ticker'),issuer=d[q]['name'],prior_eligible=count,classic=' '.join(map(str,old)),azalea=' '.join(map(str,new)),
           source=' '.join('filing' if hist else 'model' for hist in observed)))
        for t in ('shipped','hybrid'):
            roll.append(str(q)+':'+','.join(map(str,orders[t][q])))
    table(audit/f'delivered-{y}.csv',outrows)
    checks=[];scores={}
    for test,refs in targets.items():
        scores[test]={}
        for key,pred in orders.items():
            score=[len(set(pred[q][:10])&r)/len(r) for q,r in refs.items()]
            avg=statistics.mean(score)
            lock=next(z for z in compare if z['test']==test and z['base']=='shipped' and z['metric']=='recall10' and z['method']==('hybrid' if key=='shipped' else key))
            equal(avg,lock['old' if key=='shipped' else 'new'])
            scores[test][key]=avg
        if test=='later':
            for q,r in refs.items():
                checks.append(dict(cik=q,ticker=d[q].get('ticker'),issuer=d[q]['name'],count=len(r),previously_named=len(r&set(declared[q])),
                    known_cik=' '.join(map(str,sorted(r))),**{t+'_hits10':len(set(orders[t][q][:10])&r) for t in orders}))
    table(audit/f'per-query-{y}.csv',checks)
    # Exactly match the site's non-missing margin requirement for the paper diagnostic (>=5 in both lists).
    errors={k:[] for k in ('shipped','hybrid')};coverage={k:[] for k in errors}
    for q in ids:
        if q in demo:continue
        groups={t:[d[c]['margin'] for c in orders[t][q][:10] if d[c]['margin'] is not None] for t in errors}
        for t,a in groups.items():coverage[t].append(len(a)/10)
        v=d[q]['margin']
        if v is None or min(map(len,groups.values()))<5:continue
        for t,a in groups.items():errors[t].append(abs(v-statistics.median(a)))
    f=read(rel/f'financials-{y}.csv')
    cell=next(z for z in f if z['test']=='margin10' and z['metric']=='absolute_error_pp' and z['method']=='hybrid' and z['base']=='shipped')
    sample=next(z for z in f if z['test']=='size10' and z['metric']=='margin_coverage' and z['method']=='hybrid')
    for k,t in [('old','shipped'),('new','hybrid')]:
        equal(len(errors[t]),cell['n']);equal(statistics.mean(errors[t]),cell[k]);equal(statistics.median(errors[t]),cell['med_'+k]);equal(statistics.mean(coverage[t]),sample[k])
    manifest=dict(snapshot=y,n=n,ranked=n*20,linked=links,review_flags=flagged,latest=max(z['filed'] for z in later),
       earliest=min(z['filed'] for z in later),n_queries=len(checks),n_links=len(later),eligible_margin=len(errors['shipped']),
       firm_sha=gh(raw),delivered_pair_sha=gh('\n'.join(roll).encode()),scores=scores,logic=gh(Path(__file__).read_bytes()))
    (audit/f'verified-{y}.json').write_text(json.dumps(manifest,indent=2))
    print('VERIFIED',y,n,n*20,links,len(checks),len(later),len(flagged),manifest['delivered_pair_sha'])
if __name__=='__main__':
    for yr in (2025,2026):validate(yr)
    bundle=here.parent/'azalea-reconcile-01.zip'
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as f:
        for p in [Path(__file__),*sorted(audit.glob('*'))]:f.write(p,str(p.relative_to(here)))
    print('QA_OK',gh(bundle.read_bytes()))
