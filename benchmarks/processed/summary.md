# Page Replacement Subsystem Benchmark Summary

Generated on: 2026-12-10 16:35:26 UTC  
Configuration: 3 trials per workload, reporting median values.  
Hardware Invariants: `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`.  
Memory: `128M`.  

### Workload: `sequential`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 160 | 19 | 3363660360 |
| **CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 320 | 20 | 3462344856 |
| **ENHANCED_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 3040 | 18 | 3365747694 |
| **ADAPTIVE_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 3481763652 |
| **CAR_2Q** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 1763 | 18 | 3204132552 |
| **FREQ_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 3487315068 |
| **DYNAMIC_BIAS** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 20 | 3545974314 |
| **TIMER_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 3520753164 |
| **ADAPTIVE_CAR_2Q** | 110 / 110 | 110 | 110 | 0 | 110 | 0.0% | 1760 | 13 | 2374634196 |

### Workload: `locality`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 110 / 110 | 110 | 110 | 33 | 77 | 30.0% | 110 | 11 | 2098738836 |
| **CLOCK** | 97 / 97 | 97 | 97 | 26 | 71 | 26.8% | 256 | 11 | 1959600492 |
| **ENHANCED_CLOCK** | 99 / 99 | 99 | 99 | 31 | 68 | 31.3% | 1608 | 11 | 1937304000 |
| **ADAPTIVE_CLOCK** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 12 | 2158363512 |
| **CAR_2Q** | 104 / 104 | 104 | 104 | 44 | 60 | 42.3% | 821 | 11 | 2007693612 |
| **FREQ_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 2077984674 |
| **DYNAMIC_BIAS** | 104 / 104 | 104 | 104 | 46 | 58 | 44.2% | 1664 | 12 | 2188086264 |
| **TIMER_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 2094730650 |
| **ADAPTIVE_CAR_2Q** | 82 / 82 | 82 | 82 | 36 | 46 | 43.9% | 1312 | 8 | 1569400002 |

### Workload: `matrix`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 12 | 1 | 255947526 |
| **CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 28 | 1 | 264112866 |
| **ENHANCED_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 236 | 1 | 239735250 |
| **ADAPTIVE_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 263720970 |
| **CAR_2Q** | 11 / 11 | 11 | 11 | 0 | 11 | 0.0% | 109 | 1 | 225807534 |
| **FREQ_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 264853296 |
| **DYNAMIC_BIAS** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 272269026 |
| **TIMER_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 2 | 242207316 |
| **ADAPTIVE_CAR_2Q** | 2 / 2 | 2 | 2 | 0 | 2 | 0.0% | 32 | 0 | 45499266 |

### Workload: `dirty_stress`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 192 | 22 | 3910924584 |
| **CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 384 | 23 | 4171972572 |
| **ENHANCED_CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 2168 | 23 | 4174316154 |
| **ADAPTIVE_CLOCK** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 3103605558 |
| **CAR_2Q** | 139 / 139 | 139 | 139 | 93 | 46 | 66.9% | 1056 | 15 | 2800637136 |
| **FREQ_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 3062569518 |
| **DYNAMIC_BIAS** | 140 / 140 | 140 | 140 | 90 | 50 | 64.3% | 2240 | 16 | 2960141346 |
| **TIMER_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 3030080598 |
| **ADAPTIVE_CAR_2Q** | 132 / 132 | 132 | 132 | 82 | 50 | 62.1% | 2112 | 15 | 2761873578 |

### Workload: `phase_change`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 56 | 6 | 1210476690 |
| **CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 120 | 6 | 1119406482 |
| **ENHANCED_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 1080 | 6 | 1190660634 |
| **ADAPTIVE_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1188078210 |
| **CAR_2Q** | 53 / 53 | 53 | 53 | 0 | 53 | 0.0% | 586 | 6 | 1149749496 |
| **FREQ_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1167820794 |
| **DYNAMIC_BIAS** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1179807966 |
| **TIMER_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1156609656 |
| **ADAPTIVE_CAR_2Q** | 204 / 204 | 204 | 204 | 0 | 204 | 0.0% | 3264 | 20 | 3603509082 |

### Total Subsystem Traffic & Overhead Across All Workloads

| Policy | Total Faults | Total Disk Reads | Total Disk Writes | Total Swap I/O Pages | Total Clean Evicts | Total Scans |
|---|---|---|---|---|---|---|
| **FIFO** | 530 | 530 | 530 | **1060** | 141 | 530 |
| **CLOCK** | 517 | 517 | 517 | **1034** | 134 | 1108 |
| **ENHANCED_CLOCK** | 519 | 519 | 519 | **1038** | 139 | 8132 |
| **ADAPTIVE_CLOCK** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **CAR_2Q** | 467 | 467 | 467 | **934** | 137 | 4335 |
| **FREQ_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **DYNAMIC_BIAS** | 472 | 472 | 472 | **944** | 136 | 7552 |
| **TIMER_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |
| **ADAPTIVE_CAR_2Q** | 530 | 530 | 530 | **1060** | 118 | 8480 |

