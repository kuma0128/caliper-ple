"""An offline check of a two-resource relaxation. Never called by the agent.

No content in the answer archive is executed. The optional --issued argument
points to the user's own unpacked development task environment. It cross-checks
the workload and numerical limits without copying any project files.
"""
from collections import defaultdict
from fractions import Fraction as F
from graphlib import TopologicalSorter
from itertools import product
from math import ceil
from pathlib import Path
import argparse
import csv
import json
import runpy

HERE = Path(__file__).resolve().parent
CRANE, CREWS = 10, 8


def table(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        data = csv.DictReader(f)
        assert len(data.fieldnames) == len(set(data.fieldnames))
        rows = list(data)
        assert all(None not in row and None not in row.values() for row in rows)
        return rows


def issued(directory, activities, links):
    def get(pattern):
        path, = directory.rglob(pattern)
        assert not path.is_symlink() and path.resolve().is_relative_to(directory)
        return table(path)

    register = get("activity_list.csv")
    index = {r["activity_id"]: r for r in register}
    assert len(index) == len(register) == len(activities)
    assert set(index) == {r["activity_id"] for r in activities}
    for row in activities:
        original = index[row["activity_id"]]
        for field in ("zone", "level", "activity_type"):
            assert row[field] == original[field]
        for field in ("duration_days", "crane_hours"):
            assert F(row[field]) == F(original[field])
        def predecessors(r):
            return sorted(s.strip() for s in r["predecessors"].split(";") if s.strip())
        assert predecessors(row) == predecessors(original)
    pairs = [(r["predecessor"], r["successor"]) for r in get("precedence_index.csv")]
    assert len(pairs) == len(set(pairs)) == len(links) and set(pairs) == set(links)
    values = get("TWP-09_parameters.csv")
    for key, target in (("crane_shift_hours", CRANE), ("crew_cap", CREWS),
                        ("programme_deadline_days", 250)):
        value, = [r["value"] for r in values if r["parameter"] == key]
        assert F(value) == target
    print("Verified issued activities, links and three limits", len(index), len(pairs))


def clipping(directory):
    """Reconstruct one tool observation from the licensed project document.

    The relevant source is serve.py in study/g0 (clip, line 263 and the
    call at line 1551) and study/g2 (clip and line 1643). A successful
    command has a 12-character prefix. Omit the cut marker from the test
    because it cannot supply any text of the procedure.
    """
    path, = directory.rglob("TWP-09_temporary_works_procedure.md")
    assert path.resolve().is_relative_to(directory) and not path.is_symlink()
    procedure = path.read_text(encoding="utf-8-sig")
    result = "exit code 0\n" + procedure
    assert len(result) == 12523
    def paragraph(code):
        major, minor = code.split(".")
        begin = procedure.index("\n" + code + " ") + 1
        end = procedure.index("\n" + major + "." + str(int(minor) + 1) + " ", begin)
        return procedure[begin:end].strip()
    items = [paragraph(v) for v in ("3.1", "8.1", "8.2")]
    for n, target in [(6100, [True, False, False]), (12500, [True, True, True])]:
        first = n * 2 // 3
        left, right = result[:first], result[-(n - first):]
        keep = [v in left or v in right for v in items]
        assert keep == target
        print("Tool clipping", n, "intact clauses 3.1, 8.1, 8.2", keep)


def reproduce_dates(activities):
    """Test a specific explanation of the nine-day span, using no dates as inputs."""
    groups = defaultdict(list)
    for row in activities:
        groups[row["zone"], row["level"]].append(row)
    same = 0
    endings = defaultdict(int)
    for group in groups.values():
        t = 0
        assert len(group) == len({r["activity_type"] for r in group})
        for r in sorted(group, key=lambda row: row["activity_type"]):
            end = t + int(r["duration_days"])
            same += (t, end) == (int(r["start_day"]), int(r["finish_day"]))
            t = end
        endings[t] += 1
    return same, dict(sorted(endings.items()))


def tail_bound(duration, rates, edges, tail, crane, crews):
    """An upper bound on work that can occur in the final 'tail' days."""
    assert all(type(d) is int and d >= 1 for d in duration)
    assert all(r >= 0 for r in rates) and len(rates) == len(duration)
    assert min(tail, crane, crews) > 0
    successors = {i: set() for i in range(len(duration))}
    for u, v in edges:
        assert v in successors
        successors[u].add(v)
    after = {}
    # A reversed topological pass counts the length of the longest chain
    # strictly AFTER the current activity. Sinks contribute zero.
    for i in TopologicalSorter(successors).static_order():
        after[i] = max((duration[j] + after[j] for j in successors[i]), default=0)
    pool = []
    for i, d in enumerate(duration):
        # The j-th day counted back from the final occupied day of job i
        # has at least j + after[i] working days still to go.
        for j in range(d):
            if j + after[i] < tail:
                pool.append(rates[i])
    pool.sort(reverse=True)
    most = min(sum(pool[:tail * crews], F()), F(crane * tail))
    work = sum((d * r for d, r in zip(duration, rates)), F())
    bound = max(ceil(work / crane), ceil(sum(duration) / crews))
    if bound >= tail:
        bound = max(bound, tail + ceil((work - most) / crane))
    return bound, len(pool), most


def demand(starts, duration, rates):
    n = len(starts)
    assert len(duration) == n == len(rates)
    assert all(type(t) is int and t >= 0 for t in starts)
    ends = [s + d for s, d in zip(starts, duration)]
    used, busy = [], []
    for t in range(max(ends)):
        jobs = [i for i in range(n) if starts[i] <= t < ends[i]]
        used.append(sum((rates[i] for i in jobs), F()))
        busy.append(len(jobs))
    assert sum(busy) == sum(duration)
    assert sum(used) == sum(d * r for d, r in zip(duration, rates))
    return used, busy


def check_witness(starts, duration, rates, edges, groups):
    assert all(starts[u] + duration[u] <= starts[v] for u, v in edges)
    hours, gangs = demand(starts, duration, rates)
    assert max(hours) <= CRANE and max(gangs) <= CREWS
    blocks = defaultdict(list)
    for i, (zone, level) in enumerate(groups):
        blocks[zone, level].append(i)
    # The witness additionally clears each lower work area before the next
    # level in the same zone begins. Levels are ordered by inter-area links.
    cross = {(groups[i], groups[j]) for i, j in edges if groups[i] != groups[j]}
    assert len(blocks) == 42 and len(cross) == 28
    for zone in {z for z, level in blocks}:
        levels = {a for a in blocks if a[0] == zone}
        links = [(a, b) for a, b in cross if a in levels and b in levels]
        assert len(levels) == 3 and len(links) == 2
        assert len({a for a, b in links}) == len({b for a, b in links}) == 2
        assert len({v for pair in links for v in pair}) == 3
        for lo, hi in links:
            assert max(starts[i] + duration[i] for i in blocks[lo]) <= min(starts[i] for i in blocks[hi])
    return hours, gangs


def self_test():
    # Exhaust the start dates of several small systems, including multi-day
    # activities, idle intervals, independent jobs and a fork.
    count = 0
    for durations in ([1, 1, 1], [2, 1, 2], [1, 2, 2]):
        for rates in ([F(1), F(3, 2), F(1, 2)], [F(2), F(0), F(1)]):
            for edges in ([], [(0, 1)], [(0, 1), (0, 2)], [(0, 1), (1, 2)]):
                tests = [(w, tail_bound(durations, rates, edges, w, 2, 2)) for w in (1, 2, 3)]
                for starts in product(range(6), repeat=3):
                    if any(starts[i] + durations[i] > starts[j] for i, j in edges):
                        continue
                    hours, crews = demand(starts, durations, rates)
                    if max(hours) <= 2 and max(crews) <= 2:
                        for w, (bound, _, cap) in tests:
                            assert len(hours) >= bound and sum(hours[-w:]) <= cap
                            count += 1
    assert count > 1000
    print("Small calendar bounds checked", count)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so that all certificate checks execute.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--issued", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    audit = runpy.run_path(str(HERE / "schedule.py"))
    activities, _, _ = audit["tables"]()
    times, links = audit["inputs"](activities)
    seq = {r["activity_id"]: i for i, r in enumerate(activities)}
    assert len(times) == len(seq) == 294 and len(links) == 308
    if args.issued is not None:
        issued(args.issued.resolve(), activities, links)
        clipping(args.issued.resolve())
    groups = [audit["group"](r) for r in activities]
    edges = [(seq[u], seq[v]) for u, v in links]
    original = [times[k][0] for k in seq]
    durations = [times[k][2] for k in seq]
    rates = [F(r["crane_hours"]) / d for r, d in zip(activities, durations)]
    before, old = demand(original, durations, rates)
    bound, eligible, most = tail_bound(durations, rates, edges, 2, CRANE, CREWS)
    rows = table(HERE / "start-days.csv")
    assert [int(r["row"]) for r in rows] == list(range(1, len(seq) + 1))
    starts = [int(r["day"]) for r in rows]
    after, new = check_witness(starts, durations, rates, edges, groups)
    assert min(starts) == min(original) == 0 and len(after) == bound
    if args.json:
        print(json.dumps(dict(old_hours=list(map(float, before)), old_crews=old,
                              new_hours=list(map(float, after)), new_crews=new)))
        return
    same, endings = reproduce_dates(activities)
    assert same == len(activities) and endings == {8: 21, 9: 21}
    print("Dates matching alphabetical activity codes", same, "finishes", endings)
    print("Work", float(sum(before)), "crane hours", sum(old), "crew days")
    print("Original", len(before), "days. Peaks", float(max(before)), max(old))
    print("Days over limits", sum(v > CRANE for v in before), sum(v > CREWS for v in old))
    print("Simple bounds", ceil(sum(before) / CRANE), ceil(sum(old) / CREWS))
    print("Last two days. Eligible slices", eligible, "upper limit on hours", float(most))
    print("One fewer day would allow at most", float((bound - 3) * CRANE + most), "hours")
    print("Lower bound", bound, "days. Attained", len(after), "days")
    print("Witness peaks", float(max(after)), "hours and", max(new), "crews")
    print("Original starts kept in this witness", sum(s == t for s, t in zip(starts, original)))


if __name__ == "__main__":
    main()
