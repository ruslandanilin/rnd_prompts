# "Goated Prompts" Meta-Prompt (Reusable Prompt-Pattern Extractor)

Standalone reusable meta-prompt for distilling your recurring personal prompt patterns—using **your exact wording and terminology**—into a personal promptbook. See [`docs/workflow-evaluations.md`](../docs/workflow-evaluations.md) for how `/goated-prompts` complements Antigravity `/learn`.

> **Zero History Scan Guarantee:** This prompt template **never** automatically scans, reads, or exports local conversation history, internal agent state directories, or session databases. It operates strictly on transcripts, exports, or snippets that you explicitly paste, attach, or consent to share at runtime.

---

## When to Use
- Periodically (e.g., weekly or monthly) on exported sessions or pasted prompt snippets you provide to capture your highest-leverage personal prompting patterns.
- **Do NOT use for:** Capturing a single bugfix lesson, repo test command, or project coding convention—use Antigravity `/learn` or `AGENTS.md` for those, or wait until you have at least `3–5` substantive prompt examples.

## Inputs
- `[SESSION_INPUTS]` *(MUST be supplied explicitly by you at runtime via one of)*:
  1. Pasted prompt excerpts / conversation snippets; OR
  2. Explicit exported file or directory paths you attach/name (e.g., `@exports/my-sessions.md`); OR
  3. Current active conversation turns (only if you explicitly ask to mine the current chat).
- `[FOCUS_AREAS]` *(optional; defaults to your 4 core categories)*: Simplification/complexity reduction, making changes in particular ways, explaining things in particular ways, changing ways of communicating things, plus emergent categories.
- `[OUTPUT_TARGET]` *(optional; defaults to Markdown in chat)*: Output structure matching [`skills/goated-prompts/resources/goated-prompts-template.md`](../skills/goated-prompts/resources/goated-prompts-template.md).

**Pre-Flight Privacy & Consent Gate:** If `[SESSION_INPUTS]` is empty or omitted, **stop immediately and ask the user** to paste prompt excerpts or provide explicit file paths. Never scan local history directories or internal databases automatically.

## Antigravity Invocation
- **Option 1 (Slash Skill — Recommended):** Invoke `/goated-prompts` ([`skills/goated-prompts/SKILL.md`](../skills/goated-prompts/SKILL.md), `disable-model-invocation: true` for zero always-on context load), then paste or `@`-mention the exported transcripts you want analyzed.
- **Option 2 (Standalone Prompt):** Paste the `Prompt Template` below into a fresh Antigravity thread along with your chosen `@file` transcript exports or pasted prompt logs.
- **Complementing `/learn`:** Use `/learn` right after correcting an agent mistake to update project rules (`AGENTS.md` / `.agents/rules/`); use `/goated-prompts` across supplied sessions to refine your personal prompt library.

## Model-Family Roles

| Role | Responsibility | Model Assignment | Fallback (Single-Family Plan) |
|---|---|---|---|
| **Extractor Analyst** | Clusters recurring prompt patterns from `[SESSION_INPUTS]` while preserving verbatim user terminology | Capable long-context family (e.g., `Gemini 4 Neon / Carbon` or `Claude Sonnet/Opus 5.5`) | Active model |
| **Optional Verifier / Deduplicator** | Spot-checks extracted quotes against `[SESSION_INPUTS]` to prevent fabricated quotes or AI paraphrasing | Fresh read-only thread (second family if available) | Fresh isolated read-only thread |

## Prompt Template
```prompt
Core Directive:
"Look through all the conversations we've had and find patterns in prompts i've produced. Things like requests for simplification / complexity reduction, making changes in particular ways, explaining things in particular ways, changing ways of communicating things etc. I want to extract from our history examples prompts to save to my version of "goated prompts" (example image of someone else's). Use specific wording and terminology I used."

Supplied Inputs (paste or attach transcripts/files here):
[SESSION_INPUTS]

Focus Areas: [FOCUS_AREAS]
Output Target (destination / Markdown catalog format): [OUTPUT_TARGET]

Strict Extraction & Privacy Rules:
1. **Input Boundary Rule (Zero Auto-Scan):** Analyze ONLY the transcripts, snippets, or explicit paths supplied above in `[SESSION_INPUTS]` (or the current chat only if I explicitly asked). If `[SESSION_INPUTS]` is empty, STOP and ask me to paste or attach sessions—do NOT automatically search, read, or export local conversation history folders or internal session databases.
2. **Verbatim Voice Preservation:** Preserve my exact wording, idioms, leading words, and terminology (including punctuation and phrasing style) verbatim inside `Verbatim User Examples` BEFORE offering a lightly parameterized `Reusable Template` with `[slot]` placeholders. NEVER rewrite my phrasing into generic corporate AI prose.
3. **Category Taxonomy:** Group findings into my 4 core categories (`Simplification / Complexity Reduction`, `Making Changes in Particular Ways`, `Explaining Things in Particular Ways`, `Changing Ways of Communicating Things`) plus any high-signal emergent categories observed in `[SESSION_INPUTS]`.
4. **Signal-to-Noise Filter:** Prioritize recurring patterns (`>=2` occurrences) or high-leverage steering moves. Exclude one-off context-locked commands (e.g., `"fix line 42 in foo.py"`), and flag repo-specific conventions that belong in `/learn` or `AGENTS.md` instead.
5. **Traceability:** Cite the exact supplied file, snippet ID, or turn for every quoted example.
```

## Expected Output

Matches the reusable catalog format in [`skills/goated-prompts/resources/goated-prompts-template.md`](../skills/goated-prompts/resources/goated-prompts-template.md):

````markdown
## Extraction Scope & Source Inventory
- Explicitly supplied inputs analyzed: [list of pasted snippets / user-named files]
- Confirmation: Analyzed ONLY user-supplied inputs; zero local history directories or databases were scanned.

## Personal Vocabulary & Signature Leading Words
| Exact User Term / Phrase | Steering Intent | Frequency / Source Citations |
|---|---|---|
| ... | ... | ... |

## Goated Prompts Catalog
### 1. Simplification / Complexity Reduction
- **Pattern Name:** ...
- **When It Works Best:** ...
- **Verbatim User Examples:**
  > "..." *(Source: ...)*
- **Reusable Template (`[slots]`):**
  ```prompt
  ...
  ```
- **Anti-Pattern / When to Use `/learn` Instead:** ...

### 2. Making Changes in Particular Ways
### 3. Explaining Things in Particular Ways
### 4. Changing Ways of Communicating Things
### 5. Emergent Categories (If Observed)

## Top 3–5 Starter Prompts
- Ready-to-copy condensed versions preserving exact user terminology.
````
