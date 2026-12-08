# Queen distance extension — 621 certified shortest paths

The current frozen ledger covers 627 reachable instances, including 621 certified shortest paths, and 66 unreachable instances. The remaining 6 reachable cases have certified intervals. [Run the current version](../../QUEEN-DISTANCE.md). The following documentation describes the 617-case parent release.

# Shortest-path evidence for CoRe

All 693 CoRe outcomes have independently replayed witnesses or non-reachability certificates. There are 627 reachable instances. In the combined frozen and supplemental evidence, 617 have established global shortest lengths and 10 have open shortestness intervals. Evidence from published exact references and from independent algorithmic checks is identified per instance.

| SRIP coverage scope | Shared instances with equal certified shortest length | Additional admissible BlockLift paths | Additional paths certified shortest |
| --- | ---: | ---: | ---: |
| Published main configuration | 477 | 150 | 140 |
| Union of released configurations | 492 | 135 | 125 |

The supplemental runs use their own proof budgets. The published 15-second coverage and runtime measurements refer to the frozen run.

## How the proofs work

### Alternating visits forced by blocking

Under saturation every legal jump stays within its block. Group adjacent blocks into layers whose interactions connect only neighboring layers. A local state induces the set of compatible configurations in the next layer. Empty compatibility rules out a state, and a local transition requires a common compatible lower state. If two strict compatibility sets are disjoint, visiting them in alternation forces motion in the lower layer.

For each layer, restrict local walks to the endpoint projections and the ordered visits already required from above. Minimize the local move count over those walks. Separately minimize the number of forced alternating visits passed down to the next layer. Actual global paths satisfy all these obligations inductively, starting from an empty top-layer obligation. Each jump contributes to only one layer, so the sum of local move minima is a global lower bound. Represent the alternating pattern by its first label and length. A two-state automaton and min-plus powering avoid writing the potentially exponential pattern. A validated compressed path matching the bound proves equality.

### Marked permutations for queen graphs

With n−1 queens, completing the vacant row and column intersection gives a permutation p with a marked vacancy row. A legal rook move either swaps the vacancy row with another row or moves the mark without changing p. For the permutation relative to the target, let D be n minus its cycle count. Let K be the number of nontrivial cycles together with the cycles of the initial and final vacancy rows. The exact distance with diagonal conflicts removed is D + K − 1, plus one if the two mark rows lie in the same cycle and K > 1.

Every intercomponent transposition merging two groups of initial cycles costs a merge and a compensating split beyond D. Transpositions stay in the final groups. All required groups must still be visited by mark relocations, and a common initial and terminal group requires a return if other groups remain. These counts establish the lower bound. Sorting each cycle by adjacent splits with the marked row and visiting the required cycles in order attains it. On queen graphs, diagonal blockers give another admissible bound and remain in the complete neighbor generator. If every remaining move must insert a missing target, a uniquely blocked target can be processed first. Move its blocker removal and its insertion to the fronts of their respective orders. Since removal originally preceded or coincided with insertion, no other insertion loses any prerequisite. Bounded search can therefore use this reduction. Excluding all shorter lengths and replaying the incumbent proves shortestness.

## Reproduce the supplement

Run the integrated solver from the repository or release root after downloading the pinned inputs.

~~~sh
python -X utf8 run_certified_benchmark.py --output-dir checked/solve
python -X utf8 run_certified_benchmark.py --replay --output-dir checked/replay
~~~

The first command generates paths from the original graphs. The second rebuilds the archived witnesses from the frozen and supplemental records. Each command writes core-certified-693.jsonl, core-certified-693.csv, and core-certified-summary.json after validation. The JSONL retains per-instance witness provenance, and the CSV includes the certified distance and lower bound. The first command can take longer than the historical timed run; a C++17 compiler is needed if a queen instance requires refinement. The verifier uses this proof archive for exact bounds, including published exact references. Commands to repeat independent proof searches remain in the supplement.

Use Python 3.14, SciPy 1.18.1 for the assignment checks, and a C++17 compiler for queen search. The original contest graphs and endpoints are fetched by the included downloader.

```
python -X utf8 "04_复现材料/download_benchmark.py"
python -X utf8 rebuild_shortestness.py
python -X utf8 "04_复现材料/verify_paper_witnesses.py" --inputs "04_复现材料/benchmark/instances" --run supplemental-paths-693.jsonl --allow-variation
```

The rebuild emits a 693-row evidence ledger, the paired SRIP summary, and a witness archive containing the better replayed paths. It does not rerun proof search. Each method's report and code under `06_补充实验` gives the separate commands needed to repeat it. The ten open intervals are identified by empty values in the shortest-length column of the ledger. This supplement includes no fresh solver timing on the joined witnesses.
