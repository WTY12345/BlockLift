import csv
import json
import sys
from pathlib import Path

source = Path(sys.argv[1])
output = Path(sys.argv[2])
with source.open(encoding="utf8") as src, output.open("w", encoding="utf8", newline="") as dst:
    writer = csv.writer(dst)
    writer.writerow(["endpoints", "expanded_jumps", "stored_entries"])
    for line in src:
        row = json.loads(line)
        run = row["run"]
        witness = run.get("witness", {})
        if "nodes" in witness:
            writer.writerow([row["endpoints"], run["length"], len(witness["nodes"])])
