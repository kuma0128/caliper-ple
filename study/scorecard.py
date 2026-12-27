"""Recreate the article's comparisons with Python 3.10+ and the accompanying CSV."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from itertools import combinations
from math import isfinite
from pathlib import Path
from statistics import fmean, median

TEXT = {"arm", "task", "grade", "actions", "chars", "repairs"}
GRADES = {"reward", "replay", "replay2", "replay3"}
REAL = GRADES | {"seconds"}
TASKS = [f"T{i:02d}" for i in range(1, 30)]
TABLE = defaultdict(dict)


def read():
    with Path(__file__).with_name("trials.csv").open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            arm, task = row["arm"], row["task"]
            assert task in TASKS and task not in TABLE[arm]
            for name, v in row.items():
                if name in TEXT:
                    continue
                if not v:
                    assert name in {"files", "nonempty", "replay", "replay2", "replay3"}
                    row[name] = None
                else:
                    value = (float if name in REAL else int)(v)
                    assert isfinite(value) and value >= 0
                    if name in GRADES:
                        assert value <= 1
                    if name in {"replay2", "replay3"}:
                        assert arm == "G0" and task in {"T08", "T19"}
                    row[name] = value
            assert row["reward"] <= 1 and row["cached"] <= row["prompt"]
            signals = row["actions"].split()
            builds = [a for a in signals if len(a) == 3]
            assert all(a[0] in "PS" and a[1] in "+-" and a[2] in "YN" for a in builds)
            assert len(builds) == row["passes"]
            lengths = list(map(int, row["chars"].split()))
            assert len(lengths) == len(builds)
            assert all(v >= 0 for v in lengths)
            edits = row["repairs"].split()
            assert set(edits) <= {"rejected", "yes", "no"}
            assert edits.count("yes") <= row["successful_exits"]
            assert sum(a[0] == "P" for a in builds) == row["parse_count"]
            assert sum(a[1] == "+" for a in builds) == row["successful_exits"]
            assert sum(a[2] == "Y" for a in builds) == row["saw_output"]
            assert signals.count("I") == row["project_index"]
            assert signals.count("C") == row["context_trims"]
            assert sum(a in ("B", "R", "W", "M", "F", "T") for a in signals) == row["tools"]
            if row["files"] is not None:
                assert row["nonempty"] in {0, 1} and row["nonempty"] <= row["files"]
            TABLE[arm][task] = row

    for arm in ["G0", "Q0", "Q1"]:
        assert sorted(TABLE[arm]) == TASKS
        assert all(row["nonempty"] is not None for row in TABLE[arm].values())
    for t in TASKS:
        assert len({runs[t]["grade"] for runs in TABLE.values() if t in runs}) == 1


def mean(arm, tasks, key="reward"):
    return fmean(TABLE[arm][t][key] for t in tasks)


def common(*arms):
    return [t for t in TASKS if all(t in TABLE[a] for a in arms)]


def overview(arm, tasks):
    rows = [TABLE[arm][t] for t in tasks]
    r = [v["reward"] for v in rows]
    n = len(rows)
    count = sum(x > 0 for x in r)
    print(f"{arm:8s} {n:>2} {count:>2} {fmean(r):.6f} {median(r):.5f}",
          f"{mean(arm, tasks, 'generated'):7.1f} {mean(arm, tasks, 'prompt'):8.1f}",
          f"{mean(arm, tasks, 'requests'):5.1f} {mean(arm, tasks, 'seconds'):6.1f}")
    for label, modes in [("file", {"checks", "checks-judge"}), ("memo", {"rubric"})]:
        part = [v for v in rows if v["grade"] in modes]
        if not part:
            continue
        def seen(col):
            if any(v[col] is None for v in part):
                return "-"
            return str(sum(v[col] > 0 for v in part))
        print(f"    {label:5s} n={len(part):2d}    mean={fmean(v['reward'] for v in part):.6f}",
              "  ".join(k + "=" + seen(k) for k in (
                  "successful_exits", "saw_output", "nonempty", "reward", "review_events")))


def contrast(left, right, tasks, left_col="reward", right_col="reward"):
    """Paired differences. Report every deletion, never replace the full-set mean."""
    diff = {k: TABLE[right][k][right_col] - TABLE[left][k][left_col] for k in tasks}
    tally = Counter((v > 0) - (v < 0) for v in diff.values())
    delta = fmean(diff.values())
    print(f"\n{left}.{left_col} -> {right}.{right_col}   {len(diff)} pairs",
          f"delta={delta:+.6f}   W/T/L {tally[1]}/{tally[0]}/{tally[-1]}")
    for n in [1, 2]:
        drops = [(fmean(v for k, v in diff.items() if k not in exc), exc)
                 for exc in combinations(tasks, n)]
        lo, hi = min(drops), max(drops)
        flips = sum(d * delta < 0 for d, exc in drops)
        print(f"    Omit {n}   min={lo[0]:+.6f} {','.join(lo[1])}",
              f"max={hi[0]:+.6f} {','.join(hi[1])}   sign reversals {flips}/{len(drops)}")


def budgets():
    tasks = common("G-short", "Q-short")
    assert len(tasks) == 14
    print("\nBudget comparison on the same tasks", *tasks)
    for condition in ("checks", "rubric", "all"):
        part = [k for k in tasks if condition == "all" or TABLE["G0"][k]["grade"] == condition]
        for a in ("G-short", "G0", "Q-short", "Q0"):
            if not all(k in TABLE[a] for k in part):
                continue
            print(f"{condition:7} {a:8} n={len(part):2}  score={mean(a, part):.6f}",
                  f"generated={mean(a, part, 'generated'):6.0f}  prompt={mean(a, part, 'prompt'):6.0f}",
                  f"calls={mean(a, part, 'requests'):5.1f}  seconds={mean(a, part, 'seconds'):5.1f}")
            if condition == "checks":
                rows = [TABLE[a][k] for k in part]
                print("    build requests", sum(r["passes"] for r in rows),
                      "tasks with a clean exit", sum(r["successful_exits"] > 0 for r in rows),
                      "known nonempty", sum((r["nonempty"] or 0) > 0 for r in rows),
                      "missing metadata", sum(r["nonempty"] is None for r in rows),
                      "positive rewards", sum(r["reward"] > 0 for r in rows))
    memos = [k for k in tasks if TABLE["G0"][k]["grade"] == "rubric"]
    assert len(memos) == 3
    if all(TABLE[a][k]["replay"] is not None
           for a in ("G-short", "Q-short", "G0") for k in memos):
        print("\nRegrade rubric cases with the same local Qwen judge")
        for a in ("G-short", "G0", "Q-short", "Q0"):
            def unified(k):
                row = TABLE[a][k]
                return row["reward"] if a == "Q0" or k not in memos else row["replay"]
            print(f"{a:8s} rubric={fmean(map(unified, memos)):.6f} over 14={fmean(map(unified, tasks)):.6f}")
    small = common("G-bare", "Q-bare", "G-short", "Q-short")
    assert len(small) == 4
    print("\nIndex switch at the short budget", *small)
    for a in ("G-bare", "G-short", "Q-bare", "Q-short"):
        overview(a, small)


def alternative_grades():
    """Evaluate the planned checks on fixed answers, retaining every original."""
    if not all(k in TABLE for k in ["G0", "Q0", "Q1"]):
        return
    a = "T08"
    if any(TABLE[n][a]["replay"] is None for n in ("G0", "Q0", "Q1")):
        return
    print("\nSpillway task sensitivity on fixed exports")
    for n in ("G0", "Q0", "Q1"):
        row = TABLE[n][a]
        adjusted = (sum(TABLE[n][k]["reward"] for k in TASKS if k != a)
                    + row["replay"]) / len(TASKS)
        print(f"{n}  original={row['reward']:.6f}  repeat={row['replay']:.6f}  "
              f"mean changing that grade only={adjusted:.6f}")

    others = [t for t in TASKS if t != a]
    for left, right in [("G0", "Q0"), ("Q0", "Q1")]:
        diff = mean(right, others) - mean(left, others)
        repeat = TABLE[right][a]["replay"] - TABLE[left][a]["replay"]
        change = (diff*len(others)+repeat) / len(TASKS)
        print(f"{left} to {right}, delta with T08 repeated={change:+.6f}, "
              f"without T08={diff:+.6f}")
    if all(TABLE["G0"][t]["replay"] is not None for t in TASKS):
        gap = mean("Q0", others) - mean("G0", others, "replay")
        full = mean("Q0", TASKS) - mean("G0", TASKS, "replay")
        combined = (gap * len(others) + TABLE["Q0"][a]["replay"]
                    - TABLE["G0"][a]["replay"]) / len(TASKS)
        print(f"Common judge Q0 minus G0 mean delta={full:+.6f}, "
              f"without T08={gap:+.6f}, with Q0 regraded on T08={combined:+.6f}")


def selected_repeats():
    """Sensitivity to a single regrade of each selected answer, others fixed."""
    reference = TABLE["G0"]
    if any(row["replay"] is None for row in reference.values()):
        return
    if any(reference[t].get("replay3") is None for t in ("T08", "T19")):
        return
    print("\nSelected G0 repeats, same exported answers and Qwen judge")
    target = mean("Q0", TASKS)
    for task in ("T08", "T19"):
        trio = [reference[task][k] for k in ("replay", "replay2", "replay3")]
        others = sum(reference[t]["replay"] for t in TASKS if t != task)
        gaps = [target - (others + grade) / len(TASKS) for grade in trio]
        print(task, "grades", *(f"{v:.6f}" for v in trio),
              "Q0 minus replayed G0", *(f"{v:+.6f}" for v in gaps))
        if task == "T19":
            a = TABLE["Q0"]["T08"]
            if a["replay"] is not None:
                change = (a["replay"] - a["reward"]) / len(TASKS)
                print("T19 grades above with Q0 regraded on T08",
                      *(f"{v + change:+.6f}" for v in gaps))


def main():
    read()
    arms = [k for k in ("G0", "Q0", "Q1", "G2") if k in TABLE]
    print("arm       n  +     mean  median    output    input calls  sec")
    for arm in arms:
        overview(arm, sorted(TABLE[arm]))
    for a, b in [("G0", "Q1"), ("G0", "Q0"), ("Q0", "Q1"), ("G0", "G2")]:
        if b in TABLE and len(common(a, b)) == 29:
            contrast(a, b, TASKS)
    for a in ("G0", "G2"):
        if a not in TABLE:
            continue
        replayed = [t for t, row in TABLE[a].items() if row["replay"] is not None]
        if len(replayed) > 2:
            print(f"\n{a} replay  n={len(replayed)}  mean={mean(a, replayed, 'replay'):.6f}")
            contrast(a, a, replayed, "reward", "replay")
            if len(replayed) == 29 and len(TABLE["Q0"]) == 29:
                contrast(a, "Q0", TASKS, "replay")
    budgets()
    alternative_grades()
    selected_repeats()
    print("\nProduction calls on all tasks")
    for a in arms:
        rows = list(TABLE[a].values())
        if len(rows) != 29:
            continue
        q = [r for r in rows if r["grade"] != "rubric"]
        print(a, *(sum(r[k] for r in rows) for k in (
            "passes", "parse_count", "successful_exits", "review_events"
        )), "byte signals without export", sum(bool(r["saw_output"]) and not r["nonempty"] for r in q))
        for label, group in [("file", q), ("rubric", [r for r in rows if r["grade"] == "rubric"])]:
            edits = Counter(e for r in group for e in r["repairs"].split())
            if edits:
                print("    repairs", label, dict(edits),
                      "successful tasks", [r["task"] for r in group if "yes" in r["repairs"]])
    print("\nSame privacy exclusions applied to all full runs")
    for a in arms:
        if len(TABLE[a]) != 29:
            continue
        outside = {"T01", "T22", "T23", "T28"}
        rest = [t for t in TASKS if t not in outside]
        s = sum(TABLE[a][t]["reward"] for t in rest)
        print(f"{a}   retained-task mean {s / 25:.6f}   zeros for four omissions {s / 29:.6f}")


if __name__ == "__main__":
    main()
