# Antigravity Primitives & Model-Family Reference

On-demand API, workspace, and model-family reference for `/orchestrate`.

## 1. Capability Matrix

| Primitive | Best For | Coordination | Workspace Isolation | Verification | Plan Tier |
|---|---|---|---|---|---|
| **Default Agent** | Single-thread tasks, sequential planning | Single context | Workspace root | Self + local tests | All |
| **`/plan /grill-me`** | Ambiguous scope, pre-build alignment | Interactive interview → Plan artifact | Read-only planning | User **Proceed** gate | All |
| **`invoke_subagent`** | Fresh **read-only** verifier, focused helper | Parent–child messages (`Running`/`Idle`/`Killed`) | `inherit`, `share`, `branch` | Fresh thread check | All |
| **`/swarm`** | **Disjoint** lanes, interactive cross-model teams | Shared board (`#seq`), `@mentions`, channels | `inherit`, `share`, `branch` | **Read-only** `@verifier` | All |
| **`/run-workflow`** | Code-driven fan-out, Best-of-N, pipelines | Python 3.8+ `parallel` / `pipeline` | `inherit`, `share`, `branch` | Strict JSON `schema` | All |
| **`/boost`** | Hard tightly coupled bugs / algorithms | Orchestrator + DeepInvestigator + challengers | Controlled internally | Challenge + spot-check | Paid |
| **`/teamwork`** | Multi-milestone long-horizon builds | Sentinel → Orchestrator → Explorers/Workers | Dedicated scratch + repo | Critic/Challenger/Auditor | Paid |

## 2. `/swarm` Coordinator Reference

- **Tools:**
  - `swarm`: `title`, `add`, `models`, `model`, `status`, `kill`, `channel` (`create|subscribe|unsubscribe|list|archive`).
  - Board tools: `post_message{text, channel}`, `read_board{since, channel}`, `swarm_wait{since, mentions_only}`.
- **Key `swarm{action:"add"}` parameters:** `name` (lowercase unique; `all`/`coordinator` reserved), `brief`, `model`, `workspace` (`"inherit"` | `"share"` | `"branch"`), `fork` (`"<member>"` | `"coordinator"`), `n` (homogeneous copies), `tasks` (sharded slices), `channels`.
- **Operational rules:**
  - **One-turn-late board tools:** `post_message`, `read_board`, and `swarm_wait` appear on the turn *after* the first `swarm add`. Spawn initial workers in Turn 1 and end the turn.
  - **Workspace hygiene:** Assign `"share"` or `"branch"` to parallel code authors; keep readers and `@verifier` on `"inherit"`. Land/merge/cherry-pick changes *before* `swarm{action:"kill"}` because `kill` permanently deletes that worker's workspace.
  - **Verifier ratio:** Pair ~1 **read-only** `@verifier` per 2–4 authors. Verifiers report defects back to the owning `@author` so two workers stay out of the same file.
  - **Lean board communication:** Briefs are public total context for fresh workers. Reference prior board posts by `#seq` (`@verifier check #4`) instead of re-summarizing. End coordinator wrap-up with `[done] <summary>` (no `@`) to silence monitors.
  - **Model pinning:** Resolve live picker strings via `swarm{action:"models"}` (passing `all: true` if effort tiers are hidden) and assign the **Prescriptive Default Model Profile** in Section 5 via `add{model:"..."}` (or `swarm{action:"model", name:"...", model:"..."}` on quota pressure) unless the user overrides it. Built-in `/teamwork` manages internal workers itself, so pass the profile as an explicit prompt-level preference there and hard-pin via `/swarm` in manual Pattern 7 chains.

## 3. `/run-workflow` Python 3.8+ DSL Reference

- **Tool call:** `run_workflow(Script="..." | ScriptPath="/abs/path.py", Description="...", Args={...}, Cwd="...", WaitMsBeforeAsync=...)` (set `Script` or `ScriptPath`, never both; `WaitMsBeforeAsync <= 10000`).
- **Injected globals:** `CONVERSATION_ID`, `STEP_INDEX`, `WORKSPACES`, `args` (from `Args`), `log`, `phase`, `agent`, `parallel`, `pipeline`, `trajectory`, `call_tool`.
- **`agent(...)` signature:** `agent(prompt=None, schema=None, role=None, type_name="self", workspace="inherit", model=None)`.
  - `schema` (**required**): JSON Schema `dict` or JSON string. Every agent finishes by calling its `finish` tool matching `schema`.
  - `workspace`: `"inherit"` | `"branch"` (isolated clone for parallel editors) | `"share"`.
  - `model`: **tier tokens only** — `"inherit"` | `"flash_lite"` | `"flash"` | `"pro"` (does not accept cross-vendor model IDs).
- **Critical constraints:**
  - `parallel(items, fn)` is **fail-fast**: if *one* agent exits without calling `finish`, `parallel` fails and cancels all siblings. Instruct candidates to catch errors and always call `finish`.
  - Local project modules are non-importable inside `/run-workflow` scripts; keep helper logic self-contained in the script.
  - `call_tool` cannot ask the user for runtime approvals (ungranted approvals fail as `.denied`).
  - Top-level `await` works in `/run-workflow`; external syntax checks must use `ast.parse` / `compile(..., ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)` rather than `py_compile`.

## 4. `invoke_subagent` & Custom Subagents

- **Built-in subagents:** `research` (read/search), `browser` (UI/console), `self` (clean-slate clone of caller).
- **Workspace & lifecycle:** `inherit` | `share` | `branch` (auto-cleaned on kill). States: `Running` → `Idle` (retains context on `send_message`) → `Killed`. Max nesting depth: **10 levels**.
- **Custom subagents (`agents/<name>.md` or `.agents/agents/<name>.md`):**
  - Frontmatter: `name`, `description` (required), `tools` (use exact valid Antigravity tool names: `read_file`, `run_command`, `send_message`; omit `write_file`/`edit_file` for **read-only** subagents), `mainAgent`, `subagent`, `model` (`inherit|flash_lite|flash|pro`), `commandExecutionPolicy` (`off|auto|eager|sandbox`).

## 5. Prescriptive Default Profile, Model-Family Roles & Single-Family Fallback

### Prescriptive Default Model Profile (`/swarm` & `/teamwork`)

Resolve exact model strings via `swarm{action:"models"}` (with `all: true` when effort variants are not listed), group by vendor family (`Google`, `Anthropic`, `OpenAI`/other), and apply these defaults unless overridden by the user:

| Tier | Preferred Model (Vendor) | Assigned Workloads |
|---|---|---|
| **Default** | **Gemini 4 Neon (High)** *(Google)* | Routine `/swarm` coordinator, disjoint build lanes, `/best-of-n` sweeps (or lighter `Gemini 4 Hydrogen` for high-`N` throughput) |
| **Complex / High-Leverage** | **Gemini 4 Neon (Extra High / xhigh)** *(Google)* | Architecture & `/system-design-first`, Council lead proposer & synthesizer, `@arch`, `@security-tests`, `@reconciler`, gnarly algorithmic/security bugs |
| **Auxiliary / Secondary Review** | **Claude Opus (Medium)** *(Anthropic)* | Pattern 1 `@verifier` (`!= Builder Family`), Pattern 5 / `/deslop-review` opposing review lenses (`@deslop` / `@simplifier`, `@edges` / `@skeptic`), Pattern 4 blind judges + contrasting proposer foil *(optionally Opus High for major greenfield Council forks)* |
| **3rd Vendor Slot** | **OpenAI / 3rd Vendor** *(when available)* | Assigned a distinct seat in Council, Review, and Deslop whenever `swarm{action:"models"}` exposes a 3rd vendor family |

**Non-Negotiable Cross-Family Diversity Rule (Council, Review, Deslop, Pattern 1 Verifier):**
1. **Mandatory multi-family spread:** For `/council-design`, `/deslop-review`, Pattern 5 reviews, and Pattern 1 `@verifier`, always span `>= 2` distinct vendor families (`Google`, `Anthropic`, plus a 3rd vendor such as `OpenAI` whenever present in `swarm{action:"models"}`).
2. **Opposing roles = different families:** Never place opposing review lenses (`@deslop` vs `@arch`) or Builder + `@verifier` on the same vendor family when another family is available.
3. **Balanced headcount:** Keep vendor seats balanced so one family cannot outvote another simply by seat count (e.g., 2 Google / 2 Anthropic in 4-lens `/deslop-review`; 1 proposer per distinct vendor family in `/council-design`, scaling from 2 to 3 when a 3rd vendor is available).
4. **Control surface & honest fallback:** Hard-pin via `/swarm` (`add{model:"..."}`); for `/teamwork`, include the profile as prompt-level preference (and enforce via `/swarm` in manual Pattern 7 chains). Fall back to Single-Family Fresh-Thread Mode *only* when plan/quota exposes just 1 family, and always report the exact families/models executed.

### Plan Availability Summary

| Model / Option | Free & Plus | Pro | Ultra | Enterprise |
|---|---|---|---|---|
| **Gemini 4 Hydrogen** | ✅ | ✅ | ✅ | ✅ |
| **Gemini 4 Neon / Carbon / Orchestrator** | ❌ | ✅ (paid / eligible trial) | ✅ | ✅ |
| **Claude Sonnet 5.5 / Opus 5.5 (thinking)** | ❌ | ✅ (non-trial paid) | ✅ | ✅ |
| **Gemini 4 Argon / 3.x** | ❌ | ❌ | ❌ | ✅ |

### Abstract Role Mapping

Define workflows using abstract **Model-Family Roles** rather than hardcoded model IDs:
- **`Builder Family`** / **`Proposal Family A, B, C`** / **`Reviewer Family A, B, C`** / **`Judge Family A, B, C`** / **`Independent Verifier Family`** (spanning distinct families such as Gemini, Claude, OpenAI when available).
- **Cross-family invocation in Antigravity:**
  1. Inside `/swarm`: call `swarm{action:"models"}` and assign distinct models via `add{model:"..."}` when requested by the user.
  2. Outside `/swarm`: use `agy models` + `agy --model "..."` in CLI, or run parallel App tabs with distinct picker models and pass outputs into the coordinator.

### Single-Family Plan Fallback

When only one model family is available (e.g., Free/Plus/Pro-trial `Gemini 4 Hydrogen` or single-vendor Enterprise):
1. **Isolate context:** Dispatch fresh threads (`invoke_subagent` or `/swarm` workers) with zero shared history to prevent self-anchoring (`arXiv:2404.13076`).
2. **Enforce orthogonal priors:** Assign distinct architectural stances or review lenses per thread (`arXiv:2308.07201`) and vary thinking effort (`High`/`Extra` vs `Medium`) where supported.
3. **Require *blind* judging:** Strip thread/persona tags and randomize `Proposal A/B/C` order before evaluation.
