"""Exploratory query split. No model runs and no changes to either ranker.

This uses the known template boundary to approximate correct decomposition.
It is not a test of the model's ability to identify the two questions.
"""
from collections import Counter
from pathlib import Path
import math
import sys
import time

sys.path.insert(0, str(Path.cwd() / "checks"))
from transfer_check import build, FAMILIES, PER_FAMILY, load, norm, BUDGET


def follow(module, question, file, initial=False):
    terms = Counter(module.tokens(question))
    if initial:
        terms = Counter({s: 1 + math.log(min(v, 10)+.5) for s, v in terms.most_common(115)})
    _, hits, _ = module.collect_rows(list(file), terms, time.monotonic()+BUDGET, module.tokens)
    return [(location, norm(passage)) for location, passage in hits]


def covered(answer, hits):
    return all(any(loc == site and proof in text for site, text in hits)
               for loc, proof, _ in answer)


def compare(module):
    summary = Counter()
    family = Counter()
    for group in FAMILIES:
        for j in range(PER_FAMILY):
            label, query, source, correct = build(group, j)
            once = follow(module, query, source)
            first = follow(module, query, source, initial=True)
            for name, hits in (("lookup", once), ("index_weights", first)):
                for k in (2, 7):
                    summary[name+str(k)] += int(covered(correct, hits[:k]))
            if label != "multipart":
                continue
            prefix, requests = query.split(", ", 1)
            parts = requests.rstrip("?").split(", and ")
            assert len(parts) == len(correct) == 2
            both = [follow(module, prefix+", "+p+"?", source) for p in parts]
            summary["multipart"] += 1
            for name, hits in [("joint", once[:2]), ("split_one", both[0][:1]+both[1][:1]),
                               ("split_two", both[0][:2]+both[1][:2]), ("joint_four", once[:4])]:
                family[name] += int(covered(correct, hits))
    assert summary['multipart']==PER_FAMILY
    print(dict(summary), dict(family))


if __name__=="__main__":
    compare(load(Path.cwd()/"docket.py", "current"))
    if len(sys.argv)==2:
        compare(load(Path(sys.argv[1]), "previous"))
