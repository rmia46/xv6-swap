# Page Replacement Subsystem Benchmark Summary

Generated on: 2026-12-10 16:56:01 UTC  
Configuration: 3 trials per workload, reporting median values.  
Hardware Invariants: `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`.  
Memory: `1G`.  

### Workload: `sequential`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 160 | 18 | 3261242880 |
| **CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 320 | 19 | 3414513978 |
| **ENHANCED_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 3040 | 19 | 3381971616 |
| **ADAPTIVE_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 18 | 3344651586 |
| **CAR_2Q** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 1763 | 19 | 3372332778 |
| **FREQ_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 18 | 3355733700 |
| **DYNAMIC_BIAS** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 3422716884 |
| **TIMER_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 3458536920 |
| **ADAPTIVE_CAR_2Q** | 110 / 110 | 110 | 110 | 0 | 110 | 0.0% | 1760 | 12 | 2269021158 |

### Workload: `locality`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 110 / 110 | 110 | 110 | 33 | 77 | 30.0% | 110 | 12 | 2255283288 |
| **CLOCK** | 97 / 97 | 97 | 97 | 26 | 71 | 26.8% | 256 | 11 | 1945203840 |
| **ENHANCED_CLOCK** | 99 / 99 | 99 | 99 | 31 | 68 | 31.3% | 1608 | 11 | 1969420194 |
| **ADAPTIVE_CLOCK** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 1958758524 |
| **CAR_2Q** | 104 / 104 | 104 | 104 | 44 | 60 | 42.3% | 821 | 11 | 2077927758 |
| **FREQ_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 2055640734 |
| **DYNAMIC_BIAS** | 107 / 107 | 107 | 107 | 49 | 58 | 45.8% | 1712 | 13 | 2217357630 |
| **TIMER_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 2044381158 |
| **ADAPTIVE_CAR_2Q** | 82 / 82 | 82 | 82 | 36 | 46 | 43.9% | 1312 | 8 | 1587684726 |

### Workload: `matrix`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 12 | 1 | 244776672 |
| **CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 28 | 2 | 240099066 |
| **ENHANCED_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 236 | 1 | 247620636 |
| **ADAPTIVE_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 267641388 |
| **CAR_2Q** | 11 / 11 | 11 | 11 | 0 | 11 | 0.0% | 109 | 1 | 237212838 |
| **FREQ_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 237831966 |
| **DYNAMIC_BIAS** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 264065598 |
| **TIMER_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 274402566 |
| **ADAPTIVE_CAR_2Q** | 2 / 2 | 2 | 2 | 0 | 2 | 0.0% | 32 | 0 | 52612866 |

### Workload: `dirty_stress`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 192 | 23 | 4006814202 |
| **CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 384 | 22 | 3966347016 |
| **ENHANCED_CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 2168 | 24 | 4258364256 |
| **ADAPTIVE_CLOCK** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 3018534678 |
| **CAR_2Q** | 139 / 139 | 139 | 139 | 93 | 46 | 66.9% | 1056 | 16 | 2906769258 |
| **FREQ_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 18 | 3086392842 |
| **DYNAMIC_BIAS** | 140 / 140 | 140 | 140 | 90 | 50 | 64.3% | 2240 | 17 | 3078707436 |
| **TIMER_AGING** | 143 / 143 | 143 | 143 | 86 | 57 | 60.1% | 2288 | 16 | 2914705458 |
| **ADAPTIVE_CAR_2Q** | 131 / 131 | 131 | 131 | 82 | 49 | 62.6% | 2096 | 17 | 2923022340 |

### Workload: `phase_change`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 56 | 6 | 1143032508 |
| **CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 120 | 6 | 1175492214 |
| **ENHANCED_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 1080 | 7 | 1180196334 |
| **ADAPTIVE_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1107849222 |
| **CAR_2Q** | 53 / 53 | 53 | 53 | 0 | 53 | 0.0% | 586 | 6 | 1109245014 |
| **FREQ_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1118388996 |
| **DYNAMIC_BIAS** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 7 | 1216774836 |
| **TIMER_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 7 | 1230708456 |
| **ADAPTIVE_CAR_2Q** | 204 / 204 | 204 | 204 | 0 | 204 | 0.0% | 3264 | 20 | 3534188616 |

### Total Subsystem Traffic & Overhead Across All Workloads

| Policy | Total Faults | Total Disk Reads | Total Disk Writes | Total Swap I/O Pages | Total Clean Evicts | Total Scans |
|---|---|---|---|---|---|---|
| **FIFO** | 530 | 530 | 530 | **1060** | 141 | 530 |
| **CLOCK** | 517 | 517 | 517 | **1034** | 134 | 1108 |
| **ENHANCED_CLOCK** | 519 | 519 | 519 | **1038** | 139 | 8132 |
| **ADAPTIVE_CLOCK** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **CAR_2Q** | 467 | 467 | 467 | **934** | 137 | 4335 |
| **FREQ_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **DYNAMIC_BIAS** | 475 | 475 | 475 | **950** | 139 | 7600 |
| **TIMER_AGING** | 474 | 474 | 474 | **948** | 128 | 7584 |
| **ADAPTIVE_CAR_2Q** | 529 | 529 | 529 | **1058** | 118 | 8464 |

