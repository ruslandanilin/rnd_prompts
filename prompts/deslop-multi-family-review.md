# Deslop & Multi-Family Coordinated Review Prompt

Standalone prompt combining the user's simplification/deslop review directive with **Pattern 4** (cross-model-family diversity), **Pattern 5** (parallel read-only specialist lenses), **Bounded Cross-Family Peer Push-Back** (using `/swarm`'s shared board so model families cross-examine each other's proposed edits), and a **Coordinator ROI Reconciliation** gate to decide what is actually worth doing. See [`docs/workflow-evaluations.md`](../docs/workflow-evaluations.md) for rationale and failure modes.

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
- **Option 1 (Slash Skill — Full 4-Lens Roster, Recommended):** Run `/deslop-review [TARGET_SCOPE]` ([`skills/deslop-review/SKILL.md`](../skills/deslop-review/SKILL.md)), which dispatches all 4 granular lenses (`@deslop` Lens 1, `@arch` Lens 2, `@edges` Lens 3, `@security-tests` Lens 4).
- **Option 2 (`/swarm` Compact 3-Worker Multi-Family Roster with Peer Push-Back):** Check live models via `swarm{action:"models", all:true}`, group by vendor family (`Google`, `Anthropic`, `OpenAI`/other), and assign strictly cross-family read-only workers (`workspace: "inherit"`): `@architect` (Family B = Lens 2 `@arch`, **Gemini 4 Neon (XHigh)**), `@simplifier` (Family A = Lens 1 `@deslop`, **Claude Opus (Medium)** for direct cross-family tension), and `@skeptic` (Family C = Lenses 3 + 4 `@edges` + `@security-tests`, **3rd vendor family** if available—on 2-family plans, **Claude Opus (Medium)** for general diffs when Builder was Google, or **Gemini 4 Neon (XHigh)** for security-heavy diffs), plus `@reconciler` (**Gemini 4 Neon (XHigh)** or 3rd vendor). Run independent Stage 1 proposals first (no anchoring), then 1–2 bounded rounds of Stage 2 cross-family push-back via `@mentions` (`concede` / `refine` / `unresolved dissent`), then Stage 3 ROI reconciliation referencing `#seq` board pointers. *(When 4 slots are available or a diff touches high-risk auth/parsing/I/O boundaries, split `@skeptic` into `@edges` [3rd vendor or **Opus (Medium)**] and `@security-tests` [**Neon (XHigh)**] for a balanced 2 Google / 2 Anthropic panel.)*
- **Option 3 (`/run-workflow` or Single-Family Fallback):** If only one model family is available or no shared board is active, spawn **fresh isolated read-only subagents** (`invoke_subagent` with [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md), or `parallel(..., workspace="inherit")`)—each with clean context and strictly one orthogonal lens—skip Stage 2 peer rounds to avoid coordination tax, and run a fresh [`agents/review-reconciler.md`](../agents/review-reconciler.md) pass.

## Model-Family Roles

| Role (`3-Worker` ↔ `/deslop-review` `4-Lens` Map) | Responsibility | Model Assignment | Fallback (Single-Family Plan) |
|---|---|---|---|
| **Builder Family** | Authored the diff under review | Excluded from unblinded self-review | N/A |
| **Reviewer Family A — `@simplifier` (`@deslop`, Lens 1)** | Owns the verbatim user deslop prompt + complexity collapse ([`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md)); pushes back on `@architect`'s added indirection | **Claude Opus (Medium)** *(Anthropic — opposing family to `@architect`)* | Fresh isolated read-only subagent |
| **Reviewer Family B — `@architect` (`@arch`, Lens 2)** | Evaluates natural structure, seam depth, and fidelity to `[ORIGINAL_ASK_OR_SPEC]`; pushes back on coupling/grain violations | **Gemini 4 Neon (XHigh)** *(Google)* | Fresh isolated read-only subagent |
| **Reviewer Family C — `@skeptic` (`@edges` + `@security-tests`, Lenses 3 + 4)** | Combines Lens 3 (edge/failure/concurrency paths & spec drift) + Lens 4 (security invariants & test integrity); stress-tests peer proposals for unsafe cuts, over-DRYing, and low-ROI churn | **OpenAI / 3rd vendor** if available; on 2-family plans **Claude Opus (Medium)** (general) or **Gemini 4 Neon (XHigh)** (security-heavy; in 4-lens split: `@edges` 3rd vendor/`Opus Medium` + `@security-tests` `Neon XHigh`) | Fresh isolated read-only subagent (or split into `@edges` + `@security-tests`) |
| **Coordinator / Reconciler (`@reconciler`)** | Reconciles initial findings + push-back outcomes (`concede`/`refine`/`dissent`) and applies the ROI gate ([`agents/review-reconciler.md`](../agents/review-reconciler.md)) | **Gemini 4 Neon (XHigh)** *(Google)* or **3rd vendor** neutral tie-breaker | Fresh isolated read-only subagent |

## Prompt Template

### Quick All-in-One `/swarm` Prompt (Recommended for Interactive Debate)
```prompt
/swarm Review `[TARGET_SCOPE]` and answer this verbatim ask:

"Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?"

Verbatim Original Ask (Pattern 6 — pass unedited to all agents):
"""
[ORIGINAL_ASK_OR_SPEC]
"""
Repo Standards & Verification Command: [REPO_STANDARDS] | `[TEST_COMMAND]`
Available Model Families: [AVAILABLE_FAMILIES]

First check `swarm{action:"models", all:true}` and spawn 3 read-only agents (`workspace: "inherit"`) across strictly distinct vendor families in [AVAILABLE_FAMILIES] (never put opposing lenses `@simplifier` and `@architect` on the same vendor family; if only 1 family is available, use fresh isolated single-family threads and report exact models run; split `@skeptic` into separate `@edges` + `@security-tests` workers if 4 `/deslop-review` lenses are needed):
1. `@simplifier` (Family A — `/deslop-review` Lens 1 `@deslop`, default **Claude Opus (Medium)**) — Deslop & tree-shake: find dead code, speculative abstractions, redundant wrappers, overwrought logic/tests, and concrete ways to inline or collapse complexity.
2. `@architect` (Family B — `/deslop-review` Lens 2 `@arch`, default **Gemini 4 Neon (XHigh)**) — Structure, seams & spec fidelity: find what feels awkward architecturally, leaky boundaries, unnatural indirection, fights with repo grain, or drift from `[ORIGINAL_ASK_OR_SPEC]`.
3. `@skeptic` (Family C — `/deslop-review` Lenses 3+4 `@edges` + `@security-tests`, default **3rd vendor family** if available, else **Claude Opus (Medium)** for general diffs or **Gemini 4 Neon (XHigh)** for security-heavy diffs; in 4-lens mode use `@edges` on 3rd vendor/`Opus Medium` + `@security-tests` on `Neon XHigh`) — Edge cases, security, test integrity & pragmatic push-back: catch boundary/security bugs and tautological/weakened tests, and stress-test peer proposals against broken invariants, unsafe cuts, over-DRYing, and low-ROI churn.

Global rules: Repo standards (`[REPO_STANDARDS]`) override heuristics; skip formatting/lint already enforced by CI; cite verified `file:line`; do NOT edit any files during review.

Phase 1 — Independent proposals (no anchoring):
Each agent inspects `[TARGET_SCOPE]` independently first (do not react to peers yet) and posts concise proposals (<400 words) with exact `file:line`, the concrete change, and net impact.

Phase 2 — Cross-family push-back (max 2 rounds):
Agents read each other's `#seq` posts and `@mention` each other directly to push back—no polite rubber-stamping:
- `@simplifier` pushes back on `@architect` when proposed restructures add layers/indirection instead of collapsing complexity.
- `@architect` pushes back on `@simplifier` when inlining creates awkward coupling or breaks natural seams.
- `@skeptic` challenges both on unsafe cuts (dropped edge-case/error/security handling, weakened behavioral tests), over-DRYing, and low-ROI churn.
Every challenged agent replies once to **concede**, **refine**, or **mark unresolved dissent**.

Phase 3 — Coordinator reconciliation & approval gate:
Reconcile the board (using `agents/review-reconciler.md` on **Gemini 4 Neon (XHigh)** or a **3rd vendor family**) into:
1. **Worth Doing Now** — agreed high-ROI simplifications/fixes in safe edit order.
2. **Defer** — valid structural improvements whose blast radius exceeds this change.
3. **Skip / Dropped in Push-Back** — proposals rejected in push-back or low-ROI churn, with rationale.
4. **Unresolved Dissent** — genuine architectural trade-offs where model families still disagree, summarized for my call.

Wait for my approval before editing (unless I explicitly asked you to apply fixes immediately). Once approved, coordinate edits cleanly (single pass if overlapping, disjoint lanes if separable), run `[TEST_COMMAND]`, and cap follow-up fresh verification at max 2 total rounds.
```

---

### Structured Multi-Part Template (For Custom Dispatch & Non-`/swarm` Fallbacks)

#### Part 1 — Coordinator Kickoff Prompt
```prompt
Coordinate a Deslop & Multi-Family Review of `[TARGET_SCOPE]`.

Verbatim Original Ask (Pattern 6 — pass unedited to all reviewers):
"""
[ORIGINAL_ASK_OR_SPEC]
"""
Repo Standards & Verification Command: [REPO_STANDARDS] | `[TEST_COMMAND]`
Available Model Families: [AVAILABLE_FAMILIES]

Rules:
1. Stage 1 MUST run read-only in parallel across distinct model families (or fresh isolated threads if single-family). Do NOT edit any files and do NOT let reviewers anchor on each other during Stage 1.
2. Keep Stage 1 lens reports strictly separated so one axis never masks another. Each reviewer obeys "Repo standards override", "Always a judgement call", skips issues already enforced by linters/CI, and caps output at <400 words.
3. Stage 2 (`/swarm` mode only, max 2 rounds): Run bounded peer push-back via `@mentions` so families cross-examine each other's proposed edits and resolve every challenge as `concede`, `refine`, or `unresolved dissent`. Skip Stage 2 in one-shot `invoke_subagent` / `/run-workflow` fallbacks to avoid coordination tax.
4. Stage 3 dispatches the Reconciler (agents/review-reconciler.md) to ingest Stage 1 reports + Stage 2 resolutions, preserve dissent, and triage every finding into `Worth Doing Now`, `Defer`, or `Skip / Dropped in Push-Back`.
5. Wait for user approval before editing (unless immediate fixes were requested). Apply ONLY `Worth Doing Now` fixes, run `[TEST_COMMAND]`, and cap follow-up fresh-reviewer verification at max 2 rounds.
```

#### Part 2 — Stage 1 Specialist Reviewer Prompts (Run in Parallel, Read-Only, No Anchoring)

**Reviewer A (`@simplifier` / Lens 1 `@deslop`) — Deslop & Simplification (`agents/deslop-simplifier.md`):**
```prompt
You are Reviewer A / `@simplifier` (Deslop & Simplification, read-only). Inspect `[TARGET_SCOPE]` independently against the verbatim ask below and answer the user's prompt directly:

"Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?"

Focus checklist:
- Speculative generality (abstractions, config flags, or hooks with 1 caller).
- Redundant wrapper layers (`Middle Man`), dead branches, or duplicated helpers.
- Overwrought, over-mocked, or implementation-coupled tests.
- Concrete opportunities to inline, delete, or collapse complexity cleanly without breaking public contracts or removing needed validation.

Rules: Repo standards override; skip formatting/lint already enforced by CI; cite exact `file:line`; strictly <400 words. Do NOT edit files or anchor on peer posts before posting your Stage 1 report.
```

**Reviewer B (`@architect` / Lens 2 `@arch`) — Architecture & Spec Fidelity:**
```prompt
You are Reviewer B / `@architect` (Architecture & Spec Alignment, read-only). Inspect `[TARGET_SCOPE]` independently against the verbatim ask:
"""
[ORIGINAL_ASK_OR_SPEC]
"""
Evaluate:
1. Does the diff fulfill every requirement in the verbatim ask without unrequested scope creep?
2. Are module boundaries and public seams clean and natural, or are abstractions leaking across layers or fighting the repo's natural grain?
3. Are any changes over-DRYed (merging unrelated concepts) or misaligned with `[REPO_STANDARDS]`?

Rules: Repo standards override; cite exact `file:line`; strictly <400 words. Do NOT edit files or anchor on peer posts before posting your Stage 1 report.
```

**Reviewer C (`@skeptic` / Lenses 3+4 `@edges` + `@security-tests`) — Edge Cases, Security & Test Integrity:**
```prompt
You are Reviewer C / `@skeptic` (Edge Cases, Security & Test Integrity, read-only). Inspect `[TARGET_SCOPE]` and test changes independently.
Evaluate:
1. Missing boundary/null/concurrency/error-handling paths and security hazards (injection, auth, path/secret exposure).
2. Test integrity: Do tests assert behavior at public seams against independent expectations, or are they tautological / testing mocks instead of real behavior? Were any existing assertions silently weakened?

Rules: Cite exact `file:line` and concrete failure scenarios; skip speculative micro-nitpicks; strictly <400 words. Do NOT edit files or anchor on peer posts before posting your Stage 1 report.
```

#### Part 3 — Stage 2 Cross-Family Push-Back Prompt (`/swarm` Mode, Max 2 Rounds)
```prompt
All Stage 1 reports are posted. Now run bounded cross-family push-back on the board (max 2 rounds, read-only, reference `#seq` posts directly):
- `@simplifier`: `@mention` `@architect` if any proposed restructuring adds layers, indirection, or scope without clear net simplification.
- `@architect`: `@mention` `@simplifier` if any proposed inlining or deletion creates awkward coupling, shotgun surgery, or violates `[ORIGINAL_ASK_OR_SPEC]` / `[REPO_STANDARDS]`.
- `@skeptic`: `@mention` both to challenge unsafe cuts (dropped error/boundary/security guards or weakened tests), over-DRYing of unrelated paths, and low-ROI churn.

No polite rubber-stamping. Every challenged author replies once to:
1. **Concede** (withdraw the proposal),
2. **Refine** (narrow or adjust the proposal to preserve invariants), or
3. **Unresolved Dissent** (state the exact architectural trade-off for human/reconciler call).
```

#### Part 4 — Stage 3 Coordinator Reconciliation Prompt (`agents/review-reconciler.md`)
```prompt
You are the Read-Only Review Reconciler. Read the separated Stage 1 reports from `@simplifier` (Deslop), `@architect` (Architecture/Spec), and `@skeptic` (Edge Cases/Security/Tests), plus any Stage 2 cross-family push-back resolutions (`concede` / `refine` / `unresolved dissent`).

Perform ROI Reconciliation without editing files:
1. **Cluster & Preserve Signal:** Group overlapping items, honor Stage 2 concessions/refinements, and clearly mark **Consensus (>=2 families/lenses)**, **Unique High-Signal** (especially critical security/correctness findings from one family), and **Conflicting Recommendations / Unresolved Dissent** (resolve using `[REPO_STANDARDS]` and evidence, or surface explicit trade-offs).
2. **ROI Gate:** Score each surviving item on **Impact** (bug risk, clarity, maintainability) vs **Churn / Blast Radius** (lines touched, regression risk, breaking APIs).
3. **Strict Classification:** Classify EVERY item into exactly one bucket:
   - `Worth Doing Now` (high impact, clean simplification or real bug/spec fix, low churn risk)
   - `Defer (Track Separately)` (valid improvement outside current PR blast radius)
   - `Skip / Dropped in Push-Back` (withdrawn/rejected during push-back, low-ROI churn, over-DRY risk, cosmetic preference, or already CI-enforced)
4. **Minimal Fix Plan:** Order the `Worth Doing Now` edits so deletions/simplifications happen safely and end with `[TEST_COMMAND]`.
```

## Expected Output

```markdown
## Stage 1 Findings (Per-Lens / Per-Family Summary)
- `@simplifier` (Deslop & Simplification — [Family]): ...
- `@architect` (Architecture & Spec — [Family]): ...
- `@skeptic` (Edge Cases, Security & Tests — [Family]): ...

## Stage 2 Push-Back & Cross-Family Reconciliation
- Consensus / Refined proposals: ...
- Dropped in Push-Back (and why): ...
- Resolved conflicts / Unresolved Dissent (for user call): ...

## ROI Triage
| ID | Finding | Source Lens / Family | Impact | Churn Risk | Verdict | Rationale |
|---|---|---|---|---|---|---|
| F1 | ... | ... | High/Med/Low | High/Med/Low | Worth Doing Now / Defer / Skip | ... |

## Actionable Fix Plan (Worth Doing Now Only — Pending Approval)
1. ...

## Post-Fix Verification Gate (After Approval)
- Command run: `[TEST_COMMAND]` -> verbatim pass/fail result
- Follow-up fresh-reviewer check (round X of max 2): PASS / remaining blockers
```
