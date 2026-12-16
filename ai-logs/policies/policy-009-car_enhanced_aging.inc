static void ai_timer_age_tick(struct proc *p) {
  if (p == 0 || p->state != RUNNING || p->pagetable == 0 || p->resident_count <= 0 || p->killed)
    return;

  int cleared_any = 0;
  for (int i = 0; i < p->resident_count; i++) {
    uint64 va = p->resident_pages[i];
    if (va == 0 || va >= MAXVA)
      continue;

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V) || !(*pte & PTE_U))
      continue;

    uint8 accessed = (*pte & PTE_A) ? 1 : 0;
    p->access_history[i] = (p->access_history[i] >> 1) | (accessed << 7);
    if (accessed) {
      *pte &= ~PTE_A;
      cleared_any = 1;
    }
  }

  if (cleared_any) {
    sfence_vma();
  }
}

static uint64 ai_select_victim_page(struct proc *p) {
  if (p->resident_count <= 0)
    return 0;

  int victim_idx = -1;
  uint32 min_score = 0xFFFFFFFF;
  int fallback_dirty_idx = -1;

  for (int i = 0; i < p->resident_count; i++) {
    int idx = (p->clock_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      victim_idx = idx;
      break;
    }

    uint8 accessed = (*pte & PTE_A) ? 1 : 0;
    p->access_history[idx] = (p->access_history[idx] >> 1) | (accessed << 7);
    if (accessed) {
      *pte &= ~PTE_A;
      sfence_vma();
      if (p->ref_frequency[idx] < 15) {
        p->ref_frequency[idx]++;
      }
    } else {
      p->ref_frequency[idx] = (p->ref_frequency[idx] * 3) / 4;
    }

    uint32 score = (uint32)p->access_history[idx] +
                   ((uint32)p->ref_frequency[idx] * 8) +
                   ((*pte & PTE_D) ? 64 : 0);
    if (p->is_protected[idx]) {
      score += 128;
    }

    if (!(*pte & PTE_D)) {
      if (score < min_score) {
        min_score = score;
        victim_idx = idx;
        if (score == 0)
          break;
      }
    } else {
      if (fallback_dirty_idx < 0 || score < min_score) {
        fallback_dirty_idx = idx;
      }
    }
  }

  if (victim_idx < 0) {
    if (fallback_dirty_idx >= 0) {
      victim_idx = fallback_dirty_idx;
    } else {
      victim_idx = p->clock_hand % p->resident_count;
    }
  }

  p->clock_hand = (victim_idx + 1) % p->resident_count;
  uint64 victim_va = p->resident_pages[victim_idx];
  fifo_remove(p, victim_va);
  return victim_va;
}

