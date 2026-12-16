// Hand-crafted AI-evolved policy: Adaptive Clean-First CAR-2Q
// Combines CAR_2Q's T1/T2 scan resistance with clean-first victim selection
// and lightweight timer-driven aging for fast phase-change adaptation.

#define AI_TARGET_T2 10

static void ai_timer_age_tick(struct proc *p) {
  if (p == 0 || p->state != RUNNING || p->pagetable == 0 ||
      p->resident_count <= 0 || p->killed)
    return;

  int count = p->resident_count;
  if (count > MAX_PHY_PAGES)
    count = MAX_PHY_PAGES;

  int cleared_any = 0;
  for (int i = 0; i < count; i++) {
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
  if (cleared_any)
    sfence_vma();
}

static uint64 ai_select_victim_page(struct proc *p) {
  if (p->resident_count <= 0)
    return 0;

  int t2_count = 0;
  for (int i = 0; i < p->resident_count; i++) {
    if (p->is_protected[i])
      t2_count++;
  }

  int sfence_needed = 0;
  int best_idx = -1;
  uint32 best_score = 0xFFFFFFFF;

  // Single-pass scan over resident pages starting at clock_hand:
  // - Promote referenced T1 pages to T2 (up to AI_TARGET_T2)
  // - Demote stale T2 pages if T2 is over target
  // - Score unreferenced candidates: prefer T1 over T2, clean over dirty, low history
  for (int i = 0; i < p->resident_count; i++) {
    int idx = (p->clock_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      if (sfence_needed)
        sfence_vma();
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    int a = (*pte & PTE_A) ? 1 : 0;
    int d = (*pte & PTE_D) ? 1 : 0;

    if (a) {
      *pte &= ~PTE_A;
      sfence_needed = 1;
      p->access_history[idx] = (p->access_history[idx] >> 1) | 0x80;
      if (p->ref_frequency[idx] < 15)
        p->ref_frequency[idx]++;
      if (!p->is_protected[idx] && t2_count < AI_TARGET_T2) {
        p->is_protected[idx] = 1;
        t2_count++;
      }
    } else {
      p->access_history[idx] >>= 1;
      if (p->is_protected[idx] && t2_count > AI_TARGET_T2) {
        p->is_protected[idx] = 0;
        t2_count--;
      }
    }

    uint32 score = (uint32)p->access_history[idx];
    if (p->is_protected[idx])
      score += 128;
    if (d)
      score += 32;
    if (a)
      score += 64;

    if (score < best_score) {
      best_score = score;
      best_idx = idx;
    }
  }

  if (sfence_needed)
    sfence_vma();

  if (best_idx < 0)
    best_idx = p->clock_hand % p->resident_count;

  uint64 victim_va = p->resident_pages[best_idx];
  p->clock_hand = (best_idx + 1) % p->resident_count;
  fifo_remove(p, victim_va);
  return victim_va;
}
