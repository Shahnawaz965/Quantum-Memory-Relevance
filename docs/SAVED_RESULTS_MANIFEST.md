# Results and generated artifacts

This GitHub repository currently stores the simulation source code, tests, assumptions, and reproducibility instructions. It does not currently check in the earlier local CSV/JSON result snapshots or PNG figures.

Running the scripts generates these artifacts:

- Baseline: `results/baseline_run/scenario_summary.csv`, `results/baseline_run/validation.json`, and figures under `figures/baseline_run/`.
- AQMY: `results/aqmy_run/aqmy_scenario_results.csv`, `results/aqmy_run/aqmy_scenario_results.json`, `results/aqmy_run/validation.json`, and figures under `figures/aqmy_run/`.

Example reproduction commands:

```bash
python simulations/baseline/quantum_memory_relevance_sim.py --trials 500000 --seed 20261102 --out results/baseline_run --figures figures/baseline_run
python simulations/aqmy/aqmy_experiments.py --trials 500000 --seed 20261101 --out results/aqmy_run --figures figures/aqmy_run
```

Record the exact commit, command, random seed, trial count, package versions, and configuration alongside any outputs used in a manuscript. Do not describe illustrative model outputs as hardware measurements.
