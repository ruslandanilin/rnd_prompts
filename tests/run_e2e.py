#!/usr/bin/env python3
"""CLI runner for the package checks and behavioral tests."""

import argparse
import os
import sys
import unittest
from pathlib import Path
from typing import Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # keep the workspace free of __pycache__ (checked by Tier 5)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

TIER_MODULES = {
    "1": ("tests.test_tier1_features",),
    "2": ("tests.test_tier2_boundaries",),
    "3": ("tests.test_tier3_integration",),
    "4": ("tests.test_tier4_rubric_cli",),
    "5": ("tests.test_tier5_adversarial",),
    "behavior": ("tests.test_evaluator", "tests.test_benchmark"),
}
TIERS = tuple(TIER_MODULES)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run package checks and behavioral tests for rnd-orchestration-kit.")
    parser.add_argument("--tier", choices=TIERS + ("all",), default="all", help="Tier to run (default: all).")
    parser.add_argument("--root", default=None, help="Override target package directory (sets RND_PROMPTS_ROOT).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose unittest output.")
    args = parser.parse_args(argv)

    if args.root:
        os.environ["RND_PROMPTS_ROOT"] = str(Path(args.root).resolve())

    tiers = TIERS if args.tier == "all" else (args.tier,)
    modules = [module for tier in tiers for module in TIER_MODULES[tier]]
    suite = unittest.TestLoader().loadTestsFromNames(modules)
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
