"""Build a separate latest-filings corpus. Download public HTML in one stream.
No re-estimation of a learned model and no modification of the March research cohorts.
Raw filings and text are kept only on the compute cluster."""
from directory import D,select,TARGETS,put,Sections,Counter,LIMIT
from pathlib import Path
import re,hashlib,os,gzip,json,sys,time,html,unicodedata
from lxml import html as dom
from acquire import get
FILES=D/'raw';SECTS=D/'biz';FILES.mkdir(exist_ok=True); SECTS.mkdir(exist_ok=True)
rx=re.compile
def compact(s):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s).replace('\xad','').replace('\u200b','').replace('\ufeff','')).strip()
def count(s):return len(re.findall('[A-Za-z]{2,}',s))
def clean_html(buf):
    text=buf.decode('utf-8','replace')
    if text[:1500].lower().find('windows-1252')>=0 or text.count('�')>60:text=buf.decode('cp1252','replace')
    tree=dom.fromstring(text.encode('utf8'),parser=dom.HTMLParser(encoding='utf-8',recover=True,no_network=True,huge_tree=False))
    for el in tree.xpath('//*[local-name()="script" or local-name()="style" or local-name()="noscript" or local-name()="head" or local-name()="ix:hidden" or local-name()="ix:header" or local-name()="svg" or local-name()="ix:references" or local-name()="ix:resources"]'):
        if el.getparent() is not None:el.drop_tree()
    for el in tree.xpath('//*[@style]'):
        if 'display:none' in el.get('style').replace(' ','').lower() and el.getparent() is not None:el.drop_tree()
    for el in tree.iter():
        if el.tag in {'div','p','td','tr','li','span','h1','h2','h3','h4','h5','b','strong','br','th','table','hr','section','center','article','blockquote'} and el.tag!='span':
            if el.text:el.text=' '+el.text
            el.tail=' '+(el.tail or '')
    return compact(tree.text_content())
sep=r'[\s.:\-–—•·_|,)]*'
S_K=[(r'\bitem\s*(?:1|one|i)'+sep+r'(?:description of (?:our |the )?)?(?:our\s+)?business\b',r'\bitem\s*1\s*a'+sep+r'(?:risk|risks)\b','Item 1'),
     (r'\bitem\s*1'+sep+r'(?:business|description of business)\b',r'\bitem\s*(?:1b|2)'+sep+r'(?:unresolved|properties)\b','Item 1')]
S_F=[(r'\bitem\s*4'+sep+r'(?:information (?:on|about) the company|information on (?:our|the) [a-z]+|company information)\b',r'\bitem\s*(?:4\s*a|5)'+sep+r'(?:unresolved|operating|management)\b','Item 4'),
     (r'\b(?:4\s*)?b'+sep+r'business overview\b',r'\b(?:4\s*)?c'+sep+r'organi[sz]ational structure\b','Item 4.B')]
S_I=[(r'\b(?:our |[a-z]+ )?business\s+(?:company |our )?(?:overview|introduction|general|mission|we are|our mission|our company|who we are|our vision|summary|industry overview|our business|we have|corporate overview)\b',r'\b(?:management\s+(?:executive officers|the following|directors|officers)|executive compensation|principal (?:and selling )?stockholders|certain relationships and related)\b','Business'),
     (r'\b(?:prospectus |offering )summary\s+(?:this |the |our |we |[a-z]+ (?:is|was)|company |overview)',r'\b(?:the offering|summary (?:historical |consolidated |of )?(?:financial|risk)|risk factors (?:an |you |investing))\b','Prospectus summary'),
     (r'\b(?:company overview|our business|business overview|prospectus summary)\b',r'\b(?:the offering|selected (?:historical |consolidated )?financial|summary (?:historical |consolidated )?financial|risk factors |management.s discussion)\b','Overview')]
def extract(s,form):
    rules=(S_F if form=='20-F' else S_K if form.startswith(('10-K','10-12')) else S_I)
    for a,b,k in rules:
        starts=list(re.finditer(a,s,flags=re.I))
        stops=[m.start() for m in re.finditer(b,s,flags=re.I)]
        spans=[]
        for m in starts:
            end=next((x for x in stops if x>m.end()),None)
            if not end:continue
            t=s[m.start():end].strip()
            if not (700<=len(t)<=380000):continue
            if re.search(r'item\s*(?:[6-9]|1[012345])\s*\.\s*(?:financial statements|directors|management.s discussion|controls|executive compensation)',t[:3400],re.I):continue
            if re.search(r'\brisk factors\s*\d+.{0,135}\bitem\s*1\s*b\b',t[:2000],re.I):continue
            spans.append((len(t),t))
        if spans:
            t=max(spans)[1]
            if count(t)>=120:
                if form=='20-F' and k=='Item 4':
                    # Prefer the operating description inside Item 4. Only narrow if both bounds exist.
                    q=re.search(r'\b(?:4\s*)?b'+sep+r'business overview\b(.{1250,220000}?)\b(?:4\s*)?c'+sep+r'organi[sz]ational structure\b',t,re.I)
                    if q:return 'Item 4.B',q.group(0)[:q.end(1)].strip()
                return k,t
    return '', ''
def requested(rec):
    return select(rec)
def url(rec,q):
    assert re.fullmatch('[0-9]{10}-[0-9]{2}-[0-9]{6}',q['acc']) and re.fullmatch(r'[a-zA-Z0-9._-]+\.(?:htm|html|txt)',q['page'],re.I)
    return "https://www.sec.gov/Archives/edgar/data/%d/%s/%s"%(rec['c'],q['acc'].replace('-',''),q['page'])
def path(q):return SECTS/(q['acc']+'.json.gz')
def write(q,sec,t,origin):
    if not sec or count(t)<120:return False
    assert q['date']<=LIMIT
    payload=dict(acc=q['acc'],date=q['date'],sec=sec,text=t,source=origin)
    p=path(q);tpath=p.with_suffix('.part')
    with gzip.open(tpath,'wt',encoding='utf8',compresslevel=2) as w: json.dump(payload,w,ensure_ascii=False)
    tpath.replace(p)
    return True
def readfile(p):
    with gzip.open(p,'rt',encoding='utf8') as g:return json.load(g)
def fetch(r,q):
    p=FILES/(q['acc']+'.html.gz')
    if not p.is_file():
        with get(url(r,q),spacing=.79) as resp:
            if resp.status_code!=200:return 'no_doc'
            if 'html' not in resp.headers.get('Content-Type','') and 'text/' not in resp.headers.get('Content-Type',''):return 'not_html'
            b=bytearray()
            for chunk in resp.iter_content(65536):
                b.extend(chunk)
                if len(b)>36000000:return 'large'
            if len(b)<1000:return 'empty'
            if b'Your Request Originates' in b[:3500] or b'Request Rate Threshold Exceeded' in b[:3500]:raise SystemExit("SEC access restricted, stopped.")
            tmp=p.with_suffix('.part')
            with gzip.open(tmp,'wb',compresslevel=2) as g:g.write(b)
            tmp.replace(p)
    with gzip.open(p,'rb') as f:buf=f.read()
    s=clean_html(buf)
    sec,t=extract(s,q['form'])
    return 'sec' if write(q,sec,t,'EDGAR') else 'bounds'
def ok(r):
    return bool(r['sym'] or any(v['why']=='ok' for v in r['dates'].values()))
def main():
    action=sys.argv[1]
    rs=json.loads((D/'directory.json').read_text())
    todo=[(r,requested(r)) for r in rs.values() if ok(r) and requested(r)]
    # Priority to names raised during testing, then missing March text, then recent operating issuers.
    if action=='archive':
        counts=Counter()
        with Sections('business') as z:
            for r,q in todo:
                if not q['archive']:continue
                if path(q).is_file(): counts['cached']+=1;continue
                t=compact(z.read(q['acc']))
                if write(q,'Item 1',t,'archive'):counts['archive']+=1
                else:counts['short']+=1
                if r['c'] in TARGETS:print(r['sym'][:1],count(t),t[:76])
        print("ARCHIVE_OK",dict(counts));return
    assert action in ('fetch','parse','repair')
    def priority(x):
        r,q=x
        if r['c'] in TARGETS:return 0
        if r['dates']['2026']['why'] in ('archive','short') and r['sic']!='6770':return 1
        if r['sic'] in ('6770','6799','6726','6189') or re.search(r'\b(?:acquisition (?:corp|co|ltd)|blank check|spac)\b',r['name'],re.I):return 8
        if q['form']=='424B4':return 3
        if q['form'] not in ('10-K','20-F'):return 6
        return 2
    plan=[(r,q) for r,q in todo if not q['archive'] and q['form']!='40-F' and priority((r,q))<8]
    plan.sort(key=priority)
    counts=Counter();bad=0
    print(action,"planned",len(plan),Counter(q['form'] for r,q in plan))
    with (D/('fetch-'+action+'.csv')).open("a",buffering=1) as log:
        for i,(r,q) in enumerate(plan):
            if path(q).is_file():counts['done']+=1;continue
            if action=='parse' and not (FILES/(q['acc']+'.html.gz')).is_file():continue
            if action=='repair' and q['acc'] not in sys.argv[2:]:continue
            try:
                status=fetch(r,q)
                bad=0
            except Exception as e:
                status='error-'+str(e).split(':')[0][:25].replace(',','')
                bad+=1
                if bad>=7:raise
            counts[status]+=1
            print(i,r['c'],q['form'],q['acc'],status,file=log,sep=',')
            if i<12 or i%40==0:print(i,r['sym'][:1],status,dict(counts))
    print('SEC_DONE',dict(counts))
if __name__=='__main__':main()
