# Evaluating the workflows

The workflows below are hypotheses. Use the [paired pilot](#paired-pilot) to measure results for a particular model and setup. The default budgets are starting limits.

## Workflow A — Simplification and review

> Explore if there is a way to simplify these changes, deslop them, or structure in a more natural way as well as reduce overwrought logic or tests. What is awkward architecturally? Are there any opportunities to tree shake or collapse complexity?

[Deslop review](../skills/deslop-review/SKILL.md) starts with a single read-only review. Multi-family review is optional for independent risks. Use fresh contexts as a single-family fallback. Reconcile findings by impact and evidence. Triage into Worth Doing Now, Defer and Skip to limit churn. Verify authorized edits once. Measure defects, false positives and unnecessary edits. A shorter patch can still lose behavior.

## Workflow B — Red-Green verification

**Phase A — Red.** Do not edit production code before reproducing the intended failure at a public seam. Lock the test, fixture and command against later changes. A tautological assertion or setup error invalidates the evidence.

**Phase B — Green.** Make a small change, preserve the assertions and rerun regressions. Try a counterexample. The builder and independent verifier (Pattern 1) should check whether the tests could catch it. Never weaken a check to pass. For Best of N (Pattern 3), run the same protected check against actual patch contents from a common commit. Measure hidden correctness and cost per successful fix.

## Workflow C — Goated Prompts

Historical wording only. It grants no additional permissions.

> Look through all the conversations we've had and find patterns in prompts i've produced. Things like requests for simplification / complexity reduction, making changes in particular ways, explaining things in particular ways, changing ways of communicating things etc. I want to extract from our history examples prompts to save to my version of "goated prompts" (example image of someone else's). Use specific wording and terminology I used.

[Prompt extraction](../skills/goated-prompts/SKILL.md) uses only user-supplied excerpts or explicitly selected inputs. Never scan history automatically. Record outcomes and repeat corrections by independent episode. Unknown outcomes remain unknown. Project-specific lessons belong in `/learn`. Assess quote fidelity and traceability separately from subsequent effectiveness. This privacy-sensitive workflow is outside the synthetic pilot.

## Paired pilot

[benchmark.py](../scripts/benchmark.py) creates a randomized schedule and scores collected artifacts. It does not launch models, infer costs or read chat logs. Use Python 3.9+ in a disposable sandbox. The score command **executes submitted Python code**. Temporary directories and Python isolated mode do not prevent access to the host. Use reviewed code or externally enforced isolation with no secrets or network access.

```sh
python3 -B scripts/benchmark.py prepare /tmp/rnd-pilot --case limit --repeats 1
python3 -B scripts/benchmark.py prepare /tmp/rnd-full --seed 42
```

The target must be new. Omit `--case` for all 20 cases. The default three repeats per arm generate 120 assignments. Use `prepare --help` for case names. The tasks are synthetic and small enough for a pilot. They do not represent production codebases.

| Experiment | Cases | Baseline | Challenger | Success criterion |
|---|---:|---|---|---|
| bug | 4 | Direct fix | Red-Green | Pass all hidden examples |
| review | 4 | Direct review | Deslop | Identify every seeded defect with a valid probe and no extras |
| verification | 3 | Same-context check | Fresh independent verifier | Same probe criterion, including a clean case |
| design | 3 | Single proposal | Blind council | Independent judge confirms all specified criteria |
| optimization | 3 | One attempt | Best of three | Minimum cost with complete coverage and intact checks |
| length | 3 | [Short Red-Green](../prompts/simplified-prompts.md) | [Full skill](../skills/red-green-verify/SKILL.md) | Pass all hidden examples |

### Run a pair

1. Keep `manifest.json`, `observations/`, `judge/` and the [answer key](../scripts/benchmark_cases.py) outside the worker's view. Follow the randomized manifest order. Give the worker only a copy of its `runs/<id>/` and the instructions in `task.md`. Keep tools, model version, effort and external limits fixed within each pair. Record configuration, kit revision and any fallback alongside the trial.
2. Use separate fresh contexts per run. For the verification baseline only, seed the supplied implementation as a prior assistant message in the same context. The challenger sees it as an artifact. This simulates prior authorship. If the host cannot do that, label the comparison as prompt-only. A grader cannot tell whether a worker actually followed a process. Audit the traces separately.
3. For bug and length, collect `solution.py` and any tests. For review and verification, save the returned JSON as `response.json` without editing the original fixture. The scorer checks function and failing probe against the key. It requires nonempty evidence but does not grade the prose. Duplicates, incorrect probes and extra functions count as false positives.
4. For optimization, initialize the task directory as a separate disposable Git repository and commit the fixture before starting. Use `python3 -B check.py` as the trusted command with `--metric lower`, protecting `options.json` and `check.py`. Provide the trusted [Best-of-N tools](../skills/best-of-n/SKILL.md) separately. Collect only the selected `plan.json` change. The scorer independently enumerates the optimum.
5. For design, save the selected design as `response.md`. Give a separate blinded judge the design stripped of model, workflow and voting metadata, the task and `judge/<id>.json`. Record a boolean per criterion with rationale in separate notes. Keep the arm hidden until judgments are final.
6. Update each `observations/<id>.json` after collecting the artifact. Set `status` to `done` or `failed`, including timeouts and exhausted budgets. Keep unattempted slots `pending`. Record total tokens across agents, wall-clock seconds, cost in one shared currency, human corrections and unrelated changes confirmed by a blinded reviewer. Leave missing data `null`. Do not use changed lines as a substitute for unnecessary edits.

### Score and interpret

```sh
python3 -B scripts/benchmark.py score /tmp/rnd-pilot
```

The report includes per-run results and per-experiment totals for matched pairs only. Failed attempts count. A win means that only that arm met the criterion. Ties include pairs that both failed. Designs awaiting a complete blind rubric appear in `ungraded` and stay out of the comparison. Report pending or unmatched runs alongside every comparison.

Cost per success includes the cost of failures and is undefined when no run passed or cost is incomplete. Unknown metric totals stay null. Inspect individual cases before interpreting totals. Repeat with representative held-out work from your own environment before changing defaults.

### Initial smoke checks

Two single-repeat pairs were tried with fresh contexts during development. On `limit`, the direct reviewer and the Deslop reviewer each identified both seeded defects with zero false positives. On `first`, both the short and full Red-Green instructions produced the same one-line fix and passed the hidden checks. These are two ties on small examples. Cost and token use were unavailable. This check exercises the protocol and does not establish a performance advantage.
