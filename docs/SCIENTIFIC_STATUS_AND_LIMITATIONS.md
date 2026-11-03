# Scientific status, scope, and limitations

## What the current code does

This repository contains two reproducible, simplified Monte Carlo models:

1. A memory-assisted asynchronous elementary-link model and a synchronized no-buffer reference.
2. An AQMY sensitivity model that counts only deliveries satisfying its configured retrieval, swapping, fidelity, and latency conditions.

The stored reference outputs were produced with 500,000 trials per scenario and fixed random seeds recorded in the validation metadata and scenario tables.

## What has been validated

The validation files compare the Monte Carlo mean completion round for independent geometric link generation with an analytical expectation. The recorded baseline and AQMY checks fall within five Monte Carlo standard errors for the selected validation case.

This validates the generation-time sampler for that test case. It does **not** validate the complete physical memory model, all quantum operations, device parameters, or an architecture comparison.

## What has not been validated

- No experiment has been performed on physical quantum-memory hardware.
- The defaults are illustrative, not traceable parameter sets from a single device.
- The simulations are not SeQUeNCe.
- The synchronized no-buffer reference is not an all-photonic repeater.
- AQMY has not been established as superior to QIR, goodput, or existing quantum-network utility measures.
- The proposed decoherence-budget diagnostic has not undergone a complete priority/novelty review.
- Multimode crosstalk and the proposed CAQMA controller are not implemented.

## Reporting language

Use wording such as “the simplified model predicts,” “the Monte Carlo experiment indicates under the stated assumptions,” or “the study proposes.”

Avoid wording such as “the hardware demonstrates,” “the network experimentally achieved,” “the first-ever formula,” or “proven universally” until there is corresponding hardware evidence and a full literature review.

## Before journal submission

1. Replace illustrative inputs with consistent, cited, device-specific measurements.
2. Include write, storage, read, interface, detector, and BSM processes with protocol-appropriate definitions.
3. Add realistic classical signalling, swapping durations, finite capacity, and concurrent traffic where required.
4. Implement the architecture in SeQUeNCe or a validated equivalent and compare against published benchmarks.
5. Include a physically valid all-photonic or hybrid architecture before making architecture-level claims.
6. Compare AQMY with QIR and application-specific goodput/utility measures.
7. Run independent seeds and sensitivity analyses; include model-form uncertainty separately from Monte Carlo confidence intervals.
8. Complete a systematic prior-art review before stating novelty.
