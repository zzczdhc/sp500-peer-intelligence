"""Lock the development choice and test. These artifacts drive the reader with unmodified ranks."""
from finalists import *
from candidates import declared
from datetime import datetime,timezone
FULL='focus_fit'
LATE='product'
FROZEN=P/'fixed'
FROZEN.mkdir(exist_ok=True)
SOURCES=['decision.md','development.md','brief.md','pool.py','profiles.py','fit.py','candidates.py','finalists.py','mentions.py','bench.py','corpus.py','boundaries.py','freeze.py']
def seal():
    info=dict(historical=FULL,supplement=LATE,files={v:digest(P/v) for v in SOURCES},weights=digest(MODEL),
       headlines=['industry_closed/map5','industry_all/hits5','disclosed_all/recall5','disclosed_new/recall5'],
       comparison_year='2026',development_years=[2024,2025],demo_queries=list(DEMO))
    p=FROZEN/'protocol.json'
    if p.exists():
        before=load(p);before.pop('time');assert before==info
    else:
        info['time']=datetime.now(timezone.utc).isoformat()
        save(p,info)
    print('SEALED',digest(p),load(p)['time'])
def report_small(y,agg,paired,selected):
    keys=[('industry_closed','map5'),('industry_all','hits5'),('disclosed_all','recall5'),('disclosed_new','recall5')]
    for t,c in keys:
        w=agg.loc[agg.test==t].set_index('method')
        if w.empty:continue
        print('METRIC',y,t,'n',w.n.iloc[0],'truth',w.positives.iloc[0],c,' '.join(tag+'='+str(round(w.loc[tag,c],5)) for tag in ['shipped','words','bge','sic_size','focus_guard','learned',selected] if tag in w.index))
        v=paired.loc[(paired.test==t)&(paired.metric==c)&(paired.method==selected)]
        for z in v.itertuples():
            print('EFFECT',y,t,z.base,*[round(a,5) for a in [z.delta,z.lower,z.upper]],z.better,z.flat,z.worse)
def runfinal(y):
    seal()
    if y=='latest':
        d,x,m,r=compute(y)
        selected=LATE
    else:
        d,x,m,r=all_inputs(y)
        selected=FULL
    ids=np.array([s['id'] for s in d])
    if y=='latest':seen,name=declared(y,d)
    else:seen,name=declared(y,d)
    table={}
    for i,a in enumerate(d):
        js=r[selected][i][:10]
        assert i not in js and len(set(js))==len(js)
        if y!='latest':assert len(js)==10
        if y=='latest':
            assert all(np.isfinite(m[selected][i,j]) and family(a['sic'])==family(d[j]['sic']) and not d[j].get('omit') for j in js)
            if a.get('omit'):assert len(js)==0
        entries=[]
        q=m['product_words'][i].copy();q[i]=-np.inf
        for j in js:
            entries.append([int(j),int(d[j]['id']),1+int((q>q[j]).sum()),name.get(str(a['id']),{}).get(str(d[j]['id']))])
        table[a['id']]=entries
        if a['id'] in DEMO or (y=='latest' and a['id'] in {1679788,1876042,1783879,1045810,1046179,1755672,2023554,731766}):
            print('DEMO',y,a['id'],[str((d[j]['ticker'] or d[j]['name'][:17]).split(' ')[0]) for j in js])
    save(FROZEN/f'shortlist-{y}.json.gz',table)
    board=Counter(len(v) for v in table.values())
    print('COUNT',y,dict(board),'rows',sum(map(len,table.values())))
    # The report reads labels only after the shortlist is saved.
    refs=('shipped','words','bge','focus_guard') if y!='latest' else ('shipped',)
    agg,paired=bench(y,d,m,r,refs)
    report_small(y,agg,paired,selected)
    meta=roster(y)[1]
    save(FROZEN/f'index-{y}.json',dict(year=y,method=selected,sha256=digest(FROZEN/f'shortlist-{y}.json.gz'),n=len(d),eligible=len(d)-board[0],nranked=sum(map(len,table.values())),reference=meta,seal=digest(FROZEN/'protocol.json')))
    print('SCORED',y)
if __name__=='__main__':
    for s in sys.argv[1:]:
        if s=='seal':seal()
        else:runfinal(int(s) if s!='latest' else 'latest')
        gc.collect()
