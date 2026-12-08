# Workflow Evaluations & Integration Design

## Evaluation Scope

This document critically evaluates three daily-workflow prompts and techniques alongside the research-backed orchestration patterns in [`docs/source-analysis.md`](source-analysis.md) and [`docs/pattern-selection-guide.md`](pattern-selection-guide.md), defining how each is integrated—and when each should be skipped—across this package's prompts, skills, and custom subagents.

| Workflow | Primary Purpose | Research / Empirical Grounding | Complements Pattern(s) | Antigravity Entry Point | When to Skip |
|---|---|---|---|---|---|
| **A. Simplification / Deslop + Multi-Family Coordinated Review** | Collapse AI code bloat, dead abstractions, and overwrought tests; triage cross-family findings by ROI. | YK's 80k-LOC bloat warning; `arXiv:2404.18796` (PoLL); `arXiv:2404.13076` (self-preference); `doi:10.1109/32.391380` (`+35%` defects); `arXiv:2308.07201` (ChatEval). | Pattern 4 (cross-family diversity) + Pattern 5 (orthogonal review lenses) + Pattern 7 (post-build gate) | [`/deslop-review`](../skills/deslop-review/SKILL.md), [`prompts/deslop-multi-family-review.md`](../prompts/deslop-multi-family-review.md) | `<30`-line single-file fixes, formatting/lint issues enforced by CI, throwaway spikes |
| **B. Red-Green Verification-Before-Implementation Pre-Loop** | Lock a tight, deterministic failing check at a real public seam *before* writing implementation code. | `arXiv:2310.01798` (no self-correction without external feedback); `arXiv:2407.21787` (`15.9% → 56%` only with automatic tests); `tdd` & `diagnosing-bugs` practices. | Pattern 1 (Builder/Verifier split) + Pattern 3 (Best of N deterministic eval gate) | [`/red-green-verify`](../skills/red-green-verify/SKILL.md), [`prompts/red-green-preloop.md`](../prompts/red-green-preloop.md) | Visual/UI layout exploration, docs-only edits, open-ended design without executable oracle (use `/council-design`) |
| **C. "Goated Prompts" Meta-Prompt** | Distill recurring personal prompt patterns from user-supplied transcripts using the user's exact phrasing. | Shared-vocabulary / leading-word anchoring (`writing-for-agents`); preserves high-leverage user steering moves across projects. | Complements Antigravity `/learn` (repo/agent fixes) by capturing personal prompt craft | [`/goated-prompts`](../skills/goated-prompts/SKILL.md), [`prompts/goated-prompts-extractor.md`](../prompts/goated-prompts-extractor.md) | Capturing a single bugfix or repo convention (use `/learn` or `AGENTS.md`), or `<3–5` prompt samples |

---

## Evaluation Rubric & Methodology

Each workflow is evaluated against five uniform dimensions:
1. **Core Problem & Usefulness:** What concrete single-agent or multi-agent failure mode it solves.
2. **Research & Skill Grounding:** Empirical citations (`docs/source-analysis.md`) and proven engineering practices (`code-review`, `tdd`, `diagnosing-bugs`, `writing-for-agents`).
3. **Failure Modes & Anti-Patterns:** Ways the workflow itself can backfire or add waste.
4. **When to Skip:** Explicit thresholds protecting against coordination and token tax.
5. **Antigravity Integration Design:** Exact `/`, `/swarm`, `SKILL.md`, `agents/*.md`, and model-family fallback mechanics.

---

## Workflow A: Simplification / Deslop + Multi-Family Coordinated Review

### Verbatim User Prompt Anchor

> Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?

### Evaluation Against Rubric

1. **Core Problem & Usefulness:**
   High-throughput agentic coding naturally over-produces code—exemplified by YK's 80k-LOC C++ demo (`docs/source-analysis.md`: *"If a person wrote this, it would probably be a little bit smaller than 80,000 lines of code"*). Agents leave behind speculative abstractions, redundant wrapper layers, duplicated helpers, and over-mocked tests that pass CI while bloating maintenance cost. The user's deslop prompt attacks this directly by asking *what is awkward architecturally* and *where complexity can be collapsed or tree-shaken*. Pairing it with **distinct model families** prevents a single model family from excusing its own stylistic habits (`arXiv:2404.13076`).

2. **Research & Skill Grounding — Key Innovation (Three-Stage Separation, Peer Push-Back & Approved ROI Reconciliation):**
   - **Stage 1 (Parallel Orthogonal Lenses — Strict Axis Separation, No Anchoring):** Following `doi:10.1109/32.391380` (`~35%` more defects with specialized perspectives), `arXiv:2308.07201` (ChatEval multi-role debate), and `arXiv:2404.18796` (PoLL diverse model families), Stage 1 assigns separate read-only reviewers across distinct model families (`/deslop-review` runs 4 lenses—`@deslop`, `@arch`, `@edges`, `@security-tests`—while [`prompts/deslop-multi-family-review.md`](../prompts/deslop-multi-family-review.md) offers a compact 3-worker mapping `@simplifier`, `@architect`, and `@skeptic` combining Lenses 3+4):
     - *Lens 1 — Deslop & Simplification* (`@deslop` / `@simplifier`, [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md)): owns the verbatim user deslop prompt plus classic smells (`Speculative Generality`, `Middle Man`, `Duplicated Code`, `Data Clumps`, overwrought tests).
     - *Lens 2 — Architecture & Seams* (`@arch` / `@architect`): evaluates natural module structure, seam depth, coupling, and fidelity to the verbatim user ask (Pattern 6).
     - *Lenses 3 & 4 — Edge Cases, Security & Test Integrity* (`@edges` + `@security-tests`, or combined `@skeptic`): catches boundary/concurrency bugs, spec drift, security hazards, and tautological or weakened assertions.
     - Each lens inspects the diff independently without anchoring on peer posts during Stage 1, obeys **"The repo overrides"** and **"Always a judgement call"** (skipping checks already enforced by linters/CI), and caps output at `<400 words`.
   - **Stage 2 (Bounded Cross-Family Peer Push-Back — `/swarm` Mode, Max 2 Rounds):** Before reconciliation, `/swarm` reviewers cross-examine each other's `#seq` proposals directly via `@mentions` (skipped in one-shot `invoke_subagent` / `/run-workflow` fallbacks or when all lenses report `NO_FINDINGS` to avoid coordination tax). Reviewers challenge fake simplification (new layers/indirection or over-DRYing), unsafe cuts (dropped edge/error/security invariants or weakened behavioral assertions), and low-ROI churn, forcing each challenged author to **`concede`**, **`refine`**, or record **`unresolved dissent`**.
   - **Stage 3 (Coordinator Reconciliation, ROI Gate & Step 5 Approval Gate):** Raw Pattern 5 leaves the human or builder to wade through overlapping or contradictory reviewer lists and risks infinite fix-review loops. Stage 3 ([`agents/review-reconciler.md`](../agents/review-reconciler.md)) reconciles Stage 1 findings and Stage 2 push-back outcomes at the synthesis boundary: deduplicating overlap, honoring concessions/refinements, preserving **Consensus** vs **Unresolved Dissent**, scoring **Impact vs. Blast Radius/Churn**, and triaging every item into **`Worth Doing Now` / `Defer (Track)` / `Skip / Churn`**. Under `/deslop-review` **Step 5**, the workflow pauses at an **explicit user approval gate** before modifying files (unless immediate fixes were requested), applies *only* `Worth Doing Now` edits, re-runs deterministic tests, and caps total review rounds at **2**.

3. **Failure Modes & Anti-Patterns:**
   - **Destructive simplification:** Deleting necessary defensive validation, error context, or public API stability in the name of brevity.
   - **Over-DRYing (`Speculative Generality` in reverse):** Merging two coincidentally similar branches into a leaky shared abstraction.
   - **Un-triaged reviewer noise / bikeshedding:** Acting on every minor style preference across 3 model families without an ROI gate.
   - **Infinite review loops:** Re-running Pattern 5 endlessly; mitigated by capping fix-verify cycles at **max 2 rounds**.

4. **When to Skip:**
   - Trivial `<30`-line single-file fixes.
   - Formatting, import-sorting, or lint issues already enforced by automated CI tooling.
   - Exploratory throwaway spikes scheduled for deletion.

5. **Antigravity Integration Design:**
   - User-invoked slash skill [`skills/deslop-review/SKILL.md`](../skills/deslop-review/SKILL.md) (`/deslop-review`, `disable-model-invocation: true` for zero always-on context load) + [`skills/deslop-review/references/reviewer-lenses.md`](../skills/deslop-review/references/reviewer-lenses.md).
   - Custom read-only subagents [`agents/deslop-simplifier.md`](../agents/deslop-simplifier.md) and [`agents/review-reconciler.md`](../agents/review-reconciler.md).
   - Standalone copy-paste template [`prompts/deslop-multi-family-review.md`](../prompts/deslop-multi-family-review.md).
   - Cross-family execution via `/swarm` explicit model requests (`swarm{action:"models"}`) or **Single-Family Fresh-Thread Fallback** (isolated clean-context subagents per lens).

---

## Workflow B: Red-Green Verification-Before-Implementation Pre-Loop

### Evaluation Against Rubric

1. **Core Problem & Usefulness:**
   LLMs cannot reliably self-correct reasoning or code without external feedback (`arXiv:2310.01798`), and parallel inference scaling (Pattern 3 Best of N) only jumps from `15.9% → 56%` when an **automatic deterministic verifier** exists (`arXiv:2407.21787`). When agents write tests *after* or *alongside* implementation in the same thread, they routinely emit **tautological assertions** (computing expected values the same way the implementation does) or **implementation-coupled mocks** that lock in bugs. Establishing a verified **Red** loop *before* implementation fixes both problems at once.

2. **Research & Skill Grounding — Two-Phase Architecture:**
   Bridges `diagnosing-bugs` (Phase 1 tight red-capable loop), `tdd` (pre-agreed public seams, vertical tracer-bullet slices, system-boundary-only mocking), **Pattern 1** (Builder/Verifier split), and **Pattern 3** (Best of N):
   - **Phase A (Red Pre-Loop & Seam Lock — NO Implementation Edits Allowed):**
     1. **Agree on public seams first:** Identify `1–3` public boundaries (CLI, HTTP route, exported API) and observable behaviors. Mock *only* at system boundaries (external APIs, clock/RNG, test DBs), never internal collaborators. If no clean seam exists, **report the missing seam as an architectural finding** rather than faking a brittle test.
     2. **Build one tight Red-capable check:** Follow vertical *tracer-bullet* slicing (`1–3` high-signal cases, *never* bulk horizontal test suites written against imagined internals). Derive expected outputs from independent sources of truth (spec, worked examples, known-good literals). Ensure the check satisfies four properties: **Red-capable**, **Deterministic** (pinned time/seeded RNG/isolated FS), **Fast** (seconds, not minutes), and **Agent-runnable**.
     3. **Capture verbatim Red output:** Run the check and record the exact command and failing output confirming it fails for the intended reason.
     4. **Optional / High-Stakes Seam Lock (Pattern 1):** Dispatch fresh read-only [`agents/independent-verifier.md`](../agents/independent-verifier.md) to confirm non-tautology and real-HEAD failure *before* Phase B starts.
   - **Phase B (Green Implementation Loop):**
     - Implement minimally in vertical slices (Single Thread, Builder+Verifier, or [`/best-of-n`](../skills/best-of-n/SKILL.md) worktrees using the Phase A command as the eval oracle).
     - **Hard negative constraint:** Never delete, skip, or weaken Phase A assertions to force Green.
     - Run full Phase A check + existing regression suite, dispatch fresh Verifier on the final diff, and **explicitly defer structural refactoring/cleanup to `/deslop-review`** (keeping refactoring out of the Red→Green cycle).

3. **Failure Modes & Anti-Patterns:**
   - **Horizontal slicing:** Generating 30–50 speculative unit tests upfront before any vertical slice works, creating massive churn when signatures evolve.
   - **Tautological tests:** Copying helper logic into test expectations.
   - **Slow/flaky loops:** Multi-minute integration suites or unseeded time/randomness causing agents to misdiagnose passes/fails.
   - **Premature completion:** Jumping straight to Phase B fixes before observing a verified Red run (prevented by a hard Phase A completion gate).

4. **When to Skip:**
   - Purely exploratory UI/visual layout spikes where requirements are emergent.
   - Documentation, prose, or non-executable configuration edits.
   - Open-ended architectural/design choices lacking an executable pass/fail oracle (run [`/system-design-first`](../skills/system-design-first/SKILL.md) or [`/council-design`](../skills/council-design/SKILL.md) first).
   - Trivial 1-line fixes where an existing failing test is already verified Red.

5. **Antigravity Integration Design:**
   - Model-invoked skill [`skills/red-green-verify/SKILL.md`](../skills/red-green-verify/SKILL.md) (`/red-green-verify`) + [`skills/red-green-verify/references/verification-seams.md`](../skills/red-green-verify/references/verification-seams.md).
   - Read-only [`agents/independent-verifier.md`](../agents/independent-verifier.md) for Phase A seam lock and Phase B diff audit.
   - Standalone prompt [`prompts/red-green-preloop.md`](../prompts/red-green-preloop.md), feeding cleanly into `/best-of-n` (`skills/best-of-n/SKILL.md`) and `/deslop-review`.

---

## Workflow C: "Goated Prompts" Meta-Prompt (Reusable Prompt-Pattern Extractor)

### Verbatim Meta-Prompt Anchor

> Look through all the conversations we've had and find patterns in prompts i've produced. Things like requests for simplification / complexity reduction, making changes in particular ways, explaining things in particular ways, changing ways of communicating things etc. I want to extract from our history examples prompts to save to my version of "goated prompts" (example image of someone else's). Use specific wording and terminology I used.

### Zero History Scan Invariant

**Mandatory Privacy & Packaging Boundary:** Neither package creation, validation, nor skill installation automatically scans, reads, or exports local Antigravity conversation history, internal session logs, or local chat databases. Both [`prompts/goated-prompts-extractor.md`](../prompts/goated-prompts-extractor.md) and [`/goated-prompts`](../skills/goated-prompts/SKILL.md) operate **strictly on user-supplied transcripts/files or explicit runtime user consent** when the user directly invokes the workflow. If no inputs are supplied, the workflow stops and asks the user to paste snippets or attach/name files.

### Evaluation Against Rubric

1. **Core Problem & Usefulness:**
   Developers develop signature steering phrases ("deslop", "tree shake", "collapse complexity", exact formatting rules, concise explanation styles) that consistently pull frontier models out of generic defaults. Standard repository rules (`AGENTS.md`) capture project conventions, not a user's **cross-project personal prompting craft**. Extracting those recurring moves—using the user's **verbatim wording and leading words**—creates a reusable personal library of high-leverage prompts.

2. **Grounding & Clear Contrast with Antigravity `/learn`:**
   `/goated-prompts` complements rather than duplicates Antigravity's built-in `/learn` command:

   | Dimension | Antigravity `/learn` | `/goated-prompts` (`goated-prompts-extractor.md`) |
   |---|---|---|
   | **Primary Trigger** | Agent mistake or user correction in the current turn/session | Recurring *user prompt patterns* across multiple sessions or examples |
   | **Input Scope** | Active conversation only | User-supplied exports, pasted turns, or explicitly runtime-consented paths |
   | **Unit Extracted** | Normative agent fix or workspace convention | User communication style, steering constraints, and signature ("goated") templates |
   | **Voice / Wording** | Summarized into third-person rule/skill prose | Preserves **user's exact verbatim wording and terminology** + `[slot]` templates |
   | **Output Artifact** | Updates `AGENTS.md`, `.agents/rules/*.md`, or `SKILL.md` | Personal prompt catalog (`goated-prompts-template.md` / reusable snippets) |

3. **Failure Modes & Anti-Patterns:**
   - **Voice sanitization:** Rewriting the user's distinctive phrasing into bland corporate AI prose, destroying the exact leading words that make the prompt effective.
   - **Overfitting to one-off noise:** Extracting single-use commands tied to one file/line (`"fix line 42 in foo.py"`) instead of recurring patterns (`>= 2` occurrences or clear cross-project leverage).
   - **Confusing repo rules with prompt craft:** Putting project test commands into Goated Prompts instead of `/learn` / `AGENTS.md`.
   - **Unconsented history scanning:** Accessing local chat history automatically without explicit user supply or runtime consent.

4. **When to Skip:**
   - Saving a project-specific bugfix lesson or build command (use Antigravity `/learn` or `AGENTS.md`).
   - Sessions with fewer than `~3–5` substantive user steering prompts (insufficient signal for pattern clustering).

5. **Antigravity Integration Design:**
   - User-invoked slash skill [`skills/goated-prompts/SKILL.md`](../skills/goated-prompts/SKILL.md) (`/goated-prompts`, `disable-model-invocation: true` so it incurs zero always-on context load) + [`skills/goated-prompts/resources/goated-prompts-template.md`](../skills/goated-prompts/resources/goated-prompts-template.md).
   - Standalone copy-paste template [`prompts/goated-prompts-extractor.md`](../prompts/goated-prompts-extractor.md) with an explicit pre-flight input/consent gate.

---

## End-to-End Daily Workflow Composition

When tackling substantial features or subsystems (Pattern 7 + daily workflows), the components compose into a single disciplined lifecycle:

```text
1. Frame & Design       --> /plan /grill-me (small/medium), /system-design-first (read-only codebase-first design interview & plan), OR /council-design (open-ended architecture, Pattern 4 + Pattern 6)
        |
        v
2. Lock Red Seam        --> /red-green-verify Phase A (1-3 vertical seam checks, verbatim Red output, optional independent-verifier lock)
        |
        v
3. Build to Green       --> Single Thread, Pattern 1/2 (/swarm + Pattern 6 verbatim briefs), OR /best-of-n Phase B (Pattern 3 worktrees)
        |
        v
4. Deslop & ROI Triage  --> /deslop-review (Pattern 5 multi-family lenses + Stage 2 peer push-back + review-reconciler ROI & Step 5 approval gate, max 2 rounds)
        |
        v
5. Periodic Capture     --> /learn (project/agent rules in AGENTS.md) + /goated-prompts (personal prompt craft from user-supplied transcripts)
```
