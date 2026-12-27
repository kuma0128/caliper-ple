# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Synthetic challenge for docket.collect_rows: quality is printed, only contracts are asserted.
Usage: python checks/blind_check.py [OLD_MODULE.py [CURRENT_MODULE.py]]   (current defaults to ../docket.py)"""
import math, random, re, sys, time
from collections import Counter
from pathlib import Path
from types import ModuleType

SEED, TRIALS, BUDGET, SPLIT = 20261227, 60, 5.0, r"\n| ~ "
BACKGROUND = """Access platforms shall be inspected every {0} days and tagged by the scaffold supervisor.
Paint system {2} has a dry film thickness of {0} microns. ~ Valve {2} is normally closed; maximum pressure {0} kPa.
All dimensions are in millimetres unless noted otherwise. ~ Delivery of item {2} slipped by {0} days at the port.
Trench backfill was compacted in {0} mm layers and tested at {1} locations. ~ Lobby {0} has a stone floor finish.
The contractor shall submit samples of sealant and gasket for approval. ~ Lighting circuit {2} serves {1} luminaires.
Revision cloud on sheet {2} covers door swings only. ~ Survey station {2} closing error is {0} mm over {1} m."""

# name: (chance a row is long, tag prefix, number range, pools "slot=x,y;...", text). Q = brief, E = evidence with
# the scored phrase in [], all else = traps. {a}-{h} are distinct numbers; {x2} is a different draw from pool x.
FAMILIES = {
"revision": (.4, "P", (21, 480), "item=chilled water pump,booster set,dosing skid;qty=flow:L/s,head:kPa,power:kW", """
Q Size the cable for {item} {t}. Confirm its {qty} in {qty_u} at the latest revision.
Q Size the cable for {item} {t} using its {qty} from the governing issue, not an earlier one.
E Rev {r2}, issued for construction: [{t} {qty} is {a} {qty_u}]. ~ E Rev {r2} replaces {r1}; [{t} now set at {a} {qty_u}].
E Superseded {qty} of {b} {qty_u} is void; [{t} to be ordered at {a} {qty_u}]. ~ Rev {r0}: {item} {t}, {qty} {c} {qty_u}.
Superseded Rev {r1}: {item} {t}, {qty} {b} {qty_u}. ~ Legacy schedule lists {t} {item}, {qty} {c} {qty_u}.
{item} {t}: confirm {qty} at the latest revision and size the cable. ~ Cable for {item} {t} is {d} m long.
Rev {r2}, issued for construction: {t2} {qty} is {e} {qty_u}."""),
"long_spec": (1., "X", (35, 900, 5), "sys=fire damper,expansion joint,pipe sleeve;loc=plant room,pump hall,roof void;"
              "att=clearance,support spacing,edge distance", """
Q Check the {sys} {att} in the {loc} against the specification and report any local deviation.
E In the {loc} the {sys} [{att} is relaxed to {a} mm] at beams.
In the {loc2} the {sys} {att} is relaxed to {c} mm at beams. ~ In the {loc} the {sys2} {att} is relaxed to {d} mm at beams.
{sys} {att} shall be {b} mm maximum unless a local deviation is stated. ~ Check {sys} {att} in the {loc} and report.
Any local deviation from the specification for {sys} {att} is logged by the clerk of works."""),
"schedule": (.15, "AHU", (640, 9800, 10), "kind=air handling unit,supply unit,heat recovery unit", """
Q Slab loading check: give the operating weight of {kind} {t} from the equipment schedule.
E {alt} | {kind} | 400 V | [{a} kg operating] | duty
{t}A | {kind} | 400 V | {b} kg operating | duty ~ {t2} | {kind} | 400 V | {c} kg operating | duty
{t}0 | {kind} | 400 V | {d} kg operating | duty ~ {t3} | {kind} | 400 V | {e} kg operating | standby
Tag | Type | Supply | Operating weight | Remarks ~ {t} | {kind} | crated weight {f} kg, shipping only
Slab loading check for {kind} {t} takes the operating weight from the equipment schedule."""),
"exclusion": (.45, "X", (12, 900), "work=fire stopping,making good,crane hire,temporary power;"
              "pack=mechanical package,facade package,drainage package", """
Q Who carries {work}? Check whether the {pack} price covers it, or has an exclusion, when comparing tenders.
E Clarification: [{work} is by others, outside the {pack}]. ~ E [The {pack} leaves {work} with the main contractor].
{work} rate {a} per item, {b} items measured, for comparing tenders. ~ The {pack2} price covers {work} to {c} openings.
The {pack} price covers {work2} up to {d} hours. ~ Exclusion, {pack2}: {work2} and weekend working.
Tender query {e}: who carries {work} in the {pack}? Reply awaited. ~ {pack} programme is {f} days, then {work}."""),
"drawing_note": (.3, "S", (75, 425, 25), "mem=baseplate,portal haunch,parapet post;fix=resin anchors,shear studs;"
                 "no=3,4,5,6,7,8;cnt=2,4,6,8,10;dia=12,16,20,24,30", """
Q On drawing {t} find the {fix} requirement for the {mem} connection.
E NOTE {no}: {mem} - [{cnt} No. M{dia} {fix} at {a} crs]. ~ E {t} NOTE {no}: {mem} - [{cnt} No. M{dia} {fix} at {a} crs].
{t} | {mem} connection details | drawing status C ~ {fix} for the {mem} connection: see notes on drawing {t}.
NOTE {no2}: {mem2} - {cnt2} No. M{dia} {fix} at {b} crs. ~ NOTE {no3}: {mem3} - {cnt} No. M{dia2} {fix} at {c} crs.
{t2} NOTE {no}: {mem} - {cnt3} No. M{dia3} {fix} at {d} crs. ~ Pull-out requirement for {fix}: test each {mem}."""),
"takeoff": (.2, "X", (10**5, 10**8), "el=columns,upstand beams,raft slab;lv=basement,ground floor,level 2,level 3;"
            "zn=north wing,east wing,zone A,zone B;mt=rebar,mesh reinforcement,structural steel", """
Q Extract the {mt} quantity for {el} at {lv}, {zn}, from the bill for the carbon estimate.
E Bill: {el}, {lv}, {zn}, [{mt}, {a} kg net]
Bill: {el2}, {lv}, {zn}, {mt}, {b} kg net ~ Bill: {el}, {lv2}, {zn}, {mt}, {c} kg net
Bill: {el}, {lv}, {zn2}, {mt}, {d} kg net ~ Bill: {el}, {lv}, {zn}, {mt2}, {e} kg net
Bill: {el2}, {lv2}, {zn}, {mt}, {f} kg net ~ Bill: {el}, {lv3}, {zn2}, {mt}, {g} kg net
{mt} for {el}, whole building, bill quantity {h} kg gross. ~ Carbon estimate: apply factor to {mt} for {el} at {lv}."""),
"rfi_reply": (.45, "RFI", (8, 260), "part=gusset plate:thickness,kerb upstand:height;doc=fabrication model,site plan", """
Q Resolve {t}: what {part_u} was agreed for the {part}, and does it change the {doc}?
E {t} reply: [go with {a} mm], as the engineer's mark-up. ~ E Response to {t} - [go with {a} mm] and close out.
{t} question: what {part_u} applies to the {part}, and does it change the {doc}? We propose {b} mm.
{t} chased; {part} {part_u} not yet agreed, {doc} on hold. ~ {doc} at tender: {part} {part_u} {c} mm.
{t2} reply: go with {d} mm, as the engineer's mark-up. ~ Minutes: {part} {part_u} discussed, {doc} follows {t}.""")}


def make_trial(name, t):
    r = random.Random(f"{SEED}:{name}:{t}")
    p_long, tag, span, pools, text = FAMILIES[name]
    n, k = r.randint(211, 889), r.randint(0, 5)
    slot = dict(t=f"{tag}-{n}", t2=f"{tag}-{n + 1}", t3=f"{tag}-{n + 10}", alt=tag + r.choice(("-", "", ".", " ")) + str(n))
    slot |= zip(("r0", "r1", "r2", *"abcdefgh"), [*"ABCDEFGH"[k:k + 3], *map("{:,}".format, r.sample(range(*span), 8))])
    for key, items in (pool.split("=") for pool in pools.split(";")):
        for j, item in enumerate(r.sample(items.split(","), items.count(",") + 1)):
            full = key + (str(j + 1) if j else "")
            slot[full], _, slot[full + "_u"] = item.partition(":")
    lines = re.split(SPLIT, text.strip().format(**slot))
    brief, marked = (r.choice([x[2:] for x in lines if x.startswith(mark)]) for mark in ("Q ", "E "))
    phrase, evidence = re.search(r"\[(.+)\]", marked)[1], re.sub(r"[\[\]]", "", marked)
    traps = [x for x in lines if x[:2] not in ("Q ", "E ") and phrase not in x]
    filler = lambda: r.choice(re.split(SPLIT, BACKGROUND)).format(
        r.randint(2, 980), r.randint(2, 980), f"{r.choice('BCEFHKTV')}-{r.randint(101, 989)}")

    def lay_out(core):  # the same length and position rules apply to evidence, traps and background
        parts, goal = [core], r.randint(250, 1450) if r.random() < p_long else 0
        while len(" ".join(parts)) < goal:
            parts.insert(r.randint(0, len(parts)), r.choice(traps) if r.random() < .15 else filler())
        return " ".join(parts)
    kept =r.sample(traps, r.randint(len(traps) // 2 + 1, len(traps)))
    kept += r.choices(kept, k=r.randint(0, 2))
    kept += [filler() for _ in range(r.randint(15, 45) - 1 - len(kept))]
    rows = [lay_out(core) for core in [evidence, *kept]]
    order = r.sample(range(len(rows)), len(rows))
    style = r.choice(("p{0} (72,{1})", "Schedule!{1}", "par{1}", "line {1}", "t2 r{1}"))
    stream = [(style.format(i // 8 + 1, 40 + 9 * i), re.sub(" ", lambda m: r.choice(" " * 19 + "\n"), rows[j]))
              for i, j in enumerate(order)]
    assert 15 <= len(rows) <= 45 and max(map(len, rows)) <= 1600 and sum(phrase in x for x in rows) == 1
    place = "short row" if len(rows[0]) < 250 else "long, " + ("late" if rows[0].index(phrase) >= 250 else "early")
    return place, (brief, stream, stream[order.index(0)][0], phrase)


def run(mod, brief, stream, truth, phrase):
    source = {loc: " ".join(raw.split()) for loc, raw in stream}
    query = Counter(mod.tokens(brief))
    before, began = query.copy(), time.monotonic()
    first, hits, counts = mod.collect_rows(iter(stream), query, began + BUDGET, mod.tokens)
    took = time.monotonic() - began
    assert isinstance(first, str) and isinstance(counts, dict) and query == before and took < BUDGET
    assert len(hits) <= 7 and all(clip.strip() and " ".join(clip.split()) in source[loc] for loc, clip in hits)
    assert mod.collect_rows(iter(stream), query, time.monotonic() + BUDGET, mod.tokens)[1] == hits, "unstable"
    ranks = [i for i, (loc, clip) in enumerate(hits, 1) if loc == truth and phrase in " ".join(clip.split())]
    return min(ranks, default=99), not ranks and truth in dict(hits), sum(len(clip) for _, clip in hits[:2]), took


def report(label, pairs):
    line = f"{label:13}{len(pairs):4}"
    for k in (2, 7) if pairs else ():
        flags = [[side[0] <= k for side in pair] for pair in pairs]
        line += f" | top{k}" + "".join(f" {sum(col) / len(pairs):6.1%}" for col in zip(*flags))
        if len(flags[0]) == 2:
            win, loss = flags.count([True, False]), flags.count([False, True])
            tail = sum(math.comb(win + loss, i) for i in range(min(win, loss) + 1)) / 2 ** (win + loss)
            line += f" {win:3}W {loss:3}L" + (f" p={min(1, 2 * tail):.4f}" if label == "ALL" else "")
    print(line)


def load(path, name):
    mod = sys.modules[name] = ModuleType(name)
    mod.__file__ = str(path)
    exec(compile(Path(path).read_text(encoding="utf-8-sig"), str(path), "exec"), mod.__dict__)
    return mod


def main():
    old, current = (sys.argv[1:] + [None, None])[:2]
    current = current or Path(__file__).resolve().parents[1] / "docket.py"
    mods = [load(current, "docket_current")] + ([load(old, "docket_old")] if old else [])
    began, results = time.monotonic(), []
    for name in FAMILIES:
        for place, trial in (make_trial(name, t) for t in range(TRIALS)):
            results.append((name, place, [run(mod, *trial) for mod in mods]))
    print(f"seed {SEED}; columns: current" + (", old, current wins/losses (p: exact sign test)" if old else ""))
    for label in [*FAMILIES, "short row", "long, early", "long, late", "ALL"]:
        report(label, [pair for name, place, pair in results if label in (name, place, "ALL")])
    for i, label in enumerate(("current", "old")[:len(mods)]):
        _, cut, chars, took = zip(*(pair[i] for *_, pair in results))
        print(f"{label}: right row but phrase cut off {sum(cut)}; mean top-2 text {sum(chars) / len(chars):.0f} chars;"
              f" slowest call {max(took) * 1000:.0f} ms")
    print(f"contracts held on {len(results)} trials in {time.monotonic() - began:.1f}s")


if __name__ == "__main__":
    main()
