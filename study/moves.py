"""Exact minimum moved starts on a short, integer, finish-to-start calendar.

Run after schedule.py --graph. A cut contains node (i,t) on its source side
if activity i starts at or after day t. A hard arc means logical implication.
Two unit arcs charge one for either starting early or starting late. Thus a
cut of cost <= n defines a feasible plan and pays once per moved start. We
check that plan directly and match its cost to the integral flow lower bound.
Time and space depend on the calendar length. For the supplied graph only.
"""
from collections import deque
from graphlib import TopologicalSorter
from itertools import product
import json
import sys


def calendar(graph):
    rows, edges = graph["rows"], graph["edges"]
    duration, observed = {}, {}
    for i, a, b, d in rows:
        assert i not in duration and all(type(x) is int for x in (a, b, d))
        assert a >= 0 and d > 0 and a + d == b
        duration[i], observed[i] = d, a
    pred = {k: set() for k in duration}
    for i, j in edges:
        assert i in duration and i not in pred[j]
        pred[j].add(i)
    finish = {}
    for i in TopologicalSorter(pred).static_order():
        finish[i] = duration[i] + max((finish[j] for j in pred[i]), default=0)
    return duration, observed, max(finish.values())


def solve(graph, horizon):
    duration, observed, earliest = calendar(graph)
    assert horizon >= earliest
    assert horizon * len(duration) <= 100000
    n = len(duration)
    hard = n + 1
    source, sink = 0, 1
    residual = [{}, {}]

    def arc(i, j, cost=hard):
        if i == j:
            return
        residual[i][j] = residual[i].get(j, 0) + cost
        residual[j].setdefault(i, 0)

    # The first threshold always holds. The final one is impossible.
    nodes = {}
    for k, d in duration.items():
        hi = horizon - d
        at = [source] + list(range(len(residual), len(residual) + hi)) + [sink]
        residual.extend({} for _ in range(hi))
        nodes[k] = at
        for t in range(2, hi + 1):
            arc(at[t], at[t-1])
        w = observed[k]
        if w > hi:
            arc(source, sink, 1)
        else:
            arc(source, at[w], 1)
            arc(at[w+1], sink, 1)

    for k, j in graph["edges"]:
        last = len(nodes[j]) - 1
        for t in range(len(nodes[k])-1):
            arc(nodes[k][t], nodes[j][min(last, t + duration[k])])

    # Augment by one. At most n units can flow across a feasible plan.
    flow = 0
    while True:
        before = {source: None}
        todo = deque([source])
        while todo and sink not in before:
            i = todo.popleft()
            for j, cap in residual[i].items():
                if cap and j not in before:
                    before[j] = i
                    todo.append(j)
        if sink not in before:
            break
        j = sink
        while j != source:
            i = before[j]
            residual[i][j] -= 1
            residual[j][i] += 1
            j = i
        flow += 1
        assert flow <= n

    fixed = {}
    for k, at in nodes.items():
        keep = [i in before for i in at]
        assert keep == sorted(keep, reverse=True)
        fixed[k] = sum(keep) - 1
        assert 0 <= fixed[k] <= horizon - duration[k]
    assert all(fixed[k] + duration[k] <= fixed[j] for k, j in graph["edges"])
    assert flow == sum(fixed[k] != observed[k] for k in fixed)
    return flow, fixed


def bound(graph, horizon, changed):
    """Short certificate on this case. No optimization library is required."""
    ds, at, _ = calendar(graph)
    pred = {k: [] for k in ds}
    succ = {k: [] for k in ds}
    for i, j in graph["edges"]:
        pred[j].append(i)
        succ[i].append(j)
    order = list(TopologicalSorter(pred).static_order())
    early, late = {}, {}
    for k in order:
        early[k] = max((early[j] + ds[j] for j in pred[k]), default=0)
    for k in reversed(order):
        late[k] = min((late[j] for j in succ[k]), default=horizon) - ds[k]
    assert all(early[k] <= late[k] for k in order)
    left = {k for k in order if at[k] < early[k]}
    right = {k for k in order if at[k] > late[k]}
    candidates = set(ds) - left - right

    # A dependency path can couple two individually feasible dates.
    clashes = []
    for i in order:
        if i not in candidates:
            continue
        earliest = {i: at[i]}
        for k in order:
            arrivals = [earliest[j] + ds[j] for j in pred[k] if j in earliest]
            if arrivals:
                earliest[k] = max(arrivals)
                if k in candidates and earliest[k] > at[k]:
                    clashes.append((i, k, earliest[k]))

    # A greedy packing need not reach the optimum in general. On this case
    # the lower bound equals the number moved by the verified schedule.
    from collections import Counter
    packed, used = Counter(), set()
    for a, b, required in clashes:
        if a not in used and b not in used:
            used.update((a, b))
            packed[at[a], at[b], required] += 1
    print("Too early", len(left), "too late", len(right), "still possible", len(candidates))
    print("Incompatible pairs", len(clashes), "disjoint", len(used)//2,
          "by first start, second start, earliest second start", dict(packed))
    lower = len(left) + len(right) + len(used)//2
    print("Lower bound", lower, "attained", changed == lower)
    assert lower <= changed


def test():
    # Three vertices. Exhaust all forward edge sets and input starts.
    checks = 0
    for ds in [(1, 1, 1), (1, 2, 1)]:
        for include in product([0, 1], repeat=3):
            edges = [e for e, on in zip([(0, 1), (0, 2), (1, 2)], include) if on]
            for starts in product(range(4), repeat=3):
                graph = dict(rows=[[i, a, a+d, d] for i, (a, d) in enumerate(zip(starts, ds))],
                             edges=edges)
                h = calendar(graph)[2]
                for cap in [h, h+2]:
                    oracle = min(sum(a != b for a, b in zip(starts, p))
                                 for p in product(*(range(cap-d+1) for d in ds))
                                 if all(p[i]+ds[i] <= p[j] for i, j in edges))
                    assert solve(graph, cap)[0] == oracle
                    checks += 1
    print("Cuts checked against enumeration", checks)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        test()
    else:
        sample = json.load(sys.stdin)
        ds, original, h = calendar(sample)
        # Any subset of unchanged starts achievable without a deadline fits
        # by max(original) + h. Schedule every other task as early as possible
        # in dependency order, respecting those fixed starts. Each finish is
        # bounded by day zero or a fixed start plus at most one chain length.
        for cap in [h, max(original.values()) + h]:
            changed, plan = solve(sample, cap)
            print("Deadline", cap, "minimum moved", changed, "retained", len(ds)-changed)
            bound(sample, cap, changed)
