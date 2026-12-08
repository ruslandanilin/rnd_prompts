# Pattern Selection Guide & Antigravity Mapping

## Purpose & Core Rule: Default to Single Thread Until Multi-Agent Pays Rent

Research across coding benchmarks and multi-agent systems (`docs/source-analysis.md`) establishes a clear baseline rule: **default to a single thread** for simple, bounded, or tightly sequential work. Parallelizing sequential planning degrades performance by **-39% to -70%** (`doi:10.1038/s42256-026-01268-y`), splitting overlapping code edits drops success by **~30%** (`arXiv:2601.13295`), and spinning up parallel subagents on small localized bug fixes hurts via coordination overhead and concurrency errors (`arXiv:2610.10263`).

Multi-agent orchestration **pays rent** only when it introduces at least one of five structural advantages:
1. **Fresh-Context Verification** (Pattern 1 + Red-Green): Eliminating same-thread confirmation and self-preference bias (`arXiv:2310.01798`, `arXiv:2404.13076`).
2. **Disjoint File Parallelism** (Pattern 2 + Pattern 6): Independent modules with zero file overlap (`+80.8%` on separable benchmarks).
3. **Deterministic Parallel Search** (Pattern 3): Isolated worktrees scored by an automated test/eval oracle (`15.9% → 56%` on SWE-bench Lite).
4. **Cross-Family Blind-Spot Coverage** (Pattern 4): Independent proposals and blind judging across distinct model families for open-ended design (`arXiv:2404.18796`, `arXiv:2406.04692`).
5. **Orthogonal Review Lenses** (Pattern 5 + Deslop ROI Gate): Parallel read-only specialists each owning one non-overlapping quality axis (`~35%` more defects found, `doi:10.1109/32.391380`).

---

## Master Decision Flowchart

Faithful to the video/X-article flowchart (`x_flowchart.jpg` at `08:42`), extended with **Pattern 6 (Pass Instructions Verbatim)**, **Pattern 7 (Super Team Loop)**, and this package's slash skills:

```text
                          [ Start: New Task ]
                                   |
                                   v
                   Is this a major multi-phase greenfield
                   build or cross-cutting subsystem?
                        /                      \
                      Yes                       No
                      /                          \
                     v                            v
       [ Pattern 7: Super Team Loop ]       Classify task structure:
       1. /council-design (Pattern 4+6)       |
       2. /red-green-verify + Pattern 1/2     +-- Simple / localized / tightly sequential?
       3. /deslop-review (Pattern 5 + ROI)    |     --> [ Pattern 0: Single Thread ]
                                              |         (use /system-design-first or /plan /grill-me if ambiguous)
                                              |
                                              +-- Medium or high-consequence single stream?
                                              |     --> [ Pattern 1: Builder + Verifier ]
                                              |         (pair with /red-green-verify if testable)
                                              |
                                              +-- Cleanly separable folders (0% file overlap)?
                                              |     --> [ Pattern 2: Split Work into Lanes ]
                                              |         (/swarm + Pattern 6 verbatim brief)
                                              |
                                              +-- Difficult problem + deterministic test/eval?
                                              |     --> [ Pattern 3: Best of N ]
                                              |         (/best-of-n; run /red-green-verify first if no eval)
                                              |
                                              +-- Difficult + open-ended (no automated test)?
                                                    --> [ Pattern 4: Council of Models ]
                                                        (/council-design + /system-design-first or /plan /grill-me)
                                   |
                                   v
                    Convergence Gate: Large or high-risk diff?
                        /                      \
                      Yes                       No
                      /                          \
                     v                            v
       [ Pattern 5: Team of Reviewers ]       [ Done / Verify ]
       (/deslop-review: multi-family lenses
        + ROI reconciler, max 2-3 rounds)
```

*(Need interactive routing? Invoke `/orchestrate` defined in [`skills/orchestrate/SKILL.md`](../skills/orchestrate/SKILL.md) to classify a task live.)*

---

## Comprehensive Pattern Selection Matrix (Pattern 0 through Pattern 7)

All "Hurts vs Single Agent" conditions below trace directly to the empirical studies analyzed in [`docs/source-analysis.md`](source-analysis.md).

| Pattern | Beats Single Agent When | Hurts vs Single Agent When | Key Failure Modes | Cost / Latency | Primary Antigravity Primitive | Package Skill / Prompt |
|---|---|---|---|---|---|---|
| **0. Single Thread (Baseline)** | Task is small, localized, or tightly sequential (step `N+1` depends on step `N`). | Task requires blind design exploration, fresh verification of risky diffs, or wide parallel file edits. | Same-thread confirmation bias (`2310.01798`); context bloat in long sessions. | `1x` (Lowest) | Default chat, `Orchestrator` model mode, `/plan /grill-me`, `/goal` | [`prompts/orchestration-patterns.md`](../prompts/orchestration-patterns.md) (Pattern 0) |
| **1. Separate Builder & Verifier** | Medium-to-high consequence changes where subtle spec drift or self-preference bias could pass self-review. | Trivial 1–5 line edits or changes fully gated by an exhaustive deterministic test/type suite. | Verifier shares builder history (not fresh); verifier edits code directly; vague original ask. | `~1.3x–2x` | `invoke_subagent` (`independent-verifier`) or `/swarm` (`@verifier` on 2nd model) | [`agents/independent-verifier.md`](../agents/independent-verifier.md), [`/red-green-verify`](../skills/red-green-verify/SKILL.md) |
| **2. Split Work into Lanes** | Work divides cleanly across disjoint folders/packages (e.g., `web/`, `api/`, `docs/`) with pinned interfaces (`+80.8%`). | Sequential planning (`-39% to -70%`), overlapping files (`~30%` drop, `2601.13295`), or small bug fixes (`2610.10263`). | Merge conflicts, straggler overwrites, integration mismatch, middle-manager drift. | `~2x–4x` (wall-clock faster) | `/swarm` with disjoint ownership, `workspace:"share"`/`"branch"`, `1 @verifier per 2–4 workers` | [`prompts/orchestration-patterns.md`](../prompts/orchestration-patterns.md) (Pattern 2) |
| **3. Best of N** | Hard optimization, algorithmic, or tricky bug-fix task with a **fast, deterministic eval/test suite** (`15.9% → 56%`). | Open-ended tasks with no automated eval (`2407.21787` plateaus), or trivial tasks wasting `N×` tokens. | Weak/tautological eval rewards wrong patch; missing worktree isolation; test weakening. | `Nx` tokens (parallel wall-clock) | `/run-workflow` (`parallel(..., workspace="branch")`); `/boost` (paid built-in alternative) | [`/best-of-n`](../skills/best-of-n/SKILL.md), [`best_of_n_workflow.py`](../skills/best-of-n/resources/best_of_n_workflow.py) |
| **4. Council of Models** | High-leverage open-ended decisions (architecture, APIs, UX/visual design) lacking pass/fail tests. | Routine coding or tasks with deterministic tests (use Pattern 1 or 3 instead). | Unblinded judging (`2404.13076`); homogeneous model family; over-engineered synthesis. | `~3x–7x` | `/run-workflow` or `/swarm` with explicit multi-family models + blind `Proposal A/B/C` | [`/council-design`](../skills/council-design/SKILL.md) |
| **5. Team of Reviewers** | Large diffs, pre-merge PRs, or AI-generated multi-file code prone to bloat (`~35%` more defects found). | Tiny diffs (`<30` lines), formatting/lint checks, or un-triaged reviewer noise. | Infinite fix→review churn; reviewers sharing one generic checklist; bikeshedding deletions. | `~3x–5x` | `/swarm` read-only lenses (`workspace:"inherit"`) + Coordinator ROI reconciler | [`/deslop-review`](../skills/deslop-review/SKILL.md), [`prompts/deslop-multi-family-review.md`](../prompts/deslop-multi-family-review.md) |
| **6. Pass Instructions Verbatim** | Any coordinator-to-worker delegation where nuance, terminology, or negative constraints must survive intact. | Single-thread tasks (no handoff) or multi-MB raw logs requiring targeted excerpting first. | **Middle-manager tax**: coordinator paraphrasing silently alters requirements. | Negligible | Fenced `User Request (Verbatim)` block + `/swarm` `#seq` board pointers | [`/orchestrate`](../skills/orchestrate/SKILL.md), [`/council-design`](../skills/council-design/SKILL.md) |
| **7. Super Team Agent Loop** | Large greenfield systems or major architectural subsystems justifying end-to-end design, build, and hardening. | Small/medium tasks (massive token burn—demo used ~6B tokens—and 80k-LOC bloat risk). | Token explosion, architectural bloat, unvalidated stage transitions (`11:48` empirical caveat). | Very High (`10x+`) | Staged `/council-design` → `/red-green-verify` + `/swarm` (or `/teamwork`) → `/deslop-review` | [`prompts/orchestration-patterns.md`](../prompts/orchestration-patterns.md) (Pattern 7) |

---

## Antigravity Primitive Mapping Guide

> **Legacy Deprecation Note:** Antigravity `.agents/workflows/*.md` and `~/.gemini/config/global_workflows/*.md` files are deprecated (`migrate-workflows`). All slash commands in this package are implemented as modular `SKILL.md` bundles (`skills/<name>/SKILL.md`), which register natively as `/<skill-name>` across the Antigravity App, CLI, and IDE.

### Surface & Capability Mapping

| Pattern / Workflow | Built-in Antigravity Primitives | Workspace & Isolation | Notes & Operational Guardrails |
|---|---|---|---|
| **Single Thread + Prep** | Default chat, `Orchestrator` model mode (planner+executor split inside one thread), `/plan`, `/grill-me`, stackable `/plan /grill-me <task>`, [`/system-design-first`](../skills/system-design-first/SKILL.md), `/goal`, `/btw`, `/diff`, `/compact`, `/learn` | Default workspace (`inherit`) | Always end prompts with a runnable verification check (`pytest`, `npm test`, `/browser`). |
| **Pattern 1: Builder + Verifier** | `invoke_subagent` targeting [`agents/independent-verifier.md`](../agents/independent-verifier.md), or `/swarm` with `"run @verifier on a different model"` | Verifier runs read-only (`tools: [read_file, run_command, send_message]`; **no** `edit_file` or `write_file`) | Never reuse misspelled tool names in subagent frontmatter (`subagents.md` hang bug). Pass original ask verbatim. |
| **Pattern 2: Split Lanes** | `/swarm` (all plans, App & CLI) | `workspace: "share"` or `"branch"` for concurrent writers; `"inherit"` for read-only `@verifier` | Pin interface contracts first; assign `1 @verifier per 2–4 workers`; reference board posts via `#seq` numbers. |
| **Pattern 3: Best of N** | `/run-workflow` (all plans) running `parallel(range(N), lambda i: agent(..., workspace="branch", schema=...))`; `/boost` on paid plans for single hard bugs without custom eval scripts | Isolated Git worktree per attempt (`workspace: "branch"`) | Lock the deterministic eval first via [`/red-green-verify`](../skills/red-green-verify/SKILL.md) so workers cannot weaken tests. |
| **Pattern 4: Council of Models** | [`/council-design`](../skills/council-design/SKILL.md) via `/run-workflow` or `/swarm` (`swarm{action:"models"}`) | Read-only proposal/judge threads (`workspace: "inherit"`) | Strip model names before judging (`Proposal A`, `Proposal B`, `Proposal C`); fresh threads for judges. |
| **Pattern 5: Team of Reviewers** | [`/deslop-review`](../skills/deslop-review/SKILL.md) spawning parallel read-only lenses ([`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md) + specialists) + [`agents/review-reconciler.md`](../agents/review-reconciler.md) | Read-only (`workspace: "inherit"`) | Enforce `<400` words per lens, `"repo overrides"`, `"always a judgement call"`, and max 2–3 fix-review rounds. |
| **Pattern 6: Pass Verbatim** | Structural rule inside [`/orchestrate`](../skills/orchestrate/SKILL.md), `/swarm` worker briefs, and `/council-design` | N/A (prompt structure) | Include a fenced `User Request (Verbatim)` block before adding file ownership or constraints. |
| **Pattern 7: Super Team Loop** | Staged [`/council-design`](../skills/council-design/SKILL.md) → [`/red-green-verify`](../skills/red-green-verify/SKILL.md) + `/swarm` (or `/teamwork` on paid plans for multi-day milestones) → [`/deslop-review`](../skills/deslop-review/SKILL.md) | Mixed (`inherit` for design/review, `share`/`branch` for build) | Require explicit human or test gates between stages to prevent 80k-LOC bloat and runaway token burn. |

---

## Model-Family Roles, Prescriptive Defaults & Single-Model Fallback

Because model availability varies by Antigravity plan tier (and model codenames evolve across releases), every multi-model template in this package pairs **abstract Model-Family Roles** with a **Prescriptive Default Profile** resolved live via `swarm{action:"models", all:true}`:

### Prescriptive Default Profile (`/swarm` & `/teamwork`)

| Tier | Preferred Model (Vendor) | Assigned Workloads |
|---|---|---|
| **Default** | **Gemini 4 Neon (High)** *(Google)* | Routine `/swarm` coordinator & disjoint build lanes, `/best-of-n` sweeps (or `Hydrogen` for high-`N`) |
| **Complex / High-Leverage** | **Gemini 4 Neon (XHigh)** *(Google)* | Architecture & `/system-design-first`, Council lead proposer & synthesizer, `@arch`, `@security-tests`, `@reconciler`, gnarly algorithmic/security bugs |
| **Auxiliary / Secondary Review** | **Claude Opus (Medium)** *(Anthropic)* | Pattern 1 `@verifier` (`!= Builder Family`), Pattern 5 / `/deslop-review` opposing lenses (`@deslop`, `@edges`), Pattern 4 blind judges + contrasting proposer foil *(optionally Opus High for major greenfield Council forks)* |
| **3rd Vendor Slot** | **OpenAI / 3rd Vendor** *(when available)* | Assigned a distinct seat in Council, Review, and Deslop whenever `swarm{action:"models"}` exposes a 3rd vendor family |

**Non-Negotiable Cross-Family Diversity Rule (Council, Review, Deslop, Pattern 1 Verifier):**
- Always span `>= 2` distinct vendor families (`Google`, `Anthropic`, plus a 3rd vendor when available); **never** put opposing review lenses (`@deslop` vs `@arch`) or Builder + `@verifier` on the same vendor family, and keep vendor seat counts balanced (`2 Google / 2 Anthropic` in 4-lens `/deslop-review`; `1` proposer per vendor in `/council-design`).
- Hard-pin via `/swarm` (`add{model:"..."}`); pass as prompt-level preference to `/teamwork` (and enforce via `/swarm` in manual Pattern 7 chains). Fall back to Single-Family Fresh-Thread Mode *only* when just 1 family is available, reporting exact models run.

### Abstract Role Mapping

- **`Builder Family`:** Fast frontier coding model executing implementation or lane edits (default **Gemini 4 Neon (High)**; **Neon (XHigh)** for complex/security lanes).
- **`Verifier / Reviewer Family A, B, C`:** Disjoint vendor families (spanning **Google**, **Anthropic**, and **OpenAI**/3rd vendor where available) chosen to break intra-family self-preference (`arXiv:2404.13076`) and correlated blind spots (`arXiv:2404.18796`).
- **`Synthesizer / Reconciler Family`:** High-reasoning model (**Gemini 4 Neon (XHigh)** or 3rd-vendor tie-breaker) merging blind Council designs or triaging multi-family review findings by ROI.

### How to Assign Distinct Models in Antigravity

1. **`/swarm` (Explicit Model Pinning — Recommended):** Run `swarm{action:"models", all:true}` to resolve live strings and pin roles explicitly: e.g., *"Use Neon High for routine build lanes, Neon XHigh for complex architecture/security, and run `@verifier` on Claude Opus Medium"* or `"Run @deslop on Claude Opus Medium, @arch on Gemini 4 Neon XHigh, @edges on OpenAI (or Opus Medium), @security-tests on Gemini 4 Neon XHigh, and @reconciler on Gemini 4 Neon XHigh"`.
2. **`/run-workflow` (Tiered Selection):** Use `model="pro" | "flash" | "flash_lite" | "inherit"` inside `agent(...)` calls to vary reasoning depth within your active provider.
3. **CLI / Multi-Tab Manual Assignment:** Use `agy models` / `agy --model <id>` or separate App tabs across available models (e.g., on paid Google AI Pro / Ultra / Enterprise plans: `Gemini 4 Neon`, `Gemini 4 Carbon`, `Gemini 4 Hydrogen`, `Gemini 4 Argon`, `Claude Sonnet 5.5 (thinking)`, `Claude Opus 5.5 (thinking)`, or `Orchestrator`).

### Single-Model Fresh-Thread Fallback (Free / Google AI Plus / Trial Constraints)

On Free or Google AI Plus plans (where only `Gemini 4 Hydrogen` is available) or Claude trial restrictions, **do not skip isolation**. Fall back cleanly:
- **Context Isolation:** Always spawn a **fresh subagent thread** (`invoke_subagent`, `/swarm`, or `/run-workflow`) with zero shared builder history—fresh context alone removes same-thread anchoring.
- **Blind Anonymization:** For Pattern 4, still label drafts `Proposal A / B / C` and strip generation metadata before judging.
- **Orthogonal Framing + Deterministic Checks:** Pair separate lens personas (Pattern 5) with deterministic verification (`arXiv:2310.01798` via `/red-green-verify`). Note candidly in your verification report that fresh single-family context reduces anchoring, even though cross-family blind-spot diversity (`arXiv:2404.18796`) is reduced relative to multi-vendor panels.

---

## Package Cross-Reference Index

| Component | Path | Role / Slash Command |
|---|---|---|
| **Source Analysis** | [`docs/source-analysis.md`](source-analysis.md) | Empirical baseline, X-vs-YouTube delta, 11 citations, caveats |
| **Selection Guide** | [`docs/pattern-selection-guide.md`](pattern-selection-guide.md) | Decision flowchart, matrix, Antigravity & model-family mapping |
| **Workflow Evaluations** | [`docs/workflow-evaluations.md`](workflow-evaluations.md) | Evaluation & integration design for Deslop, Red-Green, Goated Prompts |
| **Orchestration Prompts** | [`prompts/orchestration-patterns.md`](../prompts/orchestration-patterns.md) | Self-contained templates for Baseline (0) + Patterns 1–7 |
| **System Design First Prompt** | [`prompts/system-design-first.md`](../prompts/system-design-first.md) | Standalone read-only Plan + Grill-Me pre-code design interview prompt |
| **Deslop Review Prompt** | [`prompts/deslop-multi-family-review.md`](../prompts/deslop-multi-family-review.md) | Standalone multi-family deslop + ROI reconciliation prompt |
| **Red-Green Prompt** | [`prompts/red-green-preloop.md`](../prompts/red-green-preloop.md) | Standalone Red verification-before-implementation pre-loop prompt |
| **Goated Prompts Meta** | [`prompts/goated-prompts-extractor.md`](../prompts/goated-prompts-extractor.md) | Standalone history-free personal prompt extractor |
| **Orchestrate Router** | [`skills/orchestrate/SKILL.md`](../skills/orchestrate/SKILL.md) | `/orchestrate` (model-invoked router + [`antigravity-primitives.md`](../skills/orchestrate/references/antigravity-primitives.md)) |
| **System Design First Skill** | [`skills/system-design-first/SKILL.md`](../skills/system-design-first/SKILL.md) | `/system-design-first` (read-only Plan + Grill-Me design interview & plan) |
| **Council Design Skill** | [`skills/council-design/SKILL.md`](../skills/council-design/SKILL.md) | `/council-design` (Pattern 4 Blind Council + Pattern 6 verbatim pass-through) |
| **Best-of-N Skill** | [`skills/best-of-n/SKILL.md`](../skills/best-of-n/SKILL.md) | `/best-of-n` (Pattern 3 worktrees + [`best_of_n_workflow.py`](../skills/best-of-n/resources/best_of_n_workflow.py)) |
| **Red-Green Skill** | [`skills/red-green-verify/SKILL.md`](../skills/red-green-verify/SKILL.md) | `/red-green-verify` (Pre-loop + [`verification-seams.md`](../skills/red-green-verify/references/verification-seams.md)) |
| **Deslop Review Skill** | [`skills/deslop-review/SKILL.md`](../skills/deslop-review/SKILL.md) | `/deslop-review` (Deslop + multi-family review + [`reviewer-lenses.md`](../skills/deslop-review/references/reviewer-lenses.md)) |
| **Goated Prompts Skill** | [`skills/goated-prompts/SKILL.md`](../skills/goated-prompts/SKILL.md) | `/goated-prompts` (Extractor + [`goated-prompts-template.md`](../skills/goated-prompts/resources/goated-prompts-template.md)) |
| **Deslop Simplifier Agent** | [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md) | Read-only subagent for simplification, tree-shaking & Fowler smells |
| **Independent Verifier Agent** | [`agents/independent-verifier.md`](../agents/independent-verifier.md) | Read-only fresh-thread verifier (Pattern 1 + Red-Green seam check) |
| **Review Reconciler Agent** | [`agents/review-reconciler.md`](../agents/review-reconciler.md) | Read-only coordinator reconciling cross-family findings by ROI |
| **Package Root & Validator** | [`README.md`](../README.md), [`plugin.json`](../plugin.json), [`scripts/validate_package.py`](../scripts/validate_package.py) | Quickstart, Antigravity plugin manifest, automated package validation |
