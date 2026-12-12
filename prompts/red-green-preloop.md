# Red-Green verification

## When to Use

Use for a bug or feature with observable behavior.
Skip for exploratory design, prose or purely structural changes.

## Inputs

- `[TASK]` is the requested behavior.
- `[CHECK]` is a known reproduction or the public boundary to test.

## Antigravity Invocation

Use `/red-green-verify` or paste the block below.

## Model-Family Roles

One builder by default. Add an independent verifier for consequential changes.

## Prompt Template

```prompt
Deliver [TASK] using [CHECK]. Default to one agent, one pass, 10 active
minutes and 8k tokens. For consequential work allow a fresh verifier
within two agents, two passes, 25 minutes and 24k total tokens.

## Phase A — Red
Do not edit production code until one deterministic public seam check
fails for the intended reason. Derive its expected result independently.
Reuse an existing failing check when suitable. Record the command, exit
code and symptom. Stop on setup errors, an unexplained pass or a flaky
reproduction. Lock the test and fixture contents, including new files.
For Best-of-N make them available at the common baseline.

## Phase B — Green
Choose the smallest change using existing conventions. Avoid speculative
layers. Run the locked check and regressions. Never weaken assertions.
Try a plausible counterexample. For consequential work ask a fresh
read-only verifier to run the commands and check whether tests catch it.
Report any fallback to self-checking. Remove redundant complexity within
scope and recheck any edits. Stop on verified success, a blocker or the
first budget limit. Allow at most one targeted correction and rerun.
```

## Expected Output

Before and after evidence, protected test integrity, the counterexample,
regression results and any unresolved risks.
