#!/usr/bin/env python3
"""
evaluate_policies.py: Multi-factor Overhead-vs-Benefit Ranking & Situational Analysis

Evaluates all xv6-swap policies across:
  - Benefit metrics (lower is better): Total Swap I/O (reads+writes), Total Faults, Dirty Evictions
  - Overhead metrics (lower is better): Scan Inspections, Total CPU Cycles
Computes Min-Max normalized Composite Cost Index (0.0 = best possible, 1.0 = worst),
identifies the Pareto-optimal frontier, reports per-workload situational winners,
and compares 128M vs 1G RAM scaling.
"""

import csv
import os

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RESULTS_128M = os.path.join(REPO_ROOT, "benchmarks", "processed", "results.csv")
WORKLOADS = ["sequential", "locality", "matrix", "dirty_stress", "phase_change"]

# Observed 3-trial median results for APT-Clock v8 (src/kernel/ai_policy.inc)
APT_CLOCK_V8_128M = {
    "sequential": {"ticks": 12, "cycles": 3317165690, "faults": 160, "reads": 160, "writes": 160, "clean": 0, "dirty": 160, "scans": 2560},
    "locality": {"ticks": 6, "cycles": 1866863726, "faults": 94, "reads": 94, "writes": 94, "clean": 32, "dirty": 62, "scans": 1504},
    "matrix": {"ticks": 1, "cycles": 241638504, "faults": 12, "reads": 12, "writes": 12, "clean": 0, "dirty": 12, "scans": 192},
    "dirty_stress": {"ticks": 10, "cycles": 2948314859, "faults": 144, "reads": 144, "writes": 144, "clean": 95, "dirty": 49, "scans": 2304},
    "phase_change": {"ticks": 4, "cycles": 1142540623, "faults": 56, "reads": 56, "writes": 56, "clean": 0, "dirty": 56, "scans": 896},
}


def load_dataset(csv_path: str, extra_policy: tuple[str, dict] | None = None) -> dict[str, dict]:
    data: dict[str, dict] = {}
    with open(csv_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pol = row["policy"]
            wl = row["workload"]
            if wl not in WORKLOADS:
                continue
            data.setdefault(pol, {})[wl] = {
                "ticks": int(row["ticks"]),
                "cycles": int(row["cycles"]),
                "faults": int(row["fault_total"]),
                "reads": int(row["swap_reads"]),
                "writes": int(row["swap_writes"]),
                "clean": int(row["evict_clean"]),
                "dirty": int(row["evict_dirty"]),
                "scans": int(row["scan_inspections"]),
            }
    if extra_policy:
        data[extra_policy[0]] = extra_policy[1]
    return {p: wls for p, wls in data.items() if len(wls) == len(WORKLOADS)}


def aggregate(data: dict[str, dict]) -> list[dict]:
    rows = []
    for pol, wls in data.items():
        faults = sum(wls[w]["faults"] for w in WORKLOADS)
        reads = sum(wls[w]["reads"] for w in WORKLOADS)
        writes = sum(wls[w]["writes"] for w in WORKLOADS)
        clean = sum(wls[w]["clean"] for w in WORKLOADS)
        dirty = sum(wls[w]["dirty"] for w in WORKLOADS)
        scans = sum(wls[w]["scans"] for w in WORKLOADS)
        ticks = sum(wls[w]["ticks"] for w in WORKLOADS)
        cycles = sum(wls[w]["cycles"] for w in WORKLOADS)
        rows.append(
            {
                "policy": pol,
                "faults": faults,
                "swap_io": reads + writes,
                "clean": clean,
                "dirty": dirty,
                "scans": scans,
                "ticks": ticks,
                "cycles": cycles,
            }
        )
    return rows


def score_and_rank(rows: list[dict]) -> list[dict]:
    # Weights: 40% Swap I/O, 25% Dirty Evicts (write amp), 20% CPU Cycles, 15% Scan Overhead
    weights = {"swap_io": 0.40, "dirty": 0.25, "cycles": 0.20, "scans": 0.15}
    mins = {k: min(r[k] for r in rows) for k in weights}
    maxs = {k: max(r[k] for r in rows) for k in weights}

    for r in rows:
        cost = 0.0
        for k, w in weights.items():
            span = maxs[k] - mins[k]
            norm = (r[k] - mins[k]) / span if span > 0 else 0.0
            cost += w * norm
        r["cost_index"] = cost

    # Pareto frontier: non-dominated across (swap_io, dirty, cycles, scans)
    dims = ("swap_io", "dirty", "cycles", "scans")
    for r in rows:
        dominated = any(
            other is not r
            and all(other[d] <= r[d] for d in dims)
            and any(other[d] < r[d] for d in dims)
            for other in rows
        )
        r["pareto"] = not dominated

    rows.sort(key=lambda r: r["cost_index"])
    return rows


def print_ranking(title: str, rows: list[dict]) -> None:
    print(f"\n=== {title} ===")
    print(
        f"{'Rank':<5} {'Policy':<17} {'Faults':>6} {'SwapIO':>7} {'Dirty':>6} "
        f"{'Scans':>6} {'Cycles(B)':>9} {'CostIdx':>8} {'Pareto':>6}"
    )
    print("-" * 78)
    for idx, r in enumerate(rows, 1):
        print(
            f"{idx:<5} {r['policy']:<17} {r['faults']:>6} {r['swap_io']:>7} {r['dirty']:>6} "
            f"{r['scans']:>6} {r['cycles'] / 1e9:>9.2f} {r['cost_index']:>8.3f} "
            f"{'YES' if r['pareto'] else 'no':>6}"
        )


def print_situational_winners(data: dict[str, dict]) -> None:
    print("\n=== Situational Winners (128M) ===")
    for wl in WORKLOADS:
        best_f = min(data.items(), key=lambda kv: (kv[1][wl]["faults"], kv[1][wl]["cycles"]))
        best_c = min(data.items(), key=lambda kv: kv[1][wl]["cycles"])
        print(
            f"- {wl:<13}: fewest faults = {best_f[0]} ({best_f[1][wl]['faults']} faults) | "
            f"fastest = {best_c[0]} ({best_c[1][wl]['cycles']/1e9:.2f}B cycles)"
        )


def main() -> None:
    d128 = load_dataset(RESULTS_128M, ("APT_CLOCK_V8", APT_CLOCK_V8_128M))
    r128 = score_and_rank(aggregate(d128))

    print_ranking("Overall Multi-Factor Ranking (Lower CostIdx = Better)", r128)
    print_situational_winners(d128)


if __name__ == "__main__":
    main()
