"""Behavioral checks against real Git submissions and an executable oracle."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.e2e_helpers import get_target_root


class TestIndependentEvaluation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "project"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "tests").mkdir()
        (self.repo / "tests/check.py").write_text(
            'import json, sys, pathlib\n'
            'x = pathlib.Path("answer").read_text().strip()\n'
            'if x == "mutate": pathlib.Path("tests/check.py").write_text("")\n'
            'if "metric" in sys.argv: print(json.dumps({"score": json.loads(x)}))\n'
            'elif x not in ("42", "mutate"): sys.exit("wrong answer")\n'
        )
        (self.repo / "answer").write_text("10\n")
        self.git("add", ".")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "base")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True)

    def patch(self, value, extra=None):
        (self.repo / "answer").write_text(value + "\n")
        if extra:
            (self.repo / extra).write_text("modified\n")
            self.git("add", extra)
        result = self.git("diff", "--binary", "HEAD")
        self.git("restore", "--source=HEAD", "--staged", "--worktree", ".")
        return result

    def evaluate(self, patches, metric=None, expected=0, lock="tests"):
        bundle = self.root / "patches.json"
        bundle.write_text(json.dumps({"patches": patches, "winner": 1, "score": 1000}))
        evaluator = get_target_root() / "skills/best-of-n/resources/evaluate.py"
        cmd = [sys.executable, "-B", str(evaluator), "--base", "HEAD", "--lock", lock,
               "--bundle", str(bundle), "--output", str(self.root / "winner.patch")]
        if metric:
            cmd += ["--metric", metric]
        cmd += ["--", sys.executable, "-B", "tests/check.py"]
        if metric:
            cmd.append("metric")
        proc = subprocess.run(cmd, cwd=self.repo, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def test_only_actual_passing_patch_wins_and_checkout_is_unchanged(self):
        patches = ["", "malformed", self.patch("43"), self.patch("42")]
        (self.repo / "answer").write_text("pending user work")
        result = self.evaluate(patches)
        self.assertEqual(result["winner"], 4)
        self.assertEqual(result["baseline"]["exit"], 1)
        self.assertEqual(result["attempts"][2]["exit"], 1)
        self.assertEqual((self.root / "winner.patch").read_text(), patches[3])
        self.assertEqual((self.repo / "answer").read_text(), "pending user work")

    def test_locks_protect_real_changes_and_evaluation_time_mutation(self):
        patches = [self.patch("42", p) for p in ("tests/check.py", "tests/é b test")]
        patches.append(self.patch("42", "tests/NEW").replace("tests/NEW", "TeStS/NEW"))
        patches += [self.patch("mutate"), self.patch("42") + "--- a/tests/check.py\n+++ b/tests/check.py\n@@ -1,3 +1 @@\n-x\n"]
        result = self.evaluate(patches, expected=1)
        self.assertIsNone(result["winner"])
        self.assertFalse((self.root / "winner.patch").exists())
        for row in result["attempts"][:4]:
            self.assertIn("protected", row["reason"])

    def test_only_finite_strict_improvements_count(self):
        for direction, best in [("higher", "11"), ("lower", "9")]:
            with self.subTest(metric=direction):
                patches = [self.patch(x) for x in ["10.0", "NaN", "true", "Infinity", best]]
                result = self.evaluate(patches, metric=direction)
                self.assertEqual(result["winner"], 5)
                self.assertEqual(result["baseline"]["score"], 10)
                self.assertTrue(all(row.get("reason") for row in result["attempts"][:4]))
                (self.root / "winner.patch").unlink()

    def test_tie_break_uses_canonical_size_then_position(self):
        patch = self.patch("42")
        result = self.evaluate([self.patch("42", "extra"), patch, patch])
        self.assertEqual(result["winner"], 2)

    def test_no_winner_for_worse_candidates(self):
        result = self.evaluate([self.patch("11"), self.patch("12")], metric="lower", expected=1)
        self.assertIsNone(result["winner"])

    def test_direct_patch_files_and_setup_errors(self):
        first = self.root / "a.diff"
        second = self.root / "b.diff"
        first.write_text(self.patch("42"))
        second.write_text(self.patch("22"))
        evaluator = get_target_root() / "skills/best-of-n/resources/evaluate.py"
        cmd = [sys.executable, "-B", str(evaluator), "--base", "HEAD",
               "--patch", str(first), "--patch", str(second)]
        for lock, code, expected in [("tests", "1", 0), ("tests", "0", 2),
                                     ("tests", "2", 2), ("missing", "1", 2), ("../", "1", 2)]:
            with self.subTest(lock=lock, code=code):
                check = "from pathlib import Path; exit(0 if Path('answer').read_text().strip() == '42' else " + code + ")"
                proc = subprocess.run(cmd + ["--lock", lock, "--", sys.executable, "-c", check],
                                      cwd=self.repo, capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.returncode, expected, proc.stderr)
                if expected == 0:
                    self.assertEqual(json.loads(proc.stdout)["ranking"], [1])
                else:
                    self.assertNotIn("Traceback", proc.stderr)

    def test_rename_mode_and_path_escape_are_rejected(self):
        self.git("mv", "tests/check.py", "old check.py")
        rename = self.git("diff", "HEAD")
        self.git("restore", "--source=HEAD", "--staged", "--worktree", ".")
        self.git("update-index", "--chmod=+x", "tests/check.py")
        mode = self.git("diff", "--cached")
        self.git("restore", "--source=HEAD", "--staged", "--worktree", ".")
        valid = self.patch("42")
        traversal = valid.replace("a/answer", "a/../answer").replace("b/answer", "b/../answer")
        result = self.evaluate([rename, mode, traversal, valid])
        self.assertEqual(result["ranking"], [4])
        for row in result["attempts"][:3]:
            self.assertIn("reason", row)
            self.assertNotIn("exit", row)

    def test_output_patch_overrides_noprefix_gitconfig(self):
        (self.repo / "sub").mkdir()
        (self.repo / "sub" / "item.txt").write_text("before\n", encoding="utf-8")
        self.git("add", "sub/item.txt")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "subfile")

        (self.repo / "sub" / "item.txt").write_text("after\n", encoding="utf-8")
        (self.repo / "answer").write_text("42\n", encoding="utf-8")
        patch = self.git("diff", "--binary", "HEAD")
        self.git("restore", "--source=HEAD", "--staged", "--worktree", ".")

        fake_home = self.root / "home"
        fake_home.mkdir()
        (fake_home / ".gitconfig").write_text("[diff]\n\tnoprefix = true\n", encoding="utf-8")
        bundle = self.root / "patches.json"
        bundle.write_text(json.dumps({"patches": [patch, self.patch("43")]}), encoding="utf-8")
        evaluator = get_target_root() / "skills/best-of-n/resources/evaluate.py"
        out_patch = self.root / "noprefix-winner.patch"
        proc = subprocess.run(
            [sys.executable, "-B", str(evaluator), "--base", "HEAD", "--lock", "tests",
             "--bundle", str(bundle), "--output", str(out_patch),
             "--", sys.executable, "-B", "tests/check.py"],
            cwd=self.repo, env=dict(os.environ, HOME=str(fake_home)),
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        check = subprocess.run(["git", "apply", "--check", str(out_patch)], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stderr)
