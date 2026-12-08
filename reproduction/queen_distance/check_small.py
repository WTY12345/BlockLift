"""Independently test each search lower bound against explicit state graphs."""
import argparse
from collections import deque
from itertools import permutations
import json
from pathlib import Path
from random import Random
import subprocess


def rook_moves(p,hole):
    for other in range(len(p)):
        if other==hole:
            continue
        yield p,other
        copy=list(p)
        copy[hole],copy[other]=copy[other],copy[hole]
        yield tuple(copy),hole
        yield tuple(copy),other


def rook_bound(p,hole,target_hole):
    seen=set()
    swaps=0
    required=set()
    for row in range(len(p)):
        if row in seen:
            continue
        cycle=set()
        at=row
        while at not in cycle:
            cycle.add(at)
            at=p[at]
        seen |= cycle
        swaps += len(cycle)-1
        if len(cycle)>1 or hole in cycle or target_hole in cycle:
            required.add(frozenset(cycle))
    same=any(hole in cycle and target_hole in cycle for cycle in required)
    return swaps+len(required)-1+int(same and len(required)>1)


def rook_crosscheck():
    tested=0
    largest_gap=0
    largest_improvement=0
    for n in range(2,8):
        goal=(tuple(range(n)),n-1)
        queue=deque([goal])
        distances={goal:0}
        while queue:
            state=queue.popleft()
            d=distances[state]
            h=rook_bound(*state,goal[1])
            assert h==d
            largest_gap=max(largest_gap,d-h)
            p,hole=state
            real_pieces={(r,c) for r,c in enumerate(p) if r!=hole}
            real_goal={(r,r) for r in range(n-1)}
            largest_improvement=max(largest_improvement,h-len(real_goal-real_pieces))
            for nxt in rook_moves(*state):
                if nxt not in distances:
                    distances[nxt]=d+1
                    queue.append(nxt)
        tested+=len(distances)
    return {"states":tested,"max_exact_minus_bound":largest_gap,"max_gain_over_difference":largest_improvement}


def explicit_neighbors(state,n):
    for remove in state:
        fixed=state-{remove}
        for v in range(n*n):
            if v in state:
                continue
            x,y=divmod(v,n)
            legal=True
            for u in fixed:
                r,c=divmod(u,n)
                if r==x or c==y or abs(r-x)==abs(c-y):
                    legal=False
                    break
            if legal:
                yield frozenset(fixed|{v})


def component(start,n):
    queue=deque([start])
    dist={start:0}
    while queue:
        at=queue.popleft()
        for nxt in explicit_neighbors(at,n):
            if nxt not in dist:
                dist[nxt]=dist[at]+1
                queue.append(nxt)
    return dist


def to_rows(state,n):
    rows=[n]*n
    for v in state:
        r,c=divmod(v,n)
        rows[r]=c
    return " ".join(map(str,rows))


def queen_crosscheck(binary):
    rng=Random(1208)
    tested=0
    for n in range(4,9):
        starts=[]
        for choices in permutations(range(n)):
            for hole in range(n):
                squares=frozenset(r*n+c for r,c in enumerate(choices) if r!=hole)
                a={r-c for r,c in (divmod(v,n) for v in squares)}
                b={r+c for r,c in (divmod(v,n) for v in squares)}
                if len(a)==len(b)==n-1:
                    starts.append(squares)
        starts=sorted(set(starts),key=lambda x:sorted(x))
        for index,source in enumerate(rng.sample(starts,5)):
            distances=component(source,n)
            for target in rng.sample(list(distances),min(6,len(distances))):
                exact=distances[target]
                data=f"{n} {exact+3}\n{to_rows(source,n)}\n{to_rows(target,n)}\n"
                cmd=[str(binary.resolve()),"5","1000000","100000","256" if index%2 else "0","1"]
                result=subprocess.run(cmd,input=data,text=True,capture_output=True,check=True)
                lines=result.stdout.splitlines()
                complete,found,answer,*_=map(int,lines[0].split())
                assert complete and found and answer==exact
                state=source
                for line in lines[1:]:
                    a,b=(int(x)-1 for x in line.split())
                    assert a in state and b not in state
                    following=frozenset((state-{a})|{b})
                    assert following in explicit_neighbors(state,n)
                    state=following
                assert state==target and len(lines)==exact+1
                tested+=1
    return {"reachable_endpoint_pairs":tested,"checked_all_path_steps":True}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--solver",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    arg=p.parse_args()
    result={"rook":rook_crosscheck(),"queen":queen_crosscheck(arg.solver)}
    print(json.dumps(result))
    arg.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
