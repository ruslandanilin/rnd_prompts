---
name: best-of-n
description: Run N parallel isolated attempts in worktrees and select the winner with a deterministic test or eval gate.
disable-model-invocation: true
---

# Best of N

Use Pattern 3 for hard bugs, algorithmic optimization, or tricky implementations backed by a **deterministic**, automated test or eval oracle (`arXiv:2203.07814`, `arXiv:2407.21787`: 15.9% → 56% on SWE-bench Lite with automatic checks). For subjective architecture or UI design without an oracle, use `/council-design`.

## Step 1 — Verify Pre-Flight *Deterministic* Eval Gate

Every Best-of-N run requires a runnable, tamper-resistant oracle before branching (`arXiv:2407.21787`):

1. Confirm the exact runnable `eval_command` (test suite, benchmark script, or verifier command) and scoring rule (`passed` boolean plus numeric `score`, `higher_is_better`).
2. Confirm `locked_paths` (test files, fixtures, and eval scripts that candidates leave untouched to prevent reward-hacking).
3. If no **deterministic** failing check or benchmark exists yet—or existing tests are too weak to distinguish real fixes from shortcuts—stop and run **`/red-green-verify`** first to lock a **tight** verification seam before starting Best-of-N.
4. Run `eval_command` once on the main workspace to record the baseline.

**Completion criterion:** `eval_command`, score direction, `locked_paths`, and main-workspace baseline are explicitly recorded.

## Step 2 — Choose `N` & Launch *Isolated* Worktree Attempts

Set **`N = 3` to `5`** for daily work (each attempt multiplies quota/token cost by `N×`; without automatic checks, sampling plateaus around ~100 attempts).

### Option A — `/run-workflow` Python Template (Recommended)

Run [`resources/best_of_n_workflow.py`](resources/best_of_n_workflow.py) via `run_workflow`:

- `ScriptPath`: absolute path to `skills/best-of-n/resources/best_of_n_workflow.py`
- `Description`: `"Best-of-N: <short goal>"`
- `Args`: `{"task": "<verbatim user task>", "eval_command": "<command>", "n": 3, "model_tier": "inherit", "locked_paths": [...], "higher_is_better": true}`
- Each candidate runs with `workspace="branch"` (isolated clone) and `model` tier (`"inherit"`, `"flash_lite"`, `"flash"`, `"pro"`).
- **Failure-safe `finish` rule:** `parallel()` cancels all sibling attempts if one agent exits without calling `finish`, so candidates always catch failed tests and call `finish` with `passed: false, score: 0.0`.

### Option B — `/swarm` Isolated Worktrees (Interactive or Cross-Model)

When interactive steering or explicit cross-vendor diversity is requested:
1. Call `swarm{action:"models", all:true}` and spawn `N` author workers (`workspace:"branch"` or `"share"`) defaulting to **Gemini 4 Neon (High)** (or `Gemini 4 Hydrogen` for high-`N` throughput) with the **verbatim** task (Pattern 6), `eval_command`, and `locked_paths`, plus 1 **read-only** `@verifier` (`workspace:"inherit"`) pinned to a **different vendor family** (default **Claude Opus (Medium)**).
2. If the user asks for wider cross-vendor exploration across attempts, pin distinct vendor models via `add{model:"..."}`.

**Completion criterion:** All `N` attempts return structured outcomes (`attempt_id`, `passed`, `score`, `metric_summary`, `patch_or_diff`).

## Step 3 — *Deterministic* Selection, Landing & Re-Verification

1. Rank candidates strictly in order:
   - `passed == True` with `locked_paths` untouched and matching `eval_command`
   - Best deterministic finite `score` (`higher_is_better`)
   - Smallest non-empty clean `patch_or_diff` (non-empty diffs ahead of empty diffs; simplicity tie-breaker)
   - Lowest `attempt_id`
2. Inspect the winning diff directly and confirm all `locked_paths` remain untouched.
   > **Trust boundary:** the workflow's `locked_paths` / `eval_command_ran` checks are *advisory*: they parse the candidate's self-reported `patch_or_diff`, `passed`, and `score`, which a candidate can omit or misreport. The authoritative gate is on landing: inspect the real `git diff --name-only` against `locked_paths` and re-run `eval_command` yourself.
3. Land the winning patch onto the main workspace, re-run `eval_command` in the main thread to confirm green, and clean up/kill losing worktrees *after* landing (`kill` permanently deletes worker workspaces).
4. If `0/N` attempts pass, report the highest-diagnostic failure and tighten the `/red-green-verify` seam or switch to `/boost` (paid plans) rather than blindly scaling `N`.

**Completion criterion:** Report (1) N-attempt leaderboard (`Attempt`, `Passed`, `Score`, `Diff Size`, `Selected`), (2) main-workspace re-verification command output, and (3) confirmation that losing worktrees were cleaned up.
