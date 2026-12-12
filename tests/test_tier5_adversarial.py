"""Tier 5: Adversarial hardening probes (fast, in-process, table-driven; one CLI seam check)."""

import ast
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Set

try:
    from tests import e2e_helpers as h
except ImportError:
    import e2e_helpers as h

_COPY_IGNORE = shutil.ignore_patterns("tests", ".git", "__pycache__", ".ruff_cache", "*.pyc")


def _load_validate_package_module(root: Path) -> types.ModuleType:
    """Load scripts/validate_package.py in-memory without generating __pycache__."""
    script_path = root / "scripts" / "validate_package.py"
    if not script_path.is_file():
        raise AssertionError("Missing required file: {0}".format(script_path))
    source = script_path.read_text(encoding="utf-8")
    mod = types.ModuleType("validate_package_mem")
    mod.__file__ = str(script_path)
    exec(compile(source, str(script_path), "exec"), mod.__dict__)
    return mod


def _load_best_of_n_module(py_path: Path) -> types.ModuleType:
    """Compile and load best_of_n_workflow.py definitions without running top-level await."""
    raw = py_path.read_text(encoding="utf-8")
    compile(raw, str(py_path), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    tree = ast.parse(raw, filename=str(py_path))
    filtered_body = [
        stmt
        for stmt in tree.body
        if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Await))
    ]
    mod_tree = ast.Module(body=filtered_body, type_ignores=[])
    ast.fix_missing_locations(mod_tree)
    mod = types.ModuleType("best_of_n_workflow_mem")
    mod.__file__ = str(py_path)
    exec(compile(mod_tree, str(py_path), "exec"), mod.__dict__)
    return mod


def _collect_unused_imports(py_path: Path) -> List[str]:
    """Detect unused imported names in a Python file via AST."""
    source = py_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_path))
    imported: Dict[str, int] = {}
    used_names: Set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    imported.setdefault(alias.asname, node.lineno)
                else:
                    imported.setdefault(alias.name.split(".")[0], node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound = alias.asname or alias.name
                imported.setdefault(bound, node.lineno)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Load, ast.Del)):
            used_names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            used_names.add(node.value.id)

    unused: List[str] = []
    for name, lineno in sorted(imported.items(), key=lambda item: item[1]):
        if name not in used_names:
            unused.append("{0}:{1} unused import '{2}'".format(py_path.name, lineno, name))
    return unused


def _copy_pkg(root: Path, dst: Path) -> Path:
    """Copy the package (without tests/ and VCS/cache clutter) to dst and return dst."""
    shutil.copytree(root, dst, symlinks=True, ignore=_COPY_IGNORE)
    return dst


def _write(rel: str, text: str) -> Callable[[Path], None]:
    """Mutation: create/overwrite rel with text."""
    def mutate(d: Path) -> None:
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text, encoding="utf-8")
    return mutate


def _append(rel: str, text: str) -> Callable[[Path], None]:
    """Mutation: append text to rel."""
    return lambda d: (d / rel).write_text((d / rel).read_text(encoding="utf-8") + text, encoding="utf-8")


def _replace(rel: str, old: str, new: str) -> Callable[[Path], None]:
    """Mutation: replace the first occurrence of old with new in rel (fails loudly if old is absent)."""
    def mutate(d: Path) -> None:
        text = (d / rel).read_text(encoding="utf-8")
        if old not in text:
            raise AssertionError("mutation anchor {0!r} not found in {1}".format(old, rel))
        (d / rel).write_text(text.replace(old, new, 1), encoding="utf-8")
    return mutate


class TestTier5AdversarialHardening(unittest.TestCase):
    """Adversarial probes covering CommonMark, YAML, isolation, containment, Best-of-N, and hygiene."""

    def test_T5_01_commonmark_fence_and_inline_code_edge_cases(self) -> None:
        root = h.get_target_root()
        vp = _load_validate_package_module(root)
        fence_cases = (
            # (label, sample, text that must survive stripping, expected blocks, expect fence issues)
            ("4-tick closer closes 3-tick fence", "```python\nx = 1\n````\nAFTER\n", "AFTER", ["x = 1"], False),
            ("4-space indent is not a fence", "    ```python\n    x = 1\nAFTER\n", "AFTER", [], False),
            ("backtick in backtick info string", "```foo`bar`\nAFTER\n", "AFTER", [], True),
            ("tilde fence ignores backtick closer", "~~~\n```\n~~~\nAFTER\n", "AFTER", ["```"], False),
            ("unclosed trailing fence", "```text\nunclosed\n", "", None, True),
        )
        for label, sample, survivor, blocks, expect_issues in fence_cases:
            with self.subTest(label):
                stripped, got_blocks, issues = vp.scan_fences(sample)
                self.assertIn(survivor, stripped)
                if blocks is not None:
                    self.assertEqual(got_blocks, blocks)
                self.assertEqual(bool(issues), expect_issues, issues)

        md_files = h.collect_package_markdown_files(root)
        self.assertGreater(len(md_files), 0)
        for md_file in md_files:
            with self.subTest(md_file=str(md_file.relative_to(root))):
                self.assertEqual(vp.scan_fences(h.require_file_text(self, md_file))[2], [])

        link_cases = (
            ("multi-backtick inline code hides links", "See `` `a` [x](missing.md) `` and [real](docs/a.md).", ["docs/a.md"]),
            ("reference-style definitions extracted", "See [ref][r1].\n\n[r1]: docs/nonexistent.md\n", ["docs/nonexistent.md"]),
            ("fenced links ignored", "```\n[x](fenced.md)\n```\n[y](kept.md)\n", ["kept.md"]),
            ("external schemes ignored", "[a](https://x.y) [b](mailto:a@b) [c](./c.md#frag)", ["./c.md"]),
        )
        for label, sample, expected in link_cases:
            with self.subTest(label):
                links = [p for p, _ in vp.extract_markdown_links_and_fragments(sample) if p]
                self.assertEqual(links, expected)

    def test_T5_02_yaml11_and_manifest_adversarial_mutations(self) -> None:
        root = h.get_target_root()
        h.require_plugin_root(self, root)
        h.require_skills_dir(self, root)
        vp = _load_validate_package_module(root)

        yaml_cases = (
            # (label, frontmatter body, expect parse errors, expected YAML 1.1 bool warnings)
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
                _, _, errors, bools = vp.parse_yaml_frontmatter_with_bool_warnings("---\n" + body + "---\n")
                self.assertEqual(bool(errors), expect_errors, errors)
                self.assertEqual(len(bools), n_bools, bools)

        data, _, errors = vp.parse_yaml_frontmatter(
            "---\ntools:\n  - read_file\n  - 'send_message'\nflow: [a, \"b, c\"]\n"
            "desc: >-\n  folded\n  text\n\n  para\nlit: |\n  keep\n  lines\n---\nBODY\n"
        )
        self.assertEqual(errors, [])
        self.assertEqual(data["tools"], ["read_file", "send_message"])
        self.assertEqual(data["flow"], ["a", "b, c"])
        self.assertEqual(data["desc"], "folded text\npara")
        self.assertEqual(data["lit"], "keep\nlines\n")

        def manifest(**changes: Any) -> Callable[[Path], None]:
            def mutate(d: Path) -> None:
                mdata = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
                mdata.update(changes)
                (d / "plugin.json").write_text(json.dumps(mdata, indent=2), encoding="utf-8")
            return mutate

        def move_manifest(d: Path) -> None:
            (d / ".antigravity-plugin").mkdir()
            shutil.move(str(d / "plugin.json"), str(d / ".antigravity-plugin" / "plugin.json"))

        mutation_cases = (
            ("unknown manifest key", manifest(unexpectedField=True), "check_manifest", "unknown/disallowed"),
            ("explicit agents key", manifest(agents=[]), "check_manifest", "omit 'agents'"),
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
        self._assert_mutations_rejected(vp, root, mutation_cases)

    def _assert_mutations_rejected(
        self, vp: types.ModuleType, root: Path, cases: Sequence[Any]
    ) -> None:
        """Apply each mutation to a fresh package copy and assert the named check reports it."""
        with tempfile.TemporaryDirectory() as tmpdir_str:
            for idx, (label, mutate, check_name, expected) in enumerate(cases):
                with self.subTest(label):
                    case_dir = _copy_pkg(root, Path(tmpdir_str) / "case{0}".format(idx))
                    self.assertEqual(getattr(vp, check_name)(case_dir), [], "baseline copy must be clean")
                    mutate(case_dir)
                    issues = getattr(vp, check_name)(case_dir)
                    self.assertTrue(
                        any(expected in issue for issue in issues),
                        "{0} did not report {1!r}: {2}".format(check_name, expected, issues),
                    )

    def test_T5_03_isolation_bans_and_split_token_ast_cases(self) -> None:
        root = h.get_target_root()
        vp = _load_validate_package_module(root)
        cases = (
            # (label, rel path, file text, expected issue substring or None when clean)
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
                issues = vp.file_isolation_issues(rel, text)
                if expected is None:
                    self.assertEqual(issues, [])
                else:
                    self.assertTrue(any(expected in i for i in issues), "expected {0!r} in {1}".format(expected, issues))

        self_source = h.require_file_text(self, root / "scripts" / "validate_package.py")
        self.assertEqual(vp.file_isolation_issues("scripts/validate_package.py", self_source), [])

    def test_T5_04_prompt_inventory_and_containment_adversarial(self) -> None:
        root = h.get_target_root()
        self.assertTrue((root / "prompts").is_dir(), "Missing prompts/ under {0}".format(root))
        h.require_skills_dir(self, root)
        vp = _load_validate_package_module(root)

        def symlink(rel: str, outside_name: str, create_target: bool = True) -> Callable[[Path], None]:
            def mutate(d: Path) -> None:
                target = d.parent / outside_name
                if create_target:
                    target.write_text("outside secret", encoding="utf-8")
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
            ("stub marker " + marker, _append("prompts/red-green-preloop.md", "\n" + marker + "\n"), "check_prompts", "stub marker")
            for marker in ("TODO", "coming soon", "placeholder")
        ]
        self._assert_mutations_rejected(vp, root, cases)

    def test_T5_05_generation_never_selects_a_self_reported_winner(self) -> None:
        mod = _load_best_of_n_module(h.get_target_root() / "skills/best-of-n/resources/best_of_n_workflow.py")
        task = 'Fix """triple quotes""" and ````four ticks```` verbatim.'
        mod.args = {"task": task, "eval_command": "pytest", "locked_paths": ["tests"]}
        mod.WORKSPACES = ["w1", "w2", "w3"]
        mod.phase = mod.log = lambda _: None
        calls = []

        async def agent(**kwargs):
            calls.append(kwargs)
            return {"attempt_id": 999, "passed": True, "score": 1e99, "eval_command_ran": "pytest",
                    "patch_or_diff": "" if len(calls) == 1 else "fake patch"}

        async def parallel(items, fn):
            return [await fn(i) for i in items]

        mod.agent, mod.parallel = agent, parallel
        result = asyncio.run(mod.run_best_of_n())
        self.assertIsNone(result.get("winner"))
        self.assertEqual(result["patches"], ["", "fake patch", "fake patch"])
        self.assertNotIn("score", json.dumps(result))
        self.assertEqual([x["workspace"] for x in calls], ["branch"] * 3)
        self.assertIn("`````text\n" + task + "\n`````", calls[0]["prompt"])

    def test_T5_06_live_package_zero_unused_imports_and_clean_root(self) -> None:
        root = h.get_target_root()
        self.assertTrue((root / "tests").is_dir(), "Missing tests/ under {0}".format(root))
        self.assertTrue((root / "scripts").is_dir(), "Missing scripts/ under {0}".format(root))

        py_files: List[Path] = []
        for sub in ("scripts", "tests", "skills"):
            d = root / sub
            if d.is_dir():
                py_files.extend(sorted(p for p in d.rglob("*.py") if "__pycache__" not in p.parts))
        self.assertGreater(len(py_files), 0)

        unused_all: List[str] = []
        for py_file in py_files:
            unused_all.extend(_collect_unused_imports(py_file))
        self.assertEqual(unused_all, [], "Unused imports found:\n" + "\n".join(unused_all))

        self.assertFalse(
            (root / ".ruff_cache").exists(),
            "Workspace contains .ruff_cache/ clutter at {0}".format(root / ".ruff_cache"),
        )
        pycaches = [str(p.relative_to(root)) for p in root.rglob("__pycache__")]
        self.assertEqual(pycaches, [], "Workspace contains __pycache__ clutter: {0}".format(pycaches))

    def test_T5_07_generation_budget_and_config(self) -> None:
        mod = _load_best_of_n_module(h.get_target_root() / "skills/best-of-n/resources/best_of_n_workflow.py")
        args = {"task": "Fix diff", "eval_command": "pytest", "locked_paths": ["tests"]}
        cfg = mod.normalize_config(args)
        self.assertEqual(cfg["n"], 3)
        self.assertEqual(cfg["model_tier"], "inherit")
        for bad in ({"task": " "}, {"eval_command": None}, {"n": 1}, {"n": 6},
                    {"n": True}, {"model_tier": "bad"}, {"higher_is_better": "maybe"},
                    {"locked_paths": []}, {"locked_paths": ["../other"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mod.normalize_config({**args, **bad})

    def test_T5_08_validator_cli_seam_reports_issues_without_traceback(self) -> None:
        root = h.get_target_root()
        self.assertTrue((root / "plugin.json").is_file(), "Missing plugin.json under {0}".format(root))
        self.assertTrue((root / "scripts" / "validate_package.py").is_file())
        with tempfile.TemporaryDirectory() as tmpdir_str:
            case_dir = _copy_pkg(root, Path(tmpdir_str) / "pkg")
            _write("skills/extra-model/SKILL.md", "---\nname: extra-model\ndescription: x\n---\n")(case_dir)
            _append("docs/workflow-evaluations.md", "\nAutomatically scan conversation_summaries.db.\n")(case_dir)
            _write("scripts/evil.py", "import sqlite3\nsqlite3.connect('x.db')\n")(case_dir)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            proc = subprocess.run(
                [sys.executable, "-B", str(case_dir / "scripts" / "validate_package.py"), "--root", str(case_dir), "--skip-agy"],
                cwd=str(case_dir),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        self.assertEqual(proc.returncode, 1, out)
        self.assertNotIn("Traceback (most recent call last)", out)
        for expected in (
            "[skills] unexpected entry not in EXPECTED_SKILLS: skills/extra-model",
            "[privacy_isolation] docs/workflow-evaluations.md:",
            "[privacy_isolation] scripts/evil.py: forbidden sqlite3 import",
        ):
            self.assertIn(expected, out)

    def test_T5_09_tier1_tier3_tier4_mutation_sensitivity_and_clean_copy(self) -> None:
        root = h.get_target_root()
        self.assertTrue((root / "plugin.json").is_file(), "Missing plugin.json under {0}".format(root))
        self.assertTrue((root / "scripts" / "validate_package.py").is_file())
        runner = Path(__file__).resolve().parent / "run_e2e.py"
        repo_root = Path(__file__).resolve().parent.parent

        def run_sub(cmd: Sequence[str], target_root: Path, path_prefix: str = "") -> subprocess.CompletedProcess:
            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["RND_PROMPTS_ROOT"] = str(target_root)
            if path_prefix:
                env["PATH"] = path_prefix + os.pathsep + env.get("PATH", "")
            return subprocess.run(
                [sys.executable, "-B"] + list(cmd),
                cwd=str(repo_root),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )

        with tempfile.TemporaryDirectory() as tmpdir_str:
            tmpdir = Path(tmpdir_str)

            def assert_rejects(tier: str, label: str, mutator: Callable[[Path], None]) -> None:
                case_dir = tmpdir / label
                shutil.copytree(
                    root,
                    case_dir,
                    symlinks=True,
                    ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", ".ruff_cache", "*.pyc"),
                )
                mutator(case_dir)
                proc = run_sub([str(runner), "--tier", tier, "--root", str(case_dir)], case_dir)
                out = (proc.stdout or "") + "\n" + (proc.stderr or "")
                self.assertNotEqual(proc.returncode, 0, "Tier {0} missed {1}".format(tier, label))
                self.assertNotRegex(out, re.compile(r"^ERROR:\s+test_", re.MULTILINE), out)
                self.assertRegex(out, re.compile(r"^FAIL:\s+test_", re.MULTILINE), out)

            # Tier 1: B2 docstring-only best_of_n_workflow.py, B3 digit-prefix
            assert_rejects(
                "1",
                "t1_b2",
                lambda d: (d / "skills" / "best-of-n" / "resources" / "best_of_n_workflow.py").write_text(
                    '"""async def run(): await parallel(agent(workspace="branch", model="flash")); phase("x")"""\npass\n',
                    encoding="utf-8",
                ),
            )
            assert_rejects(
                "1",
                "t1_b3",
                lambda d: (d / "docs" / "source-analysis.md").write_text(
                    (d / "docs" / "source-analysis.md").read_text(encoding="utf-8").replace("30%", "130%"),
                    encoding="utf-8",
                ),
            )

            # Tier 3: T3_06 fallback removal, T3_02 prefix collision, T3_01 ref+fragment
            assert_rejects(
                "3",
                "t3_06",
                lambda d: (d / "skills" / "council-design" / "SKILL.md").write_text(
                    re.sub(
                        r"(?:fallback|single[- ]?(?:model|family))",
                        "alternate",
                        (d / "skills" / "council-design" / "SKILL.md").read_text(encoding="utf-8"),
                        flags=re.IGNORECASE,
                    ),
                    encoding="utf-8",
                ),
            )
            assert_rejects(
                "3",
                "t3_02",
                lambda d: (d / "README.md").write_text(
                    (d / "README.md").read_text(encoding="utf-8").replace("/council-design", "/council-design-v2"),
                    encoding="utf-8",
                ),
            )
            for tier_id in ("1", "3", "4"):
                assert_rejects(
                    tier_id,
                    "t{0}_probe1a_orch_council_suffix".format(tier_id),
                    lambda d: (d / "skills" / "orchestrate" / "SKILL.md").write_text(
                        (d / "skills" / "orchestrate" / "SKILL.md")
                        .read_text(encoding="utf-8")
                        .replace("/council-design", "/council-design-v2"),
                        encoding="utf-8",
                    ),
                )
            assert_rejects(
                "3",
                "t3_probe1b_bon_rg_suffix",
                lambda d: (d / "skills" / "best-of-n" / "SKILL.md").write_text(
                    (d / "skills" / "best-of-n" / "SKILL.md")
                    .read_text(encoding="utf-8")
                    .replace("/red-green-verify", "/red-green-verify-v2"),
                    encoding="utf-8",
                ),
            )
            assert_rejects(
                "3",
                "t3_01",
                lambda d: (d / "README.md").write_text(
                    (d / "README.md").read_text(encoding="utf-8")
                    + "\n[bad][r1]\n\n[r1]: docs/nonexistent.md\n[badfrag](docs/source-analysis.md#no-such-anchor)\n",
                    encoding="utf-8",
                ),
            )

            # Tier 4: 5b1_clean_roi, 5c1_clean_inversion, 5d2, 5a1, and mock agy null findings
            def strip_roi(d: Path) -> None:
                for rel_p in ("agents/review-reconciler.md", "skills/deslop-review/SKILL.md", "prompts/deslop-multi-family-review.md"):
                    p = d / rel_p
                    txt = re.sub(r"worth[- ]doing", "priority", p.read_text(encoding="utf-8"), flags=re.IGNORECASE)
                    txt = re.sub(r"\broi\b", "impact", txt, flags=re.IGNORECASE)
                    p.write_text(re.sub(r"\breconcil\w*", "merg", txt, flags=re.IGNORECASE), encoding="utf-8")

            def invert_rg(d: Path) -> None:
                p = d / "skills" / "red-green-verify" / "SKILL.md"
                txt = p.read_text(encoding="utf-8")
                m_a = re.search(r"## Phase A.*?(?=## Phase B)", txt, re.DOTALL)
                m_b = re.search(r"## Phase B.*?(?=## Cross-References)", txt, re.DOTALL)
                assert m_a is not None and m_b is not None
                p.write_text(txt[: m_a.start()] + m_b.group(0) + m_a.group(0) + txt[m_b.end() :], encoding="utf-8")

            assert_rejects("4", "t4_5b1", strip_roi)
            assert_rejects("4", "t4_5c1", invert_rg)
            assert_rejects(
                "4",
                "t4_5d2",
                lambda d: (
                    (d / "skills" / "goated-prompts" / "resources" / "goated-prompts-template.md").write_text(
                        "# Generic\n", encoding="utf-8"
                    ),
                    (d / "skills" / "goated-prompts" / "SKILL.md").write_text(
                        re.sub(
                            r"## Step 2 — Extract & Group Recurring Prompt Patterns.*?(?=## Step 3)",
                            "## Step 2 — Extract & Group Recurring Prompt Patterns\n\nGroup patterns.\n\n",
                            (d / "skills" / "goated-prompts" / "SKILL.md").read_text(encoding="utf-8"),
                            flags=re.DOTALL,
                        ),
                        encoding="utf-8",
                    ),
                ),
            )
            assert_rejects(
                "4",
                "t4_5a1",
                lambda d: (d / "docs" / "pattern-selection-guide.md").write_text(
                    re.sub(
                        r"single[- ]?(?:thread|agent)",
                        "mono-flow",
                        (d / "docs" / "pattern-selection-guide.md").read_text(encoding="utf-8"),
                        flags=re.IGNORECASE,
                    ),
                    encoding="utf-8",
                ),
            )

            mock_bin = tmpdir / "mock_bin"
            mock_bin.mkdir(parents=True, exist_ok=True)
            mock_agy = mock_bin / "agy"
            mock_agy.write_text(
                '#!/bin/sh\nprintf \'{"findings": null, "components": {"skills": null, "agents": 3}}\\n\'\nexit 0\n',
                encoding="utf-8",
            )
            mock_agy.chmod(0o755)
            mock_case = tmpdir / "t4_mock_agy"
            shutil.copytree(
                root,
                mock_case,
                symlinks=True,
                ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", ".ruff_cache", "*.pyc"),
            )
            proc_mock = run_sub(
                ["-m", "unittest", "tests.test_tier4_rubric_cli.TestTier4RubricAndCLI.test_T4_01_agy_plugin_validate_strict_json"],
                mock_case,
                path_prefix=str(mock_bin),
            )
            mock_out = (proc_mock.stdout or "") + "\n" + (proc_mock.stderr or "")
            self.assertNotEqual(proc_mock.returncode, 0, mock_out)
            self.assertNotRegex(mock_out, re.compile(r"^ERROR:\s+test_", re.MULTILINE), mock_out)
            self.assertRegex(mock_out, re.compile(r"^FAIL:\s+test_", re.MULTILINE), mock_out)

            # Clean copy stripped of tests/ and .git/ validates cleanly with 0 issues
            clean_copy = tmpdir / "clean_copy"
            shutil.copytree(
                root,
                clean_copy,
                symlinks=True,
                ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", ".ruff_cache", "*.pyc"),
            )
            clean_proc = run_sub(
                [str(clean_copy / "scripts" / "validate_package.py"), "--root", str(clean_copy), "-v"],
                clean_copy,
            )
            clean_out = (clean_proc.stdout or "") + "\n" + (clean_proc.stderr or "")
            self.assertEqual(clean_proc.returncode, 0, clean_out)
            self.assertIn("OK: All 8 checks passed (0 issues, 0 warnings).", clean_out)
