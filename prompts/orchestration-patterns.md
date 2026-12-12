# Orchestration patterns

Use the smallest applicable pattern. See the [selection guide](../docs/pattern-selection-guide.md) and [model policy](../skills/orchestrate/references/antigravity-primitives.md). All caps are ceilings within the remaining task budget. Stop at the first limit. Model family diversity is optional. A single-family fallback uses independent contexts. With no separate contexts, disclose the limitation.

Quote the exact user constraints that matter to each worker. Leave private or irrelevant history out. Copy one block and supply the inputs.

## Pattern 0 — Single Thread

### When to Use
Simple or sequential changes.

### Inputs
[TASK] and [CHECK]

### Antigravity Invocation
Current thread

### Model-Family Roles
One builder

### Prompt Template
```prompt
Implement [TASK] in one pass, 10 active minutes and 8k tokens.
Identify the smallest solution that fits the existing structure.
Reproduce any behavioral bug first.
Run [CHECK], simplify within scope and recheck.
Stop on success, a blocker or the first limit.
```

### Expected Output
A minimal change and observed evidence.

## Pattern 1 — Builder and Verifier

### When to Use
A change with meaningful consequences.

### Inputs
[TASK], [SCOPE] and [CHECK]

### Antigravity Invocation
/red-green-verify or invoke_subagent

### Model-Family Roles
Builder and independent reader

### Prompt Template
```prompt
Implement [TASK] within [SCOPE].
Lock [CHECK] before implementation.
Give one fresh read-only verifier the scope, constraints and snapshot.
Have it run the command, try to falsify the fix and assess test integrity.
Separate confirmed failures from hypotheses.
Stop after one targeted correction and rerun at most, within two agents, 25 minutes and 24k tokens.
Label a self-check honestly.
```

### Expected Output
PASS, FAIL or BLOCKED with commands and evidence.

## Pattern 2 — Independent Lanes

### When to Use
Agreed interfaces and disjoint paths.

### Inputs
[LANES], [CONTRACT] and [CHECK]

### Antigravity Invocation
/swarm when available

### Model-Family Roles
One owner per path and one integrator

### Prompt Template
```prompt
Agree on [CONTRACT] before splitting [LANES].
Assign one writer per disjoint path.
Keep overlapping edits sequential.
Send only relevant constraints.
Integrate once and run [CHECK] across all modules.
Stop on a contract conflict or failed integration and report it.
Limit to six agents total, two passes, 45 minutes and 60k total tokens.
```

### Expected Output
Ownership, integration result and unresolved conflicts.

## Pattern 3 — Best of N

### When to Use
A hard fix or measurable optimization with strong automatic checks.

### Inputs
[TASK], [BASE], [LOCKS] and [CHECK]

### Antigravity Invocation
/best-of-n or /run-workflow plus independent replay

### Model-Family Roles
Three isolated authors and one evaluator

### Prompt Template
```prompt
For [TASK], pin [BASE], protect [LOCKS] and record the baseline for [CHECK].
Generate three patches in separate branches.
Independently replay each on a fresh safe checkout of the same commit.
Verify actual changed paths and run [CHECK] yourself.
Reject invalid, empty, protected-file and failing changes.
Ignore worker scores.
Require finite strict improvement for optimization.
Rank by verified metric, smaller canonical diff, then submission order.
Stop if none qualify.
If authorized, apply only the verified patch and recheck once.
Cap at two rounds, four agents, 45 minutes and 60k total tokens.
```

### Expected Output
Baseline, independent leaderboard, exclusions and landing status.

## Pattern 4 — Council of Models

### When to Use
A costly open-ended decision with no deterministic winner.

### Inputs
[DECISION] and [CONSTRAINTS]

### Antigravity Invocation
/council-design

### Model-Family Roles
Two isolated proposers and two fresh judges

### Prompt Template
```prompt
Compare two read-only designs for [DECISION] under [CONSTRAINTS].
Isolate proposers.
Strip identifying details, shuffle and label the drafts.
Have two fresh judges independently score fit, simplicity, resilience and reversibility.
Disqualify unmet requirements.
Lock the ballots before revealing identities.
Synthesize one design or report an unresolved tie.
Stop after one round within five agents, 45 minutes and 60k total tokens.
Disclose any single-agent fallback.
```

### Expected Output
A blind scorecard, trade-offs and a validation step.

## Pattern 5 — Team of Reviewers

### When to Use
Several independent risks in a substantial diff.

### Inputs
[DIFF] and [CONSTRAINTS]

### Antigravity Invocation
/deslop-review

### Model-Family Roles
Independent reviewers for relevant risks only

### Prompt Template
```prompt
Review [DIFF] against [CONSTRAINTS] read-only.
Pick relevant lenses for simplicity, architecture, correctness and test integrity.
Collect independent location-backed findings.
No findings is valid.
Reconcile by evidence and impact into Worth Doing Now, Defer or Skip.
Preserve dissent.
Stop before edits unless fixes were authorized.
Apply only authorized high-value changes and verify once.
Stop after two review rounds maximum within six agents, 45 minutes and 60k total tokens.
```

### Expected Output
An actionable plan and evidence for any fixes.

## Pattern 6 — Selective Verbatim Handoff

### When to Use
A delegated task whose constraints could be lost in paraphrasing.

### Inputs
[GOAL], [CONSTRAINTS], [SCOPE] and [CHECK]

### Antigravity Invocation
Include in an authorized worker brief

### Model-Family Roles
Any model family with the required access

### Prompt Template
```prompt
Your goal is [GOAL].
Preserve these relevant constraints verbatim — [CONSTRAINTS].
Stay within [SCOPE] and the assigned budget.
Return evidence from [CHECK] or the specific blocker.
Stop after this pass.
Do not redelegate or disclose unrelated context.
```

### Expected Output
Scoped evidence that can be checked against the original task.

## Pattern 7 — Super Team (experimental)

### When to Use
A major subsystem with genuinely independent risks.

### Inputs
[MILESTONE], [CONSTRAINTS] and [CHECK]

### Antigravity Invocation
A phased workflow or /teamwork where supported

### Model-Family Roles
Coordinator with a shared Deep budget

### Prompt Template
```prompt
Plan one [MILESTONE] under [CONSTRAINTS].
Use a council only for a costly fork.
Verify the chosen design before the red-green build.
Run [CHECK], review the integrated result and preserve unresolved risks.
Skip unnecessary phases.
Use at most six agents including coordinator, two rounds, 45 minutes and 60k tokens across all phases.
Stop on a failed gate, exhausted budget or verified milestone.
Do not start another milestone.
```

### Expected Output
Decision, checks, review findings and remaining work.
