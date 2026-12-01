# Quantum Memory Research — Papers 1 and 2

This repository contains two related but distinct research studies on quantum memories and quantum-network performance. Their code, assumptions, datasets, and claims are documented separately.

## Paper 1 — Analysing Relevance of Quantum Memory for Quantum Networks

Original memory-relevance study: memory-assisted entanglement distribution, decoherence sensitivity, and application-qualified delivery under the simplified model assumptions.

- **Entry point:** [Paper-1/README.md](Paper-1/README.md)
- **Verified P1–P4 results:** [P1-P4_VERIFIED_RESULTS.md](Paper-1/results/P1-P4_VERIFIED_RESULTS.md)
- **Aggregate results table:** [p1_p4_aggregate_results.csv](Paper-1/results/p1_p4_aggregate_results.csv)
- **Main implementation:** [simulations/](simulations/)
- **Mathematical model:** [docs/MATHEMATICAL_MODEL.md](docs/MATHEMATICAL_MODEL.md)
- **Scientific limitations:** [docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md](docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md)

Paper 1 source files remain in their original root-level locations to preserve existing workflows and links.

## Paper 2 — Finite-Capacity and Crosstalk-Constrained Quantum Memory Management in Repeater Networks

Follow-on study focusing on finite-capacity request admission, crosstalk-constrained usable multimode capacity, allocation policies, and controlled SeQUeNCe memory-decoherence validation.

Python 3.12+ is recommended for compatibility with SeQUeNCe.

- **Entry point and run instructions:** [Paper-2/README.md](Paper-2/README.md)
- **Results summary:** [Paper-2/RESULTS_SUMMARY.md](Paper-2/RESULTS_SUMMARY.md)
- **P5 finite-capacity simulation:** [Paper-2/p5_finite_capacity.py](Paper-2/p5_finite_capacity.py)
- **P6 multimode allocation:** [Paper-2/p6_multimode_allocation.py](Paper-2/p6_multimode_allocation.py)
- **Datasets:** [Paper-2/p5_replication_results.csv](Paper-2/p5_replication_results.csv), [Paper-2/p6_allocation_validation.csv](Paper-2/p6_allocation_validation.csv)
- **Figure-generation script:** [Paper-2/make_figures.py](Paper-2/make_figures.py)

## Research integrity and separation

Paper 1 and Paper 2 are not merged into one experiment. Do not transfer results or validation claims between them without an explicit matched analysis. Each paper's README and limitations document define what its evidence supports.

## Repository-wide setup

See [Paper 1's original installation guide](README.md) for the existing root-level environment and workflows. Paper 2 has its own dependency notes in [Paper-2/requirements.txt](Paper-2/requirements.txt).

```bash
python three_link_repeater.py
```

The three-link example connects Alice, R1, R2, and Bob through M1, M2, and M3
and writes baseline output to `results/sequenc_three_link/`.

```bash
python simulations/baseline/quantum_memory_relevance_sim.py \
  --trials 100000 --seed 20261102 \
  --out results/baseline_run --figures figures/baseline_run
```

Run the AQMY sensitivity experiments:

```bash
python simulations/aqmy/aqmy_experiments.py \
  --trials 100000 --seed 20261101 \
  --out results/aqmy_run --figures figures/aqmy_run
```

Run both:

```bash
./scripts/run_all.sh
```

Run the SeQUeNCe two-node coherence comparison:

```bash
python simulations/sequence/sequence_load_sweep.py \
  --coherences-ms 2,5,10,20,50,100,500 \
  --duration 0.1 --memories 64 --replications 20 \
  --out results/sequence_coherence
```

This event-discrete SeQUeNCe sweep is a validation comparison for the n=2
coherence trajectory, not a reproduction of the simplified Monte Carlo model.

For a larger run:

```bash
TRIALS=500000 ./scripts/run_all.sh
```

Run unit tests:

```bash
python -m unittest discover -s tests -v
```

The scripts write their CSV/JSON summaries and PNG figures into the output folders supplied on the command line. The generated run folders are ignored by Git by default; preserve any experiment you intend to publish by copying it to a versioned results directory and recording its seed, trial count, configuration, and software versions.

## Repository structure

```text
.
├── simulations/
│   ├── baseline/       # Memory-assisted vs synchronized no-buffer model
│   └── aqmy/           # AQMY and decoherence-budget sensitivity model
├── results/            # Result-output instructions and reference documentation
├── docs/               # Mathematical model, references, reproducibility and limits
├── data/               # Template for device-specific hardware profiles
├── tests/              # Unit tests
├── scripts/            # One-command experiment runner
├── .github/workflows/  # Automated tests
├── CITATION.cff
└── requirements.txt
```

## Main equations

For the simplified depolarising-memory model:

\[
F_i(t)=\frac14+\left(F_{i,0}-\frac14\right)e^{-t/T_{m,i}}.
\]

For a Werner-state link, visibility is \(v_i=(4F_i-1)/3\). With scalar swap-visibility retention \(\nu_{\rm swap}\), the model uses

\[
v_{\rm end}=\nu_{\rm swap}^{n-1}\prod_{i=1}^{n}v_{i,0}e^{-\Gamma_i t_i}.
\]

The study-derived end-to-end decoherence-budget condition is

\[
\sum_i\Gamma_i t_i\leq B_{\rm dec},\qquad
B_{\rm dec}=\ln\left(\frac{\nu_{\rm swap}^{n-1}\prod_i v_{i,0}}{(4F_{\min}-1)/3}\right).
\]

The finite-run AQMY estimator is

\[
\widehat{\mathrm{AQMY}}=\frac{N_{\rm qualified}}{\sum_k L_k},
\]

where the denominator includes elapsed time for unsuccessful request cycles as well as successful ones.

Detailed definitions and caveats are in [docs/MATHEMATICAL_MODEL.md](docs/MATHEMATICAL_MODEL.md).


## Extended manuscript patterns P1–P5

The configurable extension module is now available at
`simulations/extended/patterns_p1_p5.py`. It implements separate experiment
functions for fixed-mean link heterogeneity (P1), batch-reset age gating (P2),
two-state Markov-modulated link quality (P3), age-weighted effective coherence
allocation (P4), and finite-slot path admission under Poisson arrivals (P5).

Run the extended patterns from the repository root:

```bash
python simulations/extended/patterns_p1_p5.py \
  --trials 200000 --seed 20261115 \
  --out results/extended_p1_p5 \
  --figures figures/extended_p1_p5
```

The default P3 parameters are an **illustrative stationary-mean-matched
example**, not a verified recovery of the manuscript's original Markov
transition matrix. Supply the manuscript's exact state-conditioned link
probabilities and transition probabilities with
`--p3-q-good`, `--p3-q-bad`, `--p3-good-to-bad`, and
`--p3-bad-to-good` before attempting numerical reproduction.

P5 runs the 12 capacity/load settings (1, 2, 4, 8 slots crossed with 25, 100,
250 arrivals/s), with 12 replications of 20,000 arrivals by default (2.88
million arrivals). It estimates the physical/application qualification
probability in a separate Monte Carlo pass and compares simulated blocking
with Erlang-B. Its abstraction reserves one logical slot on every link for a
request's complete service interval; it is not a per-link mode scheduler,
multiplexed repeater, or physical network simulator.

**Important provenance rule:** adding these implementations does not
retroactively prove that the manuscript's historical numerical results were
generated by this exact source. The P1–P5 module is a versioned
implementation intended to make those designs executable and auditable.
Until parameters, seeds, replication logic, raw outputs, and manuscript
tables/figures have been matched, label its output as a new implementation
or reproduction attempt—not as a successful reproduction of the published
numbers. The extended module remains a simplified Monte Carlo model, not
Qiskit/SeQUeNCe or hardware validation.

Run all tests, including the extended patterns, with:

```bash
python -m unittest discover -s tests -v
```

## Scientific interpretation limits

1. \(V=(4F-1)/3\) is an established identity for the stated two-qubit Werner/white-noise model; it is not claimed as a new result.
2. Werner-state visibility multiplication applies only under the assumptions documented in the mathematical model.
3. AQMY is a study-proposed, application-qualified throughput estimator. Its novelty is not established by naming it; compare it with goodput, QIR, and quantum-network utility measures.
4. The decoherence budget is an algebraic consequence of established state/noise models. Its use as a network feasibility diagnostic is proposed here; priority and novelty require a full literature review.
5. Multimode crosstalk, timing jitter, concurrent traffic, queueing, dynamic routing, purification, correlated errors, and detailed optical protocols are not implemented.
6. The synchronized no-buffer reference is not a physically complete all-photonic repeater.
7. The simplified Monte Carlo scripts do not implement the proposed CAQMA multimode allocation concept.
8. The SeQUeNCe examples and validation scripts provide event-discrete
   comparisons; they do not reproduce every manuscript assumption or claim.

Read [docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md](docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md) before quoting results or making novelty claims.

## References and citation

Selected scientific references are listed in [docs/REFERENCES.md](docs/REFERENCES.md). Cite this software project using [CITATION.cff](CITATION.cff). A formal publication citation can be added after publication.

No software reuse license has been selected. Until a license is added by the author, all rights are reserved.
