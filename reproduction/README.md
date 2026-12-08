# BlockLift paper reproduction

[English](README.md) · [简体中文](README.zh-CN.md)

Use Python 3.14.2 for the recorded environment. Commands below run from the directory
containing both blocklift/ and reproduction/. The archive includes the solver and the downloader.
The downloader fetches the pinned public inputs (around 300 MB unpacked).

For the integrated **617 shortest-path** results, use the [certified CoRe release and commands](../README.md#certified-core-release). This page also documents the original timed measurements.

## Replay the archived paper evidence

~~~sh
python -m pip install -r reproduction/requirements.txt
python -X utf8 download_benchmark.py
python -X utf8 reproduction/verify_paper_witnesses.py --inputs benchmark/instances
python -X utf8 reproduction/paper_comparison.py --output checked/paper-comparison.json
python -X utf8 reproduction/core_reproduction_table.py --run reproduction/data/reproduced-core-693.jsonl --references reproduction/data/public-reference.csv --audit reproduction/data/audit-summary.json --output-dir checked
python -X utf8 reproduction/summarize_revision.py --output checked/revision-summary.json
python -X utf8 reproduction/ablation/ablation_metrics.py --output checked/ablation.json
python -X utf8 reproduction/summarize_matched.py --original reproduction/data/matched-original.jsonl --same-objective reproduction/data/matched-core-only.jsonl --large-cap reproduction/data/matched-large-cap.jsonl --output checked/matched-summary.json
~~~

The archived results contain 627 verified legal paths and 66 independently checked
non-reachability conclusions. The internal 15-second cutoff covers 688 cases. The complete
in-process CLI cutoff covers 685, including input, output, and positive-witness validation.
Negative certificate replay is separate. The 693-case comparator joins by graph
and endpoint filenames. The pooled 575 lengths use the separate author-reference table.

## Regenerate solver and experiment runs

~~~sh
python -X utf8 run_benchmark.py --seconds 15 --output fresh-core-693.jsonl
python -X utf8 reproduction/verify_paper_witnesses.py --inputs benchmark/instances --run fresh-core-693.jsonl --allow-variation
python -X utf8 reproduction/factorial_ablation.py --solver . --inputs benchmark/instances --output checked/factorial.jsonl
python -X utf8 reproduction/cross_family_ablation.py --solver . --inputs benchmark/instances --output checked/fixed-order.jsonl
python -X utf8 reproduction/core_structure.py --max-core 12 --inputs benchmark/instances --output checked/core-structure.jsonl
python -X utf8 reproduction/core_size_scaling.py --output checked/core-size.jsonl
python -X utf8 reproduction/matched_core_only.py --output checked/matched-standard.jsonl
python -X utf8 reproduction/matched_core_only.py --seconds 5 --caps 1000000 --select detour:1024 frozen:256 --output checked/matched-large-cap.jsonl
python -X utf8 reproduction/proof_audit.py
python -X utf8 reproduction/verify_two_choice.py
~~~

Both ablation drivers accept --limit 2 for smoke runs. Machine and load affect
time-limited outcomes. The default verifier checks the paper's exact tally.
The --allow-variation option checks returned conclusive witnesses and reports unresolved cases.

## Optional same-machine baseline

The archived paired experiment used the original ReconfAIGERation competition container with
one CPU, 4 GiB of RAM, and a four-second end-to-end cutoff. Use a Linux Python 3.14 environment
with the frozen dependencies and an executable from the official container. The bundled
container_same_machine.py accepts --solver, --inputs, --baseline, and --output. The 28 archived
records are included. SRIP comparisons use the authors' released CSV.

[Docker reproduction commands](same-machine.md) · [Official ReconfAIGERation container](https://github.com/core-challenge/2022solver-showcase/blob/main/Froleyks/README.md)

## Additional checks and source map

# BlockLift review artifact

From the root of the extracted archive, use Python 3 and Matplotlib.

1. Rebuild the 693-instance outcome and length tables from the independent run.

~~~sh
python core_reproduction_table.py --run data/reproduced-core-693.jsonl --references data/public-reference.csv --audit data/audit-summary.json --output-dir checked
~~~

2. Recompute the matched-exterior comparison and reproduce the figures and family counts.

~~~sh
python summarize_matched.py --original data/matched-original.jsonl --same-objective data/matched-core-only.jsonl --large-cap data/matched-large-cap.jsonl --output checked/matched-summary.json
python figures/rebuild.py --core checked/core-paper-per-instance.csv --solvers data/all_results.csv --matched data/matched-core-only.jsonl
~~~

3. To replay witnesses on the pinned original graph and endpoints, download the inputs and run the checker.

~~~sh
python download_benchmark.py
python verify_paper_witnesses.py
~~~

Section 5.1 uses the 693-instance records and the SRIP authors' normal positive completions. Section 5.3 uses the two JSONL ablations under ablation/. Section 5.4 uses the matched-core-only and large-cap JSONL files. The full suite and the matched-exterior experiment use distinct programs. The full-suite branch dispatcher has access to benchmark identifiers. SHA256SUMS covers this directory's versioned files.


Recount the stored entries and expanded path lengths for Section 5.2:

    python compressed_witness_sizes.py data/reproduced-core-693.jsonl data/compressed-witness-sizes.csv


## Full manuscript audit

Run in the extracted directory with Python 3. These checks use the original benchmark inputs and recorded results. The 40-case audit rerun is in data/matched-audit-rerun.jsonl.

    python download_benchmark.py
    python verify_paper_witnesses.py
    python audit_results.py
    python ablation/ablation_metrics.py --output checked/ablation.json
    python proof_audit.py
    python verify_two_choice.py

Use --inputs with an existing pinned input directory for audit_results.py and verify_paper_witnesses.py. Run the earlier rebuild command before ablation/ablation_metrics.py to create checked/. proof_audit.py performs exhaustive five-vertex quotient and one-vacancy tests, a matched-core differential test, and a fragment-verifier differential test. The bundled ablation drivers use the pinned solver. Archived summaries use only this directory.

In the archived core-paper summaries, solver_certificate and external_exact_length are disjoint classification buckets, not independently replayed shortestness proofs. The revised paper reports the independent endpoint bound, the matching external lengths, and the solver indications separately.

## 运行两项消融与核心筛查 / Run the ablations and core screen

The full-suite, factorial, fixed-order and scaling figures use the archived JSONL. Solver-only
times are in run.seconds and whole CLI wall-clock times are in command_seconds. The new
summary script reports the empirical 95th percentile by nearest rank.

From this directory when extracted as review/ inside the pinned BlockLift checkout:

    python -X utf8 download_benchmark.py
    python -X utf8 factorial_ablation.py --solver .. --output factorial-rerun.jsonl
    python -X utf8 cross_family_ablation.py --solver .. --output fixed-order-rerun.jsonl
    python -X utf8 core_structure.py --max-core 12 --output core-screen-rerun.jsonl
    python -X utf8 core_size_scaling.py --output core-size-rerun.jsonl
    python -X utf8 summarize_revision.py --output checked/revision-summary.json

The two ablation commands support --limit 2 for a smoke run. They read the pinned
manifest, downloaded inputs and stored reference outcomes from this directory by default. For a separate extraction, pass the path to the pinned checkout with --solver.
When reusing a downloaded dataset elsewhere, pass --inputs to each command.
Install the pinned solver's requirements before the ablations; the new matching screen
and scaling drivers also use SciPy 1.18.1. The historical 693-case run and its wall-clock
measurements are replayed, not regenerated, by the summary command.

| Manuscript item | Source |
| --- | --- |
| Table 1 and §5.1 coverage / timings | data/reproduced-core-693.jsonl, data/public-reference.csv, data/revision-summary.json, and the public SRIP snapshot |
| Table 2 and grouped gains/losses | ablation/693例四组消融.jsonl |
| Fixed-order contraction | ablation/跨图族摘要消融.jsonl |
| Figure 4 and original fixed-triangle comparison | data/matched-core-only.jsonl, data/matched-large-cap.jsonl |
| Matched-core screening and core-size experiment | data/core-structure-693.jsonl, data/core-size-scaling.jsonl |

The matching screen checks just one maximum matching per input. A counting or matching
bound can exclude a core of at most 12 vertices. A saturation failure for the selected
matching leaves that instance undecided for this decomposition condition.
