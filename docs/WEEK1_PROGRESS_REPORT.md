# CSE323 Project P4 — Week 1 Progress Report & Phased Timeline

**Course:** CSE323 — Operating Systems  
**Project:** P4 — Page Replacement with Swap  
**Platform:** MIT xv6-RISC-V (64-bit Sv39 paging on QEMU)  
**Date:** 2026-11-18  
**Team Repository:** [https://github.com/rmia46/xv6-swap](https://github.com/rmia46/xv6-swap)  
**Reporting Period:** Week 1 (Combined Milestone: Swapping Foundation, Demand Paging, Reference Baselines & Automated Benchmark Suite)

---

## 1. Executive Summary

During Week 1, our team established the complete low-level virtual memory swapping engine and demand-paging subsystem on xv6-RISC-V. Rather than implementing isolated code snippets, we constructed a decoupled architecture that cleanly separates the **swapping mechanism** (disk I/O, PTE encoding, fault handling) from the **page replacement policy** (victim selection).

By developing an automated, headless QEMU Python benchmarking harness early, we accelerated our testing velocity and successfully completed both the core infrastructure and the classical reference policies. 

### Key Week 1 Highlights:
- **Full Demand Paging Engine:** Synchronous 4-block page backing store (8,000 disk blocks / 2,000 slots) with thread-safe bitmap allocation.
- **PTE Software Encoding:** Supervisor software bit 8 (`PTE_S`) in the RISC-V RSW field encodes swapped states without colliding with hardware flags.
- **Three Classical Policies Fully Verified:**
  1. **Baseline 0 (FIFO):** Classical arrival-queue eviction engine.
  2. **Baseline 1 (Clock / Second-Chance):** Hardware `PTE_A` Accessed-bit sweep with TLB invalidation barriers (`sfence.vma`).
  3. **Baseline 2 (Enhanced Clock):** 4-class `(A, D)` classification prioritizing clean page evictions and eliminating unnecessary disk writes.
- **Automated Workload & Measurement Harness:** 5 synthetic memory access patterns (`sequential`, `locality`, `matrix`, `dirty_stress`, `phase_change`) with automated Python test runners capturing in-guest RISC-V CSR cycle counts (`rdcycle`) and deterministic kernel counters.
- **100% Data Integrity:** Passed all rigorous memory stress tests (`testswap`) with zero kernel panics, zero frame leaks, and zero data corruption.

---

## 2. Technical Architecture & Implementations

### 2.1 Virtual Memory Swapping Backing Store (`kernel/swap.h`, `kernel/swap.c`)
- **Disk Partitioning:** Reserved 8,000 dedicated disk sectors directly after the file system (`SWAPSTART = 2000`, `SWAPBLOCKS = 8000`).
- **Disk Allocation:** Implemented a thread-safe 1-bit allocation bitmap managing 2,000 swap slots (where $1 \text{ slot} = 1 \text{ page} = 4 \text{ disk blocks} = 4096 \text{ bytes}$).
- **Block I/O Layer:** Direct multi-block read/write operations using xv6 buffer cache routines (`bread()`, `bwrite()`, `brelse()`).

### 2.2 Sv39 PTE Representation & Demand-Paging Trap Handler (`kernel/vm.c`, `kernel/trap.c`)
- **PTE State Transitions:**
  - Resident Valid Page: `PTE_V = 1`, standard physical address and permission flags (`PTE_R | PTE_W | PTE_U`).
  - Swapped Page: `PTE_V = 0`, software bit `PTE_S = 1` (RSW bit 8), with the 22-bit swap slot index packed into upper bits (`pte >> 10`).
- **Fault Pipeline (`vmfault()`):** Intercepts RISC-V page faults (`scause` 13 for read/instruction faults, `scause` 15 for store faults). Validates the virtual address, allocates a physical frame via `kalloc()`, reads 4KB from the swap slot, frees the slot, restores `PTE_V`, and issues `sfence_vma()`.
- **Resource Lifecycle Safety:** Modified `uvmunmap()`, `uvmcopy()`, and `freeproc()` so process exit, memory deallocation, and `fork()` safely reclaim or duplicate swapped disk slots without storage leaks.

### 2.3 Modular Replacement Policies
The system supports compile-time policy configuration via `make POLICY=<NAME>`:
- **Baseline 0 — FIFO (`POLICY=FIFO`):** Maintains resident pages in an arrival queue. Evicts the oldest resident page when `resident_count >= MAX_PHY_PAGES` (16 pages).
- **Baseline 1 — Clock (`POLICY=CLOCK`):** Implements a circular clock hand. Inspects the hardware Accessed bit (`PTE_A`, bit 6). If set, clears `PTE_A`, invalidates TLB, and advances hand. If zero, evicts frame.
- **Baseline 2 — Enhanced Clock (`POLICY=ENHANCED_CLOCK`):** Sweeps resident frames across four classes:
  - Class 0 `(0, 0)`: Unaccessed, clean (optimal victim; skips disk write if backed).
  - Class 1 `(0, 1)`: Unaccessed, dirty (requires writeback).
  - Class 2 `(1, 0)`: Recently accessed, clean.
  - Class 3 `(1, 1)`: Recently accessed, dirty.

---

## 3. Empirical Verification & Workload Results

We evaluated our implementations using our automated benchmark harness (`benchmarks/scripts/run_benchmarks.py`) across 5 standard workloads with 3 trials each under a 16-page resident limit (`MAX_PHY_PAGES = 16`):

| Workload / Metric | Baseline 0 (FIFO) | Baseline 1 (Clock) | Baseline 2 (Enhanced Clock) | Observations / Key Analysis |
|---|---|---|---|---|
| **`testswap` (32-Page Memory Stress)** | PASSED | PASSED | PASSED | 100% data integrity verified |
| **`clean_dirty` Extra Disk Writes** | 8 pages (32 KB) | 8 pages (32 KB) | **0 pages (0 KB)** | **100% disk write reduction for clean pages** |
| **`clean_dirty` Clean Evictions** | 0 | 0 | **8 (100%)** | Enhanced Clock strictly prioritizes clean victims |
| **`locality` Faults (80/20 Pareto)** | 110 | **97** | 99 | **-11.8% page faults** (Hot working set protected) |
| **`sequential` Faults (Streaming Scan)**| 160 | 160 | 160 | Demonstrates scan pollution on cyclic loops |
| **`matrix` Faults ($64 \times 64$ Multiply)** | 12 | 12 | 12 | Stable across strided page transitions |
| **Total Benchmark Suite Faults** | 530 | **517** | 519 | Clock reduces overall faults across suite |
| **Total Benchmark Suite Swap I/O** | 1,060 pages | **1,034 pages** | 1,038 pages | 26 pages of disk traffic saved |

---

## 4. Phased Milestone Timeline (Remaining Roadmap)

To structure our research pacing and track future deliverables, the project is organized into the following milestones:

```
[ Week 1 (Completed) ] ─────────────────────────────────────────────────────────┐
  • Core Virtual Memory Swapping Engine (VirtIO, Bitmap, PTE_S)                 │
  • Baseline 0 (FIFO), Baseline 1 (Clock), Baseline 2 (Enhanced Clock)          │
  • Automated Benchmark Harness (5 Workloads, QEMU runner, CSV export)          │
  • Correctness Test Suite (testswap: 100% byte verification)                   │
                                                                                ▼
[ Week 2 (Current Focus: AI-Assisted Adaptive Replacement & Research Candidates) ]
  • Implement Adaptive Aging Clock (8-bit decaying shift registers)             │
  • Explore Phase II optimizations: 2Q/CAR dual-list scan resistance,            │
    Frequency-Weighted aging, Dynamic Dirty Bias, and Timer-driven background decay│
  • Academic AI transparency logging (all prompts and responses in ai-logs/)     │
                                                                                ▼
[ Week 3 (Empirical Evaluation, Pareto Analysis & Diminishing Returns) ] ───────┘
  • Execute comprehensive multi-trial benchmark matrix across all 8 policies
  • Construct Pareto Efficiency Frontier (Fault Minimization vs Throughput vs Writeback)
  • Determine Physical Memory Working-Set Saturation Limit and Stopping Criterion

[ Week 4 (Final Synthesis, Packaging & Presentation) ]
  • Consolidate Architectural Decision Records (ADR-001, ADR-002, ADR-003)
  • Author final academic research paper & slide deck
  • Final code freeze, reproducible packaging, and submission
```

---

## 5. Repository References & Verification Evidence

All code, automated scripts, and test records are available in our Git repository:
- **Git Repository:** [https://github.com/rmia46/xv6-swap](https://github.com/rmia46/xv6-swap)
- **Architecture Documentation:** [`docs/architecture/README.md`](file:///data/rspace/codespace/projects/xv6-swap/docs/architecture/README.md)
- **Decision Records:** [`docs/decisions/ADR-002-swap-architecture-and-policies.md`](file:///data/rspace/codespace/projects/xv6-swap/docs/decisions/ADR-002-swap-architecture-and-policies.md)
- **Benchmark Script:** [`benchmarks/scripts/run_benchmarks.py`](file:///data/rspace/codespace/projects/xv6-swap/benchmarks/scripts/run_benchmarks.py)
- **Empirical Results Dataset:** [`benchmarks/processed/results.csv`](file:///data/rspace/codespace/projects/xv6-swap/benchmarks/processed/results.csv)
- **Experiment Logs:** [`experiments/results/EXP-001-fifo-vs-clock.md`](file:///data/rspace/codespace/projects/xv6-swap/experiments/results/EXP-001-fifo-vs-clock.md) and [`EXP-002-enhanced-clock.md`](file:///data/rspace/codespace/projects/xv6-swap/experiments/results/EXP-002-enhanced-clock.md)
