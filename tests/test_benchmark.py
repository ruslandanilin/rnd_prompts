"""Run the benchmark as an operator would, keeping answers outside task directories."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.e2e_helpers import get_target_root


class TestBenchmark(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "trial"

    def cli(self, action, *flags):
        proc = subprocess.run([sys.executable, "-B", str(get_target_root() / "scripts/benchmark.py"),
                               action, str(self.root), *flags], capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_schedule_and_hidden_code_checks(self):
        self.cli("prepare")
        plan = json.loads((self.root / "manifest.json").read_text())
        self.assertEqual(len(plan), 120)
        self.assertEqual(len({r["case"] for r in plan}), 20)
        for row in plan:
            if row["case"] != "chunks" or row["repeat"] != 1:
                continue
            folder = self.root / "runs" / row["id"]
            self.assertNotIn("1009", (folder / "task.md").read_text())
            self.complete(row, tokens=100, cost=0.2)
            if row["arm"] == "challenger":
                (folder / "solution.py").write_text("def solve(n, size):\n    return (n+size-1)//size\n")
        result = self.cli("score")
        self.assertEqual(result["pending"], 118)
        pair = result["experiments"]["bug"]
        self.assertEqual(pair["pairs"], 1)
        self.assertEqual(pair["challenger_wins"], 1)
        self.assertEqual(pair["challenger"]["cost_per_success"], 0.2)
        self.assertIsNone(pair["baseline"]["cost_per_success"])
        self.assertIsNone(pair["baseline"]["seconds"])

    def complete(self, row, **metrics):
        path = self.root / "observations" / (row["id"] + ".json")
        path.write_text(json.dumps({"status": "done", **metrics}))

    def test_review_scoring_and_partial_pairs(self):
        self.cli("prepare", "--case", "limit", "--case", "prices", "--repeats", "1")
        plan = json.loads((self.root / "manifest.json").read_text())
        for row in plan:
            if row["case"] == "prices" and row["arm"] == "baseline":
                continue
            folder = self.root / "runs" / row["id"]
            findings = []
            if row["case"] == "limit":
                findings.append({"function": "positive", "probe": 1, "evidence": "0 was accepted"})
                findings.append({"function": "clip", "probe": 0 if row["arm"] == "challenger" else 2,
                                 "evidence": "negative value was accepted"})
            (folder / "response.json").write_text(json.dumps({"findings": findings}))
            self.complete(row)
        report = self.cli("score")
        summary = report["experiments"]["review"]
        self.assertEqual(summary["pairs"], 1)
        self.assertEqual(summary["baseline"]["false_positives"], 1)
        self.assertEqual(summary["baseline"]["missed"], 1)
        self.assertEqual(summary["challenger"]["defects_found"], 2)
        self.assertEqual(summary["challenger_wins"], 1)
        self.assertEqual(report["pending"], 1)
        self.assertTrue(all(r["success"] for r in report["results"] if r["case"] == "prices"))

    def test_optimization_uses_actual_plan_and_protects_objective(self):
        self.cli("prepare", "--case", "regions", "--repeats", "1")
        plan = json.loads((self.root / "manifest.json").read_text())
        for row in plan:
            folder = self.root / "runs" / row["id"]
            (folder / "plan.json").write_text("[1, 2, 4]")
            if row["arm"] == "baseline":
                (folder / "check.py").write_text('print("perfect")')
            self.complete(row, cost=1)
        result = self.cli("score")
        self.assertEqual(result["experiments"]["optimization"]["challenger_wins"], 1)
        for row in result["results"]:
            if row["arm"] == "challenger":
                self.assertEqual(row["score"], 11)
                self.assertEqual(row["optimum"], 11)
            else:
                self.assertIn("protected", row["reason"])

    def test_design_requires_judgment_and_failed_runs_count(self):
        self.cli("prepare", "--case", "events", "--repeats", "1")
        rows = json.loads((self.root / "manifest.json").read_text())
        first, second = rows
        (self.root / "runs" / first["id"] / "response.md").write_text("design")
        self.complete(first)
        self.complete(second, status="failed")
        result = self.cli("score")
        self.assertEqual(result["experiments"]["design"]["pairs"], 0)
        self.assertEqual(result["ungraded"], [first["id"]])
        self.assertFalse(result["results"][0]["success"])
        rubric = self.root / "judge" / (first["id"] + ".json")
        rubric.write_text(json.dumps(dict.fromkeys(json.loads(rubric.read_text()), True)))
        report = self.cli("score")
        self.assertEqual(report["experiments"]["design"]["pairs"], 1)
        self.assertTrue(report["results"][0]["success"])

    def test_all_seeded_code_tasks_start_red(self):
        self.cli("prepare", "--repeats", "1")
        plan = json.loads((self.root / "manifest.json").read_text())
        for row in plan:
            if row["experiment"] in ("bug", "length"):
                self.complete(row)
        results = self.cli("score")["results"]
        self.assertEqual(len(results), 14)
        for row in results:
            with self.subTest(case=row["case"]):
                self.assertEqual(row["changed_lines"], 0)
                self.assertFalse(row["success"])
