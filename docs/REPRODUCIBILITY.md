# Reproducibility record

## Saved reference runs

The checked-in `results/baseline/` and `results/aqmy/` directories contain scenario outputs from the research runs used in the current draft.

- Baseline validation: 500,000 trials; mean completion rounds 9.209472 versus analytical 9.2002105; difference 1.18 standard errors.
- AQMY validation: 500,000 trials; mean completion rounds 9.195458 versus analytical 9.2002105; difference 0.61 standard errors.

These checks validate the geometric-generation-time sampler for the selected three-link case. They do not validate every physical assumption.

## Re-running

Use `scripts/run_all.sh`, which defaults to 100,000 trials per scenario suite. For the larger run:

```bash
TRIALS=500000 ./scripts/run_all.sh
```

Seeds can be overridden:

```bash
TRIALS=500000 BASELINE_SEED=20261102 AQMY_SEED=20261101 ./scripts/run_all.sh
```

## Confidence intervals

- The baseline model reports Wilson intervals for delivery probabilities.
- The AQMY model estimates its rate interval with 20 batch means. This is an approximate Monte Carlo interval and does not include physical parameter uncertainty or model-form uncertainty.

## Preserve provenance

When generating new results, retain the command, seed, trial count, package versions, input configuration, and validation JSON alongside the outputs. Do not overwrite the saved reference outputs without recording the change.
