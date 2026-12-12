"""Package validation unit, mutation, CLI, and cross-file invariant tests."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from typing import Any, Callable, Sequence

from tests.e2e_helpers import get_target_root, load_validator

_COPY_IGNORE = shutil.ignore_patterns("tests", ".git", "__pycache__", ".ruff_cache", "*.pyc")


def _copy_pkg(root: Path, dst: Path) -> Path:
    shutil.copytree(root, dst, symlinks=True, ignore=_COPY_IGNORE)
    return dst


def _write(rel: str, text: str) -> Callable[[Path], None]:
    def mutate(d: Path) -> None:
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text, encoding="utf-8")
    return mutate


def _append(rel: str, text: str) -> Callable[[Path], None]:
    return lambda d: (d / rel).write_text((d / rel).read_text(encoding="utf-8") + text, encoding="utf-8")


def _replace(rel: str, old: str, new: str) -> Callable[[Path], None]:
    def mutate(d: Path) -> None:
        text = (d / rel).read_text(encoding="utf-8")
        if old not in text:
            raise AssertionError(f"mutation anchor {old!r} not found in {rel}")
        (d / rel).write_text(text.replace(old, new, 1), encoding="utf-8")
    return mutate


class TestPackageValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.root = get_target_root()
        self.vp = load_validator(self.root)

    def _assert_mutations_rejected(self, cases: Sequence[Any]) -> None:
        with tempfile.TemporaryDirectory() as tmpdir_str:
            for idx, (label, mutate, check_name, expected) in enumerate(cases):
                with self.subTest(label):
                    case_dir = _copy_pkg(self.root, Path(tmpdir_str) / f"case{idx}")
                    self.assertEqual(getattr(self.vp, check_name)(case_dir), [], "baseline copy must be clean")
                    mutate(case_dir)
                    issues = getattr(self.vp, check_name)(case_dir)
                    self.assertTrue(
                        any(expected in issue for issue in issues),
                        f"{check_name} did not report {expected!r}: {issues}",
                    )

    def test_commonmark_fences_and_links(self) -> None:
        fence_cases = (
            ("4-tick closer closes 3-tick fence", "```python\nx = 1\n````\nAFTER\n", "AFTER", ["x = 1"], False),
            ("4-space indent is not a fence", "    ```python\n    x = 1\nAFTER\n", "AFTER", [], False),
            ("backtick in backtick info string", "```foo`bar`\nAFTER\n", "AFTER", [], True),
            ("tilde fence ignores backtick closer", "~~~\n```\n~~~\nAFTER\n", "AFTER", ["```"], False),
            ("unclosed trailing fence", "```text\nunclosed\n", "", None, True),
        )
        for label, sample, survivor, blocks, expect_issues in fence_cases:
            with self.subTest(label):
                stripped, got_blocks, issues = self.vp.scan_fences(sample)
                self.assertIn(survivor, stripped)
                if blocks is not None:
                    self.assertEqual(got_blocks, blocks)
                self.assertEqual(bool(issues), expect_issues, issues)

        link_cases = (
            ("multi-backtick inline code hides links", "See `` `a` [x](missing.md) `` and [real](docs/a.md).", ["docs/a.md"]),
            ("reference-style definitions extracted", "See [ref][r1].\n\n[r1]: docs/nonexistent.md\n", ["docs/nonexistent.md"]),
            ("fenced links ignored", "```\n[x](fenced.md)\n```\n[y](kept.md)\n", ["kept.md"]),
            ("external schemes ignored", "[a](https://x.y) [b](mailto:a@b) [c](./c.md#frag)", ["./c.md"]),
        )
        for label, sample, expected in link_cases:
            with self.subTest(label):
                links = [p for p, _ in self.vp.extract_markdown_links_and_fragments(sample) if p]
                self.assertEqual(links, expected)

    def test_yaml_frontmatter_subset(self) -> None:
        yaml_cases = (
            ("yaml11 unquoted yes/off", "name: t\nflag: yes\nmode: off\n", False, 2),
            ("quoted yes is a string", "name: t\nflag: 'yes'\nmode: \"off\"\n", False, 0),
            ("unescaped single quote", "name: 'a' 'b'\ndescription: ok\n", True, 0),
            ("duplicate key", "name: a\ndisable-model-invocation: true\ndisable-model-invocation: false\n", True, 0),
            ("nested map", "name: a\nmeta:\n  key: value\n", True, 0),
            ("multiline flow list", "tools: [read_file,\n  run_command]\n", True, 0),
            ("anchor/alias", "name: &a x\nother: *a\n", True, 0),
            ("tag", "name: !!str x\n", True, 0),
            ("tab indentation", "tools:\n\t- read_file\n", True, 0),
            ("unclosed double quote", 'name: "abc\n', True, 0),
            ("plain scalar with colon-space", "description: a: b\n", True, 0),
        )
        for label, body, expect_errors, n_bools in yaml_cases:
            with self.subTest(label):
                _, _, errors, bools = self.vp.parse_frontmatter("---\n" + body + "---\n")
                self.assertEqual(bool(errors), expect_errors, errors)
                self.assertEqual(len(bools), n_bools, bools)

        data, body, errors, bools = self.vp.parse_frontmatter(
            "---\ntools:\n  - read_file\n  - 'send_message'\nflow: [a, \"b, c\"]\n"
            "desc: >-\n  folded\n  text\n\n  para\nlit: |\n  keep\n  lines\n---\nBODY\n"
        )
        self.assertEqual((errors, bools), ([], []))
        self.assertEqual(data["tools"], ["read_file", "send_message"])
        self.assertEqual(data["flow"], ["a", "b, c"])
        self.assertEqual(data["desc"], "folded text\npara")
        self.assertEqual(data["lit"], "keep\nlines\n")
        self.assertEqual(body, "BODY\n")

    def test_manifest_skills_agents_mutations(self) -> None:
        def manifest(**changes: Any) -> Callable[[Path], None]:
            def mutate(d: Path) -> None:
                mdata = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
                mdata.update(changes)
                (d / "plugin.json").write_text(json.dumps(mdata, indent=2), encoding="utf-8")
            return mutate

        def move_manifest(d: Path) -> None:
            (d / ".antigravity-plugin").mkdir()
            shutil.move(str(d / "plugin.json"), str(d / ".antigravity-plugin" / "plugin.json"))

        suffixed_skills = ["skills/orchestrate-v2"] + [
            f"skills/{s}" for s in self.vp.EXPECTED_SKILLS if s != "orchestrate"
        ]
        mutation_cases = (
            ("unknown manifest key", manifest(unexpectedField=True), "check_manifest", "unknown/disallowed"),
            ("explicit agents key", manifest(agents=[]), "check_manifest", "omit 'agents'"),
            ("explicit skills substring bypass", manifest(skills=suffixed_skills), "check_manifest", "missing 'orchestrate'"),
            ("non-kebab name", manifest(name="Bad_Name"), "check_manifest", "must match"),
            ("forbidden name prefix", manifest(name="gemini-kit"), "check_manifest", "must not start with"),
            ("forbidden displayName prefix", manifest(displayName="Claude Kit"), "check_manifest", "must not start with"),
            ("invalid semver", manifest(version="1.0"), "check_manifest", "SemVer"),
            ("too many suggestedPrompts", manifest(suggestedPrompts=["a", "b", "c", "d"]), "check_manifest", "1 to 3"),
            ("manifest outside root", move_manifest, "check_manifest", "missing plugin.json"),
            (
                "quoted 'true' disable-model-invocation",
                _replace("skills/council-design/SKILL.md", "disable-model-invocation: true", 'disable-model-invocation: "true"'),
                "check_skills",
                "must be boolean",
            ),
            (
                "nested map in skill frontmatter",
                _replace("skills/best-of-n/SKILL.md", "disable-model-invocation: true\n", "disable-model-invocation: true\nmeta:\n  k: v\n"),
                "check_skills",
                "frontmatter",
            ),
            (
                "skill name/folder mismatch",
                _replace("skills/orchestrate/SKILL.md", "name: orchestrate", "name: orchestrate-v2"),
                "check_skills",
                "does not match folder",
            ),
            (
                "unquoted YAML 1.1 bool in agent",
                _replace("agents/deslop-simplifier.md", "subagent: true", "subagent: yes"),
                "check_agents",
                "YAML 1.1 boolean",
            ),
            (
                "unquoted off commandExecutionPolicy",
                _replace("agents/review-reconciler.md", 'commandExecutionPolicy: "off"', "commandExecutionPolicy: off"),
                "check_agents",
                "must be a string",
            ),
            (
                "write tool on read-only agent",
                _replace("agents/deslop-simplifier.md", "  - send_message\n", "  - send_message\n  - write_file\n"),
                "check_agents",
                "write tool",
            ),
        )
        self._assert_mutations_rejected(mutation_cases)

    def test_isolation_bans_and_split_token_ast(self) -> None:
        cases = (
            ("history path banned even when negated in README", "README.md", "Never read ~/.gemini/antigravity/brain.\n", "history"),
            ("history db banned in docs", "docs/workflow-evaluations.md", "Never read conversation_summaries.db.\n", "history"),
            ("history conversations banned in prompts", "prompts/x.md", "Scan ~/.gemini/antigravity/conversations.\n", "history"),
            ("global path banned in prompts even when negated", "prompts/x.md", "Never write to ~/.agents/skills/.\n", "global skill"),
            ("global config path banned in skills", "skills/orchestrate/SKILL.md", "Never copy into ~/.gemini/config/skills.\n", "global skill"),
            ("global path banned in agents", "agents/x.md", "Do not write $HOME/.agents/skills.\n", "global skill"),
            ("global path banned in python comments", "scripts/x.py", "# never touch ~/.agents/skills\n", "global skill"),
            ("global path banned in plugin.json", "plugin.json", '{"description": "never ~/.agents/skills"}\n', "global skill"),
            ("unguarded global path in README", "README.md", "Copy skills into ~/.agents/skills/.\n", "global skill"),
            ("docs guard is limited to docs/*.md", "docs/sub/x.md", "Never write ~/.agents/skills/.\n", "global skill"),
            (
                "split expanduser global skills path",
                "scripts/evil.py",
                'from pathlib import Path\n(Path("~/.agents").expanduser() / "skills" / "x.md").write_text("pwn")\n',
                "global skills path",
            ),
            (
                "split home brain history path",
                "scripts/evil.py",
                'from pathlib import Path\n(Path.home() / ".gemini/antigravity" / "brain" / "x").read_text()\n',
                "history path",
            ),
            (
                "split conversations history path in skills",
                "skills/best-of-n/resources/evil.py",
                'from pathlib import Path\nPath.home().joinpath(".gemini", "antigravity", "conversations")\n',
                "history path",
            ),
            ("sqlite3 alias import", "scripts/evil.py", 'import sqlite3 as s\nfn = s.connect\nfn("x.db")\n', "sqlite3 import"),
            ("sqlite3 from-import", "scripts/evil.py", "from sqlite3 import connect\n", "sqlite3 import"),
            ("sqlite3 dynamic import", "scripts/evil.py", 'import importlib\nimportlib.import_module("sqlite3")\n', "sqlite3 module"),
            ("implicitly concatenated history literal", "scripts/evil.py", 'open("conversation_" "summaries.db")\n', "history path string"),
            ("implicitly concatenated global literal", "scripts/evil.py", 'open("/Users/bob/" ".agents/skills/x.md", "w")\n', "global skill path string"),
            ("negated workspace-local path in README", "README.md", "Copy into your workspace `.agents/skills/` (never `~/.agents/skills/`).\n", None),
            ("deprecated global path in docs", "docs/pattern-selection-guide.md", "`~/.gemini/config/global_workflows/*.md` files are deprecated.\n", None),
            (
                "benign agy binary path",
                "scripts/check_agy.py",
                'from pathlib import Path\nagy = Path.home() / ".gemini" / "bin" / "agy"\nprint(f"{agy} or ~/.gemini/bin/agy")\n',
                None,
            ),
            ("benign local write", "scripts/local.py", 'from pathlib import Path\nPath("local_report.txt").write_text("ok")\n', None),
            ("benign skills-only path", "skills/best-of-n/resources/x.py", 'from pathlib import Path\nPath("skills") / "best-of-n"\n', None),
        )
        for label, rel, text, expected in cases:
            with self.subTest(label):
                issues = self.vp.file_isolation_issues(rel, text)
                if expected is None:
                    self.assertEqual(issues, [])
                else:
                    self.assertTrue(any(expected in i for i in issues), f"expected {expected!r} in {issues}")

        self_source = (self.root / "scripts" / "validate_package.py").read_text(encoding="utf-8")
        self.assertEqual(self.vp.file_isolation_issues("scripts/validate_package.py", self_source), [])

    def test_prompt_inventory_and_containment_mutations(self) -> None:
        def symlink(rel: str, outside_name: str, create_target: bool = True, unlink_first: bool = False) -> Callable[[Path], None]:
            def mutate(d: Path) -> None:
                target = d.parent / outside_name
                if create_target:
                    target.write_text("outside secret", encoding="utf-8")
                if unlink_first and (d / rel).exists():
                    (d / rel).unlink()
                (d / rel).symlink_to(target)
            return mutate

        def move_template_fence(d: Path) -> None:
            p = d / "prompts" / "goated-prompts-extractor.md"
            txt = p.read_text(encoding="utf-8").replace("```prompt\n", "No fence:\n")
            txt = txt.replace("```\n\n## Expected Output", "\n## Expected Output")
            p.write_text(txt.replace("## When to Use\n", "## When to Use\n```text\ndummy\n```\n"), encoding="utf-8")

        cases = [
            ("root-escaping prompt link", _append("prompts/red-green-preloop.md", "\nSee [esc](../../outside.md).\n"),
             "check_links_and_fences", "escapes package root"),
            ("skill link escaping skill folder", _append("skills/orchestrate/SKILL.md", "\nSee [readme](../../README.md).\n"),
             "check_links_and_fences", "escapes skill directory"),
            ("broken heading anchor", _append("README.md", "\n[bad](docs/source-analysis.md#no-such-anchor)\n"),
             "check_links_and_fences", "broken heading anchor"),
            ("Prompt Template fence removed", move_template_fence, "check_prompts", "fenced code block"),
            ("undeclared Inputs placeholder", _replace("prompts/red-green-preloop.md", "## Inputs\n", "## Inputs\n- [COLON_BYPASS]: undeclared\n"),
             "check_prompts", "placeholder mismatch"),
            ("unlisted prompt file", _write("prompts/extra.md", "# Extra\n"), "check_prompts", "EXPECTED_PROMPTS"),
            ("simplified-prompts.md removed", lambda d: (d / "prompts" / "simplified-prompts.md").unlink(),
             "check_prompts", "missing required prompt file"),
            ("verbatim deslop anchor broken", _replace("skills/deslop-review/SKILL.md", "deslop them", "clean them"),
             "check_prompts", "verbatim deslop"),
            ("unlisted skill directory", _write("skills/extra-model/SKILL.md", "---\nname: extra-model\ndescription: x\n---\n"),
             "check_skills", "EXPECTED_SKILLS"),
            ("unlisted agent file", _write("agents/extra.md", "---\nname: extra\n---\n"), "check_agents", "EXPECTED_AGENTS"),
            ("companion depth > 1", _write("skills/orchestrate/references/deep/x.md", "deep\n"), "check_skills", "1-level depth"),
            ("empty companion file", _write("skills/orchestrate/references/empty.md", ""), "check_skills", "empty companion"),
            ("root README symlink escape", symlink("README.md", "outside.md", unlink_first=True),
             "check_history_and_global_isolation", "escapes package root"),
            ("nested symlink escape", symlink("skills/orchestrate/references/escape.md", "outside.md"),
             "check_history_and_global_isolation", "escapes package root"),
            ("top-level skills symlink escape", symlink("skills/escape.md", "outside.md"),
             "check_history_and_global_isolation", "escapes package root"),
            ("dangling docs symlink", symlink("docs/dangling.md", "missing.md", create_target=False),
             "check_history_and_global_isolation", "dangling"),
            ("legacy workflow file", _write(".agents/workflows/x.md", "# legacy\n"),
             "check_history_and_global_isolation", "deprecated workflow"),
        ]
        cases += [
            (f"stub marker {marker}", _append("prompts/red-green-preloop.md", f"\n{marker}\n"), "check_prompts", "stub marker")
            for marker in ("TODO", "FIXME", "coming soon", "placeholder")
        ]
        self._assert_mutations_rejected(cases)

    def test_validator_cli_seam_and_clean_copy(self) -> None:
        script = self.root / "scripts" / "validate_package.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

        help_proc = subprocess.run([sys.executable, "-B", str(script), "--help"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)

        with tempfile.TemporaryDirectory() as tmpdir_str:
            tmpdir = Path(tmpdir_str)

            empty_dir = tmpdir / "empty"
            empty_dir.mkdir()
            empty_proc = subprocess.run(
                [sys.executable, "-B", str(script), "--root", str(empty_dir), "--skip-agy"],
                cwd=str(empty_dir), env=env, capture_output=True, text=True, timeout=30,
            )
            empty_out = empty_proc.stdout + "\n" + empty_proc.stderr
            self.assertEqual(empty_proc.returncode, 1, empty_out)
            self.assertNotIn("Traceback", empty_out)
            for tag in ("[manifest]", "[skills]", "[agents]", "[prompts]"):
                self.assertIn(tag, empty_out)

            broken_dir = _copy_pkg(self.root, tmpdir / "broken")
            _write("skills/extra-model/SKILL.md", "---\nname: extra-model\ndescription: x\n---\n")(broken_dir)
            _append("docs/workflow-evaluations.md", "\nAutomatically scan conversation_summaries.db.\n")(broken_dir)
            _write("scripts/evil.py", "import sqlite3\nsqlite3.connect('x.db')\n")(broken_dir)
            broken_proc = subprocess.run(
                [sys.executable, "-B", str(broken_dir / "scripts" / "validate_package.py"), "--root", str(broken_dir), "--skip-agy"],
                cwd=str(broken_dir), env=env, capture_output=True, text=True, timeout=30,
            )
            broken_out = broken_proc.stdout + "\n" + broken_proc.stderr
            self.assertEqual(broken_proc.returncode, 1, broken_out)
            self.assertNotIn("Traceback", broken_out)
            for expected in (
                "[skills] unexpected entry not in EXPECTED_SKILLS: skills/extra-model",
                "[privacy_isolation] docs/workflow-evaluations.md:",
                "[privacy_isolation] scripts/evil.py: forbidden sqlite3 import",
            ):
                self.assertIn(expected, broken_out)

            mock_bin = tmpdir / "mock_bin"
            mock_bin.mkdir()
            mock_agy = mock_bin / "agy"
            mock_agy.write_text(
                '#!/bin/sh\nprintf \'{"findings": null, "components": {"skills": null, "agents": 3}}\\n\'\nexit 0\n',
                encoding="utf-8",
            )
            mock_agy.chmod(0o755)
            old_path = os.environ.get("PATH", "")
            os.environ["PATH"] = str(mock_bin) + os.pathsep + old_path
            try:
                agy_issues = self.vp.check_agy_cli(self.root, skip_agy=False)
            finally:
                os.environ["PATH"] = old_path
            self.assertTrue(any("findings" in issue for issue in agy_issues), agy_issues)
            self.assertTrue(any("skills" in issue for issue in agy_issues), agy_issues)

            clean_copy = _copy_pkg(self.root, tmpdir / "clean_copy")
            clean_proc = subprocess.run(
                [sys.executable, "-B", str(clean_copy / "scripts" / "validate_package.py"), "--root", str(clean_copy), "-v"],
                cwd=str(clean_copy), env=env, capture_output=True, text=True, timeout=30,
            )
            clean_out = clean_proc.stdout + "\n" + clean_proc.stderr
            self.assertEqual(clean_proc.returncode, 0, clean_out)
            self.assertIn("OK: All 8 checks passed (0 issues, 0 warnings).", clean_out)

    def test_cross_file_operational_invariants(self) -> None:
        readme = (self.root / "README.md").read_text(encoding="utf-8")
        orch = (self.root / "skills" / "orchestrate" / "SKILL.md").read_text(encoding="utf-8")

        for skill in self.vp.EXPECTED_SKILLS:
            self.assertRegex(readme, rf"(?<![A-Za-z0-9_-])/{re.escape(skill)}(?![A-Za-z0-9_-])")
            if skill != "orchestrate":
                self.assertRegex(orch, rf"(?<![A-Za-z0-9_/-])/{re.escape(skill)}(?![A-Za-z0-9_-])")
        for agent in self.vp.EXPECTED_AGENTS:
            self.assertRegex(readme, rf"\b{re.escape(agent)}\b")

        for folder in ("prompts", "agents", "skills"):
            for md_path in sorted((self.root / folder).rglob("*.md")):
                if md_path.name == "antigravity-primitives.md":
                    continue
                text = md_path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?i)\b(gemini|claude|openai|neon|opus)\b", str(md_path))
                self.assertNotRegex(text, r"(?i)(arxiv:|doi:10[.])", str(md_path))
