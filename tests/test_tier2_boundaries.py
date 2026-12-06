"""Tier 2: Boundary & Corner Case E2E Tests (40 tests across Features F1-F7)."""

import ast
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List, Sequence, Tuple

try:
    from tests import e2e_helpers as h
except ImportError:
    import e2e_helpers as h


def _assert_symlink_contained(
    test_case: unittest.TestCase,
    path: Path,
    resolved_root: Path,
    root: Path,
) -> None:
    """Assert that if path is a symlink, it is not dangling and resolves inside root."""
    if not path.is_symlink():
        return
    try:
        rel = str(path.relative_to(root))
    except ValueError:
        rel = str(path)
    try:
        resolved = path.resolve(strict=True)
    except OSError:
        test_case.fail("Dangling or unreadable symlink: {0}".format(rel))
        return
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        test_case.fail("Symlink target escapes package root: {0} -> {1}".format(rel, resolved))


def _assert_skill_links_and_companions(
    test_case: unittest.TestCase,
    root: Path,
    skill_dir: Path,
    forbid_parent_links: bool = False,
    allow_agents_parent_only: bool = False,
) -> None:
    """Validate relative links in SKILL.md, fence balance, symlink containment, and 1-level depth."""
    skill_name = skill_dir.name
    skill_md = skill_dir / "SKILL.md"
    text = h.require_file_text(test_case, skill_md, "skills/{0}/SKILL.md".format(skill_name))
    _, _, fence_issues = h.scan_fences(text)
    test_case.assertEqual(
        fence_issues,
        [],
        "Malformed or unclosed code fence in skills/{0}/SKILL.md: {1}".format(
            skill_name, fence_issues
        ),
    )
    resolved_root = root.resolve()
    resolved_skill_dir = skill_dir.resolve()
    _assert_symlink_contained(test_case, skill_dir, resolved_root, root)
    for any_item in sorted(skill_dir.rglob("*")):
        if "__pycache__" in any_item.parts:
            continue
        _assert_symlink_contained(test_case, any_item, resolved_root, root)

    for target in h.extract_markdown_links(text):
        if forbid_parent_links:
            test_case.assertFalse(
                target.startswith(".."),
                "Skill {0} link must stay within skill directory (1-level): {1}".format(
                    skill_name, target
                ),
            )
        elif allow_agents_parent_only and target.startswith(".."):
            test_case.assertRegex(
                target,
                re.compile(r"^\.\./\.\./agents/[^/]+\.md$"),
                "Skill {0} parent link only permitted for ../../agents/*.md, got: {1}".format(
                    skill_name, target
                ),
            )
        resolved = (skill_dir / target).resolve()
        try:
            resolved.relative_to(resolved_root)
        except ValueError:
            test_case.fail(
                "Skill {0} relative link escapes package root: {1}".format(skill_name, target)
            )
        test_case.assertTrue(
            resolved.exists(),
            "Broken relative link '{0}' in skills/{1}/SKILL.md".format(target, skill_name),
        )
        try:
            rel_skill = resolved.relative_to(resolved_skill_dir)
        except ValueError:
            rel_skill = None
        if rel_skill is not None and rel_skill.parts and rel_skill.parts[0] in (
            "references",
            "resources",
        ):
            test_case.assertLessEqual(
                len(rel_skill.parts),
                2,
                "Link '{0}' in skills/{1}/SKILL.md exceeds 1-level subfolder depth".format(
                    target, skill_name
                ),
            )

    for sub_name in ("references", "resources"):
        sub_dir = skill_dir / sub_name
        if not sub_dir.is_dir():
            continue
        for item in sorted(sub_dir.rglob("*")):
            if not item.is_file() or "__pycache__" in item.parts:
                continue
            rel_item = item.relative_to(sub_dir)
            test_case.assertLessEqual(
                len(rel_item.parts),
                1,
                "Companion file skills/{0}/{1}/{2} exceeds 1-level depth".format(
                    skill_name, sub_name, rel_item
                ),
            )
            test_case.assertGreater(
                item.stat().st_size,
                0,
                "Empty companion file skills/{0}/{1}/{2}".format(
                    skill_name, sub_name, rel_item
                ),
            )


class TestTier2Feature1Boundaries(unittest.TestCase):
    """Feature 1 Boundaries (docs/source-analysis.md)."""

    def _read_source(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self, root / "docs" / "source-analysis.md", "docs/source-analysis.md"
        )

    def test_T2_F1_01_no_bare_or_truncated_citation_ids(self) -> None:
        text = self._read_source()
        lowered = text.lower()
        for cid in h.ELEVEN_CITATIONS:
            self.assertIn(cid.lower(), lowered, "Missing citation: {0}".format(cid))

        for match in re.finditer(r"""arXiv:([^\s),;>\]`'"]+)""", text, re.IGNORECASE):
            token = match.group(1).rstrip(".,:")
            self.assertRegex(
                token,
                r"^\d{4}\.\d{4,5}(?:v\d+)?$",
                "Malformed or truncated arXiv ID: arXiv:{0}".format(token),
            )

        for match in re.finditer(r"""doi:([^\s),;>\]`'"]+)""", text, re.IGNORECASE):
            token = match.group(1).rstrip(".,:")
            self.assertRegex(
                token,
                r"^10\.\d{4,9}/\S+$",
                "Malformed DOI identifier: doi:{0}".format(token),
            )

    def test_T2_F1_02_x_text_vs_diagram_model_naming_note(self) -> None:
        text = self._read_source()
        self.assertRegex(
            text,
            re.compile(r"(neon|argon|carbon|fable|model[- ]?famil|codename)", re.IGNORECASE),
            "docs/source-analysis.md should document model naming/family diversity",
        )
        self.assertRegex(
            text,
            re.compile(r"(model[- ]?famil|diverse\s+(?:model|famil)|different\s+(?:model|compan|famil)|discrepanc|diagram)", re.IGNORECASE),
            "docs/source-analysis.md should abstract model families / note naming variation",
        )

    def test_T2_F1_03_pattern_count_disambiguation(self) -> None:
        text = self._read_source()
        self.assertRegex(text, re.compile(r"\b5\b.{0,120}pattern", re.IGNORECASE | re.DOTALL))
        self.assertRegex(text, re.compile(r"\b7\b.{0,120}pattern", re.IGNORECASE | re.DOTALL))
        self.assertRegex(text, re.compile(r"single[- ]?(?:thread|agent)", re.IGNORECASE))

    def test_T2_F1_04_best_of_n_plateau_caveat_boundary(self) -> None:
        text = self._read_source()
        self.assertRegex(
            text,
            re.compile(
                r"(plateau|level(?:s|ed)?\s+off).{0,120}(100|hundred|without\s+automatic|majority\s+vot|reward\s+model)"
                r"|(without\s+automatic|majority\s+vot|reward\s+model).{0,120}(plateau|level(?:s|ed)?\s+off|100|hundred)",
                re.IGNORECASE | re.DOTALL,
            ),
            "Missing Best-of-N plateau caveat without deterministic checks",
        )

    def test_T2_F1_05_super_team_evidence_caveat_boundary(self) -> None:
        text = self._read_source()
        self.assertRegex(
            text,
            re.compile(
                r"(super\s*team|pattern\s*7).{0,300}(empirical|heuristic|not\s+(?:directly\s+)?backed|whole\s+(?:thing|loop)|token\s+(?:cost|burn|6b))",
                re.IGNORECASE | re.DOTALL,
            ),
            "Missing Pattern 7 composite empirical/cost caveat",
        )


class TestTier2Feature2Boundaries(unittest.TestCase):
    """Feature 2 Boundaries (docs/pattern-selection-guide.md)."""

    def _read_guide(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self,
            root / "docs" / "pattern-selection-guide.md",
            "docs/pattern-selection-guide.md",
        )

    def test_T2_F2_01_sequential_dependency_guard(self) -> None:
        text = self._read_guide()
        self.assertRegex(
            text,
            re.compile(r"sequential.{0,160}(avoid|not|single[- ]?(?:thread|agent)|hurt|degrad|-?39|-?70)", re.IGNORECASE | re.DOTALL),
        )

    def test_T2_F2_02_small_bug_fix_overhead_guard(self) -> None:
        text = self._read_guide()
        self.assertRegex(
            text,
            re.compile(r"(small|trivial|localized).{0,120}single[- ]?(?:thread|agent)", re.IGNORECASE | re.DOTALL),
        )

    def test_T2_F2_03_overlapping_file_ownership_guard(self) -> None:
        text = self._read_guide()
        self.assertRegex(
            text,
            re.compile(r"(disjoint|non[- ]overlapping|own\s+(?:files|folder|lane)|worktree|branch)", re.IGNORECASE),
        )

    def test_T2_F2_04_plan_tier_gating_documented(self) -> None:
        text = self._read_guide()
        self.assertRegex(text, re.compile(r"(/boost|/teamwork)", re.IGNORECASE))
        self.assertRegex(
            text,
            re.compile(r"(paid|plan|tier|free|plus|quota|availability)", re.IGNORECASE),
        )

    def test_T2_F2_05_no_legacy_workflow_recommendation(self) -> None:
        text = self._read_guide()
        for idx, line in enumerate(text.splitlines(), start=1):
            if re.search(r"(\.agents/workflows|global_workflows)", line, re.IGNORECASE):
                self.assertRegex(
                    line,
                    re.compile(r"(deprecat|legacy|migrat|do\s+not|don't|avoid|instead\s+of|replace)", re.IGNORECASE),
                    "Legacy workflow path mentioned without deprecation/avoidance context on line {0}: {1}".format(
                        idx, line
                    ),
                )


class TestTier2Feature3Boundaries(unittest.TestCase):
    """Feature 3 Boundaries (docs/workflow-evaluations.md)."""

    def _read_evals(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self,
            root / "docs" / "workflow-evaluations.md",
            "docs/workflow-evaluations.md",
        )

    def test_T2_F3_01_deslop_exact_punctuation_and_questions(self) -> None:
        text = self._read_evals()
        norm = h.normalize_verbatim_text(text)
        self.assertIn("What is awkward architecturally?", norm)
        self.assertIn(
            "Are there any opportunities to tree shake or collapse complexity?", norm
        )

    def test_T2_F3_02_goated_prompts_exact_terminology_preserved(self) -> None:
        text = self._read_evals()
        norm = h.normalize_verbatim_text(text)
        self.assertIn('"goated prompts"', norm)
        self.assertIn("i've produced", norm)
        self.assertIn("Use specific wording and terminology I used", norm)

    def test_T2_F3_03_anti_churn_triage_boundary(self) -> None:
        text = self._read_evals()
        self.assertRegex(
            text,
            re.compile(r"(churn|nitpick|over[- ]?refactor|noise).{0,140}(roi|worth\s+doing|reconcil|filter|triage)"
                       r"|(roi|worth\s+doing|reconcil).{0,140}(churn|nitpick|noise|skip|defer)", re.IGNORECASE | re.DOTALL),
        )

    def test_T2_F3_04_anti_tautology_and_anti_weakening_boundary(self) -> None:
        text = self._read_evals()
        self.assertRegex(
            text,
            re.compile(r"(tautolog|weaken|delet\w+\s+assert|reward\s+hack|coupled\s+to\s+impl)", re.IGNORECASE),
        )

    def test_T2_F3_05_no_history_db_auto_read_in_evaluations(self) -> None:
        text = self._read_evals()
        lines = text.splitlines()
        for idx, line in enumerate(lines, start=1):
            if h.HISTORY_PATH_RE.search(line):
                self.assertTrue(
                    h.is_guarded_markdown_line(lines, idx - 1),
                    "Unguarded history DB/brain path on line {0}: {1}".format(idx, line),
                )


class TestTier2Feature4Boundaries(unittest.TestCase):
    """Feature 4 Boundaries (prompts/*.md)."""

    PROMPT_FILES = (
        "orchestration-patterns.md",
        "system-design-first.md",
        "deslop-multi-family-review.md",
        "red-green-preloop.md",
        "goated-prompts-extractor.md",
    )

    def _read_prompt(self, fname: str) -> str:
        root = h.get_target_root()
        return h.require_file_text(self, root / "prompts" / fname, "prompts/" + fname)

    def test_T2_F4_01_prompts_non_empty_and_no_stubs(self) -> None:
        stub_re = re.compile(
            r"\b(TODO|TBD|FIXME|placeholder|coming\s+soon|lorem\s+ipsum)\b",
            re.IGNORECASE,
        )
        for fname in self.PROMPT_FILES:
            text = self._read_prompt(fname)
            self.assertGreaterEqual(
                len(text.splitlines()),
                40,
                "prompts/{0} is too short (< 40 lines)".format(fname),
            )
            self.assertGreaterEqual(
                len(text.encode("utf-8")),
                1500,
                "prompts/{0} is too small (< 1500 bytes)".format(fname),
            )
            self.assertIsNone(
                stub_re.search(text),
                "Unfilled stub marker found in prompts/{0}".format(fname),
            )

    def test_T2_F4_02_prompts_have_copy_paste_fenced_blocks(self) -> None:
        for fname in self.PROMPT_FILES:
            text = self._read_prompt(fname)
            _, blocks, fence_issues = h.scan_fences(text)
            self.assertEqual(
                fence_issues,
                [],
                "prompts/{0} has malformed/unclosed code fences: {1}".format(fname, fence_issues),
            )
            self.assertGreater(
                len(blocks),
                0,
                "prompts/{0} must contain at least one fenced copy-paste block".format(fname),
            )

    def test_T2_F4_03_prompts_model_family_placeholders_no_hardcoded_vendor_lock(self) -> None:
        for fname in ("orchestration-patterns.md", "deslop-multi-family-review.md"):
            text = self._read_prompt(fname)
            self.assertRegex(
                text,
                re.compile(r"(model[- ]?famil|family\s+[abc])", re.IGNORECASE),
                "prompts/{0} must define model-family role placeholders".format(fname),
            )
            families = sum(
                1
                for fam in ("gemini", "claude", "openai")
                if re.search(r"\b" + fam + r"\b", text, re.IGNORECASE)
            )
            self.assertGreaterEqual(
                families,
                2,
                "prompts/{0} should not lock exclusively to a single model vendor".format(fname),
            )

    def test_T2_F4_04_goated_prompts_extractor_negative_history_guard(self) -> None:
        text = self._read_prompt("goated-prompts-extractor.md")
        self.assertRegex(
            text,
            re.compile(r"(paste|user[- ]supplied|provid\w+|explicit\s+(?:runtime\s+)?consent)", re.IGNORECASE),
        )
        lines = text.splitlines()
        for idx, line in enumerate(lines, start=1):
            if h.HISTORY_PATH_RE.search(line):
                self.assertTrue(
                    h.is_guarded_markdown_line(lines, idx - 1),
                    "Unguarded history path in prompts/goated-prompts-extractor.md line {0}".format(idx),
                )

    def test_T2_F4_05_prompts_internal_links_and_no_global_writes(self) -> None:
        root = h.get_target_root()
        resolved_root = root.resolve()
        for fname in self.PROMPT_FILES:
            p = root / "prompts" / fname
            text = self._read_prompt(fname)
            lines = text.splitlines()
            for idx, line in enumerate(lines, start=1):
                if h.GLOBAL_SKILL_PATH_RE.search(line):
                    self.assertTrue(
                        h.is_guarded_global_markdown_line(lines, idx - 1),
                        "Unguarded global path write in prompts/{0}:{1}".format(fname, idx),
                    )
            for target in h.extract_markdown_links(text):
                resolved = (p.parent / target).resolve()
                try:
                    resolved.relative_to(resolved_root)
                except ValueError:
                    self.fail(
                        "Prompt prompts/{0} relative link escapes package root: {1}".format(
                            fname, target
                        )
                    )
                self.assertTrue(
                    resolved.exists(),
                    "Broken relative link '{0}' in prompts/{1}".format(target, fname),
                )

    def _assert_prompt_unit_parity(
        self,
        label: str,
        unit_lines: Sequence[str],
        unit_headings: Sequence[Tuple[int, int, str]],
        target_level: int,
    ) -> None:
        matched = [
            (pos, title)
            for pos, (_, lvl, title) in enumerate(unit_headings)
            if lvl == target_level and title in h.REQUIRED_PROMPT_HEADINGS
        ]
        ordered_titles = [t for _, t in matched]
        self.assertEqual(
            ordered_titles,
            list(h.REQUIRED_PROMPT_HEADINGS),
            "{0}: expected ordered headings {1}, got {2}".format(
                label, list(h.REQUIRED_PROMPT_HEADINGS), ordered_titles
            ),
        )
        by_title = {title: pos for pos, title in matched}
        inputs_text = h.extract_section_slice(unit_lines, unit_headings, by_title["Inputs"])
        template_text = h.extract_section_slice(
            unit_lines, unit_headings, by_title["Prompt Template"]
        )

        ref_def_re = re.compile(
            r'^\s{0,3}\[[^\]]+\]:\s+(?:<[^>\n]+>|[^\s\n]+)(?:\s+(?:"[^"\n]*"|\'[^\'\n]*\'|\([^)\n]*\)))?\s*$',
            re.MULTILINE,
        )
        placeholder_re = re.compile(r"\[([A-Z][A-Z0-9_]+)\](?!\()")
        inputs_tokens = set(placeholder_re.findall(ref_def_re.sub("", inputs_text)))
        unfenced, blocks, _ = h.scan_fences(template_text)
        self.assertGreater(
            len(blocks),
            0,
            "{0}: Prompt Template section must include at least one fenced code block".format(label),
        )
        cleaned_unfenced = ref_def_re.sub("", unfenced)
        unfenced_tokens = sorted(set(placeholder_re.findall(cleaned_unfenced)))
        self.assertEqual(
            unfenced_tokens,
            [],
            "{0}: unexpected unfenced placeholder(s) in Prompt Template: {1}".format(
                label, unfenced_tokens
            ),
        )
        template_tokens = set(placeholder_re.findall(cleaned_unfenced))
        for blk in blocks:
            template_tokens.update(placeholder_re.findall(blk))
        self.assertTrue(
            bool(inputs_tokens),
            "{0}: no [UPPER_SNAKE] placeholders found in Inputs".format(label),
        )
        self.assertTrue(
            bool(template_tokens),
            "{0}: no [UPPER_SNAKE] placeholders found in Prompt Template".format(label),
        )
        self.assertEqual(
            inputs_tokens,
            template_tokens,
            "{0}: placeholder mismatch (Inputs-only={1}, Template-only={2})".format(
                label,
                sorted(inputs_tokens - template_tokens),
                sorted(template_tokens - inputs_tokens),
            ),
        )

    def test_T2_F4_06_prompt_inputs_template_placeholder_parity(self) -> None:
        for fname in h.STANDALONE_PROMPTS:
            raw = self._read_prompt(fname)
            lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            headings = h.extract_headings_with_lines(raw)
            self._assert_prompt_unit_parity("prompts/" + fname, lines, headings, target_level=2)

        orch_raw = self._read_prompt("orchestration-patterns.md")
        orch_lines = orch_raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        orch_headings = h.extract_headings_with_lines(orch_raw)
        pattern_positions = [
            (pos, title)
            for pos, (_, lvl, title) in enumerate(orch_headings)
            if lvl == 2 and re.match(r"^Pattern\s+([0-7])\b", title)
        ]
        found_nums = {
            int(m.group(1))
            for _, title in pattern_positions
            for m in [re.match(r"^Pattern\s+([0-7])\b", title)]
            if m is not None
        }
        self.assertEqual(
            found_nums,
            set(range(8)),
            "prompts/orchestration-patterns.md expected Pattern 0..7, found {0}".format(
                sorted(found_nums)
            ),
        )
        for idx_p, (h_pos, h_title) in enumerate(pattern_positions):
            start_ln = orch_headings[h_pos][0]
            end_ln = (
                orch_headings[pattern_positions[idx_p + 1][0]][0]
                if idx_p + 1 < len(pattern_positions)
                else len(orch_lines)
            )
            sub_lines = orch_lines[start_ln:end_ln]
            sub_headings = [
                (ln - start_ln, lvl, ttl)
                for ln, lvl, ttl in orch_headings
                if start_ln <= ln < end_ln
            ]
            self._assert_prompt_unit_parity(
                "prompts/orchestration-patterns.md [{0}]".format(h_title),
                sub_lines,
                sub_headings,
                target_level=3,
            )


class TestTier2Feature5Boundaries(unittest.TestCase):
    """Feature 5 Boundaries (orchestrate, council-design, best-of-n)."""

    SKILLS = ("orchestrate", "system-design-first", "council-design", "best-of-n")

    def _skill_path(self, skill_name: str) -> Path:
        skills_dir = h.require_skills_dir(self, h.get_target_root())
        return skills_dir / skill_name / "SKILL.md"

    def _target_skill_dirs(self) -> List[Path]:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        for skill in self.SKILLS:
            self.assertTrue(
                (skills_dir / skill / "SKILL.md").is_file(),
                "Missing required skill file: skills/{0}/SKILL.md".format(skill),
            )
        f6_skills = set(TestTier2Feature6Boundaries.SKILLS)
        return [
            d
            for d in h.discover_skill_dirs(self, root)
            if d.name not in f6_skills
        ]

    def test_T2_F5_01_skill_name_regex_length_and_dir_match(self) -> None:
        for skill_dir in self._target_skill_dirs():
            skill = skill_dir.name
            path = skill_dir / "SKILL.md"
            data, _, _ = h.require_frontmatter(self, path, skill + "/SKILL.md")
            name = data.get("name")
            self.assertIsInstance(name, str, "{0} frontmatter 'name' must be str".format(skill))
            self.assertRegex(name, h.KEBAB_NAME_RE)
            self.assertGreaterEqual(len(name), 1)
            self.assertLessEqual(len(name), 64)
            self.assertEqual(name, skill)

    def test_T2_F5_02_description_length_and_body_budgets(self) -> None:
        for skill_dir in self._target_skill_dirs():
            skill = skill_dir.name
            path = skill_dir / "SKILL.md"
            data, body, _ = h.require_frontmatter(self, path, skill + "/SKILL.md")
            desc = data.get("description")
            self.assertIsInstance(desc, str, "{0} frontmatter 'description' must be str".format(skill))
            self.assertGreaterEqual(len(desc.strip()), 1)
            self.assertLessEqual(len(desc), 1024)
            self.assertLess(len(body.splitlines()), 500, "{0}/SKILL.md body exceeds 500 lines".format(skill))
            self.assertLess(len(body.encode("utf-8")), 24000, "{0}/SKILL.md body exceeds 24,000 bytes".format(skill))

    def test_T2_F5_03_invocation_mode_and_negative_triggers(self) -> None:
        for skill_dir in self._target_skill_dirs():
            skill = skill_dir.name
            data, _, _ = h.require_frontmatter(
                self,
                skill_dir / "SKILL.md",
                skill + "/SKILL.md",
                reject_noncanonical_bools=True,
            )
            if "disable-model-invocation" in data:
                self.assertIsInstance(
                    data["disable-model-invocation"],
                    bool,
                    "{0}/SKILL.md 'disable-model-invocation' must be boolean".format(skill),
                )
            if skill in ("council-design", "best-of-n", "system-design-first"):
                self.assertIs(
                    data.get("disable-model-invocation"),
                    True,
                    "{0}/SKILL.md must set disable-model-invocation: true".format(skill),
                )
            elif skill == "orchestrate":
                self.assertIsNot(
                    data.get("disable-model-invocation"),
                    True,
                    "orchestrate/SKILL.md must not set disable-model-invocation: true",
                )
            if data.get("disable-model-invocation") is not True:
                desc = data.get("description", "")
                self.assertRegex(
                    desc if isinstance(desc, str) else "",
                    re.compile(r"(don't\s+use|do\s+not\s+use|avoid\s+when|not\s+for|skip\s+(?:for|when))", re.IGNORECASE),
                    "Model-invoked {0}/SKILL.md description must include negative trigger guidance".format(skill),
                )

    def test_T2_F5_04_council_anonymization_and_no_self_judge_leak(self) -> None:
        text = h.require_file_text(self, self._skill_path("council-design"))
        self.assertRegex(
            text,
            re.compile(r"(hide|hidden|anonymiz|redact|strip|blind).{0,100}(model\s+name|identit|author)", re.IGNORECASE | re.DOTALL),
        )
        self.assertRegex(
            text,
            re.compile(r"(proposal\s+[a-z1-3]|draft\s+[a-z1-3]|option\s+[a-z1-3]|candidate\s+[a-z1-3])", re.IGNORECASE),
        )

    def test_T2_F5_05_best_of_n_workflow_py_valid_ast_and_no_side_effects(self) -> None:
        skills_dir = h.require_skills_dir(self, h.get_target_root())
        py_path = skills_dir / "best-of-n" / "resources" / "best_of_n_workflow.py"
        _, raw = h.require_python_ast(self, py_path)
        for banned in (".gemini/antigravity/brain", "conversation_summaries.db", ".agents/skills"):
            self.assertNotIn(banned, raw, "Unexpected path {0} in best_of_n_workflow.py".format(banned))

    def test_T2_F5_06_single_level_relative_links_valid(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        resolved_root = root.resolve()
        _assert_symlink_contained(self, skills_dir, resolved_root, root)
        for item in sorted(skills_dir.rglob("*")):
            if "__pycache__" in item.parts:
                continue
            _assert_symlink_contained(self, item, resolved_root, root)
        for skill_dir in self._target_skill_dirs():
            _assert_skill_links_and_companions(self, root, skill_dir, forbid_parent_links=True)


class TestTier2Feature6Boundaries(unittest.TestCase):
    """Feature 6 Boundaries (daily workflow skills, agents, privacy & containment)."""

    SKILLS = ("red-green-verify", "deslop-review", "goated-prompts")

    def _skill_path(self, skill_name: str) -> Path:
        skills_dir = h.require_skills_dir(self, h.get_target_root())
        return skills_dir / skill_name / "SKILL.md"

    def test_T2_F6_01_skill_name_regex_length_and_dir_match(self) -> None:
        for skill in self.SKILLS:
            path = self._skill_path(skill)
            data, _, _ = h.require_frontmatter(self, path, skill + "/SKILL.md")
            name = data.get("name")
            self.assertIsInstance(name, str)
            self.assertRegex(name, h.KEBAB_NAME_RE)
            self.assertGreaterEqual(len(name), 1)
            self.assertLessEqual(len(name), 64)
            self.assertEqual(name, skill)

    def test_T2_F6_02_description_length_and_body_budgets(self) -> None:
        for skill in self.SKILLS:
            path = self._skill_path(skill)
            data, body, _ = h.require_frontmatter(self, path, skill + "/SKILL.md")
            desc = data.get("description")
            self.assertIsInstance(desc, str)
            self.assertGreaterEqual(len(desc.strip()), 1)
            self.assertLessEqual(len(desc), 1024)
            self.assertLess(len(body.splitlines()), 500)
            self.assertLess(len(body.encode("utf-8")), 24000)

    def test_T2_F6_03_invocation_mode_and_negative_triggers(self) -> None:
        for user_skill in ("deslop-review", "goated-prompts"):
            data, _, _ = h.require_frontmatter(
                self,
                self._skill_path(user_skill),
                user_skill + "/SKILL.md",
                reject_noncanonical_bools=True,
            )
            self.assertIs(
                data.get("disable-model-invocation"),
                True,
                "{0}/SKILL.md must set disable-model-invocation: true".format(user_skill),
            )
        rg_data, _, _ = h.require_frontmatter(
            self,
            self._skill_path("red-green-verify"),
            "red-green-verify/SKILL.md",
            reject_noncanonical_bools=True,
        )
        if "disable-model-invocation" in rg_data:
            self.assertIsInstance(
                rg_data["disable-model-invocation"],
                bool,
                "red-green-verify/SKILL.md 'disable-model-invocation' must be boolean",
            )
        self.assertIsNot(
            rg_data.get("disable-model-invocation"),
            True,
            "red-green-verify/SKILL.md must not set disable-model-invocation: true",
        )
        if rg_data.get("disable-model-invocation") is not True:
            desc = rg_data.get("description", "")
            self.assertRegex(
                desc if isinstance(desc, str) else "",
                re.compile(r"(don't\s+use|do\s+not\s+use|skip\s+(?:for|when)|avoid\s+when|not\s+for)", re.IGNORECASE),
                "Model-invoked red-green-verify/SKILL.md description must include negative trigger guidance",
            )

    def test_T2_F6_04_agents_frontmatter_readonly_tools_and_model_enum(self) -> None:
        root = h.get_target_root()
        resolved_root = root.resolve()
        agents_dir = h.require_agents_dir(self, root)
        _assert_symlink_contained(self, agents_dir, resolved_root, root)
        for any_item in sorted(agents_dir.rglob("*")):
            _assert_symlink_contained(test_case=self, path=any_item, resolved_root=resolved_root, root=root)
        for stem in h.EXPECTED_AGENTS:
            self.assertTrue(
                (agents_dir / (stem + ".md")).is_file(),
                "Missing expected agent file: agents/{0}.md".format(stem),
            )
        for agent_path in h.discover_agent_files(self, root):
            stem = agent_path.stem
            data, _, _ = h.require_frontmatter(
                self,
                agent_path,
                "agents/" + agent_path.name,
                reject_noncanonical_bools=True,
            )
            self.assertEqual(data.get("name"), stem)
            desc = data.get("description")
            self.assertIsInstance(desc, str)
            self.assertTrue(bool(desc.strip()))

            tools = data.get("tools")
            self.assertIsInstance(tools, list, "agents/{0}.md 'tools' must be a list".format(stem))
            self.assertGreater(len(tools), 0, "agents/{0}.md 'tools' must be non-empty".format(stem))
            self.assertIn("read_file", tools, "agents/{0}.md must include read_file".format(stem))
            for tool in tools:
                self.assertNotIn(tool, h.WRITE_TOOLS, "Read-only agent {0} must not include {1}".format(stem, tool))
                self.assertIn(
                    tool,
                    h.VALID_READONLY_AGENT_TOOLS,
                    "Unknown or disallowed tool '{0}' in agents/{1}.md".format(tool, stem),
                )

            if "model" in data and data["model"] is not None:
                self.assertIn(
                    data["model"],
                    h.VALID_AGENT_MODELS,
                    "Invalid model '{0}' in agents/{1}.md".format(data["model"], stem),
                )

            if "commandExecutionPolicy" in data:
                pol = data["commandExecutionPolicy"]
                self.assertIsInstance(
                    pol,
                    str,
                    "agents/{0}.md 'commandExecutionPolicy' must be a string (quote \"off\" in YAML 1.1; got {1!r})".format(
                        stem, pol
                    ),
                )
                self.assertIn(
                    pol,
                    h.VALID_EXECUTION_POLICIES,
                    "Invalid commandExecutionPolicy '{0}' in agents/{1}.md".format(pol, stem),
                )

    def test_T2_F6_05_zero_auto_history_scan_references(self) -> None:
        root = h.get_target_root()
        files = h.collect_package_deliverable_files(root)
        self.assertGreater(len(files), 0, "No deliverable package files found under {0}".format(root))

        for fpath in files:
            text = h.require_file_text(self, fpath)
            if fpath.suffix == ".py":
                tree, _ = h.require_python_ast(self, fpath)
                if h.has_forbidden_sqlite_connect(tree):
                    self.fail("Forbidden sqlite3 connect in {0}".format(fpath))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call):
                        is_open_call = (
                            (isinstance(node.func, ast.Name) and node.func.id == "open")
                            or (isinstance(node.func, ast.Attribute) and node.func.attr == "open")
                        )
                        if is_open_call:
                            open_targets: List[ast.AST] = list(node.args) + [
                                kw.value for kw in node.keywords if kw.arg == "file"
                            ]
                            for arg in open_targets:
                                arg_text = h.extract_ast_string_value(arg)
                                if arg_text is not None and h.HISTORY_PATH_RE.search(arg_text):
                                    self.fail("Forbidden history file open in {0}".format(fpath))
                write_aliases = h.collect_write_import_aliases(tree)
                scope_nodes = h.non_docstring_nodes(tree)
                if h.scope_has_history_target(scope_nodes) and h.scope_has_write_op(
                    scope_nodes, write_aliases=write_aliases
                ):
                    self.fail("Forbidden write/exec targeting history path in {0}".format(fpath))
                if fpath.relative_to(root).as_posix() != "scripts/validate_package.py":
                    all_tree_nodes = list(ast.walk(tree))
                    if (
                        (h.scope_has_history_target(scope_nodes) and h.scope_has_read_op(scope_nodes))
                        or h.scope_has_history_target(all_tree_nodes)
                    ):
                        self.fail("Unexpected history path target or read in {0}".format(fpath))
                    for node in all_tree_nodes:
                        val_text = h.extract_ast_string_value(node)
                        if val_text is not None and h.HISTORY_PATH_RE.search(val_text):
                            self.fail("Unexpected history path string expression in {0}".format(fpath))
                    for idx, line in enumerate(text.splitlines(), start=1):
                        if h.HISTORY_PATH_RE.search(line):
                            is_guarded_comment = (
                                line.lstrip().startswith("#")
                                and h.is_negative_or_guardrail_line(line)
                            )
                            self.assertTrue(
                                is_guarded_comment,
                                "Unexpected history path reference in {0}:{1}: {2}".format(
                                    fpath, idx, line
                                ),
                            )
            else:
                lines = text.splitlines()
                for idx, line in enumerate(lines, start=1):
                    if h.HISTORY_PATH_RE.search(line):
                        self.assertTrue(
                            h.is_guarded_markdown_line(lines, idx - 1),
                            "Unguarded history-scan reference in {0}:{1}: {2}".format(
                                fpath, idx, line
                            ),
                        )

    def test_T2_F6_06_zero_global_skill_writes_across_package(self) -> None:
        root = h.get_target_root()
        files = h.collect_package_deliverable_files(root)
        self.assertGreater(len(files), 0, "No deliverable package files found under {0}".format(root))

        for fpath in files:
            text = h.require_file_text(self, fpath)
            if fpath.suffix == ".py":
                tree, _ = h.require_python_ast(self, fpath)
                write_aliases = h.collect_write_import_aliases(tree)
                scope_nodes = h.non_docstring_nodes(tree)
                if h.scope_has_global_skill_target(scope_nodes) and h.scope_has_write_op(
                    scope_nodes, write_aliases=write_aliases
                ):
                    self.fail(
                        "Python script {0} combines global skill/gemini path with write/exec operations".format(
                            fpath
                        )
                    )
            else:
                lines = text.splitlines()
                for idx, line in enumerate(lines, start=1):
                    if h.GLOBAL_SKILL_PATH_RE.search(line):
                        self.assertTrue(
                            h.is_guarded_global_markdown_line(lines, idx - 1),
                            "Unguarded global skill/gemini write instruction in {0}:{1}: {2}".format(
                                fpath, idx, line
                            ),
                        )

    def test_T2_F6_07_single_level_relative_links_and_companion_depth(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        for skill in self.SKILLS:
            _assert_skill_links_and_companions(
                self,
                root,
                skills_dir / skill,
                forbid_parent_links=False,
                allow_agents_parent_only=True,
            )


class TestTier2Feature7Boundaries(unittest.TestCase):
    """Feature 7 Boundaries (plugin.json, validate_package.py, no legacy workflows)."""

    def test_T2_F7_01_plugin_name_regex_and_forbidden_prefixes(self) -> None:
        root = h.get_target_root()
        _, data = h.require_manifest(self, root)
        unknown_keys = sorted(k for k in data.keys() if k not in h.ALLOWED_MANIFEST_KEYS)
        self.assertEqual(
            unknown_keys,
            [],
            "plugin.json contains disallowed/unknown field(s): {0}".format(unknown_keys),
        )
        name = data.get("name")
        self.assertIsInstance(name, str)
        self.assertRegex(name, h.KEBAB_NAME_RE)
        for prefix in h.FORBIDDEN_PLUGIN_PREFIXES:
            self.assertFalse(
                name.lower().startswith(prefix),
                "plugin.json name '{0}' uses forbidden prefix '{1}'".format(name, prefix),
            )
            if isinstance(data.get("displayName"), str):
                self.assertFalse(
                    data["displayName"].strip().lower().startswith(prefix),
                    "plugin.json displayName uses forbidden prefix '{0}'".format(prefix),
                )

    def test_T2_F7_02_plugin_suggested_prompts_bound(self) -> None:
        root = h.get_target_root()
        _, data = h.require_manifest(self, root)
        if "suggestedPrompts" in data:
            prompts = data["suggestedPrompts"]
            self.assertIsInstance(prompts, list)
            self.assertGreaterEqual(
                len(prompts),
                1,
                "plugin.json suggestedPrompts must contain at least 1 item",
            )
            self.assertLessEqual(
                len(prompts),
                3,
                "plugin.json suggestedPrompts must contain at most 3 items",
            )
            for p in prompts:
                self.assertIsInstance(p, str)
                self.assertTrue(bool(p.strip()))

    def test_T2_F7_03_plugin_version_semver_and_logo_path(self) -> None:
        root = h.get_target_root()
        plugin_root = h.require_plugin_root(self, root)
        _, data = h.require_manifest(self, root)
        version = data.get("version")
        self.assertIsInstance(version, str)
        self.assertRegex(version, h.SEMVER_RE)
        if "logo" in data and data["logo"] is not None:
            logo = data["logo"]
            self.assertIsInstance(logo, str)
            logo_path = (plugin_root / logo).resolve()
            self.assertTrue(logo_path.is_file(), "Configured plugin logo missing: {0}".format(logo))
            self.assertIn(logo_path.suffix.lower(), h.VALID_LOGO_EXTENSIONS)

    def test_T2_F7_04_validate_package_py_valid_ast(self) -> None:
        root = h.get_target_root()
        script = root / "scripts" / "validate_package.py"
        h.require_python_ast(self, script, "scripts/validate_package.py")
        proc = subprocess.run(
            [sys.executable, str(script), "--help"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=15,
        )
        combined = (proc.stdout or "") + (proc.stderr or "")
        self.assertNotIn("Traceback (most recent call last)", combined)
        self.assertNotIn("SyntaxError", combined)

    def test_T2_F7_05_validate_package_py_rejects_broken_fixture(self) -> None:
        root = h.get_target_root()
        orig_script = root / "scripts" / "validate_package.py"
        self.assertTrue(orig_script.is_file(), "Missing scripts/validate_package.py")

        with tempfile.TemporaryDirectory() as tmpdir_str:
            tmpdir = Path(tmpdir_str)
            dst_root = tmpdir / "pkg"
            shutil.copytree(
                root,
                dst_root,
                ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", "*.pyc"),
            )

            # Inject an explicit skill naming violation inside the isolated temp copy
            skills_dir = h.discover_skills_dir(dst_root) or (dst_root / "skills")
            orch_skill = skills_dir / "orchestrate" / "SKILL.md"
            if orch_skill.is_file():
                content = orch_skill.read_text(encoding="utf-8")
                mutated = re.sub(r"^name:\s*.*$", "name: Bad_Name", content, count=1, flags=re.MULTILINE)
                if mutated == content:
                    mutated = "---\nname: Bad_Name\ndescription: broken\n---\n"
                orch_skill.write_text(mutated, encoding="utf-8")
            else:
                bad_dir = skills_dir / "bad_skill"
                bad_dir.mkdir(parents=True, exist_ok=True)
                (bad_dir / "SKILL.md").write_text(
                    "---\nname: Bad_Name\ndescription: broken\n---\n",
                    encoding="utf-8",
                )

            copied_script = dst_root / "scripts" / "validate_package.py"
            proc = h.run_validate_package_cli(copied_script, dst_root)
            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            self.assertNotEqual(
                proc.returncode,
                0,
                "scripts/validate_package.py unexpectedly exited 0 on broken fixture:\n{0}".format(
                    combined
                ),
            )
            self.assertNotIn(
                "Traceback (most recent call last)",
                combined,
                "scripts/validate_package.py crashed with traceback on broken fixture:\n{0}".format(
                    combined
                ),
            )
            self.assertNotIn(
                "SyntaxError",
                combined,
                "scripts/validate_package.py failed with SyntaxError on broken fixture:\n{0}".format(
                    combined
                ),
            )

    def test_T2_F7_06_no_deprecated_global_workflows_in_package(self) -> None:
        root = h.get_target_root()
        files = h.collect_package_deliverable_files(root)
        self.assertGreater(len(files), 0, "No deliverable package files found under {0}".format(root))
        for md_file in h.collect_package_markdown_files(root):
            txt = h.require_file_text(self, md_file)
            _, _, fence_issues = h.scan_fences(txt)
            self.assertEqual(
                fence_issues,
                [],
                "CommonMark fence balance issue in {0}: {1}".format(
                    md_file.relative_to(root), fence_issues
                ),
            )
        for legacy_dir in (
            root / ".agents" / "workflows",
            root / "workflows",
            root / "global_workflows",
        ):
            if legacy_dir.is_dir():
                found = list(legacy_dir.glob("*.md"))
                self.assertEqual(
                    found,
                    [],
                    "Deprecated workflow files found in {0}: {1}".format(legacy_dir, found),
                )
