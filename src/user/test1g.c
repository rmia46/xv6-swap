// clang-format off
#include "kernel/types.h"
#include "kernel/stat.h"
#include "kernel/riscv.h"
#include "kernel/swap.h"
#include "user/user.h"
// clang-format on

#define LARGE_PAGES 256
#define NUM_CHILDREN 4
#define CHILD_PAGES 64

// Test Case 1: Large single-process allocation & swap integrity under 1 GB RAM
void test_1g_large_swap(void) {
  printf("--- test_1g_large_swap: allocating %d pages (%d KB) ---\n",
         LARGE_PAGES, (LARGE_PAGES * PGSIZE) / 1024);
  reset_swap_stats();

  char *ptr = sbrk(LARGE_PAGES * PGSIZE);
  if (ptr == SBRK_ERROR) {
    printf("FAILED: sbrk failed\n");
    exit(1);
  }

  for (int p = 0; p < LARGE_PAGES; p++) {
    char *page = ptr + p * PGSIZE;
    page[0] = (char)((p * 17 + 3) & 0xFF);
    page[PGSIZE - 1] = (char)((p * 31 + 7) & 0xFF);
  }

  for (int p = 0; p < LARGE_PAGES; p++) {
    char *page = ptr + p * PGSIZE;
    char e0 = (char)((p * 17 + 3) & 0xFF);
    char e1 = (char)((p * 31 + 7) & 0xFF);
    if (page[0] != e0 || page[PGSIZE - 1] != e1) {
      printf("FAILED: data mismatch at page %d\n", p);
      exit(1);
    }
  }

  struct swap_stats st;
  get_swap_stats(&st);
  printf("test_1g_large_swap PASSED! (faults=%d reads=%d writes=%d)\n",
         (int)st.fault_total, (int)st.swap_reads, (int)st.swap_writes);
}

// Test Case 2: Multi-process concurrent memory & swap stress under 1 GB RAM
void test_1g_multiprocess(void) {
  printf("--- test_1g_multiprocess: %d children x %d pages ---\n",
         NUM_CHILDREN, CHILD_PAGES);

  for (int c = 0; c < NUM_CHILDREN; c++) {
    int pid = fork();
    if (pid < 0) {
      printf("FAILED: fork failed at child %d\n", c);
      exit(1);
    }
    if (pid == 0) {
      char *ptr = sbrk(CHILD_PAGES * PGSIZE);
      if (ptr == SBRK_ERROR) {
        printf("FAILED: child %d sbrk failed\n", c);
        exit(1);
      }
      for (int p = 0; p < CHILD_PAGES; p++) {
        ptr[p * PGSIZE] = (char)((c * 13 + p) & 0xFF);
      }
      for (int p = 0; p < CHILD_PAGES; p++) {
        char expected = (char)((c * 13 + p) & 0xFF);
        if (ptr[p * PGSIZE] != expected) {
          printf("FAILED: child %d mismatch at page %d\n", c, p);
          exit(1);
        }
      }
      exit(0);
    }
  }

  for (int c = 0; c < NUM_CHILDREN; c++) {
    int status = 0;
    wait(&status);
    if (status != 0) {
      printf("FAILED: child exited with status %d\n", status);
      exit(1);
    }
  }

  printf("test_1g_multiprocess PASSED!\n");
}

int main(int argc, char *argv[]) {
  printf("test1g starting (1 GB RAM configuration)...\n");
  test_1g_large_swap();
  test_1g_multiprocess();
  printf("\nALL 1G RAM TESTS PASSED!\n");
  exit(0);
}
