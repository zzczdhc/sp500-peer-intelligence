"""Product similarity without company-specific overrides. No target, pay, fund, sector roster or later disclosures."""
from corpus import *
import gc,time
from sklearn.feature_extraction.text import TfidfVectorizer,ENGLISH_STOP_WORDS
from focus import goods,legal
assert os.getenv('SLURM_JOB_ID') and __debug__
# Distinguish a business description from a template on risks, governance or regulatory duties.
WIDE=re.compile(r"\b(?:risk factors?|directors? and (?:officers|executives)|human capital(?: management)?|corporate governance|executive officers|properties and facilities|competition and regulation|cautionary (?:statements?|note)|independent (?:public )?accountants?|unresolved staff comments|item\s+(?:1\s*[abc]|[23456789])[. :]|form [18]0?-?[KQ]|share.based compensation|legal proceedings|financial statements and supplementary|annual report on form|SEC filings?|forward.looking|safe harbor|information security risk|indebtedness|definitive proxy|common stock|sustainability report|quarterly report|effective tax rate|income taxes|non.gaap|proxy statement|the securities exchange act|item\s*7\.|the board of directors)\b",re.I)
NEG=re.compile(r"\b(?:could|might|may(?:\s+(?:not|affect|have|result|impact|be|adversely|cause|lead|significantly|limit))|adversely|adverse impact|materially|negative(?:ly)? (?:impact|affect)|uncertain(?:ty|ties)|subject to|exposure to|inability to|damage to|claims against|failure to|risks? (?:that|of|related|associated|arising|to)|there can be no|would result|vulnerabilit\w+|depend\w* on|cannot (?:assure|guarantee|predict)|court|litigation|penalt\w+|lawsuit\w*|legal action|regulations?|legislat\w+|regulatory (?:environment|changes)|tax laws?|employment agreements?|board of directors|qualified under|are required to|infringement|cybersecurity (?:risks?|threats?|incidents?|attacks?|committee)|natural disasters|financial (?:condition|impact)|economic (?:conditions|uncertainty)|ongoing (?:crisis|conflict)|anti.corruption|unauthorized access|information security (?:risks?|management|policies)|compliance with|shareholder\w*|stockholders?|audit committee|our employees|environmental laws?|including the risks|in accordance with|health and safety|internal controls?|incorporat\w+ by reference|as defined)\b",re.I)
OPS=re.compile(r"\b(?:we|our|the (?:group|company|business)|customers?|consumers?|clients?|members?|subscribers?|merchants?|headquartered|segment|market|brand)\b",re.I)
VERB=re.compile(r"\b(?:develops?|produces?|production|provider|suppl(?:y|ies|ier)|manufactur(?:e|ers?|ing|es)|desig(?:ns?|ning|ned)|deliver(?:y|s|ed)?|sells?|sold|selling|services?|product[s]?|offering[s]?|offers?|operate[s]?|operating|solutions?|customers?|users?|commercializ\w+|distribut\w+|unit[s]?|specializ\w+|platform[s]?|licens\w+|division|subsidiar\w+|brokerage|merchandise|consumer[s]?|patients?|stores?|brands?|treatment|software|segment|proprietary|facilities|subscriptions?|materials?|deposit[s]?|technology|portfolio|devices?|inventory|lending|library|equipment|retail\w*|business consists|used (?:in|for|by)|data center|business includes|engineering|warehouses?|industrial|regional|franchis\w+|formulations?|network[s]?|channels?|branches|infrastructure)\b",re.I)
OMIT=set(ENGLISH_STOP_WORDS)|set("""
ability able access accounting action activities additional administrative adverse affected agreement american
amounts analysis annual approach approximately april areas assets august available based basis
believe benefits billion board broad business businesses capabilities capital certain changes clients
co commission commitment common companies company compete competition competitive conditions consolidated contents
continue corp corporation cost costs countries country create current customer customers cybersecurity
damage data date day december deliver derivative described description designed develop develops
directly discussion distribution distributions earlier economic efficiency efforts employees end events expenses
experience expertise facilities factors february federal fee filings financial fiscal focus focused
focuses following form forward full fully future general global governance group groups
growth harm help high holdings impact improve inc include includes including increase
industry information innovative investor item january july june key large larger largest
laws lawsuits leadership leading legal liability limited line llc llp local long
mainly maintains major managed management march market markets material million month months
net netted new normal november october offer offers operates operating operational operations
partners per perform performance period platform plc policies policy president primarily principal
prior process product products programs provide provided provides quality quarter range rates
recent region related reported reporting reports represents required requirement requirements resources result
results revenue revenues risk risks safe sale sales securities security september serve
service services serving shareholders significant site specific state statement states stock strategic
strategy strong subject subsidiaries subsidiary successful summary table tariff tariffs tax taxation
technology terms threat threats time today total trends typically unaudited uncertainties united
use used users using value varied various volume widely within world worldwide
year years
""".split())
# Do not remove genuine cyber or security products globally. Exclude risk statements by context.
OMIT-={'cybersecurity','security','data','platform','technology','capital','distribution','equipment','manufacturing'}
TOK=re.compile(r"(?<![a-z0-9])(?:[a-z]{3,26}|ai|ev|pc|tv|ip|mr|ar|it|hr|vr|rx|ic|5g)(?![a-z0-9])")
SPANS=re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])|[•●◆▪‣]|\s+\|\s+")
def extract(t):
    t=t[:56000]
    spans=SPANS.split(t);kept=[];ranked=[];fallback=[]
    for k,x in enumerate(spans):
        x=x.strip()
        if len(x)<24 or not x or len(re.findall('[a-zA-Z]{3}',x))<5:continue
        if sum(c.isdigit() for c in x[:320])>32:continue
        if len(x)>1650:x=x[:1650]
        if re.search(r'\b(?:{[a-z]+:|copyright|\S+@\S+|www\.|https?://|thousand[s]? except)\b',x,re.I):continue
        if NEG.search(x) or WIDE.search(x) or legal.search(x):continue
        fallback.append(x)
        if len(x)>850 and not VERB.search(x[:550]):continue
        grade=(1.25 if k<14 else .55 if k<40 else 0)+min(3,len(VERB.findall(x)))*.7+bool(OPS.search(x))*.63+bool(goods.search(x))*.5
        if grade>=1.15:kept.append(x)
        if grade>=2.25:ranked.append((grade,k,x))
    ranked=sorted(sorted(ranked,key=lambda r:(-r[0],r[1]))[:18],key=lambda x:x[1])
    body=' '.join(kept)[:24000]
    if len(body)<500:body=' '.join(fallback)[:14000]
    if len(body)<200:body=' '.join(x for x in spans[:50] if x and not NEG.search(x) and not WIDE.search(x))[:6500]
    if len(body)<160:body=t[:3000]
    intro=' '.join(x[-1] for x in ranked)[:6500]
    if len(intro)<380:intro=body[:4200]
    return body,intro
def terms(s):
    return [w for w in TOK.findall(s) if w not in OMIT]
def phrases(s):
    matches=TOK.finditer(s);prev=None
    for m in matches:
        word=m[0]
        if prev and prev[0] not in OMIT and word not in OMIT and word!=prev[0] and s[prev.end():m.start()]==' ':
            yield prev[0]+' '+word
        prev=m
def matrices(data):
    core=[extract(r['text']) for r in data]
    v=TfidfVectorizer(analyzer=terms,min_df=2,max_df=.32,max_features=78000,sublinear_tf=True,dtype=np.float32,norm='l2',lowercase=False)
    body=v.fit_transform(x[0].lower() for x in core).tocsr()
    start=v.transform(x[1].lower() for x in core).tocsr()
    b=TfidfVectorizer(analyzer=phrases,min_df=2,max_df=.18,max_features=125000,sublinear_tf=True,dtype=np.float32,norm='l2',lowercase=False)
    multi=b.fit_transform(x[0].lower() for x in core).tocsr()
    for m in [body,start,multi]:m.sort_indices()
    print('profiles',len(data),body.shape,body.nnz,multi.shape,multi.nnz,round(np.mean([len(x[0]) for x in core])))
    return body,start,multi,v.get_feature_names_out(),b.get_feature_names_out()
def kernel(q):
    return (q@q.T).toarray()
def neighbors(a,n=8):
    temp=a.copy()
    np.fill_diagonal(temp,-np.inf)
    return np.partition(temp,-n,axis=1)[:,-n:].mean(axis=1)
def scores(data,X):
    body,start,multi,_,_=X
    sic=np.array([int(d['sic']) for d in data])
    si3=sic//10;si2=sic//100
    sect=np.where(sic[:,None]==sic[None,:],.082,np.where(si3[:,None]==si3[None,:],.045,np.where(si2[:,None]==si2[None,:],.018,0))).astype('f')
    if 'sales' in data[0]:
        sales=np.array([d['sales'] for d in data],'f')
        assets=np.array([d['assets'] for d in data],'f')
        scale=(abs(sales[:,None]-sales[None,:])+abs(assets[:,None]-assets[None,:]))*.5
        # Once size is very different the penalty saturates. Similar scale alone cannot create a match.
        adj=np.minimum(3.,scale)*.012
    else:adj=np.float32(0)
    sim=kernel(body)*.61
    sim+=kernel(start)*.20
    sim+=kernel(multi)*.19
    density=neighbors(sim)
    robust=sim-.15*density[None,:]
    return {'product_words':sim,'product_nosic':robust-adj,'product':robust+sect-adj,'product_unscaled':robust+sect}
def fixed(d,y):
    from snapshots import HERE,read
    s=read(y)
    assert np.array_equal(s.cik,[r['id'] for r in d])
    vec=lambda k:np.load(HERE/'repr'/f'{y}_{k}.npy',mmap_mode='r')
    t=s.sic.astype(int).to_numpy();s3=t//10;s2=t//100
    a=s.log_sales.to_numpy('f');b=s.log_assets.to_numpy('f')
    size=-.5*(abs(a[:,None]-a[None,:])+abs(b[:,None]-b[None,:]))
    w=vec('business')
    raw=(.55*w+.2*vec('risk')+.15*vec('phrases')+.1*vec('mda'))*3+.15*(s3[:,None]==s3)+.08*(s2[:,None]==s2)+.115*size
    sic_size=100.*(s3[:,None]==s3)+50.*(s2[:,None]==s2)+np.maximum(-45.,size)
    collection={'words':w,'sic_size':sic_size,'shipped':raw}
    bge=HERE/'dense'/f'business_{y}.npz'
    if bge.is_file():
        with np.load(bge) as q:
            assert np.array_equal(s.acc,q['acc'])
            C=q['vector']
            collection['bge']=C@C.T
    return collection
def sorted_rows(mat,ids,k=20):
    n=len(mat);result=[]
    for i,p in enumerate(mat):
        q=p.copy();q[i]=-np.inf
        result.append(np.lexsort((ids,-q))[:min(n-1,k)])
    return np.asarray(result)
def inputs(y):
    d=getset(y);x=matrices(d);familyv=np.array([family(z['sic']) for z in d])
    ids=np.array([z['id'] for z in d])
    candidate=scores(d,x)
    rank={} 
    if y!='latest':
        candidate.update(fixed(d,y))
        if y>=2025:
            order=prior(y)[0]
            alg=sorted_rows(candidate['shipped'],ids,20)
            diff=(order[:,:20]!=alg).any(axis=1)
            print('same shipped top 20',np.mean(~diff),np.sum(diff))
            assert np.mean(diff)<.01
            rank['shipped']=order[:,:20]
    else:
        _,frozen=current()
        at={r['id']:j for j,r in enumerate(d)}
        rank['shipped']=[np.array([at[int(x[0])] for x in frozen.get(r['id'],[])],dtype=int) for r in d]
        for i,point in enumerate(d):
            bad=familyv!=familyv[i]
            if point['related']:bad=bad|np.isin(ids,point['related'])
            for mat in candidate.values():mat[i,bad]=-np.inf
    for tag,mat in candidate.items():
        if tag not in rank:rank[tag]=sorted_rows(mat,ids)
    return d,x,candidate,rank
if __name__=='__main__':
    import sys
    for n in sys.argv[1:]:
        y=n if n=='latest' else int(n)
        d,x,m,r=inputs(y)
        for i,row in enumerate(d):
            if row['id'] in DEMO:
                for key in ('shipped','product','product_words'):
                    print(y,row['ticker'],key,' '.join(str(d[j]['ticker'] or d[j]['id']) for j in r[key][i][:10]))
        del d,x,m,r
        gc.collect()
