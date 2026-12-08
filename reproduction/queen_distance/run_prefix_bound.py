"""Evaluate inexpensive global lower bounds; ignore interrupted prefix thresholds."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
HERE=Path(__file__).resolve().parent
if (HERE/"run_queen.py").is_file():
    from run_queen import verifier,verify_geometry,state_text
    def encoded(adj,s,t):
        n=verify_geometry(adj)
        return n,state_text(s,n),state_text(t,n)
else:
    sys.path[:0]=[str(HERE.parents[1]),str(HERE.parent)]
    from queen_distance_extension import masks as encoded
    import verify_benchmark as verifier


def blockers(adj,s,t):
    # At the first state containing j target-exclusive cells, all original
    # blockers of those j cells are absent. Use small j in both directions.
    estimates=[]
    for a,b in ((s,t),(t,s)):
        src=list(verifier.bits(a&~b))
        dest=list(verifier.bits(b&~a))
        deps=[sum(1<<i for i,u in enumerate(src) if adj[v]&(1<<u)) for v in dest]
        for size in range(1,min(4,len(deps))+1):
            best=len(src)
            for group in combinations(deps,size):
                union=0
                for mask in group:union|=mask
                best=min(best,union.bit_count())
                if best<=size:break
            estimates.append(max(0,best-size))
    return len(src)+max(estimates,default=0)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--solver",type=Path,required=True)
    p.add_argument("--prior",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--visits",type=int,default=100000)
    args=p.parse_args()
    verifier.DATA=args.inputs
    with args.output.open("w",encoding="utf8") as out:
        previous=None
        for r in map(json.loads,args.prior.read_text("utf8").splitlines()):
            if previous!=r["graph"]:
                adj=verifier.graph(r["graph"]);previous=r["graph"]
            s,t=verifier.endpoint_masks(r["endpoints"],adj)
            n,start,goal=encoded(adj,s,t)
            base=(s&~t).bit_count()
            began=perf_counter();neighborhood=blockers(adj,s,t);block_seconds=perf_counter()-began
            pools=[]
            for prior in dict.fromkeys((base,r["lower"])):
                req=f"{n} {prior}\n{start}\n{goal}\n"
                proc=subprocess.run([str(args.solver.resolve()),str(args.visits)],input=req,text=True,check=True,capture_output=True)
                for line in proc.stdout.splitlines():
                    mode,m,seed,l,h,estimate,nf,nr,tf,tr,elapsed=line.split()
                    assert int(m)==base and int(seed)==prior and int(estimate)<=r["upper"]
                    pools.append(dict(mode=int(mode),known_lower=prior,forward=int(l),back=int(h),bound=int(estimate),
                                      visits=[int(nf),int(nr)],truncated=[bool(int(tf)),bool(int(tr))],seconds=float(elapsed)))
            standalone=max([neighborhood]+[z["bound"] for z in pools if z["known_lower"]==base])
            combined=max([r["lower"],neighborhood]+[z["bound"] for z in pools])
            assert combined<=r["upper"]
            result=dict(instance=r["instance"],base=base,blocker_bound=neighborhood,blocker_seconds=block_seconds,
                        standalone=standalone,prior_lower=r["lower"],combined=combined,upper=r["upper"],prefix_trials=pools)
            out.write(json.dumps(result)+"\n");out.flush()
            print(r["instance"],base,neighborhood,standalone,r["lower"],combined,r["upper"],flush=True)


if __name__=="__main__":main()
