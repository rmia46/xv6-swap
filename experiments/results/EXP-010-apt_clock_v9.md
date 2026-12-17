# Experiment EXP-010: `apt_clock_v9` (Adaptive Phase-Tracking Clock)

- **Date**: 2026-12-16 UTC
- **Branch**: `feature/novel-hybrid-ai-policy`
- **Implementation**: `src/kernel/ai_policy.inc` (`POLICY=AI_GENERATED`)
- **Build Status**: PASS (`-Wall -Werror`)
- **Correctness (`testswap`)**: PASS (`ALL SWAP TESTS PASSED!`)
- **Selection Outcome**: **Pareto-Optimal Fault Leader (`466` faults, `932` swap I/O)**; Rank #2 overall on multi-factor `CostIdx` (`0.174` vs `CAR_2Q` `0.078`).

## Hypothesis
Combining timer-driven `access_history` aging with stale-`T2` demotion (`access_history < 0x40`), `T2` protection (`AI_TARGET_T2 = 12`), and a gentle `+16` dirty penalty eliminates `ADAPTIVE_CAR_2Q`'s `phase_change` thrashing (`204` → `56` faults) while minimizing total page faults across all 5 workloads.

## Benchmark Results (Median of 3 Trials, `128M`, `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`)

| Workload | Faults | Reads | Writes | Clean Evict | Dirty Evict | Scans | Ticks | Cycles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 160 | 160 | 160 | 0 | 160 | 2560 | 12 | 3428632008 |
| `locality` | 94 | 94 | 94 | 32 | 62 | 1504 | 7 | 1915615369 |
| `matrix` | 12 | 12 | 12 | 0 | 12 | 192 | 1 | 242399507 |
| `dirty_stress` | 144 | 144 | 144 | 95 | 49 | 2304 | 11 | 2976696900 |
| `phase_change` | 56 | 56 | 56 | 0 | 56 | 896 | 4 | 1188497944 |
| **Total** | **466** | **466** | **466** | **127** | **339** | **7456** | **35** | **9751841728** |

See [FINAL_POLICY_EVALUATION.md](../../docs/research/FINAL_POLICY_EVALUATION.md) for the full ablation study, multi-factor ranking, situational guide, and pressure-ratio / 4× scale sweep.
