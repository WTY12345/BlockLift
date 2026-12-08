"""Compare bounded decisions to BFS on independently generated queen moves."""
import argparse
import json
import random
import subprocess
from pathlib import Path
from itertools import permutations
from check_small import component, explicit_neighbors, to_rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cut",type=Path,required=True)
    p.add_argument("--balanced",type=Path,required=True)
    p.add_argument("--layer",type=Path)
    p.add_argument("--commute",action="store_true")
    p.add_argument("--tiered",action="store_true")
    p.add_argument("--threads",type=int,default=1)
    p.add_argument("--exhaustive-four",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    rng=random.Random(1208627)
    trials=checks=unreachable=0
    for n in (4,5,6):
        boards=set()
        for cols in permutations(range(n)):
            for hole in range(n):
                cells=[(r,c) for r,c in enumerate(cols) if r!=hole]
                if len({r+c for r,c in cells})==n-1 and len({r-c for r,c in cells})==n-1:
                    boards.add(frozenset(r*n+c for r,c in cells))
        ordered=sorted(boards,key=lambda board:sorted(board))
        if a.exhaustive_four and n==4:
            for start in ordered:
                distances=component(start,n)
                for goal in ordered:
                    exact=distances.get(goal)
                    bound=(exact-1 if exact else 8)
                    if exact is None:unreachable+=1
                    gap=len(start-goal)
                    for limit in sorted({bound,exact if exact is not None else 6}):
                        if limit<0:continue
                        cmd=[a.cut,str(max(0,limit-gap)),"3","10","6"]
                        if a.commute:cmd.append("--commute")
                        if a.tiered:cmd.append("--tiered")
                        if a.threads>1:cmd.extend(["--threads",str(a.threads)])
                        req=f"{n} {limit}\n{to_rows(start,n)}\n{to_rows(goal,n)}\n"
                        result=subprocess.run(cmd,input=req,text=True,capture_output=True,check=True)
                        head,*lines=result.stdout.splitlines()
                        assert int(head.split()[0])==int(exact is not None and exact<=limit)
                        if int(head.split()[0])==1:
                            at=start
                            for line in lines:
                                u,v=(int(x)-1 for x in line.split())
                                nxt=(at-{u})|{v};assert nxt in explicit_neighbors(at,n);at=nxt
                            assert at==goal and len(lines)<=limit
                        checks+=1
                    trials+=1
        for start in rng.sample(ordered,4):
            distances=component(start,n)
            for goal in rng.sample(sorted(distances,key=lambda board:sorted(board)),min(4,len(distances))):
                exact=distances[goal]
                if not exact:continue
                m=len(start-goal)
                cases=[("balanced",exact+2),("cut",exact-1),("cut",exact),("cut",exact+1)]
                if a.layer:cases.extend(("layer",exact+d) for d in (-1,0,1))
                for engine,bound in cases:
                    data=f"{n} {bound}\n{to_rows(start,n)}\n{to_rows(goal,n)}\n"
                    spare=max(0,bound-m)
                    cmd=([a.balanced,"100000","3"] if engine=="balanced" else
                         [a.cut,str(rng.randint(0,2*spare)),"3","10","6"])
                    if engine=="layer":cmd=[a.layer,str(rng.randint(0,2*spare)),"100000","3"]
                    if engine=="cut" and a.commute:cmd.append("--commute")
                    if engine=="cut" and a.tiered:cmd.append("--tiered")
                    if engine=="cut" and a.threads>1:cmd.extend(["--threads",str(a.threads)])
                    proc=subprocess.run(cmd,input=data,capture_output=True,text=True,check=True)
                    head,*moves=proc.stdout.splitlines()
                    values=list(map(int,head.split()))
                    if engine=="balanced":assert values[:2]==[exact,exact]
                    else:assert values[0]==int(exact<=bound)
                    if moves:
                        at=start
                        for line in moves:
                            u,v=(int(x)-1 for x in line.split())
                            nxt=(at-{u})|{v}
                            assert nxt in explicit_neighbors(at,n)
                            at=nxt
                        assert at==goal and exact<=len(moves)<=bound
                    checks+=1
                trials+=1
    result=dict(endpoint_pair_trials=trials,checks=checks,bfs_agreement=True,cut_filter_bits=64,
                all_four=a.exhaustive_four,unreachable_four_pairs=unreachable,seed=1208627)
    print(result)
    a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
