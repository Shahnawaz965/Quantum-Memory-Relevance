# Paper 1 — Analysing Relevance of Quantum Memory for Quantum Networks

This directory is the Paper 1 entry point in the combined research repository.

**Paper 1's existing implementation remains in the repository's original root-level paths** to preserve existing commands, links, and reproducibility workflows. No Paper 1 code or results have been moved or overwritten.

## Paper 1 source locations

- [Main project README](../README.md)
- [Baseline Monte Carlo simulation](../simulations/baseline/quantum_memory_relevance_sim.py)
- [AQMY sensitivity experiments](../simulations/aqmy/aqmy_experiments.py)
- [Mathematical model](../docs/MATHEMATICAL_MODEL.md)
- [Scientific status and limitations](../docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md)
- [References](../docs/REFERENCES.md)
- [Reproducibility guide](../docs/REPRODUCIBILITY.md)
- [Tests](../tests/)

## Scope

Paper 1 covers the original memory-relevance study, including memory-assisted entanglement distribution, decoherence sensitivity, and application-qualified delivery under the simplified model assumptions documented in the main README and scientific-status notes.

## Separation from Paper 2

Paper 2 is maintained independently in [Paper-2/](../Paper-2/). Its finite-capacity path admission, multimode allocation, and SeQUeNCe validation experiments must not be treated as Paper 1 results.

## Reproducibility

Follow the installation and execution instructions in the [main project README](../README.md). Existing root-level paths are intentionally retained for backward compatibility.


## Verified results archive

- [P1–P4 verified numerical results and SeQUeNCe E1 scope](results/P1-P4_VERIFIED_RESULTS.md)
- [P1–P4 aggregate results CSV](results/p1_p4_aggregate_results.csv)
- [Manuscript version archive](manuscripts/README.md)

**Data-provenance note:** The numerical tables are transcribed from the checked six-page P1–P4 manuscript. The raw 13-case CSV/JSON run outputs and SeQUeNCe E1 CSVs are referenced by that manuscript as being on a research pull-request branch; they are not present in this repository tree yet. The aggregate CSV is therefore a manuscript-derived table, not raw simulation output.
