# Saved result manifest

The checked-in CSV/JSON files are snapshots from the research runs used in the current manuscript draft. They should be treated as reference outputs, not as hardware measurements.

## Baseline experiment set

- Scenario count: 56 (four groups: coherence time, link-generation probability, link heterogeneity, memory efficiency).
- Trials per scenario: 500,000.
- The validation record reports an observed mean of 9.209472 rounds versus an analytical value of 9.2002105102, a difference of 1.18 Monte Carlo standard errors.
- The historical validation JSON does not record the random seed. The script's current default seed is 20261030; do not assume it was the seed used for the saved historical output unless independently confirmed.

## AQMY experiment set

- Scenario count: 55 (six groups: coherence time, link probability, fidelity requirement, memory efficiency, application deadline, and chain length).
- Trials per scenario: 500,000.
- Recorded seed in `results/aqmy/validation.json`: 20261101.
- The validation record reports an observed mean completion round of 9.195458 versus an analytical value of 9.2002105102, a difference of approximately 0.61 standard errors.
- The `decoherence_budget` column was recomputed to include the per-swap visibility-retention factor used by the model. AQMY throughput values are unchanged by this correction.

## Reproducing the saved runs

```bash
python simulations/baseline/quantum_memory_relevance_sim.py --trials 500000 --seed 20261030 --out results/reproduced_baseline --figures figures/reproduced_baseline
python simulations/aqmy/aqmy_experiments.py --trials 500000 --seed 20261101 --out results/reproduced_aqmy --figures figures/reproduced_aqmy
```

The baseline seed above is the script default and a suggested reproduction seed; the historical saved run's seed is not recorded in its validation JSON.
