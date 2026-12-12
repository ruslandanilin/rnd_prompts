"""Shared helpers for the package and behavioral test suites."""

import os
from pathlib import Path
import types
from typing import Optional


def get_target_root() -> Path:
    """Return the package root from RND_PROMPTS_ROOT or the repository root."""
    env_root = os.environ.get("RND_PROMPTS_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent.parent


def load_validator(root: Optional[Path] = None) -> types.ModuleType:
    """Load scripts/validate_package.py in-memory without __pycache__ side effects."""
    pkg_root = (root or get_target_root()).resolve()
    script = pkg_root / "scripts" / "validate_package.py"
    if not script.is_file():
        raise AssertionError(f"Missing validator script: {script}")
    module = types.ModuleType("validate_package")
    module.__file__ = str(script)
    exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), module.__dict__)
    return module
