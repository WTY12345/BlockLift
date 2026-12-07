"""Regenerate the paper figures and family table from the archived result files.
python rebuild.py --core core-paper-per-instance.csv --solvers all_results.csv --matched matched-core-only.jsonl
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


out = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
for name in ("core", "solvers", "matched"):
    parser.add_argument("--" + name, type=Path, required=True)
args = parser.parse_args()
ink, blue, rust = "#253442", "#006C80", "#AF4B24"
plt.rcParams.update({"font.size": 9, "font.family": "Times New Roman", "mathtext.fontset": "stix", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": ink, "text.color": ink, "pdf.fonttype": 42})
def save(fig, name):
    fig.savefig(out / (name + ".pdf"), bbox_inches="tight", pad_inches=.10)
    fig.savefig(out / (name + ".png"), dpi=240, bbox_inches="tight", pad_inches=.10)
    plt.close(fig)

def snapshot(ax, coords, edges, tokens, title, subtitle):
    for a,b in edges:
        x,y = zip(coords[a],coords[b])
        ax.plot(x,y,color="#687784",linewidth=1.1,zorder=1)
    for name,(x,y) in coords.items():
        ax.scatter(x,y,s=280,facecolor=blue if name in tokens else "white",edgecolor=ink,zorder=2)
        ax.text(x,y,name,ha="center",va="center",fontsize=9,color="white" if name in tokens else ink)
    ax.set_aspect("equal")
    ax.set_xlim(-.36,2.36)
    ax.set_ylim(-.62,1.83)
    ax.set_title(title,fontsize=10,fontweight="bold")
    ax.text(1,-.46,subtitle,ha="center",fontsize=8)
    ax.axis("off")

fig,axs=plt.subplots(1,3,figsize=(6.55,2.05))
coords={"1":(0,0),"2":(.67,0),"3":(1.33,0),"4":(2,0),"x":(1,1.18),"y":(2,1.18)}
edges=[("1","2"),("2","3"),("3","4"),("x","y")]+[("x",str(i)) for i in range(1,5)]
for ax,occ,title,msg in zip(axs,[("1","3","y"),("1","4","y"),("2","4","y")],
                             ["Start","Move 1: 3 → 4","Move 2: 1 → 2"],["{1, 3} blocks x","{1, 4} blocks x","{2, 4} blocks x"]):
    snapshot(ax,coords,edges,occ,title,msg)
fig.tight_layout(w_pad=.4)
save(fig,"blocking")

fig,axs=plt.subplots(1,4,figsize=(6.65,1.83))
coords={"a":(0,1.2),"z":(1,1.48),"c":(2,1.2),"v":(0,0),"u":(2,0)}
edges=[("a","z"),("z","c"),("a","c"),("u","v"),("a","v"),("c","u")]
for ax,occ,title,msg in zip(axs,[("a","u"),("z","u"),("z","v"),("c","v")],
                            ["Start","a → z","u → v","z → c"],["exterior u","witness u","witness v","exterior v"]):
    snapshot(ax,coords,edges,occ,title,msg)
fig.tight_layout(w_pad=.7)
save(fig,"common-witness")

def readcsv(p):
    with p.open(encoding="utf-8-sig",newline="") as src:
        return list(csv.DictReader(src))

cases=readcsv(args.core)
index={(Path(r["graph"]).name,Path(r["endpoints"]).name):r for r in cases}
assert len(cases)==len(index)==693
def group(f):
    if f.startswith(("power","square")) or f=="sp":
        return "SP / Power / Square"
    return {"exp_instance":"EXP","ph-isr":"Pigeonhole","queen":"Queen","color04":"Color04",
            "random_instance":"Random","grid":"Grid","handcrafted":"Handcrafted"}[f]
family=defaultdict(Counter)
for r in cases:
    f=family[group(r["family"])]
    f["n"]+=1
    f[r["status"]]+=1
    f["shortest"]+=r["status"]=="found" and r["optimality_evidence"]!="path_only"
base=defaultdict(Counter)
seen=set()
for r in readcsv(args.solvers):
    k=(r["col_file"],r["dat_file"])
    if k not in index or r["solver"] not in {"v47-d1-d2","paris","nuasp","reconfaigeration"}:
        continue
    key=(r["solver"],k)
    assert key not in seen
    seen.add(key)
    if (r["status"],r["result"])!=("OK","YES"):
        continue
    ours=index[k]
    assert ours["status"]=="found"
    delta=int(ours["length"])-int(r["transition_length"])
    base[r["solver"]][("shorter" if delta<0 else "longer" if delta>0 else "equal")]+=1
    if r["solver"]=="v47-d1-d2":
        assert delta==0
        family[group(ours["family"])]["srip"]+=1
assert len(seen)==4*693
with (out/"family.csv").open("w",encoding="utf-8",newline="") as fp:
    wr=csv.writer(fp)
    wr.writerow(["family","instances","BlockLift paths","unreachable","shortest evidence","SRIP paths","additional paths"])
    for f,v in family.items():
        wr.writerow([f,v["n"],v["found"],v["unreachable"],v["shortest"],v["srip"],v["found"]-v["srip"]])
print(dict(base))
ordered=sorted(family,key=lambda f:-family[f]["found"]+family[f]["srip"])
fig,ax=plt.subplots(figsize=(5.9,2.85))
for j,f in enumerate(ordered):
    val=family[f]["found"]-family[f]["srip"]
    ax.hlines(j,0,val,color="#a9bcc0",lw=2)
    ax.scatter(val,j,color=blue,s=24,zorder=3)
    ax.text(val+1.5,j,str(val),va="center")
ax.set(yticks=range(len(ordered)),yticklabels=ordered,xlim=(-2,100),xlabel="Additional verified paths relative to the published SRIP configuration")
ax.invert_yaxis()
ax.spines["left"].set_visible(False)
ax.tick_params(axis="y",length=0)
fig.tight_layout()
save(fig,"coverage")

rows=[json.loads(s) for s in args.matched.read_text(encoding="utf8").splitlines() if s]
fig,(ax,bx)=plt.subplots(1,2,figsize=(6.65,2.85),gridspec_kw={"width_ratios":[1.35,1]})
det=sorted((r for r in rows if r["family"]=="detour"),key=lambda r:r["pairs"])
for label,col,mark,select in [("2-SAT",blue,"o",lambda r:r["implicit"]),("A*",rust,"s",lambda r:r["core_only"]["200000"])]:
    ok=[r for r in det if select(r)["status"]=="complete"]
    ax.plot([r["pairs"] for r in ok],[1000*select(r)["seconds"] for r in ok],color=col,marker=mark,ms=4,label=label)
    cap=[r for r in det if select(r)["status"]!="complete"]
    ax.scatter([r["pairs"] for r in cap],[1000*select(r)["seconds"] for r in cap],marker="x",color=col)
ax.set(xscale="log",yscale="log",xlabel="Exterior pairs",ylabel="Median elapsed time (ms)",title="(a) Forced detour")
ax.set_xticks([8,24,64,256,1024],labels=["8","24","64","256","1,024"])
ax.legend(frameon=False,fontsize=8)
for i,(f,n) in enumerate([("path","Path"),("sparse","Sparse"),("detour","Detour")]):
    sub=[r for r in rows if r["family"]==f and r["pairs"]==1024]
    for dx,col,mark,sel in [(-.1,blue,"o",lambda r:r["implicit"]),(.1,rust,"s",lambda r:r["core_only"]["200000"])]:
        xs=[sel(r) for r in sub]
        bx.scatter(i+dx,median(x["seconds"] for x in xs)*1000,color=col,marker=mark if all(x["status"]=="complete" for x in xs) else "x")
bx.set(yscale="log",xticks=[0,1,2],xticklabels=["Path","Sparse","Detour"],xlim=(-.45,2.45),title="(b) At 1,024 pairs")
for a in (ax,bx):
    a.grid(axis="y",alpha=.2)
fig.tight_layout()
save(fig,"scaling")

