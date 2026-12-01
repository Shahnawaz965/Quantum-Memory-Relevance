#!/usr/bin/env python3
"""P6: crosstalk-constrained usable multimode capacity and allocation.

Important scope:
- The published Wei et al. (Optics Letters, 2026) paper reports usable-mode/TBP
  ratios of approximately 0.827, 0.628 and 0.399 at memory-mode fidelity thresholds
  0.90, 0.95 and 0.99 for unit intrinsic fidelity and zero timing jitter.
- This first-stage code uses those reported points as a conservative integer
  capacity ceiling (floor(TBP * ratio)). It does NOT reimplement their Gaussian
  crosstalk model or their timing-jitter formula.
- Assigned usable modes are treated as independent parallel generation attempts.
  Residual cross-mode correlations are not simulated in this abstraction.
- P6 is a network-level sensitivity experiment pending a traceable device profile.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import platform
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy

from common import RepeaterConfig, confidence_interval, end_to_end_fidelity, fidelity_from_ages

# Directly transcribed approximate points reported by Wei et al., zero timing jitter,
# unit intrinsic fidelity. Only interpolate inside the reported threshold range.
PUBLISHED_USABLE_MODE_FRACTIONS = {0.90: 0.827, 0.95: 0.628, 0.99: 0.399}


def usable_mode_fraction(memory_fidelity_threshold: float) -> float:
    """Return published usable-mode/TBP fraction, linearly interpolated between points."""
    keys = np.array(sorted(PUBLISHED_USABLE_MODE_FRACTIONS), dtype=float)
    if not keys[0] <= memory_fidelity_threshold <= keys[-1]:
        raise ValueError(f"memory_fidelity_threshold must be in [{keys[0]}, {keys[-1]}].")
    vals = np.array([PUBLISHED_USABLE_MODE_FRACTIONS[float(k)] for k in keys])
    return float(np.interp(memory_fidelity_threshold, keys, vals))


def usable_capacity(nominal_tbp: int, memory_fidelity_threshold: float) -> int:
    """Integer usable-mode ceiling obtained by flooring the published ratio."""
    if nominal_tbp < 1:
        raise ValueError("nominal_tbp must be >= 1")
    return int(math.floor(nominal_tbp * usable_mode_fraction(memory_fidelity_threshold)))


def integer_allocations(total_modes: int, n_links: int, per_link_cap: int):
    """Enumerate positive integer allocations summing to total_modes under caps."""
    def rec(prefix: tuple[int, ...], left: int):
        idx = len(prefix)
        remaining_links = n_links - idx
        if remaining_links == 1:
            if 1 <= left <= per_link_cap:
                yield prefix + (left,)
            return
        min_rest = remaining_links - 1
        low = max(1, left - (remaining_links - 1) * per_link_cap)
        high = min(per_link_cap, left - min_rest)
        for value in range(low, high + 1):
            yield from rec(prefix + (value,), left - value)
    yield from rec(tuple(), total_modes)


def uniform_allocation(total_modes: int, n_links: int, per_link_cap: int) -> tuple[int, ...]:
    """As-even-as-possible positive integer allocation."""
    base, remainder = divmod(total_modes, n_links)
    allocation = [base + (1 if i < remainder else 0) for i in range(n_links)]
    if min(allocation) < 1 or max(allocation) > per_link_cap:
        raise ValueError("Uniform allocation is infeasible under this mode budget/cap.")
    return tuple(allocation)


def bottleneck_greedy_allocation(total_modes: int, q_per_mode: tuple[float, ...],
                                 per_link_cap: int) -> tuple[int, ...]:
    """Greedy heuristic: give the next mode to the link with lowest q_eff."""
    m = np.ones(len(q_per_mode), dtype=int)
    if total_modes < len(m) or total_modes > len(m) * per_link_cap:
        raise ValueError("Infeasible total mode budget.")
    while int(m.sum()) < total_modes:
        q_eff = 1.0 - np.power(1.0 - np.asarray(q_per_mode), m)
        eligible = np.flatnonzero(m < per_link_cap)
        idx = int(eligible[np.argmin(q_eff[eligible])])
        m[idx] += 1
    return tuple(int(x) for x in m)


def make_common_random_numbers(n_trials: int, n_links: int, seed: int) -> dict[str, np.ndarray]:
    """Pre-generate uniforms so competing allocations share random streams."""
    rng = np.random.default_rng(seed)
    return {
        "generation": rng.random((n_trials, n_links)),
        "read": rng.random((n_trials, n_links)),
        "swap": rng.random((n_trials, n_links - 1)),
    }


def evaluate_allocation(allocation: tuple[int, ...], cfg: RepeaterConfig,
                        uniforms: dict[str, np.ndarray]) -> dict:
    """Vectorized request-level simulation for one allocation."""
    if len(allocation) != cfg.n_links or any(m < 1 for m in allocation):
        raise ValueError("Allocation must assign >=1 mode to every link.")
    q_mode = np.asarray(cfg.q_per_mode, dtype=float)
    mode_counts = np.asarray(allocation, dtype=int)
    q_eff = 1.0 - np.power(1.0 - q_mode, mode_counts)

    u_gen = uniforms["generation"]
    rounds = np.ceil(np.log1p(-u_gen) / np.log1p(-q_eff)).astype(np.int64)
    rounds = np.maximum(rounds, 1)
    n_max = rounds.max(axis=1)
    ages_s = (n_max[:, None] - rounds) * cfg.attempt_time_s
    link_f = fidelity_from_ages(ages_s, cfg)
    f_end = end_to_end_fidelity(link_f, cfg)

    read_ok = np.all(uniforms["read"] < cfg.read_efficiency, axis=1)
    swap_ok = np.all(uniforms["swap"] < cfg.swap_success_probability, axis=1)
    latency_s = n_max * cfg.attempt_time_s + (cfg.n_links - 1) * cfg.swap_stage_time_s
    qualified = (read_ok & swap_ok & (f_end >= cfg.fidelity_threshold) & (latency_s <= cfg.deadline_s))
    total_elapsed = float(np.sum(latency_s))
    return {
        "allocation": tuple(int(x) for x in allocation),
        "q_effective": tuple(float(x) for x in q_eff),
        "trials": int(len(latency_s)),
        "qualified_deliveries": int(np.count_nonzero(qualified)),
        "qualified_fraction": float(np.mean(qualified)),
        "AQMY_per_s": float(np.count_nonzero(qualified) / total_elapsed),
        "mean_end_to_end_fidelity": float(np.mean(f_end)),
        "fidelity_qualified_fraction": float(np.mean(f_end >= cfg.fidelity_threshold)),
        "mean_latency_ms": float(np.mean(latency_s) * 1000),
        "mean_storage_age_ms": float(np.mean(ages_s) * 1000),
        "read_success_fraction": float(np.mean(read_ok)),
        "swap_success_fraction": float(np.mean(swap_ok)),
    }


def batch_rate_ci(allocation: tuple[int, ...], cfg: RepeaterConfig, *,
                  n_trials: int, batches: int, seed: int) -> dict:
    if n_trials % batches:
        raise ValueError("n_trials must be divisible by batches")
    per_batch = n_trials // batches
    rates, quals, fidelities = [], [], []
    for b in range(batches):
        u = make_common_random_numbers(per_batch, cfg.n_links, seed + b)
        out = evaluate_allocation(allocation, cfg, u)
        rates.append(out["AQMY_per_s"])
        quals.append(out["qualified_fraction"])
        fidelities.append(out["mean_end_to_end_fidelity"])
    rate_mean, rate_lo, rate_hi = confidence_interval(rates)
    q_mean, q_lo, q_hi = confidence_interval(quals)
    f_mean, f_lo, f_hi = confidence_interval(fidelities)
    return {
        "allocation": list(allocation),
        "validation_trials": n_trials,
        "batches": batches,
        "AQMY_mean_per_s": rate_mean,
        "AQMY_ci95_low_per_s": rate_lo,
        "AQMY_ci95_high_per_s": rate_hi,
        "qualified_fraction_mean": q_mean,
        "qualified_fraction_ci95_low": q_lo,
        "qualified_fraction_ci95_high": q_hi,
        "mean_fidelity_mean": f_mean,
        "mean_fidelity_ci95_low": f_lo,
        "mean_fidelity_ci95_high": f_hi,
    }


def run_experiment(*, nominal_tbp_per_link=24, budget_fractions=(0.25, 0.50, 0.75),
                   memory_fidelity_thresholds=(0.90, 0.95, 0.99),
                   screen_trials=30_000, validation_trials=200_000, batches=20,
                   seed=20261130, out_dir="results/p6", figures_dir="figures/p6") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Screen feasible integer allocations, then validate selected policies independently."""
    # This P6 scenario uses the severe fixed-mean heterogeneous profile from P1.
    # q values are effective per-mode stored-link probabilities (p_i * eta_w,i).
    cfg = RepeaterConfig(
        q_per_mode=(0.04, 0.19, 0.34),
        initial_fidelity=0.99,
        coherence_time_s=(0.050, 0.050, 0.050),
        attempt_time_s=1e-3,
        read_efficiency=0.95,
        swap_success_probability=0.98,
        swap_visibility_retention=0.995,
        swap_stage_time_s=0.3e-3,
        fidelity_threshold=0.90,
        deadline_s=0.100,
    )
    cfg.validate()
    screening_rows, validation_rows = [], []
    scenario_index = 0

    for f_mem in memory_fidelity_thresholds:
        fraction = usable_mode_fraction(float(f_mem))
        per_link_cap = usable_capacity(nominal_tbp_per_link, float(f_mem))
        aggregate_usable_capacity = cfg.n_links * per_link_cap
        for budget_fraction in budget_fractions:
            if not 0 < budget_fraction <= 1:
                raise ValueError("Each budget fraction must be in (0, 1].")
            total_budget = max(cfg.n_links, int(math.floor(budget_fraction * aggregate_usable_capacity)))
            if total_budget > aggregate_usable_capacity:
                raise ValueError("Derived mode budget exceeds aggregate usable capacity.")
            candidates = list(integer_allocations(total_budget, cfg.n_links, per_link_cap))
            if not candidates:
                raise ValueError("No feasible allocations for this P6 setting.")

            # Common random numbers reduce noise when ranking candidate allocations.
            screen_u = make_common_random_numbers(screen_trials, cfg.n_links,
                                                  seed + 10_000_000 + scenario_index)
            scored = []
            for allocation in candidates:
                score = evaluate_allocation(allocation, cfg, screen_u)
                scored.append(score)
                screening_rows.append({
                    "memory_fidelity_threshold": float(f_mem),
                    "published_usable_fraction": fraction,
                    "nominal_TBP_per_link": nominal_tbp_per_link,
                    "per_link_usable_cap": per_link_cap,
                    "aggregate_usable_capacity": aggregate_usable_capacity,
                    "budget_fraction_of_usable_capacity": budget_fraction,
                    "total_mode_budget": total_budget,
                    "allocation": "-".join(map(str, allocation)),
                    "screen_trials": screen_trials,
                    "screen_AQMY_per_s": score["AQMY_per_s"],
                    "screen_qualified_fraction": score["qualified_fraction"],
                    "screen_mean_fidelity": score["mean_end_to_end_fidelity"],
                })

            optimal = max(scored, key=lambda x: x["AQMY_per_s"])["allocation"]
            uniform = uniform_allocation(total_budget, cfg.n_links, per_link_cap)
            greedy = bottleneck_greedy_allocation(total_budget, cfg.q_per_mode, per_link_cap)
            policy_allocations = {
                "uniform": uniform,
                "weak-link-greedy": greedy,
                "screened-AQMY-optimal": optimal,
            }
            for policy, allocation in policy_allocations.items():
                validation = batch_rate_ci(
                    allocation, cfg, n_trials=validation_trials, batches=batches,
                    seed=seed + 20_000_000 + scenario_index * 100 + list(policy_allocations).index(policy) * 10,
                )
                validation_rows.append({
                    "memory_fidelity_threshold": float(f_mem),
                    "published_usable_fraction": fraction,
                    "nominal_TBP_per_link": nominal_tbp_per_link,
                    "per_link_usable_cap": per_link_cap,
                    "aggregate_usable_capacity": aggregate_usable_capacity,
                    "budget_fraction_of_usable_capacity": budget_fraction,
                    "total_mode_budget": total_budget,
                    "policy": policy,
                    **validation,
                    "q_per_mode": list(cfg.q_per_mode),
                    "q_effective": list(1.0 - np.power(1.0 - np.asarray(cfg.q_per_mode), np.asarray(allocation))),
                })
            scenario_index += 1

    screening_df = pd.DataFrame(screening_rows)
    validation_df = pd.DataFrame(validation_rows)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    screening_df.to_csv(out / "p6_allocation_screening.csv", index=False)
    validation_df.to_csv(out / "p6_allocation_validation.csv", index=False)
    metadata = {
        "experiment": "P6 crosstalk-constrained usable multimode allocation",
        "status": "first-stage network-level sensitivity model; no device profile; not a reimplementation of Wei et al. Gaussian crosstalk model",
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "pandas": pd.__version__, "scipy": scipy.__version__},
        "literature_input": {
            "reference": "S.-H. Wei et al., Optics Letters 51, 5770-5773 (2026), DOI 10.1364/OL.614273",
            "usable_mode_fraction_zero_jitter_unit_intrinsic_fidelity": PUBLISHED_USABLE_MODE_FRACTIONS,
            "interpolation": "linear only between published thresholds 0.90 and 0.99",
            "integer_capacity": "floor(nominal_TBP * usable_fraction)",
            "timing_jitter": "not implemented in this first-stage run",
        },
        "simulation_assumptions": {
            "nominal_TBP_per_link": nominal_tbp_per_link,
            "budget_fractions_of_aggregate_usable_capacity": list(budget_fractions),
            "derived_budgets_by_memory_fidelity_threshold": {
                str(float(fm)): {
                    "per_link_usable_cap": usable_capacity(nominal_tbp_per_link, float(fm)),
                    "aggregate_usable_capacity": cfg.n_links * usable_capacity(nominal_tbp_per_link, float(fm)),
                    "total_mode_budgets": [
                        max(cfg.n_links, int(math.floor(float(frac) * cfg.n_links * usable_capacity(nominal_tbp_per_link, float(fm)))))
                        for frac in budget_fractions
                    ],
                } for fm in memory_fidelity_thresholds
            },
            "memory_fidelity_thresholds": list(memory_fidelity_thresholds),
            "per_mode_effective_q_profile": list(cfg.q_per_mode),
            "mode_independence": "usable modes are treated as independent parallel generation attempts",
            "residual_crosstalk": "not simulated after the usable-mode capacity cap; this is a capacity-abstraction study",
            "application_fidelity_threshold": cfg.fidelity_threshold,
            "coherence_time_ms": [x * 1000 for x in cfg.coherence_time_s],
            "deadline_ms": cfg.deadline_s * 1000,
            "initial_fidelity": cfg.initial_fidelity,
            "read_efficiency": cfg.read_efficiency,
            "swap_success_probability": cfg.swap_success_probability,
        },
        "screening": {"trials_per_candidate": screen_trials, "random_seed_base": seed + 10_000_000},
        "independent_validation": {"trials_per_policy": validation_trials, "batches": batches,
                                   "random_seed_base": seed + 20_000_000},
        "interpretation": "The screened optimum is selected on separate Monte Carlo streams and evaluated on independent validation streams. Results are illustrative until a traceable device profile and timing-jitter/crosstalk matrix are supplied.",
    }
    (out / "p6_run_metadata.json").write_text(json.dumps(metadata, indent=2))
    make_figures(validation_df, Path(figures_dir))
    return screening_df, validation_df


def make_figures(validation_df: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for f_mem, group in validation_df.groupby("memory_fidelity_threshold"):
        fig, ax = plt.subplots(figsize=(7.5, 4.8))
        for policy, sub in group.groupby("policy"):
            sub = sub.sort_values("total_mode_budget")
            ax.errorbar(sub["total_mode_budget"], sub["AQMY_mean_per_s"],
                        yerr=[sub["AQMY_mean_per_s"] - sub["AQMY_ci95_low_per_s"],
                              sub["AQMY_ci95_high_per_s"] - sub["AQMY_mean_per_s"]],
                        marker="o", capsize=3, label=policy)
        ax.set_xlabel("Total usable mode budget across the three-link path")
        ax.set_ylabel("AQMY (qualified deliveries/s)")
        ax.set_title(f"P6: allocation policy, memory-mode fidelity threshold {f_mem:.2f}")
        ax.grid(True, alpha=0.25); ax.legend(); fig.tight_layout()
        fig.savefig(out_dir / f"p6_policy_fidelity_{int(round(f_mem*100))}.png", dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    summary = (validation_df.groupby(["memory_fidelity_threshold", "policy"], as_index=False)
               ["AQMY_mean_per_s"].mean())
    for policy, sub in summary.groupby("policy"):
        sub = sub.sort_values("memory_fidelity_threshold")
        ax.plot(sub["memory_fidelity_threshold"], sub["AQMY_mean_per_s"], marker="o", label=policy)
    ax.set_xlabel("Memory-mode fidelity threshold")
    ax.set_ylabel("Mean AQMY across tested mode budgets (1/s)")
    ax.set_title("P6: fidelity-constrained usable capacity and network yield")
    ax.grid(True, alpha=0.25); ax.legend(); fig.tight_layout()
    fig.savefig(out_dir / "p6_aqmy_vs_mode_fidelity_threshold.png", dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nominal-tbp-per-link", type=int, default=24)
    parser.add_argument("--screen-trials", type=int, default=30_000)
    parser.add_argument("--validation-trials", type=int, default=200_000)
    parser.add_argument("--batches", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--out", default="results/p6")
    parser.add_argument("--figures", default="figures/p6")
    args = parser.parse_args()
    screen, validation = run_experiment(
        nominal_tbp_per_link=args.nominal_tbp_per_link,
        screen_trials=args.screen_trials,
        validation_trials=args.validation_trials,
        batches=args.batches, seed=args.seed,
        out_dir=args.out, figures_dir=args.figures,
    )
    print("P6 validated allocation results:")
    print(validation[["memory_fidelity_threshold", "total_mode_budget", "policy", "allocation",
                      "AQMY_mean_per_s", "AQMY_ci95_low_per_s", "AQMY_ci95_high_per_s"]].to_string(index=False))


if __name__ == "__main__":
    main()