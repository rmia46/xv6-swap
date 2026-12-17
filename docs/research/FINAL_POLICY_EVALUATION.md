# Final Page Replacement Policy Evaluation, Ablation Study & Scaling Analysis

**Branch:** `feature/novel-hybrid-ai-policy`  
**Policy Under Study:** `APT-Clock v9` ([src/kernel/ai_policy.inc](../../src/kernel/ai_policy.inc))  
**Ranking Tool:** [scripts/evaluate_policies.py](../../scripts/evaluate_policies.py)

---

## 1. Executive Summary

- **`APT-Clock v9`** (Adaptive Phase-Tracking Clock) is a novel, OS-universal hybrid policy implemented strictly inside the isolated `ai_policy.inc` interface (using only `PTE_A`, `PTE_D`, timer ticks, and per-process resident metadata).
- At the standard **2:1** testbed ratio (`MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`), `APT-Clock v9` achieves **466 total faults / 932 swap I/O pages**, beating `CAR_2Q` (`467` faults / `934` swap I/O) and improving on the prior `ADAPTIVE_CAR_2Q` (`530` faults) by **-64 faults** by fixing `phase_change` thrashing (`204` → `56` faults).
- However, under our **Multi-Factor Overhead-vs-Benefit Cost Index** (`40% Swap I/O + 25% Dirty Evicts + 20% CPU Cycles + 15% Scan Inspections`), **`CAR_2Q` remains #1 overall (`CostIdx = 0.078`)** and **`APT-Clock v9` ranks #2 (`CostIdx = 0.174`, Pareto-optimal)** because `CAR_2Q` achieves nearly identical faults with **42% fewer scan inspections** (`4,335` vs `7,456`) and **9 fewer dirty evictions** (`330` vs `339`).
- Under **4:1 heavy memory pressure** (`16 / 64`), `APT-Clock v9` outperforms `CAR_2Q` across **faults (`930` vs `954`), swap I/O (`1,860` vs `1,908`), dirty evicts (`641` vs `656`), and CPU cycles (`19.27B` vs `19.77B`)**.

---

## 2. `APT-Clock v9` Architecture (`src/kernel/ai_policy.inc`)

1. **Timer-Driven Background Aging + Stale-`T2` Demotion (`ai_timer_age_tick`):**
   - Shifts `access_history[i]` right by 1 each timer tick, recording `PTE_A` into bit 7 and clearing `PTE_A` with a single batched `sfence_vma()`.
   - Demotes protected `T2` pages (`is_protected[i] = 0`) whenever `access_history[i] < 0x40` (unaccessed for 2+ aging intervals), preventing stale working-set pages from staying locked across phase transitions.
2. **Dual-Tier Protection (`AI_TARGET_T2 = 12`) + Clean-First Scoring (`ai_select_victim_page`):**
   - Promotes accessed pages to `T2` up to `AI_TARGET_T2 = 12` and scores victims by `access_history + (is_protected ? 128 : 0) + (d ? 16 : 0) + (a ? 64 : 0)`.
3. **Lossless Early-Stop (`best_score == 0`):**
   - Stops scanning immediately if a strictly zero-score victim (`!is_protected`, `!PTE_A`, `!PTE_D`, `access_history == 0`) is found.

### Per-Workload Results (`128M`, `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`, 3-Trial Median)

| Workload | Faults | Reads | Writes | Clean Evict | Dirty Evict | Scans | Ticks | Cycles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 160 | 160 | 160 | 0 | 160 | 2,560 | 12 | 3,428,632,008 |
| `locality` | 94 | 94 | 94 | 32 | 62 | 1,504 | 7 | 1,915,615,369 |
| `matrix` | 12 | 12 | 12 | 0 | 12 | 192 | 1 | 242,399,507 |
| `dirty_stress` | 144 | 144 | 144 | 95 | 49 | 2,304 | 11 | 2,976,696,900 |
| `phase_change` | 56 | 56 | 56 | 0 | 56 | 896 | 4 | 1,188,497,944 |
| **Total (`APT-Clock v9`)** | **466** | **466** | **466** | **127** | **339** | **7,456** | **35** | **9,751,841,728** |
| **Total (`CAR_2Q`)** | **467** | **467** | **467** | **137** | **330** | **4,335** | **51** | **9,388,020,330** |

---

## 3. Multi-Factor Overhead-vs-Benefit Ranking

Computed by [scripts/evaluate_policies.py](../../scripts/evaluate_policies.py) using Min-Max normalization (`0.0` = best, `1.0` = worst) with weights:
- **40%** Swap I/O (`reads + writes`)
- **25%** Dirty Evictions (write amplification)
- **20%** Total CPU Cycles
- **15%** Scan Inspections (PTE walk & lock overhead)

| Rank | Policy | Faults | Swap I/O | Dirty Evicts | Scans | Cycles (B) | CostIdx | Pareto Optimal |
|---:|---|---:|---:|---:|---:|---:|---:|:---:|
| **1** | **CAR_2Q** | 467 | 934 | **330** | 4,335 | **9.39** | **0.078** | **YES** |
| **2** | **APT_CLOCK_V9** | **466** | **932** | 339 | 7,456 | 9.75 | **0.174** | **YES** |
| **3** | **DYNAMIC_BIAS** | 472 | 944 | 336 | 7,552 | 10.15 | 0.284 | no |
| **4** | **TIMER_AGING** | 474 | 948 | 345 | 7,584 | 10.04 | 0.311 | no |
| **5** | **FREQ_AGING** | 474 | 948 | 345 | 7,584 | 10.06 | 0.313 | no |
| **6** | **ADAPTIVE_CLOCK** | 474 | 948 | 345 | 7,584 | 10.20 | 0.330 | no |
| **7** | **CLOCK** | 517 | 1,034 | 383 | 1,108 | 10.98 | 0.691 | **YES** |
| **8** | **FIFO** | 530 | 1,060 | 389 | **530** | 10.84 | 0.763 | **YES** |
| **9** | **ENHANCED_CLOCK** | 519 | 1,038 | 380 | 8,132 | 10.91 | 0.818 | no |
| **10** | **ADAPTIVE_CAR_2Q** | 530 | 1,060 | 412 | 8,480 | 10.35 | 0.922 | no |

---

## 4. Ablation Study (`128M`, 3-Trial Median)

Each mechanism of `APT-Clock` was disabled individually to measure its causal contribution:

| Variant | Faults | Swap I/O | Dirty Evicts | Scans | Cycles (B) | Finding |
|---|---:|---:|---:|---:|---:|---|
| **Full `APT-Clock v8/v9`** | **466** | **932** | **339** | **7,456** | **9.52–9.75** | Reference |
| **`no_stale_demotion`** | 633 (+167) | 1,266 | 524 | 10,128 | 13.85 | `phase_change` explodes `56` → **`224`**; stale-`T2` demotion is essential. |
| **`no_clean_bias`** | 514 (+48) | 1,028 | 383 | 8,224 | 11.16 | `dirty_stress` degrades `144` → **`192`**; `+16` dirty penalty is essential. |
| **`no_freq_gate`** | 466 (0) | 932 | 339 | 7,456 | 9.85 | Identical fault/scan counts; `ref_frequency >= 2` gate is redundant and was removed in `v9`. |
| **Aggressive Early-Stop (`score <= 0x20`)** | 517 (+51) | 1,034 | 391 | 3,756 | 11.06 | Halves scans, but skipping unvisited frames starves `PTE_A` aging and degrades `dirty_stress` (`144` → `192`). |
| **Clean-Only Early-Stop (`i>=8, score<16`)** | 491 (+25) | 982 | 356 | 6,893 | 9.03 | Improves `locality` (`94` → `93`), but `dirty_stress` still regresses (`144` → `170`) from skipped aging. |

---

## 5. Situational Deployment Guide

- **Best General-Purpose / Overall Balance:** **`CAR_2Q`** (`CostIdx = 0.078`) — lowest dirty evictions (`330`), lowest smart-policy scans (`4,335`), fastest total cycles (`9.39B`), and best on `phase_change` (`53`).
- **Best for Fault Minimization & Strong Locality (`2:1`) / Heavy Pressure (`4:1`):** **`APT-Clock v9`** (`CostIdx = 0.174`) — lowest total faults at `2:1` (`466`), best `locality` among non-thrashing policies (`94`), and dominates `CAR_2Q` at `4:1` pressure.
- **Best for Streaming / Matrix / Dirty-Heavy *without* Phase Shifts:** **`ADAPTIVE_CAR_2Q`** (`110` sequential, `82` locality, `2` matrix, `132` dirty_stress), but unsafe under `phase_change` (`204` faults).
- **Best for Ultra-Low Scan / CPU Budget:** **`CLOCK`** (`1,108` scans) or **`FIFO`** (`530` scans).

---

## 6. Real-World Pressure Ratio & 4× Scale Sweep (`CAR_2Q` vs `APT-Clock v9`)

Evaluated across realistic oversubscription ratios (`1.5:1`, `2:1`, `4:1`) and 4× larger resident sets (`64 / 128`, 3-trial medians):

| Regime (`MAX_PHY_PAGES / NUM_PAGES`) | Policy | Faults | Swap I/O | Dirty Evicts | Scans | Cycles | Ticks | Winner |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **1.5:1 Light/Moderate** (`21 / 32`) | `CAR_2Q` | **310** | **620** | **231** | **3,962** | **6.34B** | **23** | **`CAR_2Q`** (-109 faults, -27% cycles) |
| | `APT-Clock v9` | 419 | 838 | 333 | 8,799 | 8.64B | 31 | |
| **2:1 Standard** (`16 / 32`) | `CAR_2Q` | 467 | 934 | **330** | **4,335** | **9.39B** | 51 | **`CAR_2Q`** (`CostIdx` 0.078 vs 0.174) |
| | `APT-Clock v9` | **466** | **932** | 339 | 7,456 | 9.75B | **35** | *(`APT-Clock v9` -1 fault)* |
| **4:1 Heavy Pressure** (`16 / 64`) | `CAR_2Q` | 954 | 1,908 | 656 | **9,936** | 19.77B | 70 | **`APT-Clock v9`** (-24 faults, -15 dirty, faster) |
| | `APT-Clock v9` | **930** | **1,860** | **641** | 14,880 | **19.27B** | **69** | |
| **4× Scale at 2:1** (`64 / 128`) | `CAR_2Q` | **1,480** | **2,960** | **1,121** | **67,662** | **49.88B** | **176** | **`CAR_2Q`** (-21 faults, -29.6% scans, -9.7% cycles) |
| | `APT-Clock v9` | 1,501 | 3,002 | 1,146 | 96,064 | 55.24B | 196 | |

### Scaling Insights
1. **Fixed `AI_TARGET_T2 = 12` does not scale with `MAX_PHY_PAGES`:** At `N = 16`, `12` frames is `75%` of resident memory; at `N = 64`, `12` is only `18.8%`, leaving most of `T1` unprotected and hurting `APT-Clock v9` at `64/128`. Scaling `AI_TARGET_T2` proportionally (e.g. `75%` of `p->resident_count`) would address this.
2. **$O(N)$ full scans diverge at larger `N`:** At `N = 64`, `APT-Clock v9`'s full scan (`96,064` inspections) costs **+10.7% more CPU cycles** (`55.24B` vs `49.88B`) than `CAR_2Q`'s early-stop `T1` sweep (`67,662` inspections).

---

## 7. Follow-Up Optimization Over `CAR_2Q`: `BCAR-Freq` (`ai_policy.inc`)

To improve directly over `CAR_2Q`, we evaluated five targeted architectural variants (`V1`–`V5`) and two combined hybrids (`V6`, `V7`) inside `src/kernel/ai_policy.inc` (`128M`, `16 / 32`, 3-trial median):

| Variant | `seq` | `loc` | `mat` | `dirty` | `ph` | Total Faults | Dirty Evict | Scans | Cycles (B) | CostIdx vs `CAR_2Q` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`BCAR-Freq` (`V6_V3_V4`)** | 144 | 97 | 9 | **135** | 57 | **442** | **309** | **2,992** | 9.72 | **0.088 vs 0.236** |
| `V3_BoundedScan` | 144 | 100 | 9 | **135** | 57 | 445 | **307** | 3,005 | **9.29** | **0.047 vs 0.241** |
| `V2_GhostCAR` | **133** | 103 | 13 | 162 | 54 | 465 | 332 | **2,137** | **8.79** | **0.036 vs 0.139** |
| `V4_T2Freq` | 160 | **94** | 11 | 139 | **53** | 457 | 331 | 4,329 | 9.69 | **0.113 vs 0.127** |
| `V1_CondClean` | 160 | 104 | 11 | 151 | 53 | 479 | 339 | 4,307 | 8.55 | 0.175 vs 0.141 |
| `V7_V2_V3_V4` | 139 | 98 | 12 | 182 | 65 | 496 | 371 | 2,283 | 9.10 | 0.342 vs 0.103 |
| `V5_StreamBypass` | 135 | 93 | 7 | 132 | 214 | 581 | 448 | 4,995 | 11.59 | 0.934 vs 0.072 |

### `BCAR-Freq` Cross-Ratio & 4× Scale Sweep (`128M`, 3-Trial Median)

| Regime (`MAX_PHY / NUM`) | Faults | Swap I/O | Dirty Evicts | Scans | Cycles (B) | Ticks | Comparison vs `CAR_2Q` |
|---|---:|---:|---:|---:|---:|---:|---|
| **1.5:1 Light** (`21 / 32`) | 333 | 666 | 248 | **2,860** | **6.13** | 23 | `-27.8%` scans, faster (`310` vs `333` faults) |
| **2:1 Standard** (`16 / 32`) | **442** | **884** | **309** | **2,992** | 9.72 | 35 | **`-25` faults, `-21` dirty, `-31%` scans (`CostIdx` 0.088 vs 0.236)** |
| **4:1 Heavy** (`16 / 64`) | **936** | **1,872** | **645** | **7,113** | **17.97** | **64** | Beats `CAR_2Q` across **all** metrics (`-18` faults, `-28.4%` scans) |
| **4× Scale** (`64 / 128`) | **1,365** | **2,730** | **992** | **33,693** | **30.24** | **107** | **`-115` faults, `-129` dirty, `-50.2%` scans, `-39.4%` cycles** |
