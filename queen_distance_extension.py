"""Queen upper witnesses and independently repeatable, unrestricted distance decisions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
SUPPORT=ROOT/"reproduction/queen_distance"


def rows():
    return [json.loads(x) for x in (SUPPORT/"ten.jsonl").read_text("utf8").splitlines()]


def masks(adj, start, goal):
    from math import isqrt
    n=isqrt(len(adj))
    if n*n!=len(adj):raise ValueError("not a square board")
    def check():
        axes=[[0]*size for size in (n,n,2*n-1,2*n-1)]
        for i in range(n*n):
            r,c=divmod(i,n)
            for line,key in zip(axes,(r,c,r-c+n-1,r+c)):line[key]|=1<<i
        for i,neighbors in enumerate(adj):
            r,c=divmod(i,n)
            if neighbors!=(axes[0][r]|axes[1][c]|axes[2][r-c+n-1]|axes[3][r+c])^(1<<i):
                raise ValueError("graph edges do not match queen geometry")
    check()
    def encode(state):
        if state.bit_count()!=n-1:raise ValueError("wrong token count")
        result=[n]*n
        while state:
            bit=state&-state;r,c=divmod(bit.bit_length()-1,n)
            if result[r]!=n:raise ValueError("repeated row")
            result[r]=c;state^=bit
        return " ".join(map(str,result))
    return n,encode(start),encode(goal)


def binary(work,name,compiler):
    path=work/(name+(".exe" if sys.platform=="win32" else ""))
    if not path.exists():
        subprocess.run([compiler,"-O3","-std=c++17","-pthread",str(SUPPORT/(name+".cpp")),"-o",str(path)],check=True)
    return path


def call(program,controls,n,limit,start,goal,extra=""):
    proc=subprocess.run([str(program),*map(str,controls)],input=f"{n} {limit}\n{start}\n{goal}\n"+extra,
                        text=True,capture_output=True,check=True)
    header,*tail=proc.stdout.splitlines()
    return list(map(int,header.split())),[list(map(int,line.split())) for line in tail]


def prove(row,n,start,goal,work,compiler,seconds):
    record=row["negative"]
    if not record:raise ValueError("no recorded cut proof")
    if record["reverse"]:start,goal=goal,start
    controls=[record["split"],seconds,record["cache_power"],record["filter_power"]]
    if record.get("commute"):controls.append("--commute")
    if record.get("tiered"):controls.append("--tiered")
    if record.get("threads",1)>1:controls.extend(["--threads",record["threads"]])
    if record.get("second_edge"):controls.append("--second-edge")
    header,moves=call(binary(work,"queen_cut",compiler),controls,n,row["lower"]-1,start,goal)
    if header[0]!=0 or moves:
        raise RuntimeError(f"{row['instance']}: threshold {row['lower']-1} returned {header[0]} "
                           "(1 = witness, -1 = incomplete)")
    return header


def refine(records,work,inputs,compiler,seconds,replay):
    sys.path.insert(0,str(ROOT/"reproduction"))
    import verify_benchmark as checker
    checker.DATA=inputs
    for row in rows():
        key=(row["graph"],row["endpoints"])
        rec=records[key];run=rec["run"]
        if run["status"]!="found":raise ValueError(f"missing positive: {key}")
        adj=checker.graph(row["graph"]);s,t=checker.endpoint_masks(row["endpoints"],adj)
        if replay:
            moves=row["moves"]
            source="archived-queen-witness"
        else:
            if run["representation"]!="moves":raise ValueError("expected explicit queen moves")
            moves=run["moves"];source=rec["witness_source"]
            if len(moves)>row["upper"]:
                n,a,b=masks(adj,s,t)
                beam=binary(work,"queen_witness_beam",compiler)
                support={v+1 for v in checker.bits(s|t)}
                support.update(v for move in moves for v in move)
                # First try configurations that reproduced a path in past trials, then both directions.
                recipes=[(4096,6,1,False),(1024,6,1,False),(1024,6,1,True),
                         (4096,12,2,False),(4096,6,1,True),(16384,9,23,True),
                         (16384,9,477,True),(4096,12,2,True)]
                for width,weight,seed,reverse in recipes:
                    for upper in dict.fromkeys((row["upper"]+1,len(moves))):
                        h,path=call(beam,[width,weight,seed],n,upper,b if reverse else a,a if reverse else b)
                        if h!=[len(path)]:raise ValueError("invalid witness count")
                        support.update(v for move in path for v in move)
                        if path and len(path)<len(moves):
                            if reverse:path=[[v,u] for u,v in reversed(path)]
                            checker.explicit(adj,s,t,path,len(path));moves=path;source="fresh-queen-beam"
                        if len(moves)<=row["upper"]:break
                    if len(moves)<=row["upper"]:break
                if len(moves)>row["upper"]:
                    # Every suggested square comes from paths generated in this run.
                    # The surcharge is a preference; every legal square remains available.
                    for seed in (51,23,477):
                        for reverse in (False,True):
                            extra=f"{len(support)}\n"+" ".join(map(str,sorted(support)))+"\n"
                            h,path=call(beam,[4096,9,seed,4],n,len(moves),b if reverse else a,a if reverse else b,extra)
                            if h!=[len(path)]:raise ValueError("invalid support-beam count")
                            if path and len(path)<len(moves):
                                if reverse:path=[[v,u] for u,v in reversed(path)]
                                checker.explicit(adj,s,t,path,len(path));moves=path;source="fresh-queen-support-beam"
                                support.update(v for move in path for v in move)
                            if len(moves)<=row["upper"]:break
                        if len(moves)<=row["upper"]:break
                if len(moves)>row["upper"] and row["lower"]==row["upper"]:
                    spare=row["upper"]-((s&~t).bit_count())
                    pos=row.get("positive") or {"split":spare,"cache_power":20,"filter_power":29}
                    controls=[pos["split"],seconds,pos["cache_power"],pos["filter_power"]]
                    if pos.get("commute"):controls.append("--commute")
                    if pos.get("tiered"):controls.append("--tiered")
                    if pos.get("threads",1)>1:controls.extend(["--threads",pos["threads"]])
                    if pos.get("second_edge"):controls.append("--second-edge")
                    reverse=pos.get("reverse",False)
                    h,path=call(binary(work,"queen_cut",compiler),controls,n,row["upper"],b if reverse else a,a if reverse else b)
                    if h[0]==1:
                        moves=[[v,u] for u,v in reversed(path)] if reverse else path
                        source="fresh-queen-cut"
        checker.explicit(adj,s,t,moves,len(moves))
        if len(moves)<row["lower"]:raise ValueError("lower bound contradicted")
        if row["lower"]==row["upper"] and len(moves)!=row["upper"]:
            raise ValueError(f"failed to regenerate certified witness for {key}")
        rec["witness_source"]=source
        rec["run"]={"schema":"tj-witness-v1","status":"found","representation":"moves",
                    "method":"queen-distance-refinement","length":len(moves),"moves":moves}


def main():
    p=argparse.ArgumentParser(description="Rerun unrestricted exclusions on original graphs.")
    p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--case",nargs="+")
    p.add_argument("--seconds",type=float,default=1800,help="wall-clock limit for each cutoff; zero disables it")
    p.add_argument("--advance",type=Path,help="save progress testing the first still-open integer distance")
    p.add_argument("--rounds",type=int,default=1,help="number of new thresholds per case")
    p.add_argument("--cxx",default="g++")
    args=p.parse_args()
    if not __debug__:p.error("run without -O")
    if args.seconds<0 or args.rounds<1:p.error("nonnegative seconds and positive rounds are required")
    sys.path.insert(0,str(ROOT/"reproduction"))
    import verify_benchmark as checker
    checker.DATA=args.inputs.resolve()
    selected=[r for r in rows() if not args.case or r["instance"] in args.case]
    if not selected or (args.case and {r["instance"] for r in selected}!=set(args.case)):
        p.error("unknown instance")
    with TemporaryDirectory() as tmp:
        for r in selected:
            adj=checker.graph(r["graph"]);s,t=checker.endpoint_masks(r["endpoints"],adj)
            checker.explicit(adj,s,t,r["moves"],r["upper"])
            n,a,b=masks(adj,s,t)
            if args.advance:
                args.advance.mkdir(parents=True,exist_ok=True)
                state_file=args.advance/(r["instance"]+".json")
                stamp=sha256((SUPPORT/"ten.jsonl").read_bytes()+(SUPPORT/"queen_cut.cpp").read_bytes()+
                             (SUPPORT/"queen_model.hpp").read_bytes()+(checker.DATA/r["graph"]).read_bytes()+
                             (checker.DATA/r["endpoints"]).read_bytes()).hexdigest()
                old=json.loads(state_file.read_text("utf8")) if state_file.exists() else {
                    "graph":r["graph"],"endpoints":r["endpoints"],"stamp":stamp,"attempts":[]}
                if old["stamp"]!=stamp or (old["graph"],old["endpoints"])!=(r["graph"],r["endpoints"]):
                    raise ValueError("checkpoint input or solver mismatch")
                lower,upper=r["lower"],r["upper"]
                for e in old["attempts"]:
                    if e["limit"]!=lower:raise ValueError("checkpoint threshold gap")
                    if e["decision"]==0:lower+=1
                    elif e["decision"]==1:
                        checker.explicit(adj,s,t,e["moves"],lower);upper=lower
                    elif e["decision"]!=-1:raise ValueError("bad checkpoint decision")
                for _ in range(args.rounds):
                    if lower==upper:break
                    spare=lower-(s&~t).bit_count()
                    failures=sum(e["decision"]==-1 and e["limit"]==lower for e in old["attempts"])
                    bias=(0,1,-1,2,-2)[failures%5]
                    split=max(0,min(2*spare,spare+bias))
                    reverse=bool(failures//5%2)
                    controls=[split,args.seconds,20,29,"--commute","--tiered"]
                    head,moves=call(binary(Path(tmp),"queen_cut",args.cxx),controls,n,lower,b if reverse else a,a if reverse else b)
                    outcome=head[0]
                    if outcome not in (-1,0,1):raise ValueError("unknown decision")
                    record={"limit":lower,"decision":outcome,"controls":controls,"reverse":reverse,"counters":head[1:]}
                    if outcome==1:
                        if reverse:moves=[[v,u] for u,v in reversed(moves)]
                        checker.explicit(adj,s,t,moves,lower);record["moves"]=moves;upper=lower
                    if outcome==0:lower+=1
                    old["attempts"].append(record)
                    old.update(lower=lower,upper=upper,certified=(lower==upper))
                    temporary=state_file.with_suffix(".tmp")
                    temporary.write_text(json.dumps(old,indent=2)+"\n","utf8");temporary.replace(state_file)
                    print(r["instance"],lower,upper,outcome,flush=True)
                    if outcome==-1:break
                continue
            result=prove(r,n,a,b,Path(tmp),args.cxx,args.seconds)
            print(r["instance"],r["lower"],r["upper"],result,flush=True)


if __name__=="__main__":main()
