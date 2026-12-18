"""Recompute the reported point estimates. Python 3.9+ standard library, no network."""
from collections import defaultdict
from pathlib import Path
from statistics import fmean as mean
import csv, hashlib, json, math, os

D = Path(__file__).resolve().parent

def read(name):
    with (D / (name + ".csv")).open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)

def ids(text, size=None):
    values = text.split()
    assert len(values) == len(set(values)) and (size is None or len(values) == size)
    return values

def key(r):
    return r["year"], r["cik"]

def pct(firm, peers, values, minimum):
    # A missing value never counts as zero. A tie gets half a point.
    assert firm not in peers and set(peers) <= values.keys()
    x = values[firm]
    v = [values[i] for i in peers if values[i] is not None]
    if x is None or len(v) < minimum:
        return None
    return 100 * mean((z < x) + 0.5 * (z == x) for z in v)

def pay(universe):
    target, past = {}, {}
    for r in read("pay_references"):
        y, c = key(r)
        g = set(ids(r["members"]))
        assert y+"-03-31" < r["filed"] <= y+"-06-30" and len(g) >= 4
        assert c not in g and g <= universe[y].keys() and (y,c) not in target
        target[y,c] = g
    for r in read("prior"):
        y, c = key(r)
        assert r["filed"] < y+"-03-31" and (y,c) not in past
        past[y,c] = pct(c, ids(r["measured_members"]), universe[y], 3)
        assert past[y,c] is not None
    weights = json.loads((D / "weights.json").read_text())
    scores = defaultdict(list)
    seen = set()
    for r in read("pay_orders"):
        y, c = key(r)
        assert (y,c) not in seen
        seen.add((y,c))
        group, v = target[y,c], universe[y]
        actual = pct(c, group, v, 5)
        all_peers = v.keys() - {c}
        broad = pct(c, all_peers, v, 3) if actual is not None else None
        for method in ("fixed", "model"):
            ranked = ids(r[method], 100)
            assert c not in ranked and set(ranked) <= all_peers
            hits = len(group.intersection(ranked[:10]))
            scores[method+"_hits"].append(hits)
            scores[method+"_recall"].append(hits / len(group))
            if actual is None:
                continue
            estimates = [pct(c, ranked[:n], v, 3) for n in (5,10,20,40,80,100)] + [broad]
            assert len(weights[method]) == 7 and math.isclose(sum(weights[method]), 1)
            mix = sum(w * (broad if x is None else x) for x,w in zip(estimates,weights[method]))
            scores[method+"_rank_error"].append(abs(mix - actual))
            scores[method+"_history_first_error"].append(abs(past.get((y,c), mix) - actual))
    assert seen == target.keys() and past.keys() <= seen
    pay_result = dict(lists=len(seen), companies=len({c for y,c in seen}),
        names=sum(map(len,target.values())), found=sum(scores["model_hits"]),
        rank_cases=len(scores["model_rank_error"]), usable_history=len(past),
        **{m:mean(v) for m,v in scores.items()})
    # Check additions on lists that changed and hits over all supported lists.
    totals = defaultdict(list)
    contexts = set()
    for r in read("addition_orders"):
        y,c = key(r)
        old = set(ids(r["earlier"]))
        assert len(old)>=4 and c not in old and old <= universe[y].keys()
        assert (y,c) not in contexts
        contexts.add((y,c))
        new = target[y,c] - old
        for method in ("original","refit","with_group"):
            top = set(ids(r[method],10))
            assert top <= universe[y].keys() and not top.intersection(old | {c})
            hits = len(top & new)
            totals[method+"_hits"].append(hits)
            if new:
                totals[method+"_recall"].append(hits / len(new))
    expansion = dict(lists=len(contexts), changed=len(totals["refit_recall"]),
                     **{m:mean(v) for m,v in totals.items()})
    # Independent company sample. Reconstruct the target from financial values.
    other = defaultdict(list)
    unique = set()
    for r in read("transfer"):
        y,c = key(r)
        assert (y,c) not in unique and y+"-03-31" < r["filed"] <= y+"-11-30"
        unique.add((y,c))
        truth = pct(c, ids(r["members"]), universe[y], 5)
        if truth is not None:
            for model in ("company_model","with_peer"):
                p = float(r[model])
                assert math.isfinite(p)
                other[model].append(abs(p-truth))
    assert not ({c for _,c in unique} & {c for _,c in seen})
    transfer = dict(lists=len(unique), rank_cases=len(other["company_model"]),
        relative_reduction=1-mean(other["with_peer"])/mean(other["company_model"]),
        **{m+"_error":mean(v) for m,v in other.items()})
    return dict(pay=pay_result, additions=expansion, transfer=transfer)

def themes(universe):
    order = {}
    methods = ("fixed", "topic_only", "model")
    for r in read("theme_orders"):
        y,c = key(r)
        lookup = (y, r["topic"], c)
        assert lookup not in order and c in universe[y]
        order[lookup] = {k:set(ids(r[k],10)) for k in methods}
        for group in order[lookup].values():
            assert c not in group and group <= universe[y].keys()
    # Within each fund, every linked company gets a turn as focal issuer.
    measures = defaultdict(list)
    used, funds, unseen = set(), set(), set()
    cases = new_cases = 0
    for r in read("funds"):
        y, topic, fund = r["year"], r["topic"], r["fund"]
        members = set(ids(r["members"]))
        assert y+"-03-31" < r["as_of"] <= r["filed"] and 10<=len(members)<=100
        assert (y,fund) not in funds
        funds.add((y,fund))
        cases += len(members)
        if r["trained"] == "0":
            unseen.add(topic)
            new_cases += len(members)
        for c in members:
            lookup = (y,topic,c)
            used.add(lookup)
            for model, top in order[lookup].items():
                hits = len(top & (members - {c}))
                measures[model+"_hits",topic,y,fund].append(hits)
                measures[model+"_recall",topic,y,fund].append(hits / (len(members)-1))
    assert used == order.keys()
    # Equal weight per fund, then per year, then per topic.
    for _ in range(2):
        higher = defaultdict(list)
        for group, values in measures.items():
            higher[group[:-1]].append(mean(values))
        measures = higher
    final = defaultdict(list)
    for (measure,topic),values in measures.items():
        final[measure].append(mean(values))
        if topic in unseen:
            final["unseen_"+measure].append(mean(values))
    return dict(fund_years=len(funds), topics=len(final["fixed_hits"]), cases=cases,
                unseen_topics=len(unseen), unseen_cases=new_cases, requests=len(used),
                **{name:mean(v) for name,v in final.items()})

def run():
    if not __debug__ or not os.getenv("SLURM_JOB_ID"):
        raise SystemExit("Run without -O on a Slurm compute node.")
    receipt = json.loads((D / "inputs.json").read_text())
    for file, sha in receipt["inputs"].items():
        assert Path(file).name == file
        assert hashlib.sha256((D / file).read_bytes()).hexdigest() == sha, file
    universe = defaultdict(dict)
    for r in read("companies"):
        y,c = key(r)
        assert c not in universe[y] and r["available"] <= y+"-03-31"
        revenue, op = float(r["revenue"]), r["operating_income"]
        assert revenue >= 1e7
        universe[y][c] = 100 * (float(op)/revenue) if op else None
    return dict(companies_by_year={y:len(v) for y,v in universe.items()},
                **pay(universe), topics=themes(universe))

if __name__=="__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))

