#!/usr/bin/env python3
"""Controlled SeQUeNCe Bell-diagonal memory-decoherence experiment.

This isolates the memory channel from entanglement-generation/routing effects.
It creates a Werner-form Bell-diagonal pair in two SeQUeNCe Memory objects,
waits for controlled intervals, applies each memory's native bds_decohere()
channel, and reads the Phi+ component directly from QuantumManager.

The configured SeQUeNCe rate is gamma=1/Tm per memory. With two identical
local isotropic Pauli channels and errors=[1/3,1/3,1/3], the expected pair
fidelity in this implementation is
  F(t) = 1/4 + (F0-1/4) exp[-8 t/(3 Tm)].
This is NOT the same parameterization as a one-parameter pair-level Monte
Carlo decay law exp(-t/Tm). Do not compare the two without calibration.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import platform
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt

from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM
from sequence.components.memory import MemoryArray
from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.kernel.quantum_manager import QuantumManager
from sequence.kernel.timeline import Timeline


class PairDecayProbe:
    """Event target that applies both local channels and records Bell fidelity."""

    def __init__(self, timeline: Timeline, memory_a: Any, memory_b: Any, initial_fidelity: float):
        self.timeline = timeline
        self.memory_a = memory_a
        self.memory_b = memory_b
        self.initial_fidelity = initial_fidelity
        self.rows: list[dict[str, float]] = []

    def apply_and_measure(self, coherence_ms: float, wait_ms: float) -> None:
        # Each local memory channel acts on the shared Bell-diagonal state.
        self.memory_a.bds_decohere()
        self.memory_b.bds_decohere()
        state = self.timeline.quantum_manager.states[self.memory_a.qstate_key]
        measured = float(state.state[0])  # Bell basis order is I, Z, X, Y.
        tm_ms = float(coherence_ms)
        wait = float(wait_ms)
        expected = 0.25 + (self.initial_fidelity - 0.25) * math.exp(-8.0 * wait / (3.0 * tm_ms))
        self.rows.append({
            "coherence_ms": tm_ms,
            "wait_ms": wait,
            "wait_over_coherence": wait / tm_ms,
            "measured_phi_plus_fidelity": measured,
            "analytic_native_channel_fidelity": expected,
            "absolute_error": abs(measured - expected),
        })



def run_one_coherence(coherence_ms: float, wait_ms_values: list[float], initial_fidelity: float) -> list[dict[str, float]]:
    if coherence_ms <= 0:
        raise ValueError("Coherence time must be positive.")
    if any(w < 0 for w in wait_ms_values):
        raise ValueError("Wait times must be non-negative.")
    if not 0.5 <= initial_fidelity <= 1.0:
        raise ValueError("Initial Bell-state fidelity must be in [0.5, 1].")

    coherence_s = coherence_ms / 1000.0
    max_wait_s = max(wait_ms_values, default=0.0) / 1000.0
    start_ps = 1  # bds_decohere() ignores last_update_time <= 0.
    stop_ps = start_ps + int(max_wait_s * 1e12) + 100

    old_formalism = QuantumManager.get_active_formalism()
    try:
        QuantumManager.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
        timeline = Timeline(stop_time=stop_ps, formalism=BELL_DIAGONAL_STATE_FORMALISM)
        memories = MemoryArray(
            "controlled_pair_memory_array",
            timeline,
            num_memories=2,
            fidelity=initial_fidelity,
            frequency=1e3,
            efficiency=1.0,
            coherence_time=coherence_s,
            wavelength=795,
            decoherence_errors=[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0],
            cutoff_flag=False,  # retain the state; this experiment measures decoherence.
        )
        memory_a, memory_b = memories[0], memories[1]

        # Werner-form Bell-diagonal probabilities in SeQUeNCe's [I,Z,X,Y] order.
        error_component = (1.0 - initial_fidelity) / 3.0
        timeline.quantum_manager.set(
            [memory_a.qstate_key, memory_b.qstate_key],
            [initial_fidelity, error_component, error_component, error_component],
        )
        timeline.time = start_ps
        memory_a.last_update_time = start_ps
        memory_b.last_update_time = start_ps

        probe = PairDecayProbe(timeline, memory_a, memory_b, initial_fidelity)

        # Schedule a single event per wait; the native channel updates
        # incrementally because each bds_decohere call advances last_update_time.
        for wait_ms in sorted(set(wait_ms_values)):
            event_time = start_ps + int(wait_ms * 1e9)  # ms -> ps
            timeline.schedule(Event(event_time, Process(
                probe, "apply_and_measure", [coherence_ms, wait_ms]
            )))

        timeline.init()
        if wait_ms_values:
            timeline.run()

        # Restore requested order and include configuration metadata per row.
        by_wait = {row["wait_ms"]: row for row in probe.rows}
        result = []
        for wait_ms in wait_ms_values:
            row = dict(by_wait[float(wait_ms)])
            row.update({
                "initial_fidelity": initial_fidelity,
                "formalism": BELL_DIAGONAL_STATE_FORMALISM,
                "decoherence_errors_x_y_z": "1/3,1/3,1/3",
                "cutoff_flag": False,
            })
            result.append(row)
        return result
    finally:
        QuantumManager.set_global_manager_formalism(old_formalism)


def save_plot(rows: list[dict[str, Any]], output_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    coherence_values = sorted({float(r["coherence_ms"]) for r in rows})
    for tm in coherence_values:
        group = sorted((r for r in rows if float(r["coherence_ms"]) == tm),
                       key=lambda r: float(r["wait_over_coherence"]))
        x = [float(r["wait_over_coherence"]) for r in group]
        y = [float(r["measured_phi_plus_fidelity"]) for r in group]
        ax.plot(x, y, marker="o", label=f"Tm={tm:g} ms")
    ax.set_xlabel("Storage wait / configured memory coherence time")
    ax.set_ylabel("Measured Phi+ Bell-state fidelity")
    ax.set_title("SeQUeNCe Bell-diagonal memory decoherence")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(output_dir / "bds_fidelity_vs_normalized_wait.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 6.0))
    observed = [float(r["measured_phi_plus_fidelity"]) for r in rows]
    predicted = [float(r["analytic_native_channel_fidelity"]) for r in rows]
    lo = min(observed + predicted)
    hi = max(observed + predicted)
    ax.scatter(predicted, observed, alpha=0.8)
    ax.plot([lo, hi], [lo, hi], linestyle="--")
    ax.set_xlabel("Analytic prediction for SeQUeNCe's configured local channels")
    ax.set_ylabel("Measured SeQUeNCe Bell-state fidelity")
    ax.set_title("Native BDS channel: measured vs analytic")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(output_dir / "bds_measured_vs_analytic.png", dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coherences-ms", default="2,5,10,20,50,100,500")
    parser.add_argument("--wait-ms", default="0,0.5,1,2,5,10,20,50,100,250,500")
    parser.add_argument("--initial-fidelity", type=float, default=0.99)
    parser.add_argument("--out", default="results/bds_memory_decay")
    parser.add_argument("--figures", default="figures/bds_memory_decay")
    args = parser.parse_args()

    coherences = [float(x.strip()) for x in args.coherences_ms.split(",") if x.strip()]
    waits = [float(x.strip()) for x in args.wait_ms.split(",") if x.strip()]
    if not coherences or not waits:
        parser.error("--coherences-ms and --wait-ms must each contain at least one value")
    out_dir = Path(args.out)
    fig_dir = Path(args.figures)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    for tm in coherences:
        print(f"Running controlled BDS decay: Tm={tm:g} ms")
        rows.extend(run_one_coherence(tm, waits, args.initial_fidelity))

    csv_path = out_dir / "sequenc_bds_memory_decay.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    try:
        sequence_version = version("sequence")
    except PackageNotFoundError:
        sequence_version = "unknown"
    metadata = {
        "experiment": "SeQUeNCe controlled Bell-diagonal two-memory decoherence",
        "scope": "component-level memory channel validation; not a network entanglement-generation or swapping experiment",
        "python_version": platform.python_version(),
        "sequence_version": sequence_version,
        "formalism": BELL_DIAGONAL_STATE_FORMALISM,
        "initial_fidelity": args.initial_fidelity,
        "coherences_ms": coherences,
        "wait_ms": waits,
        "decoherence_errors_x_y_z": [1 / 3, 1 / 3, 1 / 3],
        "cutoff_flag": False,
        "native_channel_prediction": "F(t)=1/4+(F0-1/4)*exp[-8*t/(3*Tm)] for two equal local isotropic Pauli channels with SeQUeNCe decoherence_rate=1/Tm per memory",
        "warning": "Do not equate SeQUeNCe's per-memory coherence_time parameter with the pair-level exp(-t/Tm) time constant in the separate Monte Carlo model without calibration.",
    }
    (out_dir / "sequenc_bds_memory_decay_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    save_plot(rows, fig_dir)
    max_error = max(float(r["absolute_error"]) for r in rows)
    print(f"Saved {len(rows)} rows to {csv_path}")
    print(f"Maximum measured-vs-analytic absolute error: {max_error:.3e}")


if __name__ == "__main__":
    main()