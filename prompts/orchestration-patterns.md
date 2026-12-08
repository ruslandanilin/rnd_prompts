# Orchestration Patterns: Copy-Paste Antigravity Prompt Templates

## Usage Instructions

Copy any template below directly into the **Antigravity App** or **Antigravity CLI**, replace all `[BRACKETED_PLACEHOLDERS]` with your concrete task details, and run.
- Not sure which pattern fits? Consult [`docs/pattern-selection-guide.md`](../docs/pattern-selection-guide.md) or invoke [`/orchestrate`](../skills/orchestrate/SKILL.md) to classify your task interactively.
- For empirical rationale and failure modes behind each pattern, see [`docs/source-analysis.md`](../docs/source-analysis.md).

---

## Quick Index

| Pattern | Primary Trigger | Antigravity Command / Primitive | Related Package Skill / Agent / Prompt |
|---|---|---|---|
| **0. Single Thread (Baseline)** | Simple, bounded, or tightly sequential task | Default chat, `Orchestrator` mode, `/plan /grill-me` | [`/orchestrate`](../skills/orchestrate/SKILL.md) |
| **1. Separate Builder & Verifier** | Medium-to-high consequence single-stream change | `invoke_subagent` or `/swarm` (`@verifier`) | [`agents/independent-verifier.md`](../agents/independent-verifier.md), [`/red-green-verify`](../skills/red-green-verify/SKILL.md) |
| **2. Split Work into Lanes** | Cleanly separable modules with zero file overlap | `/swarm` with disjoint lane paths | [`/orchestrate`](../skills/orchestrate/SKILL.md) |
| **3. Best of N** | Hard problem + deterministic test/eval oracle | `/best-of-n` or `/run-workflow` (`workspace="branch"`) | [`/best-of-n`](../skills/best-of-n/SKILL.md), [`best_of_n_workflow.py`](../skills/best-of-n/resources/best_of_n_workflow.py) |
| **4. Council of Models** | Open-ended architecture, API, or visual/UX design | `/council-design` or `/swarm` (`swarm{action:"models"}`) | [`/council-design`](../skills/council-design/SKILL.md) |
| **5. Team of Reviewers** | Large diff, PR gate, or AI-generated multi-file code | `/deslop-review` or `/swarm` read-only lenses | [`/deslop-review`](../skills/deslop-review/SKILL.md), [`prompts/deslop-multi-family-review.md`](deslop-multi-family-review.md), [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md), [`agents/review-reconciler.md`](../agents/review-reconciler.md) |
| **6. Pass Instructions Verbatim** | Any coordinator-to-worker delegation | Structural wrapper inside `/swarm`, `/orchestrate`, `/council-design` | [`/council-design`](../skills/council-design/SKILL.md), [`/orchestrate`](../skills/orchestrate/SKILL.md) |
| **7. Super Team Agent Loop** | Major greenfield build or complex subsystem | Staged `/council-design` → `/red-green-verify` + `/swarm` → `/deslop-review` | [`prompts/red-green-preloop.md`](red-green-preloop.md), [`prompts/deslop-multi-family-review.md`](deslop-multi-family-review.md) |

---

## Pattern 0: Single Thread (Baseline)

### When to Use
- Simple, localized, or tightly sequential tasks where step `N+1` depends on step `N` (`-39% to -70%` protection against sequential multi-agent loss).
- **Avoid when:** The task requires blind design exploration (use Pattern 4), risky diffs needing fresh-context verification (use Pattern 1), or cleanly separable directories (use Pattern 2).

### Inputs
- `[TASK_GOAL]`: Concrete outcome requested.
- `[TARGET_FILES]`: Exact files or folders allowed to be edited.
- `[CONSTRAINTS]`: Negative constraints (e.g., no new dependencies, preserve public signatures).
- `[VERIFY_CMD]`: Runnable deterministic verification command (`pytest`, `npm test`, `/browser`, etc.).

### Antigravity Invocation
- Run directly in your main Antigravity chat thread (optionally select the `Orchestrator` model mode for an in-thread planner/executor split).
- If requirements have open trade-offs, run [`/system-design-first`](../skills/system-design-first/SKILL.md) ([`prompts/system-design-first.md`](system-design-first.md)) or prefix with `/plan /grill-me [TASK_GOAL]` before editing.

### Model-Family Roles
- **Single Executor (`Builder Family` or `Orchestrator`):** Handles planning, implementation, and running `[VERIFY_CMD]` in one thread.

### Prompt Template
```prompt
Goal: [TASK_GOAL]
Scope & Target Files: Edit only [TARGET_FILES].
Constraints: [CONSTRAINTS]. Leave unrelated files untouched.
Verification: Run `[VERIFY_CMD]` after your final edit and report the verbatim command and output.
```

### Expected Output
- Minimal diff confined to `[TARGET_FILES]`.
- Exact `[VERIFY_CMD]` command executed with passing output.

---

## Pattern 1: Separate Builder and Verifier

### When to Use
- Medium-to-high consequence changes where same-thread confirmation bias or self-preference (`arXiv:2310.01798`, `arXiv:2404.13076`) could hide subtle spec drift.
- Pair naturally with [`prompts/red-green-preloop.md`](red-green-preloop.md) / [`/red-green-verify`](../skills/red-green-verify/SKILL.md) when behavior is testable.
- **Avoid when:** Trivial 1–5 line edits or changes already exhaustively verified by deterministic compiler/test gates.

### Inputs
- `[TASK_GOAL]`: Verbatim user request (passed unparaphrased to the Verifier per Pattern 6).
- `[TARGET_FILES]`: Scope of implementation edits.
- `[VERIFY_CMD]`: Automated tests, linter, or reproduction script to run.

### Antigravity Invocation
- **Option A (`invoke_subagent`):** Implement in main thread, then invoke [`agents/independent-verifier.md`](../agents/independent-verifier.md) in a fresh read-only thread.
- **Option B (`/swarm`):** Prefix with `/swarm`, call `swarm{action:"models"}`, and pin Builder to **Gemini 4 Neon (High)** (or **Neon XHigh** for complex/security seams) and `@verifier` strictly to a **different vendor family** (**Claude Opus (Medium)** for Neon builds).

### Model-Family Roles
- **`Builder Family`:** Main thread or `/swarm` worker implementing the change (default **Gemini 4 Neon (High)**; **Neon (XHigh)** for architecture/security-critical changes).
- **`Verifier Family` (`!= Builder Family` when plan permits):** Fresh read-only subagent inspecting the diff and running `[VERIFY_CMD]` (`read_file`, `run_command`, `send_message` only; zero edit tools)—default **Claude Opus (Medium)** (Anthropic) when Builder is Google Neon.
- **Single-Family Fallback:** On single-family plans (`Gemini 4 Hydrogen`), still spawn a fresh isolated subagent thread so the Verifier has zero builder-turn anchoring.

### Prompt Template
**Original X-Post Prompt (for reference):**
> Start one fresh subagent as a read-only verifier. Have it check whether this diff does what I asked for.

**Antigravity Copy-Paste Prompt:**
```prompt
Implement the following request verbatim:
"""
[TASK_GOAL]
"""
Edit only [TARGET_FILES]. Once complete, do NOT self-certify. Spawn a fresh read-only verifier subagent (using agents/independent-verifier.md on a different model family if available, otherwise a clean-context subagent) with:
1. The exact verbatim request above.
2. The full diff (`git diff`).
3. Instructions to inspect the diff, run `[VERIFY_CMD]` without editing any files or weakening tests, and report PASS or FAIL with exact discrepancies.
Fix any verified discrepancies and re-run the fresh verifier until PASS.
```

### Expected Output
- Implementation diff in `[TARGET_FILES]`.
- Independent Verifier report (`PASS` / `FAIL`), verbatim `[VERIFY_CMD]` output, and explicit confirmation that the diff satisfies `[TASK_GOAL]`.

---

## Pattern 2: Split Work into Parallel Lanes

### When to Use
- Tasks that divide cleanly across **non-overlapping folders, modules, or tracks** with explicit interface contracts (`+80.8%` on independent subproblems).
- **Avoid when:** Steps depend sequentially (`-39% to -70%`), workers touch overlapping files (`~30%` drop, `arXiv:2601.13295`), or the task is a small localized bug fix (`arXiv:2610.10263`).

### Inputs
- `[TASK_GOAL]`: Verbatim overall objective (passed verbatim to every worker via Pattern 6).
- `[LANE_1_PATHS]`, `[LANE_2_PATHS]`, `[LANE_3_PATHS]`: Disjoint directory/file ownership boundaries.
- `[INTERFACE_CONTRACT]`: Shared API/schema/types pinned before parallel work starts.
- `[INTEGRATION_VERIFY_CMD]`: End-to-end check verifying all lanes work together.

### Antigravity Invocation
- Run `/swarm` (available on all plans in App and CLI). Call `swarm{action:"models", all:true}` to resolve live picker strings, use `workspace: "share"` or `"branch"` if workers compile/test concurrently, and assign `1 @verifier per 2–4 workers` (`workspace: "inherit"`).

### Model-Family Roles
- **`Coordinator`:** Main thread (default **Gemini 4 Neon (High)**, or **Neon (XHigh)** for architectural partitioning) pinning `[INTERFACE_CONTRACT]` and running final integration.
- **`Lane Workers` (`Builder Family`):** Parallel `@lane-*` workers defaulting to **Gemini 4 Neon (High)** (**Neon (XHigh)** on architecture/security-heavy lanes) with strict negative file constraints (`must not touch` other lanes).
- **`@verifier` (`Verifier Family != Builder Family` when available):** Default **Claude Opus (Medium)** (Anthropic) to audit cross-lane boundaries and run `[INTEGRATION_VERIFY_CMD]`.
- **Single-Family Fallback:** All workers run on the active model with isolated contexts; `@verifier` runs in a clean read-only thread.

### Prompt Template
**Original X-Post Prompt (for reference):**
> Start three subagents in parallel: one for the frontend in web/, one for the backend in api/, and one for docs in docs/. Each one edits only files in its own folder. When all three finish, check that the parts work together.

**Antigravity Copy-Paste Prompt:**
```prompt
/swarm Implement the following user request verbatim:
"""
[TASK_GOAL]
"""

Shared Interface Contract (pinned, do not break): [INTERFACE_CONTRACT]

Check `swarm{action:"models", all:true}` and split into parallel lanes with strict non-overlapping file ownership (default lanes on Gemini 4 Neon High; use Neon XHigh for complex architecture/security lanes):
- @lane-1 owns ONLY [LANE_1_PATHS] (must not touch any other path).
- @lane-2 owns ONLY [LANE_2_PATHS] (must not touch any other path).
- @lane-3 owns ONLY [LANE_3_PATHS] (must not touch any other path).
Pass the verbatim request above to every worker before their lane scope. When building concurrently, give workers isolated copies or clean non-colliding workspaces.

Add a read-only @verifier strictly on a different vendor family (default Claude Opus Medium; fallback to a fresh isolated thread only if single-family) to audit cross-lane interface alignment and run `[INTEGRATION_VERIFY_CMD]` once all lanes report complete.
```

### Expected Output
- Per-lane completion summaries posted on the `/swarm` board (`#seq` references).
- Cross-lane integration diff check + passing verbatim `[INTEGRATION_VERIFY_CMD]` output from `@verifier`.

---

## Pattern 3: Best of N (Deterministic Eval Selection)

### When to Use
- Hard optimization, algorithmic, or tricky bug-fix problems where a **fast, deterministic automated test/eval suite** exists (`15.9% → 56%`, `arXiv:2407.21787`).
- If no deterministic eval exists yet, run [`/red-green-verify`](../skills/red-green-verify/SKILL.md) (Phase A) first to lock one.
- **Avoid when:** Open-ended tasks with no automated eval (use Pattern 4), or trivial tasks where `N×` tokens are wasted.

### Inputs
- `[TASK_GOAL]`: Verbatim problem statement or optimization target.
- `[N_ATTEMPTS]`: Number of parallel attempts (typically `3`–`5`; plateaus without automated checks).
- `[EVAL_CMD]`: Deterministic scoring/test command (e.g., `pytest`, benchmark harness).
- `[TARGET_FILES]`: Allowed code scope (explicitly excluding `[EVAL_CMD]` test files).

### Antigravity Invocation
- **Option A (Package Skill — Recommended):** `/best-of-n [TASK_GOAL]` using [`skills/best-of-n/SKILL.md`](../skills/best-of-n/SKILL.md) and [`skills/best-of-n/resources/best_of_n_workflow.py`](../skills/best-of-n/resources/best_of_n_workflow.py).
- **Option B (`/run-workflow`):** Invoke `parallel(range(N), lambda i: agent(..., workspace="branch", schema=...))`.
- **Option C (`/boost`):** On paid plans, use `/boost [TASK_GOAL]` for iterative single-problem deep reasoning without a custom `N`-way eval script.

### Model-Family Roles
- **`Solver Pool` (`Builder Family` or mixed `flash`/`pro` tiers):** `N` isolated workers exploring distinct solution paths in separate Git worktrees (`workspace: "branch"`).
- **`Deterministic Eval Gate`:** Automated `[EVAL_CMD]` score (never LLM self-judging alone).

### Prompt Template
**Original X-Post Prompt (for reference):**
> Run five subagents in parallel on Gemini 4 Hydrogen, each trying to optimize this in its own worktree. Score each attempt on the evals, pick the best one, and tell me the result.

**Antigravity Copy-Paste Prompt:**
```prompt
/best-of-n Run [N_ATTEMPTS] isolated attempts in parallel (`workspace="branch"` git worktrees) to solve the following request verbatim:
"""
[TASK_GOAL]
"""
Scope: Workers may edit [TARGET_FILES] only.
Non-Weakening Rule: Workers MUST NOT modify, skip, or weaken `[EVAL_CMD]` or its test fixtures.

Score every finished attempt strictly by running `[EVAL_CMD]` in its worktree. Rank all [N_ATTEMPTS] attempts in a scorecard (exit code, primary metric, diff size), promote ONLY the highest-scoring clean winner to the main branch, and report the comparison summary.
```

### Expected Output
- Scorecard table across all `[N_ATTEMPTS]` worktrees (`Attempt # | Eval Status | Metric/Score | Diff Size | Notes`).
- Winning patch applied cleanly plus verbatim passing `[EVAL_CMD]` output.

---

## Pattern 4: Council of Models (Blind Multi-Family Design)

### When to Use
- Open-ended, subjective, or high-leverage decisions without deterministic pass/fail tests: system architecture, API boundaries, UX flows, or visual design (`arXiv:2406.04692`, `arXiv:2404.18796`).
- **Avoid when:** Routine implementation or tasks with clear automated tests (use Pattern 1 or Pattern 3).

### Inputs
- `[DESIGN_QUESTION]`: Verbatim architectural/design problem + requirements (Pattern 6).
- `[CONSTRAINTS]`: Non-negotiable constraints (latency, dependencies, compatibility).
- `[COUNCIL_FAMILIES]`: `2–3` distinct model families available in your picker (e.g., `Gemini`, `Claude`, `OpenAI`), or `Single-Family Fresh-Thread Mode`.

### Antigravity Invocation
- **Option A (Package Skill — Recommended):** `/council-design [DESIGN_QUESTION]` ([`skills/council-design/SKILL.md`](../skills/council-design/SKILL.md)).
- **Option B (`/swarm`):** Check live models via `swarm{action:"models", all:true}` and assign **strictly 1 proposer seat per distinct vendor family** (balanced cross-family judges; Synthesizer on **Gemini 4 Neon (XHigh)**).
- **Pre-Design Clarification:** Run [`/system-design-first`](../skills/system-design-first/SKILL.md) ([`prompts/system-design-first.md`](system-design-first.md)) or `/plan /grill-me [DESIGN_QUESTION]` first if requirements themselves are unclear.

### Model-Family Roles
- **`Council Members` (`[COUNCIL_FAMILIES]` — 1 seat per distinct vendor family):** **Gemini 4 Neon (XHigh)** *(Google)* + **Claude Opus (Medium)** *(Anthropic; optionally Opus High for major greenfield forks)* + a **3rd vendor family** (e.g., OpenAI) whenever available. On 2-family plans, run 2 cross-family proposers rather than giving one vendor 2 of 3 seats.
- **`Blind Judges` (Balanced across `[COUNCIL_FAMILIES]`):** Fresh threads spanning **Gemini 4 Neon (High/XHigh)** + **Claude Opus (Medium)** + **3rd vendor** (if available) scoring anonymized `Proposal A / B / C` with **all model names/author hints stripped** (`arXiv:2404.13076`).
- **`Synthesizer`:** **Gemini 4 Neon (XHigh)** (locks backbone & flaw-targeted grafts *before* Identity Reveal).
- **Single-Family Fallback:** Run 3 isolated fresh threads with distinct architectural lenses (e.g., Minimalist, Extensible, Failure-Resilient), strip labels to `Proposal A/B/C`, and score in fresh judge threads.

### Prompt Template
**Original X-Post Prompt (for reference):**
> Ask Gemini 4 Carbon, Gemini 4 Neon, and Claude Opus 5.5 each for one independent design. Have three fresh agents on Gemini 4 Carbon, Gemini 4 Neon, and Claude Opus 5.5 score the designs with model names hidden. Merge the best ideas into the winner.

**Antigravity Copy-Paste Prompt:**
```prompt
/council-design Run a 3-stage blind Council of Models for the following design question verbatim:
"""
[DESIGN_QUESTION]
"""
Constraints: [CONSTRAINTS]

Stage 1 (Independent Proposals — read-only, strict cross-family spread): Check `swarm{action:"models", all:true}` and dispatch 1 isolated proposer per distinct vendor family in [COUNCIL_FAMILIES] (default: Gemini 4 Neon XHigh + Claude Opus Medium + 3rd vendor such as OpenAI if available; run 2 cross-family proposers on 2-family plans, or 3 distinct architectural personas in fresh threads if single-family). Each outputs a concise proposal covering architecture, trade-offs, failure modes, and verification plan.
Stage 2 (Blind Scoring — fresh threads, balanced vendor seats): Strip all model names and provenance; label drafts strictly `Proposal A`, `Proposal B`, `Proposal C` in randomized order. Dispatch fresh judge threads balanced evenly across [COUNCIL_FAMILIES] (Neon High/XHigh + Opus Medium + 3rd vendor if available) to score each draft on clarity, simplicity, constraint fit, and risk.
Stage 3 (Synthesis): Use Gemini 4 Neon XHigh to merge the highest-scoring ideas into one coherent final design without adding speculative complexity, and reveal the anonymized mapping only at the end.
```

### Expected Output
- Anonymized blind scorecard (`Proposal A / B / C` scores + judge rationale).
- Synthesized final architecture/design spec + explicit trade-offs accepted.
- Post-synthesis author attribution table (revealing which family produced each proposal).

---

## Pattern 5: Team of Specialist Reviewers

### When to Use
- Large diffs, multi-file AI-generated implementations, pre-merge PRs, or risky refactors (`doi:10.1109/32.391380` `~35%` more defects found, `arXiv:2308.07201`).
- **Avoid when:** Small `<30`-line edits, style/lint checks already enforced by CI, or without an ROI triage gate (to prevent infinite fix-review churn).

### Inputs
- `[TARGET_DIFF_OR_FILES]`: Diff range (`git diff main...HEAD`) or explicit file list.
- `[ORIGINAL_ASK]`: Verbatim task specification (Pattern 6).
- `[LENSES]`: 3–4 orthogonal read-only lenses tailored to the app (default: `Code Simplicity / Deslop`, `Architecture & Spec Alignment`, `Edge Cases & Correctness`, `Security & Test Integrity`).
- `[MAX_ROUNDS]`: Convergence cap (default `2`–`3`).

### Antigravity Invocation
- **Option A (Package Skill — Recommended):** `/deslop-review [TARGET_DIFF_OR_FILES]` ([`skills/deslop-review/SKILL.md`](../skills/deslop-review/SKILL.md)).
- **Option B (Standalone Multi-Family Prompt):** Use [`prompts/deslop-multi-family-review.md`](deslop-multi-family-review.md).
- **Option C (`/swarm`):** Spawn read-only reviewers (`agents/deslop-simplifier.md` + specialist lenses, `workspace: "inherit"`) across distinct model families, plus [`agents/review-reconciler.md`](../agents/review-reconciler.md).

### Model-Family Roles
*(Non-negotiable cross-family rule: opposing lenses and review panels must span `>= 2` distinct vendor families with balanced seats whenever available via `swarm{action:"models", all:true}`.)*
- **`Reviewer Family A` — `@deslop` (`agents/deslop-simplifier.md`):** Simplification, deslop, and Fowler smell reduction — default **Claude Opus (Medium)** *(Anthropic)* for cross-family tension against `@arch`.
- **`Reviewer Family B` — `@arch`:** Architecture, natural structure, and spec alignment — default **Gemini 4 Neon (XHigh)** *(Google)*.
- **`Reviewer Family C` — `@edges` / `@security-tests`:** Edge cases (**3rd vendor family** e.g. OpenAI if available, else **Claude Opus (Medium)**) and security invariants + test seam integrity (**Gemini 4 Neon (XHigh)** → balanced 2 Google / 2 Anthropic).
- **`Coordinator / Reconciler` (`agents/review-reconciler.md`):** **Gemini 4 Neon (XHigh)** *(or 3rd vendor tie-breaker)*; deduplicates findings across families and triages by ROI (`Worth Doing Now` / `Defer` / `Skip`).
- **Single-Family Fallback:** Fresh isolated read-only subagent per lens, keeping each lens report strictly separate before running the fresh Reconciler pass, and reporting the exact model run.

### Prompt Template
**Original X-Post Prompt (for reference):**
> Start four read-only reviewers in parallel for UX, code simplicity, edge cases, and security. Fix what they report, then repeat with fresh reviewers until all four approve.

**Antigravity Copy-Paste Prompt:**
```prompt
/deslop-review Review `[TARGET_DIFF_OR_FILES]` against the verbatim original ask:
"""
[ORIGINAL_ASK]
"""
Stage 1 (Parallel Read-Only Lenses — no file edits, strict cross-family spread): Resolve `swarm{action:"models", all:true}` and assign distinct vendor families across `[LENSES]` (default balanced profile:
1. Code Simplicity & Deslop (agents/deslop-simplifier.md) — Claude Opus (Medium)
2. Architecture & Spec Alignment — Gemini 4 Neon (XHigh)
3. Edge Cases & Correctness — 3rd vendor family if available, else Claude Opus (Medium)
4. Security & Test Integrity (or UX/Performance) — Gemini 4 Neon (XHigh); use fresh isolated threads only if single-family).
Each lens follows repo standards first, skips checks already enforced by CI/linters, and caps output at <400 words.

Stage 2 (Coordinator Reconciliation): Dispatch agents/review-reconciler.md (Gemini 4 Neon XHigh or 3rd vendor) to cluster consensus vs dissent and triage every finding into Worth Doing Now / Defer / Skip (Churn). Fix ONLY `Worth Doing Now` items, run tests, and repeat with fresh reviewers up to [MAX_ROUNDS] rounds until clean.
```

### Expected Output
- Separated Stage 1 per-lens findings (`<400` words each).
- Stage 2 ROI triage table (`Worth Doing Now` / `Defer` / `Skip`) + minimal fix plan + final verification pass.

---

## Pattern 6: Pass Instructions Verbatim (Coordinator Wrapper)

### When to Use
- **Every time** a coordinator delegates to subagents, `/swarm` workers, or Council proposers where nuances, exact terminology, or negative constraints would suffer from the **middle-manager tax** (lossy paraphrasing).
- **Avoid when:** Working in a single thread (no delegation hop), or passing giant multi-MB raw logs (excerpt logs separately while keeping the user's core directive verbatim).

### Inputs
- `[RAW_USER_PROMPT]`: Exact unedited user request (or verbatim transcript of user voice instructions).
- `[WORKER_SCOPE]`: Specific files/lane/role assigned to this subagent.
- `[NEGATIVE_CONSTRAINTS]`: Files/behaviors this worker must leave untouched.
- `[BOARD_POINTERS]` *(optional in `/swarm`)*: Board `#seq` post IDs for shared context.
- `[VERIFY_CMD_OR_REPORT_FORMAT]`: Verification command to run or expected worker report format (Definition of Done).

### Antigravity Invocation
- Structural rule embedded inside [`/orchestrate`](../skills/orchestrate/SKILL.md), `/swarm` worker briefs, and [`/council-design`](../skills/council-design/SKILL.md).

### Model-Family Roles
- **`Coordinator`:** Copies `[RAW_USER_PROMPT]` verbatim without summarizing or editorializing.
- **`Worker / Verifier Subagent` (`Builder Family` or `Verifier Family`):** Reads the verbatim ask first, then executes within `[WORKER_SCOPE]`.

### Prompt Template
```prompt
## User Request (Verbatim — Do Not Paraphrase)
"""
[RAW_USER_PROMPT]
"""

## Coordinator Scope & Constraints for This Worker
- Assigned Role & Scope: [WORKER_SCOPE]
- Negative Constraints (Must Not Touch): [NEGATIVE_CONSTRAINTS]
- Relevant Swarm Board Pointers: [BOARD_POINTERS]
- Definition of Done: [VERIFY_CMD_OR_REPORT_FORMAT]
```

### Expected Output
- Worker output directly honoring the user's exact phrasing, constraints, and terminology without middle-manager drift.

---

## Pattern 7: Super Team Agent Loop (Full-Lifecycle Composition)

### When to Use
- Large greenfield systems or major architectural subsystems where end-to-end design, verified implementation, and multi-lens hardening justify higher token spend.
- **Empirical & Bloat Caveat (`11:48` / `13:51`):** Each building block (Patterns 4, 1, 5) is backed by research, whereas the full composite loop is an **empirical practitioner pattern** (`docs/source-analysis.md`). Because high-throughput loops can over-produce code (e.g., YK's 80k-LOC / 6B-token C++ demo), Stage 3 **must** include an explicit Deslop + ROI gate.
- **Avoid when:** Small or medium tasks (massive coordination and token burn).

### Inputs
- `[SYSTEM_GOAL]`: Verbatim high-level system specification.
- `[TARGET_DIR]`: Repository/module root.
- `[EVAL_OR_TEST_CMD]`: Test/benchmark runner (established in Stage 2 via Red-Green if none exists).
- `[MAX_REVIEW_ROUNDS]`: Cap on Stage 3 review cycles (default `2`–`3`).

### Antigravity Invocation
- Staged execution combining package skills and prompts:
  - **Stage 1 (Design):** [`/system-design-first`](../skills/system-design-first/SKILL.md) / `/plan /grill-me` → [`/council-design`](../skills/council-design/SKILL.md) (Pattern 4 + Pattern 6).
  - **Stage 2 (Verified Build):** [`/red-green-verify`](../skills/red-green-verify/SKILL.md) ([`prompts/red-green-preloop.md`](red-green-preloop.md)) → `/swarm` or Builder + [`agents/independent-verifier.md`](../agents/independent-verifier.md) (or `/teamwork` on paid plans for multi-day milestone projects, passing the 3-tier cross-family profile as prompt-level preference; `/swarm` hard-pins it via `add{model:...}`).
  - **Stage 3 (Deslop & Hardening):** [`/deslop-review`](../skills/deslop-review/SKILL.md) ([`prompts/deslop-multi-family-review.md`](deslop-multi-family-review.md)) with [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md) and [`agents/review-reconciler.md`](../agents/review-reconciler.md).

### Model-Family Roles
- **Stage 1:** Strict cross-family `Council Members` (**Gemini 4 Neon (XHigh)** + **Claude Opus (Medium)** + **3rd vendor** if available) + balanced cross-family blind judges + `Synthesizer` (**Neon (XHigh)**).
- **Stage 2:** `Builder Family` (**Gemini 4 Neon (High)** default; **Neon (XHigh)** for complex architecture/security modules) + `Verifier Family` (`agents/independent-verifier.md` on **Claude Opus (Medium)**, strictly `!= Builder Family`).
- **Stage 3:** Strict cross-family `Reviewer Families` (`@deslop` **Opus (Medium)**, `@arch` **Neon (XHigh)**, `@edges` **3rd vendor** or **Opus (Medium)**, `@security-tests` **Neon (XHigh)**) + `Reconciler` (**Neon (XHigh)** or **3rd vendor**).
- **Single-Family Fallback:** Clean-context fresh threads at every stage boundary (Proposers → Blind Judges → Seam Lock → Builder → Verifier → Orthogonal Reviewers → Reconciler), reporting exact models executed.

### Prompt Template
```prompt
Execute the 3-stage Super Team Agent Loop for the following verbatim request (Pattern 6):
"""
[SYSTEM_GOAL]
"""
Target Directory: [TARGET_DIR]

Stage 1 — Pre-Code Architecture (Pattern 4):
Run `/council-design` on the verbatim request above to produce a blind-scored, synthesized architecture spec, pinned module interfaces, and explicit seam definitions. Pause for brief confirmation of the frozen spec before Stage 2.

Stage 2 — Red-Green Pre-Loop & Verified Build (Patterns 1 & 2 + Red-Green):
1. Run `/red-green-verify` (Phase A, using prompts/red-green-preloop.md) to lock 1–3 deterministic failing seam checks and verify non-tautology via agents/independent-verifier.md.
2. Implement cleanly (single stream with Builder+Verifier, or `/swarm` disjoint lanes passing the verbatim request + frozen interface contracts). Confirm all checks pass (`[EVAL_OR_TEST_CMD]`) via a fresh Verifier without weakening assertions.

Stage 3 — Multi-Family Deslop & Hardening (Pattern 5, max [MAX_REVIEW_ROUNDS] rounds):
Run `/deslop-review` (using prompts/deslop-multi-family-review.md) to collapse AI bloat, tree-shake dead abstractions, verify security/edge cases, and apply ONLY `Worth Doing Now` fixes before final `[EVAL_OR_TEST_CMD]` sign-off.
```

### Expected Output
- **Stage 1 Artifact:** Synthesized architecture spec + frozen interface contracts.
- **Stage 2 Artifact:** Locked Red-to-Green verification report + verified diff.
- **Stage 3 Artifact:** Multi-family ROI triage report + simplified final codebase passing `[EVAL_OR_TEST_CMD]`.
