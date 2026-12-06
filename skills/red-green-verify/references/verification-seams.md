# Verification Seams & Tight Loop Reference

Reference for Phase A (seam selection, tight loop construction, anti-tautology) and Phase B (anti-weakening audit, `/best-of-n` eval lock).

## 1. Seam Selection Rules

Test through the public boundary so implementations remain free to refactor internally:

- **Prefer public seams:** Exported function/module API, CLI command + exit code + stdout/stderr, HTTP endpoint + status + JSON body, or UI/DOM behavior.
- **Keep internals private:** Avoid testing private helper functions, internal call counts, or side-channel database/state fields not observable at the public boundary.
- **Architectural signal:** If no clean public seam exists to test the behavior deterministically, report that gap as an architectural finding before hacking around it with invasive mocks.
- **Vertical slices over horizontal bulk:** Write **one** Red check at **one** seam -> implement minimal Green -> repeat. Writing an entire speculative test suite upfront couples assertions to unbuilt internals and stalls feedback.

## 2. Ten Tight Deterministic Loop Tactics

Pick the fastest tactic that reproduces the exact symptom end-to-end:

1. **Failing unit/integration/e2e test:** Add one focused test in the repo's native runner against the public seam.
2. **HTTP / `curl` check:** Issue an explicit request asserting status code and response fields against a local test server.
3. **CLI fixture diff:** Pipe a minimal fixture through the binary and assert exact exit code and stdout/stderr output.
4. **Headless browser check:** Drive the minimal page flow and assert visible DOM text, network payload, or zero console/runtime errors.
5. **Trace / event replay:** Capture a minimal failing payload or event log and replay it through the handler deterministically.
6. **Throwaway minimal harness:** Run a tiny single-file reproduction script when no test harness exists yet; fold into the real suite once confirmed.
7. **Property / fuzz check:** Run a seeded generator over invariants when failure depends on specific input combinations; shrink to one minimal failing seed.
8. **Differential check:** Compare new output against an independent reference implementation or oracle on identical pinned inputs.
9. **`git bisect run`:** Pair a small deterministic repro script with `git bisect run` when hunting a regression commit.
10. **Structured HITL script:** When hardware, third-party OAuth, or visual rendering blocks unattended execution, write exact numbered steps and explicit `PASS`/`FAIL` criteria for the human to run.

## 3. Tightening Checklist

Before accepting any Phase A Red check, confirm all four properties:

- **Red-capable:** Already executed once and failed on the missing capability or exact bug symptom (not a missing import, syntax error, or broken fixture).
- **Specific:** Asserts the exact behavioral outcome or invariant—never a weak "runs without throwing" check.
- **Fast:** Runs in seconds; isolate or cache slow setup outside the repeated check.
- **Deterministic:** Pin wall-clock time, seed RNGs, isolate temp files/databases, and freeze or stub external network calls. For intermittent bugs, wrap in a bounded stress loop (e.g., 20-50 iterations) until the flake reproduces reliably.

## 4. Anti-Tautology & Boundary-Only Mocking

- **Independent oracle:** Expected outputs must come from a hand-computed literal, specification example, or independent reference—never computed by calling or mirroring the production algorithm.
- **Boundary-only mocking:** Inject fakes or mocks only at external system boundaries (remote HTTP APIs, databases, system clock, randomness, filesystem). Use real collaborators inside the system under test so seam wiring is genuinely exercised.

## 5. Anti-Test-Weakening & `/best-of-n` Eval Lock Rules

When auditing a Phase B diff or scoring `/best-of-n` worktree candidates, treat any of the following in test files as **`WEAKENED`** (`FAIL`):

- Deleting, commenting out, or marking Phase A / regression tests as skipped (`skip`, `xfail`, `todo`).
- Widening numeric tolerances, relaxing string matches to truthy checks, or dropping error-case assertions to make a failing run pass.
- Replacing a real seam call with a mock that stubs out the behavior under test.
- Modifying the locked Phase A eval script or test oracle inside `/best-of-n` candidate branches (the eval command must run unmodified from the base commit or locked Phase A diff).
