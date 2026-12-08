---
name: deslop-review
description: Run a multi-family, multi-lens simplification/deslop and architecture review with ROI reconciliation before editing code.
disable-model-invocation: true
---

# Deslop & Multi-Family Coordinated Review

Pair your simplification/deslop review prompt with **Pattern 5 (Team of Reviewers)**, **Pattern 4 (Multi-Family Diversity)**, **Pattern 6 (Pass Instructions Verbatim)**, **Bounded Cross-Family Peer Push-Back** (in `/swarm` mode), and a **Coordinator Reconciliation Pass** so only high-ROI edits are applied.

## Verbatim Review Anchor (Pass to Reviewers Unmodified)

> Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?

## Step 1 — Pin Scope, Standards & Model-Family Plan

1. **Pin exact diff:** Capture the review target (`git diff <base>...HEAD`, working-tree diff, or explicit file list), the original user request (if known), any repository standards (`AGENTS.md`, style guides), and the test command. Exit early if the diff/target is empty.
2. **Inspect available model families & enforce cross-family diversity:**
   - When using `/swarm`, call `swarm{action:"models"}` (`all: true` if effort tiers are hidden) and group live models by **vendor family** (`Google`, `Anthropic`, `OpenAI`/other).
   - **Non-negotiable cross-family spread:** Assign distinct **Model-Family Roles** (`Reviewer Family A`, `Reviewer Family B`, `Reviewer Family C`) across `>= 2` distinct vendor families (and 3 when available). Never place opposing lenses (`@deslop` vs `@arch`) on the same vendor family, and keep vendor headcount balanced (`2 Google / 2 Anthropic`, or `1–2` per vendor with a 3rd vendor) so no family can outvote another by seat count.
   - **Default Mode A (`/swarm`) profile:** `@deslop` = **Claude Opus (Medium)** *(Anthropic)*, `@arch` = **Gemini 4 Neon (XHigh)** *(Google)*, `@edges` = **3rd vendor family** if available else **Claude Opus (Medium)** *(Anthropic)*, `@security-tests` = **Gemini 4 Neon (XHigh)** *(Google)*, `@reconciler` = **Gemini 4 Neon (XHigh)** *(Google)* or a **3rd vendor family** when available.
   - **Single-family fallback:** Drop to Single-Family Fresh-Thread Mode *only* when plan/quota exposes just 1 family: run fresh, isolated read-only subagent threads (`workspace: "inherit"`) with strictly orthogonal lens briefs—or cross-check manually via `../../prompts/deslop-multi-family-review.md`. **Always report the exact models/families executed; never claim multi-family diversity when only one family ran.**

## Step 2 — Dispatch 4 Orthogonal Read-Only Lenses in Parallel (No Anchoring)

Read [reviewer-lenses.md](references/reviewer-lenses.md) for the full lens briefs, push-back rules, and output contract. Every reviewer runs read-only (`workspace: "inherit"`), inspects the diff **independently before reacting to peer posts**, and receives **Pattern 6 verbatim inputs**: (1) the verbatim deslop review prompt above, (2) the original task request verbatim (if known), (3) the exact diff/file scope, and (4) its single assigned lens brief + 4-field output contract (`Claim`, `Evidence file:line`, `Severity`, `Proposed Action`).

- **Lens 1 (`@deslop` / `deslop-simplifier`, Reviewer Family A — Anthropic `Claude Opus (Medium)` default):** Simplification, deslop, tree-shaking, natural structure, overwrought logic **and overwrought tests** (direct cross-family tension against `@arch`). Uses `../../agents/deslop-simplifier.md` (mapped as `@simplifier` in the compact 3-worker prompt `../../prompts/deslop-multi-family-review.md`).
- **Lens 2 (`@arch`, Reviewer Family B — Google `Gemini 4 Neon (XHigh)` default):** Architectural awkwardness, seams, module depth, coupling, API/UX ergonomics, and spec alignment (mapped as `@architect` in the 3-worker prompt).
- **Lens 3 (`@edges`, Reviewer Family C or A — 3rd vendor family e.g. OpenAI if available, else Anthropic `Claude Opus (Medium)`):** Boundary/error/concurrency edge cases and spec-to-diff faithfulness.
- **Lens 4 (`@security-tests`, Reviewer Family B or C — Google `Gemini 4 Neon (XHigh)` default):** Test integrity (anti-tautology, anti-weakening, failure-path checks) plus security & trust boundaries (expand security depth when the diff touches auth, parsing, network, I/O, secrets, or shell execution). *(In the compact 3-worker standalone prompt `../../prompts/deslop-multi-family-review.md`, `@skeptic` combines Lenses 3 + 4 into one Reviewer Family C slot.)*

### Antigravity Dispatch Options

- **Mode A — `/swarm` (Primary for Cross-Family Pinning & Peer Push-Back):**
  ```text
  swarm{action:"models", all:true}  # resolve live vendor/effort strings first
  swarm{action:"title", title:"deslop-review: <scope>"}
  swarm{action:"add", name:"deslop", model:"<Family A: Opus Medium>", workspace:"inherit", brief:"<Lens 1 + verbatim prompts; inspect independently first without reacting to peer posts; prefix final Stage 1 post with [done]>"}
  swarm{action:"add", name:"arch", model:"<Family B: Neon XHigh>", workspace:"inherit", brief:"<Lens 2 + verbatim prompts; inspect independently first without reacting to peer posts; prefix final Stage 1 post with [done]>"}
  swarm{action:"add", name:"edges", model:"<Family C: 3rd vendor or Opus Medium>", workspace:"inherit", brief:"<Lens 3 + verbatim prompts; inspect independently first without reacting to peer posts; prefix final Stage 1 post with [done]>"}
  swarm{action:"add", name:"security-tests", model:"<Family B/C: Neon XHigh>", workspace:"inherit", brief:"<Lens 4 + verbatim prompts; inspect independently first without reacting to peer posts; prefix final Stage 1 post with [done]>"}
  ```
  Wait via `swarm_wait` until all 4 post `[done]` (ensure every brief instructs each worker to prefix its final Stage 1 post with `[done]` so `swarm_wait` does not stall); inspect board posts via `read_board` without summarizing them prematurely.
- **Mode B — Parallel `invoke_subagent` (Lightweight / Single-Family Fallback):**
  Invoke `../../agents/deslop-simplifier.md` for Lens 1 and 3 fresh read-only subagents concurrently for Lenses 2–4 (`workspace: "inherit"`, `write_file`/`edit_file` omitted). Skip Step 3 peer push-back to avoid coordination tax.
  *Standalone fallback (if `../../agents/*.md` is absent):* Paste the Lens 1 brief from [reviewer-lenses.md](references/reviewer-lenses.md) inline into a fresh read-only subagent.
- **Mode C — `/run-workflow` (Scripted Fan-Out + Structured Schema):**
  Run `await parallel([lens1, lens2, lens3, lens4], lambda l: agent(l.prompt, type_name="deslop-simplifier" if l.id == "deslop" else "self", workspace="inherit", model=..., schema=LENS_SCHEMA))` followed by `await agent(..., type_name="review-reconciler", workspace="inherit", schema=RECONCILE_SCHEMA)`. Skip Step 3 peer push-back.
  *Standalone fallback (if `../../agents/*.md` are absent):* Use `type_name="self"` with inline Lens 1 / reconciler instructions from [reviewer-lenses.md](references/reviewer-lenses.md). Note explicitly that `/run-workflow`'s `model` parameter selects **capability tiers** (`inherit`, `flash_lite`, `flash`, `pro`), **not** cross-vendor model families.

## Step 3 — Cross-Family Peer Push-Back (Mode A `/swarm`, Max 2 Rounds)

Once all 4 Stage 1 reports are posted in Mode A (`/swarm`), kick off a bounded read-only push-back pass on the board (see [reviewer-lenses.md](references/reviewer-lenses.md) for the challenge matrix). *(Skip this step if all lenses returned `NO_FINDINGS` or when running Mode B / Mode C one-shot fallbacks.)*

1. Post one coordinator prompt naming the Stage 1 `#seq` posts and instructing workers to `@mention` each other directly—no polite rubber-stamping—specifically challenging:
   - **Fake simplification** (shifting complexity around, over-DRYing unrelated paths, or adding new layers/indirection).
   - **Unsafe cuts** (dropping edge-case handling, error context, security invariants, public contracts, or real behavioral test assertions).
   - **Low-ROI churn** (cosmetic preferences or blast radius exceeding clarity gain).
2. Cross-lens tension: `@deslop` challenges `@arch` on new layers/indirection; `@arch` challenges `@deslop` on awkward coupling or broken seams; `@edges` and `@security-tests` stress-test both against regressions, spec drift, security boundaries, and weakened tests.
3. Every challenged worker replies once to **`concede`** (withdraw), **`refine`** (adjust to preserve invariants), or mark **`unresolved dissent`** (explicit trade-off). Hard cap: **2 rounds max**, ending with `[pushback-done]`.

## Step 4 — Coordinator Reconciliation Pass (Mandatory Before Edits)

Feed all 4 **unmodified** lens reports, any Step 3 push-back resolutions (`#seq` pointers in `/swarm` mode), repo standards, and the Worth-Doing ROI rubric from [reviewer-lenses.md](references/reviewer-lenses.md) into `../../agents/review-reconciler.md` (or a fresh `@reconciler` swarm worker pinned to **Gemini 4 Neon (XHigh)** or a **3rd vendor family** when available as a neutral tie-breaker, reading the `#seq` posts directly).

- *Standalone fallback (if `../../agents/review-reconciler.md` is absent):* Spawn a fresh read-only subagent with the inline ROI Triage Rubric and conflict rules from [reviewer-lenses.md](references/reviewer-lenses.md) (preferred over inline reconciliation in the Builder thread to avoid anchoring bias; run inline only if subagent dispatch is unavailable).
- **Completion gate:** Zero source or test files may be edited until reconciliation outputs `Summary & Model Families Run`, `Worth Doing Now`, `Resolved Conflicts & Dissenting Views`, `Defer`, and `Skip / Churn` (including items dropped in push-back and why).

## Step 5 — Approval Gate, Apply High-ROI Edits & Bounded Re-Verification

1. Present the reconciled plan and **wait for user approval** before editing (or apply only `Worth Doing Now` items directly if the user explicitly requested immediate fixes). Keep `Defer` and `Skip / Churn` untouched.
2. Coordinate approved edits cleanly (single pass when edits overlap; disjoint lanes only when files are cleanly separable) and re-run the test suite / `/red-green-verify` check.
3. Run at most **1** fresh verification round (fresh read-only verifier or `/swarm` check) to confirm fixes are clean without regressions. **Hard cap: 2 review rounds total** to prevent infinite bikeshedding churn.

## Cross-References

- Local reference: [reviewer-lenses.md](references/reviewer-lenses.md)
- Agents: `../../agents/deslop-simplifier.md`, `../../agents/review-reconciler.md`
- Optional package peers: `../../prompts/deslop-multi-family-review.md`, `../../docs/workflow-evaluations.md`, `/red-green-verify`, `/council-design`
