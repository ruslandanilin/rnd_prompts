---
name: deslop-review
description: Review a diff for concrete defects, awkward structure and unnecessary logic or tests. Prioritize changes by evidence, benefit and risk.
disable-model-invocation: true
---

# Simplify without losing behavior

> Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?

Pin the requested diff, requirements, callers, repository guidance and checks. Skip an empty target or lint-only changes covered by automation. Keep the review read-only.

## Choose effort within the remaining budget

- **Light** by default. One agent, one pass, 10 active minutes, 8k tokens. Inspect relevant [review lenses](references/reviewer-lenses.md) yourself.
- **Standard** for consequential changes. Builder plus one fresh read-only reviewer, 25 minutes, 24k total tokens.
- **Deep** for distinct material risks. Assign two to four independent read-only lenses, at most six agents including coordinator, 45 minutes, 60k total tokens. Use `deslop-simplifier` if available. Multi-family review is optional. Choose the model family by capability. Single-family fallback uses fresh contexts. If delegation is unavailable, disclose a self-review.

## Reconcile before editing

1. Check correctness, architecture, edge cases, security and test integrity as relevant. Require a verified `file:line`, impact, minimal proposed action and a check for each finding. Keep speculation separate. `NO_FINDINGS` is valid.
2. Collect independent findings before discussion. In Deep, challenge only material conflicts once, preserving dissent. Reconcile directly or use `review-reconciler` within budget. Deduplicate by root cause. Put high-benefit, justified changes in **Worth Doing Now**, larger follow-ups in **Defer** and preference or low-value churn in **Skip**. Public contracts and coverage take precedence over brevity.
3. Report the plan and stop unless fixes were authorized. Apply only authorized Worth Doing Now items. Run affected checks and regressions. Stop after one verification pass (two review rounds total at most), on a blocker or at the first budget limit. Report unresolved risks. Never wait for unanimous approval.
