---
name: council-design
description: Run a blind multi-family Council of Models to propose, score, and synthesize open-ended architecture or design options.
disable-model-invocation: true
---

# Blind Council of Models

Use Pattern 4 for high-leverage, open-ended decisions without a **deterministic** automated check: system architecture, module/API boundaries, data schemas, or UX/visual design (`arXiv:2406.04692`, `arXiv:2404.18796`). When an automated test or benchmark suite can pick the winner, use `/best-of-n` instead.

## Step 1 — Capture *Verbatim* Brief (Pattern 6)

1. Lock the user's exact request, constraints, and non-goals into a **verbatim** block before briefing any proposer:
   ```text
   > User ask verbatim: "<exact user prompt and constraints>"
   ```
2. List **read-only** context pointers (existing files, interfaces, target constraints) without paraphrasing user intent.
3. If success criteria, boundaries, or scope are still unclear, pause and recommend `/system-design-first` (or `/plan /grill-me`) before convening the council.

**Completion criterion:** The **verbatim** user ask block and **read-only** context pointers are fixed before any proposer starts.

## Step 2 — Dispatch Independent Proposals (Model-Family Roles)

Define 2–3 independent **Proposal Family** roles (`Proposal Family A`, `Proposal Family B`, `Proposal Family C` across distinct families such as Gemini, Claude, OpenAI):

- **Multi-family in `/swarm` (user-requested cross-model):** Inspect `swarm{action:"models"}` and pin distinct models via `add{model:"...", workspace:"inherit"}`.
- **Multi-family via tabs / CLI:** Run parallel App tabs or `agy --model "..."` sessions with the identical **verbatim** brief.
- **Single-family plan fallback (e.g., Free/Plus):** Spawn 3 fresh **isolated** threads (`invoke_subagent` or `/swarm` workers on `workspace:"inherit"`) with orthogonal architectural priors (*Minimalist / Standard-Lib*, *Modular / Interface-First*, *Failure-Mode / Edge-Case-First*) and varied thinking effort where available.

Instruct every proposer to stay **read-only** and work **isolated** (zero visibility into peer drafts), returning:
1. **Proposed Design** (concrete structure, data/API boundaries, files affected)
2. **Key Trade-offs** (what this optimizes vs sacrifices)
3. **Failure Modes & Complexity** (edge cases, LOC/abstraction cost)

**Completion criterion:** At least 2 (ideally 3) complete, **isolated** proposals are collected with zero cross-contamination.

## Step 3 — *Blind* Anonymized Judging

Unblinded models recognize and favor their own output (`arXiv:2404.13076`). Keep judging strictly **blind**:

1. Strip all model names, vendor tags, timestamps, and self-identifying headers from every proposal.
2. Randomly permute presentation order and label strictly **`Proposal A`**, **`Proposal B`**, **`Proposal C`**. Store the identity mapping (`A → Proposal Family ...`) privately in coordinator notes until Step 4.
3. Dispatch 2–3 fresh **read-only** **Judge Family** threads (separate from proposers; spanning distinct families when available). Pass only the **verbatim** user ask and anonymized `Proposal A / B / C`.
4. Require each judge to score every proposal (`1–5`) on four rubric axes and return a forced rank (`1st`, `2nd`, `3rd`) with concrete flaws:
   - **Fit:** satisfies every constraint in the **verbatim** ask
   - **Simplicity:** natural structure without speculative abstraction
   - **Resilience:** handles edge cases and failure paths cleanly
   - **Reversibility:** low implementation and migration cost

**Completion criterion:** Every judge ballot scores and ranks only `Proposal A / B / C` with zero model identifiers exposed.

## Step 4 — Synthesize Without Over-Engineered Compromise

1. Record all **blind** judge ballots first, select the highest-ranked proposal as the **single coherent backbone**, and lock candidate runner-up grafts tied to specific judge-recorded flaws **before** Identity Reveal so post-reveal family bias cannot sneak in extra complexity.
2. Reveal the `Proposal A / B / C` identity mapping only after ballots and flaw-targeted graft candidates are recorded.
3. Accept a runner-up graft **only** when it explicitly cites a specific judge-recorded flaw from Step 3 and resolves it without adding speculative layers or Frankenstein "average-of-three" complexity; reject ungrounded grafts.
4. **Optional Round 2 (hard cap: 2 rounds total):** Only if judges split evenly or expose a fatal flaw across all drafts, feed anonymized critiques + anonymized drafts back to fresh proposers for one refinement pass, then **re-permute and re-label** (`Proposal A / B / C`) before Round 2 **blind** judging so judges cannot anchor on Round 1 labels.

**Completion criterion:** Report (1) **Blind** Judge Scorecard (`Proposal A/B/C` scores, ranks, flaws), (2) Identity Reveal, (3) Final Synthesized Design (chosen backbone + accepted grafts citing exact judge-recorded flaws vs rejected grafts with rationale), and (4) next execution step (`/red-green-verify` or `/plan`).
