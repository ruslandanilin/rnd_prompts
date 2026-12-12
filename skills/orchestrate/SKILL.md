---
name: orchestrate
description: Choose the lightest workflow for complex engineering work or decide whether to delegate. Skip for direct edits, straightforward questions and requests that already specify a workflow.
---

# Choose the smallest useful workflow

Start in **Light**, a single thread. Identify the observable result, the smallest change and the test that could disprove it. Prefer existing conventions over speculative layers. Escalate only for a named risk, independent ownership or measurable gain.

## Budget for the whole task

| Mode | Use | Agents including coordinator | Rounds | Active time | Total tokens |
|---|---|---:|---:|---:|---:|
| Light | Routine or sequential work | 1 | 1 | 10 min | 8k |
| Standard | Consequential change and fresh verifier | 2 | 2 | 25 min | 24k |
| Deep | Costly fork, independent lanes or competing solutions | 6 | 2 | 45 min | 60k |

These are starting limits. Honor explicit limits and permissions. Count all delegated calls across phases, reserve time for verification and stop adding work at the first limit. When usage is unavailable, report it as unknown and use the other caps. Never start a new budget per skill.

## Route only the relevant step

- Material uncertainty → read-only `/system-design-first`. Set reversible defaults yourself.
- Behavioral change → `/red-green-verify`. Add a fresh read-only verifier in Standard.
- Independent modules with agreed interfaces → disjoint `/swarm` lanes, one owner per path, then one integration check. Keep overlapping changes sequential.
- Hard objective problem → `/best-of-n` with a deterministic evaluator and isolated branches via `/run-workflow`. Expensive subjective fork → `/council-design`.
- Complexity or correctness review → `/deslop-review`. For a major subsystem the experimental Super Team combines council, red-green build and review within one Deep budget. Skip unnecessary phases.
- Recurring personal prompts from supplied examples → `/goated-prompts`.

Use [the capability and model policy](references/antigravity-primitives.md) only for dispatch. If a slash skill needs user invocation, supply the scoped command. Do not simulate unavailable workers.

## Handoff and stop

Quote relevant constraints verbatim when paraphrasing could change meaning. Include the goal, owned paths, permissions, acceptance check and remaining budget. Exclude unrelated history, secrets and other workers' conclusions. Check the brief against the original task.

For routing only, return the choice, reason, next action and stop condition. For execution, report the evidence, remaining risks and any limits reached. Stop on verified completion, a material blocker or exhaustion. Never declare unverified work successful.
