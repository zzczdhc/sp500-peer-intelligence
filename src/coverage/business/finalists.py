"""Compare a small set of general compromises on the two development years only."""
from fit import *
def shortlist(y,d,x,m,r):
    learner=predict(y,d,x,m)
    word=m['words'];focus=m['product_words']
    ind=m['product_unscaled']-focus+.15*neighbors(focus)[None,:]
    n=len(d)
    g=m['bge'];e=g-.5*neighbors(g)[None,:]
    c=.57*focus+.31*word+.12*np.load(HERE/'repr'/f'{y}_phrases.npy')
    score=c-.14*neighbors(c)[None,:]+.33*e+.88*ind
    l=np.array([q['sales'] for q in d],'f')
    a=np.array([q['assets'] for q in d],'f')
    down=(np.maximum(l[:,None]-l,0)+np.maximum(a[:,None]-a,0))*.5
    up=(np.maximum(l-l[:,None],0)+np.maximum(a-a[:,None],0))*.5
    # Small size differences hardly matter. The effect saturates at a large discrepancy.
    guard=.046*np.clip(down-.94,0,4.0)+.003*np.clip(up-.94,0,4.0)
    s=score-guard
    m['focus_guard']=s
    m['focus_fit']=s+.020*learner
    m['focus_fit_nosic_bonus']=m['focus_fit']-.88*ind
    m['focus_fit_noscale_penalty']=score+.020*learner
    m['focus_fit_nobge_term']=m['focus_fit']-.33*e
    m['focus_strong']=s+.035*learner
    m['focus_soft']=s+.012*learner
    m['focus_blend']=m['blend']-.8*guard+.021*learner
    ids=np.array([z['id'] for z in d])
    for tag,a0 in m.items():
        if tag.startswith('focus_'):r[tag]=sorted_rows(a0,ids)
    return m,r
def all_inputs(y):
    d,x,m,r=compute(y)
    m,r=learned(y,d,x,m,r)
    m,r=shortlist(y,d,x,m,r)
    return d,x,m,r
def development(y):
    assert y in (2024,2025)
    d,x,m,r=all_inputs(y)
    agg,paired=bench(y,d,m,r)
    for k in ('shipped','words','blend','damped','learned','combined','focus_guard','focus_soft','focus_fit','focus_strong','focus_blend'):
        a=agg.loc[agg.method==k].set_index('test')
        vals=[a.loc['industry_closed','map5'],a.loc['industry_all','hits5'],a.loc['disclosed_all','recall5'],a.loc['disclosed_new','recall5']]
        print('TRY',y,k,' '.join(f'{v:.4f}' for v in vals))
    for i,z in enumerate(d):
        if z['id'] in DEMO:
            for k in ('focus_fit','focus_strong','focus_blend'):
                print('CASE',y,k,z['id'],' '.join([str((d[j]['ticker'] or d[j]['name'][:12]).split(' ')[0]) for j in r[k][i][:8]]))
    print('FINISHED',y)
if __name__=='__main__':
    for y in (2024,2025):development(y);gc.collect()
