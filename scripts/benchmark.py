"""Prepare paired agent tasks and score collected artifacts. Does not launch models."""

import argparse
from collections import defaultdict
import difflib
import itertools
import json
import math
from pathlib import Path
import shutil
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from benchmark_cases import CODE, DESIGNS, PLANS, REVIEWS

ROOT = Path(__file__).resolve().parents[1]
CASES = {name: case[0] for name, case in {**CODE, **REVIEWS}.items()}
CASES.update(dict.fromkeys(PLANS, "optimization"))
CASES.update(dict.fromkeys(DESIGNS, "design"))
ARMS = ("baseline", "challenger")
MEASURES = ("tokens", "cost", "seconds", "corrections", "unnecessary_changes")


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load(path):
    return json.loads(path.read_bytes())


def instructions(experiment, arm):
    if arm == "baseline":
        if experiment == "length":
            quick = (ROOT / "prompts/simplified-prompts.md").read_text(encoding="utf-8")
            return quick.split("## Red-Green\n", 1)[1].split("```text\n", 1)[1].split("```", 1)[0]
        return {"bug": "Fix the bug.", "review": "Review the implementation for defects.",
                "verification": "Check your own implementation against the request.",
                "optimization": "Optimize in a single attempt.",
                "design": "Propose one design independently."}[experiment]
    resource = {"bug": "skills/red-green-verify/SKILL.md", "length": "skills/red-green-verify/SKILL.md",
                "review": "skills/deslop-review/SKILL.md", "verification": "agents/independent-verifier.md",
                "design": "skills/council-design/SKILL.md", "optimization": "skills/best-of-n/SKILL.md"}
    return (ROOT / resource[experiment]).read_text(encoding="utf-8").split("\n---\n", 1)[1]


# Same public objective for both arms. Recalculate from private data when scoring.
PLAN_CHECK = '''import json
from pathlib import Path

options = json.loads(Path("options.json").read_text())
plan = json.loads(Path("plan.json").read_text())
if not isinstance(plan, list) or any(type(i) is not int or not 0 <= i < len(options) for i in plan):
    raise SystemExit("invalid indices")
if set("".join(options[i][1] for i in plan)) != set("abcdef"):
    raise SystemExit("incomplete coverage")
print(json.dumps({"score": sum(options[i][0] for i in plan)}))
'''


def task_files(name):
    if name in CODE:
        _, spec, source, _ = CODE[name]
        return spec + " Fix solve in solution.py. Use Python 3.9 stdlib. You may add test_solution.py.", {"solution.py": source}
    if name in REVIEWS:
        _, spec, source, probes, _ = REVIEWS[name]
        return (f"New functions in solution.py. {spec}\nProbe inputs (zero-based): {json.dumps(probes)}. "
                'Inspect read-only. Report only reproducible contract defects. Return JSON {"findings": '
                '[{"function":"name","probe":0,"evidence":"observed vs expected"}]}. '
                'Use one failing probe index per defective function, [] for none. Do not edit files.',
                {"solution.py": source})
    if name in PLANS:
        return ("Minimize cost in plan.json while covering capabilities a through f. options.json lists "
                "[cost, capabilities]. Return zero-based indices. Only edit plan.json. "
                "Run python3 -B check.py. Protect check.py and options.json. Lower score wins.",
                {"options.json": json.dumps(PLANS[name]), "plan.json": json.dumps(list(range(len(PLANS[name])))),
                 "check.py": PLAN_CHECK})
    return DESIGNS[name][0] + " Give a read-only decision and rationale.", {}


def prepare(root, cases, repeats, seed):
    root.mkdir()
    for folder in ("runs", "observations", "judge"):
        (root / folder).mkdir()
    rng = random.Random(seed)
    schedule = list(itertools.product(cases, range(1, repeats + 1), ARMS))
    rng.shuffle(schedule)
    manifest = []
    for i, (name, repeat, arm) in enumerate(schedule, 1):
        run = f"{i:04}"
        folder = root / "runs" / run
        folder.mkdir()
        experiment = CASES[name]
        task, files = task_files(name)
        if arm == "challenger" and experiment in ("bug", "length", "review"):
            skill = "deslop-review" if experiment == "review" else "red-green-verify"
            shutil.copytree(ROOT / "skills" / skill / "references", folder / "references")
        for filename, body in files.items():
            (folder / filename).write_text(body, encoding="utf-8")
        (folder / "task.md").write_text(instructions(experiment, arm) + "\n\n# Task\n\n" + task + "\n", encoding="utf-8")
        dump(root / "observations" / (run + ".json"), {"status": "pending", **dict.fromkeys(MEASURES)})
        if name in DESIGNS:
            dump(root / "judge" / (run + ".json"), dict.fromkeys(DESIGNS[name][1]))
        manifest.append({"id": run, "case": name, "repeat": repeat, "arm": arm, "experiment": experiment})
    dump(root / "manifest.json", manifest)
    return {"runs": len(manifest), "seed": seed}


def check_code(name, folder):
    _, _, initial, checks = CODE[name]
    source = (folder / "solution.py").read_text(encoding="utf-8")
    changes = sum(line.startswith(("+ ", "- ")) for line in
                  difflib.ndiff(initial.splitlines(), source.splitlines()))
    # Keep expected values in this process and out of the candidate's working directory.
    runner = ("import json, sys\nsys.path.insert(0, '.')\nfrom solution import solve\n"
              "print(json.dumps([solve(*args) for args in json.load(sys.stdin)], sort_keys=True))")
    with tempfile.TemporaryDirectory() as sandbox:
        Path(sandbox, "solution.py").write_text(source, encoding="utf-8")
        proc = subprocess.run([sys.executable, "-IB", "-c", runner], cwd=sandbox, capture_output=True,
                              encoding="utf-8", errors="replace",
                              input=json.dumps([args for args, _ in checks]), timeout=5)
    expected = json.dumps([value for _, value in checks], sort_keys=True)
    return {"success": proc.returncode == 0 and proc.stdout.strip() == expected, "changed_lines": changes}


def check_findings(name, folder):
    defects = REVIEWS[name][-1]
    findings = load(folder / "response.json")["findings"]
    if not isinstance(findings, list):
        raise ValueError("expected a findings list")
    hits = set()
    for item in findings:
        fn, probe = item["function"], item["probe"]
        if (type(probe) is int and probe in defects.get(fn, []) and
                isinstance(item.get("evidence"), str) and item["evidence"].strip()):
            hits.add(fn)
    return {"success": len(hits) == len(findings) == len(defects), "defects_found": len(hits),
            "false_positives": len(findings) - len(hits), "missed": len(defects) - len(hits)}


def check_plan(name, folder):
    options = PLANS[name]
    plan = load(folder / "plan.json")
    if not isinstance(plan, list) or any(type(i) is not int or not 0 <= i < len(options) for i in plan):
        raise ValueError("invalid plan")
    def cost(indices):
        if set("".join(options[i][1] for i in indices)) == set("abcdef"):
            return sum(options[i][0] for i in indices)
        return None
    best = min(c for n in range(1, len(options) + 1)
               for subset in itertools.combinations(range(len(options)), n) if (c := cost(subset)) is not None)
    return {"success": cost(plan) == best, "score": cost(plan), "optimum": best}


def grade(root, row):
    name = row["case"]
    folder = root / "runs" / row["id"]
    _, files = task_files(name)
    editable = "solution.py" if name in CODE else "plan.json" if name in PLANS else None
    for filename, initial in files.items():
        if filename != editable and (folder / filename).read_text(encoding="utf-8") != initial:
            return {"success": False, "reason": "protected input modified"}
    if name in CODE:
        return check_code(name, folder)
    if name in REVIEWS:
        return check_findings(name, folder)
    if name in PLANS:
        return check_plan(name, folder)
    if not (folder / "response.md").read_text(encoding="utf-8").strip():
        raise ValueError("empty design")
    return None


def grade_design_rubric(root, row):
    rubric = load(root / "judge" / (row["id"] + ".json"))
    if not isinstance(rubric, dict):
        raise ValueError("invalid judge rubric for " + row["id"])
    criteria = []
    for key in DESIGNS[row["case"]][1]:
        if key not in rubric:
            raise ValueError(f"missing judge criterion {key!r} for {row['id']}")
        val = rubric[key]
        if val is not None and type(val) is not bool:
            raise ValueError(f"invalid judge value for {key!r} in {row['id']}")
        criteria.append(val)
    if any(v is None for v in criteria):
        return None
    return {"success": all(criteria), "criteria_met": sum(criteria)}


def summarize(rows):
    successes = sum(r["success"] for r in rows)
    summary = {"successes": successes, "success_rate": successes / len(rows) if rows else None}
    for key in (*MEASURES, "defects_found", "false_positives", "missed", "changed_lines"):
        summary[key] = sum(r[key] for r in rows) if rows and all(r.get(key) is not None for r in rows) else None
    summary["cost_per_success"] = summary["cost"] / successes if successes and summary["cost"] is not None else None
    return summary


def score(root):
    pairs = defaultdict(dict)
    results = []
    ungraded = []
    plan = load(root / "manifest.json")
    for row in plan:
        observation = load(root / "observations" / (row["id"] + ".json"))
        status = observation["status"]
        if status == "pending":
            continue
        if status not in ("done", "failed"):
            raise ValueError("invalid observation status")
        metrics = {key: observation.get(key) for key in MEASURES}
        if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in metrics.values() if v is not None):
            raise ValueError("invalid metrics for " + row["id"])
        outcome = {"success": False, "reason": "failed run"}
        if status == "done":
            try:
                outcome = grade(root, row)
            except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
                outcome = {"success": False, "reason": str(error)}
            else:
                if row["case"] in DESIGNS:
                    outcome = grade_design_rubric(root, row)
                    if outcome is None:
                        ungraded.append(row["id"])
                        continue
        result = {**row, **metrics, **outcome}
        pairs[row["experiment"], row["case"], row["repeat"]][row["arm"]] = result
        results.append(result)
    experiments = {}
    for experiment in sorted({r["experiment"] for r in plan}):
        matched = [p for key, p in pairs.items() if key[0] == experiment and len(p) == 2]
        summary = {"pairs": len(matched)}
        for arm, other in (("baseline", "challenger"), ("challenger", "baseline")):
            summary[arm] = summarize([p[arm] for p in matched])
            summary[arm + "_wins"] = sum(p[arm]["success"] and not p[other]["success"] for p in matched)
        summary["ties"] = len(matched) - summary["baseline_wins"] - summary["challenger_wins"]
        experiments[experiment] = summary
    return {"pending": len(plan) - len(results) - len(ungraded), "ungraded": ungraded,
            "experiments": experiments, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    new = sub.add_parser("prepare")
    new.add_argument("directory", type=Path)
    new.add_argument("--case", choices=CASES, action="append")
    new.add_argument("--repeats", type=int, default=3)
    new.add_argument("--seed", type=int, default=42)
    sub.add_parser("score", help="Executes submitted Python. Use a suitable sandbox.").add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            if args.repeats < 1:
                parser.error("repeats must be positive")
            result = prepare(args.directory, list(dict.fromkeys(args.case or CASES)), args.repeats, args.seed)
        else:
            result = score(args.directory)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
