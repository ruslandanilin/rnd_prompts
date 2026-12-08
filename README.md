# RnD Orchestration Kit (`rnd-orchestration-kit`)

## TL;DR — Executive Summary

**RnD Orchestration Kit** is a standalone, opt-in library of prompts, Antigravity slash skills, and read-only subagents designed to improve AI-assisted engineering quality while avoiding unnecessary multi-agent token and coordination overhead.

- **Intent:** Turn Google Cloud's 7 research-backed orchestration patterns (and 11 empirical studies) into practical daily workflows—defaulting to a single thread and escalating to multi-agent patterns only when they measurably pay off.
- **Goals:** Prevent architectural drift before coding (`/system-design-first`), eliminate self-review bias with deterministic failing seam checks (`/red-green-verify`), collapse AI code bloat via multi-family ROI-triaged reviews (`/deslop-review`), and distill personal prompt craft strictly from user-supplied inputs (`/goated-prompts`).
- **Adoption:** Zero-install copy-paste (`prompts/`), per-workspace skills (`skills/`), or optional plugin install (`plugin.json`)—backed by an offline validator and 5-tier E2E test suite.

> **Global Isolation Guarantee (POSIX Scope):** Nothing in this package is auto-installed globally; it **never modifies** `~/.agents/skills/` or `~/.gemini/` POSIX global paths and **never** automatically scans or exports local conversation history.

---

## Overview

### 1. Seven Research-Backed Orchestration Patterns (+ Single Thread Baseline)
Synthesized from Google Cloud's X article (*"5 agent orchestration patterns backed by research"*, [`2123428849262248255`](https://x.com/googlecloud/status/2123428849262248255)), its companion YouTube talk (*"7 agent orchestration patterns backed by research"*, [`IA6tr2Vq-3s`](https://www.youtube.com/watch?v=IA6tr2Vq-3s)), and **11 cited studies** (see [`docs/source-analysis.md`](docs/source-analysis.md)):

- **Pattern 0 — Single Thread (Baseline):** Default for simple, localized, or tightly sequential work. Avoids the **coordination tax** (`-39%` to `-70%` on sequential planning, `doi:10.1038/s42256-026-01268-y`; `~30%` lower success on overlapping edits, `arXiv:2601.13295`; overhead on small bug fixes, `arXiv:2610.10263`).
- **Pattern 1 — Separate Builder and Verifier:** A fresh read-only subagent checks the diff against the original ask, eliminating same-thread self-preference bias (`arXiv:2310.01798`, `arXiv:2404.13076`).
- **Pattern 2 — Split Work into Lanes:** Parallel workers edit strictly disjoint file/folder boundaries (`+80.8%` on independent sub-tasks, `doi:10.1038/s42256-026-01268-y`), followed by an integration check.
- **Pattern 3 — Best of N:** Run `N` parallel attempts in isolated Git worktrees against a deterministic eval or test suite and keep the highest-scoring solution (`15.9% -> 56%` on SWE-bench Lite, `arXiv:2407.21787`; AlphaCode `arXiv:2203.07814`).
- **Pattern 4 — Council of Models:** Collect independent designs across diverse model families, score them via blind anonymized voting (`arXiv:2406.04692`, `arXiv:2404.18796`), and synthesize the strongest ideas.
- **Pattern 5 — Team of Reviewers:** Parallel read-only reviewers each own one narrow lens (e.g., UX, simplicity, edge cases, security; `~35%` more defects found, `doi:10.1109/32.391380`; `arXiv:2308.07201`).
- **Pattern 6 — Pass Instructions Verbatim *(YouTube-exclusive)*:** Eliminates the **middle-manager tax** by forwarding the user's raw ask and constraints verbatim instead of paraphrasing them.
- **Pattern 7 — Super Team Agent Loop *(YouTube-exclusive)*:** End-to-end lifecycle composition (`Council -> Red-Green + Parallel Build/Verify -> Team of Reviewers`) for major greenfield subsystems, gated at every phase to curb token and LOC bloat.

### 2. Three Integrated Daily Workflows
1. **Deslop + Multi-Family Coordinated Review ([`docs/workflow-evaluations.md`](docs/workflow-evaluations.md)):** Pairs the user's simplification/deslop/tree-shaking prompt with parallel read-only reviewers across distinct model families (plus a fresh-thread single-family fallback) and a read-only reconciler that triages findings into `Worth Doing Now`, `Defer`, or `Skip / Churn`.
2. **Red-Green Verification-Before-Implementation Pre-Loop:** Locks a tight, deterministic, failing check at public seams (**Phase A: Red**) and optionally audits it with an independent verifier *before* any production edits (**Phase B: Green**), supplying the deterministic oracle required by Pattern 1 and Pattern 3.
3. **Goated Prompts Meta-Prompt (History-Free):** Distills recurring personal prompting patterns—preserving exact user wording and terminology—strictly from transcripts, exports, or snippets supplied at runtime with explicit user consent.

---

## Daily Workflow Cheatsheet

Default to **Single Thread**. Escalate only when a task satisfies the pattern precondition:

| Situation / Goal | Use | Antigravity Primitives & Fallback |
|---|---|---|
| Simple, single-file, or tightly sequential task | **Single Thread** | Built-in agent; run `/plan /grill-me` first if requirements are fuzzy |
| Unsettled boundaries, data flow, failure modes, or non-goals | `/system-design-first` | User-invoked (`/system-design-first`) read-only Plan + Grill-Me design interview before coding (stackable with `/plan /grill-me`) |
| Unsure which pattern fits or setting up multi-step work | `/orchestrate` | Model-invoked router mapping to `/swarm`, `/run-workflow`, `invoke_subagent`, `/boost`, `/teamwork`, or `/` skills |
| Bug fix, behavioral feature, or contract needing an oracle | `/red-green-verify` | Model-invoked pre-loop; pairs with [`independent-verifier`](agents/independent-verifier.md) (fresh-thread fallback on single-family plans) |
| PR hardening, architectural awkwardness, or LOC bloat | `/deslop-review` | User-invoked (`/deslop-review`) using [`deslop-simplifier`](agents/deslop-simplifier.md) + [`review-reconciler`](agents/review-reconciler.md) across model families (or fresh orthogonal lenses) |
| Open-ended architecture, API, schema, or visual design | `/council-design` | User-invoked (`/council-design`) with Pattern 6 verbatim handoff + blind `Proposal A/B/C` scoring (works via single-family fresh threads if needed) |
| Hard bug or optimization with a deterministic test/eval | `/best-of-n` | User-invoked (`/best-of-n`) via `/run-workflow` (`workspace="branch"`); pair with `/red-green-verify` first or `/boost` on paid plans |
| Major greenfield subsystem (`Council -> Build -> Review`) | `/teamwork` or Pattern 7 | Paid `/teamwork` loop or phased chain (`/council-design` -> `/red-green-verify` -> `/swarm` -> `/deslop-review`) |
| Extract personal prompt patterns from supplied transcripts | `/goated-prompts` | User-invoked (`/goated-prompts`); strictly user-supplied inputs only (use Antigravity `/learn` for repo rules) |

---

## Complete Package Index

### Skills (`skills/`)

| Slash Command | File | Mode & Companion Files |
|---|---|---|
| `/orchestrate` | [`skills/orchestrate/SKILL.md`](skills/orchestrate/SKILL.md) | Model-invoked pattern router; [`skills/orchestrate/references/antigravity-primitives.md`](skills/orchestrate/references/antigravity-primitives.md) |
| `/system-design-first` | [`skills/system-design-first/SKILL.md`](skills/system-design-first/SKILL.md) | User-invoked (`disable-model-invocation: true`) read-only Plan + Grill-Me pre-code system design & plan |
| `/council-design` | [`skills/council-design/SKILL.md`](skills/council-design/SKILL.md) | User-invoked (`disable-model-invocation: true`) Pattern 4 + Pattern 6 Blind Council |
| `/best-of-n` | [`skills/best-of-n/SKILL.md`](skills/best-of-n/SKILL.md) | User-invoked (`disable-model-invocation: true`); [`skills/best-of-n/resources/best_of_n_workflow.py`](skills/best-of-n/resources/best_of_n_workflow.py) |
| `/red-green-verify` | [`skills/red-green-verify/SKILL.md`](skills/red-green-verify/SKILL.md) | Model-invoked Red-Green pre-loop; [`skills/red-green-verify/references/verification-seams.md`](skills/red-green-verify/references/verification-seams.md) |
| `/deslop-review` | [`skills/deslop-review/SKILL.md`](skills/deslop-review/SKILL.md) | User-invoked (`disable-model-invocation: true`); [`skills/deslop-review/references/reviewer-lenses.md`](skills/deslop-review/references/reviewer-lenses.md) |
| `/goated-prompts` | [`skills/goated-prompts/SKILL.md`](skills/goated-prompts/SKILL.md) | User-invoked (`disable-model-invocation: true`); [`skills/goated-prompts/resources/goated-prompts-template.md`](skills/goated-prompts/resources/goated-prompts-template.md) |

### Standalone Prompts (`prompts/`)
- [`prompts/orchestration-patterns.md`](prompts/orchestration-patterns.md) — Copy-paste templates for Pattern 0 (Single Thread) and Patterns 1–7.
- [`prompts/simplified-prompts.md`](prompts/simplified-prompts.md) — Concise quick-copy prompts extract (System Design First, Patterns 1–5 from Google Cloud's X article, and Bonus: Simplify & Collapse Complexity).
- [`prompts/system-design-first.md`](prompts/system-design-first.md) — Standalone read-only Plan + Grill-Me pre-code system design interview & plan prompt.
- [`prompts/deslop-multi-family-review.md`](prompts/deslop-multi-family-review.md) — Standalone deslop/simplification review + multi-family ROI reconciliation prompt.
- [`prompts/red-green-preloop.md`](prompts/red-green-preloop.md) — Standalone Phase A (Red) + Phase B (Green) verification-before-implementation prompt.
- [`prompts/goated-prompts-extractor.md`](prompts/goated-prompts-extractor.md) — Standalone reusable, history-free prompt-pattern extractor.

### Research & Evaluations (`docs/`)
- [`docs/source-analysis.md`](docs/source-analysis.md) — Complete synthesis of X article `2123428849262248255`, YouTube talk `IA6tr2Vq-3s` (8 diagrams, 7 patterns), and all 11 citations.
- [`docs/pattern-selection-guide.md`](docs/pattern-selection-guide.md) — Decision flowchart, single-agent vs. multi-agent thresholds, Antigravity primitive mapping, and model-family fallback.
- [`docs/workflow-evaluations.md`](docs/workflow-evaluations.md) — Critical evaluation and integration architecture for Deslop+Multi-Family Review, Red-Green Pre-Loop, and Goated Prompts.

### Custom Read-Only Subagents (`agents/`)
- [`agents/deslop-simplifier.md`](agents/deslop-simplifier.md) (`deslop-simplifier`) — Read-only Lens 1 specialist for simplification, deslopping, tree-shaking, and natural structure.
- [`agents/independent-verifier.md`](agents/independent-verifier.md) (`independent-verifier`) — Read-only fresh-thread verifier for Pattern 1 diff checks and Red-Green Phase A seam audits.
- [`agents/review-reconciler.md`](agents/review-reconciler.md) (`review-reconciler`) — Read-only coordinator reconciling multi-lens and multi-family findings by ROI.

### Manifest, Validator & E2E Runner
- [`plugin.json`](plugin.json) — Antigravity plugin manifest (`rnd-orchestration-kit`).
- [`scripts/validate_package.py`](scripts/validate_package.py) — Standalone, read-only Python 3.9+ stdlib package validator.
- [`tests/run_e2e.py`](tests/run_e2e.py) — 5-tier opaque-box E2E and rubric verification suite.

---

## Optional Future Installation & Standalone Usage

This repository is **not auto-installed** anywhere (POSIX scope: it never modifies `~/.agents/skills/`, `~/.gemini/config/skills/`, or `~/.gemini/` global configuration). Choose any opt-in usage mode below when ready:

1. **Standalone Prompt Copy-Paste (Zero Install):** Copy any template directly from `prompts/*.md` into an Antigravity thread.
2. **Workspace-Local Skill Copy / Symlink:** Copy or symlink individual `skills/<name>/` directories into a target project's `.agents/skills/` folder (skills include inline standalone fallbacks if `agents/` is not present). Do not copy into `~/.agents/skills/` unless you explicitly want global installation.
3. **Optional Future Plugin Install:** Validate or install the full bundle only when desired:
   - Validate locally: `agy plugin validate --strict <plugin-dir>`
   - Install via CLI: `agy plugin install <plugin-dir>`
   - Or copy the package into a workspace `.agents/plugins/` directory.

---

## Verification Commands

```bash
python3 scripts/validate_package.py
python3 tests/run_e2e.py --tier all -v
```
