#!/usr/bin/env python3
"""Small SeQUeNCe comparison for the repository's n=2 coherence sweep.

This is an event-discrete validation layer, not a claim that SeQUeNCe reproduces
the simplified Monte Carlo model. The topology and physical components are
SeQUeNCe; the Monte Carlo remains a separate reference calculation.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import pandas as pd
from sequence.constants import MILLISECOND
from sequence.entanglement_management.generation import EntanglementGenerationA
from sequence.kernel.timeline import Timeline
from sequence.resource_management.rule_manager import Rule
from sequence.topology.node import BSMNode, QuantumRouter
from sequence.components.optical_channel import ClassicalChannel, QuantumChannel


def eg_rule_condition(memory_info, manager, args):
    return [memory_info] if memory_info.state == "RAW" else []


def eg_rule_action1(memories_info, args):
    def eg_req_func(protocols, args):
        for protocol in protocols:
            if isinstance(protocol, EntanglementGenerationA):
                return protocol

    memory = memories_info[0].memory
    protocol = EntanglementGenerationA.create(None, "EGA." + memory.name,
                                              "m1", "r2", memory)
    protocol.primary = True
    return [protocol, ["r2"], [eg_req_func], [None]]


def eg_rule_action2(memories_info, args):
    memory = memories_info[0].memory
    protocol = EntanglementGenerationA.create(None, "EGA." + memory.name,
                                              "m1", "r1", memory)
    return [protocol, [None], [None], [None]]


def run_sequence_replica(*, coherence_s: float, duration_s: float,
                         memories: int, seed: int, qc_atten: float,
                         qc_dist_km: float, cc_delay_ms: float) -> dict:
    stop_ps = int(duration_s * 1e12)
    tl = Timeline(stop_ps)
    r1 = QuantumRouter("r1", tl, memories)
    r2 = QuantumRouter("r2", tl, memories)
    m1 = BSMNode("m1", tl, ["r1", "r2"])
    r1.set_seed(seed)
    r2.set_seed(seed + 1)
    m1.set_seed(seed + 2)

    for node in (r1, r2):
        memory_array = node.get_components_by_type("MemoryArray")[0]
        memory_array.update_memory_params("coherence_time", coherence_s)
        memory_array.update_memory_params("raw_fidelity", 0.99)
        memory_array.update_memory_params("efficiency", 0.95)
        memory_array.update_memory_params("frequency", 1e3)

    for node1 in (r1, r2, m1):
        for node2 in (r1, r2, m1):
            if node1 is node2:
                continue
            cc = ClassicalChannel(
                "_".join(("cc", node1.name, node2.name)), tl, 1e3,
                delay=cc_delay_ms * 1e9,
            )
            cc.set_ends(node1, node2.name)

    qc1 = QuantumChannel("qc_r1_m1", tl, qc_atten, qc_dist_km * 1e3)
    qc1.set_ends(r1, m1.name)
    qc2 = QuantumChannel("qc_r2_m1", tl, qc_atten, qc_dist_km * 1e3)
    qc2.set_ends(r2, m1.name)

    tl.init()
    r1.resource_manager.load(Rule(10, eg_rule_action1, eg_rule_condition, None, None))
    r2.resource_manager.load(Rule(10, eg_rule_action2, eg_rule_condition, None, None))
    tl.run()

    entangled_times = []
    fidelities = []
    for info in r1.resource_manager.memory_manager:
        if info.entangle_time > 0:
            entangled_times.append(info.entangle_time / MILLISECOND)
            fidelities.append(info.fidelity)

    entangled_times.sort()
    return {
        "entangled_count": len(entangled_times),
        "entangled_fraction": len(entangled_times) / memories,
        "mean_entanglement_time_ms": (
            sum(entangled_times) / len(entangled_times)
            if entangled_times else float("nan")
        ),
        "p95_entanglement_time_ms": (
            entangled_times[min(len(entangled_times) - 1, int(0.95 * len(entangled_times)))]
            if entangled_times else float("nan")
        ),
        "mean_memory_fidelity": (
            sum(fidelities) / len(fidelities) if fidelities else float("nan")
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--coherences-ms", default="2,5,10,20,50,100,500")
    parser.add_argument("--duration", type=float, default=0.1)
    parser.add_argument("--memories", type=int, default=64)
    parser.add_argument("--replications", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261122)
    parser.add_argument("--qc-attenuation", type=float, default=1e-4)
    parser.add_argument("--qc-distance-km", type=float, default=1.0)
    parser.add_argument("--cc-delay-ms", type=float, default=0.1)
    parser.add_argument("--out", default="results/sequence_coherence")
    args = parser.parse_args()

    coherences = [float(value) for value in args.coherences_ms.split(",")]
    rows = []
    for coherence_index, coherence_ms in enumerate(coherences):
        replica_rows = []
        for replica in range(args.replications):
            seed = args.seed + 1000 * coherence_index + replica
            result = run_sequence_replica(
                coherence_s=coherence_ms / 1000,
                duration_s=args.duration,
                memories=args.memories,
                seed=seed,
                qc_atten=args.qc_attenuation,
                qc_dist_km=args.qc_distance_km,
                cc_delay_ms=args.cc_delay_ms,
            )
            result.update(coherence_ms=coherence_ms, replica=replica)
            replica_rows.append(result)
            rows.append(result)

        fractions = [row["entangled_fraction"] for row in replica_rows]
        print(
            f"coherence={coherence_ms:g} ms "
            f"mean_entangled_fraction={sum(fractions)/len(fractions):.4f}"
        )

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out / "sequence_replica_results.csv", index=False)
    summary = df.groupby("coherence_ms", as_index=False).agg(
        entangled_fraction=("entangled_fraction", "mean"),
        mean_entanglement_time_ms=("mean_entanglement_time_ms", "mean"),
        p95_entanglement_time_ms=("p95_entanglement_time_ms", "mean"),
        mean_memory_fidelity=("mean_memory_fidelity", "mean"),
    )
    summary["replications"] = args.replications
    summary["memories_per_replica"] = args.memories
    summary.to_csv(out / "sequence_coherence_summary.csv", index=False)
    print(f"Wrote SeQUeNCe output to {out}")


if __name__ == "__main__":
    main()
