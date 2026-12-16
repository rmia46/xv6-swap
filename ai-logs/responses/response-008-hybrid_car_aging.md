# AI Response 008: hybrid_car_aging

- **Date**: 2026-12-10 13:20:43 UTC
- **Provider**: gemini (`gemini-3.5-flash-lite`)

## Hypothesis
We combine the dual-list protection mechanism of CAR with fine-grained aging history and dirty-page penalty weighting. This ensures robust retention of frequently and recently accessed working sets across phase changes, while actively avoiding dirty writes when clean evictions are available.

## Raw Response
```
{
  "policy_name": "hybrid_car_aging",
  "hypothesis": "We combine the dual-list protection mechanism of CAR with fine-grained aging history and dirty-page penalty weighting. This ensures robust retention of frequently and recently accessed working sets across phase changes, while actively avoiding dirty writes when clean evictions are available.",
  "code": "static void ai_timer_age_tick(struct proc *p) {\n  if (p == 0 || p->state != RUNNING || p->pagetable == 0 || p->resident_count <= 0 || p->killed)\n    return;\n\n  int cleared_any = 0;\n  for (int i = 0; i < p->resident_count; i++) {\n    uint64 va = p->resident_pages[i];\n    if (va == 0 || va >= MAXVA)\n      continue;\n\n    pte_t *pte = walk(p->pagetable, va, 0);\n    if (pte == 0 || !(*pte & PTE_V) || !(*pte & PTE_U))\n      continue;\n\n    uint8 accessed = (*pte & PTE_A) ? 1 : 0;\n    p->access_history[i] = (p->access_history[i] >> 1) | (accessed << 7);\n    if (accessed) {\n      *pte &= ~PTE_A;\n      cleared_any = 1;\n    }\n  }\n\n  if (cleared_any) {\n    sfence_vma();\n  }\n}\n\nstatic uint64 ai_select_victim_page(struct proc *p) {\n  if (p->resident_count <= 0)\n    return 0;\n\n  int victim_idx = -1;\n  uint32 min_score = 0xFFFFFFFF;\n  int fallback_dirty_idx = -1;\n  int sfence_needed = 0;\n\n  for (int i = 0; i < p->resident_count; i++) {\n    int idx = (p->clock_hand + i) % p->resident_count;\n    uint64 va = p->resident_pages[idx];\n\n    acquire(&swap_stats_lock);\n    swap_stats.scan_inspections++;\n    release(&swap_stats_lock);\n\n    pte_t *pte = walk(p->pagetable, va, 0);\n    if (pte == 0 || !(*pte & PTE_V)) {\n      victim_idx = idx;\n      break;\n    }\n\n    uint8 accessed = (*pte & PTE_A) ? 1 : 0;\n    p->access_history[idx] = (p->access_history[idx] >> 1) | (accessed << 7);\n    if (accessed) {\n      *pte &= ~PTE_A;\n      sfence_vma();\n    }\n\n    uint32 score = (uint32)p->access_history[idx] + ((*pte & PTE_D) ? 64 : 0);\n    if (p->is_protected[idx]) {\n      score += 128;\n    }\n\n    if (!(*pte & PTE_D)) {\n      if (score < min_score) {\n        min_score = score;\n        victim_idx = idx;\n        if (score == 0)\n          break;\n      }\n    } else {\n      if (fallback_dirty_idx < 0 || score < min_score) {\n        fallback_dirty_idx = idx;\n      }\n    }\n  }\n\n  if (victim_idx < 0) {\n    if (fallback_dirty_idx >= 0) {\n      victim_idx = fallback_dirty_idx;\n    } else {\n      victim_idx = p->clock_hand % p->resident_count;\n    }\n  }\n\n  p->clock_hand = (victim_idx + 1) % p->resident_count;\n  uint64 victim_va = p->resident_pages[victim_idx];\n  fifo_remove(p, victim_va);\n  return victim_va;\n}"
}
```
