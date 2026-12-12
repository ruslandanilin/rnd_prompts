"""Generate independent patch submissions in Antigravity /run-workflow.

Pass task, eval_command, locked_paths and optionally n (2..5), model_tier
and higher_is_better in Args. Save the final JSON log as the input to
evaluate.py. Only the separately invoked evaluator can select a winner.
"""

from collections.abc import Mapping
import json
import re
from typing import Any, Dict

VALID_MODEL_TIERS = ("inherit", "flash_lite", "flash", "pro")
RESULT_SCHEMA = {
    "type": "object",
    "properties": {"patch_or_diff": {"type": "string"}, "notes": {"type": "string"}},
    "required": ["patch_or_diff"],
    "additionalProperties": False,
}


def normalize_config(raw_args: Any) -> Dict[str, Any]:
    """Accept the original CLI string forms as well as typed JSON arguments."""
    if not isinstance(raw_args, Mapping):
        raise ValueError("Expected an Args object.")
    cfg = {}
    for key in ("task", "eval_command"):
        text = raw_args.get(key)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{key} must be a non-empty string.")
        cfg[key] = text.strip()

    n = raw_args.get("n")
    if n is None:
        n = 3
    if isinstance(n, str) and re.fullmatch(r"[+]?[0-9]+", n.strip()):
        n = int(n)
    if type(n) is not int or not 2 <= n <= 5:
        raise ValueError("n must be an integer between 2 and 5.")
    cfg["n"] = n

    tier = raw_args.get("model_tier")
    cfg["model_tier"] = "inherit" if tier is None else tier
    if cfg["model_tier"] not in VALID_MODEL_TIERS:
        raise ValueError(f"model_tier must be one of {VALID_MODEL_TIERS}.")

    locks = raw_args.get("locked_paths")
    if isinstance(locks, str):
        locks = locks.split(",")
    if not isinstance(locks, (list, tuple, set)) or not all(isinstance(p, str) for p in locks):
        raise ValueError("locked_paths must contain protected file or directory names.")
    paths = sorted({p.strip() for p in locks if p.strip()})
    if not paths or any(p.startswith("/") or ".." in p.split("/") or not p.strip("./") for p in paths):
        raise ValueError("Specify repo-relative protected tests or evaluation scripts.")
    cfg["locked_paths"] = paths

    direction = raw_args.get("higher_is_better")
    value = "true" if direction is None else str(direction).strip().lower()
    if value not in ("true", "1", "yes", "false", "0", "no"):
        raise ValueError("higher_is_better must be boolean.")
    cfg["higher_is_better"] = value in ("true", "1", "yes")
    return cfg


def build_candidate_prompt(attempt_id: int, cfg: Dict[str, Any]) -> str:
    """Build a self-contained candidate prompt with scoped constraints."""
    locked = ", ".join(cfg["locked_paths"])
    score_dir = "higher" if cfg["higher_is_better"] else "lower"
    max_ticks = max((len(m.group(0)) for m in re.finditer(r"`+", cfg["task"])), default=2)
    fence = "`" * max(4, max_ticks + 1)
    return (
        f"Attempt {attempt_id}/{cfg['n']} — Independent Best-of-N Candidate\n\n"
        f"Scoped task (verbatim):\n{fence}text\n{cfg['task']}\n{fence}\n\n"
        f"Deterministic eval command:\n  {cfg['eval_command']}\n"
        f"Score direction: {score_dir} is better.\n"
        f"Locked paths (leave unmodified): {locked}\n\n"
        "In your isolated branch implement the smallest change meeting the task. "
        "Leave checks, fixtures and scoring infrastructure intact. Run the check locally. "
        "Do not commit. Stage only your intended files including additions, then capture "
        "git diff --cached --binary --no-ext-diff --no-textconv HEAD from the repo root. "
        "Call finish with that exact patch in patch_or_diff. On failure still call finish "
        "with an empty patch and diagnostic notes. A separate evaluator reruns all checks."
    )


async def run_best_of_n() -> Dict[str, Any]:
    phase("Setup")
    cfg = normalize_config(globals().get("args"))
    phase("Generate isolated submissions")
    results = await parallel(
        list(range(1, cfg["n"] + 1)),
        lambda i: agent(
            prompt=build_candidate_prompt(i, cfg),
            schema=RESULT_SCHEMA,
            role=f"Attempt {i}/{cfg['n']}",
            workspace="branch",
            model=cfg["model_tier"],
        ),
    )
    if len(results) != cfg["n"]:
        raise ValueError("Incomplete attempt set")
    patches = []
    for result in results:
        patch = result.get("patch_or_diff") if isinstance(result, Mapping) else None
        patches.append(patch if isinstance(patch, str) else "")
    phase("Pending independent evaluation with evaluate.py")
    bundle = {"patches": patches}
    log(json.dumps(bundle))
    return bundle


await run_best_of_n()
