---
name: council-design
description: Compare independent proposals with blind judging for a costly design decision that lacks an objective test.
disable-model-invocation: true
---

# Blind council

Use Deep for expensive, open-ended decisions. Skip for reversible choices, unresolved requirements (`/system-design-first`) or a deterministic competition (`/best-of-n`). Stay read-only. Use one round, at most six agents including the coordinator, 45 active minutes and 60k total tokens within the remaining task budget.

1. Fix the decision, non-goals and criteria before seeing drafts. Quote material constraints verbatim where paraphrasing risks drift. Supply only relevant repository evidence.
2. Collect two or three isolated proposals with distinct approaches. Ask for interfaces, trade-offs, failure cases and migration cost. A different model family is optional. For a single-family fallback use fresh contexts. Without isolated contexts, offer a labeled single-agent comparison and stop.
3. Strip model names, author identities and metadata. Shuffle, label Proposal A, Proposal B and, if present, Proposal C. Keep the mapping private. Two fresh read-only judges who did not propose receive only the scoped brief and anonymized drafts.
4. Require each judge to flag disqualifying constraint violations, cite concrete flaws and score fit, simplicity, resilience and reversibility from 1 to 5. Verify blockers against the brief. Exclude invalid proposals, sum both ballots and break ties by reversibility. If all fail or a material tie remains, report the unresolved trade-off and stop.
5. Lock the ballots and choice before revealing identities. Synthesize around one design. Borrow an idea only if it addresses a cited flaw without violating another constraint.

Return the scorecard, exclusions, dissent, chosen design and smallest validation step. Stop after one decision or at the first budget limit. Never fabricate votes or start implementation.
