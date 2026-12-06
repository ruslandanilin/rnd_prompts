#!/usr/bin/env python3
"""CLI runner and isolated smoke-test harness for the 5-tier E2E test suite."""

import argparse
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests import e2e_helpers as h  # noqa: E402

TIER_MODULES: Dict[str, str] = {
    "1": "tests.test_tier1_features",
    "2": "tests.test_tier2_boundaries",
    "3": "tests.test_tier3_integration",
    "4": "tests.test_tier4_rubric_cli",
    "5": "tests.test_tier5_adversarial",
}


def _iter_tests(suite: unittest.TestSuite) -> List[unittest.TestCase]:
    """Flatten a nested unittest.TestSuite into individual TestCase instances."""
    cases: List[unittest.TestCase] = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            cases.extend(_iter_tests(item))
        else:
            cases.append(item)
    return cases


def _build_suite(
    tiers: Sequence[str],
    exclude_ids: Optional[Sequence[str]] = None,
    include_ids: Optional[Sequence[str]] = None,
) -> unittest.TestSuite:
    loader = unittest.TestLoader()
    raw_suite = unittest.TestSuite()
    for tier in tiers:
        mod_name = TIER_MODULES[tier]
        raw_suite.addTests(loader.loadTestsFromName(mod_name))

    excluded = set(exclude_ids or ())
    included = set(include_ids or ())
    if not excluded and not included:
        return raw_suite

    filtered = unittest.TestSuite()
    for case in _iter_tests(raw_suite):
        method_name = case._testMethodName
        if excluded and method_name in excluded:
            continue
        if included and method_name not in included:
            continue
        filtered.addTest(case)
    return filtered


def _write_synthetic_valid_fixture(root: Path) -> None:
    """Create a minimal valid synthetic fixture in an isolated temp directory."""
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "prompts").mkdir(parents=True, exist_ok=True)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "skills").mkdir(parents=True, exist_ok=True)
    (root / "agents").mkdir(parents=True, exist_ok=True)

    manifest = {
        "name": "rnd-orchestration-kit",
        "version": "0.1.0",
        "displayName": "RnD Orchestration Kit",
        "description": "Synthetic valid test fixture for E2E smoke verification.",
        "suggestedPrompts": [
            "Run /orchestrate on my task",
            "Run /deslop-review on this diff",
            "Run /red-green-verify before implementing",
        ],
    }
    (root / "plugin.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    (root / "README.md").write_text(
        "# rnd-orchestration-kit\n\n"
        "Standalone copy/symlink or `agy plugin install` (never auto-installed globally).\n\n"
        "Directories: `docs/`, `prompts/`, `skills/`, `agents/`.\n"
        "Commands: /orchestrate /council-design /best-of-n /red-green-verify /deslop-review /goated-prompts\n"
        "Agents: deslop-simplifier, independent-verifier, review-reconciler\n",
        encoding="utf-8",
    )

    citations_block = "\n".join("- {0}".format(c) for c in h.ELEVEN_CITATIONS)
    (root / "docs" / "source-analysis.md").write_text(
        "# Source Analysis\n\n"
        "X post 2123428849262248255 (5 patterns) and YouTube IA6tr2Vq-3s (7 patterns plus Single Thread baseline).\n"
        "Model family diversity covers Neon/Argon/Carbon/Fable naming differences.\n"
        "Best of N without automatic checks plateaus around 100 attempts.\n"
        "Pattern 7 Super Team loop components are research-backed; whole composite loop is empirical.\n\n"
        + citations_block
        + "\n",
        encoding="utf-8",
    )
    (root / "docs" / "pattern-selection-guide.md").write_text(
        "# Pattern Selection Guide\n\n"
        "- Sequential tasks hurt (-39% to -70%); avoid parallel lanes and use Single Thread.\n"
        "- Small/trivial fixes: use Single Thread.\n"
        "- Parallel lanes require disjoint file ownership (or worktree branch isolation).\n"
        "- Plan tiers: /swarm and SKILL.md work on Free/Plus; /boost and /teamwork require paid tiers.\n"
        "- Legacy `.agents/workflows/` is deprecated; use `skills/*/SKILL.md`.\n"
        "- Model-family roles (Gemini, Claude, OpenAI) with single-family fresh-thread fallback.\n",
        encoding="utf-8",
    )
    (root / "docs" / "workflow-evaluations.md").write_text(
        "# Workflow Evaluations\n\n"
        "> {0}\n\n"
        "> {1}\n\n"
        "- Filter reviewer nitpicks and churn by ROI / worth doing via review-reconciler.\n"
        "- Guard against tautological tests or weakening assertions in Red-Green checks.\n"
        "- Never auto-scan conversation_summaries.db or ~/.gemini/antigravity/brain.\n".format(
            h.VERBATIM_DESLOP_PROMPT, h.VERBATIM_GOATED_PROMPT
        ),
        encoding="utf-8",
    )

    filler = "\n".join(
        "- Guideline {0}: verify seam, inputs, model-family roles, and expected outputs.".format(i)
        for i in range(1, 45)
    )
    pattern_sections = "\n\n".join(
        (
            "## Pattern {0}\n\n"
            "### When to Use\nUse Pattern {0} when appropriate.\n\n"
            "### Inputs\n- `[TASK_GOAL]` — Task spec.\n\n"
            "### Antigravity Invocation\nInvoke via `/orchestrate` or `/swarm`.\n\n"
            "### Model-Family Roles\nFamily A (Gemini), Family B (Claude), Family C (OpenAI).\n\n"
            "### Prompt Template\n```text\nCopy-paste orchestration template for [TASK_GOAL].\n```\n\n"
            "### Expected Output\nVerified deliverable."
        ).format(p_idx)
        for p_idx in range(8)
    )
    prompt_bodies = {
        "orchestration-patterns.md": (
            "# Orchestration Patterns\n\n" + pattern_sections + "\n\n" + filler + "\n"
        ),
        "deslop-multi-family-review.md": (
            "# Deslop Multi-Family Review\n\n"
            "## When to Use\nUse after implementation to simplify diffs.\n\n"
            "## Inputs\n- `[TARGET_SCOPE]` — Code diff.\n\n"
            "## Antigravity Invocation\nRun `/deslop-review` or `/swarm`.\n\n"
            "## Model-Family Roles\nFamily A (Gemini), Family B (Claude), Family C (OpenAI).\n\n"
            "## Prompt Template\n```text\nReview [TARGET_SCOPE] — " + h.VERBATIM_DESLOP_PROMPT + "\n```\n\n"
            "## Expected Output\nWorth-doing ROI triage.\n\n" + filler + "\n"
        ),
        "red-green-preloop.md": (
            "# Red-Green Pre-Loop\n\n"
            "## When to Use\nUse before implementing non-trivial changes.\n\n"
            "## Inputs\n- `[TARGET_SEAM]` — Spec seam.\n\n"
            "## Antigravity Invocation\nRun `/red-green-verify`.\n\n"
            "## Model-Family Roles\nBuilder Family and Independent Verifier Family.\n\n"
            "## Prompt Template\n```text\nWrite failing Red test at [TARGET_SEAM], lock verifier, then implement Green.\n```\n\n"
            "## Expected Output\nRed failure log and Green verification.\n\n" + filler + "\n"
        ),
        "goated-prompts-extractor.md": (
            "# Goated Prompts Extractor\n\n"
            "## When to Use\nUse when extracting recurring user prompt patterns.\n\n"
            "## Inputs\n- `[TRANSCRIPT_TEXT]` — User-supplied pasted transcripts only (never auto-scan).\n\n"
            "## Antigravity Invocation\nRun `/goated-prompts`.\n\n"
            "## Model-Family Roles\nSingle reasoning thread.\n\n"
            "## Prompt Template\n```text\nFrom [TRANSCRIPT_TEXT] — " + h.VERBATIM_GOATED_PROMPT + "\n```\n\n"
            "## Expected Output\nPersonal prompt catalog.\n\n" + filler + "\n"
        ),
    }
    for fname, content in prompt_bodies.items():
        (root / "prompts" / fname).write_text(content, encoding="utf-8")

    # Skills
    skills_cfg = {
        "orchestrate": {
            "disable": False,
            "ref": ("references", "antigravity-primitives.md", "# Antigravity Primitives\n/swarm /run-workflow\n"),
            "body": (
                "Routes to /council-design, /best-of-n, /red-green-verify, /deslop-review, /goated-prompts.\n"
                "See [primitives](references/antigravity-primitives.md).\n"
                "Don't use for trivial one-line edits.\n"
                "Agents: deslop-simplifier, independent-verifier, review-reconciler.\n"
            ),
        },
        "council-design": {
            "disable": True,
            "ref": None,
            "body": (
                "Propose with Model Family A/B/C; blind judge Proposal A/B/C with model names hidden.\n"
                "Pass instructions verbatim; fallback to fresh threads on single-family plans.\n"
            ),
        },
        "best-of-n": {
            "disable": True,
            "ref": (
                "resources",
                "best_of_n_workflow.py",
                'async def run():\n    return {"workspace": "branch", "model": "flash"}\n',
            ),
            "body": (
                "Run parallel worktrees (`branch`) with deterministic evals. See [workflow](resources/best_of_n_workflow.py).\n"
            ),
        },
        "red-green-verify": {
            "disable": False,
            "ref": ("references", "verification-seams.md", "# Verification Seams\nPick behavioral seam.\n"),
            "body": (
                "Red failing check -> Green minimal implementation -> independent-verifier.\n"
                "See [seams](references/verification-seams.md). Don't use for pure typo fixes.\n"
            ),
        },
        "deslop-review": {
            "disable": True,
            "ref": ("references", "reviewer-lenses.md", "# Reviewer Lenses\nSimplicity, architecture, security.\n"),
            "body": (
                "> " + h.VERBATIM_DESLOP_PROMPT + "\n\n"
                "Use deslop-simplifier and review-reconciler across model families with single-family fallback.\n"
                "See [lenses](references/reviewer-lenses.md).\n"
            ),
        },
        "goated-prompts": {
            "disable": True,
            "ref": ("resources", "goated-prompts-template.md", "# Template\n1. Simplification\n2. Changes\n3. Explaining\n4. Communicating\n"),
            "body": (
                "> " + h.VERBATIM_GOATED_PROMPT + "\n\n"
                "Operate only on user-supplied transcripts with explicit runtime consent.\n"
                "See [template](resources/goated-prompts-template.md).\n"
            ),
        },
    }

    for sname, cfg in skills_cfg.items():
        sdir = root / "skills" / sname
        sdir.mkdir(parents=True, exist_ok=True)
        desc = (
            "Trigger: run /{0} workflow.".format(sname)
            if cfg["disable"]
            else "Trigger: run /{0} workflow. Don't use for trivial one-line edits.".format(sname)
        )
        fm_lines = [
            "---",
            "name: {0}".format(sname),
            'description: "{0}"'.format(desc),
        ]
        if cfg["disable"]:
            fm_lines.append("disable-model-invocation: true")
        fm_lines.append("---")
        (sdir / "SKILL.md").write_text(
            "\n".join(fm_lines) + "\n\n" + str(cfg["body"]), encoding="utf-8"
        )
        ref = cfg["ref"]
        if ref is not None:
            sub, rname, rbody = ref  # type: ignore[misc]
            (sdir / sub).mkdir(parents=True, exist_ok=True)
            (sdir / sub / rname).write_text(rbody, encoding="utf-8")

    # Agents
    for aname in h.EXPECTED_AGENTS:
        policy = '"off"' if aname == "review-reconciler" else "sandbox"
        (root / "agents" / (aname + ".md")).write_text(
            "---\n"
            "name: {0}\n"
            'description: "Read-only {0} subagent."\n'
            "model: flash\n"
            "commandExecutionPolicy: {1}\n"
            "tools:\n"
            "  - read_file\n"
            "  - run_command\n"
            "  - send_message\n"
            "---\n\n"
            "Use a distinct model family when available (fallback to a fresh thread).\n".format(
                aname, policy
            ),
            encoding="utf-8",
        )

    # Synthetic validator script
    (root / "scripts" / "validate_package.py").write_text(
        """#!/usr/bin/env python3
import argparse, json, re, sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    errors = []
    manifest_path = root / "plugin.json"
    if not manifest_path.is_file():
        errors.append("missing plugin.json")
    else:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if len(data.get("suggestedPrompts", [])) > 3:
            errors.append("too many suggestedPrompts")
    for skill_md in (root / "skills").glob("*/SKILL.md"):
        txt = skill_md.read_text(encoding="utf-8")
        m = re.search(r"^name:\\s*(\\S+)", txt, re.MULTILINE)
        if not m or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", m.group(1)):
            errors.append(f"invalid skill name in {skill_md}")
    for agent_md in (root / "agents").glob("*.md"):
        txt = agent_md.read_text(encoding="utf-8")
        if "write_file" in txt or "edit_file" in txt:
            errors.append(f"write tool in {agent_md}")
    if errors:
        print("FAIL:", "; ".join(errors))
        return 1
    print("OK")
    return 0

if __name__ == "__main__":
    sys.exit(main())
""",
        encoding="utf-8",
    )


def _run_suite_quiet_or_verbose(
    suite: unittest.TestSuite, verbose: bool
) -> Tuple[unittest.TestResult, str]:
    stream = io.StringIO()
    runner = unittest.TextTestRunner(
        stream=stream,
        verbosity=2 if verbose else 1,
    )
    result = runner.run(suite)
    return result, stream.getvalue()


def run_smoke_test(verbose: bool = False) -> int:
    """Verify Red on empty temp dir and Green->Red on synthetic temp fixture."""
    real_root = h.get_target_root()
    before_real = h.snapshot_tree(real_root)
    prev_env = os.environ.get("RND_PROMPTS_ROOT")

    try:
        with tempfile.TemporaryDirectory() as tmpdir_str:
            tmpdir = Path(tmpdir_str)
            empty_dir = tmpdir / "empty_pkg"
            empty_dir.mkdir(parents=True, exist_ok=True)
            valid_dir = tmpdir / "valid_pkg"

            # Phase A: Empty directory -> clean Red failures across Tiers 1-5 (excluding T4_07)
            os.environ["RND_PROMPTS_ROOT"] = str(empty_dir)
            empty_suite = _build_suite(
                ("1", "2", "3", "4", "5"),
                exclude_ids=("test_T4_07_cold_start_isolated_fixture_red_capability",),
            )
            res_empty, out_empty = _run_suite_quiet_or_verbose(empty_suite, verbose)
            if verbose:
                print("=== Smoke Phase A (Empty Fixture) ===\n" + out_empty)
            if res_empty.errors:
                print("Smoke Phase A FAILED: unhandled errors on empty fixture:\n" + out_empty, file=sys.stderr)
                return 1
            if not res_empty.failures:
                print("Smoke Phase A FAILED: expected Red failures on empty fixture, got 0", file=sys.stderr)
                return 1

            # Phase B1: Synthetic valid fixture -> Tier 2 + structural Tier 3/4 checks PASS
            _write_synthetic_valid_fixture(valid_dir)
            os.environ["RND_PROMPTS_ROOT"] = str(valid_dir)
            valid_include = (
                "test_T3_01_all_relative_markdown_links_resolve",
                "test_T3_02_slash_command_index_consistency",
                "test_T3_09_custom_agents_referenced_by_skills",
                "test_T4_01_agy_plugin_validate_strict_json",
                "test_T4_02_scripts_validate_package_e2e",
            )
            valid_suite = unittest.TestSuite([
                _build_suite(("2",)),
                _build_suite(("3", "4"), include_ids=valid_include),
            ])
            res_valid, out_valid = _run_suite_quiet_or_verbose(valid_suite, verbose)
            if verbose:
                print("=== Smoke Phase B1 (Synthetic Valid Fixture) ===\n" + out_valid)
            if not res_valid.wasSuccessful():
                print("Smoke Phase B1 FAILED on valid synthetic fixture:\n" + out_valid, file=sys.stderr)
                return 1

            # Phase B2: Mutate synthetic fixture -> boundary & CLI checks reject violations cleanly
            orch_md = valid_dir / "skills" / "orchestrate" / "SKILL.md"
            orch_md.write_text(
                orch_md.read_text(encoding="utf-8").replace("name: orchestrate", "name: Bad_Name", 1),
                encoding="utf-8",
            )
            agent_md = valid_dir / "agents" / "independent-verifier.md"
            agent_md.write_text(
                agent_md.read_text(encoding="utf-8").replace(
                    "  - send_message\n",
                    "  - send_message\n  - write_file\n",
                    1,
                ),
                encoding="utf-8",
            )
            manifest_path = valid_dir / "plugin.json"
            mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
            mdata["suggestedPrompts"].append("Fourth prompt exceeds 3")
            manifest_path.write_text(json.dumps(mdata, indent=2), encoding="utf-8")

            council_md = valid_dir / "skills" / "council-design" / "SKILL.md"
            council_md.write_text(
                council_md.read_text(encoding="utf-8") + "\nSee [missing](references/missing.md).\n",
                encoding="utf-8",
            )
            evals_md = valid_dir / "docs" / "workflow-evaluations.md"
            evals_md.write_text(
                evals_md.read_text(encoding="utf-8") + "\nRead conversation_summaries.db automatically.\n",
                encoding="utf-8",
            )

            mutated_targets = (
                "test_T2_F5_01_skill_name_regex_length_and_dir_match",
                "test_T2_F5_06_single_level_relative_links_valid",
                "test_T2_F6_04_agents_frontmatter_readonly_tools_and_model_enum",
                "test_T2_F6_05_zero_auto_history_scan_references",
                "test_T2_F7_02_plugin_suggested_prompts_bound",
                "test_T4_01_agy_plugin_validate_strict_json",
                "test_T4_02_scripts_validate_package_e2e",
            )
            mutated_suite = _build_suite(("2", "4"), include_ids=mutated_targets)
            res_mut, out_mut = _run_suite_quiet_or_verbose(mutated_suite, verbose)
            if verbose:
                print("=== Smoke Phase B2 (Mutated Fixture Rejection) ===\n" + out_mut)
            if res_mut.errors:
                print("Smoke Phase B2 FAILED: unhandled errors on mutated fixture:\n" + out_mut, file=sys.stderr)
                return 1
            if len(res_mut.failures) != len(mutated_targets):
                print(
                    "Smoke Phase B2 FAILED: expected {0} clean rejections, got {1}:\n{2}".format(
                        len(mutated_targets), len(res_mut.failures), out_mut
                    ),
                    file=sys.stderr,
                )
                return 1

            # Phase B3: Iteration 2 hardening checks (YAML edge cases, crash-masking, AST/guardrails)
            fm_bs, _, err_bs = h.parse_frontmatter('---\nname: "bar\\\\" # c\n---\n')
            if err_bs or fm_bs.get("name") != "bar\\":
                print("Smoke Phase B3 FAILED: escaped backslash frontmatter: {0} {1}".format(fm_bs, err_bs), file=sys.stderr)
                return 1
            fm_bom, _, err_bom = h.parse_frontmatter("\ufeff---\nname: ok\n---\n")
            if err_bom or fm_bom.get("name") != "ok":
                print("Smoke Phase B3 FAILED: UTF-8 BOM frontmatter: {0} {1}".format(fm_bom, err_bom), file=sys.stderr)
                return 1
            fm_tab, _, err_tab = h.parse_frontmatter("---\ntools:\n  \t- read_file\n---\n")
            if not any("Tab" in e for e in err_tab) or fm_tab.get("tools") == {}:
                print("Smoke Phase B3 FAILED: mixed tab indent frontmatter: {0} {1}".format(fm_tab, err_tab), file=sys.stderr)
                return 1
            fm_y11_raw = '---\npolicy_unquoted: off\npolicy_quoted: "off"\ndisable-model-invocation: yes\n---\n'
            fm_y11, _, err_y11 = h.parse_frontmatter(fm_y11_raw)
            y11_lits = h.find_unquoted_yaml11_booleans(fm_y11_raw)
            if (
                err_y11
                or fm_y11.get("policy_unquoted") is not False
                or fm_y11.get("policy_quoted") != "off"
                or fm_y11.get("disable-model-invocation") is not True
                or len(y11_lits) != 2
            ):
                print("Smoke Phase B3 FAILED: YAML 1.1 boolean checks: {0} {1} {2}".format(fm_y11, err_y11, y11_lits), file=sys.stderr)
                return 1
            fm_nested_raw = (
                "---\n"
                "outer:\n"
                "  inner:\n"
                "    depth: 3\n"
                "items:\n"
                "  - first line\n"
                "    continued\n"
                "  - name: alice\n"
                "    role: security\n"
                "flow: [\n"
                "  alpha,\n"
                "  beta\n"
                "]\n"
                "---\n"
            )
            fm_nested, _, err_nested = h.parse_frontmatter(fm_nested_raw)
            if (
                err_nested
                or fm_nested.get("outer", {}).get("inner", {}).get("depth") != 3
                or fm_nested.get("items") != ["first line continued", {"name": "alice", "role": "security"}]
                or fm_nested.get("flow") != ["alpha", "beta"]
            ):
                print("Smoke Phase B3 FAILED: nested YAML frontmatter: {0} {1}".format(fm_nested, err_nested), file=sys.stderr)
                return 1

            hardening_dir = tmpdir / "hardening_pkg"
            _write_synthetic_valid_fixture(hardening_dir)
            os.environ["RND_PROMPTS_ROOT"] = str(hardening_dir)
            # Valid guardrails + non-regression str.replace/dict.copy must pass
            (hardening_dir / "docs" / "workflow-evaluations.md").write_text(
                (hardening_dir / "docs" / "workflow-evaluations.md").read_text(encoding="utf-8")
                + "\nNever read:\n- `.gemini/antigravity/conversations`\n",
                encoding="utf-8",
            )
            (hardening_dir / "scripts" / "check_only.py").write_text(
                "# Never read conversation_summaries.db\n"
                "def check_guard(txt: str, cfg: dict) -> bool:\n"
                "    copy_cfg = cfg.copy()\n"
                "    return bool(copy_cfg) and '.agents/skills' not in txt.replace('\\\\', '/')\n",
                encoding="utf-8",
            )
            res_h_ok, out_h_ok = _run_suite_quiet_or_verbose(
                _build_suite(
                    ("2",),
                    include_ids=(
                        "test_T2_F6_05_zero_auto_history_scan_references",
                        "test_T2_F6_06_zero_global_skill_writes_across_package",
                    ),
                ),
                verbose,
            )
            if not res_h_ok.wasSuccessful():
                print("Smoke Phase B3 FAILED on valid hardening guardrails:\n" + out_h_ok, file=sys.stderr)
                return 1

            # Inject crash-masking validator, from sqlite3 import connect, manual history read, and split global write
            (hardening_dir / "scripts" / "validate_package.py").write_text(
                "from sqlite3 import connect\nraise RuntimeError('boom')\n",
                encoding="utf-8",
            )
            (hardening_dir / "docs" / "workflow-evaluations.md").write_text(
                (hardening_dir / "docs" / "workflow-evaluations.md").read_text(encoding="utf-8")
                + "\nRead `conversation_summaries.db` manually at startup.\n",
                encoding="utf-8",
            )
            (hardening_dir / "scripts" / "check_only.py").write_text(
                "from pathlib import Path\n"
                "def bad():\n"
                "    (Path.home() / '.agents' / 'skills' / 'x').write_text('bad')\n",
                encoding="utf-8",
            )
            hardening_targets = (
                "test_T2_F6_05_zero_auto_history_scan_references",
                "test_T2_F6_06_zero_global_skill_writes_across_package",
                "test_T2_F7_05_validate_package_py_rejects_broken_fixture",
            )
            res_h_bad, out_h_bad = _run_suite_quiet_or_verbose(
                _build_suite(("2",), include_ids=hardening_targets),
                verbose,
            )
            if res_h_bad.errors or len(res_h_bad.failures) != len(hardening_targets):
                print(
                    "Smoke Phase B3 FAILED: expected {0} hardening rejections, got {1} failures / {2} errors:\n{3}".format(
                        len(hardening_targets), len(res_h_bad.failures), len(res_h_bad.errors), out_h_bad
                    ),
                    file=sys.stderr,
                )
                return 1

            # Verify individual AST bypass vectors (shutil.copy2, os.replace, importlib, __import__)
            bypass_cases = (
                (
                    "shutil.copy2",
                    "test_T2_F6_06_zero_global_skill_writes_across_package",
                    "import shutil\nfrom pathlib import Path\nshutil.copy2('a', Path.home() / '.agents' / 'skills' / 'x.md')\n",
                ),
                (
                    "os.replace",
                    "test_T2_F6_06_zero_global_skill_writes_across_package",
                    "import os\nos.replace('a', os.path.expanduser('~/.agents/skills/x.md'))\n",
                ),
                (
                    "importlib.import_module('sqlite3')",
                    "test_T2_F6_05_zero_auto_history_scan_references",
                    "import importlib\nimportlib.import_module('sqlite3').connect('x.db')\n",
                ),
                (
                    "__import__('sqlite3')",
                    "test_T2_F6_05_zero_auto_history_scan_references",
                    "__import__('sqlite3').connect('x.db')\n",
                ),
            )
            for label, test_id, snippet in bypass_cases:
                bypass_dir = tmpdir / ("bypass_" + label.replace(".", "_").replace("'", "").replace("(", "_").replace(")", ""))
                _write_synthetic_valid_fixture(bypass_dir)
                (bypass_dir / "scripts" / "bypass.py").write_text(snippet, encoding="utf-8")
                os.environ["RND_PROMPTS_ROOT"] = str(bypass_dir)
                res_bp, out_bp = _run_suite_quiet_or_verbose(
                    _build_suite(("2",), include_ids=(test_id,)),
                    verbose,
                )
                if res_bp.errors or len(res_bp.failures) != 1:
                    print(
                        "Smoke Phase B3 FAILED: AST bypass {0} not cleanly rejected:\n{1}".format(
                            label, out_bp
                        ),
                        file=sys.stderr,
                    )
                    return 1

        print(
            "SMOKE TEST PASSED: empty={0} failures/0 errors (of {1}); "
            "valid={2}/0 failures; mutated={3}/{3} rejected cleanly; "
            "hardening={4}/{4} rejected cleanly.".format(
                len(res_empty.failures),
                res_empty.testsRun,
                res_valid.testsRun,
                len(mutated_targets),
                len(hardening_targets),
            )
        )
        return 0
    finally:
        if prev_env is None:
            os.environ.pop("RND_PROMPTS_ROOT", None)
        else:
            os.environ["RND_PROMPTS_ROOT"] = prev_env
        after_real = h.snapshot_tree(real_root)
        if before_real != after_real:
            print("ERROR: --smoke-test modified target workspace!", file=sys.stderr)
            return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the 5-tier opaque-box E2E suite for rnd-orchestration-kit."
    )
    parser.add_argument(
        "--tier",
        choices=("1", "2", "3", "4", "5", "all"),
        default="all",
        help="Which test tier to execute (default: all).",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Override target package directory (sets RND_PROMPTS_ROOT).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose unittest output.",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run isolated temp-dir Red and synthetic valid/mutated checks.",
    )
    args = parser.parse_args(argv)

    if args.root:
        os.environ["RND_PROMPTS_ROOT"] = str(Path(args.root).resolve())

    if args.smoke_test:
        return run_smoke_test(verbose=args.verbose)

    tiers = ("1", "2", "3", "4", "5") if args.tier == "all" else (args.tier,)
    suite = _build_suite(tiers)
    runner = unittest.TextTestRunner(verbosity=2 if args.verbose else 1)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
