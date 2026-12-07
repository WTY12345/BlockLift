from collections import deque
from itertools import combinations,product
from pathlib import Path
from random import Random
import runpy, time

rng=Random(1206)
ref=Path(__file__).resolve().parent
m=runpy.run_path(str(ref/'matched_exterior_experiment.py'))
check=runpy.run_path(str(ref/'verify_benchmark.py'))
def comps(vertices,edges):
    lookup={}
    for v in vertices:
        if v in lookup:continue
        lookup[v]=v
        q=[v]
        for u in q:
            for w in edges[u]:
                if w not in lookup:
                    lookup[w]=v
                    q.append(w)
    return lookup
def quotient(vertices,edges,labels):
    same={x:[y for y in edges[x] if labels[y]==labels[x]] for x in vertices}
    classes=comps(vertices,same)
    result={c:set() for c in classes.values()}
    for x in vertices:
        result[classes[x]].update(classes[y] for y in edges[x] if classes[x]!=classes[y])
    return classes,result
def independence(E,C):
    return not any(x in C and y in C for x,y in E)
def jump_graph(V):
    return {x:{y for y in V if len(x^y)==2} for x in V}

num_prefix=num_vacancy=0
pairs=list(combinations(range(5),2))
blocks=(set(range(2)),set(range(2,5)))
for mask in range(1<<len(pairs)):
    E={p for i,p in enumerate(pairs) if mask>>i&1}
    local=[]
    for B in blocks:
        legal=[frozenset(C) for k in range(len(B)+1) for C in combinations(B,k) if independence(E,C)]
        local.append(legal)
    a,b=(max(map(len,x)) for x in local)
    A,B=([x for x in L if len(x)==c] for L,c in zip(local,(a,b)))
    label=lambda x:frozenset(v for u,v in E|{(v,u) for u,v in E} if u in x and v not in blocks[0])
    old={c:label(c) for c in A}
    cls,adj=quotient(A,jump_graph(A),old)
    V=[(c,y) for c in adj for y in B if not label(c)&y]
    eb=jump_graph(B)
    ee={(c,y):{(d,z) for d,z in V if (c==d and z in eb[y]) or (y==z and d in adj[c])} for c,y in V}
    q1=comps(V,ee)
    V2=[x|y for x,y in product(A,B) if independence(E,x|y)]
    q2=comps(V2,jump_graph(V2))
    for x,y in product(V2,repeat=2):
        proj=lambda u:(cls[u&blocks[0]],u&blocks[1])
        assert (q1[proj(x)]==q1[proj(y)])==(q2[x]==q2[y])
        num_prefix+=1

    VV=[x|y for x,y in product(*local) if len(x)+len(y)==a+b-1 and independence(E,x|y)]
    eg=jump_graph(VV)
    labels={x:len(x&blocks[0]) for x in VV}
    cmap,qg=quotient(VV,eg,labels)
    for x in VV:
        dist={x:0};todo=deque([x])
        while todo:
            u=todo.popleft()
            for v in eg[u]:
                w=int(labels[u]!=labels[v])
                if dist[u]+w<dist.get(v,1000):
                    dist[v]=dist[u]+w
                    (todo.append if w else todo.appendleft)(v)
        qdist={cmap[x]:0};todo=deque([cmap[x]])
        while todo:
            u=todo.popleft()
            for v in qg[u]:
                if v not in qdist:qdist[v]=qdist[u]+1;todo.append(v)
        for v in VV:
            assert dist.get(v)==qdist.get(cmap[v])
            num_vacancy+=1
print('Prefix exhaustive, graphs',1024,'endpoints',num_prefix)
print('Vacancy exhaustive, graphs',1024,'endpoints',num_vacancy)

ran=ncheck=0
for _ in range(900):
    p=3
    conflicts=tuple((u,v) for u,v in combinations(range(2*p),2) if u//2!=v//2 and rng.random()<.18)
    forbid=tuple(tuple(l for l in range(2*p) if rng.random()<.11) for k in range(3))
    V=[(c,e) for c,e in product(range(3),range(1<<p)) if
       all(((e>>(v//2))&1)!=(v&1) or ((e>>(u//2))&1)!=(u&1) for u,v in conflicts)
       and all(((e>>(v//2))&1)!=(v&1) for v in forbid[c])]
    neigh={x:[y for y in V if (x[0]==y[0] and (x[1]^y[1]).bit_count()==1) or (x[0]!=y[0] and x[1]==y[1])] for x in V}
    if not V:continue
    ran+=1
    for s,t in (rng.choices(V,k=2) for _ in range(10)):
        dist={s:0}
        q=deque([s])
        while q:
            x=q.popleft()
            for y in neigh[x]:
                fee=int(x[0]!=y[0])
                if dist[x]+fee<dist.get(y,1000):
                    dist[y]=dist[x]+fee
                    (q.append if fee else q.appendleft)(y)
        case=m['Case']('audit',p,0,conflicts,forbid,s,t)
        path,_,status=m['implicit'](case,time.perf_counter()+100,1000000)
        assert status=='complete'
        assert (path is not None)==(t in dist)
        if path:
            assert path[0]==s and path[-1]==t
            assert all(v in neigh[u] for u,v in zip(path,path[1:]))
            assert sum(u[0]!=v[0] for u,v in zip(path,path[1:]))==dist[t]
        ncheck+=1
print('Matched prototype random graphs',ran,'endpoints',ncheck)

for _ in range(1000):
    n=5
    E={edge for edge in combinations(range(n),2) if rng.random()<.4}
    adj=[sum(1<<v for v in range(n) if tuple(sorted((u,v))) in E) for u in range(n)]
    S=rng.choice([sum(1<<u for u in C) for k in range(n+1) for C in combinations(range(n),k) if independence(E,C)])
    state=S
    moves=[tuple(rng.sample(range(n),2)) for i in range(rng.randrange(0,9))]
    ok=True
    for u,v in moves:
        if not state>>u&1 or state>>v&1:
            ok=False; break
        state^=1<<u
        if state&adj[v]:
            ok=False; break
        state^=1<<v
    nodes=[[]]+[['move',u,v] for u,v in moves]
    nodes.append(['seq',*range(1,len(nodes))])
    try:
        check['compressed'](adj,S,state,dict(nodes=nodes,root=len(nodes)-1),len(moves),0)
        accepted=True
    except AssertionError:
        accepted=False
    assert accepted==ok
print('Compressed verifier differential cases',1000)

