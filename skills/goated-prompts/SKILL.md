---
name: goated-prompts
description: Extract recurring prompt patterns and exact personal terminology from user-supplied transcripts into a reusable catalog.
disable-model-invocation: true
---

# Goated Prompts Pattern Extractor

Mine recurring prompt patterns from user-supplied conversation excerpts or exported transcript files and turn them into a personal reusable `"goated prompts"` library preserving the user's **specific wording and terminology**.

Unlike session-retrospective skills that capture codebase-specific technical fixes into `AGENTS.md`, `/goated-prompts` captures **how you steer agents**—your personal voice, recurring quality bars, and signature phrasing across conversations.

## Verbatim Meta-Prompt Anchor

> Look through all the conversations we've had and find patterns in prompts i've produced. Things like requests for simplification / complexity reduction, making changes in particular ways, explaining things in particular ways, changing ways of communicating things etc. I want to extract from our history examples prompts to save to my version of "goated prompts" (example image of someone else's). Use specific wording and terminology I used.

## Step 1 — Confirm Consented Input Scope

Operate **exclusively** on conversation inputs supplied or explicitly authorized by the user during this invocation:

1. Prompt excerpts or conversation transcripts pasted directly by the user.
2. Explicit file or directory paths provided by the user (e.g., `/goated-prompts path/to/exports/`).
3. The active conversation thread **only** when the user explicitly asks to analyze the current session.

**Missing-input gate:** If the user invokes `/goated-prompts` without pasting excerpts, naming explicit export files, or asking to analyze the current thread, stop and ask the user to paste conversation snippets or provide explicit file paths before reading anything.

## Step 2 — Extract & Group Recurring Prompt Patterns

Read the user-supplied inputs (redacting any accidental tokens or secrets as `<REDACTED>`) and extract only patterns backed by real user messages in the provided material. Group findings into the user's five core categories:

1. **Simplification / Complexity Reduction** (`"simplification / complexity reduction"` — e.g., deslopping, tree-shaking, collapsing overwrought abstractions or tests).
2. **Making Changes in Particular Ways** (`"making changes in particular ways"` — e.g., seam-first edits, vertical slices, minimal diffs, plan-before-edit rules).
3. **Explaining Things in Particular Ways** (`"explaining things in particular ways"` — e.g., structured evidence chains, file:line citations, trade-off tables, concise-first summaries).
4. **Changing Ways of Communicating Things** (`"changing ways of communicating things"` — e.g., tone, directness, skipping filler, flagging assumptions upfront).
5. **Other Recurring Guardrails & Quality Bars** (emergent cross-cutting habits observed in the supplied prompts).

## Step 3 — Preserve Specific Wording and Terminology

- Quote the user's **specific wording and terminology** verbatim in each pattern card before parameterizing reusable targets (`[TARGET_FILES]`, `[CONSTRAINT]`, `[SCOPE]`).
- Keep idiosyncratic phrases, domain shorthand, and exact verbs intact—do **not** rewrite signature user phrasing into generic corporate prose.
- Build a **Personal Terminology Glossary** mapping exact user terms observed in the supplied text to their operational meaning for agents.

## Step 4 — Format & Deliver the Catalog

1. Read [goated-prompts-template.md](resources/goated-prompts-template.md) and populate every section strictly from the user-supplied material.
2. Present the completed `"goated prompts"` catalog directly in the response (or write it to a user-specified output file path only when explicitly asked).

## Completion Criterion

Every extracted pattern and terminology entry cites verbatim user phrasing from the consented input, uses the structure in [goated-prompts-template.md](resources/goated-prompts-template.md), and invents zero unverified quotes.

## Cross-References

- Output template: [goated-prompts-template.md](resources/goated-prompts-template.md)
- Optional package peers: `../../prompts/goated-prompts-extractor.md`, `../../docs/workflow-evaluations.md`
