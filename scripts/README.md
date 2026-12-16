# Repository Scripts (`scripts/`)

This directory contains development, testing, and maintenance automation scripts.

## Available Scripts
- `evolve_policy.py`: Automated AI policy evolution and evaluation harness.
  - Sends **only** existing replacement policies (extracted from `src/kernel/swap.c` and `ai-logs/policies/`), benchmark results, and the isolated `ai_policy.inc` interface contract to an AI API (Gemini, OpenRouter, Mistral, or Grok)—never the full codebase.
  - Writes the generated policy to `src/kernel/ai_policy.inc`, builds with `POLICY=AI_GENERATED` (with automatic compiler-error retry), runs `testswap` and all 5 benchmark workloads in headless QEMU, compares against the current best baseline, and logs all results to `ai-logs/` and `experiments/results/`.
  - Supports multi-iteration hill-climbing (`--iterations N`, `--stop-on-accept`): if a candidate fails or scores worse than the current best baseline, `src/kernel/ai_policy.inc` is reverted to the best baseline and per-workload regression deltas are fed back to the API on the next iteration.
  - Usage:
    ```bash
    cp .env.example .env   # add GEMINI_API_KEY, OPENROUTER_API_KEY, etc.
    python3 scripts/evolve_policy.py --provider gemini --iterations 5
    ```

## Planned Utilities
- `run_qemu.sh`: Convenience wrapper to run QEMU with specific display or serial redirection options.
- `format_code.sh`: Code formatting check to maintain consistent xv6 style.
- `verify_clean_build.sh`: Runs clean compilation with `-Wall -Werror` to prevent warnings.
