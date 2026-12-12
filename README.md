# RnD Orchestration Kit

A collection of opt-in prompts, Antigravity skills and read-only reviewers for software work. Start with a single agent, make the result testable and add help only for a specific risk.

## Start here

Copy a [short prompt](prompts/simplified-prompts.md) into a task, or use the skills below. For a typical bug, reproduce it through the public interface, implement the smallest fix, try a counterexample and run the regression suite. Bring in a fresh verifier for consequential changes.

| Need | Skill | Default |
|---|---|---|
| Choose an approach and budget | [`/orchestrate`](skills/orchestrate/SKILL.md) | Light |
| Settle material decisions before coding | [`/system-design-first`](skills/system-design-first/SKILL.md) | Read-only plan |
| Fix a bug or implement a behavior | [`/red-green-verify`](skills/red-green-verify/SKILL.md) | One failing check at a time |
| Review a diff and simplify it | [`/deslop-review`](skills/deslop-review/SKILL.md) | Read-only, no findings is valid |
| Compare design alternatives | [`/council-design`](skills/council-design/SKILL.md) | Blind comparison for costly decisions |
| Compare measurable solutions | [`/best-of-n`](skills/best-of-n/SKILL.md) | Three isolated patches and independent replay |
| Learn from supplied examples | [`/goated-prompts`](skills/goated-prompts/SKILL.md) | Distinguish recurring requests from observed outcomes |

Light uses one agent. Standard adds a fresh check. Deep supports independent work or competing approaches. The [selection guide](docs/pattern-selection-guide.md) explains the limits, [model policy](skills/orchestrate/references/antigravity-primitives.md) and [eight patterns including the baseline](prompts/orchestration-patterns.md).

The optional read-only roles are [independent-verifier](agents/independent-verifier.md), [deslop-simplifier](agents/deslop-simplifier.md) and [review-reconciler](agents/review-reconciler.md). The standalone prompts cover [design](prompts/system-design-first.md), [Red-Green](prompts/red-green-preloop.md), [review](prompts/deslop-multi-family-review.md) and [prompt extraction](prompts/goated-prompts-extractor.md).

## Installation

Nothing is auto-installed. Only the router and Red-Green support automatic invocation. Prompt extraction reads only explicitly supplied material.

- For workspace use, copy or symlink the chosen skill directory into the project's `.agents/skills/`. This never requires a global install.
- For the full [plugin](plugin.json), validate with `agy plugin validate --strict <plugin-dir>` and optionally install with `agy plugin install <plugin-dir>`.

## Best-of-N migration

The [workflow](skills/best-of-n/resources/best_of_n_workflow.py) now returns a JSON bundle of **patches only**. Consumers of the former self-reported leaderboard must run [the evaluator](skills/best-of-n/resources/evaluate.py) separately with a trusted baseline, protected files and command. Only the verified output patch is eligible for landing. See [instructions and exit codes](skills/best-of-n/SKILL.md). Run submitted code in a suitable sandbox.

## Validation and measurement

Use Python 3.9+ and Git. The full suite requires the Antigravity CLI. For a check without it, run the validator with `--skip-agy` and the behavior tier separately.

```sh
python3 -B scripts/validate_package.py
python3 -B tests/run_e2e.py
python3 -B tests/run_e2e.py --tier behavior
```

The tests check packaging and the behavior of the scripts. They cannot establish that a prompt improves model performance. The [paired benchmark](docs/workflow-evaluations.md) prepares 20 small tasks across six comparisons. It does not launch models or spend quota. Start with a single pair in a new directory.

```sh
python3 -B scripts/benchmark.py prepare /tmp/rnd-pilot --case limit --repeats 1
```

[Source notes](docs/source-analysis.md) describe the studies and demonstrations that motivated the kit. Their results are specific to those settings.
