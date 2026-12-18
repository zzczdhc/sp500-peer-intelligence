"""Post-hoc ambiguity audit using only immutable rank columns and name tokens.
No predictions are recomputed or selected here. The evidence excerpts are for inspection.
"""
import csv,os,re,collections
from pathlib import Path
import numpy as np
from statistics import mean
assert os.environ.get('SLURM_JOB_ID') and __debug__
R=Path(__file__).resolve().parent/'results'
METHODS=['shipped','words','bge','learned','focus_guard','lex_named','focus_fit']
def words(text):
    return re.sub(r'[^a-z0-9]+',' ',text.lower().replace('&',' and ')).strip().split()
def focus(z):
    alias=words(z['alias'])
    excerpt=z['excerpt']
    chunk=excerpt.split()
    q=words(excerpt)
    j=next((i for i in range(len(q)) if q[i:i+len(alias)]==alias),-1)
    n=len([s for s in alias if s not in {'the','of','and','for','a','an'} and len(s)>=2])
    ok=bool(j>=0 and n>=2)
    # Window of at most 22 words with surrounding punctuation intact.
    pos=next((i for i in range(len(chunk)) if len(words(' '.join(chunk[:i+1])))>j),0)
    k=max(0,min(pos-8,len(chunk)-22))
    return ok,' '.join(chunk[k:k+22])
def cap(s):
    return "'"+s if re.match(r'^\s*[-@=+]',s) else s
def save(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader()
        for r in rows:w.writerow({k:cap(v) if isinstance(v,str) else v for k,v in r.items()})
def byyear(year,stat):
    rows=[];seen=set()
    for z in csv.DictReader((R/f'mention_checks-{year}.csv').open()):
        pair=(int(z['query']),int(z['candidate']))
        assert pair not in seen and z['demo_query']=='0' and pair[0]!=pair[1]
        assert z['filed']>f'{year}-03-31' and z['accession'].startswith('https://www.sec.gov/Archives/edgar/data/')
        seen.add(pair);ok,short=focus(z)
        r={k:z[k] for k in ['asof','query','company','candidate','peer','alias','filed','document','accession','mentioned_before','previously_declared']}
        r.update(multiword=int(ok),window=short)
        for m in METHODS:
            value=z['rank10_'+m]
            r['rank10_'+m]=int(float(value)) if value else ''
        rows.append(r)
    save(R/f'audit-{year}.csv',rows)
    for which,seq in [('all',rows),('multiword',[r for r in rows if r['multiword']]),
            ('single_or_other',[r for r in rows if not r['multiword']]),('absent',[r for r in rows if r['mentioned_before']=='0']),
            ('absent_multiword',[r for r in rows if r['mentioned_before']=='0' and r['multiword']])]:
        by=collections.defaultdict(list)
        for r in seq:by[r['query']].append(r)
        if not by:continue
        a=np.asarray([[mean(float(0<(z['rank10_'+m] or 20)<=5) for z in by[i]) for m in METHODS] for i in sorted(by)])
        diff=a[:,[-1]]-a
        n=len(by)
        # Paired multinomial bootstrap by query CIK.
        wt=np.random.default_rng(15679).multinomial(n,np.ones(n)/n,size=4000)
        interval=np.percentile(wt@diff/n,[2.5,97.5],axis=0)
        for k,m in enumerate(METHODS):
            stat.append(dict(year=year,subset=which,method=m,queries=n,links=len(seq),mean_recall5=a[:,k].mean(),
                gain_of_focus_fit=diff[:,k].mean(),lo_95=interval[0,k],hi_95=interval[1,k]))
        print('SUBSET',year,which,n,len(seq),' '.join(f'{s}={v:.5f}' for s,v in zip(METHODS,a.mean(axis=0))))
        if which in ('all','multiword'):
            for k in (0,1,4):
                print('EFFECT',year,which,METHODS[k],*['%.5f'%v for v in (diff[:,k].mean(),*interval[:,k])])
        if which=='all':
            ref={r['method']:float(r['recall5']) for r in csv.DictReader((R/f'summary-{year}.csv').open()) if r['test']=='disclosed_all'}
            for k,m in enumerate(METHODS):assert abs(a[:,k].mean()-ref[m])<1e-10
stats=[]
for y in (2025,2026):byyear(y,stats)
save(R/'name_sensitivity.csv',stats)
print('Name sensitivity audit complete. All original comparisons reconciled.')
