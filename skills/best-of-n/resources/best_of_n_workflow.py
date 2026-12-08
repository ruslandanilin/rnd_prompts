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


_GIT_ESCAPES: Dict[bytes, bytes] = {
    b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v",
    b"f": b"\f", b"r": b"\r", b'"': b'"', b"\\": b"\\",
}
_QUOTED = r'"(?:[^"\\]|\\.)*"'


def _normalize_rel_path(raw_path: str) -> str:
    """Normalize a diff/locked path for prefix and exact comparison."""
    cleaned = raw_path.strip().replace("\\", "/").lstrip("/")
    return posixpath.normpath(cleaned).lstrip("/") if cleaned else ""


def _unquote_git_path(token: str) -> str:
    """Decode git C-style quoted paths (escapes and multi-byte UTF-8 octals)."""
    s = token.strip()
    if len(s) < 2 or s[0] != '"' or s[-1] != '"':
        return s

    def repl(m: "re.Match[bytes]") -> bytes:
        g = m.group(1)
        return bytes([int(g, 8) & 0xFF]) if g[:1] in b"01234567" else _GIT_ESCAPES.get(g, m.group(0))

    raw = re.sub(rb"\\([0-7]{1,3}|.)", repl, s[1:-1].encode("utf-8"), flags=re.S)
    return raw.decode("utf-8", errors="replace")


def _split_diff_git(rest: str) -> Tuple[Optional[str], Optional[str]]:
    """Split a `diff --git` payload into (old, new) tokens; (None, None) if ambiguous."""
    rest = rest.rstrip()
    m = re.match(f"({_QUOTED}) (.+)$", rest) or re.match(f"(.+?) ({_QUOTED})$", rest)
    if m:
        return m.group(1), m.group(2)
    mid = len(rest) // 2
    if len(rest) % 2 and rest[mid] == " ":  # symmetric `a/<p> b/<p>` or `<p> <p>`
        left, right = rest[:mid], rest[mid + 1 :]
        if left == right or (left.startswith("a/") and right.startswith("b/") and left[2:] == right[2:]):
            return left, right
    if rest.count(" ") == 1:
        left, right = rest.split(" ")
        return left, right
    if rest.startswith("a/"):  # paths with spaces: pick the unique best ` b/` split
        def score(pos: int) -> Tuple[bool, bool, bool]:
            lp, rp = rest[2:pos], rest[pos + 3 :]
            return (
                posixpath.dirname(lp) == posixpath.dirname(rp),
                bool(posixpath.splitext(lp)[1]) and posixpath.splitext(lp)[1] == posixpath.splitext(rp)[1],
                posixpath.basename(lp) == posixpath.basename(rp),
            )

        cands = sorted(((score(m.start()), m.start()) for m in re.finditer(" b/", rest)), reverse=True)
        if cands and (len(cands) == 1 or cands[0][0] > cands[1][0]):
            return rest[: cands[0][1]], rest[cands[0][1] + 1 :]
    return None, None


def extract_diff_paths(patch_or_diff: Optional[str]) -> List[str]:
    """Extract normalized paths from `diff --git`, rename/copy, and `---`/`+++` headers.

    Deliberately over-inclusive (hunk content that looks like a header adds a path):
    extra paths can only disqualify a candidate, never hide a touched path.
    """
    if not patch_or_diff or not isinstance(patch_or_diff, str):
        return []
    lines = patch_or_diff.splitlines()
    found: List[str] = []
    strip: Optional[bool] = None  # a/ b/ prefix handling of the current `diff --git` section

    def add(raw: Optional[str], do_strip: bool) -> None:
        p = _unquote_git_path(raw) if raw else ""
        if do_strip and p[:2] in ("a/", "b/"):
            p = p[2:]
        norm = "" if p == "/dev/null" else _normalize_rel_path(p)
        if norm and norm not in found:
            found.append(norm)

    for idx, line in enumerate(lines):
        if line.startswith("diff --git "):
            old, new = _split_diff_git(line[len("diff --git ") :])
            ou, nu = _unquote_git_path(old or ""), _unquote_git_path(new or "")
            strip = ou.startswith("a/") and nu.startswith("b/") if old and new else None
            add(old, bool(strip))
            add(new, bool(strip))
        elif line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            add(line.split(" ", 2)[2], False)
        elif line.startswith("--- ") and idx + 1 < len(lines) and lines[idx + 1].startswith("+++ "):
            old, new = (ln[4:].split("\t", 1)[0].strip() for ln in (line, lines[idx + 1]))
            ou, nu = _unquote_git_path(old), _unquote_git_path(new)
            hdr_strip = strip
            if hdr_strip is None:
                hdr_strip = ou.startswith(("a/", "/dev/null")) and nu.startswith(("b/", "/dev/null"))
            add(old, hdr_strip)
            add(new, hdr_strip)
    return found


def _find_locked_violations(
    patch_or_diff: Optional[str],
    locked_paths: List[str],
) -> List[str]:
    """Return touched diff paths escaping workspace ('..') or matching locked_paths.

    Matching is case-insensitive (`casefold`) so case-folding filesystems such as
    default macOS APFS cannot be used to bypass a lock.
    """
    if not patch_or_diff:
        return []
    locks = [n.casefold() for n in map(_normalize_rel_path, locked_paths) if n]
    violations: List[str] = []
    for touched in extract_diff_paths(patch_or_diff):
        folded = touched.casefold()
        if touched == ".." or touched.startswith("../") or any(
            lock == "." or folded == lock or folded.startswith(lock + "/") for lock in locks
        ):
            violations.append(touched)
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
    r: Mapping,
    norm_locked: List[str],
    expected_eval: str,
) -> Optional[str]:
    """Return why a mapping result is disqualified, or None. Callers guard non-mappings."""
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


def _rank_attempts(
    results: List[Any],
    higher_is_better: bool = True,
    locked_paths: Optional[Any] = None,
    expected_eval_command: Optional[str] = None,
) -> List[Tuple[Any, Optional[str]]]:
    """Rank attempts best-first as `(result, disqualification_reason)` pairs.

    Each result is validated exactly once: one `Mapping` guard, one disqualification
    pass. Order: passed -> finite score -> non-empty smaller diff -> id.
    """
    higher = _parse_bool(higher_is_better, "higher_is_better", True)
    norm_locked = _parse_locked_paths(locked_paths)
    expected_eval = (
        " ".join(str(expected_eval_command).split()) if expected_eval_command is not None else ""
    )

    def entry(idx: int, r: Any) -> Tuple[tuple, Any, Optional[str]]:
        if not isinstance(r, Mapping):
            reason = f"invalid attempt result (expected mapping, got {type(r).__name__})"
            return (-1, 0, float("-inf"), 0, 0, 0, 0, -idx), r, reason
        reason = _disqualification_reason(r, norm_locked, expected_eval)
        score_val = _parse_finite_score(r.get("score"))
        raw_diff = r.get("patch_or_diff")
        diff_text = raw_diff if isinstance(raw_diff, str) else ""
        has_valid_id, attempt_id_val = _parse_attempt_id(r.get("attempt_id"))
        key = (
            1 if (r.get("passed") is True and reason is None) else 0,
            0 if score_val is None else 1,
            float("-inf") if score_val is None else (score_val if higher else -score_val),
            1 if diff_text.strip() else 0,
            -len(diff_text),
            has_valid_id,
            -attempt_id_val,
            -idx,
        )
        return key, r, reason

    entries = sorted((entry(i, r) for i, r in enumerate(results)), key=lambda e: e[0], reverse=True)
    return [(r, reason) for _, r, reason in entries]


def select_winner(
    results: List[Any],
    higher_is_better: bool = True,
    locked_paths: Optional[Any] = None,
    expected_eval_command: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], List[Any]]:
    """Rank attempts deterministically: passed -> finite score -> non-empty smaller diff -> id."""
    if not results:
        return None, []
    ranked = _rank_attempts(results, higher_is_better, locked_paths, expected_eval_command)
    top, top_reason = ranked[0]
    winner = top if top_reason is None and top.get("passed") is True else None
    return winner, [r for r, _ in ranked]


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
    ranked_pairs = _rank_attempts(
        results,
        higher_is_better=cfg["higher_is_better"],
        locked_paths=cfg["locked_paths"],
        expected_eval_command=cfg["eval_command"],
    )
    ranked = [r for r, _ in ranked_pairs]
    winner = None
    for pos, (r, reason) in enumerate(ranked_pairs):
        disq_note = f" DISQUALIFIED({reason})" if reason else ""
        if not isinstance(r, Mapping):
            log(f"Attempt <invalid>{disq_note}: entry={r!r}")  # type: ignore[name-defined]  # noqa: F821
            continue
        if pos == 0 and reason is None and r.get("passed") is True:
            winner = r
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
