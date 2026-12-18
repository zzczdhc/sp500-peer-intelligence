"""Read this one first. Compute pay Recall@10 by literal set intersection."""
from pathlib import Path
import csv, os, statistics

if not os.environ.get("SLURM_JOB_ID"):
    raise SystemExit("Run this on a Slurm compute node.")
def rows(file):
    with Path(__file__).with_name(file).open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)

groups = {(r["year"],r["cik"]):set(r["members"].split()) for r in rows("pay_references.csv")}
for method in ["fixed","model"]:
    hits, recall = [], []
    for row in rows("pay_orders.csv"):
        names = groups[row["year"],row["cik"]]
        ten = row[method].split()[:10]
        found = len(names.intersection(ten))
        hits.append(found)
        recall.append(found/len(names))
    print(method, len(hits), f"hits@10 {statistics.mean(hits):.3f}",
          f"mean recall@10 {statistics.mean(recall):.2%}")

