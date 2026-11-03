# Reproducibility record

## Generate the results

The GitHub repository contains source code and experiment instructions. It does not currently include the earlier local result snapshots. Generate fresh CSV/JSON tables and figures with:

```bash
TRIALS=500000 ./scripts/run_all.sh
```

Or run each model separately:

```bash
python simulations/baseline/quantum_memory_relevance_sim.py --trials 500000 --seed 20261102 --out results/baseline_run --figures figures/baseline_run
python simulations/aqmy/aqmy_experiments.py --trials 500000 --seed 20261101 --out results/aqmy_run --figures figures/aqmy_run
```

## Validation scope

Each model compares its Monte Carlo mean completion rounds with the analytical expected maximum of independent geometric random variables. This checks the generation-time sampler for the selected case; it does not validate every physical assumption, hardware parameter, quantum operation, or architecture comparison.

## Confidence intervals

- The baseline model reports Wilson intervals for delivery probabilities.
- The AQMY model estimates its throughput interval using 20 batch means. This is an approximate Monte Carlo interval and excludes physical-parameter and model-form uncertainty.

## Preserve provenance

For every result set used in a paper, preserve the command, Git commit SHA, random seed, trial count, package versions, configuration, and validation JSON. Copy manuscript-relevant outputs into a versioned results folder only after reviewing them. Do not overwrite prior outputs without recording the change.
