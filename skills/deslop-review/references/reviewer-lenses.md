# Reviewer Lenses, ROI Triage & Conflict Reconciliation Reference

Single source of truth for the 4 orthogonal read-only lenses, output contract, Worth-Doing ROI rubric, and inter-lens conflict resolution rules used by `/deslop-review`, `deslop-simplifier`, and `review-reconciler`.

## 1. Orthogonality & Test-Review Boundary

- Every lens runs **read-only** on the **same** pinned diff, files, and verbatim user ask, staying strictly inside its assigned lane.
- **Explicit test-review boundary (prevents overlap):**
  - **Lens 1 (`Simplification & Deslop`)** owns **overwrought tests** (excessive mocking, redundant test permutations, heavy test helper scaffolding, internal-call-count assertions).
  - **Lens 4 (`Security & Test Integrity`)** owns **test reliability & security** (tautological assertions recomputing implementation logic, weakened/skipped/deleted assertions, missing failure-path coverage, security vulnerabilities).
- **Standards override:** Repository conventions (`AGENTS.md`, style guides) override heuristic smells. Skip formatting or lint issues already enforced by automated tooling.
- **Judgement-call rule:** Treat Fowler code smells as diagnostic questions, never mechanical mandates to split or rename code.

## 2. The 4 Orthogonal Lens Briefs

### Lens 1: Simplification & Deslop (`deslop-simplifier`)
- **Focus:** Collapse unnecessary layers, tree-shake dead exports/flags/helpers, replace unnatural indirection with direct control flow, and prune overwrought logic or overwrought tests.
- **Fowler smells (judgement calls):** `Speculative Generality` (unused hooks, parameters, options, or abstractions with 1 concrete caller), `Middle Man` (pass-through wrappers adding zero translation), `Duplicated Code` (repeated logic shapes that merge cleanly without false coupling), `Data Clumps`, `Mysterious Name`.
- **AI-slop markers:** Defensive `try/catch` swallowing/rewrapping errors without context, redundant re-exports, obvious line-by-line comments, and mock-heavy tests verifying internal wiring instead of public seam behavior.
- **Bar:** Every proposal must yield **net complexity reduction** (delete or inline beats rename or split).

### Lens 2: Architecture & Seams
- **Focus:** Module depth, seam placement, interface ergonomics (including API/UX consumer ergonomics when applicable), and cross-file coupling.
- **Fowler smells (judgement calls):** `Shotgun Surgery` (one logical change scattered across many files), `Divergent Change` (unrelated reasons to change packed into one module), `Feature Envy`, `Message Chains`, `Refused Bequest`, `Primitive Obsession`, `Repeated Switches`.
- **Core question:** *"What is awkward architecturally, and does this diff respect public seams without leaking internals?"*

### Lens 3: Edge Cases & Correctness
- **Focus:** Boundary inputs (`empty`, `null`/`None`, `0`, `max`, Unicode), error propagation, concurrency/race windows, partial-failure state cleanup, and spec-to-diff faithfulness (missing requirements or unintended behavior drift).
- **Core question:** *"Where can valid or adversarial runtime inputs break invariants, lose state, or silently return wrong results?"*

### Lens 4: Security & Test Integrity
- **Focus:**
  1. **Test integrity:** Tautological assertions (`expect(fn(x)).toBe(fn(x))`), boundary-violation mocks stubbing internal collaborators, deleted/skipped/weakened assertions, and missing negative/error-path tests.
  2. **Security & trust boundaries:** Injection (SQL/command/template/path traversal), XSS/SSRF, authn/authz bypasses, secret/PII leakage, unsafe deserialization, and insecure defaults. Expand security depth whenever the diff touches auth, parsing, network, filesystem I/O, secrets, or shell execution.

## 3. Per-Lens Output Contract (4 Mandatory Fields)

Cap each lens report at **< 400 words** (or output `NO_FINDINGS` if clean). Uncited claims are discarded by the reconciler. Every item must include:

1. **`Claim`:** Concise statement of the smell, defect, or risk and why it matters.
2. **`Evidence`:** Verified `path/to/file:line` and quoted symbol or 1–5 line snippet observed directly via `read_file` / `git diff`.
3. **`Severity`:** `Blocker` (bug, security flaw, data loss, broken spec) | `Major` (clear bloat, awkward seam, or missing critical check) | `Minor` (localized cleanup).
4. **`Proposed Action`:** Concrete minimal change (`inline fn X into Y`, `delete unused flag Z`, `add empty-input guard`).

## 4. Cross-Family Peer Push-Back Protocol (`/swarm` Mode, Max 2 Rounds)

When running in `/swarm` mode with a shared board, insert a bounded peer push-back pass **after** all Stage 1 lenses finish independently (so nobody anchors early) and **before** Stage 2/3 reconciliation. *(Skip in one-shot `invoke_subagent` / `/run-workflow` fallbacks or when all lenses return `NO_FINDINGS`.)*

- **Cross-lens challenge matrix:**
  - **Lens 1 (`deslop`) → Lens 2 (`arch`):** Push back when proposed structural refactors add layers, indirection, or scope without clear net complexity reduction.
  - **Lens 2 (`arch`) → Lens 1 (`deslop`):** Push back when proposed inlining or deletions create awkward coupling, shotgun surgery, or violate public seams / repo grain.
  - **Lens 3 (`edges`) & Lens 4 (`security-tests`) → Lenses 1 & 2:** Stress-test every proposed edit for unsafe cuts (dropped boundary/error/security checks, weakened behavioral assertions), over-DRYing unrelated concepts, and low-ROI churn.
- **Concrete challenge targets (no polite rubber-stamping):**
  1. **Fake simplification:** Moving complexity elsewhere, over-DRYing unrelated branches, or adding new abstractions.
  2. **Unsafe cuts:** Weakening invariants, error context, public contracts, security boundaries, or real seam tests.
  3. **Low-ROI churn:** Cosmetic preferences or large blast radius for marginal clarity gain.
- **Forced terminal states (hard cap: 2 rounds max):** Every challenged author replies once referencing `#seq` to **`concede`** (withdraw), **`refine`** (adjust to preserve invariants), or record **`unresolved dissent`** (crisp trade-off for human/reconciler decision), then posts `[pushback-done]`.

## 5. Worth-Doing ROI Triage & Conflict Resolution

### Worth-Doing ROI Triage Rubric

| Bucket | Criteria | Action |
|---|---|---|
| **Worth Doing Now** | Fixes a verified `Blocker` (correctness, security, spec gap, test integrity), OR removes dead code / collapses clear bloat (`Speculative Generality`, `Middle Man`, overwrought test) with **low regression risk** and **high clarity gain** inside the current diff (including proposals sharpened via peer push-back). | Include in ordered edit plan. |
| **Defer** | Valid structural improvement (e.g., splitting a module for `Divergent Change`) whose blast radius exceeds the current task or lacks seam test coverage. | Record with rationale and follow-up scope; do not expand current diff. |
| **Skip / Churn** | Proposals withdrawn/rejected in peer push-back, pure naming/style preference, speculative abstraction for 1 caller, theoretical edge case ruled out by caller invariants, or net-LOC-increasing refactor with negligible clarity gain. | Reject explicitly (with push-back rationale) so later rounds do not re-raise it. |

### Inter-Lens Conflict Resolution & Dissent Preservation

1. **Correctness / Security vs. Simplification:** Verified `Blocker` correctness or security invariants always win over shortening code; choose the **simplest** fix that preserves the invariant.
2. **Deslop ("inline/delete") vs. Architecture ("extract/abstract"):** Default to **Deslop** when there is only 1 concrete caller and no public seam contract (`Speculative Generality`); side with **Architecture** only when `>= 2` independent callers or an explicit public/plugin boundary requires the seam.
3. **Deslop ("trim overwrought test") vs. Test Integrity ("keep coverage"):** Prune redundant permutations and internal-mock assertions while preserving or strengthening at least one non-tautological assertion per public seam behavior.
4. **Dissent Preservation:** When two lenses or distinct model families fundamentally disagree on a `Major` architectural trade-off, record both positions concisely under **Dissenting Views** for human judgement rather than inventing a muddled compromise.
