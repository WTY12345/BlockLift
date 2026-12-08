# BlockLift queen distance extension

The target is 621 certified shortest paths, 6 other legal paths and 66 unreachable outcomes. The 15-second setting applies only to the baseline stage. An unrestricted cutoff decision can take substantially longer.

1. Download the pinned inputs with `python -X utf8 download_benchmark.py` from the extracted directory.
2. Run the original-input solver and verifier with Python and a C++17 compiler:

    python run_certified_benchmark.py --inputs benchmark/instances --output-dir output

3. To replay saved witnesses use:

    python run_certified_benchmark.py --inputs benchmark/instances --output-dir replay --replay

4. Independently rerun the strongest newly established lower bounds:

    python queen_distance_extension.py --inputs benchmark/instances --seconds 1800

   To check one case add `--case queen080x080_04_4954.dat`. Each cutoff uses the full graph. A resource cutoff returns an error and supplies no exclusion. The default benchmark reuses the new proof ledger; this separate command recomputes the exclusions. The historical 617 proofs retain their original provenance.

To advance open distances, run `python queen_distance_extension.py --inputs benchmark/instances --advance progress --rounds 10 --seconds 1800`. Completed thresholds are checkpointed per instance. A resource cutoff records the attempt and retains the last verified lower bound. Re-running resumes at that bound. The benchmark flag `--require-all-shortest` requires 627 certified witnesses before returning success.

For exhaustive iteration without a per-threshold time limit, set `--seconds 0 --rounds 100`. The extension tracks ten cases; four have equal endpoints in their distance interval and six still have an open distance. The unrestricted search may take much longer on the larger instances. This option does not certify an interval until its search has actually finished.

The [mathematical proof](reproduction/queen_distance/距离切口与全局最短性.md) documents the search cut, diagonal blocking and equality of the path length and lower bound. [Per-case evidence](reproduction/queen_distance/ten.jsonl) gives the current intervals. [Parent release](https://github.com/WTY12345/BlockLift/releases/tag/certified-core-20261208).
