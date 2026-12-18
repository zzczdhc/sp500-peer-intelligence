"""Additional positive-only test. Disclosures from the NEXT year never enter scoring.
A rule emits an auditable sentence and exact issuer identifiers. It does not assert
that an unmatched issuer is not a competitor. Inspect the extracted evidence before release.
"""
import sys,re
from collections import defaultdict,Counter
from corpus import *
LEAD=re.compile(r"\b(?:"
    r"(?:(?:our|its|the|other|these|such|some of our|among (?:the|our))\s+)?(?:(?:primary|key|main|principal|direct|significant|major|largest|traditional|other|current|existing|global|potential|notable|leading|larger|top|biggest|most significant|strongest)\s+){0,2}competitors?(?:(?:\s+(?:in|for|of|to|within|that|across|on)\s+)[^:.!?;]{1,105}?)?(?:\s*,?\s*(?:include[sd]?|are|such as|including|is|like|consist of|have included|namely)\b|\s*[:(])"
    r"|(?:we|the company|division|brand|segment|business|subsidiary|businesses|products?|services?|locations?)\s+(?:(?:also|largely|mainly|primarily|principally|generally|chiefly|currently|frequently|directly|most often|typically)\s+){0,2}compete[s]?\s+(?:(?:primarily|directly|principally|mainly|globally|internationally|to some extent)\s+){0,2}(?:with|against)\b"
    r"|(?:face[s]?|experienced?|experiences|see[s]?|have|having|has|encounter[s]?|deal[s]? with|are subject to|facing)\s+(?:(?:substantial|significant|strong|increased|intense|increasing|continued|fierce|considerable|stiff|growing|direct|heavy|principal|primary|greater|additional|existing|competitive|vigorous|some|new)\s+){0,2}competition\s+(?:(?:directly|mostly|primarily|mainly|largely|principally|globally)\s+){0,2}from\b"
    r"|(?:our )?(?:main |principal |primary )?competition\s+(?:comes|is|arises|primarily comes|consists)\s+(?:primarily\s+)?(?:from|with|of)\b"
    r"|(?:competing|competitive)\s+companies\s+(?:such as|include|including)\b"
    r")", re.I)
CUT=re.compile(r"(?:[;!?]|\.(?:\s+[A-Z0-9]|\s*$)|\b(?:but|however|some of which|including our|which|through our|in addition|and we|while|who|such competition|are often|other than|in contrast|rather than)\b)",re.I)
BASE_END=re.compile(r'(?:\s+|^)(?:incorporated|inc|ltd|limited|holdings?|corp|corporation|companies|company|co|llc|plc|llp|lp|sa|ag|nv|de|delaware|nevada|california|md|ny|pa|ma|oh|va|texas|the|new|na|group|international|class [ab])$')
BANNED=set("""
advanced advantage air airlines airways allied alternative american applied asset assets associates
athletics automotive baker bank banking benefits better beverage beverages black brand brands
bridge builders building business cable capital care career casual catalyst center central
century channel charter chemical china choice clear climate clinical cloud coast comfort
commerce commercial communications community companies company computer connection construction consumer contact container
continental core corporation credit customer data delivery design designs development diamond digital
direct discovery distribution diversified door drive eastern education electric element else energy
engineering enterprise enterprises entertainment equipment equity estate european exchange express family federal
finance financial financials first fitness focus food foods forward frontier future gaming
general giants global gold group growth health healthcare holding holdings home homes
horizon imagine important independent industrial industries industry information insurance integrated international internet
investment justice laboratories labs launch life lightning limited logistics long management manufacturing
marine market markets materials media medical merchant middle mobile modern monitoring motors
national native natural network networks new next north northern office online operations
operator optical options packaging partner partners party payment payments payroll performance petroleum
pharmaceutical pharmaceuticals physical pioneer plan platform platforms popular power precision premium price
prices primary prime principal private process products professional properties property public quality
real realty regional remote research resources restaurants retail revenue rocket route sales
science sciences scientific secure securities security select service services shipping silver simple
smart software solar solutions south southern specialty spectrum sports standard state steel
storage store stores stream summit supply switches systems talent tech technical technologies
technology therapeutics therapy time total trade trading transatlantic travel trust union united
universal university utility vehicle water western wholesale workforce worldwide
""".split())
def normal(s):
    return re.sub('[^a-z0-9]+',' ',re.sub(r'\s*/[a-zA-Z]{2,10}/?\s*$',' ',s).replace('&',' and ').lower()).strip()
def alias(s):
    n=normal(s)
    if n.startswith('the '):n=n[4:]
    while n:
        a=BASE_END.sub('',n).strip()
        if a==n:break
        n=a
    t=n.split()
    if len(n)<5 or not re.search('[a-z]{3}',n) or len(n)>70 or (len(t)==1 and (n in BANNED or len(n)<6)):return
    if all(tk in BANNED or tk=='and' for tk in t) and len(t)<3:return
    return n
def lexicon(s):
    rev=defaultdict(set)
    for r in s:
        n=alias(r['name'])
        if n:rev[n].add(r['id'])
    return {k:next(iter(v)) for k,v in rev.items() if len(v)==1}
def scan(t,q,lex):
    for h in LEAD.finditer(t):
        a=t[h.end():h.end()+385]
        cut=CUT.search(a)
        if cut:a=a[:cut.start()]
        if len(a)<5:continue
        items=list(re.finditer(r"[A-Za-z0-9]+|&",a));j=0
        while j<len(items):
            k=items[j]
            if k[0][0].isupper() or k[0][0].isdigit() or (k[0][1:2].isupper() and len(k[0])>=4):
                found=False
                for l in range(min(len(items),j+7),j,-1):
                    text=a[k.start():items[l-1].end()]
                    if ',' in text or '(' in text:continue
                    n=normal(text);cid=lex.get(n)
                    if not cid or q==cid:continue
                    found=True
                    yield cid,n,text,t[h.start():h.end()+len(a)].strip()
                    j=l
                    break
                if found:continue
            j+=1
def securl(r):
    s=r['acc'].replace('-','')
    assert len(s)==18 and s.isdigit(),s
    a=s[:10]+'-'+s[10:12]+'-'+s[12:]
    return f"https://www.sec.gov/Archives/edgar/data/{int(r['id'])}/{s}/{a}-index.htm"
def discover(y):
    source=getset(y);future=getset(y+1 if y<=2025 else 'latest')
    ori={r['id']:r for r in source}
    nxt={r['id']:r for r in future if not r.get('omit') and r['id'] in ori and str(y)+'-03-31'<r['filed']<=str(y+1)+'-03-31' and str(r['sec']).lower().replace(' ','').startswith(('item1','business'))}
    names=[dict(t,name=nxt[t['id']]['name']) if str(t['name']).isdigit() and t['id'] in nxt else t for t in source]
    lex=lexicon(names)
    rows=[];seen=set()
    for cid,r in nxt.items():
        x=ori[cid]
        assert x['acc']!=r['acc']
        declared=set(y[0] for y in scan(x['text'],cid,lex))
        for pid,n,text,phrase in scan(r['text'],cid,lex):
            if (cid,pid) in seen:continue
            seen.add((cid,pid));z=ori[pid]
            assert phrase in r['text'] and text in phrase and pid!=cid
            mention=n in (' '+normal(x['text'])+' ')
            rows.append(dict(asof=y,query=cid,company=r['name'],candidate=pid,peer=z['name'],alias=n,
                     filed=r['filed'],document=r['acc'],accession=securl(r),mentioned_before=int(mention),
                     previously_declared=int(pid in declared),demo_query=int(cid in DEMO),excerpt=phrase[:470]))
    out=pd.DataFrame(rows)
    print('mentions',y,len(source),len(nxt),'future_sections',Counter(t['sec'] for t in future).most_common(4),'aliases',len(lex),'positives',len(out))
    if len(out):
        out=out.sort_values(['query','candidate'])
        out.to_csv(R/f'mentions-{y}.csv',index=False)
        h=out.loc[~out.demo_query.astype(bool)]
        print('companies',h['query'].nunique(),'pairs',len(h),'absent_name',(h.mentioned_before==0).sum(),'not_explicit',(h.previously_declared==0).sum())
        for z in out.sample(min(7,len(out)),random_state=744).itertuples():
            print(z.company[:24],z.alias,z.peer[:22],z.excerpt[:110])
    else:print('no mentions extracted')
    return out
if __name__=='__main__':
    for v in sys.argv[1:]:discover(int(v))
