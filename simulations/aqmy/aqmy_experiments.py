#!/usr/bin/env python3
"""AQMY sensitivity experiments for a simplified repeater-chain model.

AQMY is a study-proposed application-qualified throughput estimator. This
script is not SeQUeNCe, not hardware-calibrated, and not a full all-photonic model.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
from typing import Sequence
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def expected_max_geometric(q:Sequence[float],tol:float=1e-12,max_k:int=10_000_000)->float:
    q=np.asarray(q,float)
    if q.ndim!=1 or q.size==0 or np.any((q<=0)|(q>1)): raise ValueError("q must be in (0,1].")
    total=0.0
    for k in range(max_k):
        tail=1-float(np.prod(1-np.power(1-q,k))); total+=tail
        if k>0 and tail<tol: return total
    raise RuntimeError("Expected maximum failed to converge.")

def decoherence_budget(f0:Sequence[float],f_min:float,swap_visibility:float=1.0)->float:
    f0=np.asarray(f0,float)
    if np.any((f0<=.25)|(f0>1)) or not .25<f_min<=1: raise ValueError("Invalid fidelities.")
    if not 0<=swap_visibility<=1: raise ValueError("swap_visibility must lie in [0,1].")
    v0=(4*f0-1)/3; vmin=(4*f_min-1)/3; n=len(f0)
    ratio=swap_visibility**max(n-1,0)*float(np.prod(v0))/vmin
    return math.log(ratio) if ratio>0 else float("-inf")

def estimate_aqmy(*,p_links:Sequence[float],n_trials:int,rng:np.random.Generator,
    attempt_time_s:float=1e-3,memory_coherence_s:float=50e-3,initial_fidelity:float=.99,
    minimum_fidelity:float=.90,write_efficiency:float=.95,read_efficiency:float=.95,
    swap_success_probability:float=.98,swap_visibility:float=.995,swap_time_s:float=.2e-3,
    classical_delay_per_swap_s:float=.1e-3,deadline_s:float=100e-3,batch_count:int=20)->dict:
    p=np.asarray(p_links,float); n=len(p)
    if n<1 or np.any((p<=0)|(p>1)): raise ValueError("p_links must be in (0,1].")
    if not 0<write_efficiency<=1 or not 0<read_efficiency<=1: raise ValueError("Efficiencies must be in (0,1].")
    if not .25<minimum_fidelity<=initial_fidelity<=1: raise ValueError("Require .25 < Fmin <= F0 <= 1.")
    if min(attempt_time_s,memory_coherence_s,deadline_s)<=0: raise ValueError("Times must be positive.")
    if not 0<=swap_success_probability<=1 or not 0<=swap_visibility<=1: raise ValueError("Invalid swap parameter.")
    q=p*write_efficiency; rounds=rng.geometric(q,size=(n_trials,n)); complete=rounds.max(axis=1)
    ages=(complete[:,None]-rounds)*attempt_time_s
    f=.25+(initial_fidelity-.25)*np.exp(-ages/memory_coherence_s)
    v=(4*f-1)/3; vend=np.prod(v,axis=1)*swap_visibility**max(n-1,0); fend=(1+3*vend)/4
    read_ok=(rng.random((n_trials,n))<read_efficiency).all(axis=1)
    swap_ok=rng.random(n_trials)<swap_success_probability**max(n-1,0)
    latency=complete*attempt_time_s+max(n-1,0)*(swap_time_s+classical_delay_per_swap_s)
    f_ok=fend>=minimum_fidelity; d_ok=latency<=deadline_s; delivered=read_ok&swap_ok&f_ok&d_ok
    total=float(latency.sum()); success=int(delivered.sum()); aqmy=success/total if total else 0.
    batch_n=n_trials//batch_count; rates=[]
    for b in range(batch_count):
        lo=b*batch_n; hi=(b+1)*batch_n
        if hi>lo:
            t=float(latency[lo:hi].sum()); rates.append(int(delivered[lo:hi].sum())/t if t else 0.)
    se=float(np.std(rates,ddof=1)/math.sqrt(len(rates))) if len(rates)>1 else float("nan")
    ci=(max(0,aqmy-1.96*se),aqmy+1.96*se)
    bdec=decoherence_budget([initial_fidelity]*n,minimum_fidelity,swap_visibility)
    return {"n_links":n,"p_links":";".join(f"{x:.4g}" for x in p),"p_effective_stored":";".join(f"{x:.4g}" for x in q),
      "trials":n_trials,"coherence_ms":memory_coherence_s*1000,"attempt_ms":attempt_time_s*1000,
      "F0":initial_fidelity,"Fmin":minimum_fidelity,"eta_write":write_efficiency,"eta_read":read_efficiency,
      "p_swap":swap_success_probability,"swap_visibility":swap_visibility,"deadline_ms":deadline_s*1000,
      "mean_rounds_analytic":expected_max_geometric(q),"mean_rounds_simulated":float(complete.mean()),
      "mean_latency_ms":float(latency.mean()*1000),"p95_latency_ms":float(np.quantile(latency,.95)*1000),
      "mean_end_to_end_fidelity":float(fend.mean()),"fidelity_qualified_fraction":float(f_ok.mean()),
      "delivery_probability":success/n_trials,"AQMY_per_s":aqmy,"AQMY_ci95_low":ci[0],"AQMY_ci95_high":ci[1],
      "mean_storage_age_ms":float(ages.mean()*1000),"decoherence_budget":bdec}

def run_all(trials:int,seed:int,out:Path,figdir:Path)->pd.DataFrame:
    out.mkdir(parents=True,exist_ok=True); figdir.mkdir(parents=True,exist_ok=True)
    rows=[]; case=0
    base=dict(attempt_time_s=1e-3,initial_fidelity=.99,minimum_fidelity=.90,write_efficiency=.95,
      read_efficiency=.95,swap_success_probability=.98,swap_visibility=.995,swap_time_s=.2e-3,
      classical_delay_per_swap_s=.1e-3,deadline_s=.1)
    def run(name,p_links,**kw):
        nonlocal case
        case+=1; cfg={**base,**kw}
        r=estimate_aqmy(p_links=p_links,n_trials=trials,rng=np.random.default_rng(seed+case),**cfg)
        r["experiment"]=name; rows.append(r); return r
    for n in (2,3,4,6):
        for tm in (2,5,10,20,50,100,500): run("E1_coherence",[.2]*n,memory_coherence_s=tm/1000)
    for p in (.05,.1,.2,.4,.6): run("E2_link_probability",[p]*3,memory_coherence_s=.05)
    for fmin in (.8,.85,.9,.95): run("E3_fidelity_requirement",[.2]*3,memory_coherence_s=.05,minimum_fidelity=fmin)
    for eta in (.6,.7,.8,.9,.95,.99): run("E4_memory_efficiency",[.2]*3,memory_coherence_s=.05,write_efficiency=eta,read_efficiency=eta)
    for d in (5,10,20,50,100,200): run("E5_deadline",[.2]*3,memory_coherence_s=.05,deadline_s=d/1000)
    for n in (2,3,4,5,6,8): run("E6_chain_length",[.2]*n,memory_coherence_s=.05)
    df=pd.DataFrame(rows); df.to_csv(out/"aqmy_scenario_results.csv",index=False)
    df.to_json(out/"aqmy_scenario_results.json",orient="records",indent=2)
    val_rng=np.random.default_rng(seed+99999); vals=val_rng.geometric([.19,.19,.19],size=(trials,3)).max(axis=1)
    analytic=expected_max_geometric([.19]*3); se=float(vals.std(ddof=1)/math.sqrt(trials))
    validation={"trials":trials,"seed":seed,"baseline_links":3,"effective_stored_link_probability":[.19]*3,
      "analytic_mean_max_rounds":analytic,"simulated_mean_max_rounds":float(vals.mean()),
      "simulated_standard_error":se,"difference_in_standard_errors":abs(float(vals.mean())-analytic)/se,
      "model_scope":"simplified Monte Carlo; not SeQUeNCe; not hardware calibrated; not a complete all-photonic model"}
    (out/"validation.json").write_text(json.dumps(validation,indent=2))
    (out/"model_assumptions.txt").write_text("AQMY model assumptions\n1. Independent geometric link generation.\n2. Write failure is folded into the effective stored-link probability.\n3. Exponential depolarising memory fidelity decay toward 1/4.\n4. Werner visibility composition and scalar per-swap visibility retention.\n5. Independent retrieval and swap success.\n6. One request at a time; AQMY is qualified deliveries divided by total request-cycle time.\n7. A request qualifies only when readout, swaps, fidelity and deadline all pass.\n8. No crosstalk, queues, purification, correlated noise or full optical protocol.\n9. Defaults are illustrative, not hardware measurements.\n")
    make_figures(df,figdir)
    return df

def make_figures(df:pd.DataFrame,figdir:Path):
    figdir.mkdir(parents=True,exist_ok=True)
    d=df[df.experiment=="E1_coherence"]
    fig,ax=plt.subplots()
    for n,g in d.groupby("n_links"):
        g=g.sort_values("coherence_ms"); ax.plot(g.coherence_ms,g.AQMY_per_s,marker="o",label=f"{n} links")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Coherence time (ms)"); ax.set_ylabel("AQMY (qualified deliveries/s)")
    ax.legend(); ax.grid(True,alpha=.3); fig.tight_layout(); fig.savefig(figdir/"aqmy_vs_coherence.png",dpi=180); plt.close(fig)
    for exp,xcol,xlabel,name in [
      ("E2_link_probability","p_links","Per-attempt link probability","aqmy_vs_link_probability.png"),
      ("E3_fidelity_requirement","Fmin","Minimum fidelity","aqmy_vs_fidelity.png"),
      ("E4_memory_efficiency","eta_write","Write/read efficiency","aqmy_vs_efficiency.png"),
      ("E5_deadline","deadline_ms","Deadline (ms)","aqmy_vs_deadline.png"),
      ("E6_chain_length","n_links","Elementary links","aqmy_vs_chain_length.png")]:
        d=df[df.experiment==exp].copy()
        if exp=="E2_link_probability": d[xcol]=d.p_links.map(lambda x:float(x.split(";")[0]))
        else: d[xcol]=d[xcol].astype(float)
        d=d.sort_values(xcol)
        fig,ax=plt.subplots(); ax.plot(d[xcol],d.AQMY_per_s,marker="o")
        ax.set_xlabel(xlabel); ax.set_ylabel("AQMY (qualified deliveries/s)")
        ax.grid(True,alpha=.3); fig.tight_layout(); fig.savefig(figdir/name,dpi=180); plt.close(fig)
    # Decoherence budget heatmap.
    nvals=(2,3,4,6,8); fvals=(.8,.85,.9,.95); arr=np.full((len(fvals),len(nvals)),np.nan)
    for iy,fmin in enumerate(fvals):
        for ix,n in enumerate(nvals):
            b=decoherence_budget([.99]*n,fmin,.995)
            if b>=0: arr[iy,ix]=50*b/n
    fig,ax=plt.subplots(); im=ax.imshow(arr,aspect="auto",origin="lower")
    ax.set_xticks(range(len(nvals)),nvals); ax.set_yticks(range(len(fvals)),[f"{x:.2f}" for x in fvals])
    ax.set_xlabel("Elementary links"); ax.set_ylabel("Minimum end-to-end fidelity")
    ax.set_title("Equal per-link age allowance (coherence time = 50 ms)")
    fig.colorbar(im,ax=ax,label="Allowable age per link (ms)")
    fig.tight_layout(); fig.savefig(figdir/"decoherence_budget_heatmap.png",dpi=180); plt.close(fig)

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("--trials",type=int,default=100000)
    ap.add_argument("--seed",type=int,default=20261101); ap.add_argument("--out",type=Path,default=Path("results/aqmy"))
    ap.add_argument("--figures",type=Path,default=Path("figures/aqmy")); a=ap.parse_args()
    if a.trials<1000: raise SystemExit("Use at least 1000 trials.")
    df=run_all(a.trials,a.seed,a.out,a.figures)
    print(df.groupby("experiment").AQMY_per_s.agg(["count","min","max","mean"]))
    print(f"Wrote {len(df)} scenarios to {a.out} and figures to {a.figures}.")
if __name__=="__main__": main()
