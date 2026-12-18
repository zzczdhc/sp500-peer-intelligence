"""Recover supplemental Item 1 bodies from cached EDGAR documents.
This only writes new, separate patches. The original archive and every March record stay unchanged.
"""
from corpus import *
from extra_text import FILES,clean_html,count
from focus import goods
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
OPEN=re.compile(r"\bITEM\s*(?:1|ONE)\b[.\s:—\-–,•|]*?(?:DESCRIPTION OF (?:OUR |THE )?)?(?:OUR\s+)?BUSINESS\b",re.I)
END=re.compile(r"\bITEM\s*1\s*A\b[.\s:—\-–,•|]*RISK\s*FACTORS?\b",re.I)
OTHER=re.compile(r"\bITEM\s*(?:1\s*[BC]|2)\b[.\s:—\-–,•|]*(?:UNRESOLVED STAFF|CYBERSECURITY|PROPERTIES)\b",re.I)
REF=re.compile(r"\b(?:see|refer(?:red)?(?:\s+to)?|in|under|within|read|including|and|also|above|below|on|to|of|discussed|described|part of|following|at|as|in this|in our|this|from|captioned|included|entitled|pursuant to|forth|elsewhere|through|or|filed|required by)\s*[“\"(]*$",re.I)
RISK=re.compile(r"\b(?:could (?:result|adversely|negatively|materially|significantly|cause|lead|have|adversely)|material adverse|could be|may (?:adversely|not|negatively|materially|result|have|cause)|unable to|materially and adversely|we cannot|we may|may be unable|failure to|we face|at risk of|our ability to|harm our|there can be no assurance)\b",re.I)
RENAME=re.compile(r"^\s*(?:[,\"'“:]\s*){1,4}(?:[A-Za-z ]{1,48}[\"”]+|above\b|below\b|for (?:more |additional |further )?information|and\b|of this|included|presented)",re.I)
def locate(s):
    a=list(OPEN.finditer(s))
    b=list(END.finditer(s))
    c=list(OTHER.finditer(s))
    def title(m):
        pre=s[max(0,m.start()-75):m.start()]
        post=s[m.end():m.end()+85]
        if re.search(r'\b(?:part\s+(?:1|i)[.,:]?\s*)$',pre,re.I):
            if REF.search(re.sub(r'\bpart\s+(?:1|i)[.,:]?\s*$','',pre,flags=re.I)):return False
        if REF.search(pre) or RENAME.search(post):return False
        if re.match(r'\s*(?:(?:of|in|for|under) (?:our |the |this )|above|below|herein|section |and |found |containing|elsewhere|of Form|on page|, including|, of )',post,re.I):return False
        if re.match(r'\s*(?:[-.]*[0-9]{1,3}\s*)?ITEM\s*\d',post,re.I):return False
        if re.search(r'\b(?:see |refer to |in |and |in accordance with )part\s+[i1]\s*[.,:]?\s*$',pre,re.I):return False
        return True
    a=[m for m in a if title(m)];b=[m for m in b if title(m)];c=[m for m in c if title(m)]
    hits=[]
    for l in a:
        after=[m for m in b if m.start()>l.end()]
        opt=after if after else [m for m in c if m.start()>l.end()]
        for u in opt[:3]:
            if not 1150<=u.start()-l.start()<345000:continue
            t=s[l.start():u.start()].strip()
            if count(t[:5000])<190 or len(goods.findall(t[:12500]))<2:continue
            if re.search(r'item\s*1\s*[abc]\s*[.:\-]?\s*(?:risk factors?|unresolved staff|cybersecurity)\s*\d+.{0,98}\bitem\b',t[:1100],re.I):continue
            if re.search(r"\bitem\s*[2-9]\s*[.:\-]?\s*(?:properties|market for|financial statements|controls and procedures)\b",t[:2000],re.I):continue
            ds=len(RISK.findall(t[:24000]))/min(len(t),24000)*1000
            if ds>1.25:continue
            pro=1.5*(l[0].isupper())+2.1*(u[0].isupper())+2.5*bool(re.search(r'PART\s+(?:I|1)[.:\s\-]*$',s[max(0,l.start()-24):l.start()],re.I))
            pro+=1.25*bool(re.search(r'(?:TABLE OF CONTENTS|FORM 10-K|\b[0-9]{1,3})\s*$',s[max(0,u.start()-34):u.start()],re.I))
            pro-=.6*len([z for z in a if l.start()<z.start()<u.start()])
            pro-=2.4*len([z for z in b if l.start()<z.start()<u.start() and z[0].isupper()])
            quality=pro+min(25,len(goods.findall(t[:12500])))*.04+.3*np.log10(len(t))-1.5*ds
            hits.append((float(quality),l.start(),u.start(),t))
    return max(hits) if hits else ()
def issues(t):
    m=OPEN.search(t[:100]);n=min(22500,len(t))
    first=t[:n];last=t[max(0,len(t)-16500):]
    flags=[]
    if m and RENAME.search(t[m.end():m.end()+90]):flags.append('xref')
    if m and re.match(r'^(?: of this (?:annual report|form|report)| above | for (?:additional|further)| hereof|, including| below | of our|, of )',t[m.end():m.end()+95],re.I):flags.append('tail')
    if len(RISK.findall(first))*1000/n>=1.15 and len(RISK.findall(first))>=6:flags.append('risk')
    if len(RISK.findall(last))*1000/len(last)>1.7 and len(RISK.findall(last))>=10:flags.append('risk_end')
    if any(q[0].isupper() and not REF.search(t[max(q.start()-60,0):q.start()]) for q in END.finditer(t)):flags.append('mixed')
    if any(q[0].isupper() and re.search(r'(?:table of contents|form 10-k|\b[0-9]{1,3})\s*$',t[max(q.start()-28,0):q.start()],re.I) for q in OTHER.finditer(t)):flags.append('wrong')
    if re.search(r"\b(?:see|read|see also|refer to|discussed in|including under|described in|in|risks under|set forth in|identified in|below in|captioned under|described under|the risks under)\s*[\"“]?\s*$",t[-100:],re.I):flags.append('early')
    if len(t)<5000 and m:flags.append('short')
    return flags
def attempt(task):
    z,acc,flags,before=task
    p=FILES/(acc+'.html.gz')
    if not p.is_file():return z,flags,'no_html',(),None
    with gzip.open(p,'rb') as f:full=clean_html(f.read())
    hit=locate(full)
    if not hit:return z,flags,'unresolved',(),None
    score,lo,hi,new=hit
    assert full[lo:hi].strip()==new
    if new.startswith(before) and len(new)<len(before)*1.08:return z,flags,'same',(),None
    if set(issues(new))&{'xref','tail','wrong','mixed','risk','risk_end','early'}:return z,flags,'ambiguous',(),None
    if set(flags)<={'early','short'} and len(new)<len(before)*1.12:return z,flags,'similar',(),None
    if flags==['short'] and (len(new)<len(before)*1.7 or before[:100] not in new):return z,flags,'similar',(),None
    return z,flags,'recover',(round(score,3),lo,hi),new[:100000]
def repair():
    d=load(CACHE/'latest-records.json.gz')
    todo=[];byid={z['id']:z for z in d};changes={};summary=[]
    for z in d:
        if z['sec']!='Item 1':continue
        flags=issues(z['text'])
        if flags:todo.append((z['id'],z['acc'],flags,z['text']))
    print('flagged',len(todo),Counter(k for z,acc,flags,t in todo for k in flags))
    with ProcessPoolExecutor(max_workers=3) as pool:
        for cid,flags,decision,span,s in pool.map(attempt,todo,chunksize=4):
            z=byid[cid];t=z['text'];bad=bool(set(flags)&{'xref','tail','wrong'}) or (set(flags)>={'risk','risk_end'} and not OPEN.search(t[:100]))
            if decision=='recover':
                changes[cid]=dict(acc=z['acc'],old=hsh(t),text=s,span=span)
            elif bad and decision not in ('same','similar'):
                changes[cid]=dict(acc=z['acc'],old=hsh(t),omit=True)
            summary.append(dict(issuer=cid,ticker=z['ticker'],document=z['acc'],issue=' '.join(flags),decision=decision,before=len(t),after=len(s or ''),span=str(span),omitted=int(changes.get(cid,{}).get('omit',False))))
            if cid in DEMO or (decision=='recover' and len(changes)<6):
                print('repair',z['ticker'],flags,decision,len(t),len(s or ''),span,(s or '')[:80],(s or '')[-36:])
    print('actions',Counter(z['decision'] for z in summary),'omissions',sum(z['omitted'] for z in summary))
    pd.DataFrame(summary).to_csv(R/'boundary_diagnostics.csv',index=False)
    save(CACHE/'latest-patches.json.gz',changes)
if __name__=='__main__':repair()
