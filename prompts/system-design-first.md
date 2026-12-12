# System design first

## When to Use

Use for a design choice that affects implementation or long-term cost.
Skip for a localized change with an established contract.

## Inputs

- `[SYSTEM]` is the feature or decision.
- `[CONSTRAINTS]` contains known requirements and exclusions.

## Antigravity Invocation

Use `/system-design-first`, `/plan /grill-me` or the standalone prompt.

## Model-Family Roles

One read-only analyst can inspect the repository and recommend a plan.
Reserve a blind council for an expensive unresolved choice.

## Prompt Template

```prompt
Design [SYSTEM] within [CONSTRAINTS]. Stay read-only.
Use one agent, one question round, 10 active minutes and 8k tokens.

Inspect the existing codebase first. Trace callers, tests, interfaces,
data models and local conventions. Resolve repository facts yourself.
Ask only about choices that materially affect correctness, public contracts,
architecture, cost or reversibility. For each, give a recommended answer
and explain its impact. Skip the interview if the evidence is sufficient.

Choose sensible reversible defaults. State them and explain what would
invalidate them. Mark unresolved critical decisions as blockers.

Describe the architecture boundaries, data flow, trade-offs, failure modes
and non-goals that matter here. Produce a step-by-step implementation plan
with the smallest useful slices, target files and verification criteria.
Stop after the plan or at the first limit. Make no edits.
```

## Expected Output

A concise design backed by repository evidence, explicit assumptions,
remaining decisions and runnable checks for each step.
