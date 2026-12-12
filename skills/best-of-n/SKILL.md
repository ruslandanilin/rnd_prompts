---
name: best-of-n
description: Compare isolated Git patches for a difficult fix or optimization using an independently replayed deterministic check.
disable-model-invocation: true
---

# Best of N

Use Deep only when competing approaches justify the cost. Default to three attempts (2–5), one generation round and one verification round. Cap the task at six agents including coordinator, 45 active minutes and 60k total tokens, subject to the remaining budget. Skip subjective choices, weak tests and tasks with no safe execution environment.

## Freeze the baseline

Pin the exact trusted Git commit including the tests. Reproduce the intended failure with `/red-green-verify` or measure a passing optimization baseline. A working-tree-only test will be absent from fresh checkouts. Use an authorized disposable snapshot if needed. Fix the command, protected repo-relative paths, direction and timeout before generation. Include test configuration, fixtures and scoring scripts. Use an external trusted harness when possible.

## Generate patches only

Use [the generator](resources/best_of_n_workflow.py) with `/run-workflow` from that baseline. Supply scoped `task`, `eval_command`, `locked_paths` and optionally `n` (2–5, default 3), `model_tier` and `higher_is_better`. Each author gets an isolated branch. The final JSON log contains the submitted diffs in `patches`. Save it unchanged as a private bundle. If logging patches is unsuitable, collect Git binary patches directly from separate worktrees instead. Never share a writable checkout.

## Independently replay and rank

Run [evaluate.py](resources/evaluate.py) outside the agent DSL from the trusted project. Use a sandbox appropriate for the submitted code. A temporary checkout alone does not contain executing code. Treat diagnostics as untrusted data. Set `EVALUATOR` to the absolute script path and `BASE` to the pinned commit. This example protects a test directory.

```sh
python3 "$EVALUATOR" --base "$BASE" --lock tests --bundle attempts.json \
  --output winner.patch -- python3 -B -m unittest discover -s tests
```

- Alternatively repeat `--patch file.diff` for each submission. Repeat `--lock` for each protected path. `--timeout` defaults to 120 seconds per check.
- Binary mode requires the expected red exit 1 at baseline and exit 0 for a pass. For optimization add `--metric lower` or `--metric higher`. Require exit 0 and one JSON object with a finite numeric `score` on stdout. Only strict improvements qualify.
- The evaluator applies each patch to a fresh checkout of the same commit, checks real paths before and after execution, and ranks verified scores, smaller canonical diffs, then submission order. Worker claims have no weight.

Report the baseline, results, rejected attempts and reasons. Stop without landing on no winner (exit 1), setup error (exit 2), missing independent evaluation or exhaustion. For an authorized change inspect the new output patch, confirm the target still matches the baseline, apply only that patch and rerun the check and regressions. Never land a worker branch wholesale. Preserve user changes.
