# Simplified Prompts Extract (X Article)

Source: Google Cloud — *"5 agent orchestration patterns backed by research"* ([X post](https://x.com/googlecloud/status/2123428849262248255))

> **Default `/swarm` Model Policy:** Call `swarm{action:"models", all:true}` first. Default routine lanes to **Gemini 4 Neon (High)**, use **Gemini 4 Neon (XHigh)** for architecture/design/security/reconciliation, and pin **Claude Opus (Medium)** (plus a **3rd vendor family** like OpenAI when available) for auxiliary cross-family review/verification. For Council, Review, and Deslop, opposing seats **must** use distinct vendor families.

## 0. System Design First (Bonus)

```text
/plan /grill-me Design [SYSTEM / FEATURE] before writing any code. Inspect the existing codebase first, then interview me on architecture boundaries, data flow, key trade-offs, failure modes, and non-goals until no assumptions remain. Once we align, produce a concise system design and step-by-step plan with verification criteria.
```

## 1. Separate the Builder and the Verifier

*(Optional: prepend `/swarm ` if you want the verifier on a different model.)*

```text
Start one fresh subagent as a read-only verifier. Have it check whether this diff does what I asked for.
```

## 2. Split Work into Lanes

```text
/swarm Start three subagents in parallel: one for the frontend in web/, one for the backend in api/, and one for docs in docs/. Each one edits only files in its own folder. When all three finish, check that the parts work together.
```

## 3. Best of N

```text
/swarm Run five subagents in parallel on Gemini 4 Hydrogen, each trying to optimize this in its own worktree. Score each attempt on the evals, pick the best one, and tell me the result.
```

## 4. Council of Models

```text
/swarm Ask Gemini 4 Carbon, Gemini 4 Neon, and Claude Opus 5.5 each for one independent design. Have three fresh agents on Gemini 4 Carbon, Gemini 4 Neon, and Claude Opus 5.5 score the designs with model names hidden. Merge the best ideas into the winner.
```

## 5. Team of Reviewers

```text
/swarm Start four read-only reviewers in parallel for UX, code simplicity, edge cases, and security. Fix what they report, then repeat with fresh reviewers until all four approve.
```

## Bonus: Simplify & Collapse Complexity

```text
/swarm Check `swarm{action:"models", all:true}` and spin up 3 read-only agents strictly across distinct vendor families (`@architect` on Gemini 4 Neon XHigh, `@simplifier` on Claude Opus Medium, `@skeptic` on a 3rd vendor family if available—else Claude Opus Medium for general diffs or Neon XHigh for security-heavy diffs; fall back to fresh single-family threads only if 1 family exists) to explore if there is a way to simplify these changes, deslop them, or structure them in a more natural way, as well as reduce overwrought logic or tests. Ask what is awkward architecturally and where we can tree shake or collapse complexity.

Phase 1: Have all 3 inspect the diff independently and post concise, `file:line`-backed proposals without anchoring on each other.
Phase 2 (max 2 rounds): Have them `@mention` each other to push back hard—`@simplifier` challenges new indirection/abstractions, `@architect` challenges awkward coupling, and `@skeptic` challenges unsafe cuts, weakened tests, over-DRYing, and low-ROI churn. Every challenged point must end in concede, refine, or explicit dissent.
Phase 3: Coordinate (via Gemini 4 Neon XHigh or 3rd vendor `@reconciler`) and report back (no edits yet) with: (1) Agreed high-ROI changes, (2) Ideas killed in push-back and why, and (3) Unresolved cross-family trade-offs for me to decide.
```
