"""Export a private, ID-only ledger, with no weight or embedding export.
The ranks are checked against every previously sealed top-ten row before writing.
"""
from finalists import all_inputs
from bench import roster,assess_order,FIELD
from corpus import *
import gc
def table(y=2026):
    fixed=P/'fixed'
    protocol=load(fixed/'protocol.json')
    for file,signature in protocol['files'].items():assert signature==digest(P/file)
    assert load(P/'trial'/'fit.json')['model']==protocol['weights']
    ranks=load(fixed/f'shortlist-{y}.json.gz')
    assert digest(fixed/f'shortlist-{y}.json.gz')==load(fixed/f'index-{y}.json')['sha256']
    d,x,m,r=all_inputs(y)
    ids=np.array([q['id'] for q in d],int)
    at={x:i for i,x in enumerate(ids)}
    selected=protocol['historical']
    assert len(ranks)==len(d)==len(at)
    for i,k in enumerate(ids):
        assert [a[1] for a in ranks[str(k)]]==ids[r[selected][i,:10]].tolist()
    methods=['shipped','words','bge','sic_size','learned','focus_guard','focus_fit','lex_named','product','blend_nosic','balanced_nosic','focus_fit_nosic_bonus','focus_fit_noscale_penalty','focus_fit_nobge_term']
    ref,meta=roster(y)
    cohort=np.array([i for i,k in enumerate(ids) if k in ref])
    closed={int(ids[i]):ref[ids[i]][1] for i in cohort}
    visits={}
    verified=0
    report=pd.read_csv(R/f'queries-{y}.csv')
    qt=report[report.method.isin(methods)]
    assert set(qt.method)==set(methods)
    audit=list(csv.DictReader((R/f'audit-{y}.csv').open()))
    for cid,rows in qt.groupby('issuer'):
        i=at[int(cid)]; assert int(cid) not in DEMO
        seq={}
        for key in methods:
            full=list(map(int,ids[r[key][i][:10]]))
            assert int(cid) not in full and len(set(full))==10
            seq[key]=[full]
            if 'industry_closed' in set(rows.test):
                idx=cohort[cohort!=i]
                a=m[key][i,idx]
                subset=ids[idx[np.lexsort((ids[idx],-a))[:10]]].tolist()
                seq[key].append(subset)
        for z in rows.itertuples():
            if z.test.startswith('industry'):
                refs={j for j,sub in closed.items() if j!=cid and sub==closed[cid]}
            else:
                hits=[v for v in audit if int(v['query'])==cid]
                if z.test=='disclosed_new':hits=[v for v in hits if v['mentioned_before']=='0']
                elif z.test=='disclosed_not_previously_listed':hits=[v for v in hits if v['previously_declared']=='0']
                else:assert z.test=='disclosed_all'
                refs={int(v['candidate']) for v in hits}
            choice=seq[z.method][int(z.test=='industry_closed')]
            assert z.n_refs==len(refs) and cid not in refs
            assert np.allclose(assess_order(choice,refs),[getattr(z,col) for col in FIELD],rtol=0,atol=1.e-10)
            verified+=1
        visits[int(cid)]=seq
    assert verified==len(qt)
    result={'date':str(y)+'-03-31','excluded_queries':list(DEMO),'closed':closed,'rankings':visits,
        'methods':methods,'size':len(d),'tested':verified,'reference':meta['digest']}
    save(R/f'ledger-{y}.json',result)
    print('RECONCILED',y,'universe',len(d),'industry',len(cohort),'queries',len(visits),'comparisons',verified)
    del d,x,m,r;gc.collect()
if __name__=='__main__':
    table(2026)
    table(2025)
