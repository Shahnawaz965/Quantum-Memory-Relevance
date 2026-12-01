#!/usr/bin/env python3
"""Compare SeQUeNCe BDS memory-decay measurements with an analytical model.

Model scope:
  * two identical local memory channels;
  * isotropic Pauli error fractions [1/3, 1/3, 1/3];
  * initial Bell-diagonal state [F0, (1-F0)/3, (1-F0)/3, (1-F0)/3];
  * SeQUeNCe memory decoherence rate assumed to be 1 / coherence_time.

For one local channel, the three non-identity Bell-diagonal components are
contracted by exp(-4 t / (3 T)). Applying the channel to both memories gives

  F_theory(t) = 1/4 + (F0 - 1/4) exp(-8 t / (3 T)).

This is a component-level analytical consistency check, not network validation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REQUIRED = {
    "coherence_ms",
    "wait_multiple_of_coherence",
    "wait_ms",
    "initial_fidelity",
    "measured_bell_state_fidelity",
}


def theoretical_fidelity(initial_fidelity: np.ndarray,
                         wait_ms: np.ndarray,
                         coherence_ms: np.ndarray) -> np.ndarray:
    """Analytical Phi+ probability after two identical isotropic Pauli channels."""
    ratio = np.divide(wait_ms, coherence_ms)
    return 0.25 + (initial_fidelity - 0.25) * np.exp(-(8.0 / 3.0) * ratio)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        default="results/sequenc_memory_decay/sequenc_bds_memory_decay.csv",
    )
    parser.add_argument(
        "--out",
        default="results/sequenc_memory_decay/analysis",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    out_dir = Path(args.out)
    if not input_path.is_file():
        raise SystemExit(f"Input CSV not found: {input_path}\nRun validate_bds_memory_decay.py first.")
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(input_path)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise SystemExit(f"Input CSV is missing required columns: {sorted(missing)}")
    if df[list(REQUIRED)].isna().any().any():
        raise SystemExit("Required input columns contain missing values.")

    for col in REQUIRED:
        df[col] = pd.to_numeric(df[col], errors="raise")
    if (df["coherence_ms"] <= 0).any():
        raise SystemExit("coherence_ms must be positive for every row.")
    if ((df["measured_bell_state_fidelity"] < 0) |
            (df["measured_bell_state_fidelity"] > 1)).any():
        raise SystemExit("Measured Bell-state fidelities must lie in [0, 1].")

    df["normalized_wait"] = df["wait_ms"] / df["coherence_ms"]
    df["theoretical_bell_state_fidelity"] = theoretical_fidelity(
        df["initial_fidelity"].to_numpy(dtype=float),
        df["wait_ms"].to_numpy(dtype=float),
        df["coherence_ms"].to_numpy(dtype=float),
    )
    df["absolute_error"] = (
        df["measured_bell_state_fidelity"] - df["theoretical_bell_state_fidelity"]
    ).abs()
    df["signed_error"] = (
        df["measured_bell_state_fidelity"] - df["theoretical_bell_state_fidelity"]
    )

    errors = df["absolute_error"].to_numpy(dtype=float)
    measured = df["measured_bell_state_fidelity"].to_numpy(dtype=float)
    predicted = df["theoretical_bell_state_fidelity"].to_numpy(dtype=float)
    mae = float(np.mean(errors))
    rmse = float(np.sqrt(np.mean(np.square(errors))))
    max_abs_error = float(np.max(errors))
    bias = float(np.mean(measured - predicted))
    zero_wait = df.loc[np.isclose(df["normalized_wait"], 0), "absolute_error"]

    output_csv = out_dir / "theoretical_vs_simulated.csv"
    df.to_csv(output_csv, index=False, float_format="%.12g")

    # Plot against normalized storage time; all coherence settings should
    # collapse onto the same curve under the stated identical-channel model.
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    ax.scatter(df["normalized_wait"], df["measured_bell_state_fidelity"],
               alpha=0.8, label="SeQUeNCe measurements")
    x = np.linspace(0, float(df["normalized_wait"].max()), 300)
    f0 = float(df["initial_fidelity"].iloc[0])
    y = 0.25 + (f0 - 0.25) * np.exp(-(8.0 / 3.0) * x)
    ax.plot(x, y, linewidth=2, label="Analytical prediction")
    ax.set_xlabel("Normalized storage time, t/T")
    ax.set_ylabel(r"$\Phi^+$ Bell-state probability")
    ax.set_title("SeQUeNCe memory decoherence: theory vs simulation")
    ax.set_ylim(0.20, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    comparison_plot = out_dir / "fidelity_comparison.png"
    fig.savefig(comparison_plot, dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    ax.scatter(df["normalized_wait"], df["absolute_error"], alpha=0.8)
    ax.set_xlabel("Normalized storage time, t/T")
    ax.set_ylabel("Absolute fidelity error")
    ax.set_title("Analytical–SeQUeNCe fidelity deviation")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    error_plot = out_dir / "fidelity_error_analysis.png"
    fig.savefig(error_plot, dpi=220)
    plt.close(fig)

    summary = {
        "input_csv": str(input_path),
        "number_of_measurements": int(len(df)),
        "coherence_times_ms": sorted(df["coherence_ms"].unique().tolist()),
        "normalized_wait_values": sorted(df["normalized_wait"].unique().tolist()),
        "initial_fidelity_values": sorted(df["initial_fidelity"].unique().tolist()),
        "analytical_model": "F(t)=1/4+(F0-1/4)*exp[-8t/(3T)]",
        "assumptions": [
            "two identical local memory channels",
            "isotropic Pauli error fractions [1/3, 1/3, 1/3]",
            "decoherence rate equals inverse coherence time",
            "initial Bell-diagonal state [F0,(1-F0)/3,(1-F0)/3,(1-F0)/3]",
        ],
        "mae": mae,
        "rmse": rmse,
        "maximum_absolute_error": max_abs_error,
        "mean_signed_error_simulation_minus_theory": bias,
        "maximum_zero_wait_absolute_error": float(zero_wait.max()) if len(zero_wait) else None,
        "scope": "component-level analytical consistency check; not repeater-network validation",
    }
    (out_dir / "validation_metrics.json").write_text(json.dumps(summary, indent=2) + "\n")

    report = f"""# SeQUeNCe memory-decoherence analytical comparison

## Scope

This is a component-level comparison of the controlled Bell-diagonal memory experiment. It does not validate entanglement generation, heralding, routing, entanglement swapping, or a multi-link repeater network.

## Analytical model

For two identical local memories with isotropic Pauli error fractions `[1/3, 1/3, 1/3]`, initial Bell-diagonal probabilities `[F0, (1-F0)/3, (1-F0)/3, (1-F0)/3]`, and decoherence rate `1/T`, the predicted Phi+ component is:

`F_theory(t) = 1/4 + (F0 - 1/4) exp(-8 t / (3 T))`.

Here `t` is storage time and `T` is coherence time. The rate mapping must be checked against the installed SeQUeNCe version before this result is treated as definitive.

## Results

- Measurements: **{len(df)}**
- MAE: **{mae:.12g}**
- RMSE: **{rmse:.12g}**
- Maximum absolute error: **{max_abs_error:.12g}**
- Mean signed error (simulation − theory): **{bias:.12g}**
- Maximum zero-wait absolute error: **{summary['maximum_zero_wait_absolute_error']}**

## Interpretation

These metrics quantify agreement between the observed component-level outputs and the stated analytical model. Agreement is an implementation-consistency check, not independent experimental validation of a physical memory or of a complete quantum network.

## Files

- `theoretical_vs_simulated.csv`
- `fidelity_comparison.png`
- `fidelity_error_analysis.png`
- `validation_metrics.json`
"""
    (out_dir / "validation_report.md").write_text(report)

    print(f"Measurements analysed: {len(df)}")
    print(f"MAE: {mae:.12g}")
    print(f"RMSE: {rmse:.12g}")
    print(f"Maximum absolute error: {max_abs_error:.12g}")
    print(f"Mean signed error (simulation - theory): {bias:.12g}")
    print(f"Outputs written to: {out_dir}")


if __name__ == "__main__":
    main()