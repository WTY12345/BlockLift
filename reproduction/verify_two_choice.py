from collections import deque
from itertools import combinations,product
from random import Random

rng=Random(1206)
core=[frozenset([i]) for i in range(3)]
local=[({3,5},{4,6}),({7,8},{7,9}),({10},{11})]
groups=[{0,1,2},{3,4,5,6},{7,8,9},{10,11}]
inside=[(0,1),(0,2),(1,2),(3,4),(4,5),(5,6),(3,6),(8,9),(10,11)]
cross=[(x,y) for i,B in enumerate(groups) for C in groups[i+1:] for x in B for y in C]
assign=list(product(range(2),repeat=3))
def make(x,t):
    return core[x].union(*(L[v] for L,v in zip(local,t)))
def explore(edges,start):
    d={start:0}
    q=deque([start])
    while q:
        u=q.popleft()
        for v in edges[u]:
            if v not in d:
                d[v]=d[u]+1
                q.append(v)
    return d
comparisons=0
for _ in range(300):
    graph=set(inside)|{e for e in cross if rng.random()<0.13}
    legal=lambda x: not any(u in x and v in x for u,v in graph)
    states={make(x,t):(x,t) for x in range(3) for t in assign if legal(make(x,t))}
    raw={u:[] for u in states}
    for a,b in combinations(states,2):
        if len(a^b)==2:
            raw[a].append(b)
            raw[b].append(a)
    literals=list(product(range(3),range(2)))
    impl={l:{l} for l in literals}
    for i,j in combinations(range(3),2):
        for v,w in product(range(2),repeat=2):
            if not legal(local[i][v]|local[j][w]):
                impl[i,v].add((j,1-w))
                impl[j,w].add((i,1-v))
    for l in literals:
        for k in literals:
            if l in impl[k]:
                impl[k].update(impl[l])
    lock={0}|{l[0] for l in literals if any(k!=l and k in impl[l] and l in impl[k] for k in literals)}
    for a,(cx,tx) in states.items():
        opts={x:{t for t in assign if all(t[i]==tx[i] for i in lock) and make(x,t) in states} for x in range(3)}
        adj={x:[y for y in range(3) if y!=x and opts[x]&opts[y]] for x in range(3)}
        q=explore(adj,cx)
        d=explore(raw,a)
        for b,(cy,ty) in states.items():
            accepted=cy in q and ty in opts[cy]
            assert accepted==(b in d)
            if accepted and q[cy]<=1:
                assert d[b]==len(b-a)
            comparisons+=1
print(f"{comparisons} endpoint pairs compared with concrete BFS")

