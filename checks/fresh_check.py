"""Paired retrieval check for docket.collect_rows on fictional project records.

Usage: python checks/fresh_check.py [path/to/old_docket.py]
Scores are only reported; assertions cover trial validity and safety contracts.
"""
import re
import sys
import time
from collections import Counter, defaultdict
from importlib import machinery, util
from pathlib import Path
from random import Random

sys.dont_write_bytecode = True
PER_FAMILY, SHAPES = 48, ("terse", "full", "compound")
PLACES = ("Harrow Lane", "Eastgate", "Mill Street", "Quarry Road", "Penfold Yard", "Tannery Row", "Orchard Rise", "Weir Bank")
PEOPLE = ("Okafor", "Lindqvist", "Marchetti", "Devi", "Penrose", "Haddad", "Novak", "Sato")
FIRMS = ("Brackwater", "Tolland Civil", "Merrow & Pike", "Osprey Grouting", "Calder Lifts", "Linwood Fencing")
DAYS = [f"{d} {m}" for m in ("March", "April", "May", "June") for d in range(10, 29)]
LOCATORS = ("line {n}", "Register!{n}", "p{p} (72,{q}0)", "par{n}", "t{p} r{q}")
BOILER = ("Drawings issued for comment carry no authority on site and must not be used to order, set out or build.",
          "Where two documents disagree, stop and ask the document controller which of them is in force.",
          "Rain set in from mid-afternoon and the lower compound was closed for an hour while the pumps caught up.",
          "Visitors sign in at the gatehouse, and any delivery after four o'clock needs a day's warning.",
          "Quantities quoted here are for information and will be measured again when the work is complete.")
CONTROL = ("Lantern bracket QX-{n} is kept in the vermilion cabinet.", ("QX-{n}", "vermilion"), "Where is lantern bracket QX-{n} kept?")
# Slots: a/b places, x subject, v value, e second outcome, st (live, stale) status. p = proofs for the first and second answers.
FAMILIES = {
    "survey": dict(id="{k}-{n}", k=("CP", "TBM", "STN"), x=("brass plug", "steel pin"), v=[f"{v / 1000:.3f}" for v in range(10000, 96000, 7)],
        st=("second adjustment", "first adjustment, plug since disturbed"), p=(("{id}", "{v}"), ("{b}", "{who}")),
        first="Mark={id}|Type={x}|Location={a}|Reduced level={v}|Note={st}",
        second="To reach the mark at {b}, collect the gate key from {who}; keep the tripod off the paving.",
        talk="The crew checks reduced levels of control marks around {a} before setting out; use the latest adjustment, not the field book.",
        asks=("{id} RL after second adjustment", "The crew is at {a} tomorrow. Which reduced level applies to control mark {id}, going by "
              "the latest adjustment?", "Give the adjusted level for {id}, and say who has the key for the mark at {b}.")),
    "utilities": dict(id="UC/{n}", x=("450 mm trunk sewer", "medium-pressure gas main", "33 kV cable pair", "fibre duct bank"),
        v=("600 mm", "900 mm", "1.2 m", "1.5 m", "2.0 m"), e=("not permitted", "allowed on spreader mats only", "held until CCTV is seen"),
        st=("past that line the trench is opened by hand", "draft figure, never issued"), p=(("{x}", "{a}", "{v}"), ("{b}", "{e}")),
        first="Machine digging stops {v} short of the {x} at {a}; {st}.", second="Ref={id}|Place={b}|Request=crane over chamber|Reply={e}",
        talk="Before asking how close an excavator can work to the {x}, tell its owner the street, machine size and hand digging plan.",
        asks=("{a} {x} machine dig limit", "How close to the {x} at {a} can the excavator work before we must switch to hand digging?",
              "How near the {x} at {a} may we dig by machine, and did the owner let us put the crane over the chamber at {b}?")),
    "materials": dict(id="{m}.{n}", x=("coping", "plinth", "string course", "threshold slab", "culvert headwall"),
        v=("1:3 with NHL 3.5", "1:2.5 with NHL 5", "1:1:6 with white cement", "1:2:9 with CEM II", "two-part epoxy"),
        e=("turned the offer down over colour", "took it for hidden faces only", "wants a sample panel first"),
        st=("current", "revision A text, replaced"), p=(("{x}, {a}", "{v}"), ("{b}", "{e}")),
        first="Clause={id}|Element={x}, {a}|Bedding={v}|Remarks={st}", second="{firm} offered reclaimed stone for {b}. The architect {e}.",
        talk="The mason should mix a trial batch of mortar before starting to bed the {x} at {a}, as the specification calls for.",
        asks=("{x} {a} current bedding", "The mason is about to bed the {x} at {a}. What mortar mix does the specification call for now?",
              "What is the {x} at {a} bedded in now? Also, did the architect accept the replacement stone at {b}?")),
    "approvals": dict(id="SA/2{n}", slip=("SA/2{n}", "SA2{n}", "sa-2{n}"), x=("night lane closure", "Saturday piling", "crane oversail"),
        v=("refused, bus diversion unresolved", "granted with marshals at both ends", "granted for Sundays only", "returned, drawing missing"),
        st=("final", "officer's draft, not sent"), p=(("{id}", "{v}"), ("{b}", "{who}")),
        first="Ref={id}|Applicant={firm2}|Subject={x}, {a}|Outcome={v}|Stage={st}",
        second="The dust and noise statement for {b} was countersigned by {who} on {day}.",
        talk="{firm} hopes the council will say yes to the {x} at {a}. No answer had come when this diary page was written.",
        asks=("{slip} outcome", "Did the council say yes to the {x} at {a}? {firm} needs to know whether to book the crew.",
              "How did application {id} end, and who signed the dust statement for {b}?")),
    "minutes": dict(id="{m}.{n}", x=("retention release", "fluctuation claim", "fencing provisional sum", "advance payment", "daywork uplift"),
        v=[f"£{v:,}" for v in range(11000, 98000, 250)], e=("collateral warranty", "bond", "deed of variation"),
        st=("after a break the two sides settled on", "the opening offer, noted without agreement, was"),
        first="{firm}, {x}: {st} {v}, as read back by the chair.", second="Action={id}|Owner={who}|Task=send signed {e} to {firm2}|Due={day}",
        talk="The final sum agreed with {firm} on the {x} counts only when both sides confirm it in writing.",
        p=(("{firm}", "{x}", "{v}"), ("{who}", "{firm2}", "{day}")), asks=("{firm} {x} settled", "What final sum was agreed with {firm} "
        "on the {x}? Ignore opening offers.", "What did we settle with {firm} on the {x}, and who must send the {e} to {firm2}, by when?")),
    "programming": dict(id="A{n}0", x=("deck pour", "bearing swap", "kerb laying", "culvert lining", "waterproofing"),
        v=[f"{DAYS[j]} to {DAYS[j + g]}" for j in range(60) for g in (4, 8, 13)], st=("forecast", "baseline"),
        e=("the rail possession is confirmed", "the neighbour's wall is propped", "the temporary pump is moved"),
        first="ID={id}|Activity={x} - {a}|Start to finish={v}|Set={st}", second="Work on the {x2} at {b} cannot begin until {e}.",
        talk="When the {x} at {a} is now expected to finish late, the planner tells the foreman; the baseline date is kept for claims.",
        p=(("{id}", "{v}"), ("{b}", "{e}")), asks=("{id} forecast finish", "When is the {x} at {a} now expected to finish? I do not want "
        "the baseline date.", "Give the forecast finish for {id} and explain what is holding up the {x2} at {b}.")),
    "archives": dict(id="{k}/{n}/{m}", k="BDKR", slip=("{k}/{n}/{m}", "{k}{n}/{m}", "{k}-{n}-{m}", "{k} {n} {m}"),
        x=("letterbook", "tithe map", "wages ledger", "drainage plan"), v=[f"Bay {j}, shelf {s}" for j in range(11, 40) for s in "ABCD"],
        e=("may be read but never copied", "may be copied for private study", "stays closed until conserved"),
        st=("since the 1974 move", "before the 1974 move"), p=(("{id}", "{v}"), ("{b}", "{e}")),
        first="Old ref={id}|Item={x}, {a}|Store={v}|Period={st}", second="Under the gift letter, the {x2} from {b} {e}.",
        talk="A reader with an old slip for the {x} of {a} should ask the duty archivist where in the store it is now.",
        asks=("{slip} {x} shelf", "A reader has an old slip marked {slip}. It should be the {x} for {a}. Where in the store is it now?",
              "Which shelf now holds {slip}, the {x}? And can a reader copy the {x2} from {b}?"))}

def draw(r, fam, places, firms, n):
    """Pick one set of names, numbers and outcomes for a family's templates."""
    c = dict(n=n, m=r.randint(11, 39), k=r.choice(fam.get("k", "-")), who=r.choice(PEOPLE), day=r.choice(DAYS), st=fam["st"][0])
    for slots, pool in (("a b c", places), ("firm firm2", firms), ("x x2", fam["x"]), ("v v1 v2 v3", fam["v"]), ("e", fam.get("e", "-"))):
        c |= zip(slots.split(), r.sample(pool, len(slots.split())))
    return c | {"slip": r.choice(fam.get("slip", "-")).format(**c)}

def render(r, spec, style):
    """Lay out 'Label=value|...' as piped, tabbed, quoted or labelled cells; pad prose to varied lengths."""
    if "|" not in spec:
        pad = r.sample(BOILER, r.choice((0, 0, 2, 5)))
        return " ".join(r.sample([spec, *pad], len(pad) + 1))
    cells = [cell.split("=") for cell in spec.split("|")] + [["Comment", r.choice(BOILER)]] * (r.random() < .2)
    return (" | ", "\t", '","', "; ")[style].join(f"{k}: {v}" if style == 3 else v for k, v in cells)

def build(name, i, shape):
    """Return (query, rows, {locator: proofs}); shape 3 is an easy positive control."""
    fam, r, style = FAMILIES[name], Random(f"fresh:{name}:{i}:{shape == 3}"), i // 3 % 4
    fill = lambda template, d: template.format(**d, id=fam["id"].format(**d))
    c = draw(r, fam, PLACES, FIRMS, r.randint(110, 480))
    wrong = ({"v": c["v1"], "st": fam["st"][1]}, {"v": c["v2"], "n": c["n"] + 1, "x": c["x2"]},  # Stale row; neighbouring record;
             {"v": c["v3"], "n": c["n"] + 2, "a": c["c"], "firm": c["firm2"]})  # same subject elsewhere.
    specs = [fill(fam["first"], c | change) for change in ({}, *wrong)] + [fill(fam[key], c) for key in ("second", "talk")]
    proofs, query = fam["p"][:1 + (shape == 2)], (*fam["asks"], CONTROL[2])[shape]
    if shape == 3:
        specs, proofs = [fill(CONTROL[0], c)], CONTROL[1:2]
    texts = [render(r, spec, style) for spec in specs]
    places, firms = [p for p in PLACES if p not in (c["a"], c["b"])], [f for f in FIRMS if f not in (c["firm"], c["firm2"])]
    for _ in range(r.choice((18, 45, 110))):
        other = fill(fam[r.choice(("first", "first", "second"))], draw(r, fam, places, firms, c["n"] + r.randint(3, 400)))
        text = render(r, other, style) if r.random() < .8 else " ".join(r.sample(BOILER, r.randint(1, 3)))
        texts += [text] * (text not in texts)
    r.shuffle(texts)
    texts = [" | ".join(re.findall(r"([A-Z][\w' ]*)=", fam["first"] + fam["second"]))] * (style < 3) + texts  # Sheet heading.
    rows = [(LOCATORS[i % 5].format(n=n, p=n // 30 + 1, q=n % 30 + 1), text) for n, text in enumerate(texts, 1)]
    proofs = [[fill(p, c) for p in group] for group in proofs]
    owners = [[loc for loc, text in rows if all(p in text for p in group)] for group in proofs]
    assert all(len(locs) == 1 for locs in owners), f"ambiguous trial: {name} {i}"
    return fill(query, c), rows, {locs[0]: group for locs, group in zip(owners, proofs)}

def flat(text):
    return " ".join(text.split()).casefold()

def found(hits, answers, k):
    """Every needed locator must be in the top k with all of its proof text visible."""
    shown = {want: flat(" ".join(frag for loc, frag in hits[:k] if loc == want)) for want in answers}
    return all(flat(p) in shown[want] for want, group in answers.items() for p in group)

def contested(query, rows, answers):
    """True when a wrong row shares at least as many query words as the weakest answer row."""
    share = {loc: len({*re.findall(r"\w+", flat(query))} & {*re.findall(r"\w+", flat(text))}) for loc, text in rows}
    return max(v for loc, v in share.items() if loc not in answers) >= min(share[loc] for loc in answers)

def load(path, name):
    spec = util.spec_from_loader(name, machinery.SourceFileLoader(name, str(path)))
    module = sys.modules[name] = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def probe(mod, query, rows, budget=6):
    """Search once; return the hits and any broken safety contracts."""
    source, words, stream, began = {loc: flat(text) for loc, text in rows}, Counter(mod.tokens(query)), iter(rows), time.monotonic()
    try:
        head, hits, _ = mod.collect_rows(stream, words, time.monotonic() + budget, mod.tokens)
        pieces = [(loc, flat(part)) for loc, frag in hits for part in re.split(r"\.{3}|…", frag)]
    except Exception as exc:
        return [], [f"raised {type(exc).__name__}"]
    checks = {"overran deadline": time.monotonic() - began > max(budget, 0) + .5, "changed query": words != Counter(mod.tokens(query)),
              "read all rows after deadline": budget < 0 and next(stream, None) is None, "header is not text": not isinstance(head, str),
              "unknown locator": any(loc not in source for loc, _ in pieces),
              "text not in cited row": any(part not in source.get(loc, part) for loc, part in pieces)}
    return hits, [name for name, broken in checks.items() if broken]

def main():
    mods = {"current": load(Path(__file__).resolve().parents[1] / "docket.py", "docket_current")}
    mods |= {"old": load(Path(p).resolve(), "docket_old") for p in sys.argv[1:2]}
    edges = (("mark", []), ("", [("line 1", "Mark held")]), ("mark", [("line 1", " \t")]), ("mark", [(f"line {n}", "mark") for n in range(20000)], -1))
    broken, tally, hard = {k: Counter(b for case in edges for b in probe(m, *case)[1]) for k, m in mods.items()}, defaultdict(Counter), 0
    for name, i, shape in [(f, i, s) for f in FAMILIES for i, s in [(i, i % 3) for i in range(PER_FAMILY)] + [(0, 3), (1, 3)]]:
        (query, rows, answers), won = build(name, i, shape), {}
        for label, mod in mods.items():
            hits, bad = probe(mod, query, rows)
            broken[label].update(bad + ["unstable result"] * (probe(mod, query, rows)[0] != hits))
            won[label] = [found(hits, answers, k) for k in (2, 7)]
        hard += shape < 3 and contested(query, rows, answers)
        for group in (name, SHAPES[shape], "TOTAL") if shape < 3 else ("controls",):
            tally[group].update(["n"] + [(label, j) for label in mods for j in (0, 1) if won[label][j]])
            tally[group].update(("only", label, j) for label in mods for j in (0, 1) if won[label][j] and not all(w[j] for w in won.values()))
    print(f"{'group':<12}{'n':>4}" + "".join(f"{label + ' top2/top7':>19}" for label in mods) + "   wins-losses top2, top7" * ("old" in mods))
    for group in (*FAMILIES, "TOTAL", *SHAPES, "controls"):
        t = tally[group]
        pairs = [f"{t['only', 'current', j]:>9}-{t['only', 'old', j]:<3}" for j in (0, 1)] if "old" in mods else []
        print(f"{group:<12}{t['n']:>4}" + "".join([f"{t[label, 0]:>14}/{t[label, 1]:<4}" for label in mods] + pairs))
    print(f"{hard} of {tally['TOTAL']['n']} scored trials have a wrong row with as many query words as the weakest answer row.")
    print("safety breaches:", {label: dict(bad) or "none" for label, bad in broken.items()})
    assert not broken["current"], "docket.py broke a safety contract"

if __name__ == "__main__":
    main()
