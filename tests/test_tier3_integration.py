"""Tier 3: Cross-Feature Combination E2E Tests (9 integration tests)."""

import re
import unittest
from typing import Dict, List, Set

try:
    from tests import e2e_helpers as h
except ImportError:
    import e2e_helpers as h


class TestTier3CrossFeatureIntegration(unittest.TestCase):
    """Cross-feature integration checks across docs, prompts, skills, agents, and manifest."""

    def test_T3_01_all_relative_markdown_links_resolve(self) -> None:
        root = h.get_target_root().resolve()
        md_files = h.collect_package_markdown_files(root)
        self.assertGreater(
            len(md_files),
            0,
            "No deliverable Markdown files found under {0}".format(root),
        )
        broken: List[str] = []
        slug_cache: Dict[object, Set[str]] = {}
        for md_file in md_files:
            text = h.require_file_text(self, md_file)
            for target, fragment in h.extract_markdown_links_and_fragments(text):
                if not target:
                    if fragment:
                        resolved_self = md_file.resolve()
                        if resolved_self not in slug_cache:
                            slug_cache[resolved_self] = h.extract_heading_slugs(text)
                        if fragment.lower() not in slug_cache[resolved_self]:
                            broken.append(
                                "{0}: broken heading anchor -> #{1}".format(
                                    md_file.relative_to(root), fragment
                                )
                            )
                    continue
                resolved = (md_file.parent / target).resolve()
                try:
                    resolved.relative_to(root)
                except ValueError:
                    broken.append(
                        "{0}: link escapes package root -> {1}".format(
                            md_file.relative_to(root), target
                        )
                    )
                    continue
                if not resolved.exists():
                    broken.append(
                        "{0}: broken link -> {1}".format(
                            md_file.relative_to(root), target
                        )
                    )
                    continue
                if fragment and resolved.is_file() and resolved.suffix.lower() == ".md":
                    if resolved not in slug_cache:
                        t_text = h.require_file_text(self, resolved)
                        slug_cache[resolved] = h.extract_heading_slugs(t_text)
                    if fragment.lower() not in slug_cache[resolved]:
                        broken.append(
                            "{0}: broken heading anchor -> {1}#{2}".format(
                                md_file.relative_to(root), target, fragment
                            )
                        )
        self.assertEqual(broken, [], "Broken relative Markdown links:\n" + "\n".join(broken))

    def test_T3_02_slash_command_index_consistency(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        readme = h.require_file_text(self, root / "README.md", "README.md")
        orch = h.require_file_text(
            self, skills_dir / "orchestrate" / "SKILL.md", "skills/orchestrate/SKILL.md"
        )
        _, manifest = h.require_manifest(self, root)

        for skill in h.EXPECTED_SKILLS:
            self.assertTrue(
                (skills_dir / skill / "SKILL.md").is_file(),
                "Missing skill SKILL.md for {0}".format(skill),
            )
            self.assertRegex(
                readme,
                re.compile(r"(?<![A-Za-z0-9_-])/" + re.escape(skill) + r"(?![A-Za-z0-9_-])"),
                "README.md missing /{0} command index entry".format(skill),
            )
            if skill == "orchestrate":
                orch_data, _, _ = h.require_frontmatter(
                    self, skills_dir / "orchestrate" / "SKILL.md", "skills/orchestrate/SKILL.md"
                )
                self.assertEqual(orch_data.get("name"), "orchestrate")
            else:
                self.assertRegex(
                    orch,
                    re.compile(r"(?<![A-Za-z0-9_/-])/" + re.escape(skill) + r"(?![A-Za-z0-9_-])"),
                    "skills/orchestrate/SKILL.md missing route /{0}".format(skill),
                )

        if "skills" in manifest:
            self.assertIsInstance(
                manifest["skills"],
                list,
                "plugin.json 'skills' must be a list when present",
            )
            joined = "\n".join(str(x) for x in manifest["skills"])
            for skill in h.EXPECTED_SKILLS:
                self.assertIn(
                    skill,
                    joined,
                    "plugin.json explicit 'skills' array missing {0}".format(skill),
                )

    def test_T3_03_red_green_to_best_of_n_and_builder_verifier_bridge(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        evals = h.require_file_text(self, root / "docs" / "workflow-evaluations.md")
        prompt = h.require_file_text(self, root / "prompts" / "red-green-preloop.md")
        rg_skill = h.require_file_text(self, skills_dir / "red-green-verify" / "SKILL.md")
        bon_skill = h.require_file_text(self, skills_dir / "best-of-n" / "SKILL.md")

        evals_headings = h.extract_headings_with_lines(evals)
        evals_lines = evals.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        wf_b_positions = [
            pos for pos, (_, lvl, ttl) in enumerate(evals_headings)
            if lvl == 2 and ttl.startswith("Workflow B")
        ]
        self.assertTrue(wf_b_positions, "docs/workflow-evaluations.md missing '## Workflow B' heading")
        evals_wf_b = h.extract_section_slice(evals_lines, evals_headings, wf_b_positions[0])

        for name, text in (
            ("docs/workflow-evaluations.md [Workflow B]", evals_wf_b),
            ("prompts/red-green-preloop.md", prompt),
            ("skills/red-green-verify/SKILL.md", rg_skill),
        ):
            self.assertRegex(
                text,
                re.compile(r"(independent[- ]verifier|builder.{0,20}verifier|pattern\s*1)", re.IGNORECASE),
                "{0} must connect Red-Green to Builder+Verifier (Pattern 1)".format(name),
            )
            self.assertRegex(
                text,
                re.compile(r"(best[- ]of[- ]n|pattern\s*3)", re.IGNORECASE),
                "{0} must connect Red-Green to Best of N (Pattern 3)".format(name),
            )

        self.assertRegex(
            bon_skill,
            re.compile(r"(?<![A-Za-z0-9_/-])/red-green-verify(?![A-Za-z0-9_-])"),
            "skills/best-of-n/SKILL.md must reference /red-green-verify",
        )

    def test_T3_04_deslop_to_multi_family_reconciliation_integration(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        agents_dir = h.require_agents_dir(self, root)

        deslop_skill = h.require_file_text(self, skills_dir / "deslop-review" / "SKILL.md")
        lenses = h.require_file_text(
            self, skills_dir / "deslop-review" / "references" / "reviewer-lenses.md"
        )
        deslop_prompt = h.require_file_text(
            self, root / "prompts" / "deslop-multi-family-review.md"
        )
        _, simplifier_body, _ = h.require_frontmatter(
            self, agents_dir / "deslop-simplifier.md", "agents/deslop-simplifier.md"
        )
        _, reconciler_body, _ = h.require_frontmatter(
            self, agents_dir / "review-reconciler.md", "agents/review-reconciler.md"
        )

        self.assertTrue(h.contains_verbatim_anchor(deslop_skill, h.VERBATIM_DESLOP_PROMPT))
        self.assertTrue(h.contains_verbatim_anchor(deslop_prompt, h.VERBATIM_DESLOP_PROMPT))
        self.assertIn("deslop-simplifier", deslop_skill)
        self.assertIn("review-reconciler", deslop_skill)
        for lens_heading in (
            "Simplification & Deslop",
            "Architecture & Seams",
            "Edge Cases & Correctness",
            "Security & Test Integrity",
        ):
            self.assertIn(
                lens_heading,
                lenses,
                "reviewer-lenses.md missing lens heading '{0}'".format(lens_heading),
            )
        self.assertRegex(simplifier_body, re.compile(r"(deslop|simplif|tree[- ]?shak)", re.IGNORECASE))
        self.assertRegex(
            reconciler_body,
            re.compile(r"(worth\s+doing|roi|skip|defer|reconcil)", re.IGNORECASE),
        )

    def test_T3_05_pattern6_verbatim_handoff_in_council_and_orchestrate(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        files = {
            "docs/source-analysis.md": h.require_file_text(self, root / "docs" / "source-analysis.md"),
            "prompts/orchestration-patterns.md": h.require_file_text(
                self, root / "prompts" / "orchestration-patterns.md"
            ),
            "skills/council-design/SKILL.md": h.require_file_text(
                self, skills_dir / "council-design" / "SKILL.md"
            ),
            "skills/orchestrate/SKILL.md": h.require_file_text(
                self, skills_dir / "orchestrate" / "SKILL.md"
            ),
        }
        for label, text in files.items():
            positive_verbatim = any(
                not re.search(
                    r"\b(?:do\s+not|don't|never|avoid|skip)\b[^.\n]{0,40}$",
                    text[max(0, m.start() - 50) : m.start()],
                    re.IGNORECASE,
                )
                for m in re.finditer(r"\bverbatim\b", text, re.IGNORECASE)
            )
            self.assertTrue(
                positive_verbatim,
                "{0} missing positive Pattern 6 verbatim pass-through guidance".format(label),
            )
            self.assertRegex(
                text,
                re.compile(r"(paraphras|middle[- ]manager|exact\s+(?:user|request|prompt)|without\s+summariz)", re.IGNORECASE),
                "{0} missing anti-paraphrasing / exact-request rationale".format(label),
            )

    def test_T3_06_model_family_role_and_single_model_fallback_consistency(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        targets = {
            "docs/pattern-selection-guide.md": h.require_file_text(
                self, root / "docs" / "pattern-selection-guide.md"
            ),
            "prompts/orchestration-patterns.md": h.require_file_text(
                self, root / "prompts" / "orchestration-patterns.md"
            ),
            "prompts/deslop-multi-family-review.md": h.require_file_text(
                self, root / "prompts" / "deslop-multi-family-review.md"
            ),
            "skills/council-design/SKILL.md": h.require_file_text(
                self, skills_dir / "council-design" / "SKILL.md"
            ),
            "skills/deslop-review/SKILL.md": h.require_file_text(
                self, skills_dir / "deslop-review" / "SKILL.md"
            ),
        }
        for label, text in targets.items():
            self.assertRegex(
                text,
                re.compile(r"(model[- ]?famil|family\s+[abc])", re.IGNORECASE),
                "{0} missing abstract Model-Family Role definitions".format(label),
            )
            self.assertRegex(
                text,
                re.compile(r"(single[- ]?(?:model|family)|fallback)", re.IGNORECASE),
                "{0} missing single-family fallback guidance".format(label),
            )

    def test_T3_07_super_team_loop_lifecycle_composition(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)

        def _extract_p7_section(text: str, heading_re: str) -> str:
            headings = h.extract_headings_with_lines(text)
            lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            positions = [pos for pos, (_, _, ttl) in enumerate(headings) if re.search(heading_re, ttl, re.IGNORECASE)]
            if not positions:
                return ""
            return "\n".join(
                lines[headings[p][0]] + "\n" + h.extract_section_slice(lines, headings, p)
                for p in positions
            )

        source_text = h.require_file_text(self, root / "docs" / "source-analysis.md")
        source_p7 = _extract_p7_section(source_text, r"Pattern\s*7|Super\s*Team")
        self.assertTrue(bool(source_p7), "docs/source-analysis.md missing Pattern 7 section")

        orch_prompt_text = h.require_file_text(self, root / "prompts" / "orchestration-patterns.md")
        orch_prompt_p7 = _extract_p7_section(orch_prompt_text, r"Pattern\s*7|Super\s*Team")
        self.assertTrue(bool(orch_prompt_p7), "prompts/orchestration-patterns.md missing Pattern 7 section")

        guide_text = h.require_file_text(self, root / "docs" / "pattern-selection-guide.md")
        guide_lines = guide_text.splitlines()
        guide_p7_chunks = [
            "\n".join(guide_lines[max(0, i - 1) : min(len(guide_lines), i + 4)])
            for i, ln in enumerate(guide_lines)
            if re.search(r"pattern\s*7|super\s*team", ln, re.IGNORECASE)
        ]
        guide_p7 = "\n".join(guide_p7_chunks)
        self.assertTrue(bool(guide_p7), "docs/pattern-selection-guide.md missing Pattern 7 / Super Team blocks")

        orch_skill_text = h.require_file_text(self, skills_dir / "orchestrate" / "SKILL.md")
        orch_skill_lines = orch_skill_text.splitlines()
        orch_skill_p7 = "\n".join(
            ln for ln in orch_skill_lines if re.search(r"7\.\s*super\s*team|super\s*team", ln, re.IGNORECASE)
        )
        self.assertTrue(bool(orch_skill_p7), "skills/orchestrate/SKILL.md missing Pattern 7 Super Team entry")

        for label, raw_full, scoped in (
            ("docs/source-analysis.md [Pattern 7]", source_text, source_p7),
            ("docs/pattern-selection-guide.md [Pattern 7]", guide_text, guide_p7),
            ("prompts/orchestration-patterns.md [Pattern 7]", orch_prompt_text, orch_prompt_p7),
            ("skills/orchestrate/SKILL.md [Pattern 7]", orch_skill_text, orch_skill_p7),
        ):
            self.assertRegex(
                scoped,
                re.compile(r"super\s*team", re.IGNORECASE),
                "{0} missing Super Team reference".format(label),
            )
            self.assertNotRegex(
                raw_full,
                re.compile(
                    r"\b(?:never\s+use|avoid|do\s+not\s+use|don't\s+use)\s+(?:the\s+)?super\s*team\b",
                    re.IGNORECASE,
                ),
                "{0} must not blanket-negate Pattern 7 Super Team".format(label),
            )
            self.assertRegex(scoped, re.compile(r"council", re.IGNORECASE), label)
            self.assertRegex(
                scoped,
                re.compile(r"(builder.{0,20}verifier|red[- ]green|pattern\s*1)", re.IGNORECASE | re.DOTALL),
                label,
            )
            self.assertRegex(
                scoped,
                re.compile(r"(team\s+of\s+reviewers|deslop[- ]review|review)", re.IGNORECASE),
                label,
            )

    def test_T3_08_verbatim_anchors_consistent_across_docs_prompts_skills(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)

        deslop_files = {
            "docs/workflow-evaluations.md": h.require_file_text(
                self, root / "docs" / "workflow-evaluations.md"
            ),
            "prompts/deslop-multi-family-review.md": h.require_file_text(
                self, root / "prompts" / "deslop-multi-family-review.md"
            ),
            "skills/deslop-review/SKILL.md": h.require_file_text(
                self, skills_dir / "deslop-review" / "SKILL.md"
            ),
        }
        for label, text in deslop_files.items():
            self.assertTrue(
                h.contains_verbatim_anchor(text, h.VERBATIM_DESLOP_PROMPT),
                "Verbatim Deslop prompt mismatch/missing in {0}".format(label),
            )

        goated_files = {
            "docs/workflow-evaluations.md": deslop_files["docs/workflow-evaluations.md"],
            "prompts/goated-prompts-extractor.md": h.require_file_text(
                self, root / "prompts" / "goated-prompts-extractor.md"
            ),
            "skills/goated-prompts/SKILL.md": h.require_file_text(
                self, skills_dir / "goated-prompts" / "SKILL.md"
            ),
        }
        for label, text in goated_files.items():
            self.assertTrue(
                h.contains_verbatim_anchor(text, h.VERBATIM_GOATED_PROMPT),
                "Verbatim Goated Prompts meta-prompt mismatch/missing in {0}".format(label),
            )

    def test_T3_09_custom_agents_referenced_by_skills(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        agents_dir = h.require_agents_dir(self, root)

        for stem in h.EXPECTED_AGENTS:
            self.assertTrue(
                (agents_dir / (stem + ".md")).is_file(),
                "Missing agent definition agents/{0}.md".format(stem),
            )

        deslop_skill = h.require_file_text(self, skills_dir / "deslop-review" / "SKILL.md")
        rg_skill = h.require_file_text(self, skills_dir / "red-green-verify" / "SKILL.md")
        readme = h.require_file_text(self, root / "README.md")
        orch_skill = h.require_file_text(self, skills_dir / "orchestrate" / "SKILL.md")

        self.assertIn("deslop-simplifier", deslop_skill)
        self.assertIn("review-reconciler", deslop_skill)
        self.assertIn("independent-verifier", rg_skill)
        for stem in h.EXPECTED_AGENTS:
            self.assertRegex(
                readme,
                re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(stem) + r"(?![A-Za-z0-9_-])"),
                "Agent '{0}' is not indexed in README.md".format(stem),
            )
            self.assertRegex(
                readme + "\n" + orch_skill,
                re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(stem) + r"(?![A-Za-z0-9_-])"),
                "Agent '{0}' is not indexed in README.md or orchestrate/SKILL.md".format(stem),
            )
