# Whole-Experiment Ablation Study (All 9 Policies)

**Dataset:** [benchmarks/processed/ablation_all_policies.csv](../../benchmarks/processed/ablation_all_policies.csv)  
**Environment:** QEMU `qemu-system-riscv64` (`128M`, 3 SMP cores, `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`, 3 trials/workload reporting median)  
**Evaluation Script:** [scripts/evaluate_policies.py](../../scripts/evaluate_policies.py)

---

## 1. Unified 9-Policy Results & Multi-Factor Ranking

All 9 policies were rebuilt and benchmarked back-to-back under identical conditions:

| Rank | Policy | Faults | Swap I/O | Clean Evict | Dirty Evict | Scans | Ticks | Cycles (B) | CostIdx | Pareto |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| **1** | **CAR_2Q** | 467 | 934 | 137 | **330** | 4,335 | 36 | 10.20 | **0.104** | **YES** |
| **2** | **APT_CLOCK_V9** | **466** | **932** | 127 | 339 | 7,456 | 37 | 10.33 | **0.217** | **YES** |
| **3** | **DYNAMIC_BIAS** | 474 | 948 | **139** | 335 | 7,584 | 37 | 10.26 | 0.242 | no |
| **4** | **ADAPTIVE_CLOCK** | 474 | 948 | 129 | 345 | 7,584 | 36 | **10.05** | 0.253 | **YES** |
| **5** | **TIMER_AGING** | 474 | 948 | 129 | 345 | 7,584 | 36 | 10.14 | 0.267 | no |
| **6** | **FREQ_AGING** | 474 | 948 | 129 | 345 | 7,584 | 37 | 10.27 | 0.287 | no |
| **7** | **CLOCK** | 517 | 1,034 | 134 | 383 | 1,108 | 39 | 10.75 | 0.663 | **YES** |
| **8** | **FIFO** | 530 | 1,060 | 141 | 389 | **530** | 40 | 11.34 | 0.850 | **YES** |
| **9** | **ENHANCED_CLOCK** | 519 | 1,038 | 139 | 380 | 8,132 | 40 | 11.31 | 0.889 | no |

---

## 2. Cross-Policy Mechanism Ablation Ladder

Comparing each policy against its immediate architectural predecessor isolates the causal effect of every OS mechanism:

| Mechanism Added (From → To) | Δ Faults | Δ Swap I/O | Δ Dirty Evict | Δ Scans | Δ Cycles (B) | Verdict |
|---|---:|---:|---:|---:|---:|---|
| **+ 1-bit `PTE_A`** (`FIFO` → `CLOCK`) | **-13** | **-26** | -6 | +578 | **-0.59** | Clear win across faults & latency. |
| **+ 4-Class `(A, D)`** (`CLOCK` → `ENHANCED_CLOCK`) | +2 | +4 | -3 | **+7,024** | +0.56 | Scan overhead (7.3×) outweighs -3 dirty evicts (`CostIdx` 0.663 → 0.889). |
| **+ 8-bit Decaying History + Static Bias** (`CLOCK` → `ADAPTIVE_CLOCK`) | **-43** | **-86** | **-38** | +6,476 | **-0.70** | **Largest single-step improvement** (`CostIdx` 0.663 → 0.253). |
| **+ 4-bit Frequency Counter** (`ADAPTIVE_CLOCK` → `FREQ_AGING`) | 0 | 0 | 0 | 0 | +0.22 | No fault/dirty gain at `N=16`; adds cycle overhead. |
| **+ Fault-Velocity Dirty Bias** (`ADAPTIVE_CLOCK` → `DYNAMIC_BIAS`) | 0 | 0 | **-10** | 0 | +0.21 | Effectively suppresses dirty writebacks (+10 clean evicts). |
| **+ Timer-Interrupt Aging** (`ADAPTIVE_CLOCK` → `TIMER_AGING`) | 0 | 0 | 0 | 0 | +0.09 | Equivalent faults; decouples `PTE_A` clearing into timer tick. |
| **+ Dual-List `T1/T2` Probation** (`ADAPTIVE_CLOCK` → `CAR_2Q`) | **-7** | **-14** | **-15** | **-3,249** | +0.15 | **Best overall mechanism** (`CostIdx` 0.253 → **0.104**; -42.8% scans). |
| **+ Hybrid Timer + Stale-`T2` Demotion + Clean Bias** (`CAR_2Q` → `APT_CLOCK_V9`) | **-1** | **-2** | +9 | +3,121 | +0.13 | Lowest total faults (**466**), at the cost of full-list scans. |

---

## 3. Internal Component Ablation of `APT-Clock`

Disabling individual components inside [src/kernel/ai_policy.inc](../../src/kernel/ai_policy.inc):

| Variant | Faults | Swap I/O | Dirty Evict | Scans | Cycles (B) | Causal Finding |
|---|---:|---:|---:|---:|---:|---|
| **Full `APT-Clock v9`** | **466** | **932** | **339** | **7,456** | **10.33** | Reference |
| **`no_stale_demotion`** | 633 (+167) | 1,266 | 524 | 10,128 | 13.85 | `phase_change` spikes `56` → **`224`**; stale-`T2` demotion is critical. |
| **`no_clean_bias`** | 514 (+48) | 1,028 | 383 | 8,224 | 11.16 | `dirty_stress` degrades `144` → **`192`**; `+16` dirty penalty is critical. |
| **`no_freq_gate`** | 466 (0) | 932 | 339 | 7,456 | 9.85 | Zero fault/scan change; `ref_frequency >= 2` gate is redundant (removed in `v9`). |
| **Early-Stop (`score <= 0x20`)** | 517 (+51) | 1,034 | 391 | 3,756 | 11.06 | Halves scans, but starves `PTE_A` aging on skipped frames (`dirty_stress` `144` → `192`). |

---

## 4. Key Takeaways
1. **Two mechanisms drive almost all gains in `xv6-swap`:** (a) **8-bit decaying access history** (`-43` faults over `CLOCK`), and (b) **`T1/T2` dual-list scan resistance** (`CAR_2Q`, `-42.8%` scans and lowest `CostIdx = 0.104`).
2. **Redundant / low-ROI mechanisms at `N=16`:** 4-class `(A, D)` multi-pass `ENHANCED_CLOCK` (`CostIdx = 0.889`, worse than `FIFO`) and `FREQ_AGING`'s 4-bit frequency counter (`0` fault improvement over `ADAPTIVE_CLOCK`).
3. **Faults vs. Overhead trade-off:** `APT_CLOCK_V9` achieves the lowest total faults (`466`), while `CAR_2Q` remains the most balanced overall (`467` faults, `330` dirty evicts, `4,335` scans, `CostIdx = 0.104`).
