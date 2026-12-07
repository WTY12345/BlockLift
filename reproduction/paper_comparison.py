"""Recompute the paper's public comparison and both 15-second cutoffs."""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path, PurePosixPath
from statistics import median

HERE = Path(__file__).resolve().parent
MAIN = "v47-d1-d2"


def read_run(path):
    records = {}
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            key = tuple(PurePosixPath(row[field]).name for field in ("graph", "endpoints"))
            if key in records:
                raise ValueError(f"Duplicate benchmark key: {key}")
            records[key] = row
    if len(records) != 693:
        raise ValueError(f"Expected 693 cases, found {len(records)}")
    return records


def select_baseline(rows, cases, solvers, statuses):
    best = {}
    for row in rows:
        key = row["col_file"], row["dat_file"]
        if (key in cases and row["solver"] in solvers and row["status"] in statuses
                and row["result"] == "YES" and row["transition_length"]):
            length = int(row["transition_length"])
            best[key] = min(length, best.get(key, length))
    return best


def compare(paths, baseline):
    relations = Counter()
    for key, length in baseline.items():
        if key not in paths:
            relations["baseline_only"] += 1
        else:
            difference = paths[key] - length
            relation = "shorter" if difference < 0 else "longer" if difference > 0 else "equal"
            relations[relation] += 1
    return {
        "paths": len(baseline),
        "blocklift_only": len(paths.keys() - baseline.keys()),
        **{label: relations[label] for label in ("shorter", "equal", "longer", "baseline_only")},
    }


def timings(records, timer):
    selected = [(row["run"]["status"], timer(row)) for row in records.values()]
    seconds = sorted(elapsed for _, elapsed in selected)
    return {
        "within_15_seconds": dict(Counter(status for status, elapsed in selected if elapsed <= 15)),
        "median_seconds": median(seconds),
        "p95_seconds": seconds[math.ceil(0.95 * len(seconds)) - 1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=HERE / "data/reproduced-core-693.jsonl")
    parser.add_argument("--public", type=Path, default=HERE / "data/all_results.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = read_run(args.run)
    paths = {key: row["run"]["length"] for key, row in records.items()
             if row["run"]["status"] == "found"}
    with args.public.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    names = {row["solver"] for row in rows}
    srip_variants = names - {"nuasp", "paris", "reconfaigeration"}
    normal = {"OK"}
    with_incumbents = {"OK", "TIMEOUT"}
    selections = {
        "srip_main": ({MAIN}, normal),
        "srip_all": (srip_variants, normal),
        "nuasp": ({"nuasp"}, normal),
        "paris_normal": ({"paris"}, normal),
        "paris_with_incumbents": ({"paris"}, with_incumbents),
        "reconfaigeration": ({"reconfaigeration"}, normal),
        "all_public_configurations": (names, with_incumbents),
    }
    comparison = {label: compare(paths, select_baseline(rows, records, solvers, statuses))
                  for label, (solvers, statuses) in selections.items()}
    output = {
        "final_outcomes": dict(Counter(row["run"]["status"] for row in records.values())),
        "internal_search": timings(records, lambda row: row["run"]["seconds"]),
        "in_process_cli": timings(records, lambda row: row["command_seconds"]),
        "public_comparison": comparison,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
