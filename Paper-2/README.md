# Paper 2 Simulation Package — P5, P6, and SeQUeNCe validation

This package develops executable experiments for the Paper 2 research skeleton:

- **P5:** finite-capacity path admission under concurrent Poisson request arrivals.
- **P6:** crosstalk-constrained usable multimode capacity and mode allocation.
- **SeQUeNCe:** a controlled Bell-diagonal memory-decoherence component test.

Paper 1 (P1–P4) is kept separate.

## Scientific status

The P5 and P6 scripts are new implementations created for this stage. Their outputs are not reproductions of the previously archived P5 CSV. All parameters are illustrative unless a traceable hardware profile is supplied.

### P5 model boundary

P5 uses a path-level M/G/c/c loss-system abstraction. An admitted request reserves one logical slot on each elementary link for its full service interval. Crucially, each admitted request now receives its own sampled link-generation times, storage ages, end-to-end fidelity, retrieval outcome, swap outcome and latency. That same latency determines how long the request occupies capacity. No separate qualification probability is applied.

The Erlang-B result is a queueing-theory reference for Poisson arrivals, independent service times and a loss system with no waiting room. Agreement validates this abstraction's blocking calculation; it does not validate physical per-link memory-mode scheduling.

### P6 model boundary

The P6 first-stage model uses the approximate usable-mode/TBP ratios reported by Wei et al. for unit intrinsic fidelity and zero timing jitter:

| Memory-mode fidelity threshold | Usable fraction of TBP |
|---:|---:|
| 0.90 | 0.827 |
| 0.95 | 0.628 |
| 0.99 | 0.399 |

The code floors `nominal_TBP × usable_fraction` to obtain an integer usable-mode ceiling. It does **not** reimplement the published Gaussian mode-overlap/crosstalk formula or its timing-jitter relation. The current network abstraction treats assigned usable modes as independent parallel generation attempts, with per-link success `q_eff = 1 - (1 - q_mode)^M`. Residual correlations between modes are not simulated. For each fidelity threshold, the aggregate usable capacity is the sum of the three per-link ceilings; the tested network budgets use 25%, 50% and 75% of that aggregate capacity. The P6 output is therefore a preliminary capacity-aware sensitivity study, not a device-calibrated crosstalk simulation.

The input q profile `(0.04, 0.19, 0.34)` is the severe-imbalance effective stored-link profile from the earlier P1 experiment. The memory-mode fidelity threshold used to derive the usable-mode cap is distinct from the end-to-end application fidelity threshold used to qualify a repeater request.

## Install

Python 3.10+ is recommended for the Monte Carlo scripts. The current official SeQUeNCe documentation requires Python 3.12 or later; SeQUeNCe must be installed separately for its validation script. See the [official installation instructions](https://github.com/sequence-toolbox/SeQUeNCe#installation).

```bash
python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\\Scripts\\Activate.ps1  # Windows PowerShell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run P5

Default run: 4 capacities × 3 arrival rates × 12 independent replications × 20,000 arrivals = 2.88 million offered arrivals.

```bash
python p5_finite_capacity.py
```

A quick test run:

```bash
python p5_finite_capacity.py --arrivals 2000 --replications 4 --seed 20261130 \
  --out results/p5_quick --figures figures/p5_quick
```

Outputs:

- `results/p5/p5_replication_results.csv`
- `results/p5/p5_summary_results.csv`
- `results/p5/p5_run_metadata.json`
- `figures/p5/p5_blocking_erlang_b.png`
- `figures/p5/p5_qualified_throughput.png`

The summary includes replication-level 95% Student-t confidence intervals for blocking, admission, qualified fraction, and qualified throughput.

## Run P6

Default run: memory-mode fidelity thresholds 0.90, 0.95 and 0.99; aggregate mode budgets at 25%, 50% and 75% of each threshold's aggregate usable capacity; all feasible integer allocations screened; uniform, weakest-link-greedy and screened AQMY-maximizing policies independently validated with 200,000 request trials per policy and 20 batch means.

```bash
python p6_multimode_allocation.py
```

A quick test run:

```bash
python p6_multimode_allocation.py --screen-trials 1000 \
  --validation-trials 20000 --batches 10 --seed 20261130 \
  --out results/p6_quick --figures figures/p6_quick
```

Outputs:

- `results/p6/p6_allocation_screening.csv`
- `results/p6/p6_allocation_validation.csv`
- `results/p6/p6_run_metadata.json`
- `figures/p6/p6_policy_fidelity_90.png` (and 95, 99)
- `figures/p6/p6_aqmy_vs_mode_fidelity_threshold.png`

The screened optimum is chosen using one random stream and then evaluated using separate validation streams. Report the validation results, not the screening scores, as the experiment's final comparison.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## SeQUeNCe controlled memory test

This script is optional and requires SeQUeNCe to be installed in the same environment. It switches to Bell-diagonal formalism before constructing the timeline and memory array, explicitly configures Pauli decoherence errors, initializes a controlled Bell-diagonal state, applies the two local memory channels after a specified wait, and reads the Bell-state component directly from the quantum manager.

```bash
python -m pip install sequence
python sequenc_validation/validate_bds_memory_decay.py
```

Outputs:

- `results/sequenc_memory_decay/sequenc_bds_memory_decay.csv`
- `results/sequenc_memory_decay/sequenc_bds_memory_decay_metadata.json`

This is a **component-level decoherence test**, not a completed network validation. It does not yet test SeQUeNCe entanglement-generation protocols, heralding, swapping, or a three-link network. Those should be added only after this controlled memory test behaves as expected in the user's installed SeQUeNCe version.

## Reproducibility

Every run should preserve:

1. source commit and working-tree status;
2. exact command, seed and configuration;
3. Python and package versions;
4. replication-level CSV and aggregate CSV/JSON;
5. generated figures;
6. tests and validation output.

Do not combine P5 arrival counts with P1–P4 request-cycle counts. The units and experiment designs differ.

## Key external model source

S.-H. Wei et al., “Crosstalk-constrained multimode capacity of spectro-temporally multiplexed quantum memories,” *Optics Letters*, vol. 51, no. 20, pp. 5770–5773 (2026), DOI: [10.1364/OL.614273](https://doi.org/10.1364/OL.614273). The paper's zero-jitter, unit-intrinsic-fidelity usable-mode fractions are used as capacity ceilings only; the detailed crosstalk model is not reimplemented here.

## Archived result outputs

- [P5/P6 pilot results summary](RESULTS_SUMMARY.md)
- [P5 replication-level CSV](p5_replication_results.csv)
- [P6 independent allocation-validation CSV](p6_allocation_validation.csv)
- [Figure regeneration instructions](FIGURES_README.md)

The results summary records run scale, selected validation outcomes, model assumptions, and limitations. The P5 results are a path-level loss-system abstraction; P6 uses published zero-jitter usable-mode fractions as capacity ceilings and does not reproduce the complete device crosstalk model. The SeQUeNCe script is a component-level validation test and should not be described as a completed three-link network validation.
