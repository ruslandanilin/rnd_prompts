"""Replay Git patches independently. Run inside a sandbox suitable for the submitted code."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unicodedata


def git(cwd, *args, data=None):
    proc = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args],
                          cwd=cwd, input=data, capture_output=True, timeout=60)
    if proc.returncode:
        raise ValueError(proc.stderr.decode(errors="replace")[-500:] or "git failed")
    return proc.stdout


def normalized(path):
    return unicodedata.normalize("NFC", path).casefold()


def check_locks(root, base, locks):
    # Ask Git for actual paths, including both sides of a rename. Never parse patch headers.
    touched = git(root, "diff", "--no-renames", "--name-only", "-z", base, "--")
    touched += git(root, "ls-files", "--others", "--exclude-standard", "-z")
    for raw in touched.split(b"\0"):
        path = normalized(os.fsdecode(raw))
        if any(path == lock or path.startswith(lock + "/") for lock in locks):
            raise ValueError("protected path changed: " + os.fsdecode(raw))


def measure(root, args, base, locks, patch=None):
    """Check out just the pinned commit, then run identical trusted argv for every attempt."""
    git(root, "init", "-q")
    git(root, "fetch", "-q", "--no-tags", "--depth=1", str(args.repo), base)
    git(root, "checkout", "-q", "--detach", base)
    for lock in args.lock:
        if not (root / lock).exists():
            raise ValueError("missing protected path in base: " + lock)
    canonical = b""
    if patch is not None:
        git(root, "apply", "--index", "--whitespace=nowarn", "-", data=patch)
        check_locks(root, base, locks)
        canonical = git(root, "diff", "--cached", "--binary", "--no-ext-diff", "--no-textconv",
                        "--src-prefix=a/", "--dst-prefix=b/", base)
        if not canonical:
            raise ValueError("no effective changes")

    proc = subprocess.run(args.command, cwd=root, capture_output=True, timeout=args.timeout,
                          stdin=subprocess.DEVNULL)
    check_locks(root, base, locks)
    row = {"exit": proc.returncode, "bytes": len(canonical),
           "diagnostic": (proc.stdout + proc.stderr)[-500:].decode(errors="replace")}
    if proc.returncode == 0:
        score = 1
        if args.metric:
            data = json.loads(proc.stdout)
            score = data.get("score") if isinstance(data, dict) else None
            if type(score) not in (int, float) or not math.isfinite(score):
                raise ValueError("expected a finite numeric score")
        row["score"] = score
    return row, canonical


def evaluate(args, patches):
    base = git(args.repo, "rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").decode().strip()
    locks = []
    for lock in args.lock:
        path = Path(lock)
        if path.is_absolute() or ".." in path.parts or not path.parts:
            raise ValueError("locks must be relative paths inside the project")
        locks.append(normalized(path.as_posix()))

    with tempfile.TemporaryDirectory() as temp:
        baseline, _ = measure(Path(temp), args, base, locks)
    if baseline["exit"] != (0 if args.metric else 1):
        raise ValueError("expected a passing benchmark or a failing test (exit 1): " + str(baseline))

    results = []
    eligible = []
    direction = -1 if args.metric == "lower" else 1
    for i, patch in enumerate(patches, 1):
        row = {"attempt": i}
        results.append(row)
        try:
            if isinstance(patch, str):
                patch = patch.encode()
            if not isinstance(patch, bytes) or not patch.strip():
                raise ValueError("empty or invalid patch")
            with tempfile.TemporaryDirectory() as temp:
                evidence, diff = measure(Path(temp), args, base, locks, patch)
            row.update(evidence)
            if row["exit"] != 0:
                row["reason"] = "check failed"
            elif args.metric and direction * row["score"] <= direction * baseline["score"]:
                row["reason"] = "no improvement"
            else:
                eligible.append((-direction * row["score"], len(diff), i, diff))
        except (OSError, ValueError, OverflowError, subprocess.TimeoutExpired) as error:
            row["reason"] = str(error)

    eligible.sort()
    winner = None
    if eligible:
        _, _, winner, diff = eligible[0]
        if args.output:
            with args.output.open("xb") as output:
                output.write(diff)
    return {"base": base, "command": args.command, "baseline": baseline, "attempts": results,
            "ranking": [item[2] for item in eligible], "winner": winner}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="trusted baseline commit in the current repository")
    parser.add_argument("--lock", action="append", required=True, help="protected file or directory, repeatable")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--bundle", type=Path, help='generation JSON with a "patches" array')
    source.add_argument("--patch", action="append", type=Path, help="Git patch file, repeat for each attempt")
    parser.add_argument("--output", type=Path, help="new file for the verified winning patch")
    parser.add_argument("--metric", choices=("higher", "lower"), help='expect JSON {"score": number}')
    parser.add_argument("--timeout", type=int, default=120, help="seconds per check")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- followed by trusted check argv")
    args = parser.parse_args()
    if args.command[:1] != ["--"] or len(args.command) < 2 or args.timeout <= 0:
        parser.error("supply a positive timeout and -- followed by the check command")
    args.command = args.command[1:]
    # Inherited Git directory or index overrides could redirect commands to the source checkout.
    for key in list(os.environ):
        if key.startswith("GIT_"):
            del os.environ[key]
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        args.repo = Path(git(".", "rev-parse", "--show-toplevel").decode().rstrip("\n"))
        if args.bundle:
            data = json.loads(args.bundle.read_bytes())
            patches = data.get("patches") if isinstance(data, dict) else None
        else:
            patches = [path.read_bytes() for path in args.patch]
        if not isinstance(patches, list) or not 2 <= len(patches) <= 5:
            raise ValueError("expected 2 to 5 patch submissions")
        result = evaluate(args, patches)
    except (OSError, ValueError, OverflowError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
    print(json.dumps(result, allow_nan=False))
    return 0 if result["winner"] else 1


if __name__ == "__main__":
    sys.exit(main())
