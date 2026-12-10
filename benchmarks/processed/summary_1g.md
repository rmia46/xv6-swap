# Page Replacement Subsystem Benchmark Summary

Generated on: 2026-12-10 15:27:05 UTC  
Configuration: 3 trials per workload, reporting median values.  
Hardware Invariants: `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`.  

### Workload: `sequential`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 160 | 21 | 3773473740 |
| **CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 320 | 21 | 3823693758 |
| **ENHANCED_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 3040 | 21 | 3902067648 |
| **ADAPTIVE_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 24 | 4242510108 |
| **CAR_2Q** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 1763 | 21 | 3764229354 |
| **FREQ_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 21 | 3776472504 |
| **DYNAMIC_BIAS** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 21 | 3633462864 |
| **TIMER_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 21 | 3639329784 |
| **AI_GENERATED** | 85 / 85 | 85 | 85 | 0 | 85 | 0.0% | 1360 | 10 | 1866640788 |

### Workload: `locality`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 110 / 110 | 110 | 110 | 33 | 77 | 30.0% | 110 | 14 | 2531415222 |
| **CLOCK** | 97 / 97 | 97 | 97 | 26 | 71 | 26.8% | 256 | 12 | 2154479850 |
| **ENHANCED_CLOCK** | 99 / 99 | 99 | 99 | 31 | 68 | 31.3% | 1608 | 12 | 2172899214 |
| **ADAPTIVE_CLOCK** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 13 | 2386500876 |
| **CAR_2Q** | 104 / 104 | 104 | 104 | 44 | 60 | 42.3% | 821 | 13 | 2326198824 |
| **FREQ_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 13 | 2344196142 |
| **DYNAMIC_BIAS** | 107 / 107 | 107 | 107 | 49 | 58 | 45.8% | 1712 | 12 | 2135710458 |
| **TIMER_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 12 | 2154807252 |
| **AI_GENERATED** | 93 / 93 | 93 | 93 | 48 | 45 | 51.6% | 1488 | 10 | 1863347904 |

### Workload: `matrix`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 12 | 2 | 283136850 |
| **CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 28 | 2 | 278384058 |
| **ENHANCED_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 236 | 1 | 267286518 |
| **ADAPTIVE_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 2 | 288219546 |
| **CAR_2Q** | 11 / 11 | 11 | 11 | 0 | 11 | 0.0% | 109 | 2 | 248076270 |
| **FREQ_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 271631898 |
| **DYNAMIC_BIAS** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 287339904 |
| **TIMER_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 266914278 |
| **AI_GENERATED** | 0 / 0 | 0 | 0 | 0 | 0 | 0.0% | 0 | 0 | 3782124 |

### Workload: `dirty_stress`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 192 | 25 | 4517334378 |
| **CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 384 | 25 | 4482233874 |
| **ENHANCED_CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 2168 | 27 | 4827238470 |
| **ADAPTIVE_CLOCK** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 20 | 3472380630 |
| **CAR_2Q** | 139 / 139 | 139 | 139 | 93 | 46 | 66.9% | 1056 | 19 | 3589613280 |
| **FREQ_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 19 | 3461977872 |
| **DYNAMIC_BIAS** | 138 / 138 | 138 | 138 | 92 | 46 | 66.7% | 2208 | 17 | 3044359818 |
| **TIMER_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 3134671200 |
| **AI_GENERATED** | 102 / 102 | 102 | 102 | 64 | 38 | 62.7% | 1632 | 12 | 2214140742 |

### Workload: `phase_change`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 56 | 7 | 1339048296 |
| **CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 120 | 7 | 1267291368 |
| **ENHANCED_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 1080 | 8 | 1389194316 |
| **ADAPTIVE_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 8 | 1438831080 |
| **CAR_2Q** | 53 / 53 | 53 | 53 | 0 | 53 | 0.0% | 586 | 7 | 1274350446 |
| **FREQ_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 7 | 1317384180 |
| **DYNAMIC_BIAS** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 7 | 1244493072 |
| **TIMER_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 7 | 1201614426 |
| **AI_GENERATED** | 197 / 197 | 197 | 197 | 0 | 197 | 0.0% | 3152 | 23 | 4134292308 |

### Total Subsystem Traffic & Overhead Across All Workloads

| Policy | Total Faults | Total Disk Reads | Total Disk Writes | Total Swap I/O Pages | Total Clean Evicts | Total Scans |
|---|---|---|---|---|---|---|
| **FIFO** | 530 | 530 | 530 | **1060** | 141 | 530 |
| **CLOCK** | 517 | 517 | 517 | **1034** | 134 | 1108 |
| **ENHANCED_CLOCK** | 519 | 519 | 519 | **1038** | 139 | 8132 |
| **ADAPTIVE_CLOCK** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **CAR_2Q** | 467 | 467 | 467 | **934** | 137 | 4335 |
| **FREQ_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **DYNAMIC_BIAS** | 473 | 473 | 473 | **946** | 141 | 7568 |
| **TIMER_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **AI_GENERATED** | 477 | 477 | 477 | **954** | 112 | 7632 |

