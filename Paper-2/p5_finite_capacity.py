#!/usr/bin/env python3
"""P5: request-consistent finite-capacity admission under Poisson arrivals.

Each admitted request receives one coherent per-request physical outcome:
link generation times -> storage ages -> fidelity -> retrieval/swap outcomes ->
latency/qualification. The same request's latency determines slot occupancy.
The resource abstraction is one logical reservation on every elementary link
for the full request service interval (a path-level M/G/c/c loss system).
"""
from __future__ import annotations

import argparse
import heapq
import json
import platform
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy

from common import (RepeaterConfig, confidence_interval, end_to_end_fidelity,
                    erlang_b, expected_max_geometric, fidelity_from_ages)


def evaluate_one_request(rng: np.random.Generator, cfg: RepeaterConfig) -> dict:
    """Draw one admitted request's entire service and quality outcome."""
    n = cfg.n_links
    rounds = rng.geometric(np.asarray(cfg.q_per_mode), size=n)
    last_round = int(np.max(rounds))
    ages_s = (last_round - rounds) * cfg.attempt_time_s
    link_f = fidelity_from_ages(ages_s.reshape(1, -1), cfg)
    f_end = float(end_to_end_fidelity(link_f, cfg)[0])

    read_ok = bool(np.all(rng.random(n) < cfg.read_efficiency))
    swap_ok = bool(np.all(rng.random(n - 1) < cfg.swap_success_probability))
    latency_s = last_round * cfg.attempt_time_s + (n - 1) * cfg.swap_stage_time_s
    qualifies = read_ok and swap_ok and f_end >= cfg.fidelity_threshold and latency_s <= cfg.deadline_s

    return {
        "service_time_s": float(latency_s),
        "latency_s": float(latency_s),
        "last_generation_round": last_round,
        "mean_storage_age_s": float(np.mean(ages_s)),
        "end_to_end_fidelity": f_end,
        "read_success": read_ok,
        "swap_success": swap_ok,
        "deadline_pass": bool(latency_s <= cfg.deadline_s),
        "fidelity_pass": bool(f_end >= cfg.fidelity_threshold),
        "qualified": bool(qualifies),
    }


def run_replication(*, capacity: int, arrival_rate: float, arrivals: int,
                    seed: int, cfg: RepeaterConfig) -> dict:
    """Run one finite-capacity loss-system replication and drain active jobs.

    Per-request physical marks are sampled in vectorized arrays before the
    admission loop. A blocked request's unused mark is simply discarded. For
    every admitted request, its own mark determines both its service duration
    and its qualification outcome.
    """
    rng = np.random.default_rng(seed)
    interarrivals = rng.exponential(1.0 / arrival_rate, size=arrivals)
    arrival_times = np.cumsum(interarrivals)

    # Draw one internally consistent physical outcome per offered request.
    q = np.asarray(cfg.q_per_mode, dtype=float)
    rounds = rng.geometric(q, size=(arrivals, cfg.n_links))
    last_rounds = rounds.max(axis=1)
    ages_s = (last_rounds[:, None] - rounds) * cfg.attempt_time_s
    link_f = fidelity_from_ages(ages_s, cfg)
    f_end = end_to_end_fidelity(link_f, cfg)
    read_ok = np.all(rng.random((arrivals, cfg.n_links)) < cfg.read_efficiency, axis=1)
    swap_ok = np.all(rng.random((arrivals, cfg.n_links - 1)) < cfg.swap_success_probability, axis=1)
    latency_s = last_rounds * cfg.attempt_time_s + (cfg.n_links - 1) * cfg.swap_stage_time_s
    qualifies = read_ok & swap_ok & (f_end >= cfg.fidelity_threshold) & (latency_s <= cfg.deadline_s)
    mean_age_ms = np.mean(ages_s, axis=1) * 1000.0

    # Heap entries: (service completion time, sequence number, request index).
    active: list[tuple[float, int, int]] = []
    seq = 0
    blocked = admitted = qualified = 0
    sum_service = sum_fidelity = sum_age = 0.0
    elapsed_completion_time = 0.0

    for i, arrival_t in enumerate(arrival_times):
        while active and active[0][0] <= arrival_t:
            completion_t, _, request_index = heapq.heappop(active)
            qualified += int(qualifies[request_index])
            elapsed_completion_time = max(elapsed_completion_time, completion_t)

        if len(active) >= capacity:
            blocked += 1
            continue

        admitted += 1
        sum_service += float(latency_s[i])
        sum_fidelity += float(f_end[i])
        sum_age += float(mean_age_ms[i])
        completion_t = float(arrival_t + latency_s[i])
        heapq.heappush(active, (completion_t, seq, i))
        seq += 1

    while active:
        completion_t, _, request_index = heapq.heappop(active)
        qualified += int(qualifies[request_index])
        elapsed_completion_time = max(elapsed_completion_time, completion_t)

    elapsed_s = float(elapsed_completion_time)
    if elapsed_s <= 0:
        raise RuntimeError("Non-positive simulated observation interval.")

    return {
        "capacity_slots_per_link": capacity,
        "arrival_rate_per_s": arrival_rate,
        "arrivals": arrivals,
        "seed": seed,
        "blocked": blocked,
        "admitted": admitted,
        "completed": admitted,
        "qualified": qualified,
        "blocking_probability": blocked / arrivals,
        "admission_probability": admitted / arrivals,
        "qualified_fraction_all_arrivals": qualified / arrivals,
        "qualified_fraction_admitted": qualified / admitted if admitted else 0.0,
        "qualified_throughput_per_s": qualified / elapsed_s,
        "elapsed_simulation_s": elapsed_s,
        "mean_service_time_ms": 1000 * sum_service / admitted if admitted else float("nan"),
        "mean_end_to_end_fidelity_admitted": sum_fidelity / admitted if admitted else float("nan"),
        "mean_storage_age_ms_admitted": sum_age / admitted if admitted else float("nan"),
    }


def aggregate_replications(rep_df: pd.DataFrame, cfg: RepeaterConfig) -> pd.DataFrame:
    rows = []
    for (capacity, rate), group in rep_df.groupby(["capacity_slots_per_link", "arrival_rate_per_s"]):
        m_block, lo_block, hi_block = confidence_interval(group["blocking_probability"])
        m_admit, lo_admit, hi_admit = confidence_interval(group["admission_probability"])
        m_tp, lo_tp, hi_tp = confidence_interval(group["qualified_throughput_per_s"])
        m_qfrac, lo_qfrac, hi_qfrac = confidence_interval(group["qualified_fraction_all_arrivals"])
        # Clamp t-based intervals for bounded probabilities to their parameter space.
        lo_block, hi_block = max(0.0, lo_block), min(1.0, hi_block)
        lo_admit, hi_admit = max(0.0, lo_admit), min(1.0, hi_admit)
        lo_qfrac, hi_qfrac = max(0.0, lo_qfrac), min(1.0, hi_qfrac)
        q = np.asarray(cfg.q_per_mode)
        theoretical_service_ms = 1000 * (expected_max_geometric(q) * cfg.attempt_time_s
                                         + (cfg.n_links - 1) * cfg.swap_stage_time_s)
        offered_load = rate * theoretical_service_ms / 1000
        rows.append({
            "capacity_slots_per_link": int(capacity),
            "arrival_rate_per_s": int(rate),
            "replications": len(group),
            "arrivals_per_replication": int(group["arrivals"].iloc[0]),
            "total_arrivals": int(group["arrivals"].sum()),
            "mean_service_time_theoretical_ms": theoretical_service_ms,
            "offered_load_erlangs": offered_load,
            "blocking_mean": m_block, "blocking_ci95_low": lo_block, "blocking_ci95_high": hi_block,
            "erlang_b_blocking": erlang_b(int(capacity), offered_load),
            "blocking_abs_error_vs_erlang_b": abs(m_block - erlang_b(int(capacity), offered_load)),
            "admission_probability_mean": m_admit, "admission_ci95_low": lo_admit, "admission_ci95_high": hi_admit,
            "qualified_fraction_all_arrivals_mean": m_qfrac,
            "qualified_fraction_ci95_low": lo_qfrac, "qualified_fraction_ci95_high": hi_qfrac,
            "qualified_throughput_mean_per_s": m_tp,
            "qualified_throughput_ci95_low_per_s": lo_tp,
            "qualified_throughput_ci95_high_per_s": hi_tp,
        })
    return pd.DataFrame(rows).sort_values(["capacity_slots_per_link", "arrival_rate_per_s"])


def make_figures(summary: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for idx, (cap, g) in enumerate(summary.groupby("capacity_slots_per_link")):
        g = g.sort_values("arrival_rate_per_s")
        line, = ax.plot(g["arrival_rate_per_s"], g["blocking_mean"], marker="o", label=f"{cap} slots")
        ax.plot(g["arrival_rate_per_s"], g["erlang_b_blocking"], linestyle="--",
                color=line.get_color(), alpha=0.8,
                label="Erlang-B reference (dashed)" if idx == 0 else None)
    ax.set_xlabel("Poisson arrival rate (requests/s)")
    ax.set_ylabel("Blocking probability")
    ax.set_title("P5: simulated blocking and Erlang-B reference")
    ax.grid(True, alpha=0.25); ax.legend(); fig.tight_layout()
    fig.savefig(out_dir / "p5_blocking_erlang_b.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for cap, g in summary.groupby("capacity_slots_per_link"):
        g = g.sort_values("arrival_rate_per_s")
        ax.errorbar(g["arrival_rate_per_s"], g["qualified_throughput_mean_per_s"],
                    yerr=[g["qualified_throughput_mean_per_s"] - g["qualified_throughput_ci95_low_per_s"],
                          g["qualified_throughput_ci95_high_per_s"] - g["qualified_throughput_mean_per_s"]],
                    marker="o", capsize=3, label=f"{cap} slots")
    ax.set_xlabel("Poisson arrival rate (requests/s)")
    ax.set_ylabel("Qualified deliveries/s")
    ax.set_title("P5: request-consistent qualified throughput")
    ax.grid(True, alpha=0.25); ax.legend(); fig.tight_layout()
    fig.savefig(out_dir / "p5_qualified_throughput.png", dpi=180); plt.close(fig)


def run_experiment(*, capacities=(1, 2, 4, 8), arrival_rates=(25, 100, 250),
                   arrivals_per_replication=20_000, replications=12,
                   seed=20261130, out_dir="results/p5", figures_dir="figures/p5") -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg = RepeaterConfig(q_per_mode=(0.19, 0.19, 0.19))
    cfg.validate()
    rows = []
    scenario = 0
    for capacity in capacities:
        for rate in arrival_rates:
            for rep in range(replications):
                run_seed = seed + scenario * 100_000 + rep
                rows.append(run_replication(capacity=capacity, arrival_rate=rate,
                                             arrivals=arrivals_per_replication,
                                             seed=run_seed, cfg=cfg))
            scenario += 1
    rep_df = pd.DataFrame(rows)
    summary = aggregate_replications(rep_df, cfg)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    rep_df.to_csv(out / "p5_replication_results.csv", index=False)
    summary.to_csv(out / "p5_summary_results.csv", index=False)
    metadata = {
        "experiment": "P5 request-consistent finite-capacity path admission",
        "status": "new corrected simulation implementation; not a reproduction of the prior P5 CSV",
        "seed_base": seed,
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "pandas": pd.__version__, "scipy": scipy.__version__},
        "capacities_slots_per_link": list(capacities),
        "arrival_rates_per_s": list(arrival_rates),
        "arrivals_per_replication": arrivals_per_replication,
        "replications_per_setting": replications,
        "total_arrivals_all_settings": len(capacities) * len(arrival_rates) * arrivals_per_replication * replications,
        "service_model": "Each admitted request receives its own generation times, ages, fidelity, retrieval/swap outcomes and latency; this same latency controls reservation duration.",
        "capacity_model": "Path-level M/G/c/c abstraction: each request reserves one logical slot on each elementary link for the request service interval.",
        "erlang_b_scope": "Analytical M/G/c/c blocking reference under Poisson arrivals, independent service times and no waiting room; not validation of detailed physical memory scheduling.",
        "config": cfg.as_dict(),
    }
    (out / "p5_run_metadata.json").write_text(json.dumps(metadata, indent=2))
    make_figures(summary, Path(figures_dir))
    return rep_df, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arrivals", type=int, default=20_000)
    parser.add_argument("--replications", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--out", default="results/p5")
    parser.add_argument("--figures", default="figures/p5")
    args = parser.parse_args()
    rep_df, summary = run_experiment(arrivals_per_replication=args.arrivals,
                                     replications=args.replications, seed=args.seed,
                                     out_dir=args.out, figures_dir=args.figures)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()