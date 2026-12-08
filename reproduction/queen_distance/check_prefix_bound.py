"""Cross-check the prefix estimate against explicit BFS distances on small boards."""
import argparse
from itertools import permutations
import json
from pathlib import Path
import random
import subprocess
from check_small import component,to_rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--solver",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    seed=random.Random(621)
    pairs=checks=0
    for n in (4,5,6):
        boards=set()
        for perm in permutations(range(n)):
            for hole in range(n):
                cells=[(r,c) for r,c in enumerate(perm) if r!=hole]
                if len({r+c for r,c in cells})==len({r-c for r,c in cells})==n-1:
                    boards.add(frozenset(r*n+c for r,c in cells))
        for s in seed.sample(sorted(boards,key=sorted),4):
            dist=component(s,n)
            for t in seed.sample(sorted(dist,key=sorted),min(5,len(dist))):
                d=dist[t];pairs+=1
                for known in sorted({len(s-t),d}):
                    req=f"{n} {known}\n{to_rows(s,n)}\n{to_rows(t,n)}\n"
                    proc=subprocess.run([str(a.solver.resolve()),"2000"],input=req,capture_output=True,text=True,check=True)
                    for line in proc.stdout.splitlines():
                        assert int(line.split()[5])<=d;checks+=1
    report=dict(endpoint_pairs=pairs,estimates=checks,violations=0,seed=621)
    a.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(report)


if __name__=="__main__":main()
