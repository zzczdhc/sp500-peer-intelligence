"""Recompute the packaged retrieval and stock comparisons, offline, with Python 3.9+.
Run with --intervals to check the paired bootstrap (requires NumPy).
Use --reader path/to/Azalea.html to tie the IDs back to the exact displayed ranks.
"""
import argparse,base64,csv,hashlib,json,gzip,math,re,struct
from collections import defaultdict
from pathlib import Path
from statistics import mean
if not __debug__:raise SystemExit("Run Python without -O so the checks are active.")
BASE=Path(__file__).resolve().parent
R=BASE/'results'
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))
def rows(tag):
    with (R/(tag+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def same(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-9),(a,b)
def performance(order,refs):
    assert refs and len(order)==len(set(order)) and len(order)<=10
    hit=[int(i in refs) for i in order]+[0]*(10-len(order))
    n5=sum(hit[:5]);n10=sum(hit)
    prec=sum(hit[k]*sum(hit[:k+1])/(k+1) for k in range(5))
    return dict(map5=prec/min(5,len(refs)),top1=hit[0],hit5=int(n5>0),hits5=n5,
                recall5=n5/len(refs),hits10=n10,recall10=n10/len(refs),
                hit10=int(n10>0),listed5=min(5,len(order)))
def interval(delta,clusters,item):
    import numpy as np
    keys=sorted(set(map(str,clusters)))
    if len(keys)<2:return
    k={g:i for i,g in enumerate(keys)}
    values=np.zeros(len(keys));weights=np.zeros(len(keys))
    for x,v in zip(clusters,delta):
        pos=k[str(x)];values[pos]+=v;weights[pos]+=1
    draws=np.random.default_rng(15679).multinomial(len(keys),np.full(len(keys),1/len(keys)),4000)
    lo,hi=np.percentile((draws@values)/(draws@weights),[2.5,97.5])
    same(lo,item['lower']);same(hi,item['upper'])
def provenance():
    seal=BASE/'fixed'/'protocol.json'
    config=read(seal)
    for name,h in config['files'].items():
        assert digest(BASE/'source'/name)==h,name
    spec=read(BASE/'fixed'/'fit.json')
    assert config['weights']==spec['model'] and spec['entry']==config['files']['fit.py']
    assert spec['features_count']==len(spec['features'])==28 and max(spec['years'])==2023
    for year in ['2025','2026','latest']:
        index=read(BASE/'fixed'/('index-'+year+'.json'))
        cover=read(R/'reader-qa.json')['verified'][year]
        assert index['seal']==digest(seal) and index['sha256']==cover['rank_hash']
        assert index['nranked']==cover['total'] and index['eligible']==cover['with_results']
    print('Training',spec['queries'],'company-years,',spec['pairs'],'pairs,',spec['positives'],'observed positive links')
def check_reader(path):
    assert digest(path)==read(R/'ui-report.json')['file'],'Unexpected HTML version'
    html=path.read_bytes()
    def get(x,raw=False):
        head=b'id="data-'+x.encode()+b'">'
        start=html.index(head)+len(head)
        buf=gzip.decompress(base64.b64decode(html[start:html.index(b'</script>',start)],validate=True))
        return buf if raw else json.loads(buf)
    assert len(get('look')['entries'])==8981 and len(get('market')['orders'])==346
    for y in ('2025','2026','latest'):
        meta=get('latest' if y=='latest' else 'f'+y)
        board=read(R/'reader-qa.json')['verified'][y]
        frozen=read(R/('ledger-'+y+'.json'))['rankings'] if y!='latest' else {}
        count=0;checked=0;matched=0
        if y!='latest':
            impacts=get('impact'+y)
            with (BASE/'theme'/'theme_orders.csv').open(encoding='utf-8') as f:
                requested={(r['topic'],int(r['cik'])):list(map(int,r['model'].split())) for r in csv.DictReader(f) if r['year']==y}
            found=0
            for j,question in enumerate(get('look')['options']):
                panel=get('t'+y+'_'+str(j),True)
                for i,z in enumerate(meta):
                    expected=requested.get((question['key'],z[0]))
                    if expected is None:continue
                    found+=1
                    assert expected==[meta[k][0] for k in struct.unpack_from('<10H',panel,20*i)]
            assert found==len(requested)
            print('Topic orders tied to HTML',y,found)
        for start in range(0,len(meta),board['rows']):
            pairs=get('b'+y+'_'+str(start//board['rows']))
            for j,group in enumerate(pairs):
                q=meta[start+j][0];order=[t[0] for t in group]
                assert q not in order and len(set(order))==len(order)
                count+=len(order);matched+=bool(order)
                if y!='latest':
                    omit=impacts[start+j]
                    assert [r[0] for r in omit]==order
                    assert all(len(r)==5 and min(r[1:])>0 and max(r[1:])<len(meta) for r in omit)
                if str(q) in frozen:
                    assert order==frozen[str(q)]['focus_fit'][0]
                    checked+=1
        assert count==board['total'] and matched==board['with_results'] and checked==len(frozen)
        print('HTML',y,count,'pairs,',checked,'evaluation rows matched to ID lists')
def evaluate(year,ci):
    led=read(R/('ledger-'+year+'.json'))
    index=read(BASE/'fixed'/('index-'+year+'.json'))
    assert led['reference']==index['reference']['digest']
    roster={int(k):v for k,v in led['closed'].items()}
    named=defaultdict(set);audits={}
    for r in rows('audit-'+year):
        q,p=int(r['query']),int(r['candidate'])
        assert r['filed']>led['date'] and q!=p and (q,p) not in audits
        audits[q,p]=r
        named['disclosed_all',q].add(p)
        if r['mentioned_before']=='0':named['disclosed_new',q].add(p)
        if r['previously_declared']=='0':named['disclosed_not_previously_listed',q].add(p)
    data=defaultdict(dict);groups={};nref=defaultdict(dict);n=0
    for row in rows('queries-'+year):
        tag,method,q=row['test'],row['method'],int(row['issuer'])
        if method not in led['methods']:continue
        assert q not in led['excluded_queries'] and q not in data[tag,method]
        order=led['rankings'][str(q)][method][int(tag=='industry_closed')]
        assert q not in order and len(order)==10
        if tag.startswith('industry'):
            refs={k for k,v in roster.items() if k!=q and v==roster[q]}
            if tag=='industry_closed':assert set(order)<=set(roster)
            cluster=roster[q]
        else:
            refs=named[tag,q];cluster=str(q)
            if tag=='disclosed_all':
                for p in refs:
                    s=audits[q,p].get('rank10_'+method)
                    if s is not None:assert s==(str(order.index(p)+1) if p in order else '')
        assert len(refs)==int(row['n_refs']) and str(row['cluster'])==cluster
        groups[tag,q]=cluster;nref[tag][q]=len(refs)
        vals=performance(order,refs)
        for col,value in vals.items():same(row[col],value)
        data[tag,method][q]=vals;n+=1
    assert n==led['tested']
    for row in rows('summary-'+year):
        tag,m=row['test'],row['method']
        if m not in led['methods']:continue
        cases=data[tag,m];assert len(cases)==len(nref[tag])==int(row['n'])
        assert int(row['positives'])==sum(nref[tag].values())
        for col in next(iter(cases.values())):same(row[col],mean(x[col] for x in cases.values()))
        for k in (5,10):
            same(row['pooled_recall'+str(k)],sum(x['hits'+str(k)] for x in cases.values())/int(row['positives']))
    targets={'industry_closed':'map5','industry_all':'hits5','disclosed_all':'recall5','disclosed_new':'recall5','disclosed_not_previously_listed':'recall5'}
    checks=0
    for row in rows('paired-'+year):
        tag,col,m,b=row['test'],row['metric'],row['method'],row['base']
        if m not in led['methods'] or b not in led['methods']:continue
        selected=data[tag,m];baseline=data[tag,b];ids=sorted(selected)
        assert set(ids)==set(baseline)
        delta=[selected[i][col]-baseline[i][col] for i in ids]
        same(mean(delta),row['delta'])
        if ci and col==targets[tag] and m=='focus_fit':interval(delta,[groups[tag,i] for i in ids],row)
        checks+=1
    print(year,n,'rankings across',len(led['methods']),'methods,',checks,'paired means')
    print('  method                   closed MAP@5     full count@5     later R@5     unseen R@5')
    for k in ['shipped','words','bge','product','focus_guard','learned','focus_fit','lex_named']:
        values=[mean(v[c] for v in data[t,k].values()) for t,c in list(targets.items())[:4]]
        print('  %-24s %10.5f %15.5f %14.5f %14.5f'%(k,*values))
def benchmark_misc(ci):
    for y in ['latest','2024']:
        src=defaultdict(list)
        for r in rows('queries-'+y):src[r['test'],r['method']].append(r)
        for r in rows('summary-'+y):
            a=src[r['test'],r['method']];assert len(a)==int(r['n'])
            for key in ('map5','hits5','recall5','hits10'):same(mean(float(z[key]) for z in a),r[key])
        print(y,'aggregate values verified from per-query records')
    for metric in ('future_vol_gap_pp','future_residual_r'):
        by=defaultdict(dict);methods=set()
        for r in rows('stock_queries'):
            methods.add(r['method'])
            if r[metric]:by[r['date'],r['query']][r['method']]=float(r[metric])
        joint=[x for x,v in by.items() if set(v)==methods]
        values={}
        for r in rows('stock_common'):
            if r['metric']!=metric:continue
            assert len(joint)==int(r['cases']) and len({x[1] for x in joint})==int(r['issuers'])
            values[r['method']]=mean(by[k][r['method']] for k in joint)
            same(values[r['method']],r['value'])
        for r in rows('stock_paired'):
            if r['metric']!=metric:continue
            m,b=r['method'],r['base']
            keys=[k for k,v in by.items() if r['year'] in ('pool',k[0]) and m in v and b in v]
            assert int(r['n'])==len(keys)
            direction=-1 if metric=='future_vol_gap_pp' else 1
            delta=[direction*(by[k][m]-by[k][b]) for k in keys]
            same(mean(delta),r['improvement'])
            if ci and r['year']=='pool':interval(delta,[k[1] for k in keys],r)
        print(metric,len(joint),{k:round(v,5) for k,v in values.items()})
def check_themes():
    def source(fname):
        with (BASE/'theme'/(fname+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            yield from csv.DictReader(f)
    table={(r['year'],r['topic'],r['cik']):r for r in source('theme_orders')}
    truth={r['method']:r for r in source('test')}
    for key,system in [('fixed','joint_fixed'),('topic_only','topic_model'),('model','conditioned')]:
        scores=defaultdict(list);count=0;groups=0;used=set()
        for r in source('funds'):
            y,t=r['year'],r['topic']
            members=set(r['members'].split());hits=[]
            assert len(members)>=2 and r['filed']>y+'-03-31'
            for q in members:
                idx=y,t,q;used.add(idx)
                peers=table[idx][key].split()
                assert q not in peers and len(set(peers))==len(peers)==10
                hits.append(len(members.intersection(peers)))
            scores[t,y].append((mean(hits),mean(hits)/(len(members)-1)))
            count+=len(hits);groups+=1
        assert set(table)==used
        ref=truth[system]
        assert groups==int(ref['groups']) and count==int(ref['queries'])
        result=[]
        for k,metric in enumerate(['hits10','recall10']):
            calendar=defaultdict(list)
            for (t,y),a in scores.items():calendar[t].append(mean(v[k] for v in a))
            assert len(calendar)==int(ref['themes'])
            val=mean(mean(v) for v in calendar.values())
            same(val,ref[metric]);result.append(round(val,6))
        print('Topic',system,len(used),'queries,',count,'fund matches, hits and recall',result)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intervals',action='store_true')
    parser.add_argument('--reader',type=Path)
    args=parser.parse_args()
    for item in (BASE/'checksums.sha256').read_text().splitlines():
        expected,name=item.split('  ',1)
        assert digest(BASE/name)==expected,name
    provenance()
    for y in ('2026','2025'):evaluate(y,args.intervals)
    benchmark_misc(args.intervals)
    check_themes()
    if args.reader:check_reader(args.reader)
    print('VERIFIED')
