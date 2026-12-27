"""Verify an abstract deterministic schedule read as JSON from stdin.

Input:   {"rows": [[id, start, finish, duration], ...],
          "edges": [[predecessor_id, successor_id], ...]}
Output:  one JSON object of integers. No ids or other input text are printed.
Usage:   python -I verify_schedule.py < input.json
         python -I verify_schedule.py --self-test
Exit:    0 analysis completed (findings are in the counts), 1 self-test failed,
         2 input unusable.

Conventions
  * Days are points on one integer calendar and finish = start + duration, so a
    zero-lag finish-to-start (FS) successor may start ON its predecessor's
    finish day. "Early" means successor.start < predecessor.finish.
  * SS early: successor.start < predecessor.start.
    FF early: successor.finish < predecessor.finish.
  * FS, SS and FF counts are three separate readings of the SAME edges. The
    input has no link types, so a nonzero count is not proof of an error.
  * reversed_edges: the successor lies wholly before the predecessor, which
    breaks FS, SS, FF and SF alike at zero lag.
  * A repeated edge is counted in repeated_edges and then used once.
  * Timing counts skip self edges and edges whose endpoint has no row or more
    than one row; timed_edges is the number actually compared.
  * Malformed rows and edges are counted, then ignored.
  * Cycles are searched over every id named by an edge, even ids with no row.

Makespan lower bounds
  * makespan_lb_any_link: the longest single duration. Valid for any link types.
  * makespan_lb_fs: the longest duration-weighted path if EVERY edge is FS with
    zero lag. It is -1 when the graph is cyclic. Edges to ids without a row are
    left out, a duplicated id uses its smallest duration, and a negative
    duration counts as 0, so bad input can only loosen the bound.
  * witness_tasks: number of tasks on a path attaining makespan_lb_fs (the
    fewest possible, so the value does not depend on input order).
"""

import argparse
import json
import sys

MAX_ABS_DAY = 10**9  # larger magnitudes are treated as malformed


# --------------------------------------------------------------------- input

def reject_repeated_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("repeated key")
    return result


def parse(raw):
    """Return (rows, edges), or None if the input is unusable."""
    try:
        data = json.loads(raw, object_pairs_hook=reject_repeated_keys)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict):
        return None
    rows, edges = data.get("rows"), data.get("edges")
    if not isinstance(rows, list) or not isinstance(edges, list):
        return None
    return rows, edges


def is_day(value):
    # "type is int" also rejects booleans and floats such as 1.0.
    return type(value) is int and -MAX_ABS_DAY <= value <= MAX_ABS_DAY


def is_row(row):
    return (isinstance(row, list) and len(row) == 4
            and isinstance(row[0], str) and all(is_day(x) for x in row[1:]))


def is_edge(edge):
    return (isinstance(edge, list) and len(edge) == 2
            and isinstance(edge[0], str) and isinstance(edge[1], str))


# --------------------------------------------------------------------- graph

def strong_components(successors):
    """Tarjan's algorithm with an explicit stack, so depth cannot overflow.

    Components are emitted successors-first. If every component is a single
    node without a self edge, that order is a reverse topological order.
    """
    n = len(successors)
    visit = [-1] * n
    low = [0] * n
    next_child = [0] * n
    on_stack = bytearray(n)
    stack = []
    components = []
    clock = 0
    for root in range(n):
        if visit[root] != -1:
            continue
        visit[root] = low[root] = clock
        clock += 1
        stack.append(root)
        on_stack[root] = 1
        work = [root]
        while work:
            u = work[-1]
            if next_child[u] < len(successors[u]):
                v = successors[u][next_child[u]]
                next_child[u] += 1
                if visit[v] == -1:
                    visit[v] = low[v] = clock
                    clock += 1
                    stack.append(v)
                    on_stack[v] = 1
                    work.append(v)
                elif on_stack[v]:
                    low[u] = min(low[u], visit[v])
                continue
            work.pop()
            if work:
                low[work[-1]] = min(low[work[-1]], low[u])
            if low[u] == visit[u]:
                component = []
                while True:
                    w = stack.pop()
                    on_stack[w] = 0
                    component.append(w)
                    if w == u:
                        break
                components.append(component)
    return components


def longest_path(successors, duration, order):
    """Longest path over nodes that have a row; `order` is successors-first.

    best[u] = (longest total duration of a path starting at u, -task count).
    Returns (makespan, path, tails).
    """
    n = len(successors)
    best = [(0, 0)] * n
    follow = [-1] * n
    for u in order:
        if duration[u] is None:
            continue
        tail = (0, 0)
        for v in successors[u]:
            if duration[v] is not None and best[v] > tail:
                tail = best[v]
                follow[u] = v
        best[u] = (duration[u] + tail[0], tail[1] - 1)
    known = [u for u in range(n) if duration[u] is not None]
    if not known:
        return 0, [], [0] * n
    head = max(known, key=best.__getitem__)
    path = []
    u = head
    while u != -1:
        path.append(u)
        u = follow[u]
    return best[head][0], path, [pair[0] for pair in best]


def certify(successors, duration, makespan, path, tails):
    """Check the bound without trusting the traversal that produced it.

    Lower side: the path uses real edges and its durations sum to makespan.
    Upper side: tails[u] >= duration[u] + tails[v] on every edge, so
    start[u] = makespan - tails[u] is an FS-feasible schedule of that length.
    Together these show that makespan is exactly the FS minimum.
    """
    if sum(duration[u] for u in path) != makespan:
        return False
    if any(v not in successors[u] for u, v in zip(path, path[1:])):
        return False
    for u, own in enumerate(duration):
        if own is None:
            continue
        if not own <= tails[u] <= makespan:
            return False
        for v in successors[u]:
            if duration[v] is not None and tails[u] < own + tails[v]:
                return False
    return True


# ------------------------------------------------------------------ analysis

def analyse(rows, edges):
    # Rows
    malformed_rows = duplicate_rows = negative = arithmetic = 0
    dates = {}          # id -> (start, finish) from its first row
    weight = {}         # id -> smallest duration seen, never below 0
    duplicated = set()  # ids with more than one row
    starts, finishes = [], []
    for row in rows:
        if not is_row(row):
            malformed_rows += 1
            continue
        key, start, finish, days = row
        negative += days < 0
        arithmetic += finish != start + days
        starts.append(start)
        finishes.append(finish)
        if key in dates:
            duplicate_rows += 1
            duplicated.add(key)
            weight[key] = min(weight[key], max(days, 0))
        else:
            dates[key] = (start, finish)
            weight[key] = max(days, 0)

    # Edges
    malformed_edges = repeated = 0
    unique = {}  # used as an ordered set
    for edge in edges:
        if not is_edge(edge):
            malformed_edges += 1
            continue
        pair = (edge[0], edge[1])
        repeated += pair in unique
        unique[pair] = None

    # References and timing
    unknown = self_edges = reciprocal = timed = 0
    fs_early = fs_early_over_1 = ss_early = ff_early = reversed_edges = 0
    fs_early_successors = set()
    for p, s in unique:
        self_edges += p == s
        reciprocal += p < s and (s, p) in unique
        if p not in dates or s not in dates:
            unknown += 1
            continue
        if p == s or p in duplicated or s in duplicated:
            continue
        timed += 1
        p_start, p_finish = dates[p]
        s_start, s_finish = dates[s]
        early_by = p_finish - s_start
        fs_early += early_by > 0
        fs_early_over_1 += early_by > 1
        if early_by > 0:
            fs_early_successors.add(s)
        ss_early += s_start < p_start
        ff_early += s_finish < p_finish
        reversed_edges += max(s_start, s_finish) < min(p_start, p_finish)

    # Graph over integer node numbers
    number = {key: i for i, key in enumerate(dates)}
    for p, s in unique:
        number.setdefault(p, len(number))
        number.setdefault(s, len(number))
    duration = [weight.get(key) for key in number]  # None: id has no row
    successors = [[] for _ in number]
    for p, s in unique:
        successors[number[p]].append(number[s])

    components = strong_components(successors)
    cyclic = [c for c in components if len(c) > 1 or c[0] in successors[c[0]]]

    makespan_fs, witness_tasks, certified = -1, 0, 0
    if not cyclic:
        order = [c[0] for c in components]
        makespan_fs, path, tails = longest_path(successors, duration, order)
        witness_tasks = len(path)
        certified = int(certify(successors, duration, makespan_fs, path, tails))

    problems = (malformed_rows + duplicate_rows + negative + arithmetic
                + malformed_edges + repeated + unknown + self_edges
                + reciprocal + len(cyclic))
    return {
        "structure_ok": int(problems == 0),
        "rows": len(rows),
        "malformed_rows": malformed_rows,
        "duplicate_id_rows": duplicate_rows,
        "negative_durations": negative,
        "arithmetic_mismatches": arithmetic,
        "edges": len(edges),
        "malformed_edges": malformed_edges,
        "repeated_edges": repeated,
        "unknown_ref_edges": unknown,
        "self_edges": self_edges,
        "reciprocal_pairs": reciprocal,
        "cyclic": int(bool(cyclic)),
        "cyclic_components": len(cyclic),
        "ids_in_cycles": sum(len(c) for c in cyclic),
        "timed_edges": timed,
        "fs_early_edges": fs_early,
        "fs_early_over_1_day_edges": fs_early_over_1,
        "fs_early_successors": len(fs_early_successors),
        "ss_early_edges": ss_early,
        "ff_early_edges": ff_early,
        "reversed_edges": reversed_edges,
        "observed_span": max(finishes) - min(starts) if starts else 0,
        "makespan_lb_any_link": max(weight.values(), default=0),
        "makespan_lb_fs": makespan_fs,
        "witness_tasks": witness_tasks,
        "bound_certified": certified,
    }


# ----------------------------------------------------------------- self-test

# (name, rows, edges, expected subset of the output)
CASES = [
    ("empty", [], [],
     {"structure_ok": 1, "observed_span": 0, "makespan_lb_fs": 0,
      "witness_tasks": 0, "bound_certified": 1}),
    ("start on finish day is not early",
     [["A", 0, 2, 2], ["B", 2, 5, 3]], [["A", "B"]],
     {"structure_ok": 1, "fs_early_edges": 0, "makespan_lb_fs": 5,
      "makespan_lb_any_link": 3, "observed_span": 5, "witness_tasks": 2,
      "bound_certified": 1}),
    ("early by exactly one day",
     [["A", 0, 3, 3], ["B", 2, 4, 2]], [["A", "B"]],
     {"fs_early_edges": 1, "fs_early_over_1_day_edges": 0,
      "ss_early_edges": 0, "ff_early_edges": 0, "makespan_lb_fs": 5,
      "observed_span": 4}),
    ("SS holds, FF fails",
     [["A", 0, 5, 5], ["B", 1, 3, 2]], [["A", "B"]],
     {"fs_early_edges": 1, "fs_early_over_1_day_edges": 1,
      "ss_early_edges": 0, "ff_early_edges": 1, "reversed_edges": 0,
      "makespan_lb_fs": 7}),
    ("successor wholly before predecessor",
     [["A", 10, 12, 2], ["B", 0, 3, 3]], [["A", "B"]],
     {"fs_early_over_1_day_edges": 1, "ss_early_edges": 1,
      "ff_early_edges": 1, "reversed_edges": 1, "observed_span": 12,
      "makespan_lb_fs": 5}),
    ("successor finish touches predecessor start",
     [["A", 3, 5, 2], ["B", 0, 3, 3]], [["A", "B"]],
     {"ss_early_edges": 1, "ff_early_edges": 1, "reversed_edges": 0}),
    ("diamond",
     [["A", 0, 1, 1], ["B", 1, 5, 4], ["C", 1, 3, 2], ["D", 5, 6, 1]],
     [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
     {"structure_ok": 1, "fs_early_edges": 0, "makespan_lb_fs": 6,
      "witness_tasks": 3, "bound_certified": 1}),
    ("repeated edge is timed once",
     [["A", 0, 2, 2], ["B", 1, 2, 1]], [["A", "B"], ["A", "B"], ["A", "B"]],
     {"structure_ok": 0, "edges": 3, "repeated_edges": 2, "timed_edges": 1,
      "fs_early_edges": 1, "makespan_lb_fs": 3}),
    ("two early edges into one successor",
     [["A", 0, 4, 4], ["B", 0, 3, 3], ["C", 1, 2, 1]],
     [["A", "C"], ["B", "C"]],
     {"fs_early_edges": 2, "fs_early_over_1_day_edges": 2,
      "fs_early_successors": 1, "ff_early_edges": 2, "makespan_lb_fs": 5}),
    ("self edge",
     [["A", 0, 1, 1]], [["A", "A"]],
     {"self_edges": 1, "cyclic": 1, "cyclic_components": 1,
      "ids_in_cycles": 1, "timed_edges": 0, "makespan_lb_fs": -1,
      "makespan_lb_any_link": 1, "witness_tasks": 0, "bound_certified": 0}),
    ("zero-duration reciprocal pair is still a cycle",
     [["A", 0, 0, 0], ["B", 0, 0, 0]], [["A", "B"], ["B", "A"]],
     {"reciprocal_pairs": 1, "cyclic": 1, "ids_in_cycles": 2,
      "timed_edges": 2, "fs_early_edges": 0, "makespan_lb_fs": -1}),
    ("three-cycle with an acyclic tail",
     [["A", 0, 1, 1], ["B", 0, 1, 1], ["C", 0, 1, 1], ["D", 0, 1, 1]],
     [["A", "B"], ["B", "C"], ["C", "A"], ["C", "D"]],
     {"reciprocal_pairs": 0, "cyclic_components": 1, "ids_in_cycles": 3,
      "fs_early_edges": 4, "makespan_lb_fs": -1}),
    ("unknown id does not join two tasks",
     [["A", 0, 2, 2], ["B", 0, 3, 3]], [["A", "X"], ["X", "B"]],
     {"unknown_ref_edges": 2, "cyclic": 0, "timed_edges": 0,
      "makespan_lb_fs": 3, "witness_tasks": 1, "bound_certified": 1}),
    ("cycle through an unknown id",
     [["A", 0, 2, 2]], [["A", "X"], ["X", "A"]],
     {"unknown_ref_edges": 2, "cyclic": 1, "ids_in_cycles": 2,
      "makespan_lb_fs": -1}),
    ("duplicate id is untimed and uses its smallest duration",
     [["A", 0, 5, 5], ["A", 0, 2, 2], ["B", 5, 6, 1]], [["A", "B"]],
     {"duplicate_id_rows": 1, "timed_edges": 0, "makespan_lb_fs": 3,
      "makespan_lb_any_link": 2, "witness_tasks": 2}),
    ("ids are compared exactly",
     [["a", 0, 1, 1], ["A", 0, 1, 1], ["A ", 0, 1, 1]], [],
     {"structure_ok": 1, "duplicate_id_rows": 0}),
    ("arithmetic mismatch and negative duration",
     [["A", 0, 3, 2], ["B", 5, 4, -1]], [],
     {"structure_ok": 0, "arithmetic_mismatches": 1, "negative_durations": 1,
      "makespan_lb_fs": 2}),
    ("malformed rows and edges",
     [["A", 0, 1, 1], ["B", 0, 1], ["C", 0, 1.0, 1], ["D", False, 1, 1],
      [5, 0, 1, 1], "text", None],
     [["A"], ["A", 7], {"A": 1}, None],
     {"rows": 7, "malformed_rows": 6, "edges": 4, "malformed_edges": 4,
      "makespan_lb_fs": 1, "witness_tasks": 1}),
    ("milestone tie takes the witness with fewest tasks",
     [["A", 0, 3, 3], ["M", 3, 3, 0], ["B", 3, 4, 1]],
     [["A", "M"], ["M", "B"], ["A", "B"]],
     {"structure_ok": 1, "fs_early_edges": 0, "makespan_lb_fs": 4,
      "witness_tasks": 2, "bound_certified": 1}),
    ("negative days, no edges",
     [["A", -5, -2, 3], ["B", 0, 1, 1]], [],
     {"structure_ok": 1, "observed_span": 6, "makespan_lb_fs": 3,
      "witness_tasks": 1}),
]

# (name, raw bytes, whether parse should accept them)
PARSE_CASES = [
    ("plain", b'{"rows": [], "edges": []}', True),
    ("UTF-8 byte order mark", b'\xef\xbb\xbf{"rows": [], "edges": []}', True),
    ("no input", b"", False),
    ("not an object", b"[]", False),
    ("missing key", b'{"rows": []}', False),
    ("wrong container", b'{"rows": {}, "edges": []}', False),
    ("repeated key", b'{"rows": [], "rows": [], "edges": []}', False),
    ("extreme nesting", b"[" * 200000, False),
]


def scale_cases(n=20000):
    """Generated shapes that would break a recursive traversal."""
    chain_rows = [[str(i), i, i + 1, 1] for i in range(n)]
    chain = [[str(i), str(i + 1)] for i in range(n - 1)]
    wide_rows = [["hub", 0, 1, 1]] + [[str(i), 1, 2, 1] for i in range(n)]
    wide = [["hub", str(i)] for i in range(n)]
    return [
        ("deep chain", chain_rows, chain,
         {"structure_ok": 1, "fs_early_edges": 0, "makespan_lb_fs": n,
          "witness_tasks": n, "bound_certified": 1}),
        ("deep ring", chain_rows, chain + [[str(n - 1), "0"]],
         {"cyclic": 1, "cyclic_components": 1, "ids_in_cycles": n,
          "makespan_lb_fs": -1}),
        ("wide fan", wide_rows, wide,
         {"structure_ok": 1, "makespan_lb_fs": 2, "witness_tasks": 2,
          "bound_certified": 1}),
    ]


def self_test():
    failed = []
    cases = CASES + scale_cases()
    for name, rows, edges, expected in cases:
        got = analyse(rows, edges)
        if (any(got[key] != value for key, value in expected.items())
                or any(type(value) is not int for value in got.values())):
            failed.append(name)
    for name, raw, accepted in PARSE_CASES:
        if (parse(raw) is not None) != accepted:
            failed.append(name)
    for name in failed:  # fixed test names only, never user input
        print("FAILED:", name, file=sys.stderr)
    print(json.dumps({"self_test_cases": len(cases) + len(PARSE_CASES),
                      "self_test_failures": len(failed)}))
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(
        description="Verify a schedule given as JSON on stdin.")
    parser.add_argument("--self-test", action="store_true",
                        help="run built-in cases and ignore stdin")
    if parser.parse_args().self_test:
        return self_test()
    parsed = parse(sys.stdin.buffer.read())
    if parsed is None:
        print(json.dumps({"input_error": 1}))
        return 2
    print(json.dumps(analyse(*parsed)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
