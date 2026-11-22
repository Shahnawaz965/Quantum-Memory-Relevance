# SeQUeNCe high-load experiment: model and interpretation

## Purpose

This experiment adds concurrent request arrivals to the repository's existing one-request-at-a-time Monte Carlo studies. It sweeps offered Poisson arrival intensity from 200,000 to 500,000 requests/s and records finite-memory admission, completion, application qualification, latency, fidelity, and memory occupancy.

## Simulator integration and scope

The event queue is SeQUeNCe's own `Timeline`, `Event`, and `Process` implementation. Request arrivals, link-completion events, and end-to-end completion callbacks are scheduled on that kernel.

**Important scope boundary:** the current implementation is a custom finite-capacity request abstraction running on the SeQUeNCe discrete-event kernel. It is not yet an end-to-end execution of SeQUeNCe's built-in `RouterNetTopo`, RSVP/resource-reservation, entanglement-generation, or swapping protocol stack. The code must not be described as a native full-stack SeQUeNCe network experiment. The next validation stage is to map the same workload onto native routers, BSM nodes, memory arrays, channels, and request/entanglement protocols.

## Current model assumptions

- Linear repeater path with three elementary links by default.
- Poisson request arrivals; the command-line rate is the offered intensity in requests/s.
- A request is admitted only if one memory slot is available at every router node.
- A request reserves those slots until its completion callback.
- Each elementary link completes after an independent exponential waiting time with hazard `attempt_rate_hz * p_link`. This is a continuous-time abstraction of repeated independent attempts.
- Each link's storage age is measured relative to the latest link completion.
- Stored-link fidelity follows the manuscript's exponential Werner-state decay toward 1/4.
- End-to-end Werner visibility is composed by multiplying link visibilities and scalar swap-visibility retention.
- Readout and swapping are independent Bernoulli success events.
- A request qualifies only if readout succeeds, swapping succeeds, end-to-end fidelity meets the threshold, and latency is within the deadline.
- Offered rates are 200k–500k requests/s; the default simulated duration is 0.05 s per point. This corresponds to roughly 10,000–25,000 offered arrivals per load point in expectation, not millions of completed entanglement deliveries.

## Metrics

- Offered arrivals, accepted requests, blocked requests.
- Blocking probability and acceptance probability.
- Completed and qualified requests.
- Qualified deliveries per simulated second.
- Completion probability conditional on admission.
- Mean and 95th-percentile request latency.
- Mean end-to-end fidelity and mean link storage age.
- Mean and peak occupied memory slots.
- SeQUeNCe scheduled and executed event counts.

## Comparison with the existing Monte Carlo model

The baseline/AQMY Monte Carlo scripts model isolated request cycles and estimate qualified throughput under their documented assumptions. The new load experiment introduces simultaneous requests and finite memory admission. Consequently, the comparison is **not a one-to-one validation** unless the two models are configured to share the same link success law, memory count/capacity, time units, readout/swap model, deadline, and arrival/admission semantics.

Report two layers separately:

1. **Matched single-request check:** configure negligible contention (large memory capacity and sufficiently low offered load) and compare per-request latency, age, fidelity, and qualification probability with the Monte Carlo model.
2. **Concurrent-load extension:** use the SeQUeNCe-kernel model to examine blocking, occupancy, and throughput degradation as offered arrival intensity increases. These contention metrics are not present in the original isolated-request model.

Do not interpret offered arrival intensity as achieved entanglement throughput. The achieved qualified delivery rate is the qualified count divided by simulated duration.

## Reproducibility

Record Python version, SeQUeNCe version, command line, random seed, simulated duration, all model parameters, and generated CSV/JSON outputs. Repeat each load point with multiple independent seeds and report mean and confidence intervals before manuscript claims are made. Do not copy unexecuted example outputs into the paper.

## Limitations

The custom abstraction currently omits explicit photon objects, optical-channel attenuation and propagation, detector/BSM dynamics, native entanglement-management protocols, RSVP reservation messages, classical control-channel delay, purification, routing changes, memory-mode-level scheduling, and hardware-calibrated component profiles. The memory reservation rule is deliberately simplified. The high arrival rates are stress-test inputs, not a claim about an available physical network's request rate.

## Primary simulator reference

X. Wu et al., “SeQUeNCe: a customizable discrete-event simulator of quantum networks,” *Quantum Science and Technology*, vol. 6, 2021, doi: 10.1088/2058-9565/ac22f6.
