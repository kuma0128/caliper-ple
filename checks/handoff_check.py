"""Run from a Caliper checkout, with no task data or credentials.

Compare the actual fourth-pass decision given an identical synthetic handoff.
All Python deliverables are treated as inert text. Only Caliper's own probes
run. Usable labels assess the handoff, not whether review would improve it.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import asyncio
import json
import re
import sys

sys.path.insert(0, str(Path.cwd() / "checks"))
from origin_check import Box, serve, harness
from specimens import required, specimens


def verify(rows, paths):
    assert {r[0] for r in rows} == set(paths) and len(rows) == len(paths)
    for label, subject, intent, before, after, ok in rows:
        assert type(ok) is bool and subject and intent
        targets = paths[label]
        assert 1 <= len(set(targets)) == len(targets) <= 3
        all_paths = set(before) | set(after) | set(targets)
        assert all(re.fullmatch(r"outputs/[a-z0-9_-]+[.](py|csv|json|txt|md|xml)", p) for p in all_paths)
        assert all(type(text) is str and len(text) <= 50000
                   for d in [before, after] for text in d.values())


async def trial(root, names, before, after):
    (root / "outputs").mkdir()
    def store(values):
        for name in set(names) | set(before) | set(after):
            path = root / name
            if name in values:
                path.write_bytes(values[name].encode("utf-8"))
            else:
                path.unlink(missing_ok=True)

    store(before)
    agent = serve.Agent(Box(root))
    bench = agent.bench
    bench.names = list(names)
    await bench.begin(agent)
    store(after)
    bench.step, bench.parsed, bench.ready, bench.result = 3, True, False, "exit code 0\nOK"
    agent.messages = []
    review = await harness.switch_to_review(agent)
    assert type(review) is bool and bench.ready == review
    assert len(agent.messages) == int(review)
    return review


async def main():
    await serve.client.close()
    paths, rows = required(), list(specimens())
    verify(rows, paths)
    counts, decisions = Counter(), {}
    for label, subject, intent, before, after, usable in rows:
        with TemporaryDirectory(prefix="handoff-") as folder:
            review = await trial(Path(folder), paths[label], before, after)
        decisions[label] = int(review)
        state = 'usable' if usable else 'unfinished'
        counts[state] += 1
        counts[state + '_sent_to_review'] += int(review)
        counts[state + '_kept_build'] += int(not review)
    print(json.dumps({"counts": dict(counts), "decisions": decisions}, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
