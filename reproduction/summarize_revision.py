"""Summarize the audited CoRe run, paired ablation, and core-screening evidence."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent


def records(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(map(json.loads,stream))


def timing(seconds):
    times=sorted(seconds)
    return dict(median=median(times),p95=times[ceil(.95*len(times))-1],max=times[-1])


def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument("--run",type=Path,default=HERE/"data/reproduced-core-693.jsonl")
    q.add_argument("--factorial",type=Path,default=HERE/"ablation/693例四组消融.jsonl")
    q.add_argument("--screen",type=Path,default=HERE/"data/core-structure-693.jsonl")
    q.add_argument("--scaling",type=Path,default=HERE/"data/core-size-scaling.jsonl")
    q.add_argument("--output",type=Path,required=True)
    a=q.parse_args()
    run=records(a.run)
    four=records(a.factorial)
    screen=records(a.screen)
    scaling=records(a.scaling)
    assert len(run)==len(four)==len(screen)==693 and len(scaling)==15
    def complete(r, key):
        return r["arms"][key]["in_budget"] and r["arms"][key]["status"] in ("found","unreachable")
    def group(r):
        return r["family"].split("_wide")[0]
    signs={}
    for tag,off,on in (("special_off","00","10"),("special_on","01","11")):
        signs[tag]=dict(added=dict(Counter(group(r) for r in four if complete(r,on) and not complete(r,off))),
                        lost=dict(Counter(group(r) for r in four if complete(r,off) and not complete(r,on))))
    approved=[{k:r[k] for k in r if k not in ("moves","matching")} for r in screen if r["status"]=="certified"]
    details=dict(internal=timing(r["run"]["seconds"] for r in run),
                 cli=timing(r["command_seconds"] for r in run),
                 within15=dict(Counter(r["run"]["status"] for r in run if r["run"]["seconds"]<=15)),
                 factorial=signs, screen=dict(Counter(r["status"] for r in screen)),
                 screen_time=timing(r["screen_seconds"] for r in screen),
                 selected_core_distribution=dict(Counter(r["core_size"] for r in screen
                                                         if r["status"]=="selected_core_unsaturated")),
                 certified=approved, core_scaling_512=[r for r in scaling if r["pairs"]==512])
    a.output.parent.mkdir(exist_ok=True,parents=True)
    text=json.dumps(details,indent=2)+"\n"
    a.output.write_text(text,encoding="utf-8")
    print(text)


if __name__=="__main__":
    main()
