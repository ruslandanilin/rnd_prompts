# Review for correctness and simplification

## When to Use

Review a meaningful change. Skip empty or lint-only diffs.

## Inputs

- `[SCOPE]` names the exact diff, paths or commits.
- `[REQUIREMENTS]` gives the intended behavior and protected contracts.

## Antigravity Invocation

Use `/deslop-review` or paste the block below. Reserve `/swarm` for independent risks.

## Model-Family Roles

Multi-family review is optional. A single-family fallback uses fresh contexts.
Without delegation disclose the self-review and avoid claims of consensus.

## Prompt Template

```prompt
Review [SCOPE] against [REQUIREMENTS]. Begin read-only.
Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?

Default to one agent, one pass, 10 active minutes and 8k tokens.
For consequential changes use one fresh reviewer within two agents,
25 minutes and 24k total tokens. For several material risks, use two to
four independent read-only reviewers within six agents including the
coordinator, 45 minutes and 60k total tokens. Honor tighter limits.

Inspect callers, correctness, edge cases, security and tests. Verify
claims at file:line. Give impact, smallest action and a check per item.
No findings is valid. Collect independent findings before discussion.
Challenge disputed high-impact items once. Reconcile duplicates and
preserve dissent. Sort by benefit and regression risk into Worth Doing
Now, Defer and Skip. Preserve contracts and behavioral assertions.

Stop after the report unless fixes were authorized. Implement only
approved Worth Doing Now changes. Run checks and regressions once.
Stop after verification or at the first limit. Two review rounds maximum.
```

## Expected Output

An evidence-backed decision per finding, scope and verification status.
Report remaining risks even when reviewers disagree.
