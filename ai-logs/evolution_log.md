# AI Policy Evolution Log

| ID | Policy Name | Provider | Build | TestSwap | Total Faults | Total Swap I/O | Total Scans | Hypothesis |
|---|---|---|---|---|---|---|---|---|
| 008 | `hybrid_car_aging` | gemini (`gemini-3.5-flash-lite`) | FAIL | FAIL | - | - | - | We combine the dual-list protection mechanism of CAR with fine-grained aging history and dirty-page penalty weighting. This ensures robust r |
| 009 | `car_enhanced_aging` | gemini (`gemini-3.5-flash-lite`) | PASS | PASS | 477 | 954 | 7632 | We combine CAR-2Q's multi-list protection logic with fine-grained timer aging and a strict preference for clean evictions over dirty ones. B |
