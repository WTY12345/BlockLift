"""Vary the supplied core size on a matched-exterior detour family."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from core_structure import independent_sets, solve
from verify_benchmark import explicit


def case(extra, b):
    r = 3+2*extra
    v = [r+2*i+1 for i in range(b)]
    u = [x-1 for x in v]
    pairs = tuple(zip(u,v))
    core_pairs = [(3+2*i,4+2*i) for i in range(extra)]
    # Keep both endpoint placements feasible and force each core edge to change
    # before the last crossing, since the final exterior chooses v[0].
    edges = [(0,1),(1,2),(0,2),(0,v[0]),(2,u[0]),*pairs,*core_pairs]
    edges += list(zip(v,v[1:]))
    edges += [(1,u[i]) for i in range(2,b,2)]
    edges += [(left,v[0]) for left,_ in core_pairs]
    adj = [0]*(r+2*b)
    for a,z in edges:
        adj[a] |= 1 << z
        adj[z] |= 1 << a
    start = 1 | sum(1<<i for i in u) | sum(1<<x for x,_ in core_pairs)
    goal = (1<<2)|(1<<v[0])|sum(1<<i for i in u[1:])|sum(1<<y for _,y in core_pairs)
    core = tuple(range(r))
    return adj,start,goal,core,pairs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    with a.output.open("x",encoding="utf-8",buffering=1) as out:
        for extra in range(5):
            for b in (32,128,512):
                adj,s,t,core,pairs=case(extra,b)
                seconds=[]
                for _ in range(3):
                    began=perf_counter()
                    placements=independent_sets(adj,core,1+extra)
                    moves,d,queries=solve(adj,s,t,core,pairs,placements)
                    seconds.append(perf_counter()-began)
                    assert d==extra+2 and len(placements)==3*2**extra
                    explicit(adj,s,t,moves,len(moves))
                row=dict(core_size=len(core),pairs=b,core_placements=len(placements),core_jumps=d,
                         queries=queries,length=len(moves),median_seconds=median(seconds),seconds=seconds)
                out.write(json.dumps(row)+"\n")
                print(row,flush=True)

if __name__=="__main__":
    main()
