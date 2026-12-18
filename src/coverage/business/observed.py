"""Render conservative name matches in a separate, unranked disclosure panel.
The only source of quotes is the filing visible on that date. Never read future matches.
"""
import re
from corpus import *
from candidates import declared
from topic_adapter import PACK
from mentions import normal,alias

TO_SKIP={'the','of','and','for','a','an'}
UNSAFE=re.compile(r'@|https?://|private key|(?<!\d)(?:1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|\S{46}',re.I)
def excerpt(text,lit):
    words=list(re.finditer(r'\S+',text))
    j=text.find(lit)
    if j<0 or UNSAFE.search(text) or not 5<=len(words):return
    mid=next((i for i,w in enumerate(words) if w.end()>j),None)
    if mid is None:return
    lo=min(max(0,mid-11),max(0,len(words)-22))
    hi=min(len(words),lo+22)
    val=text[words[lo].start():words[hi-1].end()]
    if lit not in val or len(val)>238 or len(val.split())>22:return
    return val
def assemble_mentions():
    idx,_=current()
    group={int(u[0]):u[10] for u in idx['entries']}
    visible={};stats={}
    for y in (2025,2026,'latest'):
        d=getset(y)
        reg={int(z['id']):z for z in d}
        _,m=declared(y,d)
        examples={}
        for source_id,peers in m.items():
            q=int(source_id)
            if reg[q].get('omit'):continue
            for key,(lit,text) in peers.items():
                p=int(key);base=normal(lit)
                if not lit or reg[p].get('omit') or p==q or alias(reg[p]['name'])!=base:continue
                if y=='latest' and group[q]!=group[p]:continue
                multi=len([w for w in base.split() if len(w)>=2 and w not in TO_SKIP])>=2
                # Accept single words only if the printed legal ending agrees with the registered one.
                if not multi:
                    token=r'[,.\s]+(inc(?:orporated)?|corp(?:oration)?|limited|ltd|plc|llc)\b'
                    printed=re.search(re.escape(lit)+token,text,re.I)
                    if not printed or not re.search(r'\b'+printed[1]+r'\b',reg[p]['name'],re.I):continue
                cut=excerpt(text,lit)
                if not cut or cut not in reg[q]['text']:continue
                examples.setdefault(str(q),[]).append([p,lit,cut])
        for rows in examples.values():rows.sort(key=lambda u:(u[1].casefold(),u[0]))
        visible[str(y)]=examples
        stats[str(y)]=dict(queries=len(examples),links=sum(len(z) for z in examples.values()),raw_links=sum(len(z) for z in m.values()))
        assert stats[str(y)]['links']>0
        print('SOURCE MATCHES',y,stats[str(y)],'examples',[(reg[int(k)]['ticker'],len(v)) for k,v in sorted(examples.items(),key=lambda t:-len(t[1]))[:3]])
    save(PACK/'observed.bin',visible)
    save(R/'observed.json',stats)
if __name__=='__main__':assemble_mentions()
