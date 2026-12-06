---
name: system-design-first
description: Run a read-only Plan + Grill-Me pre-code system design interview (codebase inspection, architecture boundaries, data flow, trade-offs, failure modes, and non-goals) ending in a concise system design and step-by-step plan with verification criteria.
disable-model-invocation: true
---

# System Design First (Plan + Grill-Me)

Combine Antigravity's `/plan` discipline and `/grill-me` structured interview into one **strictly read-only** pre-code design workflow. Do **not** edit production or test files until the user explicitly approves the final system design and plan.

Users can invoke `/system-design-first <request>` directly, run native `/plan /grill-me <request>`, or stack `/plan /grill-me /system-design-first <request>`.

## Pre-Code Design Anchor

> Design the requested system or feature before writing any code. Inspect the existing codebase first, then interview the user on architecture boundaries, data flow, key trade-offs, failure modes, and non-goals until no assumptions remain. Once aligned, produce a concise system design and step-by-step plan with verification criteria.

## Step 1 — Inspect the Existing Codebase First (Facts Before Questions)

1. **Read-only discovery:** Before asking the user anything, inspect existing modules, public seams/interfaces, data models, configuration, tests, and repository standards (`AGENTS.md`).
2. **Fact-vs-Decision rule:** Looking up codebase facts is the agent's job, never the user's. Only ask the user for **decisions**, never facts readable from the repository.
3. **Lock Pattern 6 verbatim brief:** Record the user's exact request and constraints verbatim so downstream design, planning, and implementation preserve exact intent:
   ```text
   > User ask verbatim: "<exact user prompt and constraints>"
   ```

## Step 2 — Grill-Me Interview Rounds (Until No Assumptions Remain)

Work the decision tree in **numbered rounds**. Ask only **frontier** questions whose prerequisites are already settled (questions depending on an open answer wait for a later round).

Cover all **five mandatory design axes** before finalizing:
1. **Architecture Boundaries & Seams:** Module ownership, public interfaces, external integrations, and seam placement.
2. **Data Flow & State:** Inputs/outputs, schemas, persistence, sync/async boundaries, idempotency, and lifecycle.
3. **Key Trade-Offs:** Simplicity vs extensibility, latency vs consistency, build vs reuse, and reversibility.
4. **Failure Modes & Edge Cases:** Error paths, retries/timeouts, partial failure, concurrency, and security/trust boundaries.
5. **Non-Goals & Scope Cuts:** Explicitly excluded scope to prevent premature complexity and bloat.

For every question in a round (`Q1`, `Q2`, ...):
- Present concise concrete options and state a clear **Recommended Answer** with brief rationale.
- Stop and wait for the user's answers before advancing to the next round.

**Escalation hook:** If a high-leverage, open-ended architectural fork remains contested after requirements are clear, recommend running `/council-design` (Pattern 4 blind multi-family council) on that specific fork before freezing the design.

**Completion criterion:** Every branch of the design tree is settled with zero silent assumptions remaining.

## Step 3 — Produce Concise System Design & Step-by-Step Plan

Once aligned, produce a concise, execution-ready specification covering:
1. **Problem, Verbatim Constraints & Non-Goals:** Exact ask plus explicit scope boundaries.
2. **Architecture Boundaries & Data Flow:** Affected modules/files, public seams, and end-to-end flow.
3. **Settled Trade-Offs & Failure Modes:** Decisions locked during the interview and concrete handling for error/edge paths.
4. **Step-by-Step Implementation Plan:** Ordered minimal vertical slices naming target files and symbols, noting sequential dependencies vs cleanly disjoint file lanes.
5. **Verification Criteria:** Exact runnable checks, deterministic seam tests suitable for `/red-green-verify`, and Definition of Done.
6. **Re-Plan Triggers:** Concrete signs during implementation that an assumption broke and work must pause instead of improvising.

## Step 4 — Approval Gate & Execution Handoff

Stop and wait for explicit user approval before editing any files. Based on the approved plan's structure, recommend the right execution path:
- **Sequential or localized work:** Single Thread (optionally `/red-green-verify` first).
- **Contested open-ended architecture fork:** `/council-design` (Pattern 4 + Pattern 6).
- **Cleanly disjoint folders/modules:** `/swarm` (Pattern 2 lanes with `workspace:"share"`/`"branch"` + Pattern 6 verbatim brief + read-only `@verifier`).
- **Hard algorithmic or bug-fix slice with deterministic oracle:** `/red-green-verify` → `/best-of-n` (Pattern 3).
- **Large post-build diff:** `/deslop-review` (Pattern 5 + ROI reconciliation).

## Cross-References

- Standalone prompt: `prompts/system-design-first.md`
- Package peers: `/orchestrate`, `/council-design`, `/red-green-verify`, `/best-of-n`, `/deslop-review`
