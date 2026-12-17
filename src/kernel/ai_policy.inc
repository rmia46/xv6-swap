// BCAR-Freq: Bounded-Scan Frequency-Guarded CAR (AI_GENERATED Final Policy)
// Combines:
// 1. Proportional T2 target (3/4 of resident_count) for cross-scale universality
// 2. Bounded Step-2 (T2) scan: stops after t2_count/2 + 1 inspections once a dirty fallback is found
// 3. Clean-only T2 frequency guard (ref_frequency up to 2) so hot clean pages survive 1 cold sweep
// 4. Batched sfence_vma() once per eviction instead of per inspected PTE

static void ai_timer_age_tick(struct proc *p) {
  (void)p;
}

static uint64 ai_select_victim_page(struct proc *p) {
  if (p->resident_count <= 0)
    return 0;

  int target_t2 = (p->resident_count * 3) / 4;
  if (target_t2 < 1 && p->resident_count > 1)
    target_t2 = 1;


  int t2_count = 0;
  for (int i = 0; i < p->resident_count; i++) {
    if (p->is_protected[i])
      t2_count++;
  }
  int t1_count = p->resident_count - t2_count;

  int victim_idx = -1;
  int fallback_dirty_idx = -1;
  int sfence_needed = 0;

  // Step 1: If T1 is non-empty and T2 < target_t2, sweep T1
  if (t1_count > 0 && t2_count < target_t2) {
    int attempts = 0;
    int max_attempts = 2 * p->resident_count + 1;
    while (attempts < max_attempts && victim_idx < 0) {
      int idx = p->clock_hand;
      p->clock_hand = (p->clock_hand + 1) % p->resident_count;
      attempts++;
      if (p->is_protected[idx])
        continue;

      acquire(&swap_stats_lock);
      swap_stats.scan_inspections++;
      release(&swap_stats_lock);

      uint64 va = p->resident_pages[idx];
      pte_t *pte = walk(p->pagetable, va, 0);
      if (pte == 0 || !(*pte & PTE_V)) {
        victim_idx = idx;
        break;
      }

      if (*pte & PTE_A) {
        *pte &= ~PTE_A;
        sfence_needed = 1;
        int should_promote = 0;
        if (*pte & PTE_D) {
          should_promote = 1;
        } else {
          p->ref_frequency[idx]++;
          if (p->ref_frequency[idx] >= 2)
            should_promote = 1;
        }
        if (should_promote) {
          p->is_protected[idx] = 1;
          p->ref_frequency[idx] = (*pte & PTE_D) ? 0 : 1;
          t2_count++;
          t1_count--;
          if (t2_count >= target_t2 || t1_count == 0)
            break;
        }
        continue;
      }

      if (!(*pte & PTE_D)) {
        victim_idx = idx;
        break;
      } else if (fallback_dirty_idx < 0) {
        fallback_dirty_idx = idx;
      }

      if (attempts >= p->resident_count && fallback_dirty_idx >= 0) {
        victim_idx = fallback_dirty_idx;
        break;
      }
    }
    if (victim_idx < 0 && fallback_dirty_idx >= 0)
      victim_idx = fallback_dirty_idx;
  }

  // Step 2: Bounded T2 sweep with clean-only frequency guard
  if (victim_idx < 0) {
    int fallback_dirty_t2 = -1;
    int t2_inspected = 0;
    int t2_limit = (t2_count > 2) ? (t2_count / 2 + 1) : 1;
    int attempts = 0;
    int max_attempts = 2 * p->resident_count + 1;

    while (attempts < max_attempts && victim_idx < 0) {
      int idx = p->clock_hand;
      p->clock_hand = (p->clock_hand + 1) % p->resident_count;
      attempts++;
      if (!p->is_protected[idx])
        continue;

      acquire(&swap_stats_lock);
      swap_stats.scan_inspections++;
      release(&swap_stats_lock);
      t2_inspected++;

      uint64 va = p->resident_pages[idx];
      pte_t *pte = walk(p->pagetable, va, 0);
      if (pte == 0 || !(*pte & PTE_V)) {
        victim_idx = idx;
        break;
      }

      if (*pte & PTE_A) {
        *pte &= ~PTE_A;
        sfence_needed = 1;
        if (!(*pte & PTE_D) && p->ref_frequency[idx] < 2)
          p->ref_frequency[idx]++;
      } else if (!(*pte & PTE_D) && p->ref_frequency[idx] > 0 &&
                 attempts < p->resident_count) {
        p->ref_frequency[idx]--;
      } else {
        p->is_protected[idx] = 0;
        p->ref_frequency[idx] = 0;
        t2_count--;
        t1_count++;
        if (!(*pte & PTE_D)) {
          victim_idx = idx;
          break;
        } else if (fallback_dirty_t2 < 0) {
          fallback_dirty_t2 = idx;
        }
      }

      if (t2_inspected >= t2_limit && fallback_dirty_t2 >= 0) {
        victim_idx = fallback_dirty_t2;
        break;
      }
    }
    if (victim_idx < 0 && fallback_dirty_t2 >= 0)
      victim_idx = fallback_dirty_t2;
  }

  // Step 3: Absolute fallback
  if (victim_idx < 0)
    victim_idx = p->clock_hand % p->resident_count;

  if (sfence_needed)
    sfence_vma();

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand =
      victim_idx % (p->resident_count > 1 ? (p->resident_count - 1) : 1);
  fifo_remove(p, victim_va);
  return victim_va;
}
