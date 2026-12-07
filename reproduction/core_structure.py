"""Screen CoRe inputs for a small certified matched exterior and solve certified cases."""
import argparse
from collections import Counter, deque
import csv
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

import verify_benchmark as verify
from matched_exterior_experiment import implications, lift, scc

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def vertex_count(path):
    with path.open("rb") as stream:
        return next(int(r.split()[-2]) for r in stream if r.startswith(b"p "))


def endpoint_size(path):
    rows = [r.split() for r in path.read_bytes().splitlines() if r.startswith((b"s ", b"t "))]
    assert len(rows) == 2 and len(rows[0]) == len(rows[1])
    return len(rows[0]) - 1


def match_for_endpoints(adj, start, goal):
    left = tuple(verify.bits(start))
    right = tuple(verify.bits(((1 << len(adj)) - 1) ^ start))
    differing = start ^ goal
    columns = {v: i for i, v in enumerate(right)}
    neighbors, lengths = [], [0]
    for u in left:
        allowed = differing if differing >> u & 1 else ~differing
        neighbors.extend(columns[v] for v in verify.bits(adj[u] & ~start & allowed))
        lengths.append(len(neighbors))
    if not neighbors:
        return ()
    graph = csr_matrix(([True] * len(neighbors), neighbors, lengths),
                       shape=(len(left), len(right)))
    mates = maximum_bipartite_matching(graph, perm_type="column")
    return tuple((u, right[v]) for u,v in zip(left, mates) if v >= 0)


def independent_sets(adj, vertices, size):
    return tuple(sum(1 << v for v in group)
                 for group in combinations(vertices, size)
                 if all(not (adj[u] >> v & 1) for u, v in combinations(group, 2)))


def solve(adj, start, goal, core, pairs, placements):
    side = {v: 2*i+j for i, pair in enumerate(pairs) for j,v in enumerate(pair)}
    def word(mask):
        return sum((mask >> v & 1) << i for i,(_,v) in enumerate(pairs))

    conflicts = [(side[u], side[v]) for u in side for v in verify.bits(adj[u])
                 if v in side and side[u] < side[v] and side[u]//2 != side[v]//2]
    base = implications(len(pairs), conflicts)
    ranks, sizes = scc(base)
    assert all(ranks[2*i] != ranks[2*i+1] for i in range(len(pairs)))
    ws, wt = word(start), word(goal)
    frozen = tuple(i for i in range(len(pairs)) if sizes[ranks[2*i]] > 1)
    if any((ws ^ wt) >> i & 1 for i in frozen):
        return None, None, 0
    fixed = tuple(2*i+(ws >> i & 1) for i in frozen)
    units = {x: tuple(side[v]^1 for u in verify.bits(x) for v in verify.bits(adj[u]) if v in side)
             for x in placements}
    queries = 0
    def witness(x, y):
        nonlocal queries
        queries += 1
        ranks, _ = scc(implications(len(pairs), conflicts, fixed+units[x]+units[y]))
        if any(ranks[2*i] == ranks[2*i+1] for i in range(len(pairs))):
            return None
        return sum((ranks[2*i+1] > ranks[2*i]) << i for i in range(len(pairs)))

    cmask = sum(1 << v for v in core)
    a, z = start & cmask, goal & cmask
    queue, parent = deque([a]), {a: None}
    while queue and z not in parent:
        x = queue.popleft()
        for u in verify.bits(x):
            for v in verify.bits(cmask ^ x):
                y = x ^ (1 << u) ^ (1 << v)
                if y not in units or y in parent:
                    continue
                if (w := witness(x, y)) is not None:
                    parent[y] = (x, w)
                    queue.append(y)
    if z not in parent:
        return None, None, queries
    route, x = [], z
    while parent[x] is not None:
        previous, w = parent[x]
        route.append((x, w))
        x = previous
    moves, x, w = [], a, ws
    for y, endpoint in (*reversed(route), (z,wt)):
        for _,choice in lift(base, w, endpoint, x):
            i = (w ^ choice).bit_length()-1
            j = (w >> i) & 1
            moves.append((pairs[i][j]+1, pairs[i][1-j]+1))
            w = choice
        if x != y:
            moves.append(((x & ~y).bit_length(), (y & ~x).bit_length()))
        x = y
    return moves, len(route), queries


def screen(graph, ends, root, max_core):
    began = perf_counter()
    n = vertex_count(root/graph)
    k = endpoint_size(root/ends)
    lower = n-2*min(k,n-k)
    stats = dict(graph=graph, endpoints=ends, family=Path(graph).parent.name, n=n, k=k)
    if lower > max_core:
        return dict(stats, status="size_bound", core_lower_bound=lower, screen_seconds=perf_counter()-began)
    adj = verify.graph(graph)
    start, goal = verify.endpoint_masks(ends, adj)
    pairs = match_for_endpoints(adj, start, goal)
    matched = {v for pair in pairs for v in pair}
    core = tuple(v for v in range(n) if v not in matched)
    r = len(core)
    stats.update(core_size=r, pairs=len(pairs))
    if r > max_core:
        return dict(stats, status="matching_bound", screen_seconds=perf_counter()-began)
    a = k-len(pairs)
    if independent_sets(adj, core, a+1):
        return dict(stats, status="selected_core_unsaturated", screen_seconds=perf_counter()-began)
    placements = independent_sets(adj, core, a)
    assert placements
    for u,v in pairs:
        assert adj[u] >> v & 1
        assert (start >> u & 1) + (start >> v & 1) == 1
        assert (goal >> u & 1) + (goal >> v & 1) == 1
    end_screen = perf_counter()
    moves, jumps, queries = solve(adj,start,goal,core,pairs,placements)
    end_solve = perf_counter()
    if moves is not None:
        verify.explicit(adj,start,goal,moves,len(moves))
        assert len(moves) <= jumps+(jumps+1)*len(pairs)
    return dict(stats, status="certified", screen_seconds=end_screen-began,
                solve_seconds=end_solve-end_screen, result="unreachable" if moves is None else "found",
                core=[v+1 for v in core], matching=[[u+1,v+1] for u,v in pairs],
                core_placements=len(placements), core_jumps=jumps, queries=queries,
                length=None if moves is None else len(moves), moves=moves)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, default=HERE/"benchmark/instances")
    p.add_argument("--manifest", type=Path, default=HERE/"benchmark/core-693.csv")
    p.add_argument("--reference", type=Path, default=HERE/"data/reproduced-core-693.jsonl")
    p.add_argument("--max-core", type=int, default=12)
    p.add_argument("--output", type=Path, required=True)
    a=p.parse_args()
    if not 0 <= a.max_core <= 16:
        p.error("use a maximum core size from zero to sixteen")
    verify.DATA=a.inputs.resolve()
    with a.manifest.open(encoding="utf-8-sig", newline="") as stream:
        suite=list(csv.reader(stream))
    reference=verify.records(a.reference)
    assert len(suite)==len(reference)==693
    counters=Counter()
    with a.output.open("x",encoding="utf-8",buffering=1) as out:
        for g,e in suite:
            row=screen(g,e,verify.DATA,a.max_core)
            if row["status"]=="certified":
                assert row["result"]==reference[g,e]["run"]["status"], row
            counters[row["status"]]+=1
            out.write(json.dumps(row)+"\n")
    print(dict(counters))


if __name__=="__main__":
    main()
