"""Macro-aggregate first by ETF and then by topic. The clustering unit is the topic."""
from pathlib import Path
from collections import defaultdict
import argparse,json,time,os
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from theme_model import (FilingSearch,MODELS,RESULT,BASE,OUT,FIRM,FIXED,LEARNED,STANDALONE,training_data,
                         fit,load,labels,topics,folds,holdout,pool_top,digest)
from retrieval_metrics import ordered,tied,D,DD
from intervals import paired

GROUP=["sic2","sic3","tnic"]
IMPLEMENTATION=["theme_lists.py","theme_model.py","theme_vectors.py","theme_evaluation.py","topics.tsv","passage_tokens.py",
                "passage_encode.py","theme_protocol.md","theme_checks.md","models/theme/topic_model.txt","models/theme/conditioned.txt"]
CONTROLS=["business","fund","scale_text","bge","finbert","sic2","sic3","tnic","attended75","q_sem","search","size_search","joint_fixed","bm25"]
METRICS=["recall5","recall10","hits10","ndcg10","recall20","one10","three10","support"]
def score_pack(year,topic,sid,ii,refs,lists,old=False):
    vals=[]
    assert refs[ii].all()
    n=int(refs.sum())-1
    for model,indices in lists.items():
        if model not in GROUP:
            a=np.stack([np.asarray(line[:20],dtype=int) for line in indices])
            assert a.shape==(len(ii),20) and not (ii[:,None]==a).any()
            hit=refs[a]
            count=hit[:,:10].sum(1)
            vals.append(dict(year=year,topic=topic,series=sid,method=model,queries=len(ii),positives=n,
                recall5=hit[:,:5].sum(1).mean()/n,recall10=count.mean()/n,hits10=count.mean(),
                ndcg10=(hit[:,:10]@D[:10]).mean()/DD[min(n,10)],recall20=hit.sum(1).mean()/n,
                one10=(count>=1).mean(),three10=(count>=3).mean(),support=1.))
        else:
            metrics=[]
            for i,values in zip(ii,indices):
                relevant=set(np.flatnonzero(refs));relevant.remove(i)
                t=tied(values,relevant)
                t.update(three10=np.nan,support=float(len(values)>0))
                metrics.append([t[k] for k in METRICS])
            row=np.asarray(metrics).mean(0)
            vals.append(dict(year=year,topic=topic,series=sid,method=model,queries=len(ii),positives=n,**dict(zip(METRICS,row))))
    return vals

def chunk(engine,t,k,models,proof=False):
    issuer=engine.a.cik
    lookup=engine.a.lookup
    ids=np.asarray(sorted({lookup[c] for c in t.cik}),dtype=int)
    order=defaultdict(list);support=[]
    for batch,lists,stage in engine.infer(k,ids,models):
        for name,rows in lists.items():order[name].extend(rows)
        support.extend(stage)
    stage=np.stack(support)
    reverse={i:pos for pos,i in enumerate(ids)}
    allrows=[];cases=[];links=[];n=0
    for sid,u in t.groupby("series_id"):
        ref=np.zeros(engine.n,dtype=bool)
        ix=np.asarray(sorted(lookup[c] for c in u.cik),dtype=int)
        ref[ix]=True;n+=len(ix)
        within=np.asarray([reverse[i] for i in ix])
        ranks={m:[v[j] for j in within] for m,v in order.items()}
        values=score_pack(engine.y,k,sid,ix,ref,ranks)
        for r in values:
            r["trial"]=bool(holdout(k));r["cv"]=int(folds(k))
            r["stage_coverage"]=float(stage[np.ix_(within,ix)].sum()/len(ix)/(len(ix)-1))
            r["stage_size"]=float(stage[within].sum(1).mean())
        allrows.extend(values)
        if proof:
            for method in proof:
                for i,peers in zip(ix,ranks[method]):
                    assert i not in peers and len(set(peers))==len(peers)
                    hits=ref[peers[:20]].astype(int)
                    cases.append((engine.y,k,sid,int(issuer[i]),method,len(ix)-1,int(hits[:10].sum()),
                                 " ".join(map(str,issuer[peers[:20]])),"".join(map(str,hits))))
    assert n==len(t)
    return allrows,cases
def score(engine,d,models,show=False):
    rows=[];cases=[];began=time.time()
    for i,(k,t) in enumerate(d.groupby("topic")):
        r,e=chunk(engine,t,k,models,show)
        rows.extend(r);cases.extend(e)
        if i%10==0:print("Theme",engine.y,i,k,len(rows),round(time.time()-began,1),flush=True)
    df=pd.DataFrame(rows)
    if show:
        ev=pd.DataFrame(cases,columns="year topic series cik method reachable hits top20 flags".split())
        assert len(ev)==len(d)*len(show)
        ev.to_parquet(RESULT/f"rankings_{engine.y}.parquet",index=False)
    return df
def macro(d):
    f=d.groupby(["method","topic","year"])[METRICS].mean().reset_index()
    t=f.groupby(["method","topic"])[METRICS].mean().reset_index()
    tab=t.groupby("method")[METRICS].mean()
    tab.insert(0,"queries",d.groupby("method").queries.sum())
    tab.insert(1,"groups",d.groupby("method").size())
    tab.insert(2,"themes",d.groupby("method").topic.nunique())
    return tab.sort_values("recall10",ascending=False),f,t
def contrast(d,best,refs,tag,metric):
    out=[]
    left=d[d.method==best][["year","topic","series",metric]].rename(columns={metric:"score"})
    for other in dict.fromkeys(refs):
        if other==best:continue
        pairs=d[d.method==other].merge(left,on=["year","topic","series"],validate="1:1").dropna(subset=[metric,"score"])
        if not len(pairs):continue
        a=pairs.groupby(["topic","year"])[["score",metric]].mean().groupby("topic").mean()
        delta=a.score-a[metric]
        out.append(dict(sample=tag,method=best,control=other,metric=metric,selected=a.score.mean(),baseline=a[metric].mean(),
               groups=len(pairs),queries=pairs.queries.sum(),wins=int((delta>0).sum()),**paired(delta,a.index)))
    return pd.DataFrame(out)
def select():
    MODELS.mkdir(exist_ok=True,parents=True);RESULT.mkdir(exist_ok=True,parents=True)
    t=labels(2024)
    dev=t[~t.heldout]
    assert not set(dev.topic)&set(t[t.heldout].topic)
    e=FilingSearch(2024,tnic=True)
    print("Development",len(dev),dev.topic.nunique(),dev.series_id.nunique(),flush=True)
    data=training_data(e,dev)
    docs=[]
    for fold in range(4):
        test=dev[dev.cv==fold]
        assert all(folds(k)==fold for k in test.topic.unique())
        models=fit(data,fold)
        docs.append(score(e,test,models))
    d=pd.concat(docs,ignore_index=True)
    d.to_csv(RESULT/"oof.csv",index=False)
    tab,_,_=macro(d)
    tab.to_csv(RESULT/"cv.csv")
    print(tab[["themes","queries","recall10","hits10","ndcg10"]].round(4).to_string())
    choose=lambda names:tab.loc[names].reset_index().sort_values(["recall10","ndcg10","method"],ascending=[False,False,True]).method.iloc[0]
    pick=choose(LEARNED)
    control=choose(FIXED+FIRM)
    speaker=choose(FIRM)
    query=choose(STANDALONE)
    options=list(dict.fromkeys([pick,control,query,speaker,"attended75","business","topic_model","conditioned","joint_fixed"]))
    _=fit(data,None)
    spec=dict(selected=pick,control=control,focal=speaker,question=query,proof=options,train=sorted(dev.topic.unique().tolist()),
          unseen=sorted(set(topics().topic)-set(dev.topic)),baseline=FIXED,learners=LEARNED,
          files={f:digest(Path(f)) for f in IMPLEMENTATION},hash=digest(BASE/"links_2024.parquet"),
          n_training_queries=int(len(dev)),n_training_funds=int(dev.series_id.nunique()))
    assert not (MODELS/"selection.json").exists()
    (MODELS/"selection.json").write_text(json.dumps(spec,indent=2))
    print("THEME_SELECTED",pick,control,query,speaker,flush=True)
def test():
    spec,models=load()
    results=[]
    for y in [2025,2026]:
        t=labels(y)
        e=FilingSearch(y,tnic=True)
        results.append(score(e,t,models,show=spec["proof"]))
        del e
    d=pd.concat(results,ignore_index=True)
    assert not d.duplicated(["topic","year","series","method"]).any()
    d["unseen"]=~d.topic.isin(spec["train"])
    d.to_csv(RESULT/"fund_metrics.csv",index=False)
    tab,year,per=macro(d)
    tab.to_csv(RESULT/"test.csv");year.to_csv(RESULT/"topic_year.csv",index=False);per.to_csv(RESULT/"per_topic.csv",index=False)
    pick=spec["selected"];ref=spec["control"]
    others=list(dict.fromkeys([ref,spec["focal"],spec["question"]]+CONTROLS+STANDALONE+LEARNED))
    tests=[]
    for metric in ["recall10","ndcg10","hits10","recall5","recall20","three10","one10"]:
        tests.append(contrast(d,pick,others,"all",metric))
    narrower=[ref,spec["question"],spec["focal"],"joint_fixed","attended75","business","topic_model","conditioned","q_sem"]
    for sample,g in [("unseen",d[d.unseen]),("trained",d[~d.unseen]),("heldout",d[d.trial]),*[(str(y),s) for y,s in d.groupby("year")]]:
        for metric in ["recall10","hits10","ndcg10"]:
            tests.append(contrast(g,pick,narrower,sample,metric))
    # Directly isolate the incremental effect of the focal issuer versus a trained topic query.
    tests.append(contrast(d,"conditioned",["topic_model"],"seed_check","recall10"))
    tests.append(contrast(d,"attended75",["q_plain"],"passage_check","recall10"))
    table=pd.concat(tests,ignore_index=True)
    table.to_csv(RESULT/"paired.csv",index=False)
    print(tab[["themes","queries","recall10","ndcg10","hits10"]].round(4).to_string())
    print(table[(table.metric=="recall10")&(table.control.isin([ref,"topic_model","attended75","business"]))][["sample","method","control","n","delta","lo","hi"]].round(4).to_string(index=False))
    print("THEME_RESULT_OK")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["select","test"])
    a=p.parse_args()
    with threadpool_limits(limits=3):
        (select if a.action=="select" else test)()

