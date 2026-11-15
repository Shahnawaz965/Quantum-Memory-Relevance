#!/usr/bin/env python3
"""Study-designed P1-P5 extensions for the quantum-memory relevance model.

These implementations are explicit, configurable Monte Carlo abstractions.
They are not SeQUeNCe, Qiskit network simulations, or hardware-calibrated models.
The P3 Markov defaults are illustrative because the manuscript text does not
fully specify the transition matrix and state-conditioned link probabilities.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

F0 = 0.99
FMIN = 0.90
TM_S = 0.050
ATTEMPT_S = 0.001
ETA_READ = 0.95
P_SWAP = 0.98
NU_SWAP = 0.995
SWAP_CLASSICAL_S = 0.0003
DEADLINE_S = 0.100
Q_BASE = 0.19

def expected_max_geometric(q):
    q=np.asarray(q,dtype=float)
    if q.ndim != 1 or len(q)==0 or np.any((q<=0)|(q>1)):
        raise ValueError("q must be a non-empty vector in (0,1].")
    total=0.0
    for k in range(1,10_000_001):
        tail=1.0-float(np.prod(1.0-np.power(1.0-q,k-1)))
        total += tail
        if k>1 and tail < 1e-13:
            return total
    raise RuntimeError("geometric maximum expectation did not converge")

def fidelity_from_ages(ages_s, tm_s=TM_S, f0=F0):
    f=0.25+(f0-0.25)*np.exp(-np.asarray(ages_s)/tm_s)
    vis=(4*f-1)/3
    vend=np.prod(vis,axis=-1)*NU_SWAP**(vis.shape[-1]-1)
    return (1+3*vend)/4

def wilson(success,n,z=1.959963984540054):
    if n<=0: return [float("nan"),float("nan")]
    p=success/n; d=1+z*z/n
    c=(p+z*z/(2*n))/d
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]

def batch_rate_ci(delivered, elapsed, batches=20):
    n=len(delivered); width=n//batches
    vals=[]
    for b in range(batches):
        lo=b*width; hi=(b+1)*width if b<batches-1 else n
        t=float(np.sum(elapsed[lo:hi]))
        vals.append(float(np.sum(delivered[lo:hi]))/t if t>0 else 0.0)
    m=float(np.mean(vals))
    se=float(np.std(vals,ddof=1)/math.sqrt(len(vals))) if len(vals)>1 else 0.0
    return m,max(0.0,m-1.96*se),m+1.96*se

def evaluate_cycles(q, rounds, elapsed_rounds=None, tm_s=TM_S, deadline_s=DEADLINE_S,
                    read_eff=ETA_READ, seed_note=None):
    """Evaluate a completed cohort. rounds has shape (trials, links)."""
    q=np.asarray(q,float); rounds=np.asarray(rounds)
    n=rounds.shape[1]
    maxr=rounds.max(axis=1)
    ages=(maxr[:,None]-rounds)*ATTEMPT_S
    f=fidelity_from_ages(ages,tm_s)
    read_ok=(np.random.default_rng(seed_note).random((len(rounds),n))<read_eff).all(axis=1) if seed_note is not None else np.ones(len(rounds),bool)
    swap_ok=np.random.default_rng(seed_note+1).random(len(rounds)) < P_SWAP**(n-1) if seed_note is not None else np.ones(len(rounds),bool)
    latency=maxr*ATTEMPT_S+(n-1)*SWAP_CLASSICAL_S
    elapsed=latency if elapsed_rounds is None else np.asarray(elapsed_rounds)*ATTEMPT_S+(n-1)*SWAP_CLASSICAL_S
    # The application deadline applies to the complete request cycle, including
    # time spent discarding and regenerating cohorts under P2.
    delivered=read_ok&swap_ok&(f>=FMIN)&(elapsed<=deadline_s)
    total=float(elapsed.sum())
    rate=float(delivered.sum())/total if total else 0.0
    ci=batch_rate_ci(delivered,elapsed)
    return {"qualified_deliveries":int(delivered.sum()),"trials":len(rounds),
            "AQMY_per_s":rate,"AQMY_batch_mean":ci[0],"AQMY_ci95_low":ci[1],"AQMY_ci95_high":ci[2],
            "mean_rounds":float(maxr.mean()),"mean_elapsed_generation_rounds":float((elapsed-(n-1)*SWAP_CLASSICAL_S).mean()/ATTEMPT_S),"mean_storage_age_ms":float(ages.mean()*1000),
            "mean_fidelity":float(f.mean()),"qualified_fraction":float(delivered.mean())}

def p1_link_heterogeneity(trials,seed):
    rows=[]
    profiles={"balanced":[.19,.19,.19],"moderate_imbalance":[.10,.19,.28],
              "severe_imbalance":[.04,.19,.34]}
    for j,(name,q) in enumerate(profiles.items()):
        rng=np.random.default_rng(seed+j)
        rounds=rng.geometric(q,size=(trials,3))
        r=evaluate_cycles(q,rounds,seed_note=seed+100+j)
        rows.append({"pattern":"P1_fixed_mean_heterogeneity","case":name,"q":q,
                     "arithmetic_mean_q":float(np.mean(q)),**r})
    return rows

def p2_batch_age_gate(trials,seed,cutoffs=(1,2,5,10,25,None)):
    rows=[]
    for j,C in enumerate(cutoffs):
        rng=np.random.default_rng(seed+j)
        rounds=np.zeros((trials,3),dtype=np.int32)
        elapsed_rounds=np.zeros(trials,dtype=float)
        pending=np.ones(trials,dtype=bool)
        # Each request independently regenerates complete cohorts until its
        # completion-round range passes the gate. Discarded cohort durations
        # are charged to that request's renewal-cycle elapsed time.
        while pending.any():
            idx=np.flatnonzero(pending)
            cohort=rng.geometric(Q_BASE,size=(len(idx),3))
            maxr=cohort.max(axis=1); span=maxr-cohort.min(axis=1)
            elapsed_rounds[idx] += maxr
            ok=np.ones(len(idx),dtype=bool) if C is None else span<=C
            accepted_idx=idx[ok]
            rounds[accepted_idx]=cohort[ok]
            pending[accepted_idx]=False
        r=evaluate_cycles([Q_BASE]*3,rounds,elapsed_rounds=elapsed_rounds,
                          seed_note=seed+500+j)
        rows.append({"pattern":"P2_batch_reset_age_gate","cutoff_rounds":"none" if C is None else C,**r})
    return rows

def p3_markov_modulation(trials,seed,q_good=.35,q_bad=.03,p_good_to_bad=.10,p_bad_to_good=.10):
    """Two-state per-link Markov-modulated Bernoulli success process.
    State 0=good, 1=bad. State transition occurs before each attempt.
    Parameters default to an illustrative stationary-mean-q=.19 example.
    """
    if not (0<q_bad<q_good<=1 and 0<p_good_to_bad<1 and 0<p_bad_to_good<1):
        raise ValueError("invalid Markov parameters")
    pi_bad=p_good_to_bad/(p_good_to_bad+p_bad_to_good)
    q_stationary=(1-pi_bad)*q_good+pi_bad*q_bad
    if abs(q_stationary-Q_BASE)>1e-8:
        raise ValueError(f"stationary mean q={q_stationary:.6f}, expected {Q_BASE}")
    rng=np.random.default_rng(seed)
    nlinks=3
    # Simulate independent two-state channel chains for each request and link.
    state=(rng.random((trials,nlinks))<pi_bad).astype(np.int8)
    remaining=np.ones((trials,nlinks),dtype=bool)
    rounds=np.zeros((trials,nlinks),dtype=np.int32)
    t=0
    while remaining.any():
        t+=1
        u=rng.random((trials,nlinks))
        to_bad=(state==0)&(u<p_good_to_bad)
        to_good=(state==1)&(u<p_bad_to_good)
        state[to_bad]=1; state[to_good]=0
        q=np.where(state==0,q_good,q_bad)
        success=(rng.random((trials,nlinks))<q)&remaining
        rounds[success]=t
        remaining[success]=False
        if t>10_000_000: raise RuntimeError("Markov generation did not terminate")
    r=evaluate_cycles([Q_BASE]*3,rounds,seed_note=seed+1)
    # IID comparator with the same stationary mean success probability.
    iid_rng=np.random.default_rng(seed+2)
    iid_rounds=iid_rng.geometric([Q_BASE]*3,size=(trials,3))
    iid=evaluate_cycles([Q_BASE]*3,iid_rounds,seed_note=seed+3)
    return [
      {"pattern":"P3_temporal_correlation","case":"IID_reference","stationary_mean_q":Q_BASE,**iid},
      {"pattern":"P3_temporal_correlation","case":"Markov_modulated","q_good":q_good,"q_bad":q_bad,
       "p_good_to_bad":p_good_to_bad,"p_bad_to_good":p_bad_to_good,
       "stationary_mean_q":q_stationary,"stationary_bad_fraction":pi_bad,**r}
    ]

def p4_age_weighted_coherence(trials,seed,total_tm_ms=150.0):
    rng=np.random.default_rng(seed)
    rounds=rng.geometric([Q_BASE]*3,size=(trials,3))
    maxr=rounds.max(axis=1)
    ages=(maxr[:,None]-rounds)*ATTEMPT_S
    mean_age=np.mean(ages,axis=0)
    # Minimise sum_i E[a_i]/T_i subject to sum_i T_i=T_total.
    weights=np.sqrt(np.maximum(mean_age,1e-15))
    alloc_ms=total_tm_ms*weights/weights.sum()
    f_equal=fidelity_from_ages(ages,np.full(3,total_tm_ms/3/1000))
    # Per-link allocated coherence times are applied separately.
    f_alloc_link=.25+(.99-.25)*np.exp(-ages/(alloc_ms[None,:]/1000))
    v=(4*f_alloc_link-1)/3
    f_alloc=(1+3*np.prod(v,axis=1)*NU_SWAP**2)/4
    latency=maxr*ATTEMPT_S+(3-1)*SWAP_CLASSICAL_S
    rng2=np.random.default_rng(seed+1)
    marks=(rng2.random((trials,3))<ETA_READ).all(axis=1)&(rng2.random(trials)<P_SWAP**2)&(latency<=DEADLINE_S)
    rows=[]
    for name,f in (("equal_50ms_each",f_equal),("age_weighted_effective_allocation",f_alloc)):
        delivered=marks&(f>=FMIN)
        rate=float(delivered.sum()/latency.sum())
        ci=batch_rate_ci(delivered,latency)
        rows.append({"pattern":"P4_effective_coherence_allocation","case":name,
          "mean_link_age_ms":(mean_age*1000).tolist(),"coherence_allocations_ms":([50.,50.,50.] if name=="equal_50ms_each" else alloc_ms.tolist()),
          "total_coherence_budget_ms":total_tm_ms,"mean_fidelity":float(f.mean()),
          "qualified_fraction":float(delivered.mean()),"AQMY_per_s":rate,
          "AQMY_batch_mean":ci[0],"AQMY_ci95_low":ci[1],"AQMY_ci95_high":ci[2],
          "trials":trials})
    return rows

def erlang_b(capacity,offered_load):
    b=1.0
    for c in range(1,capacity+1):
        b=offered_load*b/(c+offered_load*b)
    return b

def p5_finite_slots(arrivals_per_rep=20000,replications=12,seed=20261105,
                    capacities=(1,2,4,8),arrival_rates=(25,100,250)):
    rows=[]
    # The manuscript's base service model uses q=.19 on each of three links.
    # Service duration is generation completion plus two swap/classical stages.
    q=[Q_BASE]*3
    mean_rounds=expected_max_geometric(q)
    mean_service=mean_rounds*ATTEMPT_S+2*SWAP_CLASSICAL_S
    # Estimate the physical/application qualification mark independently
    # from the same declared request-cycle model; do not hard-code manuscript output.
    rngq=np.random.default_rng(seed+987654)
    qrounds=rngq.geometric(q,size=(200000,3))
    qmax=qrounds.max(axis=1)
    qages=(qmax[:,None]-qrounds)*ATTEMPT_S
    qf=fidelity_from_ages(qages)
    qlat=qmax*ATTEMPT_S+2*SWAP_CLASSICAL_S
    qread=(rngq.random((len(qrounds),3))<ETA_READ).all(axis=1)
    qswap=rngq.random(len(qrounds))<P_SWAP**2
    p_qualified=float(np.mean(qread&qswap&(qf>=FMIN)&(qlat<=DEADLINE_S)))
    for cap in capacities:
        for lam in arrival_rates:
            rep=[]
            for repid in range(replications):
                rng=np.random.default_rng(seed+cap*100000+lam*100+repid)
                t=0.0; active=[]; blocked=0; qualified=0; admitted=0
                for _ in range(arrivals_per_rep):
                    t += rng.exponential(1.0/lam)
                    active=[end for end in active if end>t]
                    if len(active)>=cap:
                        blocked+=1
                        continue
                    # Conditional service duration sampled from the three-link
                    # geometric completion-time distribution.
                    rr=rng.geometric(q)
                    service=int(rr.max())*ATTEMPT_S+2*SWAP_CLASSICAL_S
                    active.append(t+service); admitted+=1
                    # Qualification mark is sampled from the independently estimated
                    # physical/application pass probability for this model.
                    qualified += int(rng.random()<p_qualified)
                end_time=max(active+[t])
                rep.append({"blocking":blocked/arrivals_per_rep,
                            "qualified_rate":qualified/end_time,
                            "admitted":admitted,"elapsed_s":end_time})
            bsim=float(np.mean([x["blocking"] for x in rep]))
            qrate=float(np.mean([x["qualified_rate"] for x in rep]))
            A=lam*mean_service
            rows.append({"pattern":"P5_finite_slot_admission","capacity_slots_per_link":cap,
              "arrival_rate_per_s":lam,"arrivals_per_replication":arrivals_per_rep,
              "replications":replications,"total_arrivals":arrivals_per_rep*replications,
              "mean_service_time_ms":mean_service*1000,"offered_load_erlangs":A,
              "simulated_blocking":bsim,"erlang_b_blocking":erlang_b(cap,A),
              "absolute_blocking_error":abs(bsim-erlang_b(cap,A)),
              "qualified_throughput_per_s":qrate,"estimated_qualification_probability":p_qualified})
    return rows


def make_figures(p1p4_df,p5_df,outdir):
    outdir=Path(outdir); outdir.mkdir(parents=True,exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    d=p1p4_df[p1p4_df.pattern=="P1_fixed_mean_heterogeneity"]
    axes[0,0].bar(d.case,d.AQMY_per_s); axes[0,0].set_title("P1: fixed-mean link heterogeneity")
    axes[0,0].set_ylabel("AQMY (qualified deliveries/s)"); axes[0,0].tick_params(axis="x",rotation=20)
    d=p1p4_df[p1p4_df.pattern=="P2_batch_reset_age_gate"].copy()
    labels=["No gate" if x=="none" else str(x) for x in d.cutoff_rounds]
    axes[0,1].plot(labels,d.AQMY_per_s,marker="o"); axes[0,1].set_title("P2: batch-reset age gate")
    axes[0,1].set_xlabel("Age-range cutoff (rounds)"); axes[0,1].set_ylabel("AQMY (1/s)")
    d=p1p4_df[p1p4_df.pattern=="P3_temporal_correlation"]
    axes[1,0].bar(d.case,d.AQMY_per_s); axes[1,0].set_title("P3: IID vs Markov modulation")
    axes[1,0].set_ylabel("AQMY (1/s)"); axes[1,0].tick_params(axis="x",rotation=15)
    d=p1p4_df[p1p4_df.pattern=="P4_effective_coherence_allocation"]
    axes[1,1].bar(["Equal","Age-weighted"],d.AQMY_per_s); axes[1,1].set_title("P4: effective coherence allocation")
    axes[1,1].set_ylabel("AQMY (1/s)")
    for ax in axes.flat: ax.grid(True,axis="y",alpha=.25)
    fig.tight_layout(); fig.savefig(outdir/"p1_p4_patterns.png",dpi=180); plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    for cap,g in p5_df.groupby("capacity_slots_per_link"):
        g=g.sort_values("arrival_rate_per_s")
        axes[0].plot(g.arrival_rate_per_s,g.simulated_blocking,marker="o",label=f"{cap} slots")
        axes[0].plot(g.arrival_rate_per_s,g.erlang_b_blocking,linestyle="--",alpha=.7)
        axes[1].plot(g.arrival_rate_per_s,g.qualified_throughput_per_s,marker="o",label=f"{cap} slots")
    axes[0].set_title("P5: blocking (dashed = Erlang-B)")
    axes[0].set_xlabel("Arrival rate (requests/s)"); axes[0].set_ylabel("Blocking fraction")
    axes[1].set_title("P5: qualified throughput"); axes[1].set_xlabel("Arrival rate (requests/s)")
    axes[1].set_ylabel("Qualified deliveries/s")
    for ax in axes: ax.grid(True,alpha=.25); ax.legend()
    fig.tight_layout(); fig.savefig(outdir/"p5_finite_slots.png",dpi=180); plt.close(fig)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials",type=int,default=200000)
    ap.add_argument("--seed",type=int,default=20261115)
    ap.add_argument("--out",type=Path,default=Path("results/extended_p1_p5"))
    ap.add_argument("--figures",type=Path,default=Path("figures/extended_p1_p5"))
    ap.add_argument("--p3-q-good",type=float,default=.35)
    ap.add_argument("--p3-q-bad",type=float,default=.03)
    ap.add_argument("--p3-good-to-bad",type=float,default=.10)
    ap.add_argument("--p3-bad-to-good",type=float,default=.10)
    ap.add_argument("--p5-arrivals",type=int,default=20000)
    ap.add_argument("--p5-replications",type=int,default=12)
    a=ap.parse_args()
    if a.trials<1000: raise SystemExit("--trials must be >=1000")
    a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    rows += p1_link_heterogeneity(a.trials,a.seed)
    rows += p2_batch_age_gate(a.trials,a.seed+1000)
    rows += p3_markov_modulation(a.trials,a.seed+2000,a.p3_q_good,a.p3_q_bad,
                                  a.p3_good_to_bad,a.p3_bad_to_good)
    rows += p4_age_weighted_coherence(a.trials,a.seed+3000)
    df=pd.DataFrame(rows)
    df.to_json(a.out/"p1_p4_results.json",orient="records",indent=2)
    df.to_csv(a.out/"p1_p4_results.csv",index=False)
    p5=p5_finite_slots(a.p5_arrivals,a.p5_replications,a.seed+4000)
    p5_df=pd.DataFrame(p5)
    p5_df.to_csv(a.out/"p5_finite_slot_results.csv",index=False)
    make_figures(df,p5_df,a.figures)
    summary={"status":"new implementation; not a reproduction claim",
      "trials_per_p1_p4_case":a.trials,"p3_parameters":{"q_good":a.p3_q_good,"q_bad":a.p3_q_bad,
      "p_good_to_bad":a.p3_good_to_bad,"p_bad_to_good":a.p3_bad_to_good},
      "p3_note":"Illustrative stationary-mean-matched Markov parameters; manuscript-specific transition values must be supplied to reproduce manuscript numbers.",
      "p5_arrivals_per_replication":a.p5_arrivals,"p5_replications":a.p5_replications,
      "p5_total_arrivals":a.p5_arrivals*a.p5_replications*12,
      "p5_note":"Path-level loss-system abstraction. Qualification probability is estimated in a separate Monte Carlo pass under the same simplified physical/application model; outputs still require comparison with manuscript parameters and results.",
      "assumptions":{"q_base":Q_BASE,"F0":F0,"Fmin":FMIN,"T_m_ms":TM_S*1000,
        "attempt_time_ms":ATTEMPT_S*1000,"read_efficiency":ETA_READ,"swap_success_probability":P_SWAP,
        "swap_visibility":NU_SWAP,"swap_plus_classical_ms":SWAP_CLASSICAL_S*1000,
        "deadline_ms":DEADLINE_S*1000}}
    (a.out/"run_metadata.json").write_text(json.dumps(summary,indent=2))
    print(df[["pattern","case","AQMY_per_s"]].to_string(index=False))
    print(pd.DataFrame(p5)[["capacity_slots_per_link","arrival_rate_per_s","simulated_blocking",
                            "erlang_b_blocking","qualified_throughput_per_s"]].to_string(index=False))
    print("IMPORTANT: outputs are a new configurable implementation, not evidence that manuscript values were reproduced.")
if __name__=="__main__": main()
