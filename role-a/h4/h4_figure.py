"""Role A, H4: figure from the 18 campaign logs (run in data/role-a/H4). Usage: python3 h4_figure.py h4_jitter.png"""
import csv, sys, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
def iv(f):
    t=[int(r['t_us'])/1000 for r in csv.DictReader(open(f)) if r['direction']=='TX' and r['event']=='FRAME' and r['t_us']]
    return np.diff(np.array(t))
C={"none":"#eb6834","iso":"#2a78d6"}; NAME={"none":"No isolation","iso":"QNX 8 isolation"}; MK={"none":"o","iso":"D"}
INK,INK2,GRID,BG="#1f1f1e","#6b6a64","#e4e3de","#fcfcfb"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.edgecolor":GRID,"axes.labelcolor":INK2,"xtick.color":INK2,"ytick.color":INK2})
fig,(a,b)=plt.subplots(1,2,figsize=(11,4.3),gridspec_kw={"width_ratios":[1.1,1]}); fig.patch.set_facecolor(BG)
for ax in (a,b):
    ax.set_facecolor(BG)
    for s in ("top","right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y",color=GRID,linewidth=0.8); ax.set_axisbelow(True)
lab=["car_counter only","+ 2 busy threads","+ 4 busy threads\n(CPU saturated)"]
for i,L in enumerate(["L1","L2","L3"]):
    for m in ["none","iso"]:
        vals=[np.max(np.abs(iv(f"h4_{m}_{L}_r{r}.csv")-100)) for r in (1,2,3)]
        x=i+(-0.15 if m=="none" else 0.15)
        a.plot([x-0.09,x+0.09],[np.mean(vals)]*2,color=C[m],linewidth=2,solid_capstyle="round")
        a.scatter([x]*3,vals,s=46,marker=MK[m],color=C[m],edgecolor=BG,linewidth=1.2,zorder=3,label=NAME[m] if i==0 else None)
        if L=="L3":
            a.annotate(f"{max(vals):.2f} ms",(x,max(vals)),xytext=(10 if m=="iso" else -10,2),textcoords="offset points",
                       ha="left" if m=="iso" else "right",va="bottom",color=INK,fontsize=9)
a.axhline(10,color=INK2,linestyle=(0,(4,3)),linewidth=1)
a.text(-0.45,10.25,"EX01 limit: 100 ms ± 10 ms",color=INK2,fontsize=9,va="bottom")
a.set_xticks(range(3)); a.set_xticklabels(lab,color=INK); a.set_xlim(-0.5,2.5); a.set_ylim(0,15)
a.set_ylabel("Worst deviation from 100 ms (ms)")
a.set_title("Worst deviation in each 5-min run (dots) and mean (bar)",loc="left",color=INK,fontsize=10.5)
a.legend(frameon=False,loc="upper left",bbox_to_anchor=(0,0.93),labelcolor=INK)
bins=np.arange(86,114.01,0.5)
for m in ["none","iso"]:
    x=np.concatenate([iv(f"h4_{m}_L3_r{r}.csv") for r in (1,2,3)])
    h,e=np.histogram(x,bins=bins); h=np.where(h==0,np.nan,h)
    b.step(e[:-1],h,where="post",color=C[m],linewidth=2,label=f"{NAME[m]} ({len(x)} intervals)")
b.set_yscale("log"); b.set_ylim(0.6,3e5)
for v,t,ha in ((90,"−10 ms","right"),(110,"+10 ms","left")):
    b.axvline(v,color=INK2,linestyle=(0,(4,3)),linewidth=1)
    b.text(v+(0.4 if ha=="left" else -0.4),2e3,t,color=INK2,fontsize=9,ha=ha)
b.set_xlabel("Interval between two heartbeat frames (ms)"); b.set_ylabel("Number of intervals (log scale)")
b.set_title("Every interval at saturating load (3 runs pooled)",loc="left",color=INK,fontsize=10.5)
b.legend(frameon=False,loc="upper center",labelcolor=INK,fontsize=9,ncol=1)
fig.suptitle("H4: under saturating inference load, isolation keeps the 10 Hz heartbeat within 0.94 ms; without it, up to 13.75 ms",
             x=0.01,ha="left",color=INK,fontsize=11,fontweight="bold")
fig.tight_layout(rect=(0,0,1,0.94))
fig.savefig(sys.argv[1] if len(sys.argv)>1 else "h4_jitter.png",dpi=200,facecolor=BG); print("ok")
