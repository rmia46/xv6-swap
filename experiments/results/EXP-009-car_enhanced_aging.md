# Experiment EXP-009-car_enhanced_aging: `car_enhanced_aging`

- **Date**: 2026-12-10 13:26:02 UTC
- **Provider / Model**: gemini / `gemini-3.5-flash-lite`
- **Build Status**: PASS
- **Correctness (`testswap`)**: PASS

## Hypothesis
We combine CAR-2Q's multi-list protection logic with fine-grained timer aging and a strict preference for clean evictions over dirty ones. By tracking reference frequency and aging history while penalizing dirty pages appropriately, we reduce disk writes and page faults across all workloads while keeping scan inspections balanced.

## Benchmark Results (Median)

| Workload | Faults | Reads | Writes | Clean Evict | Dirty Evict | Scans | Ticks | Cycles |
|---|---|---|---|---|---|---|---|---|
| `sequential` | 85 | 85 | 85 | 0 | 85 | 1360 | 14 | 2442191400 |
| `locality` | 93 | 93 | 93 | 48 | 45 | 1488 | 14 | 2591579286 |
| `matrix` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4877028 |
| `dirty_stress` | 102 | 102 | 102 | 64 | 38 | 1632 | 13 | 2353787334 |
| `phase_change` | 197 | 197 | 197 | 0 | 197 | 3152 | 26 | 4723200504 |

**Totals**: Faults=`477`, Swap I/O=`954`, Clean Evicts=`112`, Scans=`7632`
