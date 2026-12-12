# Review lenses

Use only the perspectives that apply. A single reviewer can cover several. Start with the scoped requirements and inspect callers before proposing a change. Each finding needs a location, evidence, impact, minimal action and verification step. Return `NO_FINDINGS` for a clean diff.

## Simplification & Deslop

Trace a wrapper or flag to actual consumers. Verify claimed dead code, including dynamic use and public exports. Remove accidental complexity only when the resulting behavior is clearer. Avoid joining unrelated logic that happens to look similar.

## Architecture & Seams

Check ownership, dependency direction and how callers express the operation. Which concrete change would require editing several modules? Keep a boundary that protects a contract, even with a single caller.

## Edge Cases & Correctness

Trace one plausible counterexample through the real entry point. Check missing values, partial failures, retries or concurrent calls where applicable. Separate observed behavior from hypotheses.

## Security & Test Integrity

Check whether the change loses validation, broadens access, leaks data or drops error handling. Identify a regression each test can detect. Protect negative cases, tolerances, independent expected values and genuine integration coverage.

## Reconciliation

In a deep review collect independent reports first. For material conflicts, ask for one evidence-based challenge and record the outcome as concede, refine or unresolved dissent. Evidence outweighs votes. Sort by benefit and risk.

- **Worth Doing Now** covers demonstrated defects or simpler behavior-preserving changes within scope.
- **Defer** covers valid work beyond scope or requiring additional coverage.
- **Skip** covers unsupported claims, unsafe cuts, speculative abstractions and cosmetic churn.

Reconciliation grants no edit permission.
