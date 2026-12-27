"""Replay two independent checks on our exported frame construction schedule.

Input is the submitted ZIP, never a reference schedule or grader. No archive
members are extracted to disk. Counts are observations and the timing bounds
depend on explicitly stated planning assumptions. No code in a ZIP is run.
"""
from collections import defaultdict
import csv
from decimal import Decimal
from graphlib import TopologicalSorter
import hashlib
from io import BytesIO, StringIO
import json
import sys
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "artifacts"
IDENTITY = "af27d27b61f835cade6dba67635e5e7c62a072ca"


def tables():
    exports = json.loads((ROOT / "manifest.json").read_bytes())["tasks"]
    folders = [ROOT / t / "files" for t, row in exports.items() if IDENTITY in row["files"].values()]
    assert len(folders) == 1
    matches = []
    for f in folders[0].rglob("*.zip"):
        assert not f.is_symlink() and ROOT in f.resolve().parents
        data = f.read_bytes()
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == IDENTITY:
            matches.append(data)
    assert len(matches) == 1
    result = {}
    with zipfile.ZipFile(BytesIO(matches[0])) as z:
        assert z.testzip() is None
        for member in z.infolist():
            if not member.filename.endswith(".csv"):
                continue
            reader = csv.DictReader(StringIO(z.read(member).decode("utf-8-sig")))
            keys = reader.fieldnames
            assert len(set(keys)) == len(keys)
            rows = list(reader)
            assert all(None not in row and None not in row.values() for row in rows)
            for k in ("activity_id", "zone_lift", "stage_id"):
                if k in keys:
                    assert k not in result
                    result[k] = rows
    return result["activity_id"], result["zone_lift"], result["stage_id"]


def group(row):
    return row["zone"], row["level"]


def crossfoot(rows, lifts, stages):
    hours, totals = defaultdict(Decimal), {}
    for r in rows:
        hours[group(r)] += Decimal(r["crane_hours"])
    for r in lifts:
        assert group(r) not in totals
        totals[group(r)] = Decimal(r["crane_hours_total"])
    assert hours.keys() == totals.keys() == set(map(group, stages))
    different = sum(hours[k] != totals[k] for k in hours)
    print("Groups", len(hours), "with different crane hours", different)
    print("Stages", len(stages), "distinct demand and capacity pairs",
          len({(Decimal(r["demand_lb"]), Decimal(r["capacity_lb"])) for r in stages}))


def dates(rows):
    timeline = {}
    for r in rows:
        key = r["activity_id"]
        assert key.strip() and key not in timeline
        a, b, d = [int(r[c]) for c in ("start_day", "finish_day", "duration_days")]
        assert b - a == d and d > 0
        timeline[key] = (a, b, d)
    return timeline


def inputs(rows):
    timeline = dates(rows)
    links = []
    for r in rows:
        text = r["predecessors"].strip()
        if text:
            for p in text.split(";"):
                assert p.strip() in timeline
                links.append((p.strip(), r["activity_id"]))
    assert len(links) == len(set(links)) and all(p != q for p, q in links)
    return timeline, links


def evaluate(rows):
    timeline, links = inputs(rows)
    pred = {k: set() for k in timeline}
    zone = {r["activity_id"]: group(r) for r in rows}
    for p, q in links:
        pred[q].add(p)
    print("Activities", len(timeline), "distinct links", len(links))
    inversions = sum(timeline[q][1] < timeline[p][0] for p, q in links)
    print("Successor finishes before predecessor starts", inversions)
    for i, j, label in ((1, 0, "finish to start"), (0, 0, "start to start"),
                       (1, 1, "finish to finish")):
        early = [(p, q) for p, q in links if timeline[p][i] > timeline[q][j]]
        cross = sum(zone[p] != zone[q] for p, q in early)
        severe = sum(timeline[p][i] > timeline[q][j] + 1 for p, q in early)
        print(label, "at zero lag", len(early), "early,", severe,
              "by over a day,", cross, "across groups")

    # Falsification check for a global reversal of predecessor convention.
    total_cross = sum(zone[p] != zone[q] for p, q in links)
    print("Inter-group links", total_cross, "same group", len(links) - total_cross)
    for order, pairs in (("as exported", links),
                         ("all reversed", [(q, p) for p, q in links])):
        fails = [(p, q) for p, q in pairs if timeline[p][1] > timeline[q][0]]
        between = sum(zone[p] != zone[q] for p, q in fails)
        reversed_time = sum(timeline[q][1] < timeline[p][0] for p, q in pairs)
        print(order, "FS early", len(fails), "between", between, "within", len(fails) - between,
              "fully reversed", reversed_time)

    # Is the mismatch confined to a single block or boundary?
    local = {k: set() for k in timeline}
    counts = {label: [0, 0] for label in zone.values()}
    bad = []
    degree = defaultdict(int)
    for p, q in links:
        early = timeline[p][1] > timeline[q][0]
        if zone[p] == zone[q]:
            local[q].add(p)
            counts[zone[p]][0] += 1
            counts[zone[p]][1] += int(early)
        if early:
            bad.append((p, q))
            degree[p] += 1
            degree[q] += 1
    finish = {}
    for v in TopologicalSorter(local).static_order():
        start = max((finish[u] for u in local[v]), default=0)
        finish[v] = start + timeline[v][2]
    print("Within-group link counts (total, early)", sorted(set(map(tuple, counts.values()))))
    print("Within-group lower bound in days", max(finish.values()))

    # Construct a witness, with no claim of maximum cardinality. Each failing
    # pair needs at least one endpoint's dates changed if its relation is fixed.
    # No activity can serve as the changed endpoint for two disjoint pairs.
    picked, used = [], set()
    for p, q in sorted(bad, key=lambda pair: degree[pair[0]] + degree[pair[1]]):
        if p in used or q in used:
            continue
        picked.append((p, q))
        used.update((p, q))
    assert len({k for edge in picked for k in edge}) == 2 * len(picked)
    assert all((p, q) in links and timeline[p][1] > timeline[q][0] for p, q in picked)
    print("Disjoint finish-to-start violations", len(picked))

    # Positive durations. All predecessors must finish before the successor
    # starts. Allow unlimited simultaneous workers, cranes and working space.
    finish = {}
    for v in TopologicalSorter(pred).static_order():
        start = max((finish[u] for u in pred[v]), default=0)
        finish[v] = start + timeline[v][2]
    assert len(finish) == len(timeline)
    # Break equal finish times by the first row in the exported file.
    rank = {k: i for i, k in enumerate(timeline)}
    def priority(k):
        return finish[k], -rank[k]
    end = max(finish, key=priority)
    path = [end]
    while pred[path[-1]]:
        path.append(max(pred[path[-1]], key=priority))
    path.reverse()
    assert all((x, y) in links for x, y in zip(path, path[1:]))
    assert sum(timeline[t][2] for t in path) == finish[end]
    span = max(d[1] for d in timeline.values()) - min(d[0] for d in timeline.values())
    print("Export span", span, "days. Longest chain", len(path), "activities totalling", finish[end], "days")
    print("Dates in figure 6, each row gives observed start and finish then earliest start and finish")
    print(json.dumps([[timeline[k][0], timeline[k][1], finish[k] - timeline[k][2], finish[k]] for k in path]))


if __name__ == "__main__":
    activity, lifts, stages = tables()
    if sys.argv[1:] == ["--graph"]:
        timeline, links = inputs(activity)
        number = {k: str(i) for i, k in enumerate(timeline)}
        print(json.dumps({"rows": [[number[k], *t] for k, t in timeline.items()],
                          "edges": [[number[p], number[q]] for p, q in links]}))
    else:
        crossfoot(activity, lifts, stages)
        evaluate(activity)
