"""Tier 1: Feature Coverage E2E Tests (42 tests across Features F1-F7)."""

import ast
import io
import re
import tokenize
import unittest

try:
    from tests import e2e_helpers as h
except ImportError:
    import e2e_helpers as h


class TestTier1Feature1SourceAnalysis(unittest.TestCase):
    """Feature 1: X Post & YouTube Source Analysis (docs/source-analysis.md)."""

    def _read_source_analysis(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self, root / "docs" / "source-analysis.md", "docs/source-analysis.md"
        )

    def test_T1_F1_01_file_and_sources(self) -> None:
        text = self._read_source_analysis()
        lines = text.splitlines()
        self.assertGreaterEqual(
            len(lines),
            100,
            "docs/source-analysis.md should be substantive (>= 100 lines)",
        )
        self.assertRegex(
            text,
            r"(2123428849262248255|2123426521989672960)",
            "Missing Google Cloud X post/article ID in docs/source-analysis.md",
        )
        self.assertIn(
            "IA6tr2Vq-3s",
            text,
            "Missing YouTube video ID IA6tr2Vq-3s in docs/source-analysis.md",
        )

    def test_T1_F1_02_five_x_patterns_and_baseline(self) -> None:
        text = self._read_source_analysis()
        patterns = {
            "Single Thread baseline": r"single[- ]?(?:thread|agent)",
            "Pattern 1 Builder+Verifier": r"(?:separate.*builder.*verifier|builder\s*(?:\+|&|and|/)\s*verifier)",
            "Pattern 2 Split Work into Lanes": r"(?:split.*work.*lanes?|split.*into\s+lanes)",
            "Pattern 3 Best of N": r"best[- ]of[- ]n",
            "Pattern 4 Council of Models": r"council\s+of\s+models",
            "Pattern 5 Team of Reviewers": r"team\s+of\s+reviewers",
        }
        for label, pattern in patterns.items():
            self.assertRegex(
                text,
                re.compile(pattern, re.IGNORECASE | re.DOTALL),
                "Missing {0} in docs/source-analysis.md".format(label),
            )

    def test_T1_F1_03_two_youtube_patterns(self) -> None:
        text = self._read_source_analysis()
        self.assertRegex(
            text,
            re.compile(r"(pass\s+instructions?\s+verbatim|verbatim\s+pass[- ]through)", re.IGNORECASE),
            "Missing YouTube Pattern 6 (Pass instructions verbatim)",
        )
        self.assertRegex(
            text,
            re.compile(r"(middle[- ]manager|paraphras|lossy|summariz)", re.IGNORECASE),
            "Missing middle-manager / paraphrasing loss analysis for Pattern 6",
        )
        self.assertRegex(
            text,
            re.compile(r"(super\s+team|super[- ]team\s+(?:agent\s+)?loop)", re.IGNORECASE),
            "Missing YouTube Pattern 7 (Super team loop)",
        )

    def test_T1_F1_04_eleven_exact_citations(self) -> None:
        text = self._read_source_analysis()
        lowered = text.lower()
        missing = [cid for cid in h.ELEVEN_CITATIONS if cid.lower() not in lowered]
        self.assertEqual(
            missing,
            [],
            "Missing exact research citations in docs/source-analysis.md: {0}".format(missing),
        )

    def test_T1_F1_05_quantitative_claims_and_coordination_tax(self) -> None:
        text = self._read_source_analysis()
        self.assertRegex(
            text,
            re.compile(r"coordination\s+(?:tax|overhead)|curse\s+of\s+coordination", re.IGNORECASE),
            "Missing coordination tax discussion in docs/source-analysis.md",
        )
        metrics = [
            ("30% overlapping drop", r"(?<!\d)30\s*%"),
            ("39% sequential loss", r"(?<!\d)39\s*%"),
            ("70% sequential loss", r"(?<!\d)70\s*%"),
            ("80.8% independent gain", r"(?<!\d)80\.8\s*%"),
            ("15.9% baseline", r"(?<!\d)15\.9\s*%"),
            ("56% Best-of-N lift", r"(?<!\d)56\s*%"),
            ("35% perspective gain", r"(?<!\d)35\s*%"),
        ]
        for label, pat in metrics:
            self.assertRegex(
                text,
                re.compile(pat),
                "Missing quantitative metric ({0}) in docs/source-analysis.md".format(label),
            )

    def test_T1_F1_06_demo_and_visual_slide_caveat(self) -> None:
        text = self._read_source_analysis()
        self.assertRegex(
            text,
            re.compile(r"(80,?000|80\s*k)\s*(?:lines|loc)?", re.IGNORECASE),
            "Missing 80k LOC demo observation in docs/source-analysis.md",
        )
        self.assertRegex(
            text,
            re.compile(r"6[-\s]*(?:b|billion)\b.{0,15}token", re.IGNORECASE),
            "Missing 6B token demo observation in docs/source-analysis.md",
        )
        self.assertRegex(
            text,
            re.compile(
                r"(visual|slide|diagram|flowchart|asr|auto[- ]?generated\s+caption|transcript).{0,160}(caveat|asr|ocr|caption|unreadable|phonetic|audio|ambigu)",
                re.IGNORECASE | re.DOTALL,
            ),
            "Missing visual-slide / ASR transcript caveat in docs/source-analysis.md",
        )


class TestTier1Feature2PatternSelection(unittest.TestCase):
    """Feature 2: Pattern Selection & Antigravity Mapping (docs/pattern-selection-guide.md)."""

    def _read_guide(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self,
            root / "docs" / "pattern-selection-guide.md",
            "docs/pattern-selection-guide.md",
        )

    def test_T1_F2_01_file_and_decision_routing(self) -> None:
        text = self._read_guide()
        self.assertGreaterEqual(
            len(text.splitlines()),
            60,
            "docs/pattern-selection-guide.md should be substantive (>= 60 lines)",
        )
        required_nodes = [
            ("Simple -> Single Thread", r"simple.*single[- ]?(?:thread|agent)"),
            ("Medium -> Builder+Verifier", r"medium.*builder.*verifier"),
            ("Independent -> Lanes", r"independent.*lanes?"),
            ("Deterministic -> Best of N", r"deterministic.*best[- ]of[- ]n"),
            ("Open-ended -> Council", r"open[- ]?ended.*council"),
            ("Large change -> Team of Reviewers", r"large.*team\s+of\s+reviewers"),
        ]
        for label, pat in required_nodes:
            self.assertRegex(
                text,
                re.compile(pat, re.IGNORECASE | re.DOTALL),
                "Missing routing rule ({0}) in docs/pattern-selection-guide.md".format(label),
            )

    def test_T1_F2_02_when_beats_single_agent_and_when_hurts(self) -> None:
        text = self._read_guide()
        self.assertRegex(
            text,
            re.compile(
                r"(when.*beats?\s+(?:a\s+)?single[- ]?agent|beats?\s+(?:a\s+)?single[- ]?agent|single[- ]?agent\s+vs|hurts?\s+vs\.?\s+single[- ]?agent)",
                re.IGNORECASE,
            ),
            "Missing Single Agent vs Multi-Agent comparison",
        )
        for guard in (
            r"sequential",
            r"overlapping",
            r"(small|trivial)\s+(?:bug|fix|change|edit)",
            r"(no|missing|without).{0,40}(?:test|eval|oracle|deterministic)",
        ):
            self.assertRegex(
                text,
                re.compile(guard, re.IGNORECASE),
                "Missing anti-pattern / when-it-hurts condition: {0}".format(guard),
            )

    def test_T1_F2_03_failure_modes_documented(self) -> None:
        text = self._read_guide()
        failure_concepts = [
            r"(self[- ]preference|anchoring|confirmation\s+bias)",
            r"(merge|concurrency|conflict|overwrite)",
            r"(reward\s+hack|weak\s+(?:test|eval)|plateau)",
            r"(blind|unblind|homogeneous)",
            r"(paraphras|middle[- ]manager)",
            r"(infinite|token\s+(?:bloat|cost|burn)|churn)",
        ]
        for pat in failure_concepts:
            self.assertRegex(
                text,
                re.compile(pat, re.IGNORECASE),
                "Missing failure mode ({0}) in docs/pattern-selection-guide.md".format(pat),
            )

    def test_T1_F2_04_antigravity_primitives_mapped(self) -> None:
        text = self._read_guide()
        for prim in (
            r"/swarm",
            r"/run-workflow",
            r"(?:invoke_subagent|subagent)",
            r"SKILL\.md",
            r"/plan",
            r"/grill-me",
            r"/boost",
            r"/teamwork",
        ):
            self.assertRegex(
                text,
                re.compile(prim, re.IGNORECASE),
                "Missing Antigravity primitive {0} in docs/pattern-selection-guide.md".format(prim),
            )

    def test_T1_F2_05_model_family_abstraction_and_fallback(self) -> None:
        text = self._read_guide()
        families_found = sum(
            1
            for fam in ("gemini", "claude", "openai")
            if re.search(r"\b" + fam + r"\b", text, re.IGNORECASE)
        )
        self.assertGreaterEqual(
            families_found,
            2,
            "Pattern selection guide should discuss >= 2 distinct model families",
        )
        self.assertRegex(
            text,
            re.compile(r"(model[- ]family|family\s+role)", re.IGNORECASE),
            "Missing abstract model-family role guidance",
        )
        self.assertRegex(
            text,
            re.compile(r"(fallback|single[- ]?(?:model|family)|fresh\s+thread)", re.IGNORECASE),
            "Missing single-model / plan-limited fallback guidance",
        )

    def test_T1_F2_06_video_patterns_mapped(self) -> None:
        text = self._read_guide()
        self.assertRegex(
            text,
            re.compile(r"(pattern\s*6|verbatim)", re.IGNORECASE),
            "Missing Pattern 6 mapping in docs/pattern-selection-guide.md",
        )
        self.assertRegex(
            text,
            re.compile(r"(pattern\s*7|super\s*team)", re.IGNORECASE),
            "Missing Pattern 7 mapping in docs/pattern-selection-guide.md",
        )


class TestTier1Feature3WorkflowEvaluations(unittest.TestCase):
    """Feature 3: User Workflows Evaluation (docs/workflow-evaluations.md)."""

    def _read_evals(self) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self,
            root / "docs" / "workflow-evaluations.md",
            "docs/workflow-evaluations.md",
        )

    def test_T1_F3_01_file_and_three_workflows_evaluated(self) -> None:
        text = self._read_evals()
        self.assertGreaterEqual(len(text.splitlines()), 60)
        for pat in (
            r"deslop|simplif",
            r"red[- ]green",
            r"goated\s+prompts",
        ):
            self.assertRegex(text, re.compile(pat, re.IGNORECASE))

    def test_T1_F3_02_verbatim_deslop_prompt_preserved(self) -> None:
        text = self._read_evals()
        self.assertTrue(
            h.contains_verbatim_anchor(text, h.VERBATIM_DESLOP_PROMPT),
            "docs/workflow-evaluations.md does not preserve the verbatim User Deslop Prompt",
        )

    def test_T1_F3_03_verbatim_goated_prompts_preserved(self) -> None:
        text = self._read_evals()
        self.assertTrue(
            h.contains_verbatim_anchor(text, h.VERBATIM_GOATED_PROMPT),
            "docs/workflow-evaluations.md does not preserve the verbatim User Goated Prompts Meta-Prompt",
        )

    def test_T1_F3_04_deslop_multi_family_coordination_design(self) -> None:
        text = self._read_evals()
        self.assertRegex(
            text,
            re.compile(r"multi[- ]?family|different\s+model\s+famil", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"(reconcil|coordinat).{0,140}(roi|worth\s+doing|triage)", re.IGNORECASE | re.DOTALL),
        )

    def test_T1_F3_05_red_green_verification_design(self) -> None:
        text = self._read_evals()
        self.assertRegex(
            text,
            re.compile(r"red[- ]green", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"seam", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"(pattern\s*1|builder.{0,20}verifier)", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"(pattern\s*3|best[- ]of[- ]n)", re.IGNORECASE),
        )

    def test_T1_F3_06_goated_prompts_zero_history_design(self) -> None:
        text = self._read_evals()
        self.assertRegex(
            text,
            re.compile(r"(never|do\s+not|without|zero|no\s+auto).{0,100}(scan|history|export)", re.IGNORECASE | re.DOTALL),
        )
        self.assertRegex(
            text,
            re.compile(r"(user[- ]supplied|consent|runtime|reusable)", re.IGNORECASE),
        )


class TestTier1Feature4StandalonePrompts(unittest.TestCase):
    """Feature 4: Standalone Prompt Library (prompts/*.md)."""

    PROMPT_FILES = (
        "orchestration-patterns.md",
        "system-design-first.md",
        "deslop-multi-family-review.md",
        "red-green-preloop.md",
        "goated-prompts-extractor.md",
    )

    def _read_prompt(self, filename: str) -> str:
        root = h.get_target_root()
        return h.require_file_text(
            self, root / "prompts" / filename, "prompts/" + filename
        )

    def test_T1_F4_01_all_four_prompt_files_exist(self) -> None:
        for fname in self.PROMPT_FILES:
            text = self._read_prompt(fname)
            self.assertGreater(len(text.strip()), 0, "prompts/{0} is empty".format(fname))

    def test_T1_F4_02_self_contained_structure_all_prompts(self) -> None:
        for fname in self.PROMPT_FILES:
            text = self._read_prompt(fname)
            headings_lower = {title.strip().lower() for _, title in h.extract_headings(text)}
            self.assertIn(
                "inputs",
                headings_lower,
                "prompts/{0} missing 'Inputs' heading".format(fname),
            )
            self.assertIn(
                "expected output",
                headings_lower,
                "prompts/{0} missing 'Expected Output' heading".format(fname),
            )
            self.assertRegex(
                text,
                re.compile(r"(/swarm|/run-workflow|/council-design|/deslop-review|/red-green-verify|/goated-prompts|/orchestrate|model[- ]family|subagent)", re.IGNORECASE),
                "prompts/{0} missing Antigravity / model-family invocation guidance".format(fname),
            )

    def test_T1_F4_03_orchestration_patterns_covers_baseline_and_1_to_7(self) -> None:
        text = self._read_prompt("orchestration-patterns.md")
        required = [
            r"single[- ]?(?:thread|agent)",
            r"builder.{0,20}verifier",
            r"lanes?",
            r"best[- ]of[- ]n",
            r"council",
            r"team\s+of\s+reviewers",
            r"verbatim",
            r"super\s*team",
        ]
        for pat in required:
            self.assertRegex(
                text,
                re.compile(pat, re.IGNORECASE | re.DOTALL),
                "prompts/orchestration-patterns.md missing pattern: {0}".format(pat),
            )
        self.assertRegex(
            text,
            re.compile(r"(model\s+family|family\s+[abc]|gemini|claude|openai)", re.IGNORECASE),
            "prompts/orchestration-patterns.md missing model-family placeholders",
        )

    def test_T1_F4_04_deslop_prompt_verbatim_and_reconciliation(self) -> None:
        text = self._read_prompt("deslop-multi-family-review.md")
        self.assertTrue(
            h.contains_verbatim_anchor(text, h.VERBATIM_DESLOP_PROMPT),
            "prompts/deslop-multi-family-review.md missing verbatim User Deslop Prompt",
        )
        self.assertRegex(
            text,
            re.compile(r"(model[- ]?famil|family\s+[abc])", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"(reconcil|worth\s+doing|roi)", re.IGNORECASE),
        )

    def test_T1_F4_05_red_green_preloop_prompt_content(self) -> None:
        text = self._read_prompt("red-green-preloop.md")
        self.assertRegex(text, re.compile(r"\bred\b", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"\bgreen\b", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"seam", re.IGNORECASE))
        self.assertRegex(
            text,
            re.compile(r"(independent|fresh|read[- ]only)\s+(?:subagent|verifier)", re.IGNORECASE),
        )
        self.assertRegex(
            text,
            re.compile(r"(weaken|tautolog|anti[- ]?weakening|without\s+modifying\s+tests)", re.IGNORECASE),
        )

    def test_T1_F4_06_goated_prompts_extractor_verbatim_and_guardrail(self) -> None:
        text = self._read_prompt("goated-prompts-extractor.md")
        self.assertTrue(
            h.contains_verbatim_anchor(text, h.VERBATIM_GOATED_PROMPT),
            "prompts/goated-prompts-extractor.md missing verbatim Goated Prompts Meta-Prompt",
        )
        for cat in (
            r"simplification\s*/\s*complexity\s+reduction",
            r"making\s+changes\s+in\s+particular\s+ways",
            r"explaining\s+things\s+in\s+particular\s+ways",
            r"changing\s+ways\s+of\s+communicating",
        ):
            self.assertRegex(text, re.compile(cat, re.IGNORECASE))
        self.assertRegex(
            text,
            re.compile(r"(user[- ]supplied|pasted|provided|explicit\s+(?:runtime\s+)?consent)", re.IGNORECASE),
        )

    def test_T1_F4_07_system_design_first_prompt_content(self) -> None:
        text = self._read_prompt("system-design-first.md")
        self.assertRegex(text, re.compile(r"/plan", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"/grill-me", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"read[- ]only", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"inspect.*existing\s+codebase\s+first", re.IGNORECASE | re.DOTALL))
        for axis in (
            r"architecture\s+boundaries",
            r"data\s+flow",
            r"trade[- ]?offs",
            r"failure\s+modes",
            r"non[- ]goals",
            r"step[- ]by[- ]step\s+.*plan",
            r"verification\s+criteria",
        ):
            self.assertRegex(
                text,
                re.compile(axis, re.IGNORECASE),
                "prompts/system-design-first.md missing {0}".format(axis),
            )


class TestTier1Feature5OrchestrationSkills(unittest.TestCase):
    """Feature 5: Orchestration Skills (orchestrate, council-design, best-of-n)."""

    def test_T1_F5_01_orchestration_skill_files_exist(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        expected = (
            skills_dir / "orchestrate" / "SKILL.md",
            skills_dir / "orchestrate" / "references" / "antigravity-primitives.md",
            skills_dir / "system-design-first" / "SKILL.md",
            skills_dir / "council-design" / "SKILL.md",
            skills_dir / "best-of-n" / "SKILL.md",
            skills_dir / "best-of-n" / "resources" / "best_of_n_workflow.py",
        )
        for path in expected:
            text = h.require_file_text(self, path)
            self.assertGreater(len(text.strip()), 0, "Empty file: {0}".format(path))
            if path.name == "SKILL.md":
                data, _, _ = h.require_frontmatter(self, path)
                self.assertIsInstance(data.get("name"), str)
                self.assertTrue(bool(data["name"].strip()))
                self.assertIsInstance(data.get("description"), str)
                self.assertTrue(bool(data["description"].strip()))

    def test_T1_F5_02_orchestrate_router_coverage(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        text = h.require_file_text(self, skills_dir / "orchestrate" / "SKILL.md")
        self.assertIn("references/antigravity-primitives.md", text)
        for cmd in (
            "/system-design-first",
            "/council-design",
            "/best-of-n",
            "/red-green-verify",
            "/deslop-review",
            "/goated-prompts",
        ):
            self.assertRegex(
                text,
                re.compile(r"(?<![A-Za-z0-9_/-])" + re.escape(cmd) + r"(?![A-Za-z0-9_-])"),
                "orchestrate/SKILL.md missing route to {0}".format(cmd),
            )
        self.assertRegex(text, re.compile(r"single[- ]?(?:thread|agent)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"verbatim", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"super\s*team", re.IGNORECASE))

    def test_T1_F5_03_antigravity_primitives_reference(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        text = h.require_file_text(
            self, skills_dir / "orchestrate" / "references" / "antigravity-primitives.md"
        )
        for prim in (
            r"/swarm",
            r"/run-workflow",
            r"invoke_subagent",
            r"/plan",
            r"/grill-me",
            r"/boost",
            r"/teamwork",
            r"(model[- ]?famil|fallback)",
        ):
            self.assertRegex(text, re.compile(prim, re.IGNORECASE))

    def test_T1_F5_04_council_design_blind_and_pattern6(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        text = h.require_file_text(self, skills_dir / "council-design" / "SKILL.md")
        self.assertRegex(text, re.compile(r"(\bblind\b|anonymiz|hidden|hide\s+model)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"(synthes|merge)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"verbatim", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"(fallback|single[- ]?(?:model|family))", re.IGNORECASE))

    def test_T1_F5_05_best_of_n_worktree_eval_skill(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        text = h.require_file_text(self, skills_dir / "best-of-n" / "SKILL.md")
        self.assertRegex(text, re.compile(r"(worktree|branch)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"(deterministic|test\s+suite|eval)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"(plateau|cost|token)", re.IGNORECASE))
        self.assertIn("resources/best_of_n_workflow.py", text)

    def test_T1_F5_06_best_of_n_workflow_py_primitives(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        py_path = skills_dir / "best-of-n" / "resources" / "best_of_n_workflow.py"
        tree, _ = h.require_python_ast(self, py_path)
        has_async_def = False
        has_await = False
        called_names = set()
        has_workspace_branch = False
        has_model_kw = False
        code_identifiers = []
        for node in ast.walk(tree):
            if isinstance(node, ast.AsyncFunctionDef):
                has_async_def = True
                code_identifiers.append(node.name)
            elif isinstance(node, ast.FunctionDef):
                code_identifiers.append(node.name)
            elif isinstance(node, ast.Await):
                has_await = True
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called_names.add(node.func.id)
                    code_identifiers.append(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    called_names.add(node.func.attr)
                    code_identifiers.append(node.func.attr)
                for kw in node.keywords:
                    if kw.arg:
                        code_identifiers.append(kw.arg)
                    if (
                        kw.arg == "workspace"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value == "branch"
                    ):
                        has_workspace_branch = True
                    if kw.arg == "model":
                        has_model_kw = True
            elif isinstance(node, ast.Name):
                code_identifiers.append(node.id)
            elif isinstance(node, ast.arg):
                code_identifiers.append(node.arg)

        self.assertTrue(has_async_def, "best_of_n_workflow.py missing async def node")
        self.assertTrue(has_await, "best_of_n_workflow.py missing await expression")
        for fn_name in ("parallel", "agent", "phase"):
            self.assertIn(
                fn_name,
                called_names,
                "best_of_n_workflow.py missing call to {0}()".format(fn_name),
            )
        self.assertTrue(
            has_workspace_branch,
            "best_of_n_workflow.py must isolate parallel attempts with workspace='branch'",
        )
        self.assertTrue(
            has_model_kw,
            "best_of_n_workflow.py should configure agent model tier via model=",
        )
        self.assertRegex(
            " ".join(code_identifiers),
            re.compile(r"(eval|score|test)", re.IGNORECASE),
            "best_of_n_workflow.py missing eval/score/test logic identifiers",
        )

    def test_T1_F5_07_system_design_first_plan_and_grill_me(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        text = h.require_file_text(self, skills_dir / "system-design-first" / "SKILL.md")
        self.assertRegex(text, re.compile(r"/plan", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"/grill-me", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"read[- ]only", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"inspect.*existing\s+codebase\s+first", re.IGNORECASE | re.DOTALL))
        self.assertRegex(text, re.compile(r"recommended\s+answer", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"rounds?", re.IGNORECASE))
        for axis in (
            r"architecture\s+boundaries",
            r"data\s+flow",
            r"trade[- ]?offs",
            r"failure\s+modes",
            r"non[- ]goals",
            r"step[- ]by[- ]step.*plan",
            r"verification\s+criteria",
        ):
            self.assertRegex(
                text,
                re.compile(axis, re.IGNORECASE),
                "skills/system-design-first/SKILL.md missing {0}".format(axis),
            )


class TestTier1Feature6DailySkillsAndAgents(unittest.TestCase):
    """Feature 6: Daily Workflow Skills & Agents."""

    def test_T1_F6_01_daily_skill_and_agent_files_exist(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        agents_dir = h.require_agents_dir(self, root)
        expected = (
            skills_dir / "red-green-verify" / "SKILL.md",
            skills_dir / "red-green-verify" / "references" / "verification-seams.md",
            skills_dir / "deslop-review" / "SKILL.md",
            skills_dir / "deslop-review" / "references" / "reviewer-lenses.md",
            skills_dir / "goated-prompts" / "SKILL.md",
            skills_dir / "goated-prompts" / "resources" / "goated-prompts-template.md",
            agents_dir / "deslop-simplifier.md",
            agents_dir / "independent-verifier.md",
            agents_dir / "review-reconciler.md",
        )
        for path in expected:
            text = h.require_file_text(self, path)
            self.assertGreater(len(text.strip()), 0, "Empty file: {0}".format(path))
            if path.name == "SKILL.md" or path.parent == agents_dir:
                data, _, _ = h.require_frontmatter(self, path)
                self.assertIsInstance(data.get("name"), str)
                self.assertTrue(bool(data["name"].strip()))
                self.assertIsInstance(data.get("description"), str)
                self.assertTrue(bool(data["description"].strip()))

    def test_T1_F6_02_red_green_verify_two_phase_loop(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        skill_text = h.require_file_text(self, skills_dir / "red-green-verify" / "SKILL.md")
        seam_text = h.require_file_text(
            self, skills_dir / "red-green-verify" / "references" / "verification-seams.md"
        )
        combined = skill_text + "\n" + seam_text
        self.assertIn("references/verification-seams.md", skill_text)
        self.assertRegex(combined, re.compile(r"\bred\b.{0,120}\bfail", re.IGNORECASE | re.DOTALL))
        self.assertRegex(combined, re.compile(r"\bgreen\b", re.IGNORECASE))
        self.assertRegex(combined, re.compile(r"independent[- ]verifier|fresh", re.IGNORECASE))
        self.assertRegex(combined, re.compile(r"(tautolog|weaken)", re.IGNORECASE))

    def test_T1_F6_03_deslop_review_verbatim_and_multi_family_triage(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        skill_text = h.require_file_text(self, skills_dir / "deslop-review" / "SKILL.md")
        lenses_text = h.require_file_text(
            self, skills_dir / "deslop-review" / "references" / "reviewer-lenses.md"
        )
        self.assertTrue(
            h.contains_verbatim_anchor(skill_text, h.VERBATIM_DESLOP_PROMPT),
            "deslop-review/SKILL.md missing verbatim User Deslop Prompt",
        )
        self.assertIn("references/reviewer-lenses.md", skill_text)
        combined = skill_text + "\n" + lenses_text
        self.assertRegex(combined, re.compile(r"(multi[- ]?family|model\s+famil)", re.IGNORECASE))
        self.assertRegex(combined, re.compile(r"(fallback|single[- ]?(?:model|family))", re.IGNORECASE))
        self.assertRegex(combined, re.compile(r"(worth\s+doing|roi|reconcil)", re.IGNORECASE))

    def test_T1_F6_04_goated_prompts_verbatim_and_template(self) -> None:
        root = h.get_target_root()
        skills_dir = h.require_skills_dir(self, root)
        skill_text = h.require_file_text(self, skills_dir / "goated-prompts" / "SKILL.md")
        tmpl_text = h.require_file_text(
            self, skills_dir / "goated-prompts" / "resources" / "goated-prompts-template.md"
        )
        self.assertTrue(
            h.contains_verbatim_anchor(skill_text, h.VERBATIM_GOATED_PROMPT),
            "goated-prompts/SKILL.md missing verbatim Goated Prompts Meta-Prompt",
        )
        self.assertIn("resources/goated-prompts-template.md", skill_text)
        self.assertRegex(
            skill_text,
            re.compile(r"(user[- ]supplied|pasted|provided|consent)", re.IGNORECASE),
        )
        for cat in (
            r"simplif|complexity",
            r"making\s+changes",
            r"explaining",
            r"communicat",
        ):
            self.assertRegex(tmpl_text, re.compile(cat, re.IGNORECASE))

    def test_T1_F6_05_agents_distinct_roles(self) -> None:
        root = h.get_target_root()
        agents_dir = h.require_agents_dir(self, root)
        _, deslop, _ = h.require_frontmatter(
            self, agents_dir / "deslop-simplifier.md", "agents/deslop-simplifier.md"
        )
        _, verifier, _ = h.require_frontmatter(
            self, agents_dir / "independent-verifier.md", "agents/independent-verifier.md"
        )
        _, reconciler, _ = h.require_frontmatter(
            self, agents_dir / "review-reconciler.md", "agents/review-reconciler.md"
        )

        self.assertRegex(deslop, re.compile(r"(simplif|deslop|tree[- ]?shak)", re.IGNORECASE))
        self.assertRegex(verifier, re.compile(r"(fresh|independent|seam|red[- ]green|diff)", re.IGNORECASE))
        self.assertRegex(reconciler, re.compile(r"(reconcil|roi|worth\s+doing|triage|conflict)", re.IGNORECASE))

    def test_T1_F6_06_agents_model_family_instructions(self) -> None:
        root = h.get_target_root()
        agents_dir = h.require_agents_dir(self, root)
        for stem in h.EXPECTED_AGENTS:
            text = h.require_file_text(self, agents_dir / (stem + ".md"))
            self.assertRegex(
                text,
                re.compile(r"(model[- ]?famil|distinct\s+(?:model|family)|different\s+family)", re.IGNORECASE),
                "agents/{0}.md missing model-family diversity guidance".format(stem),
            )
            self.assertRegex(
                text,
                re.compile(
                    r"(fallback|fresh[- ]thread|single[- ]?(?:model|family)|same\s+model\s+family)",
                    re.IGNORECASE,
                ),
                "agents/{0}.md missing single-family / fresh-thread fallback note".format(stem),
            )


class TestTier1Feature7PluginPackaging(unittest.TestCase):
    """Feature 7: Plugin Packaging, Quickstart & Validator."""

    def test_T1_F7_01_packaging_files_exist(self) -> None:
        root = h.get_target_root()
        h.require_manifest(self, root)
        readme = h.require_file_text(self, root / "README.md", "README.md")
        self.assertGreater(len(readme.strip()), 0)
        h.require_python_ast(
            self, root / "scripts" / "validate_package.py", "scripts/validate_package.py"
        )

    def test_T1_F7_02_plugin_json_required_metadata(self) -> None:
        root = h.get_target_root()
        _, data = h.require_manifest(self, root)
        for field in ("name", "version", "description"):
            val = data.get(field)
            self.assertIsInstance(val, str, "plugin.json '{0}' must be a string".format(field))
            self.assertTrue(bool(val.strip()), "plugin.json '{0}' must be non-empty".format(field))
        if "displayName" in data:
            self.assertIsInstance(data["displayName"], str)
            self.assertTrue(bool(data["displayName"].strip()))
        if "suggestedPrompts" in data:
            prompts = data["suggestedPrompts"]
            self.assertIsInstance(prompts, list)
            self.assertGreater(len(prompts), 0)
            for item in prompts:
                self.assertIsInstance(item, str)
                self.assertTrue(bool(item.strip()))

    def test_T1_F7_03_readme_quickstart_and_install_options(self) -> None:
        root = h.get_target_root()
        text = h.require_file_text(self, root / "README.md", "README.md")
        self.assertRegex(text, re.compile(r"(copy|symlink|standalone)", re.IGNORECASE))
        self.assertRegex(text, re.compile(r"(agy\s+plugin\s+install|\.agents/plugins)", re.IGNORECASE))
        self.assertRegex(
            text,
            re.compile(r"(not\s+auto[- ]?installed|nothing\s+is\s+(?:auto[- ]?)?installed|never\s+(?:auto[- ]?)?modifies|without\s+modifying\s+global)", re.IGNORECASE),
        )

    def test_T1_F7_04_readme_command_index_and_workflow_map(self) -> None:
        root = h.get_target_root()
        text = h.require_file_text(self, root / "README.md", "README.md")
        for skill in h.EXPECTED_SKILLS:
            self.assertIn("/" + skill, text, "README.md missing slash command /{0}".format(skill))
        for folder in ("docs/", "prompts/", "skills/", "agents/"):
            self.assertIn(folder, text, "README.md missing directory reference {0}".format(folder))

    def test_T1_F7_05_validate_package_script_checks_coverage(self) -> None:
        root = h.get_target_root()
        tree, text = h.require_python_ast(
            self, root / "scripts" / "validate_package.py", "scripts/validate_package.py"
        )
        docstring_spans = set()
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if (
                isinstance(body, list)
                and body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                doc_node = body[0].value
                docstring_spans.add(
                    (doc_node.lineno, doc_node.col_offset, doc_node.end_lineno, doc_node.end_col_offset)
                )
        code_tokens = []
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                continue
            if tok.type == tokenize.STRING and (tok.start[0], tok.start[1], tok.end[0], tok.end[1]) in docstring_spans:
                continue
            if tok.string:
                code_tokens.append(tok.string)
        code_only = " ".join(code_tokens)
        checks = {
            "frontmatter/budgets": r"(frontmatter|500|24000|24_000)",
            "agent read-only tools": r"(write_file|edit_file)",
            "links": r"(link|resolve|exists)",
            "history scan guard": r"(conversation_summaries|antigravity/brain|history)",
        }
        for label, pat in checks.items():
            self.assertRegex(
                code_only,
                re.compile(pat, re.IGNORECASE),
                "scripts/validate_package.py missing {0} validation logic".format(label),
            )

    def test_T1_F7_06_validate_package_cli_execution(self) -> None:
        root = h.get_target_root()
        script = root / "scripts" / "validate_package.py"
        self.assertTrue(script.is_file(), "Missing scripts/validate_package.py")
        proc = h.run_validate_package_cli(script, root)
        self.assertEqual(
            proc.returncode,
            0,
            "scripts/validate_package.py exited {0}:\nSTDOUT:\n{1}\nSTDERR:\n{2}".format(
                proc.returncode, proc.stdout, proc.stderr
            ),
        )
