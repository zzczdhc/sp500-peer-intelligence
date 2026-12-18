"""Question-specific company retrieval. Static and learned features are available for new text."""
from pathlib import Path
from collections import defaultdict
import argparse,json,time,os
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
import lightgbm as lgb
from theme_lists import topics,labels,folds,holdout
from theme_vectors import BASE,OUT,query_features,queries
from similarity import Universe,sorted_ids
from statements import digest

MODELS=Path("models/theme")
RESULT=Path("results/theme")
FIRM="business fund bge finbert sections lsa cbow fusion scale_text".split()
FIXED="title_bm25 words bm25 q_plain q_sem q_full short_sem q_top3 search size_search coverage business_peak risk_peak mda_peak attended75 query_focal focal_business joint_fixed".split()
LEARNED="topic_model conditioned rrf hybrid".split()
GENERAL="business fund bge".split()
STANDALONE="topic_model words bm25 title_bm25 q_sem q_full q_top3 search size_search coverage q_plain short_sem".split()
QFEATURES="""words bm25 title_bm25 title_words q_plain q_sem short_sem q_top3 q_contrast q_full
business_peak business_doc risk_peak mda_peak risk_doc mda_doc risk_top mda_top
pct_words pct_bm25 pct_title_bm25 pct_q_full pct_q_sem pct_q_top3 pct_short_sem
z_words z_title_words z_bm25 z_title_bm25 z_q_top3 z_q_sem z_q_full z_short_sem z_risk_peak z_mda_peak
level_sales level_assets level_public level_staff level_length level_tags level_staff_ratio
coverage search capacity size_search""".split()

def pool_top(x,n=10):
    return np.argsort(-x,axis=-1,kind="stable")[...,:n]
def votes(r1,r2):
    score=defaultdict(float)
    for weight,order in [(1.,r1),(1.,r2)]:
        for k,i in enumerate(order[:100]):score[int(i)]+=weight/(20+k+1)
    return sorted(score,key=lambda j:(-score[j],j))[:100]

class FilingSearch:
    """Use the entire dated filing pool, without requiring any portfolio membership."""
    def __init__(self,y,tnic=False,custom=False):
        a=self.a=Universe(y,True,tnic)
        n=self.n=a.n
        self.y=y
        with np.load(BASE/f"dense/passage_{y}.npz") as data:
            assert np.array_equal(data["acc"],a.d.acc)
            self.passages=normalize(data["vector"].astype("f"))
            self.pooled=data["pooled"]
            self.chars=data["chars"]
        with np.load(BASE/f"dense/finance_{y}.npz") as f:
            assert np.array_equal(f["acc"],a.d.acc)
            self.finbert=f["vector"]
        self.names=topics()
        if not custom:
            self.q=dict(np.load(OUT/f"queries_{y}.npz"))
            self.loc=dict(np.load(OUT/f"loc_{y}.npz"))
            self.keys=self.names.topic.tolist()
        self.shared={"finbert":self.finbert@self.finbert.T,"full_product":self.pooled@self.pooled.T}
        self.shared.update({"business":a.mat["business"],"fsb":a.mat["fsb"],"bge":a.mat["bge"]})
    def custom(self,title,description):
        t=pd.DataFrame([dict(topic="custom",title=title,description=description)])
        enc=queries(t)
        self.q,self.loc=query_features(self.y,t,enc,self.a.d)
        self.names=t;self.keys=["custom"]
    def topic(self,k):
        t=self.keys.index(k)
        table=pd.DataFrame({name:self.q[name][t] for name in QFEATURES})
        assert "cik" not in table
        return table
    def passages_for(self,k):
        p=self.keys.index(k)
        return {s:self.passages[self.loc[s][p]] for s in ["plain","attended"]}
    def candidates(self,k,ii,all_ranks=False):
        z=self.keys.index(k)
        ii=np.asarray(ii,dtype=int)
        a=self.a
        n=self.n
        q=lambda name:self.q[name][z]
        table=a.compare(ii)
        for name,r in self.shared.items():table[name]=r[ii]
        focus=self.passages_for(k)
        for key,emb in focus.items():table["local_"+key]=emb[ii]@emb.T
        table["attended75"]=.75*q("q_plain")+.25*table["local_plain"]
        table["query_focal"]=.75*q("q_sem")+.25*table["local_attended"]
        table["focal_business"]=.72*q("search")+.28*table["sections"]
        table["joint_fixed"]=.64*q("size_search")+.18*table["local_attended"]+.18*table["sections"]
        keep=np.zeros((len(ii),a.n),dtype=bool)
        for name,cut in [("search",220),("size_search",160),("q_sem",100),("bm25",90),("capacity",60)]:
            keep[:,pool_top(q(name),cut)]=True
        for name,cut in [("business",105),("attended75",85),("joint_fixed",150),("sections",70)]:
            keep[np.arange(len(ii))[:,None],sorted_ids(table[name],cut,ii)]=True
        keep[np.arange(len(ii)),ii]=False
        row,col=np.nonzero(keep)
        fields={name:q(name)[col] for name in QFEATURES}
        for name in ["business","bge","lsa","cbow","sections","risk","mda","fund","size","fsb","sic2","sic3","finbert",
                     "full_product","local_plain","local_attended","attended75","joint_fixed"]:
            fields["firm_"+name]=table[name][row,col].astype("f")
        for name in ["q_sem","q_top3","bm25","words","search","capacity","level_sales","level_public"]:
            fields["absdiff_"+name]=np.abs(q(name)[ii[row]]-q(name)[col])
        for name in ["search","q_full","q_sem","bm25","level_sales","level_public"]:
            fields["focal_"+name]=q(name)[ii[row]]
        x=pd.DataFrame(fields)
        assert not set(x).intersection({"cik","name","id","year","holding","topic","ticker","series_id"})
        baselines={}
        if all_ranks:
            for name in FIRM+FIXED:
                a0=table[name] if name in table else np.broadcast_to(q(name),keep.shape)
                baselines[name]=sorted_ids(a0,100,ii)
            for name in ["sic2","sic3","tnic"]:
                if name in table:
                    baselines[name]=[np.flatnonzero(v&(np.arange(n)!=i)) for i,v in zip(ii,table[name])]
        return x,row,col,keep,baselines
    def infer(self,k,ii,models,full=True,batch=72):
        """Yield candidate sets. Evaluation callers add positives after this returns."""
        qt=self.topic(k)
        qlog=models["topic_model"].predict(qt[models["topic_model"].feature_name()],raw_score=True,num_threads=2)
        for st in range(0,len(ii),batch):
            ids=np.asarray(ii[st:st+batch],dtype=int)
            x,row,col,keep,lists=self.candidates(k,ids,all_ranks=full)
            booster=models["conditioned"]
            logits=booster.predict(x[booster.feature_name()],raw_score=True,num_threads=3)
            dense=np.full(keep.shape,-1e10,dtype="f")
            dense[row,col]=logits
            first=sorted_ids(dense,100,ids)
            assert keep[np.arange(len(ids))[:,None],first].all()
            lists["conditioned"]=first
            second=sorted_ids(np.broadcast_to(qlog,keep.shape),100,ids)
            lists["topic_model"]=second
            # The learned score scale is comparable across the two query-balanced losses.
            lists["hybrid"]=sorted_ids(.65*dense+.35*qlog[None,:],100,ids)
            lists["rrf"]=[votes(r,s) for r,s in zip(first,second)]
            yield ids,lists,keep
def training_data(engine,links):
    packs={m:[] for m in ("topic_model","conditioned")}
    all_keys={m:[] for m in packs}
    positives={m:[] for m in packs}
    weights={m:[] for m in packs}
    for k,g in links.groupby("topic"):
        count=g.series_id.nunique()
        topic_x=engine.topic(k)
        for sid,r in g.groupby("series_id"):
            yes=np.zeros(engine.n,dtype=int)
            ii=np.asarray(sorted(engine.a.lookup[c] for c in r.cik),dtype=int)
            yes[ii]=1
            # Use every entrant for the topic model and 12 deterministic seeds per
            # fund for the costlier conditional model. All seeds are used in evaluation.
            seeds=np.random.default_rng(int(sid[1:])+734).choice(ii,size=min(len(ii),12),replace=False)
            pair_x,row,col,_,_=engine.candidates(k,seeds)
            for key,x,hit,group,gnum in [
                    ("topic_model",topic_x,yes,np.zeros(len(yes),dtype=int),1),
                    ("conditioned",pair_x,yes[col],row,len(seeds))]:
                pos=np.bincount(group,weights=hit,minlength=gnum)
                neg=np.bincount(group,weights=1-hit,minlength=gnum)
                mass=np.where(hit>0,1/np.maximum(pos[group],1),1/np.maximum(neg[group],1))
                packs[key].append(x)
                positives[key].append(hit)
                weights[key].append((mass*1250/(count*gnum)).astype("f"))
                all_keys[key].append(np.full(len(hit),folds(k),dtype="i"))
    return {k:(pd.concat(packs[k],ignore_index=True),np.concatenate(positives[k]),np.concatenate(weights[k]),np.concatenate(all_keys[k])) for k in packs}
def fit(data,excluded=None):
    models={}
    for name,(x,y,w,f) in data.items():
        on=np.ones(len(f),dtype=bool) if excluded is None else (f!=excluded)
        assert int(np.sum(y[on]))>100
        model=lgb.LGBMClassifier(n_estimators=84,learning_rate=.055,num_leaves=9,max_depth=4,
                min_child_samples=95,reg_lambda=3.,max_bin=96,feature_fraction=.78,random_state=463,
                force_col_wise=True,deterministic=True,n_jobs=3,verbosity=-1)
        model.fit(x.loc[on],y[on],sample_weight=w[on])
        b=models[name]=model.booster_
        if excluded is None:b.save_model(str(MODELS/f"{name}.txt"))
        print("Theme model",name,excluded,int(on.sum()),int(y[on].sum()),[b.feature_name()[i] for i in np.argsort(-b.feature_importance("gain"))[:4]],flush=True)
    return models
def load():
    spec=json.loads((MODELS/"selection.json").read_text())
    for f,h in spec["files"].items():
        assert digest(Path(f))==h,f
    m={k:lgb.Booster(model_file=str(MODELS/f"{k}.txt")) for k in ["topic_model","conditioned"]}
    return spec,m

