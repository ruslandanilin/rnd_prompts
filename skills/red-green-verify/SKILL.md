---
name: red-green-verify
description: >-
  Establish and verify a tight, deterministic failing ("red") check at a
  pre-agreed seam before writing implementation code, then gate minimal "green"
  changes with a fresh read-only verifier. Use when implementing non-trivial
  features, fixing bugs, or preparing an eval loop for /best-of-n. Don't use
  for trivial one-line or docs edits, post-build cleanup reviews (use
  deslop-review), or open-ended design without deterministic checks (use
  council-design).
---

# Red-Green Verification-Before-Implementation

Build external deterministic feedback before writing production code, then verify completion in a fresh read-only thread. Research shows models cannot reliably self-correct without external feedback (`arXiv:2310.01798`), same-thread self-review favors the model's own prior output (`arXiv:2404.13076`), and automated eval loops unlock dramatic Best-of-N gains (`arXiv:2407.21787`: 15.9% to 56%).

## Scope Gate

- **Use this workflow** for bug fixes, non-trivial features, multi-file edits, or preparing a `/best-of-n` eval gate.
- **Skip** for trivial one-line/docs edits or open-ended architecture choices lacking a deterministic check.

## Phase A — Establish & Lock the Red Loop (Pre-Implementation)

Complete every step below before editing any implementation file.

1. **Agree on the Seam:** Identify the public observable boundary (`CLI`, `HTTP endpoint`, exported API, or `DOM` contract) matching the project's domain vocabulary. If the public interface shape is ambiguous, ask the user before writing tests.
2. **Build One Tight Red Check (Vertical Slice):** Consult [verification-seams.md](references/verification-seams.md) when selecting a loop tactic, mocking external boundaries, or verifying non-tautology. Write **one** deterministic test or command targeting that seam using an **independent expected value** (literal, worked example, or spec—never recomputed like the implementation). For bugs, minimize the repro until every input element is load-bearing.
3. **Run & Observe Red (Mandatory Gate):** Execute the command and capture verbatim output proving it fails **for the expected reason** (the missing feature or exact bug symptom—never a syntax, import, or setup error).
   - *Completion criterion:* One **tight** (fast, deterministic, agent-runnable) command has run Red on the exact target symptom.
4. **Optional Fresh-Verifier Seam Audit (High-Stakes or `/best-of-n` Prep):** Spawn `../../agents/independent-verifier.md` via `invoke_subagent` (or `/swarm` pinned strictly to a **different vendor family** than the Seam Author via `swarm{action:"models"}`—default **Claude Opus (Medium)** when the author is **Gemini 4 Neon (High/XHigh)**) in **Mode 1 — Phase A Seam Audit**.
   - *Standalone fallback (if `../../agents/independent-verifier.md` is absent):* Spawn any fresh read-only subagent with an inline brief asking it to check: (a) public seam targeting, (b) non-tautological literal oracle, (c) exact symptom assertion, and (d) live failing Red execution.
   - **Lock Phase A Check (Required even if Mode 1 is skipped):** Record the locked verification command, test file paths, and a snapshot of the Phase A test (e.g., capture `git diff -- <test_file>`, stage the Phase A test, or record its assertion hash) before starting Phase B so Phase B verification can detect intra-session test mutation.
5. **Choose Execution Path:**
   - **Standard task:** Proceed to **Phase B**.
   - **Hard algorithmic, optimization, or multi-approach bug fix:** Hand the locked Phase A command directly to `/best-of-n` as its deterministic worktree eval oracle.

## Phase B — Minimal Green Implementation + Pattern 1 Gate

1. **Minimal Green Slice:** Implement only enough code to turn the locked Phase A check Green. Keep refactoring out of the Red-Green loop.
   - **Invariant:** Preserve all Phase A assertions intact. Never delete, skip, loosen tolerances on, or replace seam checks with internal collaborator mocks.
   - Run the Phase A command plus the existing regression suite until Green.
2. **Fresh Pattern 1 Builder/Verifier Gate:** For changes that matter, spawn `../../agents/independent-verifier.md` in a **brand-new read-only thread** (`workspace: "inherit"`). When running via `/swarm`, call `swarm{action:"models"}` and pin Builder to **Gemini 4 Neon (High)** (or **Neon (XHigh)** for security/architecture-critical seams) and `@verifier` strictly to a **different vendor family** (`!= Builder Family`, default **Claude Opus (Medium)** for Neon builds; flip to Neon High/XHigh if the Builder was Anthropic). If only one family is available, use a fresh isolated thread and report the single-family fallback honestly.
   - *Standalone fallback (if `../../agents/independent-verifier.md` is absent):* Spawn a fresh read-only subagent (`write_file`/`edit_file` omitted) and instruct it to audit spec alignment, check for weakened/tautological tests, execute the verification commands directly, and return `PASS` or `FAIL`.
   - **Pattern 6 Verbatim Handoff:** Include in the verifier brief: (a) the user's **verbatim** ask, (b) the locked Phase A check command, test paths, and Phase A test snapshot/diff (if captured), (c) the `git diff` command/scope, and (d) an explicit instruction to audit test integrity.
3. **Verdict Loop & Post-Green Cleanup:**
   - **`FAIL`:** Fix defects in the main Builder thread, re-run local checks, and spawn a **brand-new** fresh verifier thread (never reuse a stale verifier or let a verifier edit files).
   - **`PASS`:** Slice complete. Repeat Phase A -> Phase B for the next vertical slice, or invoke `/deslop-review` post-green to simplify and tree-shake complex diffs.

## Cross-References

- Local reference: [verification-seams.md](references/verification-seams.md)
- Verifier agent: `../../agents/independent-verifier.md`
- Optional package peers: `/best-of-n`, `/deslop-review`, `../../prompts/red-green-preloop.md`, `../../docs/workflow-evaluations.md`
