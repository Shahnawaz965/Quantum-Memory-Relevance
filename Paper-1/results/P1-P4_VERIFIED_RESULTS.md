# Paper 1 — Verified P1–P4 results and supplementary SeQUeNCe sweep

**Source:** checked P1–P4 comparative study manuscript, 6 pages, dated in the research archive 22 November 2026.  
**Evidence level:** values below are transcribed from the manuscript's checked result tables. They are aggregate reported outputs, not raw per-cycle observations.

## Study definition

Three elementary links; per-attempt generation probability 0.20; write efficiency 0.95; effective stored-link probability 0.19; attempt interval 1 ms; initial link fidelity 0.99; memory coherence 50 ms; minimum end-to-end fidelity 0.90; read efficiency 0.95 per link; swap success 0.98 per swap; swap visibility retention 0.995 per swap; request deadline 100 ms.

The checked extension contains 13 cases with 200,000 request cycles per case. AQMY is defined as qualified deliveries divided by the sum of elapsed request-cycle times. Qualification requires end-to-end fidelity at least 0.90 and completion within 100 ms. Confidence intervals are batch-based Monte Carlo intervals and do not include uncertainty in model assumptions or hardware parameters.

## P1 — Fixed-mean link heterogeneity

All profiles have arithmetic mean effective link probability q̄ = 0.19.

| Profile | (q1, q2, q3) | AQMY/s | 95% interval | Mean fidelity | Qualified fraction |
|---|---|---:|---:|---:|---:|
| Balanced | (0.19, 0.19, 0.19) | 18.873 | 18.687–19.060 | 0.8229 | 0.1852 |
| Moderate imbalance | (0.10, 0.19, 0.28) | 11.230 | 11.103–11.359 | 0.7787 | 0.1417 |
| Severe imbalance | (0.04, 0.19, 0.34) | 2.548 | 2.503–2.595 | 0.6338 | 0.0675 |

**Reported observation:** Increasing link heterogeneity at fixed arithmetic mean reduced qualified delivery rate in these tested profiles. This is a result of the specified three-link model and parameter set, not a universal theorem.

## P2 — Batch-reset age gate

A three-link cohort is accepted only if the span between earliest and latest link-completion rounds is no greater than the selected cutoff. Failed cohorts are discarded and regenerated; time spent on discarded cohorts is charged to the request cycle.

| Age-span cutoff (rounds) | AQMY/s | 95% interval | Mean fidelity | Qualified fraction |
|---:|---:|---:|---:|---:|
| 1 | 4.050 | 4.016–4.085 | 0.9455 | 0.4746 |
| 2 | 12.886 | 12.809–12.967 | 0.9318 | 0.6919 |
| 5 | 19.349 | 19.199–19.504 | 0.8986 | 0.3868 |
| 10 | 19.295 | 19.057–19.541 | 0.8614 | 0.2341 |
| 25 | 18.905 | 18.696–19.119 | 0.8261 | 0.1867 |
| No gate | 18.825 | 18.592–19.061 | 0.8229 | 0.1844 |

**Reported observation:** Five rounds gave the highest AQMY among these six tested settings only. It is not established as a globally optimal cutoff.

## P3 — Temporal correlation in link quality

The IID and Markov-modulated cases share stationary mean effective success probability 0.19. The illustrative Markov case uses q_good = 0.35, q_bad = 0.03, and transition probabilities 0.10 in each direction (stationary bad-state fraction 0.5).

| Model | Stationary mean q | AQMY/s | 95% interval | Mean fidelity | Qualified fraction |
|---|---:|---:|---:|---:|---:|
| IID reference | 0.19 | 18.754 | 18.530–18.982 | 0.8227 | 0.1841 |
| Markov-modulated | 0.19 | 7.795 | 7.703–7.889 | 0.7518 | 0.1165 |

**Reported observation:** The illustrative Markov-modulated process produced lower AQMY than the IID reference at the same stationary mean. The Markov parameters are illustrative, not fitted to measured channel traces.

## P4 — Effective coherence allocation

The total coherence budget is 150 ms in both cases.

| Allocation | Coherence times (ms) | AQMY/s | 95% interval | Mean fidelity |
|---|---|---:|---:|---:|
| Equal | 50.000, 50.000, 50.000 | 19.0238 | 18.8049–19.2459 | 0.82302465 |
| Age-weighted | 50.0176, 49.9605, 50.0219 | 19.0238 | 18.8049–19.2459 | 0.82302467 |

**Reported observation:** No meaningful throughput gain was observed for the tested age-weighted allocation. Treat this as a null/near-null result, not as evidence of improvement.

## Supplementary E1 — SeQUeNCe coherence/availability sweep

This is a separate two-router, one-BSM-node SeQUeNCe setup, with 64 memory slots per router, 20 replications, and 0.1 s simulated time per replication. It is not a pattern-matched implementation of P1–P4.

| Configured coherence (ms) | SeQUeNCe entangled-memory fraction | SeQUeNCe MemoryInfo fidelity |
|---:|---:|---:|
| 2 | 0.1570 | 0.9900 |
| 5 | 0.4133 | 0.9900 |
| 10 | 0.6234 | 0.9900 |
| 20 | 0.7758 | 0.9900 |
| 50 | 0.9977 | 0.9900 |
| 100 | 1.0000 | 0.9900 |
| 500 | 1.0000 | 0.9900 |

The archived Monte Carlo comparison series in the manuscript reports fidelity-qualified fractions of approximately 0.105 at 2–5 ms, 0.687 at 50 ms, 0.912 at 100 ms, and approximately 1.000 at 500 ms; delivered fraction rises from 0.093 at 2 ms to 0.885 at 500 ms. Monte Carlo mean end-to-end fidelity is reported as 0.473, 0.626, 0.745, 0.838, 0.914, 0.944, and 0.970 at 2, 5, 10, 20, 50, 100, and 500 ms respectively.

**Critical interpretation:** SeQUeNCe MemoryInfo fidelity remains 0.990 at every setting and is recorded when memory becomes entangled, not as a verified post-storage fidelity trajectory. The source audit reports that the inspected script changes coherence_time after Memory objects are constructed, while decoherence_rate is initialized separately; it also does not explicitly configure Pauli decoherence errors or select Bell-diagonal-state formalism. Therefore this is a preliminary memory-expiration/entanglement-availability sweep, not evidence of verified coherence decay or cross-simulator agreement.

## Reproducibility gaps to resolve before submission

- The manuscript states that the 13-case checked CSV/JSON outputs and exact source revision are on a research pull-request branch, but those raw P1–P4 run files are not present in the current repository tree at the time this file was added.
- The aggregate tables here are transcribed from the checked manuscript; they are not a substitute for raw per-cycle/per-replication data, seeds, exact environment, and confidence-interval calculations.
- The SeQUeNCe E1 raw files are likewise referenced as separate research-branch artifacts; the current repository tree does not yet contain those CSVs.
- The auxiliary SeQUeNCe experiment does not validate P1–P4 and must be described separately.

## Source document

`Paper_1_Quantum_Memory_Relevance_P1_to_P4.pdf` (checked manuscript; 6 pages; research archive date 22 November 2026). This results file deliberately preserves the manuscript's caveats and does not upgrade illustrative simulation evidence into hardware validation.
