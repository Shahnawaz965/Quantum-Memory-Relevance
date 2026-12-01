#!/usr/bin/env python3
"""Rebuild the Paper 2 figures from the archived P5/P6 validation CSVs."""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"figures"; OUT.mkdir(exist_ok=True)
p5=pd.read_csv(ROOT/"p5_replication_results.csv")
p6=pd.read_csv(ROOT/"p6_allocation_validation.csv")

def erlang_b(c,a):
    b=1.0
    for n in range(1,int(c)+1): b=a*b/(n+a*b)
    return b

s=p5.groupby(["capacity_slots_per_link","arrival_rate_per_s"]).agg(
    block=("blocking_probability","mean"),
    throughput=("qualified_throughput_per_s","mean"),
    throughput_sd=("qualified_throughput_per_s","std"),
    service_ms=("mean_service_time_ms","mean")).reset_index()
s["erlang_b"]=[erlang_b(c,rate*ms/1000) for c,rate,ms in zip(s.capacity_slots_per_link,s.arrival_rate_per_s,s.service_ms)]

fig,ax=plt.subplots(figsize=(8.5,5.2))
for c in sorted(s.capacity_slots_per_link.unique()):
    d=s[s.capacity_slots_per_link==c]
    ax.plot(d.arrival_rate_per_s,d.block,marker="o",label=f"{c} logical path slot(s), simulation")
    ax.plot(d.arrival_rate_per_s,d.erlang_b,"--",label=f"{c} slot(s), Erlang-B")
ax.set(xlabel="Offered arrival rate (requests/s)",ylabel="Blocking probability",title="P5 — Simulated blocking and Erlang-B reference")
ax.grid(alpha=.25); ax.legend(fontsize=8,ncol=2); fig.tight_layout()
fig.savefig(OUT/"p5_blocking_erlang_b.png",dpi=220); plt.close(fig)

fig,ax=plt.subplots(figsize=(8.5,5.2))
for c in sorted(s.capacity_slots_per_link.unique()):
    d=s[s.capacity_slots_per_link==c]
    ax.errorbar(d.arrival_rate_per_s,d.throughput,yerr=d.throughput_sd,marker="o",capsize=3,label=f"{c} logical path slot(s)")
ax.set(xlabel="Offered arrival rate (requests/s)",ylabel="Qualified throughput (1/s)",title="P5 — Application-qualified throughput")
ax.grid(alpha=.25); ax.legend(); fig.tight_layout()
fig.savefig(OUT/"p5_qualified_throughput.png",dpi=220); plt.close(fig)

fig,axs=plt.subplots(1,3,figsize=(14,4.8),sharey=True)
for ax,(thr,d) in zip(axs,p6.groupby("memory_fidelity_threshold")):
    budgets=sorted(d.budget_fraction_of_usable_capacity.unique()); x=np.arange(len(budgets)); w=.24
    for j,policy in enumerate(["uniform","weak-link-greedy","screened-AQMY-optimal"]):
        z=d[d.policy==policy].set_index("budget_fraction_of_usable_capacity").reindex(budgets)
        ax.bar(x+(j-1)*w,z.AQMY_mean_per_s,w,label=policy.replace("-"," "),
               yerr=[z.AQMY_mean_per_s-z.AQMY_ci95_low_per_s,z.AQMY_ci95_high_per_s-z.AQMY_mean_per_s],capsize=2)
    ax.set_xticks(x,[f"{int(v*100)}%" for v in budgets]); ax.set_xlabel("Usable-capacity budget")
    ax.set_title(f"Memory fidelity threshold {thr:.2f}"); ax.grid(axis="y",alpha=.25)
axs[0].set_ylabel("AQMY (qualified deliveries/s)")
h,l=axs[-1].get_legend_handles_labels(); fig.legend(h,l,loc="upper center",ncol=3,bbox_to_anchor=(.5,1.03))
fig.suptitle("P6 — Allocation-policy validation with 95% batch-based intervals",y=1.1)
fig.tight_layout(); fig.savefig(OUT/"p6_allocation_policy_comparison.png",dpi=220,bbox_inches="tight"); plt.close(fig)

# Conceptual topology schematic, not a simulator screenshot.
fig,ax=plt.subplots(figsize=(11,3.7)); ax.set_xlim(0,11); ax.set_ylim(0,4); ax.axis("off")
xs=[1.1,3.3,5.5,7.7,9.9]; labs=["Alice / source","Repeater R1","Repeater R2","Repeater R3","Bob / sink"]
for x,l in zip(xs,labs):
    ax.add_patch(plt.Rectangle((x-.72,1.65),1.44,1,fill=False,lw=1.5)); ax.text(x,2.15,l,ha="center",va="center",fontsize=9)
for a,b in zip(xs[:-1],xs[1:]):
    ax.annotate("",xy=(b-.76,2.15),xytext=(a+.76,2.15),arrowprops=dict(arrowstyle="<->",lw=1.4))
    ax.text((a+b)/2,2.45,"elementary link",ha="center",fontsize=7)
for x in xs[1:4]:
    ax.add_patch(plt.Rectangle((x-.55,.45),1.1,.55,fill=False,lw=1.1))
    ax.text(x,.725,"finite memory\nmode pool",ha="center",va="center",fontsize=7)
    ax.annotate("",xy=(x,1.6),xytext=(x,1.02),arrowprops=dict(arrowstyle="->"))
ax.text(5.5,3.35,"Concurrent requests → admission → generation/storage → swapping → application qualification",ha="center",fontsize=9)
ax.text(5.5,.12,"Conceptual model diagram; not a hardware layout or SeQUeNCe screenshot.",ha="center",fontsize=8,style="italic")
fig.tight_layout(); fig.savefig(OUT/"system_architecture_conceptual.png",dpi=220,bbox_inches="tight"); plt.close(fig)
print("Figures saved in",OUT)
