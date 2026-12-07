
"""Compare the released BlockLift and CoRe's ReconfAIGERation in one container."""
import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path, PurePosixPath
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path("/tmp/blocklift")

DATA = Path("/tmp/instances")
RECONF = Path("/2022solver/reconfaigeration")
BUDGET = 4


def sample():
    counts = Counter()
    graphs = set()
    with (ROOT/"benchmark/core-693.csv").open(encoding="utf-8-sig", newline="") as csv_file:
        for g, e in csv.reader(csv_file):
            family = PurePosixPath(g).parent.name
            if counts[family] == 2 or g in graphs:
                continue
            graph = DATA / g
            with graph.open(encoding="utf-8-sig") as file:
                n, m = map(int, next(line.split()[-2:] for line in file if line.startswith("p ")))
            if n > 300 or m > 30000:
                continue
            graphs.add(g)
            counts[family] += 1
            yield family, graph, DATA / e


def invoke(args, cwd):
    start = perf_counter()
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
                          start_new_session=True, text=True) as proc:
        try:
            out, err = proc.communicate(timeout=max(0, BUDGET-(perf_counter()-start)))
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return "budget", perf_counter()-start, "", ""
    elapsed = perf_counter()-start
    return ("error" if proc.returncode else "finished"),elapsed,out,err


def trial(method, graph, ends, case, directory):
    witness = directory/"answer.json"
    moves = directory/"moves.txt"
    if method=="BlockLift":
        args=[sys.executable,"-X","utf8","-m","blocklift",str(graph),str(ends),
              "--seconds",str(BUDGET),"--output",str(witness),"--moves-out",str(moves)]
        status,elapsed,out,err=invoke(args,ROOT)
    else:
        status,elapsed,out,err=invoke([str(RECONF),str(graph),str(ends),"shortest"],RECONF.parent)
    result=dict(status=status,wall_seconds=elapsed,length=None)
    if status=="error":
        result["diagnostic"]=(err or out)[-500:]
    if status!="finished":
        return result
    if method=="BlockLift":
        answer=json.loads(witness.read_bytes())
        result["status"]=answer["status"]
        if answer["status"]=="found":
            with moves.open() as source:
                length=cli.replay(case,(tuple(map(int,line.split())) for line in source))
            assert length==answer["length"]
            result["length"]=length
    else:
        lines=[line for line in out.splitlines() if line.startswith("a ")]
        if "a YES" in lines:
            path=[sum(1<<(int(v)-1) for v in line.split()[1:])
                  for line in lines if line not in {"a YES","a NO","a UNKNOWN"}]
            assert path[0]==sum(1<<v for v in case.start)
            result.update(status="found",length=cli.replay(case,cli.moves_from_path(path)))
        elif "a NO" in lines:
            result["status"]="unreachable"
        else:
            result["status"]="undecided"
    return result


def main():
    global ROOT, DATA, RECONF, cli
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, default=ROOT)
    parser.add_argument("--inputs", type=Path, default=DATA)
    parser.add_argument("--baseline", type=Path, default=RECONF)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "posix":
        parser.error("Run with Linux Python inside the baseline container.")
    ROOT, DATA, RECONF = (p.resolve() for p in (args.solver, args.inputs, args.baseline))
    if not RECONF.is_file():
        parser.error(f"Baseline executable not found: {RECONF}")
    sys.path.insert(0, str(ROOT))
    from blocklift import cli
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    selected=list(sample())
    with output.open("w",encoding="utf-8",buffering=1) as file:
        for index,(family,g,e) in enumerate(selected):
            case=cli.read_case(g,e)
            order=("BlockLift","ReconfAIGERation")[::1 if index%2==0 else -1]
            results={}
            for method in order:
                with TemporaryDirectory() as work:
                    results[method]=trial(method,g,e,case,Path(work))
            classified={r["status"] for r in results.values()} & {"found","unreachable"}
            assert len(classified)<=1,(g,e,results)
            print(e.name, {k:v["status"] for k,v in results.items()},flush=True)
            file.write(json.dumps(dict(family=family,instance=e.name,graph=g.relative_to(DATA).as_posix(),
                                       endpoints=e.relative_to(DATA).as_posix(),results=results),ensure_ascii=False)+"\n")


if __name__=="__main__":
    main()
