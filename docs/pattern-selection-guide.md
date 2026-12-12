# Single-agent vs multi-agent work

Begin with the smallest approach that can produce convincing evidence. The budget numbers below are configurable starting points for pilots. They have not been optimized empirically.

## Decide in order

1. For simple edits, small bug fixes, sequential work or overlapping ownership, stay single-threaded.
2. If a consequential decision is open, use `/system-design-first` or `/plan /grill-me`. Resolve facts from the repository before asking questions.
3. If behavior changes, reproduce it with `/red-green-verify`. Keep the check independent of implementation details.
4. For medium or high consequences add a builder and a fresh verifier. A counterexample is more useful than reassurance.
5. For independent modules with agreed interfaces, consider parallel lanes. Assign disjoint files and one integration owner.
6. If several approaches are plausible and a deterministic check distinguishes them, consider Best of N.
7. For an expensive open-ended fork, consider a blind council. Skip it for ordinary reversible decisions.
8. For a large diff, use a team of reviewers only if it presents several independent risks. Otherwise one focused review is enough.

## Whole-task budget

| Mode | Agent calls including lead | Rounds | Active time | Total tokens |
|---|---:|---:|---:|---:|
| Light | 1 | 1 | 10 min | 8k |
| Standard | 2 | 2 | 25 min | 24k |
| Deep | 6 | 2 | 45 min | 60k |

A round means a work or review pass. Running checks on that pass is included.
One fresh verifier can recheck a targeted correction within Standard.
Deep includes the coordinator and all proposals, reviewers and judges.
Never reset the allowance when moving between skills.
Use a smaller remaining allowance when a phase inherits one.
Reserve enough time to verify the change. Human wait time is excluded.
Use actual usage when available. Mark unknown usage explicitly.
Stop on verified completion, a material blocker or the first exhausted limit.
Report the outstanding question or failed check without expanding the team.

## What can go wrong?

| Pattern | Benefit to test | Risk and response |
|---|---|---|
| Single thread | Fast feedback | Anchoring on a proposed fix. Try to disprove it. |
| Builder and verifier | Independent check | Confirmation bias. Send the requirements and diff, omit the builder's verdict. |
| Lanes | Independent progress | Merge conflicts or incompatible contracts. Agree on interfaces and test integration. |
| Best of N | Multiple candidate solutions | Weak tests reward shortcuts. Freeze checks and score the replayed patches independently. |
| Council | Alternative designs | Homogeneous thinking. Isolate proposals, blind judges and keep credible dissent. |
| Reviewers | Complementary checks | Noise and churn. Reconcile by evidence and stop after one verification. |

Without a deterministic oracle, an automated leaderboard can be misleading. Prefer a human decision with explicit trade-offs.

## Pattern 6 — Scoped handoffs

Quote the constraints verbatim where paraphrasing could lose an important condition. Include the objective, relevant acceptance criteria, permitted files and remaining budget. Remove secrets and unrelated material. Review the brief against the actual request.

## Pattern 7 — Super Team (experimental)

A council, red-green build and review can share one Deep budget. A full council may consume most of it. Drop optional phases if they would crowd out verification. Use for a milestone with clear gates and a reason for each role.

## Dispatch

Use the [router SKILL.md](../skills/orchestrate/SKILL.md) and the [central model-family policy](../skills/orchestrate/references/antigravity-primitives.md).
Check availability, plan limits and permissions at runtime.
Fresh context is the single-family fallback. Cross-family diversity is optional.
When fresh contexts are unavailable, disclose a self-check.

| Primitive | Role |
|---|---|
| `invoke_subagent` | Focused reader with a fresh thread |
| `/swarm` | Independent lanes or reviewers |
| `/run-workflow` | Structured generation in separate branches |
| `/boost` | Optional tightly coupled investigation |
| `/teamwork` | Optional milestone coordination |

User-invoked skills require explicit invocation. Do not manufacture approval or claim an unavailable tool ran.
For the comparison protocol see [workflow evaluations](workflow-evaluations.md).
