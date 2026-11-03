#!/usr/bin/env python3
"""Simplified Monte Carlo repeater-chain model (not SeQUeNCe or hardware calibrated)."""
from __future__ import annotations
import argparse, json, math
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

@dataclass(frozen=True)
class ModelConfig:
    p_links: tuple[float, ...]
    attempt_time_s: float = 1e-3
    memory_coherence_s: float = 50e-3
    initial_fidelity: float = 0.99
    minimum_fidelity: float = 0.90
    write_efficiency: float = 0.95
    read_efficiency: float = 0.95
    swap_success_probability: float = 0.98
    swap_visibility: float = 0.995
    swap_time_s: float = 0.2e-3
    seed: int = 20261030
    def validate(self):
        if not self.p_links or any(not 0 < p <= 1 for p in self.p_links):
            raise ValueError("p_links must be a non-empty sequence in (0,1].")
        for name in ("write_efficiency","read_efficiency","swap_success_probability","swap_visibility"):
            if not 0 <= getattr(self,name) <= 1: raise ValueError(f"{name} must be in [0,1].")
        if not .25 < self.minimum_fidelity <= self.initial_fidelity <= 1:
            raise ValueError("Require 0.25 < Fmin <= F0 <= 1.")
        if self.attempt_time_s <= 0 or self.memory_coherence_s <= 0 or self.swap_time_s < 0:
            raise ValueError("Invalid time parameter.")

def end_to_end_werner_fidelity(link_fidelities: np.ndarray, swap_visibility: float) -> np.ndarray:
    vis=(4.0*np.asarray(link_fidelities)-1.0)/3.0
    n=link_fidelities.shape[1]
    return (1.0+3.0*np.prod(vis,axis=1)*swap_visibility**max(n-1,0))/4.0

def expected_max_geometric(probabilities: Sequence[float], tol: float=1e-12, max_k: int=10_000_000) -> float:
    q=np.asarray(probabilities,dtype=float)
    if q.ndim!=1 or q.size==0 or np.any((q<=0)|(q>1)): raise ValueError("Probabilities must be in (0,1].")
    total=0.0
    for k in range(max_k):
        tail=1.0-float(np.prod(1.0-np.power(1.0-q,k)))
        total+=tail
        if k>0 and tail<tol: return total
    raise RuntimeError("Expected maximum did not converge.")

def wilson_interval(successes:int,n:int,z:float=1.959963984540054):
    if n<=0: return (float("nan"),float("nan"))
    p=successes/n; den=1+z*z/n
    centre=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return max(0,centre-half),min(1,centre+half)

def simulate_memory_assisted(config:ModelConfig,trials:int,rng:np.random.Generator,keep_samples:bool=False):
    config.validate(); p=np.asarray(config.p_links); n=len(p)
    rounds=rng.geometric(p*config.write_efficiency,size=(trials,n))
    complete=rounds.max(axis=1); ages=(complete[:,None]-rounds)*config.attempt_time_s
    f=0.25+(config.initial_fidelity-.25)*np.exp(-ages/config.memory_coherence_s)
    fend=end_to_end_werner_fidelity(f,config.swap_visibility)
    read=rng.random(trials)<config.read_efficiency**n
    swaps=rng.random(trials)<config.swap_success_probability**max(n-1,0)
    qualified=fend>=config.minimum_fidelity
    delivered=read&swaps&qualified
    latency=complete*config.attempt_time_s+max(n-1,0)*config.swap_time_s
    total=float(latency.sum()); success=int(delivered.sum()); ci=wilson_interval(success,trials)
    result={"architecture":"memory_assisted_async","n_links":n,"p_links":";".join(map(str,p)),
      "mean_generation_rounds":float(complete.mean()),"analytic_mean_generation_rounds":expected_max_geometric(p*config.write_efficiency),
      "mean_waiting_age_ms":float(ages.mean()*1000),"mean_end_to_end_fidelity":float(fend.mean()),
      "median_end_to_end_fidelity":float(np.median(fend)),"p10_end_to_end_fidelity":float(np.quantile(fend,.1)),
      "delivery_probability":success/trials,"delivery_probability_ci95_low":ci[0],"delivery_probability_ci95_high":ci[1],
      "mean_latency_ms":float(latency.mean()*1000),"p95_latency_ms":float(np.quantile(latency,.95)*1000),
      "qualified_delivery_rate_per_s":success/total if total else 0.0,"trials":trials,
      "memory_coherence_ms":config.memory_coherence_s*1000,"initial_fidelity":config.initial_fidelity,
      "minimum_fidelity":config.minimum_fidelity,"write_efficiency":config.write_efficiency,
      "read_efficiency":config.read_efficiency,"swap_success_probability":config.swap_success_probability,
      "swap_visibility":config.swap_visibility}
    samples=None
    if keep_samples:
        samples=pd.DataFrame({"completion_round":complete,"latency_ms":latency*1000,"end_to_end_fidelity":fend,
          "mean_link_age_ms":ages.mean(axis=1)*1000,"retrieval_success":read,"swapping_success":swaps,
          "fidelity_qualified":qualified,"delivered":delivered})
    return result,samples

def simulate_synchronized_no_buffer(config:ModelConfig,trials:int,rng:np.random.Generator,keep_samples:bool=False):
    """Synchronized no-buffer reference; it is not a complete all-photonic repeater."""
    config.validate(); p=np.asarray(config.p_links); n=len(p); pall=float(np.prod(p))
    rounds=rng.geometric(pall,size=trials)
    links=np.full((trials,n),config.initial_fidelity)
    fend=end_to_end_werner_fidelity(links,config.swap_visibility)
    swaps=rng.random(trials)<config.swap_success_probability**max(n-1,0)
    qualified=fend>=config.minimum_fidelity; delivered=swaps&qualified
    latency=rounds*config.attempt_time_s+max(n-1,0)*config.swap_time_s
    total=float(latency.sum()); success=int(delivered.sum()); ci=wilson_interval(success,trials)
    result={"architecture":"synchronized_no_buffer_baseline","n_links":n,"p_links":";".join(map(str,p)),
      "mean_generation_rounds":float(rounds.mean()),"analytic_mean_generation_rounds":1/pall,
      "mean_waiting_age_ms":0.0,"mean_end_to_end_fidelity":float(fend.mean()),
      "median_end_to_end_fidelity":float(np.median(fend)),"p10_end_to_end_fidelity":float(np.quantile(fend,.1)),
      "delivery_probability":success/trials,"delivery_probability_ci95_low":ci[0],"delivery_probability_ci95_high":ci[1],
      "mean_latency_ms":float(latency.mean()*1000),"p95_latency_ms":float(np.quantile(latency,.95)*1000),
      "qualified_delivery_rate_per_s":success/total if total else 0.0,"trials":trials}
    samples=None
    if keep_samples:
        samples=pd.DataFrame({"completion_round":rounds,"latency_ms":latency*1000,"end_to_end_fidelity":fend,
          "mean_link_age_ms":np.zeros(trials),"retrieval_success":np.ones(trials,dtype=bool),
          "swapping_success":swaps,"fidelity_qualified":qualified,"delivered":delivered})
    return result,samples

def build_experiments(trials:int,seed:int)->pd.DataFrame:
    rows=[]; base=dict(attempt_time_s=1e-3,initial_fidelity=.99,minimum_fidelity=.90,
      write_efficiency=.95,read_efficiency=.95,swap_success_probability=.98,swap_visibility=.995,swap_time_s=.2e-3)
    idx=0
    def add(cfg,kind,label):
        nonlocal idx
        idx+=1; rng=np.random.default_rng(seed+idx)
        fn=simulate_memory_assisted if kind=="memory" else simulate_synchronized_no_buffer
        out,_=fn(cfg,trials,rng); out.update(experiment=label,sweep_value=cfg.memory_coherence_s*1000); rows.append(out)
    for n in (2,3,4,6):
        for tm in (2,5,10,20,50,100,500):
            cfg=ModelConfig(p_links=(.2,)*n,memory_coherence_s=tm/1000,**base)
            add(cfg,"memory","E1_coherence")
        cfg=ModelConfig(p_links=(.2,)*n,**base); add(cfg,"baseline","E1_coherence")
    for p in (.05,.1,.2,.4,.6):
        cfg=ModelConfig(p_links=(p,)*3,**base); add(cfg,"memory","E2_link_probability"); add(cfg,"baseline","E2_link_probability")
    for profile in ((.2,.2,.2),(.1,.2,.3),(.05,.2,.35),(.05,.05,.5)):
        cfg=ModelConfig(p_links=profile,**base); add(cfg,"memory","E3_link_heterogeneity"); add(cfg,"baseline","E3_link_heterogeneity")
    for eta in (.6,.7,.8,.9,.95,.99):
        cfg=ModelConfig(p_links=(.2,)*4,write_efficiency=eta,read_efficiency=eta,**{k:v for k,v in base.items() if k not in ("write_efficiency","read_efficiency")})
        add(cfg,"memory","E4_memory_efficiency")
    return pd.DataFrame(rows)

def make_figures(df:pd.DataFrame,out:Path):
    out.mkdir(parents=True,exist_ok=True)
    d=df[df.experiment=="E1_coherence"]
    m=d[d.architecture=="memory_assisted_async"]
    fig,ax=plt.subplots()
    for n,g in m.groupby("n_links"):
        g=g.sort_values("sweep_value"); ax.plot(g.sweep_value,g.qualified_delivery_rate_per_s,marker="o",label=f"{n} links")
    ax.set_xscale("log"); ax.set_xlabel("Memory coherence time (ms)"); ax.set_ylabel("Qualified deliveries/s")
    ax.legend(); ax.grid(True,alpha=.25); fig.tight_layout(); fig.savefig(out/"coherence_rate.png",dpi=180); plt.close(fig)
    d=df[df.experiment=="E2_link_probability"]
    fig,ax=plt.subplots()
    for arch,g in d.groupby("architecture"):
        g=g.sort_values("p_links"); ax.plot([float(x.split(";")[0]) for x in g.p_links],g.mean_latency_ms,marker="o",label=arch)
    ax.set_xlabel("Link-generation probability"); ax.set_ylabel("Mean latency (ms)"); ax.legend(); ax.grid(True,alpha=.25)
    fig.tight_layout(); fig.savefig(out/"link_reliability_latency.png",dpi=180); plt.close(fig)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials",type=int,default=50000); ap.add_argument("--seed",type=int,default=20261030)
    ap.add_argument("--out",type=Path,default=Path("results/baseline")); ap.add_argument("--figures",type=Path,default=Path("figures/baseline"))
    ap.add_argument("--keep-samples",action="store_true"); a=ap.parse_args()
    if a.trials<1000: raise SystemExit("Use at least 1000 trials.")
    a.out.mkdir(parents=True,exist_ok=True); df=build_experiments(a.trials,a.seed)
    df.to_csv(a.out/"scenario_summary.csv",index=False)
    q=[.19]*3; x=np.random.default_rng(a.seed+999).geometric(q,size=(a.trials,3)).max(axis=1)
    analytic=expected_max_geometric(q); se=float(x.std(ddof=1)/math.sqrt(a.trials))
    val={"trials":a.trials,"observed_mean_rounds":float(x.mean()),"analytic_mean_rounds":analytic,"standard_error":se,
         "difference_in_standard_errors":abs(float(x.mean())-analytic)/se}
    (a.out/"validation.json").write_text(json.dumps(val,indent=2)); make_figures(df,a.figures)
    if a.keep_samples:
        cfg=ModelConfig(p_links=(.2,.2,.2)); _,s=simulate_memory_assisted(cfg,min(a.trials,100000),np.random.default_rng(a.seed),True)
        s.to_csv(a.out/"sample_trials.csv",index=False)
    print(df.groupby("experiment")["qualified_delivery_rate_per_s"].agg(["count","min","max"]))
    print("Validation:",json.dumps(val,indent=2))
if __name__=="__main__": main()
