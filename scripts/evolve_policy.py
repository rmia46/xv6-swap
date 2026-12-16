#!/usr/bin/env python3
"""
evolve_policy.py: Automated AI Page-Replacement Policy Evolution & Evaluation

Workflow:
1. Loads API keys (GEMINI_API_KEY / GROK_API_KEY) from .env or environment.
2. Extracts ONLY the existing page-replacement policies from src/kernel/swap.c
   (plus any previously evolved policies in ai-logs/policies/) and their
   benchmark results — never sending the full codebase.
3. Calls Gemini or Grok API to design a new, improved policy conforming to the
   isolated ai_policy.inc interface.
4. Writes the new policy into src/kernel/ai_policy.inc (leaving all other kernel
   and user code untouched).
5. Builds xv6 with POLICY=AI_GENERATED, runs correctness tests (testswap), and
   benchmarks all 5 workloads (sequential, locality, matrix, dirty_stress,
   phase_change) in headless QEMU.
6. Automatically records prompts, responses, policy code, experiment notes, and
   the running evolution log.
"""

import argparse
import json
import os
import pty
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_DIR = os.path.join(REPO_ROOT, "src")
SWAP_C_PATH = os.path.join(SRC_DIR, "kernel", "swap.c")
AI_POLICY_PATH = os.path.join(SRC_DIR, "kernel", "ai_policy.inc")
SUMMARY_MD_PATH = os.path.join(REPO_ROOT, "benchmarks", "processed", "summary.md")
RAW_DIR = os.path.join(REPO_ROOT, "benchmarks", "raw")
RESULTS_CSV_PATH = os.path.join(REPO_ROOT, "benchmarks", "processed", "results.csv")
AI_LOGS_DIR = os.path.join(REPO_ROOT, "ai-logs")
PROMPTS_DIR = os.path.join(AI_LOGS_DIR, "prompts")
RESPONSES_DIR = os.path.join(AI_LOGS_DIR, "responses")
POLICIES_ARCHIVE_DIR = os.path.join(AI_LOGS_DIR, "policies")
EVOLUTION_LOG_PATH = os.path.join(AI_LOGS_DIR, "evolution_log.md")
EXP_RESULTS_DIR = os.path.join(REPO_ROOT, "experiments", "results")

WORKLOADS = ["sequential", "locality", "matrix", "dirty_stress", "phase_change"]

RESULT_REGEX = re.compile(
    r"RESULT\s+workload=(\S+)\s+ticks=(\d+)\s+cycles=(\d+)\s+faults=(\d+)\s+"
    r"swapin=(\d+)\s+reads=(\d+)\s+writes=(\d+)\s+evict_clean=(\d+)\s+"
    r"evict_dirty=(\d+)\s+scan_inspections=(\d+)"
)

POLICY_INTERFACE_CONTRACT = """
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
""".strip()


def load_dotenv(env_path: str) -> None:
    """Load key=value pairs from .env without overriding existing env vars."""
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if (val.startswith('"') and val.endswith('"')) or (
                val.startswith("'") and val.endswith("'")
            ):
                val = val[1:-1]
            if key.startswith("export "):
                key = key[7:].strip()
            if key and not os.environ.get(key):
                os.environ[key] = val


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip()).strip("_").lower()
    return slug[:40] if slug else "ai_policy"


def get_next_sequence_id() -> int:
    max_id = 0
    pattern = re.compile(r"^(?:prompt|response|policy|EXP)-(\d+)-")
    for directory in (PROMPTS_DIR, RESPONSES_DIR, POLICIES_ARCHIVE_DIR, EXP_RESULTS_DIR):
        if not os.path.isdir(directory):
            continue
        for fname in os.listdir(directory):
            m = pattern.match(fname)
            if m:
                max_id = max(max_id, int(m.group(1)))
    return max_id + 1


def extract_policies_from_swap_c() -> str:
    """Extract only the policy implementations from src/kernel/swap.c."""
    with open(SWAP_C_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    sections = []

    # 1. Extract select_victim_page branches (skipping AI_GENERATED hook)
    in_select = False
    current_branch_name = None
    current_lines = []
    for line in lines:
        if line.startswith("static uint64 select_victim_page("):
            in_select = True
            continue
        if in_select:
            if line.startswith("}"):
                if current_branch_name and current_lines:
                    sections.append(
                        f"### Policy: `{current_branch_name}`\n```c\n"
                        + "".join(current_lines).rstrip()
                        + "\n```"
                    )
                break
            m = re.match(r"^#(?:el)?if\s+CURRENT_SWAP_POLICY\s*==\s*(\w+)", line)
            if m:
                if current_branch_name and current_lines:
                    sections.append(
                        f"### Policy: `{current_branch_name}`\n```c\n"
                        + "".join(current_lines).rstrip()
                        + "\n```"
                    )
                pol = m.group(1)
                current_branch_name = None if pol == "SWAP_POLICY_AI_GENERATED" else pol
                current_lines = []
            elif line.startswith("#else"):
                if current_branch_name and current_lines:
                    sections.append(
                        f"### Policy: `{current_branch_name}`\n```c\n"
                        + "".join(current_lines).rstrip()
                        + "\n```"
                    )
                current_branch_name = "SWAP_POLICY_FIFO"
                current_lines = []
            elif line.startswith("#endif"):
                if current_branch_name and current_lines:
                    sections.append(
                        f"### Policy: `{current_branch_name}`\n```c\n"
                        + "".join(current_lines).rstrip()
                        + "\n```"
                    )
                current_branch_name = None
                current_lines = []
            else:
                if current_branch_name:
                    current_lines.append(line)

    # 2. Extract timer aging helper if present
    in_timer = False
    timer_lines = []
    for line in lines:
        if line.startswith("void swap_timer_age_tick("):
            in_timer = True
        if in_timer:
            timer_lines.append(line)
            if line.startswith("}"):
                break
    if timer_lines:
        sections.append(
            "### Timer Aging Hook (`SWAP_POLICY_TIMER_AGING`)\n```c\n"
            + "".join(timer_lines).rstrip()
            + "\n```"
        )

    return "\n\n".join(sections)


def extract_evolved_policies() -> str:
    """Collect any previously AI-generated policies from ai-logs/policies/."""
    if not os.path.isdir(POLICIES_ARCHIVE_DIR):
        return ""
    files = sorted(f for f in os.listdir(POLICIES_ARCHIVE_DIR) if f.endswith(".inc"))
    if not files:
        return ""
    blocks = []
    for fname in files:
        path = os.path.join(POLICIES_ARCHIVE_DIR, fname)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        blocks.append(f"### Previously Evolved Policy: `{fname}`\n```c\n{content}\n```")
    return "\n\n".join(blocks)


def read_optional_file(path: str) -> str:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


def load_baseline_totals() -> list[dict]:
    """Load per-policy totals and per-workload metrics from benchmarks/processed/results.csv."""
    if not os.path.exists(RESULTS_CSV_PATH):
        return []
    by_policy: dict[str, dict] = {}
    with open(RESULTS_CSV_PATH, "r", encoding="utf-8") as f:
        lines = [ln.strip().split(",") for ln in f if ln.strip()]
    if not lines or lines[0][0] != "policy":
        return []
    for row in lines[1:]:
        pol, wl = row[0], row[1]
        if wl not in WORKLOADS:
            continue
        entry = by_policy.setdefault(
            pol,
            {
                "faults": 0,
                "reads": 0,
                "writes": 0,
                "clean": 0,
                "scans": 0,
                "count": 0,
                "workloads": {},
            },
        )
        wl_metrics = {
            "ticks": int(row[2]),
            "cycles": int(row[3]),
            "faults": int(row[4]),
            "swapin": int(row[5]),
            "reads": int(row[6]),
            "writes": int(row[7]),
            "evict_clean": int(row[8]),
            "evict_dirty": int(row[9]),
            "scan_inspections": int(row[10]),
        }
        entry["faults"] += wl_metrics["faults"]
        entry["reads"] += wl_metrics["reads"]
        entry["writes"] += wl_metrics["writes"]
        entry["clean"] += wl_metrics["evict_clean"]
        entry["scans"] += wl_metrics["scan_inspections"]
        entry["workloads"][wl] = wl_metrics
        entry["count"] += 1
    totals = []
    for pol, d in by_policy.items():
        if d["count"] == len(WORKLOADS):
            totals.append(
                {
                    "policy": pol,
                    "faults": d["faults"],
                    "swap_io": d["reads"] + d["writes"],
                    "clean": d["clean"],
                    "scans": d["scans"],
                    "workloads": d["workloads"],
                }
            )
    totals.sort(key=lambda x: (x["swap_io"], x["faults"], x["scans"]))
    return totals


def score_tuple(entry: dict) -> tuple[int, int, int]:
    """Lower is better: prioritize Swap I/O, then Faults, then Scan Inspections."""
    return (entry["swap_io"], entry["faults"], entry["scans"])


def summarize_bench_results(policy_name: str, bench_results: dict) -> dict:
    """Aggregate per-workload median results into a baseline-compatible summary dict."""
    tot_faults = sum(bench_results[w]["faults"] for w in WORKLOADS)
    tot_reads = sum(bench_results[w]["reads"] for w in WORKLOADS)
    tot_writes = sum(bench_results[w]["writes"] for w in WORKLOADS)
    tot_clean = sum(bench_results[w]["evict_clean"] for w in WORKLOADS)
    tot_scans = sum(bench_results[w]["scan_inspections"] for w in WORKLOADS)
    return {
        "policy": policy_name,
        "faults": tot_faults,
        "swap_io": tot_reads + tot_writes,
        "clean": tot_clean,
        "scans": tot_scans,
        "workloads": bench_results,
    }


def format_attempt_feedback(
    iteration: int,
    policy_name: str,
    hypothesis: str,
    status: str,
    candidate_summary: dict | None = None,
    best_baseline: dict | None = None,
    error_detail: str = "",
) -> str:
    """Format detailed feedback on an attempt for subsequent API iterations."""
    lines = [
        f"### Attempt {iteration}: `{policy_name}` — **{status}**",
        f"- **Hypothesis**: {hypothesis}",
    ]
    if candidate_summary and best_baseline:
        d_io = candidate_summary["swap_io"] - best_baseline["swap_io"]
        d_f = candidate_summary["faults"] - best_baseline["faults"]
        d_s = candidate_summary["scans"] - best_baseline["scans"]
        lines.append(
            f"- **Totals vs. Best (`{best_baseline['policy']}`)**: "
            f"Swap I/O={candidate_summary['swap_io']} ({d_io:+d}), "
            f"Faults={candidate_summary['faults']} ({d_f:+d}), "
            f"Scans={candidate_summary['scans']} ({d_s:+d})"
        )
        cand_wls = candidate_summary.get("workloads", {})
        best_wls = best_baseline.get("workloads", {})
        if cand_wls and best_wls:
            lines.append("")
            lines.append("| Workload | Faults (Delta) | Swap I/O (Delta) | Scans (Delta) |")
            lines.append("|---|---|---|---|")
            for wl in WORKLOADS:
                cw = cand_wls[wl]
                bw = best_wls[wl]
                c_io = cw["reads"] + cw["writes"]
                b_io = bw["reads"] + bw["writes"]
                lines.append(
                    f"| `{wl}` | {cw['faults']} ({cw['faults'] - bw['faults']:+d}) | "
                    f"{c_io} ({c_io - b_io:+d}) | "
                    f"{cw['scan_inspections']} ({cw['scan_inspections'] - bw['scan_inspections']:+d}) |"
                )
        lines.append(
            "- **Instruction**: This policy performed WORSE than the current best baseline and was REJECTED. "
            "Do NOT repeat this design; diagnose which workloads regressed above and propose a different mechanism."
        )
    elif error_detail:
        lines.append(f"- **Failure Detail**:\n```\n{error_detail[-1200:]}\n```")
    return "\n".join(lines)


def build_prompt(
    best_baseline: dict | None = None,
    attempt_history: list[str] | None = None,
) -> str:
    baseline_policies = extract_policies_from_swap_c()
    evolved_policies = extract_evolved_policies()
    benchmark_summary = read_optional_file(SUMMARY_MD_PATH)
    evolution_log = read_optional_file(EVOLUTION_LOG_PATH)

    parts = [
        "You are an OS kernel researcher optimizing page replacement in xv6-riscv (`MAX_PHY_PAGES = 16`, `NUM_PAGES = 32` in benchmarks).",
        "Below are ALL existing page replacement policies in the system and their benchmark results across 5 workloads (`sequential`, `locality`, `matrix`, `dirty_stress`, `phase_change`).",
        "Your goal: design a NEW, BETTER page replacement policy that strictly beats the current best baseline in total Swap I/O (reads + writes) and total page faults across all 5 workloads, while keeping scan inspections reasonable and passing all correctness tests (including preferring clean evictions over dirty when appropriate).",
        "",
        POLICY_INTERFACE_CONTRACT,
        "",
        "## Existing Baseline Policies (Extracted from Kernel)",
        baseline_policies,
    ]

    if evolved_policies:
        parts.extend(["", "## Previously AI-Evolved Policies", evolved_policies])

    if benchmark_summary:
        parts.extend(["", "## Benchmark Results of Existing Policies", benchmark_summary])

    if best_baseline:
        parts.extend(
            [
                "",
                "## Current Best Baseline to Beat",
                f"- **Policy**: `{best_baseline['policy']}`",
                f"- **Total Swap I/O**: `{best_baseline['swap_io']}` | **Total Faults**: `{best_baseline['faults']}` | **Total Scans**: `{best_baseline['scans']}`",
            ]
        )

    if evolution_log:
        parts.extend(["", "## Previous AI Evolution Notes", evolution_log])

    if attempt_history:
        parts.extend(
            [
                "",
                "## Feedback From Recent Attempts in This Run (IMPORTANT)",
                "The following candidate(s) were just tested. Any REJECTED or FAILED candidate was reverted and did NOT replace the baseline.",
                "Use the per-workload regression details below to try a genuinely different, better-performing approach:",
                "",
                "\n\n".join(attempt_history),
            ]
        )

    parts.extend(
        [
            "",
            "## Output Format",
            "Respond with a single JSON object (no extra prose outside the JSON) with these exact keys:",
            '- "policy_name": short snake_case name (e.g., "adaptive_clean_arc")',
            '- "hypothesis": 2-4 sentences explaining why this policy improves on the previous ones',
            '- "code": complete C code for `src/kernel/ai_policy.inc` defining `ai_timer_age_tick` and `ai_select_victim_page`',
        ]
    )
    return "\n".join(parts)


def call_gemini(prompt: str, api_key: str, model: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API HTTP {e.code}: {body}") from e

    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError(f"Gemini API returned no candidates: {data}")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts)


def call_grok(prompt: str, api_key: str, model: str) -> str:
    url = "https://api.x.ai/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.4,
        "messages": [
            {
                "role": "system",
                "content": "You are an OS kernel engineer. Return valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Grok API HTTP {e.code}: {body}") from e

    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"Grok API returned no choices: {data}")
    return choices[0].get("message", {}).get("content", "")


def call_mistral(prompt: str, api_key: str, model: str) -> str:
    url = "https://api.mistral.ai/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": "You are an OS kernel engineer. Return valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Mistral API HTTP {e.code}: {body}") from e

    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"Mistral API returned no choices: {data}")
    return choices[0].get("message", {}).get("content", "")


def call_openrouter(prompt: str, api_key: str, model: str) -> str:
    url = "https://openrouter.ai/api/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.4,
        "messages": [
            {
                "role": "system",
                "content": "You are an OS kernel engineer. Return valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenRouter API HTTP {e.code}: {body}") from e

    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"OpenRouter API returned no choices: {data}")
    return choices[0].get("message", {}).get("content", "")


def parse_ai_response(raw_text: str) -> dict:
    text = raw_text.strip()
    # Strip markdown JSON fences if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            text = text[brace_start : brace_end + 1]

    parsed = json.loads(text)
    if "code" not in parsed or not parsed["code"].strip():
        raise ValueError("AI response JSON missing non-empty 'code' field.")
    return {
        "policy_name": parsed.get("policy_name", "ai_evolved"),
        "hypothesis": parsed.get("hypothesis", "No hypothesis provided."),
        "code": parsed["code"].strip(),
    }


def sanitize_policy_code(code: str) -> str:
    if re.search(r"^\s*#\s*include\b", code, re.MULTILINE):
        raise ValueError("Generated policy code must not contain #include directives.")
    if "ai_select_victim_page" not in code:
        raise ValueError("Generated policy code must define ai_select_victim_page.")
    if "ai_timer_age_tick" not in code:
        code = (
            "static void ai_timer_age_tick(struct proc *p) {\n  (void)p;\n}\n\n"
            + code
        )
    return code + "\n"


def build_xv6_ai() -> tuple[bool, str]:
    try:
        subprocess.run(
            ["make", "-C", SRC_DIR, "clean"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        res1 = subprocess.run(
            ["make", "-C", SRC_DIR, "POLICY=AI_GENERATED", "-j4"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        res2 = subprocess.run(
            ["make", "-C", SRC_DIR, "POLICY=AI_GENERATED", "fs.img"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return True, res1.stdout + res2.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stdout or str(e)


def run_qemu_command(cmd_to_send: str, done_marker: str, timeout_sec: int = 30) -> str:
    master, slave = pty.openpty()
    os.set_blocking(master, False)

    qemu_cmd = [
        "qemu-system-riscv64",
        "-machine", "virt",
        "-bios", "none",
        "-kernel", "kernel/kernel",
        "-m", "128M",
        "-smp", "3",
        "-nographic",
        "-global", "virtio-mmio.force-legacy=false",
        "-drive", "file=fs.img,if=none,format=raw,id=x0",
        "-device", "virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0",
    ]
    proc = subprocess.Popen(
        qemu_cmd, stdin=slave, stdout=slave, stderr=slave, cwd=SRC_DIR
    )
    os.close(slave)

    full_output = b""
    start = time.time()
    while time.time() - start < timeout_sec:
        try:
            data = os.read(master, 1024)
            if data:
                full_output += data
                if b"$ " in full_output:
                    break
        except BlockingIOError:
            time.sleep(0.05)

    if b"$ " not in full_output:
        proc.terminate()
        os.close(master)
        raise RuntimeError("Timeout waiting for xv6 shell prompt.")

    os.write(master, (cmd_to_send + "\n").encode("utf-8"))

    cmd_start = time.time()
    while time.time() - cmd_start < timeout_sec:
        try:
            data = os.read(master, 1024)
            if data:
                full_output += data
                text = full_output.decode("latin1", "replace")
                idx = text.find(done_marker)
                if idx != -1 and "$ " in text[idx + len(done_marker) :]:
                    break
                if "panic:" in text or "FAILED:" in text:
                    time.sleep(0.2)
                    break
        except BlockingIOError:
            time.sleep(0.05)

    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
    os.close(master)

    return full_output.decode("latin1", "replace")


def run_correctness_tests() -> tuple[bool, str]:
    output = run_qemu_command("testswap", "ALL SWAP TESTS PASSED!", timeout_sec=45)
    passed = "ALL SWAP TESTS PASSED!" in output and "FAILED:" not in output and "panic:" not in output
    return passed, output


def run_benchmarks(slug: str, num_trials: int) -> dict:
    os.makedirs(RAW_DIR, exist_ok=True)
    results = {}
    keys = [
        "ticks",
        "cycles",
        "faults",
        "swapin",
        "reads",
        "writes",
        "evict_clean",
        "evict_dirty",
        "scan_inspections",
    ]

    for workload in WORKLOADS:
        print(f"  -> Benchmarking {workload} ({num_trials} trials)...", end="", flush=True)
        trial_metrics = []
        raw_log_path = os.path.join(RAW_DIR, f"AI_GENERATED_{slug}_{workload}.log")
        with open(raw_log_path, "w", encoding="utf-8") as log_f:
            log_f.write(f"=== Policy: AI_GENERATED ({slug}) | Workload: {workload} ===\n")
            log_f.write(f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            for trial in range(1, num_trials + 1):
                out = run_qemu_command(f"workload {workload}", "RESULT ", timeout_sec=30)
                log_f.write(f"--- TRIAL {trial} ---\n{out}\n\n")
                m = RESULT_REGEX.search(out)
                if not m:
                    raise RuntimeError(f"Missing RESULT for {workload} trial {trial}")
                trial_metrics.append(
                    {
                        "ticks": int(m.group(2)),
                        "cycles": int(m.group(3)),
                        "faults": int(m.group(4)),
                        "swapin": int(m.group(5)),
                        "reads": int(m.group(6)),
                        "writes": int(m.group(7)),
                        "evict_clean": int(m.group(8)),
                        "evict_dirty": int(m.group(9)),
                        "scan_inspections": int(m.group(10)),
                    }
                )
        median_stats = {
            k: int(statistics.median([t[k] for t in trial_metrics])) for k in keys
        }
        results[workload] = median_stats
        print(
            f" faults={median_stats['faults']}, reads={median_stats['reads']}, "
            f"writes={median_stats['writes']}, scans={median_stats['scan_inspections']}"
        )
    return results


def record_notes(
    seq_id: int,
    provider: str,
    model: str,
    prompt: str,
    raw_response: str,
    parsed: dict,
    build_ok: bool,
    build_log: str,
    test_ok: bool,
    test_log: str,
    bench_results: dict | None,
    status_label: str = "",
    best_baseline: dict | None = None,
) -> dict:
    for d in (PROMPTS_DIR, RESPONSES_DIR, POLICIES_ARCHIVE_DIR, EXP_RESULTS_DIR):
        os.makedirs(d, exist_ok=True)

    slug = slugify(parsed["policy_name"])
    tag = f"{seq_id:03d}-{slug}"
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

    prompt_path = os.path.join(PROMPTS_DIR, f"prompt-{tag}.md")
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(f"# Prompt {seq_id:03d}: {parsed['policy_name']}\n\n")
        f.write(f"- **Date**: {timestamp}\n- **Provider**: {provider} (`{model}`)\n\n")
        f.write(prompt + "\n")

    resp_path = os.path.join(RESPONSES_DIR, f"response-{tag}.md")
    with open(resp_path, "w", encoding="utf-8") as f:
        f.write(f"# AI Response {seq_id:03d}: {parsed['policy_name']}\n\n")
        f.write(f"- **Date**: {timestamp}\n- **Provider**: {provider} (`{model}`)\n\n")
        f.write(f"## Hypothesis\n{parsed['hypothesis']}\n\n")
        f.write(f"## Raw Response\n```\n{raw_response}\n```\n")

    pol_path = os.path.join(POLICIES_ARCHIVE_DIR, f"policy-{tag}.inc")
    with open(pol_path, "w", encoding="utf-8") as f:
        f.write(parsed["code"] + "\n")

    exp_path = os.path.join(EXP_RESULTS_DIR, f"EXP-{tag}.md")
    with open(exp_path, "w", encoding="utf-8") as f:
        f.write(f"# Experiment EXP-{tag}: `{parsed['policy_name']}`\n\n")
        f.write(f"- **Date**: {timestamp}\n")
        f.write(f"- **Provider / Model**: {provider} / `{model}`\n")
        f.write(f"- **Build Status**: {'PASS' if build_ok else 'FAIL'}\n")
        f.write(f"- **Correctness (`testswap`)**: {'PASS' if test_ok else 'FAIL'}\n")
        if status_label:
            f.write(f"- **Selection Outcome**: **{status_label}**\n")
        f.write("\n")
        f.write(f"## Hypothesis\n{parsed['hypothesis']}\n\n")

        if not build_ok:
            f.write(f"## Build Error\n```\n{build_log[-3000:]}\n```\n")
        elif not test_ok:
            f.write(f"## Correctness Test Output\n```\n{test_log[-3000:]}\n```\n")
        elif bench_results:
            f.write("## Benchmark Results (Median)\n\n")
            f.write(
                "| Workload | Faults | Reads | Writes | Clean Evict | Dirty Evict | Scans | Ticks | Cycles |\n"
            )
            f.write("|---|---|---|---|---|---|---|---|---|\n")
            tot_faults = tot_reads = tot_writes = tot_clean = tot_scans = 0
            for wl in WORKLOADS:
                m = bench_results[wl]
                tot_faults += m["faults"]
                tot_reads += m["reads"]
                tot_writes += m["writes"]
                tot_clean += m["evict_clean"]
                tot_scans += m["scan_inspections"]
                f.write(
                    f"| `{wl}` | {m['faults']} | {m['reads']} | {m['writes']} | "
                    f"{m['evict_clean']} | {m['evict_dirty']} | {m['scan_inspections']} | "
                    f"{m['ticks']} | {m['cycles']} |\n"
                )
            f.write(
                f"\n**Totals**: Faults=`{tot_faults}`, Swap I/O=`{tot_reads + tot_writes}`, "
                f"Clean Evicts=`{tot_clean}`, Scans=`{tot_scans}`\n"
            )

            baselines = load_baseline_totals()
            ref_best = best_baseline or (baselines[0] if baselines else None)
            if ref_best:
                tot_io = tot_reads + tot_writes
                diff_f = tot_faults - ref_best["faults"]
                diff_io = tot_io - ref_best["swap_io"]
                f.write("\n## Comparison vs. Previous Best Policies\n\n")
                f.write(
                    f"Best baseline: **{ref_best['policy']}** (Faults=`{ref_best['faults']}`, Swap I/O=`{ref_best['swap_io']}`).  \n"
                    f"Delta vs. `{ref_best['policy']}`: Faults=`{diff_f:+d}`, Swap I/O=`{diff_io:+d}`.\n\n"
                )
                f.write("| Policy | Total Faults | Total Swap I/O | Clean Evicts | Total Scans |\n")
                f.write("|---|---|---|---|---|\n")
                f.write(
                    f"| **{parsed['policy_name']} (NEW)** | **{tot_faults}** | **{tot_io}** | {tot_clean} | {tot_scans} |\n"
                )
                for b in baselines[:3]:
                    f.write(
                        f"| {b['policy']} | {b['faults']} | {b['swap_io']} | {b['clean']} | {b['scans']} |\n"
                    )

    # Append to running evolution log
    if not os.path.exists(EVOLUTION_LOG_PATH):
        with open(EVOLUTION_LOG_PATH, "w", encoding="utf-8") as f:
            f.write("# AI Policy Evolution Log\n\n")
            f.write(
                "| ID | Policy Name | Provider | Build | TestSwap | Total Faults | Total Swap I/O | Total Scans | Hypothesis |\n"
            )
            f.write("|---|---|---|---|---|---|---|---|---|\n")

    tot_f = sum(bench_results[w]["faults"] for w in WORKLOADS) if bench_results else "-"
    tot_io = (
        sum(bench_results[w]["reads"] + bench_results[w]["writes"] for w in WORKLOADS)
        if bench_results
        else "-"
    )
    tot_s = sum(bench_results[w]["scan_inspections"] for w in WORKLOADS) if bench_results else "-"
    hyp_short = parsed["hypothesis"].replace("\n", " ").replace("|", "/")[:140]
    if status_label:
        hyp_short = f"[{status_label}] {hyp_short}"[:140]
    with open(EVOLUTION_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(
            f"| {seq_id:03d} | `{parsed['policy_name']}` | {provider} (`{model}`) | "
            f"{'PASS' if build_ok else 'FAIL'} | {'PASS' if test_ok else 'FAIL'} | "
            f"{tot_f} | {tot_io} | {tot_s} | {hyp_short} |\n"
        )

    return {
        "prompt_path": prompt_path,
        "resp_path": resp_path,
        "pol_path": pol_path,
        "exp_path": exp_path,
    }


def call_provider(provider: str, model: str, prompt: str, api_key: str) -> str:
    if provider == "gemini":
        return call_gemini(prompt, api_key, model)
    if provider == "mistral":
        return call_mistral(prompt, api_key, model)
    if provider == "openrouter":
        return call_openrouter(prompt, api_key, model)
    return call_grok(prompt, api_key, model)


def build_fix_prompt(original_code: str, build_error: str) -> str:
    return (
        "The C code you generated for `src/kernel/ai_policy.inc` failed to compile with `-Wall -Werror`.\n"
        "Fix the compiler error(s) and return the corrected JSON object with `policy_name`, `hypothesis`, and `code`.\n\n"
        f"## Compiler Error\n```\n{build_error[-2500:]}\n```\n\n"
        f"## Your Previous Code\n```c\n{original_code}\n```\n"
    )


def main() -> int:
    load_dotenv(os.path.join(REPO_ROOT, ".env"))

    parser = argparse.ArgumentParser(
        description="Send previous swap policies to an AI API, test the returned policy, and log results."
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "gemini", "mistral", "openrouter", "grok"],
        default="auto",
        help="AI provider to use (default: auto-detect from .env/environment).",
    )
    parser.add_argument("--model", default=None, help="Override model name.")
    parser.add_argument(
        "--trials",
        type=int,
        default=3,
        help="Number of trials per benchmark workload (default: 3).",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=1,
        help="Number of API -> build -> benchmark iterations to run in a loop (default: 1).",
    )
    parser.add_argument(
        "--stop-on-accept",
        action="store_true",
        help="Stop early as soon as a candidate beats the current best baseline.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the prompt that would be sent (verifying only policies are included) and exit.",
    )
    args = parser.parse_args()

    baselines = load_baseline_totals()
    best_baseline = baselines[0] if baselines else None

    if args.dry_run:
        print(build_prompt(best_baseline=best_baseline))
        return 0

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    mistral_key = os.environ.get("MISTRAL_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    grok_key = (
        os.environ.get("GROK_API_KEY", "").strip()
        or os.environ.get("XAI_API_KEY", "").strip()
    )

    provider = args.provider
    if provider == "auto":
        if gemini_key:
            provider = "gemini"
        elif openrouter_key:
            provider = "openrouter"
        elif mistral_key:
            provider = "mistral"
        elif grok_key:
            provider = "grok"
        else:
            print(
                "Error: No API key found. Set GEMINI_API_KEY, OPENROUTER_API_KEY, MISTRAL_API_KEY, or GROK_API_KEY in .env.",
                file=sys.stderr,
            )
            return 1

    if provider == "gemini":
        if not gemini_key:
            print("Error: GEMINI_API_KEY is not set in .env or environment.", file=sys.stderr)
            return 1
        api_key = gemini_key
        model = args.model or os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        print(f"[*] Requesting new policy from Gemini ({model})...")
    elif provider == "mistral":
        if not mistral_key:
            print("Error: MISTRAL_API_KEY is not set in .env or environment.", file=sys.stderr)
            return 1
        api_key = mistral_key
        model = args.model or os.environ.get("MISTRAL_MODEL", "mistral-small-latest")
        print(f"[*] Requesting new policy from Mistral ({model})...")
    elif provider == "openrouter":
        if not openrouter_key:
            print("Error: OPENROUTER_API_KEY is not set in .env or environment.", file=sys.stderr)
            return 1
        api_key = openrouter_key
        model = args.model or os.environ.get(
            "OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"
        )
        print(f"[*] Requesting new policy from OpenRouter ({model})...")
    else:
        if not grok_key:
            print("Error: GROK_API_KEY is not set in .env or environment.", file=sys.stderr)
            return 1
        api_key = grok_key
        model = args.model or os.environ.get("GROK_MODEL", "grok-3")
        print(f"[*] Requesting new policy from Grok ({model})...")

    with open(AI_POLICY_PATH, "r", encoding="utf-8") as f:
        best_ai_policy_code = f.read()

    attempt_history: list[str] = []
    any_accepted = False
    last_build_ok = False
    last_test_ok = False
    total_iterations = max(1, args.iterations)

    for iteration in range(1, total_iterations + 1):
        print(f"\n=== Evolution Iteration {iteration}/{total_iterations} ===")
        if best_baseline:
            print(
                f"[*] Current best baseline: {best_baseline['policy']} "
                f"(Swap I/O={best_baseline['swap_io']}, Faults={best_baseline['faults']}, "
                f"Scans={best_baseline['scans']})"
            )

        prompt = build_prompt(best_baseline=best_baseline, attempt_history=attempt_history)
        raw_response = call_provider(provider, model, prompt, api_key)
        parsed = parse_ai_response(raw_response)
        parsed["code"] = sanitize_policy_code(parsed["code"])

        print(f"[+] Received policy: {parsed['policy_name']}")
        print(f"[+] Hypothesis: {parsed['hypothesis']}")

        max_build_attempts = 3
        build_ok = False
        build_log = ""
        for attempt in range(1, max_build_attempts + 1):
            with open(AI_POLICY_PATH, "w", encoding="utf-8") as f:
                f.write(parsed["code"])

            print(f"[*] Building xv6 with POLICY=AI_GENERATED (attempt {attempt}/{max_build_attempts})...")
            build_ok, build_log = build_xv6_ai()
            if build_ok:
                break
            if attempt < max_build_attempts:
                print("[!] Build failed; sending compiler error back to AI for auto-fix...")
                fix_prompt = build_fix_prompt(parsed["code"], build_log)
                raw_response = call_provider(provider, model, fix_prompt, api_key)
                parsed = parse_ai_response(raw_response)
                parsed["code"] = sanitize_policy_code(parsed["code"])

        test_ok = False
        test_log = ""
        bench_results = None
        status_label = "FAIL (BUILD)"
        candidate_summary = None

        if not build_ok:
            print("[!] Build FAILED. Reverting ai_policy.inc to current best baseline.")
            with open(AI_POLICY_PATH, "w", encoding="utf-8") as f:
                f.write(best_ai_policy_code)
            attempt_history.append(
                format_attempt_feedback(
                    iteration=iteration,
                    policy_name=parsed["policy_name"],
                    hypothesis=parsed["hypothesis"],
                    status=status_label,
                    error_detail=build_log,
                )
            )
        else:
            print("[+] Build succeeded. Running correctness tests (testswap)...")
            test_ok, test_log = run_correctness_tests()
            if not test_ok:
                status_label = "FAIL (TESTSWAP)"
                print("[!] testswap FAILED. Reverting ai_policy.inc to current best baseline.")
                with open(AI_POLICY_PATH, "w", encoding="utf-8") as f:
                    f.write(best_ai_policy_code)
                attempt_history.append(
                    format_attempt_feedback(
                        iteration=iteration,
                        policy_name=parsed["policy_name"],
                        hypothesis=parsed["hypothesis"],
                        status=status_label,
                        error_detail=test_log,
                    )
                )
            else:
                print("[+] testswap PASSED! Running benchmark workloads...")
                bench_results = run_benchmarks(slugify(parsed["policy_name"]), args.trials)
                candidate_summary = summarize_bench_results(parsed["policy_name"], bench_results)

                is_better = best_baseline is None or (
                    score_tuple(candidate_summary) < score_tuple(best_baseline)
                )
                if is_better:
                    status_label = "ACCEPTED (NEW BEST)"
                    any_accepted = True
                    print(
                        f"[+] {parsed['policy_name']} BEAT the baseline! "
                        f"Swap I/O={candidate_summary['swap_io']}, "
                        f"Faults={candidate_summary['faults']}, "
                        f"Scans={candidate_summary['scans']}. Updating baseline."
                    )
                    best_ai_policy_code = parsed["code"]
                    best_baseline = candidate_summary
                    attempt_history.append(
                        format_attempt_feedback(
                            iteration=iteration,
                            policy_name=parsed["policy_name"],
                            hypothesis=parsed["hypothesis"],
                            status=status_label,
                        )
                    )
                else:
                    status_label = "REJECTED (WORSE)"
                    print(
                        f"[-] {parsed['policy_name']} performed WORSE than {best_baseline['policy']} "
                        f"(Swap I/O={candidate_summary['swap_io']} vs {best_baseline['swap_io']}, "
                        f"Faults={candidate_summary['faults']} vs {best_baseline['faults']}). "
                        f"Reverting ai_policy.inc and recording feedback for next attempt."
                    )
                    with open(AI_POLICY_PATH, "w", encoding="utf-8") as f:
                        f.write(best_ai_policy_code)
                    attempt_history.append(
                        format_attempt_feedback(
                            iteration=iteration,
                            policy_name=parsed["policy_name"],
                            hypothesis=parsed["hypothesis"],
                            status=status_label,
                            candidate_summary=candidate_summary,
                            best_baseline=best_baseline,
                        )
                    )

        seq_id = get_next_sequence_id()
        paths = record_notes(
            seq_id=seq_id,
            provider=provider,
            model=model,
            prompt=prompt,
            raw_response=raw_response,
            parsed=parsed,
            build_ok=build_ok,
            build_log=build_log,
            test_ok=test_ok,
            test_log=test_log,
            bench_results=bench_results,
            status_label=status_label,
            best_baseline=best_baseline,
        )

        print(f"\n[+] Iteration {iteration} ({status_label}) logged:")
        print(f"    - Prompt:     {paths['prompt_path']}")
        print(f"    - Response:   {paths['resp_path']}")
        print(f"    - Policy:     {paths['pol_path']}")
        print(f"    - Experiment: {paths['exp_path']}")
        print(f"    - Log:        {EVOLUTION_LOG_PATH}")

        last_build_ok = build_ok
        last_test_ok = test_ok

        if args.stop_on_accept and status_label == "ACCEPTED (NEW BEST)":
            print("[+] --stop-on-accept triggered. Stopping loop.")
            break

    return 0 if (any_accepted or (last_build_ok and last_test_ok)) else 1


if __name__ == "__main__":
    sys.exit(main())
