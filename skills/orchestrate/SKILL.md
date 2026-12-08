---
name: orchestrate
description: >-
  Select an agent orchestration pattern across Single Thread, Builder+Verifier,
  Parallel Lanes, Best-of-N, Blind Council, Team of Reviewers, or Super Team,
  and route to specialized skills (/system-design-first, /red-green-verify,
  /deslop-review, /council-design, /best-of-n, /goated-prompts) or Antigravity
  primitives (/swarm, /run-workflow, invoke_subagent, /plan /grill-me, /boost,
  /teamwork). Use when decomposing complex work, choosing single-agent vs
  multi-agent execution, or enforcing verbatim handoffs. Don't use for
  single-file edits, straightforward questions, or when a specific slash command
  like /swarm, /boost, /council-design, or /best-of-n is already invoked.
---

# Orchestrate

Default to **Single Thread**. Escalate to multi-agent orchestration only when the task satisfies a pattern's structural precondition, because extra agents add coordination and token overhead. When requirements, boundaries, or trade-offs are still unformed, route to **`/system-design-first`** (or **`/plan /grill-me`**) before delegating.

## Step 1 — Select Pattern (Single Thread vs Patterns 1–7)

Match the task to the simplest pattern whose precondition holds:

| Pattern | Trigger Condition | Beats Single Agent | Avoid / Degrades When | Primary Route |
|---|---|---|---|---|
| **Single Thread** | Simple, bounded, or tightly sequential work | Baseline; avoids concurrency overhead | Cross-module parallelizable work or missing external check | Default agent |
| **1. Builder + Verifier** | Medium/high-stakes change needing an independent check | Breaks same-thread self-bias (`arXiv:2310.01798`, `arXiv:2404.13076`) | Trivial edits or fully covered one-line fixes | `/red-green-verify` + `invoke_subagent` |
| **2. Parallel Lanes** | Cleanly separable modules with **disjoint** files | Up to **+80.8%** on independent tasks (`doi:10.1038/s42256-026-01268-y`) | Overlapping files (**~30% lower success**, `arXiv:2601.13295`), sequential plans (**-39% to -70%**), small bug fixes (`arXiv:2610.10263`) | `/swarm` or `invoke_subagent` |
| **3. Best of N** | Hard bug or optimization with a **deterministic** test/eval gate | **15.9% → 56%** on SWE-bench Lite (`arXiv:2407.21787`); AlphaCode (`arXiv:2203.07814`) | Subjective design or missing oracle (plateaus ~100 samples; N× cost) | `/best-of-n` (or `/boost` paid) |
| **4. Blind Council** | Open-ended architecture, API, schema, or UX/visual design | MoA 65.1% vs 57.5% (`arXiv:2406.04692`); PoLL diverse judges >7× cheaper (`arXiv:2404.18796`) | Routine testable code or shared-context echo chambers | `/council-design` |
| **5. Team of Reviewers** | Large diff, PR hardening, or complexity/security audit | Role-based lenses find **~35% more defects** (`doi:10.1109/32.391380`; `arXiv:2308.07201`) | Small diffs or uncapped review churn (cap rounds, triage ROI) | `/deslop-review` |
| **6. *Verbatim* Handoffs** | Any delegation in Patterns 1–5 or 7 | Eliminates **middle-manager tax** (`YouTube IA6tr2Vq-3s`) | Single-thread work (no delegation) | Mandatory in every brief |
| **7. Super Team Loop** | Greenfield system or major subsystem (`Council → Red-Green + Build → Review`) | Combines research-backed design, verification, and hardening | Small features (empirical loop; demo burned ~6B tokens / ~80k LOC — gate every phase) | `/teamwork` (paid) or phased chain |

## Step 2 — Enforce *Verbatim* Handoff (Pattern 6)

Include the user's raw ask **verbatim** in every delegated brief so downstream agents keep exact constraints, edge cases, and terminology:

```text
> User request (verbatim): "<exact user ask and constraints>"
Lane / Role: <disjoint paths or read-only lens>
Completion criterion: <checkable output, test command, or schema>
```

When coordinating `/swarm`, cite earlier board messages by sequence number (`#4`) rather than re-summarizing them.

## Step 3 — Route by Invocation Type

Antigravity separates **model-invoked / built-in tools** (run directly) from **user-invoked slash skills** (`disable-model-invocation: true`, triggered only when the user types `/<command>`). For user-invoked skills and user-started commands, output the exact ready-to-run `/<command>` plus the **verbatim** payload so the user can launch it cleanly.

| Need | Target | Execution Mode |
|---|---|---|
| Clarify open requirements before work | `/plan /grill-me <verbatim task>` | Built-in interview + plan (all plans) |
| Read-only system design interview + plan before code | `/system-design-first <verbatim task>` | User-invoked skill (emit ready-to-run command) |
| Lock **deterministic** failing test + **read-only** verifier | `/red-green-verify` | Model-invoked skill (invoke directly) |
| **Disjoint** multi-file build + `@verifier` | `/swarm` (`workspace:"share"`/`"branch"` + **Neon High** default lanes, **Neon XHigh** complex/security lanes, **Opus Medium** cross-family `@verifier`) | Built-in swarm (all plans) |
| Programmatic fan-out, pipelines, or worktree sweeps | `/run-workflow` | Built-in Python 3.8+ DSL (all plans) |
| Single fresh **read-only** verifier or scoped helper | `invoke_subagent` | Built-in tool (all plans) |
| Tightly coupled deep bug or algorithmic reasoning | `/boost <verbatim task>` | Built-in command (paid plans) |
| N **isolated** attempts scored by **deterministic** tests | `/best-of-n <verbatim task + eval command>` | User-invoked skill (emit ready-to-run command) |
| Open-ended architecture/UI decision across Model Families | `/council-design <verbatim design ask>` | User-invoked skill (emit ready-to-run command) |
| Simplification, deslop & multi-family ROI review | `/deslop-review <target diff or paths>` | User-invoked skill (emit ready-to-run command) |
| Autonomous multi-milestone project loop | `/teamwork <verbatim goal>` *(include prompt-level preference: Neon High default, Neon XHigh arch/design/security, Opus Medium + 3rd vendor cross-family review; or enforce via `/swarm` in manual Pattern 7)* | Built-in command (paid plans) or manual Pattern 7 |
| Extract prompt patterns from user-supplied transcripts | `/goated-prompts` | User-invoked skill (user-supplied runtime input only) |

## Step 4 — Antigravity Primitives & Default Model Profile

Read [`references/antigravity-primitives.md`](references/antigravity-primitives.md) for `/swarm` board/model parameters, `/run-workflow` Python API rules, `invoke_subagent` workspace flags, plan-tier availability, and the **Prescriptive Default Model Profile** (`Neon High` default, `Neon XHigh` architecture/design/security/reconciliation, `Opus Medium` auxiliary cross-family verifier/reviewer + 3rd vendor when available, plus the Cross-Family Diversity Rule and single-family fallback).

## Completion Criterion

Confirm every routing response states:
1. Chosen pattern (Single Thread or Patterns 1–7) and why it beats alternatives for this task.
2. Workspace isolation (`inherit`, `share`, or `branch`), verification gate, and model assignment (prescriptive defaults + cross-family spread for Council/Review/Deslop/Verifier, or single-family fallback note).
3. Pattern 6 **verbatim** user ask block for any delegated or routed work.
4. Ready-to-run `/<command>` (for user-invoked skills) or immediate tool invocation (for model-invoked skills/tools).
