#!/usr/bin/env python3
"""Controlled SeQUeNCe test of Bell-diagonal memory decoherence.

This is a component-level validation, not a two-router network or full repeater
experiment. It initializes a controlled two-memory Bell-diagonal state, applies
the SeQUeNCe Memory.bds_decohere() channel to each memory after specified waits,
and records the Bell-state fidelity directly from the quantum manager.

Requires SeQUeNCe to be installed in the active Python environment.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM
from sequence.components.memory import MemoryArray
from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.kernel.quantum_manager import QuantumManager
from sequence.kernel.timeline import Timeline


class DecoherenceProbe:
    """Event target that applies each local memory channel and reads BDS fidelity."""
    def __init__(self, timeline: Timeline, memory_a, memory_b):
        self.timeline = timeline
        self.memory_a = memory_a
        self.memory_b = memory_b
        self.measured_fidelity = None

    def apply_and_measure(self):
        # Each memory applies its own local Pauli channel to the shared BDS pair.
        self.memory_a.bds_decohere()
        self.memory_b.bds_decohere()
        state = self.timeline.quantum_manager.states[self.memory_a.qstate_key]
        self.measured_fidelity = float(state.state[0])  # Phi+ component in I,Z,X,Y order


def run_single_wait(*, coherence_ms: float, wait_multiple: float,
                    initial_fidelity: float = 0.99) -> dict:
    if coherence_ms <= 0 or wait_multiple < 0:
        raise ValueError("coherence_ms must be >0 and wait_multiple >=0")
    coherence_s = coherence_ms / 1000.0
    wait_s = wait_multiple * coherence_s
    stop_ps = int((wait_s + 1e-6) * 1e12) + 10

    # Set formalism explicitly before constructing Timeline/MemoryArray.
    old_formalism = QuantumManager.get_active_formalism()
    try:
        QuantumManager.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
        timeline = Timeline(stop_time=stop_ps, formalism=BELL_DIAGONAL_STATE_FORMALISM)
        memory_array = MemoryArray(
            "controlled_memory_array",
            timeline,
            num_memories=2,
            fidelity=initial_fidelity,
            frequency=1e3,
            efficiency=1.0,
            coherence_time=coherence_s,
            wavelength=795,
            decoherence_errors=[1 / 3, 1 / 3, 1 / 3],
            cutoff_flag=False,
        )
        memory_a, memory_b = memory_array[0], memory_array[1]

        # Bell-diagonal probabilities in SeQUeNCe's [I, Z, X, Y] ordering.
        other = (1.0 - initial_fidelity) / 3.0
        timeline.quantum_manager.set(
            [memory_a.qstate_key, memory_b.qstate_key],
            [initial_fidelity, other, other, other],
        )
        timeline.time = 1  # bds_decohere() intentionally ignores last_update_time <= 0
        memory_a.last_update_time = 1
        memory_b.last_update_time = 1

        probe = DecoherenceProbe(timeline, memory_a, memory_b)
        if wait_s == 0:
            probe.measured_fidelity = float(
                timeline.quantum_manager.states[memory_a.qstate_key].state[0]
            )
        else:
            wait_ps = max(1, int(wait_s * 1e12))
            timeline.schedule(Event(wait_ps + 1, Process(probe, "apply_and_measure", [])))
            timeline.run()

        return {
            "coherence_ms": coherence_ms,
            "wait_multiple_of_coherence": wait_multiple,
            "wait_ms": wait_s * 1000,
            "initial_fidelity": initial_fidelity,
            "measured_bell_state_fidelity": probe.measured_fidelity,
            "formalism": BELL_DIAGONAL_STATE_FORMALISM,
            "decoherence_errors": [1 / 3, 1 / 3, 1 / 3],
            "measurement": "Phi+ Bell-diagonal probability after both local memory channels",
        }
    finally:
        QuantumManager.set_global_manager_formalism(old_formalism)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coherences-ms", default="2,5,10,20,50,100,500")
    parser.add_argument("--wait-multiples", default="0,0.25,0.5,1,2")
    parser.add_argument("--initial-fidelity", type=float, default=0.99)
    parser.add_argument("--out", default="results/sequenc_memory_decay")
    args = parser.parse_args()

    coherences = [float(x) for x in args.coherences_ms.split(",")]
    multiples = [float(x) for x in args.wait_multiples.split(",")]
    rows = [run_single_wait(coherence_ms=c, wait_multiple=w,
                            initial_fidelity=args.initial_fidelity)
            for c in coherences for w in multiples]
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    with (out / "sequenc_bds_memory_decay.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)
    metadata = {
        "experiment": "SeQUeNCe controlled Bell-diagonal memory decoherence",
        "scope": "component-level test only; does not validate entanglement generation, routing or swapping protocols",
        "coherences_ms": coherences,
        "wait_multiples": multiples,
        "initial_fidelity": args.initial_fidelity,
        "formalism": BELL_DIAGONAL_STATE_FORMALISM,
        "decoherence_errors": [1 / 3, 1 / 3, 1 / 3],
        "interpretation": "The measured value is the Phi+ Bell-diagonal component after the two local Memory.bds_decohere() channels have each been applied once at the controlled wait time.",
    }
    (out / "sequenc_bds_memory_decay_metadata.json").write_text(json.dumps(metadata, indent=2))
    print(f"Wrote {len(rows)} measurements to {out}")


if __name__ == "__main__":
    main()