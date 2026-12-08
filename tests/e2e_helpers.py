"""Shared stdlib helpers for the opaque-box 5-tier E2E test suite.

Canonical inventories, regexes, and Markdown/YAML parsers are imported from
scripts/validate_package.py (single source of truth); this module only adds
test-side plumbing (target-root discovery, require_* assertions, CLI runners).
Compatible with Python 3.9.6+ using standard library modules only.
"""

import ast
import json
import os
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _load_validator() -> types.ModuleType:
    """Load the repo's scripts/validate_package.py in-memory (no __pycache__ side effects)."""
    script = Path(__file__).resolve().parent.parent / "scripts" / "validate_package.py"
    module = types.ModuleType("validate_package")
    module.__file__ = str(script)
    exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), module.__dict__)
    return module


vp = _load_validator()

EXPECTED_SKILLS = vp.EXPECTED_SKILLS
EXPECTED_AGENTS = vp.EXPECTED_AGENTS
EXPECTED_PROMPTS = vp.EXPECTED_PROMPTS
STANDALONE_PROMPTS = vp.STANDALONE_PROMPTS
REQUIRED_PROMPT_HEADINGS = vp.REQUIRED_PROMPT_HEADINGS
VERBATIM_DESLOP_PROMPT = vp.VERBATIM_DESLOP_PROMPT
VERBATIM_GOATED_PROMPT = vp.VERBATIM_GOATED_PROMPT
VALID_READONLY_AGENT_TOOLS = vp.VALID_READONLY_AGENT_TOOLS
WRITE_TOOLS = vp.DISALLOWED_AGENT_WRITE_TOOLS
VALID_AGENT_MODELS = vp.VALID_AGENT_MODELS
VALID_EXECUTION_POLICIES = vp.VALID_EXECUTION_POLICIES
FORBIDDEN_PLUGIN_PREFIXES = vp.FORBIDDEN_PLUGIN_PREFIXES
VALID_LOGO_EXTENSIONS = vp.VALID_LOGO_EXTENSIONS
ALLOWED_MANIFEST_KEYS = vp.ALLOWED_MANIFEST_KEYS
KEBAB_NAME_RE = vp.KEBAB_NAME_RE
SEMVER_RE = vp.SEMVER_RE
HISTORY_PATH_RE = vp.HISTORY_PATH_RE
GLOBAL_SKILL_PATH_RE = vp.GLOBAL_SKILL_PATH_RE

parse_frontmatter = vp.parse_yaml_frontmatter
find_unquoted_yaml11_booleans = vp.find_unquoted_yaml11_booleans
scan_fences = vp.scan_fences
extract_headings_with_lines = vp.extract_headings_with_lines
extract_section_slice = vp.extract_section_slice
extract_fenced_blocks = vp.extract_fenced_blocks_in_text
extract_heading_slugs = vp.extract_heading_slugs
extract_markdown_links_and_fragments = vp.extract_markdown_links_and_fragments
normalize_verbatim_text = vp.normalize_verbatim_text
contains_verbatim_anchor = vp.contains_verbatim_anchor
collect_package_markdown_files = vp.collect_markdown_files
collect_package_deliverable_files = vp.collect_deliverable_files
file_isolation_issues = vp.file_isolation_issues

ELEVEN_CITATIONS = (
    "arXiv:2310.01798",
    "arXiv:2404.13076",
    "arXiv:2601.13295",
    "10.1038/s42256-026-01268-y",
    "arXiv:2610.10263",
    "arXiv:2203.07814",
    "arXiv:2407.21787",
    "arXiv:2406.04692",
    "arXiv:2404.18796",
    "10.1109/32.391380",
    "arXiv:2308.07201",
)


def get_target_root() -> Path:
    """Return the package root from RND_PROMPTS_ROOT or repo parent."""
    env_root = os.environ.get("RND_PROMPTS_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent.parent


def discover_skills_dir(root: Path) -> Optional[Path]:
    """Return root/skills if it exists."""
    return root / "skills" if (root / "skills").is_dir() else None


def strip_code_fences(text: str) -> str:
    """Remove fenced code blocks (``` or ~~~) using CommonMark fence rules."""
    return scan_fences(text)[0]


def extract_headings(text: str) -> List[Tuple[int, str]]:
    """Extract (level, title) Markdown ATX headings outside fenced code blocks."""
    return [(level, title) for _, level, title in extract_headings_with_lines(text)]


def extract_markdown_links(text: str) -> List[str]:
    """Extract relative Markdown link targets outside code fences and inline code."""
    return [path_only for path_only, _ in extract_markdown_links_and_fragments(text) if path_only]


def find_agy_binary() -> Optional[str]:
    """Locate the Antigravity CLI binary on PATH or ~/.gemini/bin/agy."""
    found = shutil.which("agy")
    if found:
        return found
    fallback = Path.home() / ".gemini" / "bin" / "agy"
    return str(fallback) if os.path.isfile(fallback) else None


def run_agy_validate(plugin_dir: Path, strict: bool = True) -> Tuple[int, Optional[Dict[str, Any]], str]:
    """Run `agy plugin validate --json [--strict]` and return (rc, json_data, stderr)."""
    agy_bin = find_agy_binary()
    if not agy_bin:
        raise AssertionError("agy binary not found on PATH or at ~/.gemini/bin/agy")
    cmd = [agy_bin, "plugin", "validate", "--json"] + (["--strict"] if strict else []) + [str(plugin_dir)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    try:
        loaded = json.loads(proc.stdout) if proc.stdout.strip() else None
    except json.JSONDecodeError:
        loaded = None
    return proc.returncode, loaded if isinstance(loaded, dict) else None, proc.stderr


def require_file_text(test_case: unittest.TestCase, path: Path, label: str = "") -> str:
    """Assert that path is an existing file and return its UTF-8 text."""
    desc = label or str(path)
    test_case.assertTrue(path.is_file(), "Missing required file: {0}".format(desc))
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        test_case.fail("Failed to read {0}: {1}".format(desc, exc))
        return ""


def require_plugin_root(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that root/plugin.json exists and return root."""
    test_case.assertTrue((root / "plugin.json").is_file(), "No plugin.json found at {0}".format(root))
    return root


def require_manifest(test_case: unittest.TestCase, root: Path) -> Tuple[Path, Dict[str, Any]]:
    """Assert that root/plugin.json exists and parses into a JSON object."""
    manifest_path = require_plugin_root(test_case, root) / "plugin.json"
    raw = require_file_text(test_case, manifest_path, "plugin.json")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        test_case.fail("Invalid JSON in {0}: {1}".format(manifest_path, exc))
        return manifest_path, {}
    test_case.assertIsInstance(data, dict, "plugin.json must decode to a JSON object")
    return manifest_path, data


def require_skills_dir(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that root/skills exists and return it."""
    test_case.assertTrue((root / "skills").is_dir(), "Missing skills/ directory under {0}".format(root))
    return root / "skills"


def require_agents_dir(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that root/agents exists and return it."""
    test_case.assertTrue((root / "agents").is_dir(), "Missing agents/ directory under {0}".format(root))
    return root / "agents"


def discover_skill_dirs(test_case: unittest.TestCase, root: Path) -> List[Path]:
    """Return sorted non-hidden skill directories under skills/."""
    skills_dir = require_skills_dir(test_case, root)
    return sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("."))


def discover_agent_files(test_case: unittest.TestCase, root: Path) -> List[Path]:
    """Return sorted agent markdown files under agents/."""
    return sorted(require_agents_dir(test_case, root).glob("*.md"))


def require_frontmatter(
    test_case: unittest.TestCase,
    path: Path,
    label: str = "",
    reject_noncanonical_bools: bool = False,
) -> Tuple[Dict[str, Any], str, str]:
    """Read file, parse frontmatter cleanly, and return (data, body, raw_text)."""
    raw = require_file_text(test_case, path, label or str(path))
    data, body, errors, bool_warnings = vp.parse_yaml_frontmatter_with_bool_warnings(raw)
    test_case.assertEqual(errors, [], "Frontmatter parse errors in {0}: {1}".format(path, errors))
    if reject_noncanonical_bools:
        test_case.assertEqual(
            bool_warnings,
            [],
            "{0} frontmatter must not use unquoted YAML 1.1 yes/on/no/off: {1}".format(label or path, bool_warnings),
        )
    return data, body, raw


def require_python_ast(test_case: unittest.TestCase, path: Path, label: str = "") -> Tuple[ast.AST, str]:
    """Read Python file and parse its AST cleanly (failing as FAIL, not ERROR)."""
    raw = require_file_text(test_case, path, label or str(path))
    try:
        return ast.parse(raw, filename=str(path)), raw
    except SyntaxError as exc:
        test_case.fail("Python syntax error in {0}: {1}".format(path, exc))
        return ast.Module(body=[], type_ignores=[]), raw


def snapshot_tree(root: Path) -> List[Tuple[str, int]]:
    """Return sorted (relative_path, mtime_ns) pairs for all files under root."""
    if not root.exists():
        return []
    return [
        (str(path.relative_to(root)), path.stat().st_mtime_ns)
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and ".ruff_cache" not in path.parts
    ]


def run_validate_package_cli(script_path: Path, target_root: Path) -> subprocess.CompletedProcess:
    """Invoke scripts/validate_package.py against target_root without writing bytecode."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, "-B", str(script_path), "--root", str(target_root)],
        cwd=str(target_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
