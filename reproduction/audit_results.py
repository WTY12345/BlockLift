from collections import Counter
import csv,hashlib,json,os,re
from pathlib import Path
from statistics import median

import argparse
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("--inputs", type=Path, default=root/"benchmark/instances")
args=parser.parse_args()
raw=root/"data"
sup=root/"ablation"
def csvs(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def jls(p):
    return [json.loads(l) for l in p.read_text("utf-8-sig").splitlines()]
def key(x):return tuple(Path(x[k]).name for k in ("graph","endpoints"))

rows=csvs(raw/"core-paper-per-instance.csv")
idx={key(x):x for x in rows}
assert len(idx)==len(rows)==693
with (root/"benchmark/core-693.csv").open(encoding="utf-8-sig",newline="") as f:
    manifest={tuple(Path(x).name for x in row) for row in csv.reader(f)}
assert manifest==set(idx)
d=(raw/"all_results.csv").read_bytes()
assert hashlib.sha256(d).hexdigest()=="04dfcb217e7bdc5bc18da12fd7671b90ef20121df57e8b78de063bca07bf9331"
hits={}
arms={"v47-d1-d2","nuasp","paris","reconfaigeration"}
seen=set()
for v in csvs(raw/"all_results.csv"):
    k=(v["col_file"],v["dat_file"])
    a=v["solver"]
    if k not in idx or a not in arms:continue
    z=(a,k)
    assert z not in seen
    seen.add(z)
    if (v["status"],v["result"])==("OK","YES"):
        assert idx[k]["status"]=="found"
        hits[z]=int(idx[k]["length"])-int(v["transition_length"])
assert len(seen)==4*693
assert {a:(sum(x<0 for x in h),sum(x==0 for x in h),sum(x>0 for x in h))
    for a in arms for h in [[v for (c,_),v in hits.items() if c==a]]}=={
    "v47-d1-d2":(0,477,0),"nuasp":(0,432,0),"paris":(33,392,0),"reconfaigeration":(0,250,0)}
def read_ends(p):
    l=[list(map(int,re.findall(r"\d+",x))) for x in p.read_text().splitlines() if x and x[0].lower() in "st"]
    return tuple(set(x) for x in l)
for x in rows:
    a,b=read_ends(args.inputs/x["endpoints"])
    assert len(a)==len(b)
    if x["length"]:
        assert len(b-a)==int(x["endpoint_bound"])
        assert int(x["length"])>=len(b-a)
exact={key(x) for x in rows if x["length"] and x["external_exact"]==x["length"]}
assert len(exact)==484
assert sum(x["optimality_evidence"]=="endpoint_lower_bound" for x in rows)==374
assert all(key(x) in exact for x in rows if x["optimality_evidence"]=="endpoint_lower_bound")
assert {k for a,k in hits if a=="v47-d1-d2"}<=exact
assert sum(x["optimality_evidence"]=="solver_certificate" and key(x) not in exact for x in rows)==26
print("Verified 693 keys, 2772 baseline rows, endpoint lower bounds and path-length evidence")

factor=jls(sup/"693例四组消融.jsonl")
assert len(factor)==693 and set(map(key,factor))==manifest
def done(x,b):return x["seconds"]<=b and x["status"] in {"found","unreachable"}
for c in factor:
    assert set(c["arms"])=={"00","10","01","11"}
    for x in c["arms"].values():
        assert x["in_budget"]==(x["seconds"]<=c["budget"])
        if done(x,c["budget"]):assert x["status"]==idx[key(c)]["status"]
totals={a:Counter(c["arms"][a]["status"] for c in factor if done(c["arms"][a],1)) for a in factor[0]["arms"]}
assert [sum(totals[a].values()) for a in ("00","10","01","11")]==[463,586,541,664]
pair_times=[]
for c in factor:
    x,y=(c["arms"][a] for a in ("01","11"))
    if done(x,1) and done(y,1) and min(x["seconds"],y["seconds"])>=.01 and (x["status"],x["length"])==(y["status"],y["length"]):
        pair_times.append(x["seconds"]/y["seconds"])
assert len(pair_times)==229 and round(median(pair_times),3)==.998
prefix=jls(sup/"跨图族摘要消融.jsonl")
assert len(prefix)==121 and len({c["group"] for c in prefix})==14
pdone=Counter(); pgroup=Counter(); outcomes=Counter()
for r in prefix:
    assert len(r["repeats"])==3
    arms={a:[x[a] for x in r["repeats"]] for a in ("on","off")}
    success={a:all(x["in_budget"] and x["status"] in ("found","unreachable") for x in xs) for a,xs in arms.items()}
    for a,s in success.items():
        pdone[a]+=s
        if s:pgroup[r["group"],a]+=1
    if not all(success.values()):continue
    outcomes["paired"]+=1
    x,y=(arms[a] for a in ("off","on"))
    outcomes["fewer"]+=median(z["len_product"] for z in y)<median(z["len_product"] for z in x)
    outcomes["faster"]+=median(z["elapsed"] for z in y)<median(z["elapsed"] for z in x)
    outcomes["equal"]+=x[-1]["length"]==y[-1]["length"]
    outcomes["longer"]+=x[-1]["length"]<y[-1]["length"]
assert dict(pdone)=={"on":114,"off":32}
assert sum(pgroup[g,"on"]>pgroup[g,"off"] for g in {r["group"] for r in prefix})==13
assert dict(outcomes)==dict(paired=32,fewer=27,faster=26,equal=20,longer=12)
print("Verified 2772 factorial calls, 726 prefix calls, and paired effects")

m=jls(raw/"matched-core-only.jsonl")
assert len(m)==40
complete=lambda v: all(x=="complete" for x in v["statuses"])
for r in m:
    assert complete(r["implicit"])
    for a in ("20000","200000"):
        x=r["core_only"][a]
        if complete(x):assert x["core_jumps"]==r["implicit"]["core_jumps"]
assert [sum(complete(r["core_only"][a]) for r in m) for a in ("20000","200000")]==[37,38]
hi=next(r for r in m if r["family"]=="detour" and r["pairs"]==1024)
assert hi["implicit"]["length"]==1025 and round(hi["implicit"]["seconds"]*1000,2)==6.22
assert hi["core_only"]["200000"]["status"]=="state_cap"
lo=jls(raw/"matched-large-cap.jsonl")
v=next(x for x in lo if x["family"]=="detour")["core_only"]["1000000"]
assert complete(v) and v["work"]==781839 and round(v["seconds"],2)==4.60 and v["length"]==1025
assert next(x for x in lo if x["family"]=="frozen")["core_only"]["1000000"]["status"]=="state_cap"
print("Verified 40 matched inputs, both A* caps, and 2 large-cap cases")

machine=jls(sup/"公开求解器同机逐例.jsonl")
assert len(machine)==28
rr=[x["results"] for x in machine]
both=[x for x in rr if all(v["status"]=="found" for v in x.values())]
assert len(both)==10 and all(x["BlockLift"]["length"]==x["ReconfAIGERation"]["length"] for x in both)
assert Counter(x["BlockLift"]["status"] for x in rr)==dict(found=25,unreachable=3)
assert Counter(x["ReconfAIGERation"]["status"] for x in rr)==dict(found=10,budget=18)
for k,v in dict(BlockLift=.628,ReconfAIGERation=.018).items():assert round(median(x[k]["wall_seconds"] for x in both),3)==v
print("Verified 28 machine-comparison rows and 10 paired times")

