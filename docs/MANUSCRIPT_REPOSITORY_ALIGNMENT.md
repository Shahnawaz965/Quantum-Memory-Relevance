# Manuscript–repository alignment audit

**Audit date:** 2026-11-15  
**Repository baseline:** `main` at `41c212c1bd8fdeee3689cac5f693fa1e7e2f7ab5`  
**Working branch:** `research/reproducibility-manuscript-alignment`

This note is a provenance and implementation checklist. It does not claim that missing manuscript experiments have been implemented or reproduced.

## 1. What the manuscript reports

The edited manuscript reports two request-cycle batches:

- A 55-scenario baseline/AQMY sensitivity programme at 500,000 cycles per scenario (27.5 million cycles).
- Thirteen additional request-cycle scenarios at 200,000 cycles per scenario (2.6 million cycles), giving 68 request-cycle scenarios and 30.1 million request cycles in total.
- A separate finite-slot P5 experiment with 12 capacity/load settings, 12 replications, and 20,000 arrivals per replication (2.88 million arrivals).

The extended patterns are:
- P1: fixed-mean link heterogeneity.
- P2: cohort age gate with batch restart.
- P3: Markov-modulated link quality.
- P4: age-weighted effective-coherence allocation.
- P5: finite-slot path reservation under concurrent Poisson arrivals, with Erlang-B comparison.

These are manuscript-reported design and output claims. A new configurable implementation module has since been added on the working branch, but its outputs have not yet been matched to the historical manuscript results.

## 2. What the repository currently implements

At the audited `main` commit:

| Source | Implemented experiment suite | Scenario count |
|---|---|---:|
| `simulations/baseline/quantum_memory_relevance_sim.py` | E1 coherence (including synchronized no-buffer reference rows), E2 link probability, E3 link heterogeneity, E4 write/read efficiency | 56 |
| `simulations/aqmy/aqmy_experiments.py` | E1 coherence, E2 link probability, E3 fidelity threshold, E4 memory efficiency, E5 deadline, E6 chain length | 55 |
| `tests/test_models.py` | Unit checks for selected model functions and input validation | 9 |

The two original script suites have different scenario definitions and are not one matched 111-scenario experiment. A separate module, `simulations/extended/patterns_p1_p5.py`, has now been added on the working branch. It implements P1 (three fixed-mean profiles), P2 (six batch-age-gate cases), P3 (IID control and Markov-modulated case), P4 (equal and age-weighted coherence allocation), and P5 (12 capacity/load settings with Erlang-B comparison). P1–P4 therefore contain 13 request-cycle cases in the new module. P3 uses documented illustrative defaults because the exact historical Markov transition matrix was not recoverable from the manuscript text alone. The module is a new implementation, not proof that the manuscript's historical outputs have been reproduced.

## 3. Reproduction status

Use the labels below in any paper, report, or presentation:

- **Manuscript-reported:** number or plot appears in the current manuscript; not yet independently regenerated from the audited repository state.
- **Source-present:** corresponding implementation exists in the repository.
- **Reproduced:** exact source revision, command, seed, trial count, environment, and generated output have been archived and inspected.
- **New extension:** a new implementation or experiment added after the audited baseline; report separately from manuscript-reported results.

Do not relabel a result as reproduced until its generated CSV/JSON and validation record have been checked. Do not overwrite historical output folders.

## 4. Existing source commands

From the repository root, create an isolated Python environment, install the declared dependencies, and run:

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

python -m unittest discover -s tests -v

python simulations/baseline/quantum_memory_relevance_sim.py \
  --trials 500000 --seed 20261102 \
  --out results/reproduction_baseline_20261115 \
  --figures figures/reproduction_baseline_20261115

python simulations/aqmy/aqmy_experiments.py \
  --trials 500000 --seed 20261101 \
  --out results/reproduction_aqmy_20261115 \
  --figures figures/reproduction_aqmy_20261115
```

These commands regenerate the two original source-present suites. To execute the new extended implementation, also run:\n\n```bash\npython simulations/extended/patterns_p1_p5.py \\\n  --trials 200000 --seed 20261115 \\\n  --out results/extended_p1_p5\n```\n\nFor a numerical P3 reproduction, pass the manuscript's exact `q_good`, `q_bad`, `p_good_to_bad`, and `p_bad_to_good` values. The default P3 values are illustrative. The P5 model estimates its qualification probability in a separate Monte Carlo pass and uses path-level loss-system reservation; it is not a detailed per-link memory scheduler.

## 5. Required run record

For every run intended to support a manuscript claim, archive:

1. Git commit SHA and working-tree status.
2. Exact command and configuration.
3. Python version and installed package versions.
4. Random-number generator and seed(s).
5. Number of trials/arrivals and replication structure.
6. Test output and validation JSON.
7. Raw scenario CSV/JSON and generated figures.
8. A mapping from each manuscript table/figure/claim to its source function and output file.

Monte Carlo confidence intervals quantify sampling variability under the chosen model. They do not include uncertainty in device parameters or model structure.

## 6. Qiskit and SeQUeNCe are not interchangeable validation labels

Qiskit can be used to construct and simulate quantum circuits and operations. Installing Qiskit alone does not execute the present Python Monte Carlo network model inside Qiskit, nor does it validate a network-level repeater architecture.

SeQUeNCe is the relevant next tool to investigate for discrete-event quantum-network modelling. A port must explicitly represent the physical and protocol processes being claimed (link generation, heralding/classical signalling, memory write/storage/read, swapping/BSM, finite memory modes, scheduling, and request arrivals). Until that implementation is run and benchmarked, describe the present code as a standalone simplified Monte Carlo model—not a Qiskit or SeQUeNCe simulation.

## 7. Work required before calling the full manuscript reproducible

- Compare the new P1–P5 implementation against the exact parameter files, seeds, and replication logic used to produce the manuscript outputs; in particular recover the original P3 Markov transition matrix.
- Pin their seeds, trial/replication counts, and source revision.
- Regenerate every table and figure from raw outputs.
- Reconcile the 55 + 13 request-cycle count and the separate 2.88-million-arrival P5 count.
- Compare each generated result against the manuscript and document discrepancies.
- Preserve the manuscript's equations; independently verify derivations and rendered equation objects without silently rewriting them.
- Treat any new Qiskit circuit checks or SeQUeNCe port as separate validation layers, with their own source, assumptions, and outputs.

**Current status:** the baseline and AQMY source suites are present. Full reproduction of all manuscript-reported P1–P5 patterns is not yet established by the audited repository contents.
