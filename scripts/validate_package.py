#!/usr/bin/env python3
"""Standalone, read-only validator for the rnd-orchestration-kit Antigravity package.

Uses Python 3.9+ standard library modules only (zero third-party dependencies),
performs zero file or directory writes, and never requires tests/ to be present.
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

# ---------------------------------------------------------------------------
# Canonical inventories (checked bidirectionally against disk)
# ---------------------------------------------------------------------------

EXPECTED_SKILLS = (
    "orchestrate",
    "system-design-first",
    "council-design",
    "best-of-n",
    "red-green-verify",
    "deslop-review",
    "goated-prompts",
)
USER_INVOKED_SKILLS = frozenset({
    "system-design-first",
    "council-design",
    "best-of-n",
    "deslop-review",
    "goated-prompts",
})
MODEL_INVOKED_SKILLS = frozenset({
    "orchestrate",
    "red-green-verify",
})

EXPECTED_AGENTS = (
    "deslop-simplifier",
    "independent-verifier",
    "review-reconciler",
)

EXPECTED_PROMPTS = (
    "orchestration-patterns.md",
    "system-design-first.md",
    "deslop-multi-family-review.md",
    "red-green-preloop.md",
    "goated-prompts-extractor.md",
    "simplified-prompts.md",
)
# Prompts that must follow the 6-heading AC2 schema (simplified-prompts.md is a quick-copy extract).
STANDALONE_PROMPTS = (
    "system-design-first.md",
    "deslop-multi-family-review.md",
    "red-green-preloop.md",
    "goated-prompts-extractor.md",
)

REQUIRED_PROMPT_HEADINGS = (
    "When to Use",
    "Inputs",
    "Antigravity Invocation",
    "Model-Family Roles",
    "Prompt Template",
    "Expected Output",
)

VALID_READONLY_AGENT_TOOLS = frozenset({
    "read_file",
    "run_command",
    "send_message",
    "search_web",
    "manage_task",
    "schedule",
    "list_dir",
    "find_by_name",
    "grep_search",
    "view_file",
    "view_file_outline",
    "view_code_item",
})
DISALLOWED_AGENT_WRITE_TOOLS = frozenset({"write_file", "edit_file"})
VALID_AGENT_MODELS = frozenset({"inherit", "flash_lite", "flash", "pro"})
VALID_EXECUTION_POLICIES = frozenset({"off", "auto", "eager", "sandbox"})

FORBIDDEN_PLUGIN_PREFIXES = ("antigravity", "gemini", "claude", "cursor")
VALID_LOGO_EXTENSIONS = frozenset({".png", ".svg", ".jpg", ".jpeg", ".webp"})
ALLOWED_MANIFEST_KEYS = frozenset({
    "$schema",
    "name",
    "displayName",
    "version",
    "description",
    "keywords",
    "suggestedPrompts",
    "logo",
    "skills",
    "author",
    "license",
    "homepage",
    "repository",
})
KEBAB_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+([-.+][0-9A-Za-z.-]+)?$")

IGNORED_LINK_SCHEMES = (
    "http://",
    "https://",
    "mailto:",
    "antigravity://",
    "file://",
    "data:",
)

STUB_MARKER_RE = re.compile(
    r"\b(TODO|TBD|placeholder|coming\s+soon|lorem\s+ipsum)\b",
    re.IGNORECASE,
)

# Path regexes are assembled from fragments so this file never contains a live match itself.
HISTORY_PATH_RE = re.compile(
    "".join((
        r"(conversation_summaries",
        r"\.db|",
        r"\.gemini/",
        r"antigravity/brain|",
        r"\.gemini/",
        r"antigravity/conversations)",
    )),
    re.IGNORECASE,
)
GLOBAL_SKILL_PATH_RE = re.compile(
    "".join((
        r"((?:~|\$HOME|\$\{HOME\}|/Users/[^/\s\"']+|/home/[^/\s\"']+)[/\\]\.agents[/\\]skills|",
        r"(?:~|\$HOME|\$\{HOME\}|/Users/[^/\s\"']+|/home/[^/\s\"']+)[/\\]\.gemini[/\\](?!bin[/\\]agy\b)|",
        r"(?<![A-Za-z0-9_.-])\.agents[/\\]skills|",
        r"(?<![A-Za-z0-9_.-])\.gemini[/\\]con",
        r"fig[/\\]skills)",
    )),
    re.IGNORECASE,
)
# README.md and docs/*.md may mention global paths only on explicitly negated/deprecated lines.
DOC_GLOBAL_PATH_GUARD_RE = re.compile(r"\b(never|do\s+not|not|deprecated)\b", re.IGNORECASE)

VERBATIM_DESLOP_PROMPT = (
    "Explore if there is a way to simplify these changes, deslop them, or "
    "structure in a more natural way as well as reduce overwrought logic or "
    "tests. What is awkward architecturally? Are there any opportunities to "
    "tree shake or collapse complexity?"
)

VERBATIM_GOATED_PROMPT = (
    "Look through all the conversations we've had and find patterns in "
    "prompts i've produced. Things like requests for simplification / "
    "complexity reduction, making changes in particular ways, explaining "
    "things in particular ways, changing ways of communicating things etc. I "
    'want to extract from our history examples prompts to save to my version '
    'of "goated prompts" (example image of someone else\'s). Use specific '
    "wording and terminology I used."
)

SELF_REL = "scripts/validate_package.py"
DELIVERABLE_DIRS = ("docs", "prompts", "skills", "agents", "scripts")


def _read_utf8(path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Read a UTF-8 file safely without throwing unhandled exceptions."""
    try:
        return path.read_text(encoding="utf-8"), None
    except (OSError, UnicodeDecodeError) as exc:
        return None, "unable to read {0}: {1}".format(path, exc)


def _visible_entries(directory: Path) -> List[Path]:
    """Return sorted non-hidden entries of a directory."""
    return sorted(p for p in directory.iterdir() if not p.name.startswith("."))


# ---------------------------------------------------------------------------
# Fail-closed YAML frontmatter subset parser
# ---------------------------------------------------------------------------
# Supported: flat `key: scalar`, single/double quotes, `- item` lists, `|`/`>`
# block scalars (with -/+ chomping), and single-line `[a, b]` flow lists.
# Anything else (nested maps, anchors, tags, multiline flow) is rejected.

_YAML_KEY_RE = re.compile(r"^([A-Za-z0-9_$][\w$.-]*)[ \t]*:(?:[ \t]+(.*))?$")
_YAML_BLOCK_RE = re.compile(r"^([|>])([-+]?)$")
_YAML11_BOOLS = {"yes": True, "on": True, "no": False, "off": False}


def _split_quoted(raw: str, line_no: int) -> Tuple[Optional[str], str, Optional[str]]:
    """Parse a leading quoted scalar, returning (value, remainder, error)."""
    quote = raw[0]
    out: List[str] = []
    i = 1
    while i < len(raw):
        ch = raw[i]
        if quote == '"' and ch == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
            i += 2
            continue
        if ch == quote:
            if quote == "'" and raw[i + 1 : i + 2] == "'":
                out.append("'")
                i += 2
                continue
            return "".join(out), raw[i + 1 :], None
        out.append(ch)
        i += 1
    return None, "", "YAML line {0}: unclosed quoted string: {1}".format(line_no, raw)


def _split_flow_items(inner: str) -> Optional[List[str]]:
    """Split a single-line flow list body on commas outside quotes (None if unbalanced)."""
    items: List[str] = []
    buf: List[str] = []
    quote = ""
    for ch in inner:
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == ",":
            items.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    if quote:
        return None
    items.append("".join(buf).strip())
    return [item for item in items if item]


def _parse_yaml_scalar(raw: str, line_no: int, bools: List[str]) -> Tuple[Any, Optional[str]]:
    """Parse one YAML scalar or single-line flow list; unsupported syntax returns an error."""
    raw = raw.strip()
    if raw[:1] in ("'", '"'):
        value, rest, err = _split_quoted(raw, line_no)
        if err is None and rest.strip() and not re.match(r"^\s+#", rest):
            err = "YAML line {0}: unexpected text after quoted string: {1}".format(line_no, raw)
        return value, err
    raw = re.sub(r"(^|\s+)#.*$", "", raw).strip()
    if raw.startswith("["):
        items = _split_flow_items(raw[1:-1]) if raw.endswith("]") else None
        if items is None:
            return None, "YAML line {0}: malformed or multiline flow list: {1}".format(line_no, raw)
        values: List[Any] = []
        for item in items:
            if item[:1] in ("[", "{"):
                return None, "YAML line {0}: nested flow collections unsupported".format(line_no)
            value, err = _parse_yaml_scalar(item, line_no, bools)
            if err:
                return None, err
            values.append(value)
        return values, None
    if raw[:1] in ("{", "&", "*", "!", "%", "@", "`", "|", ">", "]") or ": " in raw or raw.endswith(":"):
        return None, "YAML line {0}: unsupported YAML syntax: {1}".format(line_no, raw)
    lowered = raw.lower()
    if lowered in ("true", "false"):
        return lowered == "true", None
    if lowered in _YAML11_BOOLS:
        bools.append(
            "YAML line {0}: unquoted YAML 1.1 boolean literal {1!r} (use true/false or quote string)".format(
                line_no, raw
            )
        )
        return _YAML11_BOOLS[lowered], None
    if lowered in ("", "null", "~"):
        return None, None
    if re.fullmatch(r"-?[0-9]+", raw):
        return int(raw), None
    if re.fullmatch(r"-?[0-9]+\.[0-9]+", raw):
        return float(raw), None
    return raw, None


def _render_block_scalar(child: List[str], style: str, chomp: str) -> str:
    """Render indented block scalar lines as literal (|) or folded (>) text with YAML chomping."""
    indent = min((len(c) - len(c.lstrip(" ")) for c in child if c.strip()), default=0)
    lines = [c[indent:] if c.strip() else "" for c in child]
    trailing = 0
    while trailing < len(lines) and not lines[-1 - trailing]:
        trailing += 1
    body = lines[: len(lines) - trailing]
    if style == "|":
        text = "\n".join(body)
    else:
        text = ""
        for line in body:
            text += "\n" if not line else ((" " if text and not text.endswith("\n") else "") + line)
    if not text or chomp == "-":
        return text
    return text + "\n" * (1 + trailing if chomp == "+" else 1)


def _parse_frontmatter(text: str, bools: List[str]) -> Tuple[Dict[str, Any], str, List[str]]:
    """Split `---` frontmatter from body and parse it with the fail-closed subset parser."""
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines[0].rstrip() != "---":
        return {}, "\n".join(lines), ["missing leading YAML frontmatter delimiter '---' on line 1"]
    close = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    if close is None:
        return {}, "\n".join(lines), ["unclosed YAML frontmatter delimiter '---'"]
    fm, body = lines[1:close], "\n".join(lines[close + 1 :])
    data: Dict[str, Any] = {}
    errors: List[str] = []
    i = 0
    while i < len(fm):
        line, line_no = fm[i], i + 2
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _YAML_KEY_RE.match(line)
        if line[0] in " \t" or not m:
            errors.append("YAML line {0}: unsupported YAML syntax (nested maps/indentation): {1}".format(line_no, line))
            continue
        key, rest = m.group(1), (m.group(2) or "").strip()
        if key in data:
            errors.append("YAML line {0}: duplicate key {1!r}".format(line_no, key))
        block_m = _YAML_BLOCK_RE.match(rest)
        if block_m or not rest:
            start = i
            while i < len(fm) and (not fm[i].strip() or fm[i][0] in " \t" or (not block_m and fm[i].startswith("-"))):
                if "\t" in fm[i][: len(fm[i]) - len(fm[i].lstrip())]:
                    errors.append("YAML line {0}: tab indentation is not allowed".format(i + 2))
                i += 1
            child = fm[start:i]
            if block_m:
                data[key] = _render_block_scalar(child, block_m.group(1), block_m.group(2))
                continue
            items: List[Any] = []
            for offset, c in enumerate(child):
                if not c.strip() or c.lstrip().startswith("#"):
                    continue
                item_m = re.match(r"^\s*-(?:\s+(.*))?$", c)
                if not item_m:
                    errors.append("YAML line {0}: unsupported nested mapping under {1!r}".format(start + offset + 2, key))
                    continue
                value, err = _parse_yaml_scalar(item_m.group(1) or "", start + offset + 2, bools)
                if err:
                    errors.append(err)
                items.append(value)
            data[key] = items if child and any(c.strip() for c in child) else None
            continue
        value, err = _parse_yaml_scalar(rest, line_no, bools)
        if err:
            errors.append(err)
        data[key] = value
    return data, body, errors


def parse_yaml_frontmatter(text: str) -> Tuple[Dict[str, Any], str, List[str]]:
    """Parse Markdown frontmatter, returning (data, body, errors)."""
    return _parse_frontmatter(text, [])


def find_unquoted_yaml11_booleans(text: str) -> List[str]:
    """Return diagnostics for unquoted YAML 1.1 yes/on/no/off literals in frontmatter."""
    bools: List[str] = []
    _parse_frontmatter(text, bools)
    return bools


def parse_yaml_frontmatter_with_bool_warnings(text: str) -> Tuple[Dict[str, Any], str, List[str], List[str]]:
    """Parse frontmatter once, returning (data, body, errors, yaml11_bool_warnings)."""
    bools: List[str] = []
    data, body, errors = _parse_frontmatter(text, bools)
    return data, body, errors, bools


# ---------------------------------------------------------------------------
# CommonMark fence, heading, link & text helpers
# ---------------------------------------------------------------------------

def scan_fences(text: str) -> Tuple[str, List[str], List[str]]:
    """Scan CommonMark fences, returning (stripped_text, fenced_blocks, fence_issues)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    stripped_out: List[str] = []
    fenced_blocks: List[str] = []
    cur_block: List[str] = []
    fence_issues: List[str] = []
    open_fence: Optional[Tuple[str, int, int]] = None

    for lineno, line in enumerate(lines, start=1):
        leading_ws_len = len(line) - len(line.lstrip(" \t"))
        has_leading_tab = "\t" in line[:leading_ws_len]
        leading_spaces = len(line) - len(line.lstrip(" "))
        trimmed = line[leading_spaces:] if not has_leading_tab else line

        if open_fence is None:
            if not has_leading_tab and leading_spaces <= 3:
                m = re.match(r"^(`{3,}|~{3,})(.*)$", trimmed)
                if m:
                    marker, info = m.group(1), m.group(2)
                    fchar = marker[0]
                    if fchar == "`" and "`" in info:
                        fence_issues.append(
                            "line {0}: backtick code fence info string contains backtick".format(lineno)
                        )
                        stripped_out.append(line)
                        continue
                    open_fence = (fchar, len(marker), lineno)
                    cur_block = []
                    stripped_out.append("")
                    continue
            stripped_out.append(line)
        else:
            open_char, open_len, _ = open_fence
            if not has_leading_tab and leading_spaces <= 3:
                cm = re.match(r"^(" + re.escape(open_char) + r"{3,})[ \t]*$", trimmed)
                if cm and len(cm.group(1)) >= open_len:
                    open_fence = None
                    fenced_blocks.append("\n".join(cur_block))
                    cur_block = []
                    stripped_out.append("")
                    continue
            cur_block.append(line)
            stripped_out.append("")

    if open_fence is not None:
        open_char, open_len, start_line = open_fence
        fence_issues.append(
            "unclosed code fence ({0}) opened at line {1}".format(open_char * open_len, start_line)
        )
    return "\n".join(stripped_out), fenced_blocks, fence_issues


def analyze_fences(text: str) -> Tuple[str, List[str]]:
    """Strip fenced code blocks and report fence issues."""
    stripped, _, fence_issues = scan_fences(text)
    return stripped, fence_issues


def extract_fenced_blocks_in_text(text: str) -> List[str]:
    """Return inner contents of fenced code blocks using CommonMark fence rules."""
    return scan_fences(text)[1]


def extract_headings_with_lines(text: str) -> List[Tuple[int, int, str]]:
    """Return list of (line_idx_0based, level, heading_title) outside fenced blocks."""
    cleaned, _ = analyze_fences(text)
    headings: List[Tuple[int, int, str]] = []
    for idx, line in enumerate(cleaned.split("\n")):
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))
    return headings


def extract_section_slice(
    lines: Sequence[str],
    headings: Sequence[Tuple[int, int, str]],
    heading_pos: int,
) -> str:
    """Extract text under headings[heading_pos] up to the next heading of <= level."""
    start_line, level, _ = headings[heading_pos]
    end_line = len(lines)
    for pos in range(heading_pos + 1, len(headings)):
        nxt_line, nxt_level, _ = headings[pos]
        if nxt_level <= level:
            end_line = nxt_line
            break
    return "\n".join(lines[start_line + 1 : end_line])


def normalize_verbatim_text(text: str) -> str:
    """Normalize blockquote markers, escaped quotes, and whitespace."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"^\s*>\s?", "", normalized, flags=re.MULTILINE)
    normalized = normalized.replace('\\"', '"')
    return re.sub(r"\s+", " ", normalized).strip()


def contains_verbatim_anchor(text: str, anchor: str) -> bool:
    """Return True if normalized text contains normalized verbatim anchor."""
    return normalize_verbatim_text(anchor) in normalize_verbatim_text(text)


def _is_escaped(text: str, index: int) -> bool:
    """Return True if text[index] is preceded by an odd number of backslashes."""
    n_bs = 0
    pos = index - 1
    while pos >= 0 and text[pos] == "\\":
        n_bs += 1
        pos -= 1
    return (n_bs % 2) == 1


def _strip_inline_code_spans(text: str) -> str:
    """Strip CommonMark single- and multi-backtick inline code spans."""
    out_chunks: List[str] = []
    for chunk in re.split(r"(\n[ \t]*\n)", text):
        out: List[str] = []
        i, n = 0, len(chunk)
        while i < n:
            if chunk[i] != "`" or _is_escaped(chunk, i):
                out.append(chunk[i])
                i += 1
                continue
            j = i
            while j < n and chunk[j] == "`":
                j += 1
            run = chunk[i:j]
            close = re.compile(r"(?<!`)" + run + r"(?!`)").search(chunk, j)
            if close:
                i = close.end()
            else:
                out.append(run)
                i = j
        out_chunks.append("".join(out))
    return "".join(out_chunks)


def _slugify_heading(title: str) -> Tuple[str, str]:
    """Return (github_slug, collapsed_slug) for an ATX Markdown heading title."""
    plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", title)
    plain = plain.replace("`", "")
    plain = re.sub(r"<[^>]+>", "", plain)
    plain = plain.strip().lower()
    kept = re.sub(r"[^\w\s-]", "", plain)
    gh_slug = kept.replace(" ", "-")
    collapsed_slug = re.sub(r"-+", "-", gh_slug).strip("-")
    return gh_slug, collapsed_slug


def extract_heading_slugs(text: str) -> Set[str]:
    """Return valid GitHub/CommonMark ATX heading fragment slugs for Markdown text."""
    slugs: Set[str] = set()
    counts: Dict[Tuple[int, str], int] = {}
    for _, _, title in extract_headings_with_lines(text):
        gh_slug, collapsed_slug = _slugify_heading(title)
        for kind, slug in ((0, gh_slug), (1, collapsed_slug if collapsed_slug != gh_slug else "")):
            if slug:
                idx = counts.get((kind, slug), 0)
                slugs.add(slug if idx == 0 else "{0}-{1}".format(slug, idx))
                counts[(kind, slug)] = idx + 1
    return slugs


def _parse_raw_link_target(raw_target: str) -> Optional[Tuple[str, str]]:
    """Normalize a raw Markdown link target into (path_only, fragment) or None if ignored."""
    cleaned = raw_target.strip()
    if cleaned.startswith("<") and ">" in cleaned:
        cleaned = cleaned[1 : cleaned.index(">")].strip()
    else:
        title_m = re.match(r'^(\S+?)(?:\s+["\'].*["\'])?$', cleaned)
        if title_m:
            cleaned = title_m.group(1)
    if not cleaned or any(cleaned.lower().startswith(scheme) for scheme in IGNORED_LINK_SCHEMES):
        return None
    path_only, _, fragment = cleaned.partition("#")
    return path_only.strip(), fragment.strip()


def extract_markdown_links_and_fragments(text: str) -> List[Tuple[str, str]]:
    """Extract (path_only, fragment) pairs from inline links and [id]: reference definitions."""
    cleaned, _ = analyze_fences(text)
    pairs: List[Tuple[str, str]] = []
    raw_targets = [m.group(1) for m in re.finditer(r"^\s{0,3}\[[^\]]+\]:\s*(.+?)\s*$", cleaned, re.MULTILINE)]
    raw_targets += [m.group(1) for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", _strip_inline_code_spans(cleaned))]
    for raw in raw_targets:
        parsed = _parse_raw_link_target(raw)
        if parsed is not None:
            pairs.append(parsed)
    return pairs


# ---------------------------------------------------------------------------
# Individual validation checks
# ---------------------------------------------------------------------------

def check_manifest(root: Path) -> List[str]:
    """Validate root plugin.json manifest fields, naming rules, bounds, and logo."""
    manifest_path = root / "plugin.json"
    rel = "plugin.json"
    if not manifest_path.is_file():
        return ["missing plugin.json at package root {0}".format(root)]
    raw, err = _read_utf8(manifest_path)
    if err or raw is None:
        return [err or "unable to read plugin.json"]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return ["invalid JSON in plugin.json: {0}".format(exc)]
    if not isinstance(data, dict):
        return ["plugin.json must decode to a JSON object"]

    issues: List[str] = []
    unknown_keys = sorted(k for k in data if k not in ALLOWED_MANIFEST_KEYS and k != "agents")
    if unknown_keys:
        issues.append("{0}: unknown/disallowed manifest key(s): {1}".format(rel, unknown_keys))
    for req in ("name", "version", "description"):
        val = data.get(req)
        if not isinstance(val, str) or not val.strip():
            issues.append("{0}: required field '{1}' must be a non-empty string".format(rel, req))

    name = data.get("name")
    if isinstance(name, str) and name.strip():
        if not KEBAB_NAME_RE.match(name):
            issues.append("{0}: 'name' ({1}) must match ^[a-z0-9]+(-[a-z0-9]+)*$".format(rel, name))
        for prefix in FORBIDDEN_PLUGIN_PREFIXES:
            if name.lower().startswith(prefix):
                issues.append("{0}: 'name' must not start with '{1}'".format(rel, prefix))

    if "displayName" in data:
        dn = data["displayName"]
        if not isinstance(dn, str) or not dn.strip():
            issues.append("{0}: 'displayName' must be a non-empty string when present".format(rel))
        else:
            for prefix in FORBIDDEN_PLUGIN_PREFIXES:
                if dn.strip().lower().startswith(prefix):
                    issues.append("{0}: 'displayName' must not start with '{1}'".format(rel, prefix))

    version = data.get("version")
    if isinstance(version, str) and version.strip() and not SEMVER_RE.match(version):
        issues.append("{0}: 'version' ({1}) must be valid SemVer".format(rel, version))

    if "suggestedPrompts" in data:
        sp = data["suggestedPrompts"]
        if not isinstance(sp, list):
            issues.append("{0}: 'suggestedPrompts' must be a list of strings".format(rel))
        else:
            if not 1 <= len(sp) <= 3:
                issues.append("{0}: 'suggestedPrompts' must contain 1 to 3 items (found {1})".format(rel, len(sp)))
            for idx, item in enumerate(sp):
                if not isinstance(item, str) or not item.strip():
                    issues.append("{0}: suggestedPrompts[{1}] must be a non-empty string".format(rel, idx))

    if "agents" in data:
        issues.append(
            "{0}: omit 'agents' field (agy auto-discovers agents/*.md; explicit 'agents' triggers strict warning)".format(rel)
        )

    if "skills" in data:
        sk = data["skills"]
        if not isinstance(sk, list):
            issues.append("{0}: 'skills' must be a list when present".format(rel))
        else:
            joined = "\n".join(str(x) for x in sk)
            for expected in EXPECTED_SKILLS:
                if expected not in joined:
                    issues.append("{0}: explicit 'skills' missing '{1}'".format(rel, expected))

    if data.get("logo") is not None:
        logo = data["logo"]
        if not isinstance(logo, str) or not logo.strip():
            issues.append("{0}: 'logo' must be a non-empty path string when set".format(rel))
        else:
            resolved = (root / logo).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                issues.append("{0}: 'logo' path escapes plugin root: {1}".format(rel, logo))
            else:
                if not resolved.is_file():
                    issues.append("{0}: configured 'logo' file missing: {1}".format(rel, logo))
                elif resolved.suffix.lower() not in VALID_LOGO_EXTENSIONS:
                    issues.append("{0}: invalid 'logo' extension: {1}".format(rel, resolved.suffix))
    return issues


def _check_symlink_containment(path: Path, resolved_root: Path, root: Path) -> Optional[str]:
    """Return an issue string if path is a dangling symlink or resolves outside root."""
    if not path.is_symlink():
        return None
    try:
        rel = str(path.relative_to(root))
    except ValueError:
        rel = str(path)
    try:
        resolved = path.resolve(strict=True)
    except OSError:
        return "{0}: dangling or unreadable symlink".format(rel)
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        return "{0}: symlink target escapes package root ({1})".format(rel, resolved)
    return None


def _frontmatter_issues(rel: str, raw: str) -> Tuple[Dict[str, Any], str, List[str]]:
    """Parse frontmatter and prefix parser errors / YAML 1.1 bool warnings with rel."""
    data, body, errors, bools = parse_yaml_frontmatter_with_bool_warnings(raw)
    return data, body, ["{0}: frontmatter: {1}".format(rel, e) for e in errors + bools]


def check_skills(root: Path) -> List[str]:
    """Validate skills/ inventory, SKILL.md frontmatter, budgets, and companion files."""
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        return ["missing skills/ directory under {0}".format(root)]

    issues: List[str] = []
    for expected in EXPECTED_SKILLS:
        if not (skills_dir / expected / "SKILL.md").is_file():
            issues.append("missing expected skill file: skills/{0}/SKILL.md".format(expected))

    for entry in _visible_entries(skills_dir):
        if entry.name not in EXPECTED_SKILLS or not entry.is_dir():
            issues.append("unexpected entry not in EXPECTED_SKILLS: skills/{0}".format(entry.name))
            continue
        skill_md = entry / "SKILL.md"
        rel = "skills/{0}/SKILL.md".format(entry.name)
        raw, err = _read_utf8(skill_md) if skill_md.is_file() else (None, None)
        if raw is None:
            if err:
                issues.append(err)
            continue

        data, body, fm_issues = _frontmatter_issues(rel, raw)
        issues.extend(fm_issues)

        name = data.get("name")
        if not isinstance(name, str) or not name:
            issues.append("{0}: frontmatter 'name' must be a non-empty string".format(rel))
        else:
            if not (1 <= len(name) <= 64) or not KEBAB_NAME_RE.match(name):
                issues.append("{0}: skill 'name' ({1}) must be kebab-case 1..64 chars".format(rel, name))
            if name != entry.name:
                issues.append(
                    "{0}: frontmatter 'name' ({1}) does not match folder name ({2})".format(rel, name, entry.name)
                )

        dmi = data.get("disable-model-invocation")
        if "disable-model-invocation" in data and not isinstance(dmi, bool):
            issues.append("{0}: 'disable-model-invocation' must be boolean".format(rel))
        elif entry.name in USER_INVOKED_SKILLS and dmi is not True:
            issues.append("{0}: user-invoked skill must set disable-model-invocation: true".format(rel))
        elif entry.name in MODEL_INVOKED_SKILLS and dmi is True:
            issues.append("{0}: model-invoked skill must not set disable-model-invocation: true".format(rel))

        desc = data.get("description")
        if not isinstance(desc, str) or not desc.strip():
            issues.append("{0}: frontmatter 'description' must be a non-empty string".format(rel))
        elif len(desc) > 1024:
            issues.append("{0}: 'description' exceeds 1024 chars ({1})".format(rel, len(desc)))
        elif dmi is not True and not re.search(
            r"(don't\s+use|do\s+not\s+use|avoid\s+when|not\s+for|skip\s+(?:for|when))", desc, re.IGNORECASE
        ):
            issues.append("{0}: model-invoked skill description missing negative trigger guidance".format(rel))

        body_lines = len(body.splitlines())
        body_bytes = len(body.encode("utf-8"))
        if body_lines >= 500:
            issues.append("{0}: body has {1} lines (must be < 500)".format(rel, body_lines))
        if body_bytes >= 24000:
            issues.append("{0}: body has {1} bytes (must be < 24000)".format(rel, body_bytes))

        for sub_name in ("references", "resources"):
            sub_dir = entry / sub_name
            if not sub_dir.is_dir():
                continue
            for item in sorted(sub_dir.rglob("*")):
                if not item.is_file() or "__pycache__" in item.parts:
                    continue
                item_rel = item.relative_to(root).as_posix()
                if len(item.relative_to(sub_dir).parts) > 1:
                    issues.append("{0}: skill companion file exceeds 1-level depth under {1}/".format(item_rel, sub_name))
                if item.stat().st_size == 0:
                    issues.append("{0}: empty companion file".format(item_rel))
                    continue
                if item.suffix.lower() == ".md":
                    txt, r_err = _read_utf8(item)
                    if txt is None:
                        issues.append(r_err or "unable to read {0}".format(item_rel))
                        continue
                    if txt.lstrip("\ufeff").startswith("---"):
                        fm_sub = parse_yaml_frontmatter(txt)[0]
                        if any(k in fm_sub for k in (
                            "name", "description", "tools", "disable-model-invocation",
                            "model", "subagent", "mainAgent", "commandExecutionPolicy",
                        )):
                            issues.append("{0}: companion markdown must not declare skill/agent frontmatter".format(item_rel))
    return issues


def check_agents(root: Path) -> List[str]:
    """Validate agents/ inventory, frontmatter, and read-only tool safety."""
    agents_dir = root / "agents"
    if not agents_dir.is_dir():
        return ["missing agents/ directory under {0}".format(root)]

    issues: List[str] = []
    expected_files = {stem + ".md" for stem in EXPECTED_AGENTS}
    for stem in EXPECTED_AGENTS:
        if not (agents_dir / (stem + ".md")).is_file():
            issues.append("missing expected agent file: agents/{0}.md".format(stem))

    for agent_file in _visible_entries(agents_dir):
        rel = "agents/{0}".format(agent_file.name)
        if agent_file.name not in expected_files or not agent_file.is_file():
            issues.append("unexpected entry not in EXPECTED_AGENTS: {0}".format(rel))
            continue
        raw, err = _read_utf8(agent_file)
        if raw is None:
            issues.append(err or "unable to read {0}".format(rel))
            continue

        data, _, fm_issues = _frontmatter_issues(rel, raw)
        issues.extend(fm_issues)

        name = data.get("name")
        if not isinstance(name, str) or name != agent_file.stem:
            issues.append(
                "{0}: frontmatter 'name' ({1!r}) must match filename stem '{2}'".format(rel, name, agent_file.stem)
            )

        desc = data.get("description")
        if not isinstance(desc, str) or not desc.strip():
            issues.append("{0}: frontmatter 'description' must be a non-empty string".format(rel))

        tools = data.get("tools")
        if not isinstance(tools, list) or not tools:
            issues.append("{0}: 'tools' must be a non-empty list".format(rel))
        else:
            for tool in tools:
                if not isinstance(tool, str):
                    issues.append("{0}: tool entry {1!r} must be a string".format(rel, tool))
                elif tool in DISALLOWED_AGENT_WRITE_TOOLS:
                    issues.append("{0}: read-only agent must not declare write tool '{1}'".format(rel, tool))
                elif tool not in VALID_READONLY_AGENT_TOOLS:
                    issues.append("{0}: unknown/disallowed Antigravity tool '{1}'".format(rel, tool))

        if data.get("model") is not None and data["model"] not in VALID_AGENT_MODELS:
            issues.append(
                "{0}: invalid 'model' {1!r} (expected one of {2})".format(rel, data["model"], sorted(VALID_AGENT_MODELS))
            )

        if "commandExecutionPolicy" in data:
            pol = data["commandExecutionPolicy"]
            if not isinstance(pol, str):
                issues.append(
                    "{0}: 'commandExecutionPolicy' must be a string (quote \"off\" in YAML 1.1; got {1!r})".format(rel, pol)
                )
            elif pol not in VALID_EXECUTION_POLICIES:
                issues.append("{0}: invalid 'commandExecutionPolicy' {1!r}".format(rel, pol))
    return issues


_REF_DEF_RE = re.compile(
    r'^\s{0,3}\[[^\]]+\]:\s+(?:<[^>\n]+>|[^\s\n]+)(?:\s+(?:"[^"\n]*"|\'[^\'\n]*\'|\([^)\n]*\)))?\s*$',
    re.MULTILINE,
)
_PLACEHOLDER_RE = re.compile(r"\[([A-Z][A-Z0-9_]+)\](?!\()")


def _check_prompt_unit(
    label: str,
    unit_lines: Sequence[str],
    unit_headings: Sequence[Tuple[int, int, str]],
    target_level: int,
) -> List[str]:
    """Verify 6-heading AC2 schema and [UPPER_SNAKE] Inputs/Prompt Template parity."""
    matched = [
        (pos, title)
        for pos, (_, lvl, title) in enumerate(unit_headings)
        if lvl == target_level and title in REQUIRED_PROMPT_HEADINGS
    ]
    ordered_titles = [t for _, t in matched]
    if ordered_titles != list(REQUIRED_PROMPT_HEADINGS):
        return ["{0}: expected headings {1} in order, found {2}".format(
            label, list(REQUIRED_PROMPT_HEADINGS), ordered_titles
        )]

    issues: List[str] = []
    by_title = {title: pos for pos, title in matched}
    inputs_text = extract_section_slice(unit_lines, unit_headings, by_title["Inputs"])
    template_text = extract_section_slice(unit_lines, unit_headings, by_title["Prompt Template"])
    inputs_tokens = set(_PLACEHOLDER_RE.findall(_REF_DEF_RE.sub("", inputs_text)))
    unfenced_text, fenced_blocks, _ = scan_fences(template_text)
    unfenced_tokens = set(_PLACEHOLDER_RE.findall(_REF_DEF_RE.sub("", unfenced_text)))
    if not fenced_blocks:
        issues.append("{0}: Prompt Template section must include at least one fenced code block".format(label))
    elif unfenced_tokens:
        issues.append(
            "{0}: unexpected unfenced placeholder(s) in Prompt Template: {1}".format(label, sorted(unfenced_tokens))
        )
    template_tokens = set(unfenced_tokens)
    for blk in fenced_blocks:
        template_tokens.update(_PLACEHOLDER_RE.findall(blk))

    if not inputs_tokens:
        issues.append("{0}: no [UPPER_SNAKE] placeholders found in Inputs".format(label))
    if not template_tokens:
        issues.append("{0}: no [UPPER_SNAKE] placeholders found in Prompt Template".format(label))
    if inputs_tokens != template_tokens:
        issues.append(
            "{0}: placeholder mismatch (Inputs-only={1}, Prompt-Template-only={2})".format(
                label, sorted(inputs_tokens - template_tokens), sorted(template_tokens - inputs_tokens)
            )
        )
    return issues


def _check_orchestration_patterns(rel: str, lines: Sequence[str], headings: Sequence[Tuple[int, int, str]]) -> List[str]:
    """Verify Pattern 0..7 sections each satisfy the AC2 schema at heading level 3."""
    issues: List[str] = []
    pattern_positions = [
        (pos, title, int(m.group(1)))
        for pos, (_, lvl, title) in enumerate(headings)
        for m in [re.match(r"^Pattern\s+([0-7])\b", title)]
        if lvl == 2 and m
    ]
    found_nums = {num for _, _, num in pattern_positions}
    if found_nums != set(range(8)):
        issues.append("{0}: expected Pattern 0..7 sections, found {1}".format(rel, sorted(found_nums)))
    for idx_p, (h_pos, h_title, _) in enumerate(pattern_positions):
        start_ln = headings[h_pos][0]
        end_ln = headings[pattern_positions[idx_p + 1][0]][0] if idx_p + 1 < len(pattern_positions) else len(lines)
        sub_headings = [(ln - start_ln, lvl, ttl) for ln, lvl, ttl in headings if start_ln <= ln < end_ln]
        issues.extend(_check_prompt_unit(
            "{0} [{1}]".format(rel, h_title), lines[start_ln:end_ln], sub_headings, target_level=3
        ))
    return issues


def check_prompts(root: Path) -> List[str]:
    """Validate prompts/ inventory, substance, fences, AC2 schema, placeholder parity, and verbatim anchors."""
    prompts_dir = root / "prompts"
    if not prompts_dir.is_dir():
        return ["missing prompts/ directory under {0}".format(root)]

    issues: List[str] = []
    for entry in _visible_entries(prompts_dir):
        if entry.name not in EXPECTED_PROMPTS:
            issues.append("unexpected entry not in EXPECTED_PROMPTS: prompts/{0}".format(entry.name))

    for fname in EXPECTED_PROMPTS:
        fpath = prompts_dir / fname
        rel = "prompts/{0}".format(fname)
        if not fpath.is_file():
            issues.append("missing required prompt file: {0}".format(rel))
            continue
        raw, err = _read_utf8(fpath)
        if raw is None:
            issues.append(err or "unable to read {0}".format(rel))
            continue

        lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        n_bytes = len(raw.encode("utf-8"))
        if len(lines) < 40 or n_bytes < 1500:
            issues.append("{0}: insufficient substance ({1} lines, {2} bytes)".format(rel, len(lines), n_bytes))
        if STUB_MARKER_RE.search(raw):
            issues.append("{0}: contains placeholder/stub marker".format(rel))
        issues.extend("{0}: {1}".format(rel, fi) for fi in analyze_fences(raw)[1])

        headings = extract_headings_with_lines(raw)
        if fname in STANDALONE_PROMPTS:
            issues.extend(_check_prompt_unit(rel, lines, headings, target_level=2))
        elif fname == "orchestration-patterns.md":
            issues.extend(_check_orchestration_patterns(rel, lines, headings))

    verbatim_targets = (
        (VERBATIM_DESLOP_PROMPT, "verbatim deslop review prompt", (
            "docs/workflow-evaluations.md",
            "prompts/deslop-multi-family-review.md",
            "skills/deslop-review/SKILL.md",
        )),
        (VERBATIM_GOATED_PROMPT, "verbatim goated prompts meta-prompt", (
            "docs/workflow-evaluations.md",
            "prompts/goated-prompts-extractor.md",
            "skills/goated-prompts/SKILL.md",
        )),
    )
    for anchor, label, rels in verbatim_targets:
        for rel in rels:
            tpath = root / rel
            txt, err = _read_utf8(tpath) if tpath.is_file() else (None, None)
            if txt is None:
                issues.append(err or "missing {0} target: {1}".format(label, rel))
            elif not contains_verbatim_anchor(txt, anchor):
                issues.append("{0}: missing exact {1}".format(rel, label))
    return issues


def collect_markdown_files(root: Path) -> List[Path]:
    """Collect deliverable Markdown files (README.md, docs/, prompts/, skills/, agents/), excluding tests/."""
    md_files = [root / "README.md"] if (root / "README.md").is_file() else []
    for name in ("docs", "prompts", "skills", "agents"):
        if (root / name).is_dir():
            md_files.extend(sorted((root / name).rglob("*.md")))
    return md_files


def collect_deliverable_files(root: Path) -> List[Path]:
    """Collect every deliverable file (top-level README/plugin.json/*.py plus package dirs), excluding tests/."""
    files = [root / name for name in ("README.md", "plugin.json") if (root / name).is_file()]
    files.extend(sorted(root.glob("*.py")))
    for name in DELIVERABLE_DIRS:
        if (root / name).is_dir():
            files.extend(
                p for p in sorted((root / name).rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts
            )
    return files


def check_links_and_fences(root: Path) -> List[str]:
    """Verify relative Markdown links, heading anchors, 1-level skill resource depth, and fences."""
    issues: List[str] = []
    resolved_root = root.resolve()
    has_tests_dir = (root / "tests").is_dir()
    slug_cache: Dict[Path, Set[str]] = {}

    def slugs_for(path: Path) -> Set[str]:
        if path not in slug_cache:
            txt, _ = _read_utf8(path)
            slug_cache[path] = extract_heading_slugs(txt) if txt else set()
        return slug_cache[path]

    readme_raw, _ = _read_utf8(root / "README.md") if (root / "README.md").is_file() else (None, None)
    if readme_raw is None:
        issues.append("missing README.md at package root")
    elif not readme_raw.strip():
        issues.append("README.md is empty")

    for md_file in collect_markdown_files(root):
        rel = md_file.relative_to(root).as_posix()
        raw, err = _read_utf8(md_file)
        if raw is None:
            issues.append(err or "unable to read {0}".format(rel))
            continue
        if not rel.startswith("prompts/"):  # prompts/ fences are reported by check_prompts
            issues.extend("{0}: {1}".format(rel, fi) for fi in analyze_fences(raw)[1])

        for path_only, fragment in extract_markdown_links_and_fragments(raw):
            if not path_only:
                if fragment and fragment.lower() not in slugs_for(md_file.resolve()):
                    issues.append("{0}: broken heading anchor -> #{1}".format(rel, fragment))
                continue
            target = (md_file.parent / path_only).resolve()
            try:
                rel_to_root = target.relative_to(resolved_root)
            except ValueError:
                issues.append("{0}: relative link escapes package root -> {1}".format(rel, path_only))
                continue
            if not target.exists():
                # Allow README links to tests/ when validating a stripped distribution copy lacking tests/
                if rel == "README.md" and not has_tests_dir and rel_to_root.parts[:1] == ("tests",):
                    continue
                issues.append("{0}: broken relative link -> {1}".format(rel, path_only))
                continue
            if fragment and target.is_file() and target.suffix.lower() == ".md":
                if fragment.lower() not in slugs_for(target):
                    issues.append("{0}: broken heading anchor -> {1}#{2}".format(rel, path_only, fragment))
            if md_file.name == "SKILL.md" and md_file.parent.parent.name == "skills":
                try:
                    rel_skill = target.relative_to(md_file.parent.resolve())
                except ValueError:
                    continue
                if rel_skill.parts[:1] in (("references",), ("resources",)) and len(rel_skill.parts) > 2:
                    issues.append("{0}: skill resource link exceeds 1-level depth -> {1}".format(rel, path_only))
    return issues


def check_python_files(root: Path) -> List[str]:
    """Validate Python AST syntax (incl. Py 3.8 & top-level await) and executable permissions."""
    issues: List[str] = []
    self_script = root / SELF_REL
    if not self_script.is_file():
        issues.append("missing {0}".format(SELF_REL))
    elif not os.access(self_script, os.X_OK):
        issues.append("{0} is not executable (chmod +x required)".format(SELF_REL))
    for required in ("skills/best-of-n/resources/best_of_n_workflow.py",
                     "skills/best-of-n/resources/evaluate.py",
                     "scripts/benchmark.py", "scripts/benchmark_cases.py"):
        if not (root / required).is_file():
            issues.append("missing " + required)

    for py_file in (p for p in collect_deliverable_files(root) if p.suffix == ".py"):
        rel = py_file.relative_to(root).as_posix()
        raw, err = _read_utf8(py_file)
        if raw is None:
            issues.append(err or "unable to read {0}".format(rel))
            continue
        try:
            if py_file.name == "best_of_n_workflow.py":
                ast.parse(raw, filename=str(py_file), mode="exec", type_comments=True, feature_version=(3, 8))
                compile(raw, str(py_file), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            else:
                ast.parse(raw, filename=str(py_file))
        except SyntaxError as exc:
            issues.append("{0}: Python syntax issue: {1}".format(rel, exc))
    return issues


def python_isolation_issues(rel: str, source: str) -> List[str]:
    """AST check: no sqlite3 import/reference, no history/global path literals or split path constants."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []  # reported by check_python_files
    issues: Set[str] = set()
    segments: Set[str] = set()
    for node in ast.walk(tree):
        modules = [a.name for a in node.names] if isinstance(node, ast.Import) else (
            [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        )
        if any(mod.split(".")[0] == "sqlite3" for mod in modules):
            issues.add("{0}: forbidden sqlite3 import".format(rel))
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if HISTORY_PATH_RE.search(node.value):
                issues.add("{0}: forbidden history path string literal".format(rel))
            if GLOBAL_SKILL_PATH_RE.search(node.value):
                issues.add("{0}: forbidden global skill path string literal".format(rel))
            segments.update(s for s in re.split(r"[/\\]", node.value) if s)
    if rel != SELF_REL:  # the validator necessarily names the tokens it forbids
        if "sqlite3" in segments or any(s.startswith("sqlite3.") for s in segments):
            issues.add("{0}: forbidden sqlite3 module reference".format(rel))
        if {".agents", "skills"} <= segments:
            issues.add("{0}: split path constants form a global skills path".format(rel))
        if "antigravity" in segments and segments & {"brain", "conversations"}:
            issues.add("{0}: split path constants form a history path".format(rel))
    return sorted(issues)


def text_isolation_issues(rel: str, text: str) -> List[str]:
    """Line check: history paths banned everywhere; global paths only on negated README/docs lines."""
    issues: List[str] = []
    doc_guard_allowed = rel == "README.md" or (rel.startswith("docs/") and rel.count("/") == 1 and rel.endswith(".md"))
    for lineno, line in enumerate(text.splitlines(), start=1):
        if HISTORY_PATH_RE.search(line):
            issues.append("{0}:{1}: forbidden history path reference".format(rel, lineno))
        if GLOBAL_SKILL_PATH_RE.search(line) and not (doc_guard_allowed and DOC_GLOBAL_PATH_GUARD_RE.search(line)):
            issues.append("{0}:{1}: forbidden global skill path reference".format(rel, lineno))
    return issues


def file_isolation_issues(rel: str, text: str) -> List[str]:
    """Combine line-level and (for .py files) AST-level isolation checks for one deliverable file."""
    issues = text_isolation_issues(rel, text)
    if rel.endswith(".py"):
        issues.extend(python_isolation_issues(rel, text))
    return issues


def check_history_and_global_isolation(root: Path) -> List[str]:
    """Ensure zero local history access, zero global skill paths, contained symlinks, and no legacy workflows."""
    issues: List[str] = []
    for legacy_dir in (root / ".agents" / "workflows", root / "workflows", root / "global_workflows"):
        found = sorted(legacy_dir.glob("*.md")) if legacy_dir.is_dir() else []
        if found:
            issues.append("deprecated workflow files in {0}: {1}".format(
                legacy_dir.relative_to(root).as_posix(), [f.name for f in found]
            ))

    resolved_root = root.resolve()
    for name in DELIVERABLE_DIRS:
        base = root / name
        for p in [base] + (sorted(base.rglob("*")) if base.is_dir() else []):
            sym_err = _check_symlink_containment(p, resolved_root, root)
            if sym_err:
                issues.append(sym_err)

    for fpath in collect_deliverable_files(root):
        rel = fpath.relative_to(root).as_posix()
        raw, err = _read_utf8(fpath)
        if raw is None:
            issues.append(err or "unable to read {0}".format(rel))
            continue
        issues.extend(file_isolation_issues(rel, raw))
    return issues


def check_agy_cli(root: Path, skip_agy: bool) -> List[str]:
    """Run `agy plugin validate --strict --json` unless --skip-agy is specified."""
    if skip_agy:
        return []
    agy_bin = shutil.which("agy")
    fallback = Path.home() / ".gemini" / "bin" / "agy"
    if not agy_bin and os.path.isfile(fallback):
        agy_bin = str(fallback)
    if not agy_bin:
        return ["agy binary not found on PATH or at ~/.gemini/bin/agy (use --skip-agy to bypass)"]
    try:
        proc = subprocess.run(
            [agy_bin, "plugin", "validate", "--strict", "--json", str(root)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return ["failed to execute agy plugin validate: {0}".format(exc)]

    try:
        parsed = json.loads(proc.stdout) if proc.stdout.strip() else None
    except json.JSONDecodeError:
        parsed = None
    if not isinstance(parsed, dict):
        return ["agy plugin validate did not return valid JSON (rc={0}, stderr={1})".format(
            proc.returncode, proc.stderr.strip()
        )]

    issues: List[str] = []
    findings = parsed.get("findings", [])
    if not isinstance(findings, list):
        issues.append("agy output missing valid 'findings' list (got {0!r})".format(findings))
    else:
        for finding in findings:
            if not isinstance(finding, dict):
                issues.append("agy output contains malformed finding entry: {0!r}".format(finding))
                continue
            sev = finding.get("severity")
            if isinstance(sev, str) and sev.lower() in ("error", "warning"):
                issues.append("agy {0} ({1}): {2}".format(
                    sev.lower(), finding.get("file") or "plugin", finding.get("message") or ""
                ))
    if proc.returncode != 0 and not issues:
        issues.append("agy plugin validate --strict exited {0}".format(proc.returncode))

    components = parsed.get("components")
    if not isinstance(components, dict):
        issues.append("agy output missing valid 'components' object (got {0!r})".format(components))
    else:
        for kind, expected in (("skills", EXPECTED_SKILLS), ("agents", EXPECTED_AGENTS)):
            count = components.get(kind, 0)
            if not isinstance(count, int) or isinstance(count, bool) or count < len(expected):
                issues.append("agy discovered {0} {1} (expected >= {2})".format(count, kind, len(expected)))
    return issues


def run_validation(root: Path, skip_agy: bool = False, verbose: bool = False) -> int:
    """Execute all validation checks read-only and return exit code (0 or 1)."""
    resolved_root = root.resolve()
    checks = [
        ("manifest", lambda: check_manifest(resolved_root)),
        ("skills", lambda: check_skills(resolved_root)),
        ("agents", lambda: check_agents(resolved_root)),
        ("prompts", lambda: check_prompts(resolved_root)),
        ("links_and_fences", lambda: check_links_and_fences(resolved_root)),
        ("python_ast", lambda: check_python_files(resolved_root)),
        ("privacy_isolation", lambda: check_history_and_global_isolation(resolved_root)),
        ("agy_cli", lambda: check_agy_cli(resolved_root, skip_agy=skip_agy)),
    ]

    all_issues: List[str] = []
    for label, fn in checks:
        found = fn()
        all_issues.extend("[{0}] {1}".format(label, item) for item in found)
        if not found and verbose:
            print("PASS [{0}]: {1}".format(label, "skipped" if (label == "agy_cli" and skip_agy) else "ok"))

    if all_issues:
        print("Validation found {0} issue(s):".format(len(all_issues)))
        for issue in all_issues:
            print("  - {0}".format(issue))
        return 1
    print("OK: All {0} checks passed (0 issues, 0 warnings{1}).".format(
        len(checks), ", agy skipped" if skip_agy else ""
    ))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate rnd-orchestration-kit Antigravity package structure and invariants."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to the package root directory (default: repo root).",
    )
    parser.add_argument("--skip-agy", action="store_true", help="Skip running `agy plugin validate --strict --json`.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print per-check pass details.")
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        print("Invalid --root directory: {0}".format(args.root))
        return 1
    return run_validation(args.root, skip_agy=args.skip_agy, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
