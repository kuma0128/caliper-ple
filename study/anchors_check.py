#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exact minimum number of moved tasks when repairing a schedule on a precedence DAG.

stdin : {"rows": [[id, start, finish, duration], ...], "edges": [[before, after], ...]}
stdout: aggregate counts only: H, n, moved_fixed_H, moved_no_deadline (never any IDs).

Let s = original starts and lag(i,j) = longest total duration of a path i -> j, excluding j.
1. A set K can keep its starts iff (head) s_j >= longest path length before j, (tail) s_j + longest
   path length from j <= deadline, and (pair) s_i + lag(i,j) <= s_j for every path i -> j within K.
   Sufficient because start(v) = max(head(v), s_k + lag(k,v) over k in K) is then a valid repair.
2. "Pair fails" is a strict partial order, as lag(i,k) >= lag(i,j) + lag(j,k). So the best K is a
   maximum antichain; by Dilworth: #(tasks passing head and tail) - maximum matching of conflicts.
check() certifies each answer from the raw graph, even if steps 1-2 were wrong or miscoded.
Cost: O(n*edges) longest paths + O(n*conflicts) matching = O(n^3).
"""
import json
import random
import sys
from collections import Counter
from itertools import combinations
from typing import NamedTuple

INF = float("inf")  # "no deadline"; Python compares int with inf exactly

class InputError(ValueError):
    """The input breaks the contract (messages never contain IDs)."""

class CertificateError(Exception):
    """A certificate or self-test failed, so no answer may be trusted."""

class Project(NamedTuple):
    start: list  # original starts; indices are topological, so every edge goes low -> high
    dur: list
    succ: list  # one set of successors per task

def need(ok, why, error=CertificateError):
    if not ok:  # unlike assert, this survives python -O
        raise error(why)

def strict_object(pairs):
    need(len(dict(pairs)) == len(pairs), "duplicate JSON key", InputError)
    return dict(pairs)

def parse(doc):
    """Validate decoded JSON and relabel tasks 0..n-1 in topological order."""
    def valid(ok, why):
        need(ok, why, InputError)
    valid(type(doc) is dict and set(doc) == {"rows", "edges"}, "expected exactly rows and edges")
    rows, edges = doc["rows"], doc["edges"]
    valid(type(rows) is list and type(edges) is list, "rows and edges must be arrays")
    for r in rows:
        valid(type(r) is list and [type(v) for v in r] == [str, int, int, int], "malformed row")
        valid(r[1] >= 0 and r[3] > 0 and r[2] == r[1] + r[3], "inconsistent times in a row")
    for e in edges:
        valid(type(e) is list and [type(v) for v in e] == [str, str], "malformed edge")
    row, succ = {r[0]: r for r in rows}, {r[0]: set() for r in rows}
    valid(len(row) == len(rows), "duplicate task ID")
    valid(all(v in row for e in edges for v in e), "an edge endpoint is not a task")
    for a, b in edges:
        succ[a].add(b)
    valid(sum(map(len, succ.values())) == len(edges), "duplicate edge")
    indegree = Counter(b for _, b in edges)
    order = [v for v in row if not indegree[v]]
    for v in order:  # Kahn's algorithm: the list grows while it is scanned
        for w in sorted(succ[v]):
            indegree[w] -= 1
            if not indegree[w]:
                order.append(w)
    valid(len(order) == len(rows), "the precedence graph has a cycle")
    at = {v: i for i, v in enumerate(order)}
    return Project([row[v][1] for v in order], [row[v][3] for v in order],
                   [{at[w] for w in succ[v]} for v in order])

def longest_paths(p):
    """lag[i] = {j: lag(i,j)} for reachable j (including i); via[i][j] = j's predecessor."""
    lag, via = [], []
    for i in range(len(p.start)):
        dist, parent = {i: 0}, {}
        for u in range(i, len(p.start)):
            for v in (p.succ[u] if u in dist else ()):
                if dist.get(v, -1) < dist[u] + p.dur[u]:
                    dist[v], parent[v] = dist[u] + p.dur[u], u
        lag.append(dist)
        via.append(parent)
    return lag, via

def path(parent, j):
    nodes = [j]
    while nodes[-1] in parent:
        nodes.append(parent[nodes[-1]])
    return nodes[::-1]

def max_antichain(adj):
    """Return (left, kept): a maximum matching i -> left[i] in adj[i], and Koenig's antichain: tasks
    whose left copy, but not right copy, is reachable from unmatched left copies."""
    left, right, seen = {}, {}, set()
    sys.setrecursionlimit(len(adj) + 1000)  # augment() recurses at most once per task
    def augment(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in right or augment(right[v], seen):
                    left[u], right[v] = v, u
                    return True
        return False
    for u in adj:
        augment(u, set())
    for u in adj.keys() - left.keys():
        augment(u, seen)  # always fails now, but collects the reachable right copies
    return left, {u for u in adj if u not in seen and (u not in left or left[u] in seen)}

def solve(p, lag, via, deadline):
    """Return (x, links, barred): an optimal schedule and the lower-bound witnesses for check()."""
    n, barred = len(p.start), {}
    for v, s in enumerate(p.start):
        a = max((i for i in range(n) if v in lag[i]), key=lambda i: lag[i][v])
        b = max(lag[v], key=lambda j: lag[v][j] + p.dur[j])
        if lag[a][v] > s:
            barred[v] = path(via[a], v)
        elif s + lag[v][b] + p.dur[b] > deadline:
            barred[v] = path(via[v], b)
    left, kept = max_antichain({i: [j for j in lag[i] if j != i and j not in barred
                                    and p.start[i] + lag[i][j] > p.start[j]]
                                for i in range(n) if i not in barred})
    x = [0] * n
    for u in range(n):
        x[u] = p.start[u] if u in kept else x[u]
        for v in p.succ[u]:
            x[v] = max(x[v], x[u] + p.dur[u])
    return x, [path(via[i], j) for i, j in left.items()], barred

def path_length(p, nodes):
    need(all(v in p.succ[u] for u, v in zip(nodes, nodes[1:])), "witness is not a path")
    return sum(p.dur[v] for v in nodes)

def check(p, deadline, x, links, barred):
    """Certify optimality from the raw graph and return the number of moved tasks.

    Upper bound: x is feasible. Lower bound: every barred task must move, and links (distinct tails,
    distinct heads) form disjoint chains whose tasks conflict pairwise (join the witness paths), so
    each chain keeps at most one task, i.e. at least one move per link."""
    need(len(x) == len(p.start) and min(x, default=0) >= 0, "missing or negative start")
    need(all(x[u] + p.dur[u] <= x[v] for u in range(len(x)) for v in p.succ[u]), "edge violated")
    need(all(t + d <= deadline for t, d in zip(x, p.dur)), "deadline missed")
    for v, nodes in barred.items():
        early = nodes[-1] == v and path_length(p, nodes) - p.dur[v] > p.start[v]
        late = nodes[0] == v and p.start[v] + path_length(p, nodes) > deadline
        need(early or late, "barred task without proof")
    for nodes in links:
        a, b = nodes[0], nodes[-1]
        need(a != b and p.start[a] + path_length(p, nodes) - p.dur[b] > p.start[b], "false link")
    for ends in ([nodes[0] for nodes in links], [nodes[-1] for nodes in links]):
        need(len(set(ends)) == len(ends) and barred.keys().isdisjoint(ends), "links overlap")
    moved = sum(t != s for t, s in zip(x, p.start))
    need(moved == len(links) + len(barred), "upper and lower bounds differ")
    return moved

def audit(p, deadline=None):
    """Return (H, moved with deadline H, moved with none); H defaults to the critical path length."""
    lag, via = longest_paths(p)
    critical, a, b = max(((d + p.dur[j], i, j) for i, dist in enumerate(lag)
                          for j, d in dist.items()), default=(0, 0, 0))
    need(not lag or path_length(p, path(via[a], b)) == critical, "critical path mismatch")
    H = critical if deadline is None else deadline
    need(H >= critical, "deadline is shorter than the critical path", InputError)
    return H, *(check(p, t, *solve(p, lag, via, t)) for t in (H, INF))

def brute(p, horizon):
    """Oracle: fewest moves over ALL integer schedules within horizon (> n means infeasible)."""
    n = len(p.start)
    def place(u, x):
        if u == n:
            return 0
        low = max((x[a] + p.dur[a] for a in range(u) if u in p.succ[a]), default=0)
        return min(((t != p.start[u]) + place(u + 1, x + [t])
                    for t in range(low, horizon - p.dur[u] + 1)), default=n + 1)
    return place(0, [])

def make(tasks, edges):
    return parse({"rows": [[v, s, s + d, d] for v, (s, d) in tasks.items()],
                  "edges": [list(e) for e in edges]})

def random_project(rng, n, density, latest, longest):
    tasks = {f"t{i}": (rng.randint(0, latest), rng.randint(1, longest)) for i in range(n)}
    pairs = combinations(rng.sample(list(tasks), n), 2)  # hidden order differs from row order
    return make(tasks, [e for e in pairs if rng.random() < density])

def rejects(error, call, *args):
    try:
        call(*args)
    except error:
        return True
    return False

def self_test():
    hand = [  # {id: (start, duration)}, edges, (H, moved at H, moved without deadline)
        ({}, "", (0, 0, 0)),
        ({"B": (2, 3), "A": (0, 1)}, "AB", (4, 1, 0)),  # feasible, but misses the deadline
        ({"A": (0, 3), "B": (3, 1)}, "AB", (4, 0, 0)),  # touching is allowed
        ({"A": (0, 3), "B": (2, 1)}, "AB", (4, 1, 1)),  # off by one
        ({"A": (0, 5), "B": (0, 1), "C": (0, 1), "D": (0, 1)}, "AB AC AD", (6, 3, 3)),
        ({"A": (5, 1), "B": (5, 1), "C": (5, 1), "D": (5, 1)}, "AB AC AD", (2, 4, 1)),
        ({"A": (3, 2), "M": (5, 2), "B": (6, 1)}, "AM MB", (5, 3, 1)),
        ({"A": (7, 2), "B": (9, 2), "Z": (0, 10)}, "AB", (10, 2, 0)),  # deadline ripples back
        ({"A": (10, 1), "B": (10, 1), "C": (10, 1), "Z": (0, 20)}, "AB BC", (20, 2, 2)),
        ({"A": (3, 2), "C": (3, 2), "M": (4, 2), "B": (6, 1), "D": (6, 1), "Z": (0, 20)},
         "AM CM MB MD", (20, 2, 2))]  # moving M alone fixes both violated edges, yet A..B conflicts
    for k, (tasks, edges, expected) in enumerate(hand):
        p = make(tasks, edges.split())
        need(audit(p) == expected, f"hand test {k}")
    x, links, barred = solve(p, *longest_paths(p), 20)  # p is still the last hand case
    for bad in ((p.start, links, barred), (x, links[1:], barred), (x, links + links[:1], barred)):
        need(rejects(CertificateError, check, p, 20, *bad), "tampered certificate accepted")
    p = make(hand[1][0], ["AB"])
    need(audit(p, 5) == (5, 0, 0) and rejects(InputError, audit, p, 3), "explicit deadline")
    a, b = ["A", 0, 1, 1], ["B", 0, 1, 1]
    for rows, edges in (([["A", 0, 2, 1]], []), ([["A", 0, 0, 0]], []), ([["A", True, 2, 1]], []),
                        ([a, a], []), ([a, b], [["A", "B"]] * 2), ([a], [["A", "X"]]),
                        ([a], [["A", "A"]]), ([a, b], [["A", "B"], ["B", "A"]])):
        need(rejects(InputError, parse, {"rows": rows, "edges": edges}), "bad input accepted")
    rng, mixed = random.Random(2026), 0
    for k in range(1000):
        p = random_project(rng, rng.randint(1, 4), rng.random(), 5, 3)
        H, fixed, free = audit(p)
        never = max(p.start) + sum(p.dur)  # every repair can be left-shifted to finish by then
        later = rng.randint(H, never)
        need([fixed, audit(p, later)[1], free] == [brute(p, t) for t in (H, later, never)]
             and brute(p, H - 1) > len(p.start), f"oracle mismatch in trial {k}")
        mixed += 0 < free < fixed
    need(mixed > 0, "random trials were vacuous")
    for n, density in ((60, 0.1), (300, 0.02), (300, 1.0)):
        audit(random_project(rng, n, density, 3 * n, 5))  # no oracle, but check() certifies it
    print(f"self-test passed: {len(hand)} hand, 1000 oracle ({mixed} mixed), 3 large certified")

def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    try:
        need(len(sys.argv) == 1, "the only option is --self-test", InputError)
        p = parse(json.loads(sys.stdin.buffer.read(), object_pairs_hook=strict_object))
    except (ValueError, RecursionError) as exc:
        reason = exc if isinstance(exc, InputError) else "not readable as JSON"
        print("invalid input:", reason, file=sys.stderr)
        return 2
    H, fixed, free = audit(p)  # a CertificateError here is a bug: nothing reaches stdout
    print(json.dumps({"H": H, "n": len(p.start), "moved_fixed_H": fixed, "moved_no_deadline": free}))

if __name__ == "__main__":
    sys.exit(main())
