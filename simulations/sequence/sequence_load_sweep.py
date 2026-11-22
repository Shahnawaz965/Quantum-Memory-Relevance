#!/usr/bin/env python3
"""SeQUeNCe-kernel-backed load experiment for a three-link repeater.

This is an explicitly custom, event-driven request/memory abstraction executed
by SeQUeNCe's Timeline/Event/Process kernel. It is NOT a claim that the
stock SeQUeNCe router/RSVP/entanglement protocol stack is being exercised.
Replace/extend the request callbacks with native SeQUeNCe generation and
swapping protocols before describing it as a full protocol-stack experiment.

All times passed to SeQUeNCe's Timeline are picoseconds.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from dataclasses import dataclass, asdict
from pathlib import Path

try:
    from sequence.kernel.timeline import Timeline
    from sequence.kernel.event import Event
    from sequence.kernel.process import Process
except ImportError as exc:  # pragma: no cover - depends on external environment
    raise SystemExit(
        "SeQUeNCe is required. Use Python >=3.12 and install with "
        "'python -m pip install sequence'."
    ) from exc

PS_PER_SECOND = 10**12


@dataclass
class Config:
    offered_rate: float
    duration_s: float = 0.05
    seed: int = 20261122
    links: int = 3
    memories_per_router: int = 64
    attempt_rate_hz: float = 1.0e6
    p_link: float = 0.19
    memory_coherence_s: float = 0.050
    initial_fidelity: float = 0.99
    minimum_fidelity: float = 0.90
    read_efficiency: float = 0.95
    swap_success: float = 0.98
    swap_visibility: float = 0.995
    swap_delay_s: float = 0.0003
    deadline_s: float = 0.100

    def validate(self):
        if self.offered_rate <= 0 or self.duration_s <= 0:
            raise ValueError("offered_rate and duration_s must be positive")
        if self.links < 2 or self.memories_per_router < 1:
            raise ValueError("Use >=2 links and >=1 memory per router")
        for name in ("p_link", "read_efficiency", "swap_success", "swap_visibility"):
            value = getattr(self, name)
            if not 0 < value <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if not 0.25 < self.minimum_fidelity <= self.initial_fidelity <= 1:
            raise ValueError("Fidelity values must satisfy .25 < Fmin <= F0 <= 1")


@dataclass
class Request:
    request_id: int
    arrival_ps: int
    link_ready_ps: list[int | None]
    finished: bool = False


class LoadExperiment:
    """Finite-memory three-link abstraction scheduled on SeQUeNCe Timeline."""

    def __init__(self, cfg: Config):
        cfg.validate()
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.timeline = Timeline(stop_time=int(cfg.duration_s * PS_PER_SECOND) + 1)
        self.free_memories = [cfg.memories_per_router] * (cfg.links + 1)
        self.active: dict[int, Request] = {}
        self.next_id = 0
        self.arrivals = self.accepted = self.blocked = 0
        self.completed = self.qualified = self.expired = 0
        self.latencies_s: list[float] = []
        self.fidelities: list[float] = []
        self.ages_s: list[float] = []
        self.busy_area = 0.0
        self.last_occupancy_update_ps = 0
        self.occupancy_integral = 0.0
        self.max_occupancy = 0
        self.events_at_request = 0

    def schedule(self, time_ps: int, method: str, *args):
        proc = Process(self, method, list(args))
        self.timeline.schedule(Event(int(time_ps), proc))

    def update_occupancy_integral(self, now_ps: int):
        occupied = sum(self.cfg.memories_per_router - n for n in self.free_memories)
        dt = max(0, now_ps - self.last_occupancy_update_ps)
        self.occupancy_integral += occupied * dt
        self.last_occupancy_update_ps = now_ps
        self.max_occupancy = max(self.max_occupancy, occupied)

    def init(self):
        # Poisson arrivals: exponential inter-arrival times.
        t = 0.0
        while True:
            t += self.rng.expovariate(self.cfg.offered_rate)
            if t >= self.cfg.duration_s:
                break
            self.schedule(round(t * PS_PER_SECOND), "arrival")

    def arrival(self):
        now = self.timeline.now()
        self.update_occupancy_integral(now)
        self.arrivals += 1
        rid = self.next_id
        self.next_id += 1

        # Reserve one memory at each repeater/router node for this request.
        if any(n <= 0 for n in self.free_memories):
            self.blocked += 1
            return
        for i in range(len(self.free_memories)):
            self.free_memories[i] -= 1
        self.accepted += 1
        req = Request(rid, now, [None] * self.cfg.links)
        self.active[rid] = req

        # Independent exponential link-completion times, p_link per attempt.
        rate = self.cfg.attempt_rate_hz * self.cfg.p_link
        for link in range(self.cfg.links):
            wait_s = self.rng.expovariate(rate)
            self.schedule(now + round(wait_s * PS_PER_SECOND), "link_ready", rid, link)

    def release(self, req: Request):
        self.update_occupancy_integral(self.timeline.now())
        for i in range(len(self.free_memories)):
            self.free_memories[i] += 1
        self.active.pop(req.request_id, None)
        req.finished = True

    def link_ready(self, request_id: int, link: int):
        req = self.active.get(request_id)
        if req is None or req.finished:
            return
        req.link_ready_ps[link] = self.timeline.now()
        if all(x is not None for x in req.link_ready_ps):
            self.schedule(self.timeline.now() + round(self.cfg.swap_delay_s * PS_PER_SECOND),
                          "swap_and_qualify", request_id)

    def swap_and_qualify(self, request_id: int):
        req = self.active.get(request_id)
        if req is None or req.finished:
            return
        now = self.timeline.now()
        ready = [int(x) for x in req.link_ready_ps]
        latest = max(ready)
        ages = [(latest - x) / PS_PER_SECOND for x in ready]
        mean_age = statistics.fmean(ages)
        # Werner-state memory decay toward 1/4 and scalar visibility composition.
        visibilities = [
            (4 * (0.25 + (self.cfg.initial_fidelity - 0.25)
                 * math.exp(-age / self.cfg.memory_coherence_s)) - 1) / 3
            for age in ages
        ]
        v_end = (self.cfg.swap_visibility ** (self.cfg.links - 1))
        for v in visibilities:
            v_end *= v
        fidelity = (1 + 3 * v_end) / 4
        latency_s = (now - req.arrival_ps) / PS_PER_SECOND
        read_ok = self.rng.random() < self.cfg.read_efficiency ** (self.cfg.links + 1)
        swap_ok = self.rng.random() < self.cfg.swap_success ** (self.cfg.links - 1)
        within_deadline = latency_s <= self.cfg.deadline_s
        self.completed += 1
        self.latencies_s.append(latency_s)
        self.fidelities.append(fidelity)
        self.ages_s.append(mean_age)
        if read_ok and swap_ok and fidelity >= self.cfg.minimum_fidelity and within_deadline:
            self.qualified += 1
        else:
            self.expired += 1
        self.release(req)

    def run(self) -> dict:
        self.timeline.init()
        self.init()
        self.timeline.run()
        end_ps = int(self.cfg.duration_s * PS_PER_SECOND)
        self.update_occupancy_integral(end_ps)
        mean_occupancy = self.occupancy_integral / max(1, end_ps)
        elapsed = self.cfg.duration_s
        return {
            **asdict(self.cfg),
            "simulator": "SeQUeNCe Timeline/Event/Process kernel",
            "model_scope": "custom finite-memory request abstraction; not stock RSVP/protocol-stack run",
            "arrivals": self.arrivals,
            "accepted": self.accepted,
            "blocked": self.blocked,
            "completed": self.completed,
            "qualified": self.qualified,
            "blocking_probability": self.blocked / self.arrivals if self.arrivals else 0.0,
            "acceptance_probability": self.accepted / self.arrivals if self.arrivals else 0.0,
            "qualified_deliveries_per_simulated_second": self.qualified / elapsed,
            "completion_probability_given_accepted": self.completed / self.accepted if self.accepted else 0.0,
            "qualified_fraction_of_arrivals": self.qualified / self.arrivals if self.arrivals else 0.0,
            "mean_latency_ms": 1000 * statistics.fmean(self.latencies_s) if self.latencies_s else None,
            "p95_latency_ms": 1000 * sorted(self.latencies_s)[int(.95 * (len(self.latencies_s)-1))] if self.latencies_s else None,
            "mean_end_to_end_fidelity": statistics.fmean(self.fidelities) if self.fidelities else None,
            "mean_link_storage_age_ms": 1000 * statistics.fmean(self.ages_s) if self.ages_s else None,
            "mean_occupied_memories": mean_occupancy,
            "peak_occupied_memories": self.max_occupancy,
            "timeline_events_scheduled": self.timeline.schedule_counter,
            "timeline_events_executed": self.timeline.run_counter,
            "simulated_duration_s": elapsed,
        }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rates", default="200000,250000,300000,350000,400000,450000,500000")
    ap.add_argument("--duration", type=float, default=0.05,
                    help="simulated seconds per rate (default 0.05)")
    ap.add_argument("--memories", type=int, default=64)
    ap.add_argument("--attempt-rate", type=float, default=1e6)
    ap.add_argument("--p-link", type=float, default=.19)
    ap.add_argument("--coherence-ms", type=float, default=50)
    ap.add_argument("--seed", type=int, default=20261122)
    ap.add_argument("--out", type=Path, default=Path("results/sequence_load"))
    args = ap.parse_args()
    rates = [float(x.strip()) for x in args.rates.split(",") if x.strip()]
    rows = []
    for rate in rates:
        cfg = Config(offered_rate=rate, duration_s=args.duration, seed=args.seed,
                     memories_per_router=args.memories, attempt_rate_hz=args.attempt_rate,
                     p_link=args.p_link, memory_coherence_s=args.coherence_ms / 1000)
        rows.append(LoadExperiment(cfg).run())
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "sequence_load_sweep.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "sequence_load_sweep.json").write_text(json.dumps(rows, indent=2))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
