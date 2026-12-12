# Short prompts

Use one block with the task and its constraints. Use Light by default (one agent, one pass, 10 active minutes, 8k total tokens). For a builder and verifier use Standard (two agents, two passes, 25 minutes, 24k total tokens). Lanes, Best of N and council use Deep (up to six agents including coordinator, two passes, 45 minutes, 60k total tokens). Reserve time for checks. Respect tighter limits, report missing evidence and stop when the task or budget ends. See [effort and dispatch](../docs/pattern-selection-guide.md).

## Design

```text
Design this before editing. Inspect the existing codebase first.
Ask only questions whose answers materially change correctness, public
contracts, architecture, cost or reversibility. Recommend an answer.
Choose and state reversible defaults. Give the smallest plan, failure
modes and verification criteria. Stop after one question round and a
read-only plan. Mark unresolved critical decisions as blockers.
```

## Red-Green

```text
Reproduce the requested behavior at a public boundary with an independent
expected value. Show the command failing for the right reason before
editing production code. Lock the check. Make the smallest change, reuse
existing conventions and avoid speculative abstractions. Try a credible
counterexample. Rerun the check and regressions without weakening tests.
Report evidence and stop on verified green, a blocker or the budget limit.
```

## Separate builder and verifier

```text
Use one fresh read-only verifier on this diff. Pass relevant constraints,
scope and locked checks. Try to disprove the fix with a counterexample.
Run the checks directly and assess whether the tests would catch it.
Separate confirmed failures from hypotheses. Report PASS, FAIL or BLOCKED
with evidence. Stop after one pass. Disclose if only a self-check is possible.
```

## Independent lanes

```text
Agree on interfaces and assign one owner per disjoint path. Keep overlapping
edits sequential. Share only relevant constraints. Integrate once and run
the combined check. Report owners, evidence and unresolved conflicts. Stop
after integration or at the budget limit.
```

## Best of N

```text
Compare three independent patches from isolated branches against one pinned
commit. Freeze the protected checks, metric and direction first. Independently
replay each patch in a fresh safe checkout and rerun the same command.
Reject invalid, empty, protected-file or failing changes and require strict
improvement for optimization. Ignore worker scores. Report the verified
ranking or no winner. Apply only the verified patch when authorized, recheck
once and stop. No automatic retries.
```

## Council

```text
For this costly decision collect two isolated read-only proposals. Remove
identifiers, shuffle and have two fresh judges score fit, simplicity,
resilience and reversibility. Exclude constraint violations. Record votes
before revealing authors. Choose one coherent design or report a tie.
Stop after one round. Label any single-agent fallback honestly.
```

## Review and simplify

```text
Review this diff for correctness, unnecessary complexity, architectural
fit, edge cases and test integrity. Cite a location, impact and minimal
action per finding. No findings is valid. Reconcile by evidence and risk
into Worth Doing Now, Defer or Skip. Preserve dissent and coverage.
Stay read-only unless fixes were authorized. Apply only justified,
authorized changes, verify once and stop. Two review rounds maximum.
```
