# System Design First Prompt (Plan + Grill-Me)

Standalone pre-code design prompt combining Antigravity's `/plan` workflow with `/grill-me` structured interviewing: inspect the existing codebase first, interview the user across architecture boundaries, data flow, key trade-offs, failure modes, and non-goals until no assumptions remain, then produce a concise system design and step-by-step plan with verification criteria.

---

## When to Use
- Before writing code for new systems, non-trivial features, cross-module refactors, or any task where architecture boundaries, data flow, failure modes, or non-goals are not yet settled.
- **Skip when:** Making trivial 1–5 line edits or implementing a tightly specified, localized bug fix (use Single Thread or [`/red-green-verify`](../skills/red-green-verify/SKILL.md) directly).

## Inputs
- `[SYSTEM_OR_FEATURE]`: Verbatim description of the system, subsystem, or feature to design (Pattern 6).
- `[EXISTING_CODEBASE_SCOPE]`: Relevant directories, modules, entry points, or existing docs to inspect first (read-only).
- `[CONSTRAINTS_AND_NON_GOALS]`: Known hard constraints (latency, compatibility, dependencies, security) or initial non-goals.
- `[TARGET_VERIFICATION_ENV]`: Repo test runner, typechecker, or deterministic verification environment (`pytest`, `npm test`, CLI checks, etc.).

## Antigravity Invocation
- **Option 1 (Slash Skill — Recommended):** Run `/system-design-first [SYSTEM_OR_FEATURE]` ([`skills/system-design-first/SKILL.md`](../skills/system-design-first/SKILL.md)).
- **Option 2 (Built-In Stackable Commands):** Paste the Quick One-Liner below directly in chat (works on all plans in App and CLI; pairs well with `Orchestrator` mode).
- **Option 3 (Downstream Execution Handoff):** Once aligned, escalate any contested open-ended architectural fork to [`/council-design`](../skills/council-design/SKILL.md) (Pattern 4), lock deterministic seam checks via [`/red-green-verify`](../skills/red-green-verify/SKILL.md) (Pattern 1 / Pattern 3 prep), or execute cleanly disjoint directories via `/swarm` (Pattern 2 + Pattern 6 verbatim brief).

## Model-Family Roles

| Role | Responsibility | Model Assignment | Fallback (Single-Family Plan) |
|---|---|---|---|
| **System Designer & Interviewer** | Inspects codebase read-only, runs multi-round Grill-Me interview, drafts design + plan | Main Thread (`Orchestrator` or **Gemini 4 Neon (XHigh)** `Planner Family`) | Active model in a clean read-only `/plan /grill-me` thread |
| **Optional Multi-Family Council** | Resolves contested open-ended architecture forks via blind scoring ([`/council-design`](../skills/council-design/SKILL.md)) | Strict cross-family spread (1 seat per vendor): **Gemini 4 Neon (XHigh)** + **Claude Opus (Medium)** *(or High)* + **3rd vendor** e.g. OpenAI when available | 3 isolated fresh threads with orthogonal architectural priors |
| **Downstream Builder & Verifier** | Executes approved plan and verifies seams post-approval | `Builder Family` (**Gemini 4 Neon (High)** default; **Neon (XHigh)** for complex/security seams) + `Verifier Family != Builder Family` (**Claude Opus (Medium)**) | Fresh isolated read-only subagent |

## Prompt Template

### Quick One-Liner (Native `/plan /grill-me`)
```prompt
/plan /grill-me Design [SYSTEM_OR_FEATURE] before writing any code. Inspect the existing codebase first, then interview me on architecture boundaries, data flow, key trade-offs, failure modes, and non-goals until no assumptions remain. Once we align, produce a concise system design and step-by-step plan with verification criteria.
```

### Full Structured System Design First Prompt
```prompt
/plan /grill-me Design [SYSTEM_OR_FEATURE] before writing any code. Keep this entire session strictly read-only until I explicitly approve the final design and plan.

Existing Codebase Scope: [EXISTING_CODEBASE_SCOPE]
Known Constraints & Non-Goals: [CONSTRAINTS_AND_NON_GOALS]
Verification Environment: [TARGET_VERIFICATION_ENV]

Follow these 4 phases strictly in order:

Phase 1 — Inspect the Existing Codebase First (Facts Before Questions):
- Inspect existing modules, public seams/interfaces, schemas, tests, and repo standards (`AGENTS.md`) read-only before asking any questions.
- Never ask me for facts you can look up in the repository; only ask for design decisions.
- Lock my request verbatim so constraints and terminology stay intact.

Phase 2 — Multi-Round Grill-Me Interview (Until No Assumptions Remain):
- Work the decision tree in numbered rounds. Ask only frontier questions whose prerequisites are settled; defer dependent questions to later rounds.
- Cover all 5 axes:
  1. Architecture boundaries & public seams
  2. Data flow, state, persistence, and lifecycle
  3. Key trade-offs (simplicity, extensibility, latency, reversibility)
  4. Failure modes, edge cases, concurrency, and security invariants
  5. Explicit non-goals & scope cuts
- Format each question (`Q1`, `Q2`, ...) with concise options and your Recommended Answer, then wait for my answers before the next round.
- If a high-leverage open-ended architectural fork stays contested, recommend `/council-design` on that fork before freezing the design.

Phase 3 — Concise System Design & Step-by-Step Plan:
Once no assumptions remain, produce:
1. Problem, verbatim constraints, and explicit non-goals.
2. Architecture boundaries, public seams, affected files, and data flow.
3. Settled trade-offs and concrete failure-mode handling.
4. Step-by-step vertical implementation plan (noting sequential vs disjoint file ownership).
5. Verification criteria (exact runnable commands in `[TARGET_VERIFICATION_ENV]`, deterministic seam checks suitable for `/red-green-verify`, and Definition of Done).
6. Re-plan triggers if assumptions break during build.

Phase 4 — Approval Gate:
HARD STOP after presenting the design and plan. Do NOT edit any files until I approve and choose the execution path (Single Thread, `/red-green-verify`, `/swarm`, or `/council-design`).
```

## Expected Output

````markdown
## 1. Interview Alignment & Explicit Non-Goals
- **Settled Decisions (Q1..Qn):** [summary of user-confirmed choices]
- **Explicit Non-Goals:** [out-of-scope items excluded from this design]

## 2. Concise System Design
- **Architecture Boundaries & Seams:** [modules, public interfaces, affected files]
- **Data Flow & State:** [end-to-end flow, schemas, persistence/lifecycle]
- **Key Trade-Offs Accepted:** [chosen option vs rejected alternative and rationale]
- **Failure Modes & Edge Cases:** [concrete failure handling, retries, trust boundaries]

## 3. Step-by-Step Implementation Plan
1. [Step 1 — target files/symbols, seam impact, sequential vs disjoint lane]
2. [Step 2 — ...]

## 4. Verification Criteria & Re-Plan Triggers
- **Runnable Checks:** `[exact verification commands]`
- **Pre-Implementation Seam Lock (`/red-green-verify`):** [1–3 deterministic Red checks]
- **Re-Plan Triggers:** [conditions requiring pause rather than improvisation]
- **Recommended Execution Route:** [Single Thread / `/swarm` / `/council-design` / `/best-of-n` — awaiting approval]
````
