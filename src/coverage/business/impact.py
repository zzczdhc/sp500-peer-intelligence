"""One-term-at-a-time counterfactual rankings. No fit and no change to deployed or locked lists."""
from finalists import all_inputs
from corpus import *
import gc
PACK=CACHE/'reader'
def ranks(row,ids,i):
    z=row.copy()
    z[i]=-np.inf
    perm=np.lexsort((ids,-z))
    assert perm[-1]==i and np.isfinite(z[perm[-2]])
    return np.argsort(perm)+1
def explain(y):
    f=P/'fixed'
    cfg=load(f/'protocol.json')
    assert digest(f/f'shortlist-{y}.json.gz')==load(f/f'index-{y}.json')['sha256']
    for file,dig in cfg['files'].items():assert digest(P/file)==dig
    selected=cfg['historical']
    d,x,m,r=all_inputs(y)
    ids=np.array([z['id'] for z in d])
    archive=load(f/f'shortlist-{y}.json.gz')
    terms=['focus_guard','focus_fit_nobge_term','focus_fit_nosic_bonus','focus_fit_noscale_penalty']
    # Text cues enter the learned term as well. A subtraction only removes the named final-score term.
    k=len(terms)
    hist=np.zeros((k,3),int)
    out=[];archive_match=0
    for i,q in enumerate(d):
        peers=r[selected][i,:10]
        assert ids[peers].tolist()==[a[1] for a in archive[str(q['id'])]]
        base=ranks(m[selected][i],ids,i)[peers]
        assert np.array_equal(base,np.arange(1,11))
        allr=np.asarray([ranks(m[term][i],ids,i)[peers] for term in terms])
        assert allr.min()>0 and allr.max()<len(ids)
        for j,term in enumerate(terms):
            for pos,which in enumerate(allr[j]):
                if which<=len(r[term][i]):
                    assert r[term][i,which-1]==peers[pos]
                    archive_match+=1
            hist[j]+=np.array([(allr[j]>base).sum(),(allr[j]==base).sum(),(allr[j]<base).sum()])
        # Include the peer CIK as a key so the UI can fail safely on misalignment.
        out.append([[int(ids[p]),*map(int,allr[:,z])] for z,p in enumerate(peers)])
        if q['id'] in DEMO:print('RANK IF OMITTED',y,q['id'],out[-1][:3])
    assert (hist.sum(axis=1)==10*len(d)).all()
    save(PACK/f'impact{y}.bin',out)
    report=dict(year=y,ordering=terms,verified_pairs=10*len(d),verified_where_top20=archive_match,
                direction_of_inclusion=['up','unchanged','down'],counts=hist.tolist(),universe=len(d),checksum=digest(PACK/f'impact{y}.bin'))
    save(R/f'impact-{y}.json',report)
    print('TERM_RANKS',y,hist.tolist(),archive_match)
    del d,x,m,r;gc.collect()
if __name__=='__main__':
    for y in (2026,2025):explain(y)
