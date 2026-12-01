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
