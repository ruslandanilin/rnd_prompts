# Deslop & Multi-Family Coordinated Review Prompt

Standalone prompt combining the user's simplification/deslop review directive with **Pattern 4** (cross-model-family diversity) and **Pattern 5** (parallel read-only specialist lenses) plus a **Stage 2 Coordinator ROI Reconciliation** gate to decide what is actually worth doing. See [`docs/workflow-evaluations.md`](../docs/workflow-evaluations.md) for rationale and failure modes.

---

## When to Use
- After completing a meaningful feature, refactor, or PR—especially multi-file AI-generated changes prone to speculative abstractions, duplicated helpers, or overwrought tests.
- **Skip when:** Editing `<30` lines in a single file, fixing formatting/lint issues already enforced by CI, or iterating on a throwaway spike.

## Inputs
- `[TARGET_SCOPE]`: Diff range (e.g., `git diff main...HEAD`), commit list, or explicit file/folder paths.
- `[ORIGINAL_ASK_OR_SPEC]`: Verbatim user request or spec (Pattern 6: never paraphrase).
- `[REPO_STANDARDS]` *(optional)*: `AGENTS.md`, coding style rules, or test/lint commands.
- `[AVAILABLE_FAMILIES]`: Distinct model families in your account picker (e.g., `Gemini`, `Claude`, `OpenAI`), or `Single-Family Fresh-Thread Mode`.
- `[TEST_COMMAND]`: Runnable verification command after applying accepted fixes.

## Antigravity Invocation
- **Option 1 (Slash Skill — Recommended):** Run `/deslop-review [TARGET_SCOPE]` ([`skills/deslop-review/SKILL.md`](../skills/deslop-review/SKILL.md)).
- **Option 2 (`/swarm` Multi-Family):** Check live models via `swarm{action:"models"}` and explicitly ask the coordinator to assign distinct models to read-only reviewers (all on `workspace: "inherit"`), e.g., *"Run `@lens-deslop` on [Family A], `@lens-arch` on [Family B], `@lens-edge-sec` on [Family C], and `@reconciler` on [Coordinator/Neutral Family]."* Reference findings via `#seq` board pointers rather than paraphrasing.
- **Option 3 (`/run-workflow` or Single-Family Fallback):** If only one model family is available, spawn **fresh isolated read-only subagents** (`invoke_subagent` with [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md), or `parallel(..., workspace="inherit")`)—each with clean context and strictly one orthogonal lens—followed by a fresh [`agents/review-reconciler.md`](../agents/review-reconciler.md) pass.

## Model-Family Roles

| Role | Responsibility | Model Assignment | Fallback (Single-Family Plan) |
|---|---|---|---|
| **Builder Family** | Authored the diff under review | Excluded from unblinded self-review | N/A |
| **Reviewer Family A — Deslop & Simplification** | Owns the verbatim user deslop prompt + complexity collapse ([`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md)) | Distinct Family A (e.g., `Gemini 4 Carbon` / `Neon`) | Fresh isolated read-only subagent |
| **Reviewer Family B — Architecture & Spec Fidelity** | Evaluates natural structure, seam depth, and fidelity to `[ORIGINAL_ASK_OR_SPEC]` | Distinct Family B (e.g., `Claude Opus / Sonnet 5.5`) | Fresh isolated read-only subagent |
| **Reviewer Family C — Edge Cases, Security & Test Integrity** | Audits failure paths, concurrency, security invariants, and non-tautological tests | Distinct Family C (or different tier/model from A & B) | Fresh isolated read-only subagent |
| **Coordinator / Reconciler** | Deduplicates findings, resolves conflicts, and applies the ROI gate ([`agents/review-reconciler.md`](../agents/review-reconciler.md)) | Neutral/high-reasoning family | Fresh isolated read-only subagent |

## Prompt Template

### Part 1 — Coordinator Kickoff Prompt
```prompt
Coordinate a two-stage Deslop & Multi-Family Review of `[TARGET_SCOPE]`.

Verbatim Original Ask (Pattern 6 — pass unedited to all reviewers):
"""
[ORIGINAL_ASK_OR_SPEC]
"""
Repo Standards & Verification Command: [REPO_STANDARDS] | `[TEST_COMMAND]`
Available Model Families: [AVAILABLE_FAMILIES]

Rules:
1. Stage 1 MUST run read-only in parallel across distinct model families (or fresh isolated threads if single-family). Do NOT edit any files during Stage 1.
2. Keep Stage 1 lens reports strictly separated so one axis never masks another. Each reviewer obeys "Repo standards override", "Always a judgement call", skips issues already enforced by linters/CI, and caps output at <400 words.
3. Stage 2 dispatches the Reconciler (agents/review-reconciler.md) to cluster consensus vs dissent and triage every finding into `Worth Doing Now`, `Defer`, or `Skip`.
4. Apply ONLY `Worth Doing Now` fixes, run `[TEST_COMMAND]`, and cap follow-up fresh-reviewer verification at max 2 rounds.
```

### Part 2 — Stage 1 Specialist Reviewer Prompts (Run in Parallel, Read-Only)

**Reviewer A — Deslop & Simplification (`agents/deslop-simplifier.md`):**
```prompt
You are Reviewer A (Deslop & Simplification, read-only). Inspect `[TARGET_SCOPE]` against the verbatim ask below and answer the user's prompt directly:

"Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?"

Focus checklist:
- Speculative generality (abstractions, config flags, or hooks with 1 caller).
- Redundant wrapper layers (`Middle Man`), dead branches, or duplicated helpers.
- Overwrought, over-mocked, or implementation-coupled tests.
- Concrete opportunities to inline, delete, or collapse complexity cleanly without breaking public contracts or removing needed validation.

Rules: Repo standards override; skip formatting/lint already enforced by CI; cite exact `file:line`; strictly <400 words. Do NOT edit files.
```

**Reviewer B — Architecture & Spec Fidelity:**
```prompt
You are Reviewer B (Architecture & Spec Alignment, read-only). Inspect `[TARGET_SCOPE]` against the verbatim ask:
"""
[ORIGINAL_ASK_OR_SPEC]
"""
Evaluate:
1. Does the diff fulfill every requirement in the verbatim ask without unrequested scope creep?
2. Are module boundaries and public seams clean and natural, or are abstractions leaking across layers?
3. Are any changes over-DRYed (merging unrelated concepts) or misaligned with `[REPO_STANDARDS]`?

Rules: Repo standards override; cite exact `file:line`; strictly <400 words. Do NOT edit files.
```

**Reviewer C — Edge Cases, Security & Test Integrity:**
```prompt
You are Reviewer C (Edge Cases, Security & Test Integrity, read-only). Inspect `[TARGET_SCOPE]` and test changes.
Evaluate:
1. Missing boundary/null/concurrency/error-handling paths and security hazards (injection, auth, path/secret exposure).
2. Test integrity: Do tests assert behavior at public seams against independent expectations, or are they tautological / testing mocks instead of real behavior? Were any existing assertions silently weakened?

Rules: Cite exact `file:line` and concrete failure scenarios; skip speculative micro-nitpicks; strictly <400 words. Do NOT edit files.
```

### Part 3 — Stage 2 Coordinator Reconciliation Prompt (`agents/review-reconciler.md`)
```prompt
You are the Read-Only Review Reconciler. Read the separated Stage 1 reports from Reviewer A (Deslop), Reviewer B (Architecture/Spec), and Reviewer C (Edge Cases/Security/Tests).

Perform ROI Reconciliation without editing files:
1. **Cluster & Preserve Signal:** Group overlapping items, clearly marking **Consensus (>=2 families/lenses)**, **Unique High-Signal** (especially critical security/correctness findings from one family), and **Conflicting Recommendations** (resolve using `[REPO_STANDARDS]` and evidence, or surface explicit trade-off).
2. **ROI Gate:** Score each surviving item on **Impact** (bug risk, clarity, maintainability) vs **Churn / Blast Radius** (lines touched, regression risk, breaking APIs).
3. **Strict Classification:** Classify EVERY item into exactly one bucket:
   - `Worth Doing Now` (high impact, clean simplification or real bug/spec fix, low churn risk)
   - `Defer (Track Separately)` (valid improvement outside current PR blast radius)
   - `Skip (Low-ROI Churn / Over-DRY Risk)` (cosmetic preference, risky over-abstraction, or already CI-enforced)
4. **Minimal Fix Plan:** Order the `Worth Doing Now` edits so deletions/simplifications happen safely and end with `[TEST_COMMAND]`.
```

## Expected Output

```markdown
## Stage 1 Findings (Per-Lens / Per-Family Summary)
- Reviewer A (Deslop & Simplification — [Family]): ...
- Reviewer B (Architecture & Spec — [Family]): ...
- Reviewer C (Edge Cases, Security & Tests — [Family]): ...

## Cross-Family Reconciliation (Consensus & Resolved Conflicts)
- Consensus items: ...
- Resolved conflicts / preserved dissent: ...

## ROI Triage
| ID | Finding | Source Lens / Family | Impact | Churn Risk | Verdict | Rationale |
|---|---|---|---|---|---|---|
| F1 | ... | ... | High/Med/Low | High/Med/Low | Worth Doing Now / Defer / Skip | ... |

## Actionable Fix Plan (Worth Doing Now Only)
1. ...

## Post-Fix Verification Gate
- Command run: `[TEST_COMMAND]` -> verbatim pass/fail result
- Follow-up fresh-reviewer check (round X of max 2): PASS / remaining blockers
```
