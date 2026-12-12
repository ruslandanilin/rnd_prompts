---
name: system-design-first
description: Produce a read-only design and verification plan when material architecture, data or contract decisions are open.
disable-model-invocation: true
---

# Design before implementation

Use for unresolved decisions that would change the solution. Skip for settled, reversible edits. This is a read-only alternative to a long `/plan /grill-me` interview. Use Light by default (one agent, 10 minutes of active work, 8k tokens, one question round).

1. **Inspect the existing codebase first.** Read applicable guidance, interfaces, data models, callers and tests. Cite the evidence for relevant constraints. Resolve repository facts yourself.
2. **Separate decisions from defaults.** Ask only when the answer materially affects correctness, public contracts, architecture, cost or reversibility. Group independent questions in one round. Give a recommended answer and explain what changes with the choice. If nothing material is open, skip the interview.
3. **State reversible assumptions.** Choose a conventional default for each and name a concrete signal to revisit it. If a critical question remains unanswered, mark the affected step blocked and present the rest as provisional. Never invent agreement.
4. **Deliver a concise design.** Cover the relevant architecture boundaries, data flow, trade-offs, failure modes and non-goals. Give a step-by-step implementation plan with affected files, dependencies and observable verification criteria. Recommend `/council-design` only for a costly unresolved fork.

Stop at a decision-ready plan or the first budget limit. No file edits. Implementation requires separate authorization.
