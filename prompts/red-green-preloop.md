# Red-Green Verification-Before-Implementation Pre-Loop Prompt

Standalone two-phase prompt establishing a **tight, deterministic, failing verification loop (Phase A: Red)** at pre-agreed public seams *before* any implementation edits begin **(Phase B: Green)**—bridging `diagnosing-bugs`, `tdd`, **Pattern 1** (Builder/Verifier split), and **Pattern 3** (Best of N). See [`docs/workflow-evaluations.md`](../docs/workflow-evaluations.md) for design rationale and failure modes.

---

## When to Use
- Before writing implementation code for bug fixes, behavioral features, refactors with invariant contracts, or **any task feeding into [`/best-of-n`](../skills/best-of-n/SKILL.md)** (which relies on an automatic deterministic oracle per `arXiv:2407.21787`).
- **Skip when:** Doing pure visual/UI layout exploration, docs-only edits, or open-ended design lacking an executable pass/fail oracle (run [`/council-design`](../skills/council-design/SKILL.md) first).

## Inputs
- `[TASK_OR_BUG_SPEC]`: Verbatim requirement, bug symptom, or acceptance criteria (Pattern 6).
- `[TARGET_SEAMS]` *(optional — proposed in Phase A Step 1 if blank)*: Public API, CLI command, HTTP route, or exported boundary to test at.
- `[TEST_RUNNER_OR_ENV]`: Repo test command (`pytest`, `npm test`, `cargo test`, etc.) or execution constraints.
- `[RISK_TIER]`: `Standard` (single-thread Phase A → Phase B) or `High-Stakes / Best-of-N` (locks Phase A via fresh [`agents/independent-verifier.md`](../agents/independent-verifier.md) before Phase B).

## Antigravity Invocation
- **Option 1 (Slash Skill — Recommended):** Run `/red-green-verify [TASK_OR_BUG_SPEC]` ([`skills/red-green-verify/SKILL.md`](../skills/red-green-verify/SKILL.md)).
- **Option 2 (Subagent Seam Lock — Pattern 1):** Execute Phase A in the main thread, then spawn [`agents/independent-verifier.md`](../agents/independent-verifier.md) (`invoke_subagent`) as a fresh read-only verifier to audit the Red check before starting Phase B.
- **Option 3 (Bridge to Pattern 3 `/best-of-n`):** Pass the locked Phase A Red command directly as `[EVAL_CMD]` into [`/best-of-n`](../skills/best-of-n/SKILL.md) or `/run-workflow` (`workspace="branch"`).

## Model-Family Roles

| Role | Responsibility | Model Assignment | Fallback (Single-Family Plan) |
|---|---|---|---|
| **Seam Author** | Proposes public seams and writes 1–3 tight Red-capable checks | Main Thread (`Builder Family`: default **Gemini 4 Neon (High)**, or **Neon (XHigh)** for complex/security seams) | Active model |
| **Independent Seam Verifier** | Audits Phase A check for tautology/coupling *before* Phase B, and audits final diff *after* Phase B ([`agents/independent-verifier.md`](../agents/independent-verifier.md)) | `Verifier Family != Builder Family` via `swarm{action:"models"}` — default **Claude Opus (Medium)** (Anthropic) for Neon builds | Fresh isolated read-only subagent |
| **Green Implementer** | Writes minimal vertical code to turn locked Red check Green without weakening assertions | `Builder Family`: **Gemini 4 Neon (High)** (or **Neon (XHigh)** for security/architecture seams; `N` parallel worktrees in `/best-of-n`) | Active model |

## Prompt Template

### Phase A Prompt — Establish & Lock the Tight Red Loop (NO Implementation Edits Allowed)
```prompt
Execute Phase A ONLY (Red Verification Setup) for the verbatim ask below. Do NOT edit production/implementation code yet.

Verbatim Task / Bug Spec:
"""
[TASK_OR_BUG_SPEC]
"""
Target Seams (if known): [TARGET_SEAMS]
Test Runner / Env: [TEST_RUNNER_OR_ENV]
Risk Tier: [RISK_TIER]

Follow these steps strictly in order:
1. **Agree on Public Seams First:** Name 1–3 public boundaries (API function, CLI command, HTTP route, exported interface) where observable behavior can be checked without reaching inside private internals.
   - Mock ONLY at true system boundaries (external network, clock/RNG, test DB) — NEVER mock internal collaborators.
   - If no clean public seam exists, STOP and report that architectural finding instead of writing a shallow or implementation-coupled test.
2. **Build One Tight Red-Capable Check (Vertical Tracer-Bullet Slice):**
   - Write 1–3 high-signal cases targeting the core behavior (NEVER bulk-generate a massive horizontal test suite against imagined internals).
   - Derive expected values from an independent source of truth (spec literal, worked example, known-good reference) — NEVER recompute expectations using implementation logic (no tautological assertions).
   - Ensure the check satisfies all 4 properties: **Red-capable** (fails now, passes when fixed), **Deterministic** (pinned time, seeded RNG, isolated temp paths), **Fast** (seconds, not minutes), and **Agent-runnable** (single non-interactive command; redact any secrets as `<REDACTED>`).
3. **Run & Capture Verbatim Red Output:** Execute the command on current HEAD now and paste the exact command + failing output proving it fails for the expected symptom/reason.
4. **Seam Lock Gate (Mandatory for High-Stakes / Best-of-N):** Spawn a fresh read-only verifier (agents/independent-verifier.md) to confirm the check tests the real seam, is non-tautological, and fails on HEAD.

**HARD STOP:** Do NOT start Phase B until Phase A passes all 4 properties and outputs verbatim Red evidence.
```

### Phase B Prompt — Minimal Green Implementation Loop + Post-Green Audit
```prompt
Execute Phase B (Green Implementation Loop) against the locked Phase A Red check above.

Rules:
1. **Minimal Vertical Implementation:** Implement ONLY what is needed to turn the locked Phase A command Green (single stream, Builder+Verifier, or `/best-of-n` worktrees using the Phase A command as the deterministic eval).
2. **Non-Weakening Invariant:** Do NOT delete, skip, loosen, or rewrite Phase A assertions to force Green.
3. **Full Verification Run:** Execute the locked Phase A check AND the broader existing suite (`[TEST_RUNNER_OR_ENV]`), capturing verbatim passing outputs.
4. **Post-Green Fresh Verifier Audit:** Dispatch a fresh read-only verifier (agents/independent-verifier.md) with the verbatim `[TASK_OR_BUG_SPEC]`, the final `git diff`, and the test outputs to confirm the diff satisfies the ask and Phase A assertions remained intact.
5. **Defer Refactoring:** Do NOT refactor or clean up style inside the Red-Green cycle; record any structural bloat notes to run through `/deslop-review` afterward.
```

## Expected Output

````markdown
## Phase A Gate Report (Red Loop)
- **Agreed Seam(s):** [public interface / boundary & system-boundary mocks only]
- **Tight Red Command:** `[exact command]`
- **4-Property Check:** [x] Red-capable | [x] Deterministic | [x] Fast | [x] Agent-runnable
- **Verbatim Red Output:**
  ```text
  [exact failing output]
  ```
- **Seam Verifier Verdict (`High-Stakes / Best-of-N`):** PASS / FAIL + locked test files/hunks

## Phase B Completion Report (Green Loop)
- **Changed Files:** [minimal implementation file list]
- **Verbatim Green Output (Phase A Check + Regression Suite):**
  ```text
  [exact passing output]
  ```
- **Fresh Verifier Sign-Off:** PASS / FAIL (spec fidelity & assertion non-weakening confirmed)
- **Deferred Cleanup Notes (for `/deslop-review`):** [any follow-up simplification candidates]
````
