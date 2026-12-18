"""Independent business reader. Deterministic TF-IDF index, never modifies sealed ranks.
Uses the latest available qualifying filing per CIK. No pay or financial forecasts."""
import gzip, json, numpy as np, re, os, sys, time, hashlib, math
from pathlib import Path
from collections import Counter,defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer,ENGLISH_STOP_WORDS
from scipy.sparse import csr_matrix
from focus import docfocus,stop
from directory import D, put, digest, LIMIT, Y, TARGETS
from extra_text import path, readfile, ok, requested
assert __debug__ and os.getenv('SLURM_JOB_ID')
EXAMPLES=[731766,1755672,1876042,1679788,1783879,1289419,2023554,1045810,1046179,2021728,19617,320193,789019,1018724]
FAMILIES=[
 ("6021 6022 6029 6035 6036","Deposit-taking banks","商业银行与储蓄机构","Deposits, lending and interest spreads","吸收存款、发放贷款，主要比较利差和信用风险"),
 ("6099","Banking services","银行服务","Services for deposit-taking institutions","为存款机构提供的金融服务"),
 ("6111","Public credit agencies","政策性信贷机构","Publicly sponsored credit","政府支持的信贷业务"),
 ("6141","Consumer lenders","消费信贷","Consumer lending and credit losses","个人借款、利息及信用损失"),
 ("6153 6159","Commercial lenders","商业信贷","Business lending and receivables","企业融资及应收账款"),
 ("6162 6163","Mortgage and loan intermediaries","按揭与贷款中介","Loan origination, servicing and brokerage","贷款发放、服务与撮合"),
 ("6172","Finance leasing","融资租赁","Lease receivables and funding costs","租赁应收款和资金成本"),
 ("6199","Financial services","金融服务","SIC 6199 covers different business models. Compare payment, trading and digital asset services using the filings","这组公司可能做支付、交易或数字资产服务。再看年报中具体的产品和客户"),
 ("6200 6211 6221","Brokers and exchanges","经纪与交易所","Compare brokerage, trade execution and exchange services. Firms outside this group can still offer overlapping products","比较经纪、订单执行与交易所服务。组外公司也可能有相似产品"),
 ("6282","Investment services","投资服务","Advice, research and asset management. Check fee-based and subscription businesses separately","投资顾问、研究及资产管理。还要区分订阅收费和按资产规模收费"),
 ("6311","Life insurance","人寿保险","Long-term policies and reserves","长期保单与准备金"),
 ("6321 6324","Health plans and insurance","医疗计划与健康险","Health coverage, premiums and medical claims","医疗保障、保费与医疗赔付"),
 ("6331 6351","Property, casualty and surety","财产险、意外险与担保","Underwriting, claims and reserves","承保、理赔与准备金"),
 ("6361","Title insurance","产权保险","Title risk and related premiums","产权风险及相关保费"),
 ("6399","Other insurance carriers","其他保险承保机构","Carriers in SIC 6399","按 6399 类承保机构限定范围"),
 ("6411","Insurance distribution","保险经纪与服务","Commissions and distribution fees","经纪佣金及渠道费用"),
 ("6500 6510 6512 6513 6519","Real estate operators","不动产运营","Rental income and property operations","租金收入和物业运营"),
 ("6531 6532","Real estate intermediaries","不动产服务","Property transactions and service fees","房产交易及服务费"),
 ("6552","Property development","房地产开发","Land development and sales","土地开发和销售"),
 ("6798","Real estate investment trusts","房地产投资信托","Property or mortgage portfolios. Check the asset mix","物业或抵押资产组合，仍需核对资产类型"),
 ("6792 6795","Resource royalties","资源特许费","Mineral and energy royalties","矿产与能源特许费"),
 ("6794","Patent licensing","专利许可","Intellectual property licensing fees","知识产权许可收入"),
 ("6799","Investment vehicles","其他投资机构","Portfolio investments","投资组合与持股"),
]
groups={s:str(i+1) for i,row in enumerate(FAMILIES) for s in row[0].split()}
def family(sic):
    return groups.get(sic,sic if sic.startswith('6') else '')
def group_defs():
    return {str(i+1):r for i,r in enumerate(FAMILIES)}
BLOCKED={'6770','6189','6726'}
def permitted(r):
    if not ok(r) or r['sic'] in BLOCKED:return False
    if not r['sic'] or len(r['sic'])!=4 or not r['sic'].isdigit():return False
    if re.search(r'\b(?:blank check company|special purpose acquisition company)\b',r['name'],re.I):return False
    return True
def choose_doc(r):
    if not permitted(r): return None
    f=requested(r)
    if not f or f.get('weak_source'):return None
    if f.get("joint") and not f.get("primary"):return None
    # Do not silently substitute earlier reports when the latest text cannot be isolated.
    if not path(f).exists(): return None
    return f
def source(d):
    return [d['date'],d['form'],d['acc'],d['page']] if d else None
def save_bin(path,value):
    b=json.dumps(value,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    for n,rx in enumerate([rb'@(?:nyu\.edu|gmail\.com)',rb'/scratch/|/Users/|[a-z]{2,4}\d{3,5}\b(?=/)',rb'PRIVATE KEY',rb'(?:Bearer |ghp_)[a-zA-Z0-9_]{16,}']):
        assert not re.search(rx,b,re.I),('privacy filter',n,path.name)
    t=path.with_suffix('.part')
    t.write_bytes(gzip.compress(b,compresslevel=6,mtime=0));t.replace(path)
def dateinfo(row):
    return [row['why'],row.get('filed',''),row.get('sic') or row.get('form') or '',row.get('acc') or '']
def format_index(names,material,parent,allpeers,signature):
    entries=[]
    for k,r in names.items():
        doc=material.get(r['c'])
        q=doc or requested(r) or next(iter(r['docs']),None)
        e=[r['c'],r['name'],r['sym'],r['alias'],r['sic'],r['desc'],*[dateinfo(r['dates'][str(y)]) for y in Y],int(r['market']),source(q),family(r['sic']), doc['sec'] if doc else '', len(allpeers.get(k,[])),bool(q and q.get('joint')),r.get('bucket',-1)]
        entries.append(e)
    meta=json.loads((D/'coverage.json').read_text())
    npost=sum(bool(len(v)) for v in allpeers.values())
    meta.update(signature=signature,groupDefs=group_defs(),total=len(entries),withText=len(material),withPeers=npost,
                twoYears=sum(x[6][0]==x[7][0]=='ok' for x in entries),dates=[2025,2026],sourcesByForm=dict(Counter(v['form'] for v in material.values())),availablePeers=sum(len(v) for v in allpeers.values()))
    save_bin(parent/'issuer.bin',dict(meta=meta,entries=entries))
    put('summary-coverage.json',meta)
    print("INDEX",len(entries),meta['withText'],npost,meta['availablePeers'],meta['sourcesByForm'])
    return meta

STOP=set(ENGLISH_STOP_WORDS)|set("""
accordance acquired acquisition act activities additional agreements amounts annual april assets audit august average
based billion board business businesses changes chief class common companies company competitive compliance condition
consolidated contents continue continuing corporate corporation costs current currently customer customers date december
delaware described development directors discussion employees ended exchange executive expected factors february filing
financial fiscal following form forth forward future general generally global government growth holdings however inc
include included includes including incorporated industry information international item january july june large laws
limited llc looking ltd management march material matters million net new note notes november number october operate
operating operations page pages performance period plc position potential principal prior product products provides
quarter related report reported reporting reports required results revenue revenues risk risks sales sec section securities
september service services significant states statement statements stock strategy subsidiaries subsidiary support table
terms total united use value website worldwide www year years may
""".split())
STOP.update(stop)
TOK=re.compile(r"(?<![a-z0-9])(?:[a-z]{3,26}|ai|pc|ip|ev|tv|it|5g|vr|mr|ad|hr|rv|pv|rx|ar|io|id|dr|hd|ic|us)(?![a-z0-9])")
# Select informative words and natural adjacent phrases, in actual disclosure order.
def token_words(s):
    return [w for w in TOK.findall(s) if w not in STOP]
def tokenize(s):return token_words(s.lower())
def pair_words(s):
    words=TOK.findall(s)
    return [w+" "+v for w,v in zip(words,words[1:]) if w not in STOP and v not in STOP and w!=v]
def collect(names):
    cons=[];corpus=[];sources={};dropped=Counter();seen={}
    for r in names.values():
        f=choose_doc(r)
        if not f:continue
        obj=readfile(path(f));t=obj['text']
        assert f['acc']==obj['acc'] and f['date']==obj['date']<=LIMIT
        # One statement per entity, one primary entity for every joint document.
        key=hashlib.sha256(t.encode()).digest()
        if key in seen or f['acc'] in seen:dropped['duplicate']+=1;continue
        if len(re.findall(r'\b[a-zA-Z]{2,}\b',t))<120 or len(set(tokenize(t[:20000])))<30:dropped['thin']+=1;continue
        if r['sic']=='0000' or re.search(r'\b(?:we (?:are|were)|company is|incorporated (?:as|for the purpose of)) (?:an? |newly (?:organized|formed) )?(?:blank[ -]check|special purpose acquisition) compan',t[:2400],re.I):dropped['shell']+=1;continue
        seen[key]=seen[f['acc']]=r['c']
        sources[r['c']]={**f,'sec':obj['sec']};cons.append(r);corpus.append(t[:100000])
    print('CORPUS',len(cons),sum(len(t) for t in corpus)//1000000,'MB',dict(dropped))
    return cons,corpus,sources
def system(text,bi=False):
    v=TfidfVectorizer(analyzer=pair_words if bi else token_words,min_df=3 if bi else 2,max_df=.19 if bi else .26,max_features=180000 if bi else 90000,sublinear_tf=True,dtype=np.float32,norm='l2',lowercase=False)
    A=v.fit_transform(s[:56000].lower() for s in text).tocsr()
    A.sort_indices()
    print('PHRASES' if bi else 'TERMS',A.shape,A.nnz,flush=True)
    return v,A
def compute(records,text,src):
    t0=time.time();N=len(text)
    operating,descriptions=zip(*(docfocus(t) for t in text))
    v,W=system(operating)
    intro=v.transform([x.lower() for x in descriptions]).tocsr();intro.sort_indices()
    vb,B=system(operating,True)
    wrds=v.get_feature_names_out();bi=vb.get_feature_names_out()
    groups=np.array([family(c['sic']) for c in records])
    sic=np.array([c['sic'] for c in records])
    sic3=np.array([s[:3] for s in sic]); cik=np.array([c['c'] for c in records])
    fam=groups[:,None]==groups[None,:]
    good=defaultdict(list)
    wt=W.T.tocsr();bt=B.T.tocsr();it=intro.T.tocsr()
    for lo in range(0,N,112):
        hi=min(lo+112,N)
        word=(W[lo:hi]@wt).toarray(); phrase=(B[lo:hi]@bt).toarray(); head=(intro[lo:hi]@it).toarray()
        sim=.52*word+.24*phrase+.14*head
        industry=np.where(sic[lo:hi,None]==sic[None,:],.10,np.where(sic3[lo:hi,None]==sic3[None,:],.04,0.0))
        score=sim+industry
        # Never pad a sparse group or fall back to a different financial subsector.
        score[~fam[lo:hi]]=-1
        score[sim<.048]=-1
        for j,i in enumerate(range(lo,hi)):
            score[j,i]=-1
            if records[i]['related']:score[j,np.isin(cik,records[i]['related'])]=-1
            pref=np.lexsort((cik,-score[j]))[:16]
            for z in pref:
                if score[j,z]<=0:break
                z=int(z);assert i!=z and fam[i,z]
                good[i].append([z,float(score[j,z]),float(word[j,z]),float(phrase[j,z]),float(head[j,z]),float(industry[j,z])])
        if lo%1120==0:print('rank',lo,'s',int(time.time()-t0))
    for c in EXAMPLES:
        if c in src:
            i=list(cik).index(c)
            print('EX',records[i]['sym'][0],','.join(str((records[j]['sym'] or [records[j]['c']])[0])+':'+str(round(s,2)) for j,s,*_ in good[i][:7]))
        else:print("OUT",c)
    return W,B,wrds,bi,good
if __name__=='__main__':
    r,t,m=collect(json.loads((D/'extended.json').read_text()))
    _=compute(r,t,m)
    print('PILOT_DONE')
