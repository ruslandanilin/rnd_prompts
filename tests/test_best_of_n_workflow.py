"""Behavioral checks for skills/best-of-n/resources/best_of_n_workflow.py."""

import ast
import asyncio
import json
from pathlib import Path
import types
import unittest

from tests.e2e_helpers import get_target_root


def _load_best_of_n_module(py_path: Path) -> types.ModuleType:
    """Compile and load best_of_n_workflow.py definitions without running top-level await."""
    raw = py_path.read_text(encoding="utf-8")
    compile(raw, str(py_path), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    tree = ast.parse(raw, filename=str(py_path))
    filtered_body = [
        stmt for stmt in tree.body if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Await))
    ]
    mod_tree = ast.Module(body=filtered_body, type_ignores=[])
    ast.fix_missing_locations(mod_tree)
    mod = types.ModuleType("best_of_n_workflow_mem")
    mod.__file__ = str(py_path)
    exec(compile(mod_tree, str(py_path), "exec"), mod.__dict__)
    return mod


class TestBestOfNWorkflow(unittest.TestCase):
    def _load(self) -> types.ModuleType:
        return _load_best_of_n_module(
            get_target_root() / "skills" / "best-of-n" / "resources" / "best_of_n_workflow.py"
        )

    def test_generation_never_selects_a_self_reported_winner(self) -> None:
        mod = self._load()
        task = 'Fix """triple quotes""" and ````four ticks```` verbatim.'
        mod.args = {"task": task, "eval_command": "pytest", "locked_paths": ["tests"]}
        mod.phase = mod.log = lambda _: None
        calls = []

        async def agent(**kwargs):
            calls.append(kwargs)
            return {
                "attempt_id": 999,
                "passed": True,
                "score": 1e99,
                "eval_command_ran": "pytest",
                "patch_or_diff": "" if len(calls) == 1 else "fake patch",
            }

        async def parallel(items, fn):
            return [await fn(i) for i in items]

        mod.agent, mod.parallel = agent, parallel
        result = asyncio.run(mod.run_best_of_n())
        self.assertIsNone(result.get("winner"))
        self.assertEqual(result["patches"], ["", "fake patch", "fake patch"])
        self.assertNotIn("score", json.dumps(result))
        self.assertEqual([x["workspace"] for x in calls], ["branch"] * 3)
        self.assertIn("`````text\n" + task + "\n`````", calls[0]["prompt"])

    def test_generation_budget_and_config_validation(self) -> None:
        mod = self._load()
        args = {"task": "Fix diff", "eval_command": "pytest", "locked_paths": ["tests"]}
        cfg = mod.normalize_config(args)
        self.assertEqual(cfg["n"], 3)
        self.assertEqual(cfg["model_tier"], "inherit")
        for bad in (
            {"task": " "},
            {"eval_command": None},
            {"n": 1},
            {"n": 6},
            {"n": True},
            {"model_tier": "bad"},
            {"higher_is_better": "maybe"},
            {"locked_paths": []},
            {"locked_paths": ["../other"]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mod.normalize_config({**args, **bad})
