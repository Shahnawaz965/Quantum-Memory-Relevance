#!/usr/bin/env bash
set -euo pipefail

TRIALS="${TRIALS:-100000}"
BASELINE_SEED="${BASELINE_SEED:-20261102}"
AQMY_SEED="${AQMY_SEED:-20261101}"

python simulations/baseline/quantum_memory_relevance_sim.py \
  --trials "$TRIALS" --seed "$BASELINE_SEED" \
  --out results/baseline_run --figures figures/baseline_run

python simulations/aqmy/aqmy_experiments.py \
  --trials "$TRIALS" --seed "$AQMY_SEED" \
  --out results/aqmy_run --figures figures/aqmy_run

echo "Both experiment suites completed with TRIALS=$TRIALS."
