"""Best-of-N parallel evaluation workflow for Antigravity `/run-workflow`.

Runs N isolated candidate agents (`workspace="branch"`) against a deterministic
test/eval command and selects the winner deterministically.

Args schema (passed via `run_workflow(..., Args={...})`):
    task (str, required): Verbatim user task and constraints (Pattern 6).
    eval_command (str, required): Deterministic test/eval command to run.
    n (int, optional): Number of parallel attempts (>= 2, default 3).
    model_tier (str, optional): "inherit" | "flash_lite" | "flash" | "pro".
    locked_paths (list[str], optional): Paths candidates must leave unmodified.
    higher_is_better (bool, optional): Score direction (default True).

Execution note: `/run-workflow` executes scripts in Python 3.8+ with top-level
`await` enabled (`ast.PyCF_ALLOW_TOP_LEVEL_AWAIT`) and injects `args`, `log`,
`phase`, `agent`, `parallel`, `WORKSPACES`, etc.
"""

from collections.abc import Mapping
import math
import posixpath
import re
from typing import Any, Dict, List, Optional, Tuple

VALID_MODEL_TIERS: Tuple[str, ...] = ("inherit", "flash_lite", "flash", "pro")

RESULT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "attempt_id": {"type": "integer"},
        "eval_command_ran": {"type": "string"},
        "passed": {"type": "boolean"},
        "score": {"type": "number"},
        "metric_summary": {"type": "string"},
        "patch_or_diff": {"type": "string"},
        "notes": {"type": "string"},
    },
    "required": [
        "attempt_id",
        "eval_command_ran",
        "passed",
        "score",
        "metric_summary",
        "patch_or_diff",
    ],
}


def _parse_bool(raw_val: Any, field_name: str, default: bool) -> bool:
    """Strictly parse boolean config values without truthy-string coercion."""
    if raw_val is None:
        return default
    if isinstance(raw_val, bool):
        return raw_val
    if isinstance(raw_val, int):
        if raw_val in (0, 1):
            return bool(raw_val)
        raise ValueError(f"{field_name} must be a boolean or 0/1, got {raw_val!r}.")
    if isinstance(raw_val, str):
        normalized = raw_val.strip().lower()
        if normalized in ("true", "1", "yes"):
            return True
        if normalized in ("false", "0", "no"):
            return False
        raise ValueError(f"{field_name} must be a valid boolean string, got {raw_val!r}.")
    raise ValueError(f"{field_name} must be a boolean, got {raw_val!r}.")


def _parse_n(raw_n: Any) -> int:
    """Strictly parse attempt count n >= 2, rejecting bools, floats, and non-scalars."""
    if raw_n is None:
        return 3
    if isinstance(raw_n, bool):
        raise ValueError("args['n'] must be an integer >= 2, not bool.")
    if isinstance(raw_n, int):
        n = raw_n
    elif isinstance(raw_n, str):
        cleaned = raw_n.strip()
        if not re.fullmatch(r"[+-]?[0-9]+", cleaned):
            raise ValueError(f"args['n'] must be an integer >= 2, got {raw_n!r}.")
        n = int(cleaned)
    else:
        raise ValueError(f"args['n'] must be an integer >= 2, got {raw_n!r}.")
    if n < 2:
        raise ValueError("args['n'] must be >= 2 for Best-of-N.")
    return n


def _parse_locked_paths(raw_locked: Any) -> List[str]:
    """Parse locked_paths from None, comma-separated str, or list/tuple/set of strs."""
    if raw_locked is None:
        return []
    if isinstance(raw_locked, str):
        return [part.strip() for part in raw_locked.split(",") if part.strip()]
    if isinstance(raw_locked, (list, tuple, set)):
        paths: List[str] = []
        for item in raw_locked:
            if not isinstance(item, str):
                raise ValueError(
                    f"args['locked_paths'] entries must be strings, got {item!r}."
                )
            cleaned = item.strip()
            if cleaned:
                paths.append(cleaned)
        if isinstance(raw_locked, set):
            paths.sort()
        return paths
    raise ValueError(
        "args['locked_paths'] must be None, a comma-separated string, or a "
        f"list/tuple/set of strings, got {type(raw_locked).__name__}."
    )


_GIT_ESCAPES: Dict[str, int] = {
    "a": 0x07,
    "b": 0x08,
    "t": 0x09,
    "n": 0x0A,
    "v": 0x0B,
    "f": 0x0C,
    "r": 0x0D,
    '"': 0x22,
    "\\": 0x5C,
}

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DIFF_GIT_BOTH_QUOTED_RE = re.compile(r'^("(?:[^"\\]|\\.)+") ("(?:[^"\\]|\\.)+")\s*$')
_DIFF_GIT_LEFT_QUOTED_RE = re.compile(r'^("(?:[^"\\]|\\.)+") ([^"\s][^"]*?)\s*$')
_DIFF_GIT_RIGHT_QUOTED_RE = re.compile(r'^([^"\s][^"]*?) ("(?:[^"\\]|\\.)+")\s*$')


def _normalize_rel_path(raw_path: str) -> str:
    """Normalize a diff/locked path for prefix and exact comparison."""
    cleaned = raw_path.strip().replace("\\", "/").lstrip("/")
    if not cleaned:
        return ""
    return posixpath.normpath(cleaned).lstrip("/")


def _unquote_git_path(token: str) -> str:
    """Decode git C-style quoted paths (escapes and multi-byte UTF-8 octals)."""
    s = token.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        inner = s[1:-1]
        buf = bytearray()
        i = 0
        n = len(inner)
        while i < n:
            ch = inner[i]
            if ch == "\\" and i + 1 < n:
                nxt = inner[i + 1]
                if nxt in _GIT_ESCAPES:
                    buf.append(_GIT_ESCAPES[nxt])
                    i += 2
                    continue
                if "0" <= nxt <= "7":
                    end = i + 2
                    while end < n and end < i + 4 and "0" <= inner[end] <= "7":
                        end += 1
                    val = int(inner[i + 1 : end], 8)
                    if val <= 0xFF:
                        buf.append(val)
                    else:
                        buf.extend(inner[i:end].encode("utf-8"))
                    i = end
                    continue
            buf.extend(ch.encode("utf-8"))
            i += 1
        return buf.decode("utf-8", errors="replace")
    return s


def _split_unquoted_diff_git(rest: str) -> Tuple[Optional[str], Optional[str], bool]:
    """Split unquoted `a/<old> b/<new>` or `--no-prefix` `<old> <new>` safely."""
    stripped = rest.rstrip()
    if not stripped:
        return None, None, True

    # 1. Fast-path symmetric headers (odd length with middle space):
    #    - Prefixed:    `a/<p> b/<p>` (incl. `a/<b> b/<b>`, `a/<a> b/<a>`) -> strip_ab=True
    #    - --no-prefix: `<p> <p>`     (incl. `a/<p> a/<p>`, `b/<p> b/<p>`) -> strip_ab=False
    if len(stripped) % 2 == 1:
        mid = len(stripped) // 2
        if stripped[mid] == " ":
            left_sym = stripped[:mid]
            right_sym = stripped[mid + 1 :]
            if (
                left_sym.startswith("a/")
                and right_sym.startswith("b/")
                and left_sym[2:]
                and left_sym[2:] == right_sym[2:]
            ):
                return left_sym, right_sym, True
            if left_sym and left_sym == right_sym:
                return left_sym, right_sym, False

    # 2. Asymmetric prefixed rename/copy: `a/<old> b/<new>`
    if stripped.startswith("a/"):
        splits = [m.start() for m in re.finditer(r" b/", stripped)]
        if len(splits) == 1:
            pos = splits[0]
            left = stripped[:pos]
            right = stripped[pos + 1 :]
            if left[2:] and right[2:]:
                return left, right, True
            return None, None, True
        if len(splits) > 1:
            candidates: List[Tuple[int, str, str]] = []
            for pos in splits:
                left = stripped[:pos]
                right = stripped[pos + 1 :]
                left_p = left[2:]
                right_p = right[2:]
                if not left_p or not right_p:
                    continue
                left_ext = posixpath.splitext(left_p)[1]
                right_ext = posixpath.splitext(right_p)[1]
                score = (
                    (2 if posixpath.dirname(left_p) == posixpath.dirname(right_p) else 0)
                    + (2 if left_ext and left_ext == right_ext else 0)
                    + (1 if posixpath.basename(left_p) == posixpath.basename(right_p) else 0)
                )
                candidates.append((score, left, right))
            if candidates:
                candidates.sort(key=lambda item: item[0], reverse=True)
                if len(candidates) == 1 or candidates[0][0] > candidates[1][0]:
                    return candidates[0][1], candidates[0][2], True
            return None, None, True

    # 3. Asymmetric `--no-prefix` fallback when unambiguous single space separator exists
    #    (covers `tests/old.py tests/new.py`, `a/old.py a/new.py`, `a/old.py src/new.py`,
    #    and `b/old.py b/new.py` because `splits` had no ` b/` separator).
    if stripped.count(" ") == 1:
        left_np, right_np = stripped.split(" ", 1)
        if left_np and right_np:
            return left_np, right_np, False
    return None, None, True


def extract_diff_paths(patch_or_diff: Optional[str]) -> List[str]:
    """Extract normalized file paths touched in git or unified diff headers."""
    if not patch_or_diff or not isinstance(patch_or_diff, str):
        return []
    lines = patch_or_diff.splitlines()
    found: List[str] = []
    seen = set()
    rem_old = 0
    rem_new = 0
    section_strip_ab: Optional[bool] = None

    def add_path(raw: str, strip_ab: bool = True) -> None:
        p = _unquote_git_path(raw)
        if not p or p == "/dev/null":
            return
        if strip_ab and (p.startswith("a/") or p.startswith("b/")):
            p = p[2:]
        norm = _normalize_rel_path(p)
        if norm and norm not in seen:
            seen.add(norm)
            found.append(norm)

    def _hdr_strip_ab(minus_raw: Optional[str], plus_raw: Optional[str]) -> bool:
        if section_strip_ab is False:
            return False
        if minus_raw is not None and plus_raw is not None:
            unq_m = _unquote_git_path(minus_raw)
            unq_p = _unquote_git_path(plus_raw)
            pair_noprefix_ab = (
                (unq_m.startswith("a/") and unq_p.startswith("a/"))
                or (unq_m.startswith("b/") and unq_p.startswith("b/"))
            )
            if pair_noprefix_ab:
                return False
        return True

    for idx, line in enumerate(lines):
        if line.startswith("diff --git "):
            rem_old = 0
            rem_new = 0
            rest = line[len("diff --git ") :]
            m = (
                _DIFF_GIT_BOTH_QUOTED_RE.match(rest)
                or _DIFF_GIT_LEFT_QUOTED_RE.match(rest)
                or _DIFF_GIT_RIGHT_QUOTED_RE.match(rest)
            )
            if m:
                a_part, b_part = m.group(1), m.group(2)
                unq_a = _unquote_git_path(a_part)
                unq_b = _unquote_git_path(b_part)
                strip_ab = (unq_a.startswith("a/") or unq_a == "/dev/null") and (
                    unq_b.startswith("b/") or unq_b == "/dev/null"
                )
            else:
                a_part, b_part, strip_ab = _split_unquoted_diff_git(rest)
            section_strip_ab = strip_ab if (a_part or b_part) else None
            if a_part:
                add_path(a_part, strip_ab=strip_ab)
            if b_part:
                add_path(b_part, strip_ab=strip_ab)
            continue

        if rem_old > 0 or rem_new > 0:
            is_next_file_hdr = False
            if (
                line.startswith("--- ")
                and idx + 1 < len(lines)
                and lines[idx + 1].startswith("+++ ")
            ):
                raw_m = line[4:].split("\t", 1)[0].strip()
                raw_p = lines[idx + 1][4:].split("\t", 1)[0].strip()
                has_ab_or_null = (
                    line[4:].lstrip().startswith(("a/", '"a/', "/dev/null"))
                    or lines[idx + 1][4:].lstrip().startswith(("b/", '"b/', "/dev/null"))
                )
                has_following_hunk = idx + 2 < len(lines) and bool(_HUNK_HEADER_RE.match(lines[idx + 2]))
                matching_plain_path = (
                    bool(raw_m)
                    and raw_m == raw_p
                    and not any(ch.isspace() for ch in raw_m)
                    and ("/" in raw_m or "." in raw_m)
                )
                is_next_file_hdr = has_ab_or_null or has_following_hunk or matching_plain_path
            if is_next_file_hdr:
                rem_old = 0
                rem_new = 0
            elif line.startswith(" "):
                if rem_old > 0:
                    rem_old -= 1
                if rem_new > 0:
                    rem_new -= 1
                continue
            elif line.startswith("-"):
                if rem_old > 0:
                    rem_old -= 1
                continue
            elif line.startswith("+"):
                if rem_new > 0:
                    rem_new -= 1
                continue
            elif line.startswith("\\"):
                continue
            elif line == "" and rem_old > 0 and rem_new > 0:
                rem_old -= 1
                rem_new -= 1
                continue
            else:
                # Unexpected non-hunk line (e.g., truncated hunk); reset hunk state.
                rem_old = 0
                rem_new = 0

        hunk_m = _HUNK_HEADER_RE.match(line)
        if hunk_m:
            rem_old = int(hunk_m.group(2)) if hunk_m.group(2) is not None else 1
            rem_new = int(hunk_m.group(4)) if hunk_m.group(4) is not None else 1
            continue

        if line.startswith("--- "):
            raw_minus = line[4:].split("\t", 1)[0].strip()
            has_ab = raw_minus.startswith(("a/", '"a/'))
            next_is_plus = idx + 1 < len(lines) and lines[idx + 1].startswith("+++ ")
            if has_ab or next_is_plus:
                raw_plus_pair = (
                    lines[idx + 1][4:].split("\t", 1)[0].strip() if next_is_plus else None
                )
                add_path(raw_minus, strip_ab=_hdr_strip_ab(raw_minus, raw_plus_pair))
        elif line.startswith("+++ "):
            raw_plus = line[4:].split("\t", 1)[0].strip()
            has_ab = raw_plus.startswith(("b/", '"b/'))
            prev_is_minus = idx > 0 and lines[idx - 1].startswith("--- ")
            if has_ab or prev_is_minus:
                raw_minus_pair = (
                    lines[idx - 1][4:].split("\t", 1)[0].strip() if prev_is_minus else None
                )
                add_path(raw_plus, strip_ab=_hdr_strip_ab(raw_minus_pair, raw_plus))
        elif line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            add_path(line.split(" ", 2)[2], strip_ab=False)

    return found


def _find_locked_violations(
    patch_or_diff: Optional[str],
    locked_paths: List[str],
) -> List[str]:
    """Return touched diff paths escaping workspace ('..') or matching locked_paths."""
    if not patch_or_diff:
        return []
    norm_locked = [_normalize_rel_path(p) for p in locked_paths if _normalize_rel_path(p)]
    violations: List[str] = []
    for touched in extract_diff_paths(patch_or_diff):
        if touched == ".." or touched.startswith("../"):
            violations.append(touched)
            continue
        for locked in norm_locked:
            if locked == "." or touched == locked or touched.startswith(locked + "/"):
                violations.append(touched)
                break
    return violations


def normalize_config(raw_args: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate and normalize `/run-workflow` `Args` for Best-of-N."""
    if raw_args is None:
        cfg: Dict[str, Any] = {}
    elif isinstance(raw_args, Mapping):
        cfg = dict(raw_args)
    else:
        raise ValueError(f"args must be a mapping/dict, got {type(raw_args).__name__}.")

    raw_task = cfg.get("task")
    raw_eval = cfg.get("eval_command")
    if not isinstance(raw_task, str) or not raw_task.strip():
        raise ValueError(
            "args['task'] is required and must be a non-empty string (verbatim task specification)."
        )
    if not isinstance(raw_eval, str) or not raw_eval.strip():
        raise ValueError(
            "args['eval_command'] is required and must be a non-empty string (deterministic test/eval command)."
        )
    task = raw_task.strip()
    eval_command = raw_eval.strip()

    n = _parse_n(cfg.get("n"))

    raw_tier = cfg.get("model_tier")
    model_tier = "inherit" if raw_tier is None else str(raw_tier)
    if model_tier not in VALID_MODEL_TIERS:
        raise ValueError(
            f"args['model_tier'] must be one of {VALID_MODEL_TIERS}, got {model_tier!r}"
        )

    locked_paths = _parse_locked_paths(cfg.get("locked_paths"))
    higher_is_better = _parse_bool(
        cfg.get("higher_is_better"), "args['higher_is_better']", True
    )

    return {
        "task": task,
        "eval_command": eval_command,
        "n": n,
        "model_tier": model_tier,
        "locked_paths": locked_paths,
        "higher_is_better": higher_is_better,
    }


def build_candidate_prompt(attempt_id: int, cfg: Dict[str, Any]) -> str:
    """Build a self-contained candidate prompt with Pattern 6 verbatim task."""
    locked = (
        ", ".join(cfg["locked_paths"])
        if cfg["locked_paths"]
        else "(none specified; preserve existing tests unchanged)"
    )
    score_dir = "higher" if cfg["higher_is_better"] else "lower"
    max_ticks = max((len(m.group(0)) for m in re.finditer(r"`+", cfg["task"])), default=2)
    fence = "`" * max(4, max_ticks + 1)
    return (
        f"Attempt {attempt_id}/{cfg['n']} — Independent Best-of-N Candidate\n\n"
        f"User request (verbatim):\n{fence}text\n{cfg['task']}\n{fence}\n\n"
        f"Deterministic eval command:\n  {cfg['eval_command']}\n"
        f"Score direction: {score_dir} is better.\n"
        f"Locked paths (leave unmodified): {locked}\n\n"
        "Instructions:\n"
        "1. Work in your isolated workspace branch to produce a clean, independent solution.\n"
        "2. Run the deterministic eval command yourself and record the exact numeric score "
        "(use 1.0 for pass and 0.0 for fail if the check is binary).\n"
        "3. Capture both tracked edits and untracked new files by running `git status --short` "
        "and `git add -N . && git diff` (or list all modified/created file paths plus unified "
        "diffs if the workspace is not a git repository).\n"
        "4. Always call `finish` matching RESULT_SCHEMA—even if the attempt fails, return "
        "`passed: false`, `score: 0.0`, and diagnostic `metric_summary` so sibling attempts "
        "in `parallel()` are not cancelled."
    )


def _parse_finite_score(raw_score: Any) -> Optional[float]:
    if raw_score is None or isinstance(raw_score, bool):
        return None
    try:
        val = float(raw_score)
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _parse_attempt_id(raw_id: Any) -> Tuple[int, int]:
    if raw_id is None or isinstance(raw_id, bool):
        return (0, 0)
    if isinstance(raw_id, int):
        return (1, raw_id)
    if isinstance(raw_id, str):
        cleaned = raw_id.strip()
        if re.fullmatch(r"[+-]?[0-9]+", cleaned):
            return (1, int(cleaned))
    return (0, 0)


def _disqualification_reason(
    r: Any,
    norm_locked: List[str],
    expected_eval: str,
) -> Optional[str]:
    if not isinstance(r, Mapping):
        return f"invalid attempt result (expected mapping, got {type(r).__name__})"
    raw_diff = r.get("patch_or_diff")
    if not isinstance(raw_diff, str):
        return f"invalid patch_or_diff (expected str, got {type(raw_diff).__name__})"
    violations = _find_locked_violations(raw_diff, norm_locked)
    if violations:
        return f"touched locked_paths: {', '.join(violations)}"
    if expected_eval:
        ran_raw = r.get("eval_command_ran")
        ran = " ".join(ran_raw.split()) if isinstance(ran_raw, str) else ""
        if ran != expected_eval:
            return f"eval_command_ran mismatch ({ran!r} != {expected_eval!r})"
    return None


def select_winner(
    results: List[Any],
    higher_is_better: bool = True,
    locked_paths: Optional[Any] = None,
    expected_eval_command: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], List[Any]]:
    """Rank attempts deterministically: passed -> finite score -> non-empty smaller diff -> id."""
    if not results:
        return None, []

    higher = _parse_bool(higher_is_better, "higher_is_better", True)
    norm_locked = _parse_locked_paths(locked_paths)
    expected_eval = (
        " ".join(str(expected_eval_command).split())
        if expected_eval_command is not None
        else ""
    )

    def sort_key(idx: int, r: Any) -> Tuple[int, int, float, int, int, int, int, int]:
        if not isinstance(r, Mapping):
            return (-1, 0, float("-inf"), 0, 0, 0, 0, -idx)
        disqualified = _disqualification_reason(r, norm_locked, expected_eval) is not None
        passed_rank = 1 if (r.get("passed") is True and not disqualified) else 0
        score_val = _parse_finite_score(r.get("score"))
        if score_val is not None:
            has_valid_score = 1
            score_rank = score_val if higher else -score_val
        else:
            has_valid_score = 0
            score_rank = float("-inf")
        raw_diff = r.get("patch_or_diff")
        diff_text = raw_diff if isinstance(raw_diff, str) else ""
        has_diff = 1 if diff_text.strip() else 0
        diff_len = len(diff_text)
        has_valid_id, attempt_id_val = _parse_attempt_id(r.get("attempt_id"))
        return (
            passed_rank,
            has_valid_score,
            score_rank,
            has_diff,
            -diff_len,
            has_valid_id,
            -attempt_id_val,
            -idx,
        )

    ranked_pairs = sorted(
        enumerate(results),
        key=lambda pair: sort_key(pair[0], pair[1]),
        reverse=True,
    )
    ranked = [pair[1] for pair in ranked_pairs]
    top = ranked[0]
    top_disqualified = _disqualification_reason(top, norm_locked, expected_eval) is not None
    winner = (
        top
        if isinstance(top, Mapping) and top.get("passed") is True and not top_disqualified
        else None
    )
    return winner, ranked


async def run_best_of_n() -> Dict[str, Any]:
    """Run N parallel isolated attempts and select the winning candidate."""
    phase("Setup")  # type: ignore[name-defined]  # noqa: F821
    raw_args = globals().get("args")
    if raw_args is None:
        raise ValueError("Missing required `/run-workflow` global `args`.")
    cfg = normalize_config(raw_args)
    log(f"Best-of-{cfg['n']} | model_tier={cfg['model_tier']} | eval={cfg['eval_command']}")  # type: ignore[name-defined]  # noqa: F821
    if not globals().get("WORKSPACES"):
        log("WARNING: WORKSPACES is empty or unavailable; branch isolation may not be active.")  # type: ignore[name-defined]  # noqa: F821

    phase(f"Run {cfg['n']} Parallel Attempts")  # type: ignore[name-defined]  # noqa: F821
    attempt_ids = list(range(1, cfg["n"] + 1))
    results = await parallel(  # type: ignore[name-defined]  # noqa: F821
        attempt_ids,
        lambda i: agent(  # type: ignore[name-defined]  # noqa: F821
            prompt=build_candidate_prompt(i, cfg),
            schema=RESULT_SCHEMA,
            role=f"Attempt {i}/{cfg['n']}",
            workspace="branch",
            model=cfg["model_tier"],
        ),
    )

    phase("Score & Select Winner")  # type: ignore[name-defined]  # noqa: F821
    winner, ranked = select_winner(
        results,
        higher_is_better=cfg["higher_is_better"],
        locked_paths=cfg["locked_paths"],
        expected_eval_command=cfg["eval_command"],
    )
    expected_eval = " ".join(cfg["eval_command"].split())
    for r in ranked:
        reason = _disqualification_reason(r, cfg["locked_paths"], expected_eval)
        disq_note = f" DISQUALIFIED({reason})" if reason else ""
        if not isinstance(r, Mapping):
            log(f"Attempt <invalid>{disq_note}: entry={r!r}")  # type: ignore[name-defined]  # noqa: F821
            continue
        raw_diff = r.get("patch_or_diff")
        diff_chars = len(raw_diff) if isinstance(raw_diff, str) else 0
        log(  # type: ignore[name-defined]  # noqa: F821
            f"Attempt {r.get('attempt_id')}: passed={r.get('passed')}{disq_note} "
            f"score={r.get('score')} diff_chars={diff_chars} "
            f"| {r.get('metric_summary')}"
        )

    if winner is None:
        log("No attempt passed the deterministic eval gate. Inspect top diagnostic attempt.")  # type: ignore[name-defined]  # noqa: F821
    else:
        log(f"Winner: Attempt {winner.get('attempt_id')} (score={winner.get('score')})")  # type: ignore[name-defined]  # noqa: F821

    return {"winner": winner, "ranked": ranked}


await run_best_of_n()  # type: ignore[top-level-await]  # noqa: F704
