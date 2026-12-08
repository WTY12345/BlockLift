"""Rebuild or rerun the certified CoRe results from one entry point."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PROOFS = ROOT / "reproduction/shortestness"
ARCHIVE = PROOFS / "BlockLift-shortestness-supplement.zip"


def run_python(script, *args):
    subprocess.run([sys.executable, "-X", "utf8", str(script), *map(str, args)], check=True)


def read_jsonl(file):
    with file.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def read_csv(file):
    with file.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def key(record):
    return record["graph"], record["endpoints"]


def index(records):
    result = {key(record): record for record in records}
    if len(result) != len(records):
        raise ValueError("Duplicate graph and endpoint pair")
    return result


def load_support(workspace):
    expected, archive_name = (PROOFS / "SHA256SUMS").read_text(encoding="utf-8").split()
    if archive_name != ARCHIVE.name or sha256(ARCHIVE.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Proof supplement checksum mismatch: {ARCHIVE}")
    with ZipFile(ARCHIVE) as package:
        package.extractall(workspace)


def queen_witness(binary, side, start, goal, length, seconds):
    if length == 0:
        return [] if start == goal else None
    request = f"{side} {length + 1}\n{start}\n{goal}\n"
    limits = [str(seconds), "150000000", "6500000", "400000", "1", "1", str(length)]
    try:
        result = subprocess.run([str(binary), *limits], input=request, text=True,
                                capture_output=True, check=True, timeout=seconds + 30)
    except subprocess.TimeoutExpired:
        return None
    header, *rows = result.stdout.splitlines()
    fields = list(map(int, header.split()))
    if not fields[1]:
        return None
    moves = [list(map(int, line.split())) for line in rows]
    if len(moves) != fields[-1] or len(moves) > length:
        raise ValueError("Invalid move count from the queen solver")
    return moves


def queen_beam_witness(binary, side, start, goal, length, current_upper, seconds):
    for upper in dict.fromkeys((max(length + 1, current_upper), length + 1)):
        request = f"{side} {upper}\n{start}\n{goal}\n"
        try:
            result = subprocess.run([str(binary), "4096", "6", "1"], input=request,
                                    text=True, capture_output=True, check=True,
                                    timeout=seconds)
        except subprocess.TimeoutExpired:
            continue
        reported, *rows = result.stdout.splitlines()
        moves = [list(map(int, line.split())) for line in rows]
        if len(moves) != int(reported):
            raise ValueError("Invalid move count from the queen beam search")
        if moves and len(moves) <= length:
            return moves
    return None


def refine_fresh(records, expected, workspace, inputs, compiler, queen_seconds):
    chain_dir = workspace / "06_补充实验/最短性证书与阻挡摘要下界"
    queen_dir = workspace / "06_补充实验/皇后图精确最短"
    sys.path.insert(0, str(chain_dir))
    sys.path.insert(0, str(queen_dir))
    from verify_lgc import certify
    from run_queen import state_text, verifier, verify_geometry

    verifier.DATA = inputs
    executable = ".exe" if sys.platform == "win32" else ""
    queen_binary = workspace / ("queen_exact" + executable)
    beam_binary = workspace / ("queen_beam" + executable)
    for case, record in records.items():
        target = expected[case]["shortest_length"]
        if not target:
            continue
        distance = int(target)
        outcome = record["run"]
        if outcome["status"] == "found" and outcome["length"] <= distance:
            continue
        method = expected[case]["proof"]
        if method not in {"auxiliary-fibre-distance", "queen-bounded-search"}:
            continue
        graph, endpoints = case
        print("Refining", Path(endpoints).name, "towards", distance, flush=True)
        adj = verifier.graph(graph)
        start, goal = verifier.endpoint_masks(endpoints, adj)
        if method == "auxiliary-fibre-distance":
            depth = int(Path(endpoints).name.split("instance")[1].split("_")[0])
            lower, moves, _ = certify(adj, start, goal, depth)
            if len(moves) != lower or lower != distance:
                raise ValueError(f"LGC proof disagrees with the ledger on {endpoints}")
        else:
            if not beam_binary.exists():
                subprocess.run([compiler, "-O3", "-std=c++17", "-o", str(beam_binary),
                                str(queen_dir / "queen_witness_beam.cpp")], check=True)
            side = verify_geometry(adj)
            first, last = state_text(start, side), state_text(goal, side)
            moves = queen_beam_witness(beam_binary, side, first, last, distance,
                                      outcome.get("length", distance + 1), queen_seconds)
            if moves is None:
                if not queen_binary.exists():
                    subprocess.run([compiler, "-O3", "-std=c++17", "-o", str(queen_binary),
                                    str(queen_dir / "queen_exact.cpp")], check=True)
                moves = queen_witness(queen_binary, side, first, last, distance, queen_seconds)
            if moves is None:
                continue
        verifier.explicit(adj, start, goal, moves, len(moves))
        record["run"] = {
            "schema": "tj-witness-v1", "status": "found", "representation": "moves",
            "length": len(moves), "moves": moves, "method": method,
        }
        record["witness_source"] = "fresh-structural-refinement"


def write_and_verify(records, expected, output, inputs, mode):
    counts = Counter()
    rows = []
    for case, record in records.items():
        ev = expected[case]
        run = record["run"]
        status = run["status"]
        distance = run.get("length") if status == "found" else None
        certified = int(ev["shortest_length"]) if ev["shortest_length"] else None
        lower = int(ev["lower_bound"]) if ev["lower_bound"] else None
        if distance is not None and lower is not None and distance < lower:
            raise ValueError(f"Witness shorter than its established lower bound: {case}")
        if {status, ev["outcome"]} == {"found", "unreachable"}:
            raise ValueError(f"Run disagrees with a verified reachability result: {case}")
        exact = certified is not None and distance == certified
        counts[status] += 1
        if exact:
            counts["shortest_certified"] += 1
        rows.append({"graph": case[0], "endpoints": case[1], "outcome": status,
                     "witness_length": distance, "shortest_length": certified if exact else None,
                     "lower_bound": lower, "proof": ev["proof"] if exact else "",
                     "witness_source": record["witness_source"]})
        for field in ("command_seconds", "budget_seconds", "source_sha256"):
            record.pop(field, None)
        for field in ("seconds", "optimal", "budget_seconds", "input_seconds",
                      "validation_and_export_seconds"):
            run.pop(field, None)
        run["shortest_verified"] = exact

    with TemporaryDirectory(prefix="checked-", dir=output) as temporary:
        staged = Path(temporary)
        paths = staged / "core-certified-693.jsonl"
        with paths.open("w", encoding="utf-8") as dst:
            for record in records.values():
                dst.write(json.dumps(record, ensure_ascii=False) + "\n")
        run_python(ROOT / "reproduction/verify_paper_witnesses.py",
                   "--inputs", inputs, "--manifest", ROOT / "benchmark/core-693.csv",
                   "--run", paths, "--allow-variation")
        ledger = staged / "core-certified-693.csv"
        with ledger.open("w", encoding="utf-8-sig", newline="") as dst:
            writer = csv.DictWriter(dst, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        summary = {
            "mode": mode, "instances": len(records), "reachable": counts["found"],
            "unreachable": counts["unreachable"], "unresolved": len(records) - counts["found"] - counts["unreachable"],
            "shortest_certified": counts["shortest_certified"],
            "reachable_without_shortest_witness": counts["found"] - counts["shortest_certified"],
            "witness_sources": dict(Counter(r["witness_source"] for r in records.values())),
            "proof_ledger_sha256": sha256((PROOFS / "shortestness-693.csv").read_bytes()).hexdigest(),
        }
        (staged / "core-certified-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        for file in staged.iterdir():
            file.replace(output / file.name)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=ROOT / "benchmark/instances")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--replay", action="store_true", help="Rebuild and verify the frozen witnesses and supplemental search records.")
    parser.add_argument("--baseline-run", type=Path, help="Use a saved full baseline solver run for fresh structural refinement.")
    parser.add_argument("--seconds", type=float, default=15.0, help="Seconds per case for the base search.")
    parser.add_argument("--queen-seconds", type=float, default=240.0, help="Seconds per queen refinement.")
    parser.add_argument("--cxx", default="g++", help="C++17 compiler for fresh queen refinement.")
    parser.add_argument('--require-all-shortest', action='store_true')
    parser.add_argument('--cut-seconds', type=float, default=1800)
    args = parser.parse_args()
    if args.cut_seconds < 0: parser.error('nonnegative cut budget required')
    if not __debug__:
        parser.error("Run without Python optimization so proof and witness assertions execute.")
    if args.replay and args.baseline_run:
        parser.error("--replay and --baseline-run are mutually exclusive.")
    if args.queen_seconds <= 0:
        parser.error("--queen-seconds must be positive.")
    inputs = args.inputs.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not inputs.is_dir():
        parser.error(f"Download the pinned CoRe inputs first: {inputs}")
    expected = index(read_csv(PROOFS / "shortestness-693.csv"))
    with TemporaryDirectory(prefix="blocklift-617-") as temporary:
        workspace = Path(temporary)
        load_support(workspace)
        if args.replay:
            run_python(workspace / "rebuild_shortestness.py")
            records = index(read_jsonl(workspace / "supplemental-paths-693.jsonl"))
            for record in records.values():
                record["witness_source"] = "archived-replay"
        else:
            baseline = args.baseline_run or output / "baseline-693.jsonl"
            if not args.baseline_run:
                run_python(ROOT / "run_benchmark.py", "--inputs", inputs,
                           "--seconds", args.seconds, "--output", baseline)
            records = index(read_jsonl(baseline))
            for record in records.values():
                record["witness_source"] = ("provided-solver-run" if args.baseline_run else "fresh-base-search")
        if len(expected) != 693 or records.keys() != expected.keys():
            raise ValueError("The run and proof ledger must cover the same 693 CoRe inputs")
        if not args.replay:
            refine_fresh(records, expected, workspace, inputs, args.cxx, args.queen_seconds)
        from queen_distance_extension import refine as refine_queens
        refine_queens(records, workspace, inputs, args.cxx, args.cut_seconds, args.replay)
        summary = write_and_verify(records, expected, output, inputs, "replay" if args.replay else "solve")
    print(json.dumps(summary, indent=2), flush=True)
    if args.require_all_shortest and summary["shortest_certified"] != 627:
        raise SystemExit("The 627-shortest release gate is open: at least one lower bound is unsettled.")
    if (summary["reachable"], summary["unreachable"], summary["shortest_certified"]) != (627, 66, 621):
        raise SystemExit("This run did not reach the release target of 627/66 outcomes and 621 certified shortest paths.")


if __name__ == "__main__":
    main()
