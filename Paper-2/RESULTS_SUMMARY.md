# Paper 2 pilot simulation results — 30 November 2026

This note summarizes the P5 and P6 Monte Carlo runs produced by the accompanying code. These are new model outputs, not reproductions of the earlier archived P5 CSV and not hardware measurements.

## 1. P5 — finite-capacity path admission

**Run scale:** 4 capacities × 3 Poisson arrival rates × 12 independent replications × 20,000 offered arrivals = **2,880,000 offered arrivals**.

**Request-level consistency:** For each admitted request, the same sampled generation rounds determine its storage ages, end-to-end fidelity, read/swap outcomes, latency, service time and qualification. The same request latency determines reservation occupancy. No separately estimated qualification probability is applied.

The theoretical mean service time under the configured three-link model is **9.800211 ms**. Simulated blocking closely follows the M/G/c/c Erlang-B reference under the stated Poisson-arrival and path-reservation assumptions. Across all 12 settings, the maximum absolute difference is **0.001267**, and the mean absolute difference is **0.000236**.

Selected 250 requests/s results:

| Logical path slots | Simulated blocking | Erlang-B blocking | Qualified throughput (1/s) | 95% replication CI (1/s) |
|---:|---:|---:|---:|---:|
| 1 | 0.71003 | 0.71015 | 13.457 | 13.160–13.754 |
| 2 | 0.46481 | 0.46523 | 24.528 | 24.111–24.945 |
| 4 | 0.14558 | 0.14431 | 39.541 | 39.070–40.011 |
| 8 | 0.00280 | 0.00278 | 46.051 | 45.473–46.629 |

**Interpretation:** More path capacity reduces blocking and increases application-qualified throughput. The gain begins to saturate as blocking approaches zero and throughput becomes limited by offered arrivals and the probability that an admitted request passes the physical/application checks.

**Boundary:** P5 still reserves a logical end-to-end path slot on each link for the entire request. It is not a per-link quantum memory-mode scheduler, not a multiplexed repeater implementation, and not a native event-driven quantum network. Erlang-B agreement validates this loss-system abstraction only.

## 2. P6 — crosstalk-constrained usable multimode capacity

**Screening and validation:** 885 feasible integer allocations were screened with 30,000 common-random-number trials per candidate (26,550,000 screening request samples). Three policies were then independently validated for each of 9 capacity/fidelity settings: 27 policy validations × 200,000 trials = **5,400,000 validation request samples**, with 20 batch means per policy.

**Published device-level input:** Wei et al. report approximate usable-mode/TBP fractions of 0.827, 0.628 and 0.399 at memory-mode fidelity thresholds 0.90, 0.95 and 0.99, respectively, for unit intrinsic fidelity and zero timing jitter (Optics Letters, 2026, DOI 10.1364/OL.614273). The code converts these fractions into integer per-link usable-mode ceilings using `floor(TBP × fraction)`.

**Network-level abstraction:** The current P6 experiment uses a nominal TBP of 24 per link, the severe fixed-mean link profile `(0.04, 0.19, 0.34)` from P1, and aggregate mode budgets equal to 25%, 50% and 75% of the three-link usable capacity. An allocation `M_i` gives per-link per-round success `q_eff,i = 1 - (1 - q_i)^M_i`. The model assumes selected usable modes are independent parallel generation opportunities.

Selected validation results:

| Memory-mode fidelity threshold | Aggregate mode budget | Uniform AQMY | Weak-link greedy AQMY | Screened AQMY allocation |
|---:|---:|---:|---:|---:|
| 0.90 | 14 | 61.307/s | 78.451/s | 107.580/s, allocation (9,3,2) |
| 0.90 | 42 | 231.427/s | 298.115/s | 298.032/s, allocation (19,14,9) |
| 0.95 | 11 | 42.621/s | 63.387/s | 69.514/s, allocation (6,3,2) |
| 0.95 | 33 | 179.217/s | 241.760/s | 242.042/s, allocation (15,11,7) |
| 0.99 | 6 | 11.825/s | 20.552/s | 20.614/s, allocation (4,1,1) |
| 0.99 | 20 | 100.569/s | 136.956/s | 137.240/s, allocation (9,7,4) |

**Preliminary interpretation:** Under this illustrative heterogeneous-link model, allocating more usable modes to weaker links can improve AQMY substantially relative to uniform allocation. At larger budgets, the screened allocation is often close to the simpler weakest-link greedy rule, so the more computationally expensive search does not always add a meaningful gain.

**Critical limitations:** This code does not reimplement Wei et al.'s Gaussian crosstalk model or its timing-jitter equation. It uses their published zero-jitter usable-capacity ratios as capacity ceilings. It does not simulate residual correlations among the modes that remain usable, mode-dependent fidelity matrices, or a physical memory's measured time/spectral profile. The present P6 results are a capacity-abstraction sensitivity study and must not be called a complete crosstalk-aware hardware simulation.

## 3. SeQUeNCe status

`sequenc_validation/validate_bds_memory_decay.py` is included but **was not executed in this environment**, because the SeQUeNCe package is not installed here. The script configures Bell-diagonal formalism and Pauli decoherence errors before memory construction, initializes a controlled Bell-diagonal pair, applies both local memory channels after controlled waits, and reads the Bell-state component directly from the quantum manager. It is a component-level test only; it does not yet validate network entanglement generation, heralding, entanglement swapping or a three-link repeater.

## 4. Reproduction commands

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python p5_finite_capacity.py
python p6_multimode_allocation.py
# In an environment with SeQUeNCe installed:
python sequenc_validation/validate_bds_memory_decay.py
```

## 5. Recommended next work

1. Obtain a traceable multimode memory profile: TBP, intrinsic fidelity, timing jitter, mode-resolved crosstalk, coherence time and retrieval efficiency.
2. Reproduce the full device-level usable-capacity calculation from the paper (including nonzero timing jitter), or obtain the authors' relevant equations/data; replace the three-point lookup/interpolation.
3. Extend P6 from an effective mode-capacity limit to an explicit mode-overlap/crosstalk matrix and verify the relationship between nominal and usable modes.
4. Model finite memory occupancy per link and mode, rather than the current path-level resource abstraction, for the next P5 iteration.
5. Execute the controlled SeQUeNCe memory test locally, inspect the resulting fidelity trajectory, then build a matched two-node and three-link network experiment.
6. Archive a new run ID, exact source revision, environment, seeds, configurations, raw outputs and plots before using the numbers in a manuscript.