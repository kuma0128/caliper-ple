# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Build a bounded source notebook for the larger model's code-only turns."""
from collections import Counter
import math

import docket

GAP = "\n[... omitted ...]\n"


def ends(text, limit, marker=GAP):
    if len(text) <= limit:
        return text
    n = max(0, limit - len(marker))
    h = n // 2
    return (text[:h] + marker + text[len(text)-(n-h):])[:limit]


def passages(text, limit, terms):
    """Reserve both ends. Spend the middle on distinct hits from the brief.

    Select disjoint spans and restore their source order. Omission markers
    never join two fragments in a way that looks like a source record.
    """
    if len(text) <= limit:
        return text
    if limit < 2700 or not terms:
        return ends(text, limit)
    front, tail = min(1850, limit//6), min(8500, limit//3)
    a, b = front, len(text) - tail
    width = min(1450, (limit - front - tail)//3)
    # Prefer complete source lines even when a register row straddles a cut.
    def boundary(i):
        newline = text.rfind("\n", max(0, i-min(130, width//4)), i)
        return newline+1 if newline >= 0 else i
    cuts = [boundary(i) for i in range(a, b, width)] + [boundary(b)]
    a, b = cuts[0], cuts[-1]
    blocks = [(i,j) for i,j in zip(cuts,cuts[1:]) if j > i]
    hits = [set(docket.tokens(text[i:j])) & terms for i, j in blocks]
    freq = Counter(t for row in hits for t in row)
    weights = {t: (2.5 if any(c.isdigit() for c in t) else 1.) / math.sqrt(n)
               for t, n in freq.items()}
    room = limit - a - (len(text)-b) - len(GAP)
    kept = [(0, a), (b, len(text))]
    remaining = set(range(len(blocks)))
    seen = Counter()
    while room > len(GAP) and remaining:
        def value(k):
            return (sum(weights[w] / (1 + seen[w]) for w in sorted(hits[k])), k)
        idx = max(remaining, key=value)
        remaining.remove(idx)
        i, j = blocks[idx]
        if j - i + len(GAP) > room:
            continue
        kept.append((i, j))
        seen.update(hits[idx])
        room -= j - i + len(GAP)
    parts = []
    end = 0
    for i, j in sorted(kept):
        if i > end:
            parts.append(GAP)
        parts.append(text[i:j])
        end = j
    return "".join(parts)


def notebook(bench, messages, instruction, prompt):
    """Include only visible observations and function calls, never model internals."""
    available = max(13500, 118000-len(instruction)-len(prompt))
    terms = set(docket.tokens(instruction))
    combined = []
    for m in messages[2:]:
        role = m["role"]
        if role == "assistant":
            evidence = "\n".join(
                c["function"].get("name", "") + " "
                + ends(str(c["function"].get("arguments", "")), 1800)
                for c in m.get("tool_calls") or () if "function" in c)
        else:
            evidence = m.get("content")
        if isinstance(evidence, str) and evidence:
            combined.append(role+" | "+passages(evidence, 12500, terms))
    timeline = "\n\n".join(combined)
    baseline = bench.sources[:min(12200, available//6)]
    if bench.previous:
        baseline += ("\nMOST RECENT PARSED BUILD ("+bench.previous_path+
                     ", may have failed at runtime):\n" +
                     ends(bench.previous, min(60000, available//2),
                          "\n# ... omitted; read saved build before patching ...\n"))
    backup = "\n\n".join(x for x in bench.material if x[-120:] not in timeline)
    if backup:
        baseline += "\nEARLIER SOURCE OBSERVATIONS:\n" + passages(backup, available//8, terms)
    budget = available - len(baseline)
    return baseline, passages(timeline, budget, terms)
