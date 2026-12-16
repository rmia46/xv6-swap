# Prompt 009: car_enhanced_aging

- **Date**: 2026-12-10 13:26:02 UTC
- **Provider**: gemini (`gemini-3.5-flash-lite`)

You are an OS kernel researcher optimizing page replacement in xv6-riscv (`MAX_PHY_PAGES = 16`, `NUM_PAGES = 32` in benchmarks).
Below are ALL existing page replacement policies in the system and their benchmark results across 5 workloads (`sequential`, `locality`, `matrix`, `dirty_stress`, `phase_change`).
Your goal: design a NEW, BETTER page replacement policy that minimizes total page faults and total swap I/O (reads + writes) across all 5 workloads, while keeping scan inspections reasonable and passing all correctness tests (including preferring clean evictions over dirty when appropriate).

## Isolated Policy Interface (`ai_policy.inc`)

You are writing ONLY the contents of `src/kernel/ai_policy.inc`, which is `#include`d inside `src/kernel/swap.c` when `POLICY=AI_GENERATED` is compiled.
You MUST define these two `static` functions (and any `static` helper functions/variables they need):

1. `static void ai_timer_age_tick(struct proc *p)`
   - Called on every timer interrupt for the running process `p`.
   - Concurrency constraint: MUST NOT acquire spinlocks or sleeplocks, and MUST NOT sleep.
   - Check `if (p == 0 || p->state != RUNNING || p->pagetable == 0 || p->resident_count <= 0 || p->killed) return;`.
   - If you do not need timer-based aging, define it as: `static void ai_timer_age_tick(struct proc *p) { (void)p; }`.

2. `static uint64 ai_select_victim_page(struct proc *p)`
   - Called when a physical frame must be evicted (`p->resident_count >= MAX_PHY_PAGES`, where `MAX_PHY_PAGES == 16`).
   - Must return the virtual address (`uint64 va`) of the chosen victim page, or `0` if `p->resident_count <= 0`.
   - Before returning `va`, you MUST call `fifo_remove(p, va);` to remove it from `p->resident_pages`.
   - Every time you inspect a resident page's PTE, increment `swap_stats.scan_inspections` under `acquire(&swap_stats_lock); ... release(&swap_stats_lock);`.
   - If you clear `PTE_A` on any PTE, call `sfence_vma();` before returning (or after the loop).

### Available Fields on `struct proc *p`:
- `p->resident_pages[MAX_PHY_PAGES]` (`uint64[]`, `MAX_PHY_PAGES = 16`): resident virtual page addresses.
- `p->resident_count` (`int`): current number of resident pages (`0 .. 16`).
- `p->clock_hand` (`int`): persistent per-process cursor (`0 .. resident_count-1`).
- `p->access_history[MAX_PHY_PAGES]` (`uint8[]`): initialized to `0x80` on page-in.
- `p->ref_frequency[MAX_PHY_PAGES]` (`uint8[]`): initialized to `0` on page-in.
- `p->is_protected[MAX_PHY_PAGES]` (`uint8[]`): initialized to `0` on page-in.
- `p->pagetable` (`pagetable_t`): pass to `walk(p->pagetable, va, 0)` to get `pte_t *pte`.

### Available Types, Macros, and Helpers:
- Types: `uint8`, `uint32`, `uint64`, `pte_t`, `struct proc`.
- PTE flags: `PTE_V`, `PTE_U`, `PTE_R`, `PTE_W`, `PTE_X`, `PTE_A` (Accessed), `PTE_D` (Dirty).
- Helpers: `walk(pagetable, va, 0)`, `sfence_vma()`, `fifo_remove(p, va)`, `memset(dst, c, n)`.
- Locks/counters: `swap_stats_lock`, `swap_stats.scan_inspections`, `tickslock`, `ticks` (`uint`, global timer ticks).
- Rules:
  - Do NOT include any `#include` directives.
  - Keep code valid C99 compatible with xv6 (`-Wall -Werror` is enabled; avoid unused variables/functions).
  - Do NOT modify or assume changes to any other kernel file.

## Existing Baseline Policies (Extracted from Kernel)
### Policy: `SWAP_POLICY_TIMER_AGING`
```c
  if (p->resident_count <= 0)
    return 0;

  uint32 min_score = 0xFFFFFFFF;
  int victim_idx = -1;
  int sfence_needed = 0;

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
      sfence_needed = 1;
    }

    uint32 score = (uint32)p->access_history[idx] + ((*pte & PTE_D) ? 32 : 0);
    if (score < min_score) {
      min_score = score;
      victim_idx = idx;
      if (score == 0)
        break;
    }
  }

  if (sfence_needed) {
    sfence_vma();
  }

  if (victim_idx < 0)
    victim_idx = p->clock_hand % p->resident_count;

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand = (victim_idx + 1) % p->resident_count;
  fifo_remove(p, victim_va);
  return victim_va;
```

### Policy: `SWAP_POLICY_DYNAMIC_BIAS`
```c
  if (p->resident_count <= 0)
    return 0;

  uint32 dynamic_bias = compute_dynamic_bias();
  uint32 min_score = 0xFFFFFFFF;
  int victim_idx = -1;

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
    *pte &= ~PTE_A;
    sfence_vma();

    uint32 score = (uint32)p->access_history[idx] + ((*pte & PTE_D) ? dynamic_bias : 0);
    if (score < min_score) {
      min_score = score;
      victim_idx = idx;
    }
  }

  if (victim_idx < 0)
    victim_idx = p->clock_hand % p->resident_count;

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand = (victim_idx + 1) % p->resident_count;
  fifo_remove(p, victim_va);
  return victim_va;
```

### Policy: `SWAP_POLICY_FREQ_AGING`
```c
  if (p->resident_count <= 0)
    return 0;

  uint32 min_score = 0xFFFFFFFF;
  int victim_idx = -1;

  for (int i = 0; i < p->resident_count; i++) {
    int idx = (p->clock_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      // Unmapped or invalid entry; select immediately
      victim_idx = idx;
      break;
    }

    if (*pte & PTE_A) {
      if (p->ref_frequency[idx] < 15) {
        p->ref_frequency[idx]++;
      }
      p->access_history[idx] = (p->access_history[idx] >> 1) | 0x80;
      *pte &= ~PTE_A;
      sfence_vma();
    } else {
      p->ref_frequency[idx] = (p->ref_frequency[idx] * 3) / 4;
      p->access_history[idx] = (p->access_history[idx] >> 1);
    }

    uint32 score = (uint32)p->access_history[idx] +
                   ((uint32)p->ref_frequency[idx] * 16) +
                   ((*pte & PTE_D) ? 32 : 0);
    if (score < min_score) {
      min_score = score;
      victim_idx = idx;
    }
  }

  if (victim_idx < 0)
    victim_idx = p->clock_hand % p->resident_count;

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand = (victim_idx + 1) % p->resident_count;
  fifo_remove(p, victim_va);
  return victim_va;
```

### Policy: `SWAP_POLICY_CAR_2Q`
```c
  if (p->resident_count <= 0)
    return 0;

  #define CAR_T2_TARGET 12

  int t2_count = 0;
  for (int i = 0; i < p->resident_count; i++) {
    if (p->is_protected[i])
      t2_count++;
  }
  int t1_count = p->resident_count - t2_count;

  int victim_idx = -1;
  int fallback_dirty_idx = -1;

  // Step 1: If T1 is not empty and T2 has not exceeded target capacity limit, sweep T1
  if (t1_count > 0 && t2_count < CAR_T2_TARGET) {
    int attempts = 0;
    int max_attempts = 2 * p->resident_count + 1;

    while (attempts < max_attempts && victim_idx < 0) {
      int idx = p->clock_hand;
      p->clock_hand = (p->clock_hand + 1) % p->resident_count;
      attempts++;

      // Skip pages in T2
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
        // Accessed: clear hardware bit
        *pte &= ~PTE_A;
        sfence_vma();

        // Dirty pages are expensive to write out: promote to T2 to avoid swap writes.
        // Clean pages are promoted if re-referenced, otherwise kept in T1 for cheap eviction.
        int should_promote = 0;
        if (*pte & PTE_D) {
          should_promote = 1;
        } else {
          p->access_history[idx]++;
          if (p->access_history[idx] >= 2)
            should_promote = 1;
        }

        if (should_promote) {
          p->is_protected[idx] = 1;
          p->access_history[idx] = 0;
          t2_count++;
          t1_count--;

          // If T2 reached target capacity or T1 is empty, switch to T2 sweep
          if (t2_count >= CAR_T2_TARGET || t1_count == 0)
            break;
        }
        continue;
      }

      // PTE_A == 0: Candidate victim in T1. Prefer clean pages.
      if (!(*pte & PTE_D)) {
        victim_idx = idx;
        break;
      } else {
        if (fallback_dirty_idx < 0)
          fallback_dirty_idx = idx;
      }

      if (attempts >= p->resident_count && fallback_dirty_idx >= 0) {
        victim_idx = fallback_dirty_idx;
        break;
      }
    }

    if (victim_idx < 0 && fallback_dirty_idx >= 0) {
      victim_idx = fallback_dirty_idx;
    }
  }

  // Step 2: If no victim found in T1 (or T1 is empty, or T2 exceeded target capacity), sweep T2
  if (victim_idx < 0) {
    int fallback_dirty_t2 = -1;
    int attempts = 0;
    int max_attempts = 2 * p->resident_count + 1;

    while (attempts < max_attempts && victim_idx < 0) {
      int idx = p->clock_hand;
      p->clock_hand = (p->clock_hand + 1) % p->resident_count;
      attempts++;

      // Skip pages in T1
      if (!p->is_protected[idx])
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
        // Second chance in T2
        *pte &= ~PTE_A;
        sfence_vma();
      } else {
        // PTE_A == 0: Candidate for demotion to T1 or eviction from T2
        // Demote to T1 so a truly cold/clean page in T1 can be chosen as victim
        p->is_protected[idx] = 0;
        t2_count--;
        t1_count++;

        if (!(*pte & PTE_D)) {
          victim_idx = idx;
          break;
        } else {
          if (fallback_dirty_t2 < 0)
            fallback_dirty_t2 = idx;
        }
      }

      if (attempts >= p->resident_count && fallback_dirty_t2 >= 0) {
        victim_idx = fallback_dirty_t2;
        break;
      }
    }

    if (victim_idx < 0 && fallback_dirty_t2 >= 0) {
      victim_idx = fallback_dirty_t2;
    }
  }

  // Step 3: Absolute fallback
  if (victim_idx < 0) {
    victim_idx = p->clock_hand % p->resident_count;
  }

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand = victim_idx % (p->resident_count > 1 ? (p->resident_count - 1) : 1);
  fifo_remove(p, victim_va);
  return victim_va;
```

### Policy: `SWAP_POLICY_ADAPTIVE_CLOCK`
```c
  if (p->resident_count <= 0)
    return 0;

  uint32 min_score = 0xFFFFFFFF;
  int victim_idx = -1;

  for (int i = 0; i < p->resident_count; i++) {
    int idx = (p->clock_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      // Unmapped or invalid entry; select immediately
      victim_idx = idx;
      break;
    }

    uint8 accessed = (*pte & PTE_A) ? 1 : 0;
    p->access_history[idx] = (p->access_history[idx] >> 1) | (accessed << 7);
    *pte &= ~PTE_A;
    sfence_vma();

    uint32 score = (uint32)p->access_history[idx] + ((*pte & PTE_D) ? 32 : 0);
    if (score < min_score) {
      min_score = score;
      victim_idx = idx;
    }
  }

  if (victim_idx < 0)
    victim_idx = p->clock_hand % p->resident_count;

  uint64 victim_va = p->resident_pages[victim_idx];
  p->clock_hand = (victim_idx + 1) % p->resident_count;
  fifo_remove(p, victim_va);
  return victim_va;
```

### Policy: `SWAP_POLICY_ENHANCED_CLOCK`
```c
  if (p->resident_count <= 0)
    return 0;

  int original_hand = p->clock_hand;

  // Step 1: Scan for Class 0 (A=0, D=0). Do not modify Accessed bits.
  for (int i = 0; i < p->resident_count; i++) {
    int idx = (original_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (!(*pte & PTE_A) && !(*pte & PTE_D)) {
      // Found Class 0 victim
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }
  }

  // Step 2: Scan for Class 1 (A=0, D=1). For each page with A=1 examined, clear PTE_A and sfence_vma().
  for (int i = 0; i < p->resident_count; i++) {
    int idx = (original_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (!(*pte & PTE_A) && (*pte & PTE_D)) {
      // Found Class 1 victim
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (*pte & PTE_A) {
      *pte &= ~PTE_A;
      sfence_vma();
    }
  }

  // Step 3: Repeat Step 1 looking for Class 0 (A=0, D=0).
  for (int i = 0; i < p->resident_count; i++) {
    int idx = (original_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (!(*pte & PTE_A) && !(*pte & PTE_D)) {
      // Found Class 0 victim
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }
  }

  // Step 4: Repeat Step 2 looking for Class 1 (A=0, D=1) (or first candidate).
  for (int i = 0; i < p->resident_count; i++) {
    int idx = (original_hand + i) % p->resident_count;
    uint64 va = p->resident_pages[idx];

    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (!(*pte & PTE_A) && (*pte & PTE_D)) {
      // Found Class 1 victim
      p->clock_hand = (idx + 1) % p->resident_count;
      fifo_remove(p, va);
      return va;
    }

    if (*pte & PTE_A) {
      *pte &= ~PTE_A;
      sfence_vma();
    }
  }

  // Fallback: evict at original_hand
  int fallback_idx = original_hand % p->resident_count;
  uint64 va = p->resident_pages[fallback_idx];
  p->clock_hand = (fallback_idx + 1) % p->resident_count;
  fifo_remove(p, va);
  return va;
```

### Policy: `SWAP_POLICY_CLOCK`
```c
  if (p->resident_count <= 0)
    return 0;

  int original_hand = p->clock_hand;
  int attempts = 0;
  // Maximum 2 full loops across all resident pages: in loop 1, Accessed bits get cleared.
  // In loop 2, at least one page with PTE_A==0 is guaranteed to be chosen.
  int max_attempts = 2 * p->resident_count + 1;

  while (attempts < max_attempts) {
    int idx = p->clock_hand;
    uint64 va = p->resident_pages[idx];

    // Advance clock hand to next resident page
    p->clock_hand = (p->clock_hand + 1) % p->resident_count;
    attempts++;

    // Count inspection
    acquire(&swap_stats_lock);
    swap_stats.scan_inspections++;
    release(&swap_stats_lock);

    pte_t *pte = walk(p->pagetable, va, 0);
    if (pte == 0 || !(*pte & PTE_V)) {
      // Unmapped or invalid entry; evict it
      fifo_remove(p, va);
      return va;
    }

    if (*pte & PTE_A) {
      // Second chance: clear Accessed bit and flush TLB so MMU will set it again on access
      *pte &= ~PTE_A;
      sfence_vma();
    } else {
      // Found candidate with Accessed == 0
      fifo_remove(p, va);
      return va;
    }
  }

  // Fallback: evict at original_hand
  int fallback_idx = original_hand % p->resident_count;
  uint64 va = p->resident_pages[fallback_idx];
  fifo_remove(p, va);
  return va;
```

### Policy: `SWAP_POLICY_FIFO`
```c
  if (p->resident_count <= 0)
    return 0;

  // Scan inspection count
  acquire(&swap_stats_lock);
  swap_stats.scan_inspections++;
  release(&swap_stats_lock);

  // Dequeue oldest page
  uint64 va = p->resident_pages[p->clock_hand];
  fifo_remove(p, va);
  return va;
```

### Timer Aging Hook (`SWAP_POLICY_TIMER_AGING`)
```c
void swap_timer_age_tick(struct proc *p) {
#if CURRENT_SWAP_POLICY == SWAP_POLICY_AI_GENERATED
  ai_timer_age_tick(p);
#elif CURRENT_SWAP_POLICY == SWAP_POLICY_TIMER_AGING
  if (p == 0 || p->state != RUNNING || p->pagetable == 0 || p->resident_count <= 0 || p->killed)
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

  if (cleared_any) {
    sfence_vma();
  }
#else
  (void)p;
#endif
}
```

## Previously AI-Evolved Policies
### Previously Evolved Policy: `policy-008-hybrid_car_aging.inc`
```c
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
  int sfence_needed = 0;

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
    }

    uint32 score = (uint32)p->access_history[idx] + ((*pte & PTE_D) ? 64 : 0);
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
```

## Benchmark Results of Existing Policies
# Page Replacement Subsystem Benchmark Summary

Generated on: 2026-11-07 10:39:48 UTC  
Configuration: 3 trials per workload, reporting median values.  
Hardware Invariants: `MAX_PHY_PAGES = 16`, `NUM_PAGES = 32`.  

### Workload: `sequential`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 160 | 20 | 5471348331 |
| **CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 320 | 17 | 4686907593 |
| **ENHANCED_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 3040 | 17 | 4797340072 |
| **ADAPTIVE_CLOCK** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 5149619144 |
| **CAR_2Q** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 1763 | 15 | 4283212789 |
| **FREQ_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 5444479992 |
| **DYNAMIC_BIAS** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 19 | 5331612141 |
| **TIMER_AGING** | 160 / 160 | 160 | 160 | 0 | 160 | 0.0% | 2560 | 15 | 4255703579 |

### Workload: `locality`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 110 / 110 | 110 | 110 | 33 | 77 | 30.0% | 110 | 13 | 3674448484 |
| **CLOCK** | 97 / 97 | 97 | 97 | 26 | 71 | 26.8% | 256 | 9 | 2680869743 |
| **ENHANCED_CLOCK** | 99 / 99 | 99 | 99 | 31 | 68 | 31.3% | 1608 | 9 | 2544658088 |
| **ADAPTIVE_CLOCK** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 9 | 2629974928 |
| **CAR_2Q** | 104 / 104 | 104 | 104 | 44 | 60 | 42.3% | 821 | 12 | 3415551923 |
| **FREQ_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 11 | 3322929885 |
| **DYNAMIC_BIAS** | 107 / 107 | 107 | 107 | 49 | 58 | 45.8% | 1712 | 13 | 3690677697 |
| **TIMER_AGING** | 103 / 103 | 103 | 103 | 42 | 61 | 40.8% | 1648 | 10 | 2655901435 |

### Workload: `matrix`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 12 | 1 | 424214988 |
| **CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 28 | 1 | 417188870 |
| **ENHANCED_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 236 | 1 | 303165846 |
| **ADAPTIVE_CLOCK** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 314278365 |
| **CAR_2Q** | 11 / 11 | 11 | 11 | 0 | 11 | 0.0% | 109 | 1 | 337505317 |
| **FREQ_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 315787200 |
| **DYNAMIC_BIAS** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 2 | 359276581 |
| **TIMER_AGING** | 12 / 12 | 12 | 12 | 0 | 12 | 0.0% | 192 | 1 | 260043825 |

### Workload: `dirty_stress`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 192 | 24 | 6872464850 |
| **CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 384 | 20 | 5488173158 |
| **ENHANCED_CLOCK** | 192 / 192 | 192 | 192 | 108 | 84 | 56.2% | 2168 | 19 | 5558423528 |
| **ADAPTIVE_CLOCK** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 14 | 3818268897 |
| **CAR_2Q** | 139 / 139 | 139 | 139 | 93 | 46 | 66.9% | 1056 | 14 | 4040904957 |
| **FREQ_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 17 | 4714913288 |
| **DYNAMIC_BIAS** | 140 / 140 | 140 | 140 | 90 | 50 | 64.3% | 2240 | 16 | 4361608839 |
| **TIMER_AGING** | 143 / 143 | 143 | 143 | 87 | 56 | 60.8% | 2288 | 12 | 3160156593 |

### Workload: `phase_change`

| Policy | Faults (Total/Swapin) | Disk Reads | Disk Writes | Evict Clean | Evict Dirty | Clean Evict Ratio | Scan Inspections | Ticks | CPU Cycles |
|---|---|---|---|---|---|---|---|---|---|
| **FIFO** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 56 | 6 | 1745429683 |
| **CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 120 | 6 | 1586203994 |
| **ENHANCED_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 1080 | 6 | 1556251165 |
| **ADAPTIVE_CLOCK** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 5 | 1492071638 |
| **CAR_2Q** | 53 / 53 | 53 | 53 | 0 | 53 | 0.0% | 586 | 6 | 1686674825 |
| **FREQ_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 8 | 2080824813 |
| **DYNAMIC_BIAS** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 6 | 1673847137 |
| **TIMER_AGING** | 56 / 56 | 56 | 56 | 0 | 56 | 0.0% | 896 | 4 | 1281978732 |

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
| **TIMER_AGING** | 474 | 474 | 474 | **948** | 129 | 7584 |

## Previous AI Evolution Notes
# AI Policy Evolution Log

| ID | Policy Name | Provider | Build | TestSwap | Total Faults | Total Swap I/O | Total Scans | Hypothesis |
|---|---|---|---|---|---|---|---|---|
| 008 | `hybrid_car_aging` | gemini (`gemini-3.5-flash-lite`) | FAIL | FAIL | - | - | - | We combine the dual-list protection mechanism of CAR with fine-grained aging history and dirty-page penalty weighting. This ensures robust r |

## Output Format
Respond with a single JSON object (no extra prose outside the JSON) with these exact keys:
- "policy_name": short snake_case name (e.g., "adaptive_clean_arc")
- "hypothesis": 2-4 sentences explaining why this policy improves on the previous ones
- "code": complete C code for `src/kernel/ai_policy.inc` defining `ai_timer_age_tick` and `ai_select_victim_page`
