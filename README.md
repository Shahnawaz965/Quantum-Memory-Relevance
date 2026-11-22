# Analysing Relevance of Quantum Memory for Quantum Networks

Research code and reproducibility materials for the study **“Analysing Relevance of Quantum Memory for Quantum Networks.”**

**Author:** Mohammad Shahnawaz Faiyaz  
**Research focus:** memory-assisted entanglement distribution, memory decoherence, application-qualified delivery, and quantum-memory relevance at network level.

> **Scientific status.** The baseline and AQMY scripts are simplified Monte Carlo models, not SeQUeNCe simulations. The separate SeQUeNCe experiment uses SeQUeNCe's discrete-event Timeline/Event/Process kernel with a custom finite-memory request abstraction; it does not yet exercise the stock router, RSVP, or entanglement-generation protocol stack end to end. None of the default parameters are hardware-calibrated. Interpret outputs only within the documented assumptions.

## What is included

- **Baseline model:** asynchronous memory-assisted link establishment and a synchronized no-buffer reference. The reference is deliberately limited and must not be described as an all-photonic repeater.
- **AQMY sensitivity model:** the study-proposed Application-Qualified Memory Yield (AQMY), counting deliveries that pass readout, swapping, fidelity, and deadline conditions.
- **Mathematical model:** Werner-state fidelity/visibility relationships, a study-derived end-to-end decoherence-budget feasibility condition, and the AQMY finite-run estimator.
- **Hardware-profile template:** a CSV structure for entering traceable, device-specific memory measurements.
- **SeQUeNCe-kernel load experiment:** concurrent Poisson request arrivals, finite memory capacity, link completion events, storage-age decoherence, swapping/readout qualification, and a 200,000–500,000 requests/s offered-load sweep. This is a custom abstraction scheduled on the SeQUeNCe kernel, not a full native protocol-stack experiment.\n- **Tests and CI:** unit tests and a GitHub Actions workflow.

## Quick start

The Monte Carlo scripts use Python 3.10+. The SeQUeNCe experiment requires Python 3.12+ and a separate SeQUeNCe installation.

```bash
git clone https://github.com/Shahnawaz965/Quantum-Memory-Relevance.git
cd Quantum-Memory-Relevance

python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\Scripts\Activate.ps1  # Windows PowerShell

python -m pip install -r requirements.txt
```

Run the baseline sensitivity experiments:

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

For a larger run:

```bash
TRIALS=500000 ./scripts/run_all.sh
```

Run unit tests:

```bash
python -m unittest discover -s tests -v
```

The scripts write their CSV/JSON summaries and PNG figures into the output folders supplied on the command line. The generated run folders are ignored by Git by default; preserve any experiment you intend to publish by copying it to a versioned results directory and recording its seed, trial count, configuration, and software versions.

### SeQUeNCe environment and high-load experiment\n\nCreate a separate Python 3.12+ environment for SeQUeNCe (do not install it into the older Monte Carlo environment):\n\n```bash\npython3.12 -m venv .venv-sequence\nsource .venv-sequence/bin/activate\npython -m pip install --upgrade pip\npython -m pip install sequence==1.3.1\n```\n\nRun the default offered-load sweep (50 ms simulated time per load point):\n\n```bash\npython simulations/sequence/sequence_load_sweep.py \\\n  --rates 200000,250000,300000,350000,400000,450000,500000 \\\n  --duration 0.05 --memories 64 --seed 20261122 \\\n  --out results/sequence_load\n```\n\nThe CSV and JSON outputs record offered arrivals, accepted and blocked requests, completed and qualified requests, qualified deliveries per simulated second, latency, fidelity, mean/peak occupied memories, and SeQUeNCe event counts. The offered-load values are Poisson arrival intensities in requests/s, not guaranteed successful throughput. Increase `--duration` and repeat with multiple seeds before drawing stable conclusions. The model currently reserves one memory at each router per admitted request and uses exponential link-completion hazards; it is a controlled finite-capacity abstraction, not the stock SeQUeNCe RSVP or entanglement-generation protocol stack.\n\nSee [docs/SEQUENCE_LOAD_EXPERIMENT.md](docs/SEQUENCE_LOAD_EXPERIMENT.md) for assumptions and interpretation limits.\n\n## Repository structure

```text
.
├── simulations/
│   ├── baseline/       # Memory-assisted vs synchronized no-buffer model
│   ├── aqmy/           # AQMY and decoherence-budget sensitivity model\n│   └── sequence/       # SeQUeNCe-kernel concurrent-load experiment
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

## Scientific interpretation limits

1. \(V=(4F-1)/3\) is an established identity for the stated two-qubit Werner/white-noise model; it is not claimed as a new result.
2. Werner-state visibility multiplication applies only under the assumptions documented in the mathematical model.
3. AQMY is a study-proposed, application-qualified throughput estimator. Its novelty is not established by naming it; compare it with goodput, QIR, and quantum-network utility measures.
4. The decoherence budget is an algebraic consequence of established state/noise models. Its use as a network feasibility diagnostic is proposed here; priority and novelty require a full literature review.
5. The new SeQUeNCe-kernel load script models concurrent requests and finite memory admission, but does not yet implement native SeQUeNCe router RSVP, optical-channel photon transmission, built-in entanglement generation, or swapping protocols end to end.\n6. Multimode crosstalk, timing jitter, dynamic routing, purification, correlated errors, and detailed optical protocols are not implemented in the custom load abstraction.
7. The synchronized no-buffer reference is not a physically complete all-photonic repeater.
8. The proposed CAQMA multimode allocation concept is not implemented.

Read [docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md](docs/SCIENTIFIC_STATUS_AND_LIMITATIONS.md) before quoting results or making novelty claims.

## References and citation

Selected scientific references are listed in [docs/REFERENCES.md](docs/REFERENCES.md). Cite this software project using [CITATION.cff](CITATION.cff). A formal publication citation can be added after publication.

No software reuse license has been selected. Until a license is added by the author, all rights are reserved.
