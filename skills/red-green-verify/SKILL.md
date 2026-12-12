---
name: red-green-verify
description: Reproduce a behavioral bug or missing feature through a deterministic public check before implementing a fix. Skip for prose, pure refactoring and exploratory design.
---

# Verify a behavior change

Use Light for routine changes (one agent, one pass, 10 active minutes, 8k tokens). For consequential changes use Standard (builder and fresh verifier, at most two passes, 25 active minutes, 24k total tokens). Stay within the remaining task budget.

## Phase A — Red

Do not edit production code yet. Pick one observable public seam and a minimal input. Derive the expected result from the specification, a worked example or an independent reference. Reuse an existing failure if it already proves the symptom. See [verification tactics](references/verification-seams.md) for difficult cases.

Run the check. Record the command, exit code and actual failure. A setup error, tautological assertion, unexpected pass or flaky result blocks implementation under this workflow. Correct the check or report the gap. Lock the assertions, fixtures and command with a snapshot including new files. For `/best-of-n` make the check available on the common baseline before branching.

## Phase B — Green

Identify the smallest change that satisfies the behavior. Reuse current conventions. Avoid wrappers and extension points with no present use. Implement one slice, run the locked check and regression suite, then remove redundant complexity within scope and rerun affected checks. Never skip, delete or weaken assertions to pass.

Try the strongest plausible counterexample. In Standard give a fresh read-only `independent-verifier` the scoped requirements, diff, locked snapshot and commands. Ask it to reproduce the counterexample, check whether tests detect it and separate confirmed defects from hypotheses. If unavailable, label the result a self-check.

Report before/after evidence, test integrity and residual risks. Stop on verified green, a blocker or the first limit. Allow one targeted correction and rerun within Standard. Report remaining failures without another review loop.

## Cross-References

Optional verifier brief in the full kit is `agents/independent-verifier.md`. Use the inline instructions above when installed alone.
