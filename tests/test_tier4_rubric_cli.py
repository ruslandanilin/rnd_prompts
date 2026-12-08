"""Tier 4: Real-World Application Scenarios, Independent Rubric & CLI Validation (7 tests)."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from tests import e2e_helpers as h
except ImportError:
    import e2e_helpers as h


class TestTier4RubricAndCLI(unittest.TestCase):
    """End-to-end CLI validation and Independent Rubric Criteria 1-4."""

    def test_T4_01_agy_plugin_validate_strict_json(self) -> None:
        agy_bin = h.find_agy_binary()
        self.assertIsNotNone(
            agy_bin, "Antigravity CLI 'agy' not found on PATH or at ~/.gemini/bin/agy"
        )
        root = h.get_target_root()
        plugin_root = h.require_plugin_root(self, root)
        rc, parsed, stderr = h.run_agy_validate(plugin_root, strict=True)
        self.assertIsNotNone(
            parsed,
            "agy plugin validate --strict --json did not return valid JSON. STDERR:\n{0}".format(
                stderr
            ),
        )
        assert parsed is not None
        findings = parsed["findings"] if "findings" in parsed else []
        self.assertIsInstance(
            findings,
            list,
            "agy output 'findings' must be a list (got {0!r})".format(findings),
        )
        blocking = [
            f
            for f in findings
            if isinstance(f, dict) and f.get("severity") in ("error", "warning")
        ]
        self.assertEqual(
            blocking,
            [],
            "agy plugin validate --strict reported errors/warnings: {0}".format(blocking),
        )
        self.assertEqual(
            rc,
            0,
            "agy plugin validate --strict exited {0}. STDERR:\n{1}\nJSON:\n{2}".format(
                rc, stderr, parsed
            ),
        )
        components = parsed.get("components")
        self.assertIsInstance(
            components,
            dict,
            "agy output 'components' must be a dict (got {0!r})".format(components),
        )
        skills_count = components.get("skills", 0)
        agents_count = components.get("agents", 0)
        self.assertIsInstance(skills_count, int)
        self.assertNotIsInstance(skills_count, bool)
        self.assertGreaterEqual(skills_count, len(h.EXPECTED_SKILLS))
        self.assertIsInstance(agents_count, int)
        self.assertNotIsInstance(agents_count, bool)
        self.assertGreaterEqual(agents_count, 3)

    def test_T4_02_scripts_validate_package_e2e(self) -> None:
        root = h.get_target_root()
        script = root / "scripts" / "validate_package.py"
        self.assertTrue(script.is_file(), "Missing scripts/validate_package.py")
        proc = h.run_validate_package_cli(script, root)
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        self.assertEqual(
            proc.returncode,
            0,
            "scripts/validate_package.py failed with rc={0}:\n{1}".format(
                proc.returncode, combined
            ),
        )
        self.assertNotRegex(
            combined,
            re.compile(r"\b(FAIL|ERROR|Traceback)\b"),
            "scripts/validate_package.py reported failure text despite exit 0:\n{0}".format(
                combined
            ),
        )

    def test_T4_03_rubric_criterion_1_patterns_and_antigravity(self) -> None:
        """Rubric Criterion 1: All 5 X patterns + 2 YouTube patterns + 11 citations + Antigravity invocation."""
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)

        source_doc = h.require_file_text(self, root / "docs" / "source-analysis.md")
        guide_doc = h.require_file_text(self, root / "docs" / "pattern-selection-guide.md")
        orch_prompt = h.require_file_text(self, root / "prompts" / "orchestration-patterns.md")
        orch_skill = h.require_file_text(self, skills_dir / "orchestrate" / "SKILL.md")
        council_skill = h.require_file_text(self, skills_dir / "council-design" / "SKILL.md")
        bon_skill = h.require_file_text(self, skills_dir / "best-of-n" / "SKILL.md")

        for cid in h.ELEVEN_CITATIONS:
            self.assertIn(cid.lower(), source_doc.lower())

        self.assertRegex(
            guide_doc,
            re.compile(r"single[- ]?(?:thread|agent)", re.IGNORECASE),
            "docs/pattern-selection-guide.md missing single-agent/single-thread baseline",
        )
        self.assertRegex(
            guide_doc,
            re.compile(
                r"(beats?\s+(?:a\s+)?single[- ]?agent|hurts?\s+vs\.?\s+single[- ]?agent|single[- ]?agent\s+vs)",
                re.IGNORECASE,
            ),
            "docs/pattern-selection-guide.md missing single-agent vs multi-agent comparison",
        )
        self.assertRegex(
            source_doc,
            re.compile(r"single[- ]?(?:thread|agent)", re.IGNORECASE),
            "docs/source-analysis.md missing single-agent/single-thread baseline",
        )
        self.assertRegex(
            source_doc,
            re.compile(
                r"(outperforms?\s+a\s+single\s+(?:thread|agent)|vs\.?\s+one\s+agent|versus\s+one\s+agent)",
                re.IGNORECASE,
            ),
            "docs/source-analysis.md missing single-agent comparison",
        )

        for label, doc_text in (
            ("docs/source-analysis.md", source_doc),
            ("prompts/orchestration-patterns.md", orch_prompt),
        ):
            for pat in (
                r"single[- ]?(?:thread|agent)",
                r"builder.{0,20}verifier",
                r"\blanes?\b",
                r"best[- ]of[- ]n",
                r"council\s+of\s+models",
                r"team\s+of\s+(?:specialist\s+)?reviewers",
                r"\bverbatim\b",
                r"super\s*team",
            ):
                self.assertRegex(
                    doc_text,
                    re.compile(pat, re.IGNORECASE | re.DOTALL),
                    "{0} missing pattern {1}".format(label, pat),
                )

        for prim in (r"/swarm", r"/run-workflow", r"SKILL\.md"):
            self.assertRegex(guide_doc, re.compile(prim, re.IGNORECASE))
        for cmd in (
            "/system-design-first",
            "/council-design",
            "/best-of-n",
            "/red-green-verify",
            "/deslop-review",
            "/goated-prompts",
        ):
            self.assertRegex(
                orch_skill,
                re.compile(r"(?<![A-Za-z0-9_/-])" + re.escape(cmd) + r"(?![A-Za-z0-9_-])"),
                "skills/orchestrate/SKILL.md missing route " + cmd,
            )
        self.assertRegex(orch_skill, re.compile(r"/swarm", re.IGNORECASE))
        self.assertRegex(orch_skill, re.compile(r"/run-workflow", re.IGNORECASE))
        self.assertRegex(council_skill, re.compile(r"\bblind\b", re.IGNORECASE))
        self.assertRegex(council_skill, re.compile(r"\bverbatim\b", re.IGNORECASE))
        self.assertRegex(bon_skill, re.compile(r"(worktree|branch)", re.IGNORECASE))
        self.assertRegex(bon_skill, re.compile(r"(deterministic|eval)", re.IGNORECASE))

    def test_T4_04_rubric_criterion_2_deslop_multi_family_triage(self) -> None:
        """Rubric Criterion 2: Deslop prompt evaluated & integrated with multi-family coordinated ROI review."""
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        agents_dir = h.require_agents_dir(self, root)

        eval_doc = h.require_file_text(self, root / "docs" / "workflow-evaluations.md")
        deslop_prompt = h.require_file_text(
            self, root / "prompts" / "deslop-multi-family-review.md"
        )
        deslop_data, _, deslop_skill = h.require_frontmatter(
            self, skills_dir / "deslop-review" / "SKILL.md", "skills/deslop-review/SKILL.md"
        )
        self.assertIs(
            deslop_data.get("disable-model-invocation"),
            True,
            "skills/deslop-review/SKILL.md must set disable-model-invocation: true",
        )
        lenses_doc = h.require_file_text(
            self, skills_dir / "deslop-review" / "references" / "reviewer-lenses.md"
        )
        simp_data, simplifier, _ = h.require_frontmatter(
            self, agents_dir / "deslop-simplifier.md", "agents/deslop-simplifier.md"
        )
        rec_data, reconciler, _ = h.require_frontmatter(
            self, agents_dir / "review-reconciler.md", "agents/review-reconciler.md"
        )
        for aname, adata in (("deslop-simplifier", simp_data), ("review-reconciler", rec_data)):
            tools = adata.get("tools", [])
            self.assertIsInstance(tools, list)
            self.assertGreater(len(tools), 0)
            for wt in h.WRITE_TOOLS:
                self.assertNotIn(wt, tools, "{0} must be read-only (found {1})".format(aname, wt))

        for label, txt in (
            ("docs/workflow-evaluations.md", eval_doc),
            ("prompts/deslop-multi-family-review.md", deslop_prompt),
            ("skills/deslop-review/SKILL.md", deslop_skill),
        ):
            self.assertTrue(
                h.contains_verbatim_anchor(txt, h.VERBATIM_DESLOP_PROMPT),
                "{0} missing verbatim deslop prompt".format(label),
            )
            self.assertRegex(
                txt,
                re.compile(r"(multi[- ]?family|model\s+famil)", re.IGNORECASE),
                "{0} missing multi-family guidance".format(label),
            )
            self.assertRegex(
                txt,
                re.compile(r"(single[- ]?(?:model|family)|fallback)", re.IGNORECASE),
                "{0} missing single-family fallback".format(label),
            )
        for label, txt in (
            ("agents/review-reconciler.md", reconciler),
            ("skills/deslop-review/SKILL.md", deslop_skill),
            ("skills/deslop-review/references/reviewer-lenses.md", lenses_doc),
            ("prompts/deslop-multi-family-review.md", deslop_prompt),
        ):
            self.assertRegex(
                txt,
                re.compile(r"(worth\s+doing|\broi\b)", re.IGNORECASE),
                "{0} missing worth-doing / ROI guidance".format(label),
            )
            self.assertRegex(
                txt,
                re.compile(r"reconcil", re.IGNORECASE),
                "{0} missing reconciliation guidance".format(label),
            )
            for bucket_pat in (r"worth\s+doing\s+now", r"\bdefer\b", r"\bskip\b"):
                self.assertRegex(
                    txt,
                    re.compile(bucket_pat, re.IGNORECASE),
                    "{0} missing ROI triage bucket ({1})".format(label, bucket_pat),
                )
        self.assertRegex(simplifier, re.compile(r"read[- ]only", re.IGNORECASE))
        self.assertRegex(reconciler, re.compile(r"read[- ]only", re.IGNORECASE))
        self.assertRegex(
            reconciler,
            re.compile(r"(single[- ]?family|never\s+fabricate\s+cross[- ]family)", re.IGNORECASE),
        )

    def test_T4_05_rubric_criterion_3_red_green_preloop(self) -> None:
        """Rubric Criterion 3: Red-Green verification-before-implementation integrated with Pattern 1 & 3."""
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        agents_dir = h.require_agents_dir(self, root)

        eval_doc = h.require_file_text(self, root / "docs" / "workflow-evaluations.md")
        rg_prompt = h.require_file_text(self, root / "prompts" / "red-green-preloop.md")
        rg_skill = h.require_file_text(self, skills_dir / "red-green-verify" / "SKILL.md")
        verifier = h.require_file_text(self, agents_dir / "independent-verifier.md")

        eval_headings = h.extract_headings_with_lines(eval_doc)
        eval_lines = eval_doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        wf_b = [p for p, (_, lvl, t) in enumerate(eval_headings) if lvl == 2 and t.startswith("Workflow B")]
        self.assertTrue(wf_b, "docs/workflow-evaluations.md missing '## Workflow B'")
        eval_wf_b = h.extract_section_slice(eval_lines, eval_headings, wf_b[0])

        for label, txt, phase_a_re, phase_b_re in (
            (
                "docs/workflow-evaluations.md [Workflow B]",
                eval_wf_b,
                r"\*\*Phase\s+A\b[^\n]*Red",
                r"\*\*Phase\s+B\b[^\n]*Green",
            ),
            (
                "prompts/red-green-preloop.md",
                rg_prompt,
                r"##+\s*Phase\s+A\b[^\n]*Red",
                r"##+\s*Phase\s+B\b[^\n]*Green",
            ),
            (
                "skills/red-green-verify/SKILL.md",
                rg_skill,
                r"##+\s*Phase\s+A\b[^\n]*Red",
                r"##+\s*Phase\s+B\b[^\n]*Green",
            ),
        ):
            self.assertRegex(txt, re.compile(r"\bred\b", re.IGNORECASE), label)
            self.assertRegex(txt, re.compile(r"\bgreen\b", re.IGNORECASE), label)
            self.assertRegex(txt, re.compile(r"seam", re.IGNORECASE), label)
            self.assertRegex(txt, re.compile(r"best[- ]of[- ]n", re.IGNORECASE), label)
            phase_a_m = re.search(phase_a_re, txt, re.IGNORECASE)
            phase_b_m = re.search(phase_b_re, txt, re.IGNORECASE)
            self.assertIsNotNone(phase_a_m, "{0} missing Phase A (Red)".format(label))
            self.assertIsNotNone(phase_b_m, "{0} missing Phase B (Green)".format(label))
            assert phase_a_m is not None and phase_b_m is not None
            self.assertLess(
                phase_a_m.start(),
                phase_b_m.start(),
                "{0}: Phase A (Red) must precede Phase B (Green)".format(label),
            )
            phase_a_slice = txt[phase_a_m.start() : phase_b_m.start()]
            self.assertRegex(
                phase_a_slice,
                re.compile(
                    r"(?:before\s+editing\s+any\s+implementation|do\s+not\s+edit\s+(?:production|implementation)|no\s+implementation\s+edits)",
                    re.IGNORECASE,
                ),
                "{0}: Phase A missing pre-implementation prohibition".format(label),
            )
            self.assertNotRegex(
                txt,
                re.compile(
                    r"\b(?:red\s+(?:check|test)|phase\s+a)\s+after\s+(?:editing|writing)\s+implementation\b",
                    re.IGNORECASE,
                ),
                "{0}: inverted Red-after-implementation order detected".format(label),
            )

        self.assertRegex(rg_skill, re.compile(r"independent[- ]verifier", re.IGNORECASE))
        self.assertRegex(verifier, re.compile(r"(red[- ]green|phase\s+a|seam)", re.IGNORECASE))

    def test_T4_06_rubric_criterion_4_goated_prompts_reusable(self) -> None:
        """Rubric Criterion 4 & AC3: Goated Prompts preserves intent/terminology as reusable history-free workflow."""
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)

        eval_doc = h.require_file_text(self, root / "docs" / "workflow-evaluations.md")
        gp_prompt = h.require_file_text(self, root / "prompts" / "goated-prompts-extractor.md")
        gp_skill_path = skills_dir / "goated-prompts" / "SKILL.md"
        gp_data, _, gp_skill = h.require_frontmatter(self, gp_skill_path)
        gp_template = h.require_file_text(
            self, skills_dir / "goated-prompts" / "resources" / "goated-prompts-template.md"
        )

        self.assertIs(gp_data.get("disable-model-invocation"), True)
        for label, txt in (
            ("docs/workflow-evaluations.md", eval_doc),
            ("prompts/goated-prompts-extractor.md", gp_prompt),
            ("skills/goated-prompts/SKILL.md", gp_skill),
        ):
            self.assertTrue(
                h.contains_verbatim_anchor(txt, h.VERBATIM_GOATED_PROMPT),
                "{0} missing verbatim goated prompts meta-prompt".format(label),
            )
            self.assertRegex(
                txt,
                re.compile(r"(user[- ]supplied|pasted|explicit\s+(?:runtime\s+)?consent)", re.IGNORECASE),
                "{0} missing user-supplied/consent guardrail".format(label),
            )
        gp_skill_non_quote = re.sub(r"^\s*>.*$", "", gp_skill, flags=re.MULTILINE)
        for label, txt in (
            ("skills/goated-prompts/SKILL.md (instructions)", gp_skill_non_quote),
            ("skills/goated-prompts/resources/goated-prompts-template.md", gp_template),
        ):
            for cat in (
                r"simplification\s*/\s*complexity\s+reduction",
                r"making\s+changes\s+in\s+particular\s+ways",
                r"explaining\s+things\s+in\s+particular\s+ways",
                r"changing\s+ways\s+of\s+communicating",
            ):
                self.assertRegex(
                    txt,
                    re.compile(cat, re.IGNORECASE),
                    "{0} missing terminology category ({1})".format(label, cat),
                )
        for label, txt in (
            ("docs/workflow-evaluations.md", eval_doc),
            ("prompts/goated-prompts-extractor.md", gp_prompt),
        ):
            self.assertIn("/learn", txt, "{0} missing Antigravity /learn contrast".format(label))

    def test_T4_07_cold_start_isolated_fixture_red_capability(self) -> None:
        """Verify suite fails cleanly (0 errors, >0 failures) on empty fixture without touching target root."""
        root = h.get_target_root()
        runner = Path(__file__).resolve().parent / "run_e2e.py"
        self.assertTrue(runner.is_file(), "Missing tests/run_e2e.py")

        before_snapshot = h.snapshot_tree(root)
        try:
            with tempfile.TemporaryDirectory() as empty_dir:
                for tier in ("1", "2"):
                    proc = subprocess.run(
                        [sys.executable, "-B", str(runner), "--tier", tier, "--root", empty_dir],
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
                    self.assertNotEqual(
                        proc.returncode,
                        0,
                        "Tier {0} unexpectedly passed on empty fixture".format(tier),
                    )
                    error_headers = re.findall(r"^ERROR:\s+test_", combined, re.MULTILINE)
                    self.assertEqual(
                        len(error_headers),
                        0,
                        "Tier {0} raised unhandled ERRORs on empty fixture:\n{1}".format(
                            tier, combined
                        ),
                    )
                    self.assertNotRegex(
                        combined,
                        re.compile(r"\berrors=[1-9]\d*"),
                        "Tier {0} summary reported errors on empty fixture:\n{1}".format(
                            tier, combined
                        ),
                    )
                    fail_headers = re.findall(r"^FAIL:\s+test_", combined, re.MULTILINE)
                    self.assertGreater(
                        len(fail_headers),
                        0,
                        "Tier {0} produced 0 FAILs on empty fixture:\n{1}".format(
                            tier, combined
                        ),
                    )
        finally:
            after_snapshot = h.snapshot_tree(root)
            self.assertEqual(
                before_snapshot,
                after_snapshot,
                "Cold-start Red capability check mutated target root {0}".format(root),
            )
