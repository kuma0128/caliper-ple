"""Sealed synthetic transfer check on fictional construction-administration files.

Usage: python checks/transfer_check.py [alternative_module.py]   (A = ../docket.py, B = the alternative)
Success at k: every planted proof (statement through its answer) is visible in a top-k excerpt at its own locator.
"""
import importlib.util
import random
import re
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

SEED, PER_FAMILY, BUDGET = "transfer-check-1", 54, 8.0
BLOCKS = ["Heron House", "Tansy Court", "Larch Wing", "Quayle Annex", "Ember Hall", "Mossgate Pavilion"]
ELEMENTS = ["internal joinery", "corridor flooring", "roof glazing", "reception counter", "acoustic ceiling",
            "entrance signage", "cycle shelter", "courtyard paving", "toilet partitions", "window blinds"]
FIRMS = ["Pellow & Dray", "Cindermoor Ltd", "Oakhanger Interiors", "Brightwell & Sons", "Tolver Partners"]
ITEMS = ["skirting board", "door leaf", "wall tile", "notice board", "coat rail", "display shelf"]
ROOMS = ["print room", "staff kitchen", "post room", "quiet study", "archive store", "music room"]
SHADES = ["Sorrel", "Pewter", "Saffron", "Juniper", "Russet", "Cobalt", "Oatmeal", "Damson"]
LOCATORS = ["p. {}", "Register!R{}", "file-note.docx para {}", "Vol-2/sheet-{:03d}"]
STOP = set("a an and are at be by did do does for from has have how if in is it its of on or that the this to "
           "was we what when which who why will with".split())
FILLER = [
    "The {e} package for {b} was discussed without a decision.", "{f} confirmed that their site contact is unchanged.",
    "The register for {b} will be reviewed at the next meeting.", "Attendance was recorded and apologies were noted.",
    "Photographs of the {e} were filed with the weekly report.", "{f} asked for a clearer copy of the {b} layout.",
    "The administrator thanked all parties for their replies.", "No further comments were received on the {e} samples.",
    "A query about the {e} was passed to {f} for information.", "Access to {b} is described in the site rules.",
    "The programme for {b} was tabled for separate discussion.", "{f} is to label future {e} deliveries by package."]
INDEX_PAGE = ("Project file index. Buildings: " + "; ".join(BLOCKS) + ". Packages: " + "; ".join(ELEMENTS)
              + ". Rooms: " + "; ".join(ROOMS) + ". Scheduled items: " + "; ".join(ITEMS) + ".")
FACTS = [  # (question part, statement)
    ("how large is the provisional sum", "The provisional sum for the {e} at {b} is {sum}."),
    ("how long is the defects period", "The defects period for the {e} at {b} runs for {weeks}."),
    ("when was the order placed", "The order for the {e} at {b} was placed on {date}."),
    ("which sample was approved", "The approved sample for the {e} at {b} is {shade}.")]
CLAUSES = [  # (everyday question, contract clause answering it, sibling clause sharing its vocabulary)
    ("How long does the builder have to tell the administrator about a delay?",
     "The Contractor shall notify the Contract Administrator of any delay within {days} of becoming aware of it.",
     "The Contract Administrator shall acknowledge each delay notice within {days} of receipt."),
    ("When does the client have to pay once an invoice has been certified?",
     "The Employer shall pay each certified invoice no later than {days} after the certificate date.",
     "An invoice that has not been certified is returned within {days}; the Employer need not pay it meanwhile."),
    ("How much money is kept back from each payment until the job is finished?",
     "Retention of {pct} is deducted from each interim payment until practical completion.",
     "Interest of {pct} is added to each late payment until it is settled."),
    ("What is the most in total we could be charged for finishing late?",
     "Damages for late completion accrue weekly and are capped at {sum} in total.",
     "Late deliveries are charged to the supplier at {sum} in total."),
    ("How long after handover can the client still report faults?",
     "The Employer may report defects for a period of {weeks} following handover.",
     "The handover report is issued by the Employer in draft, for comment within {days}."),
    ("What value of change can the site manager approve without asking the client?",
     "The site manager may instruct variations up to a value of {sum} without reference to the Employer.",
     "Variations above the site manager's value limit are priced within {days} without prejudice to either party.")]

class Pool:
    """Values that never repeat within one file, so no distractor can state the answer."""
    def __init__(self, rng):
        self.rng, self.used = rng, set()
        self.form = rng.choice(["%d %B %Y", "%Y-%m-%d", "%d/%m/%Y"])

    def get(self, kind):
        r = self.rng
        while True:
            value = {"days": f"{r.randint(11, 60)} working days", "weeks": f"{r.randint(11, 60)} weeks",
                     "pct": f"{r.randint(1, 9)}.{r.randint(1, 9)} per cent",
                     "sum": f"£{r.randint(11, 98)},{r.randint(100, 999)}",
                     "rate": f"£{r.randint(11, 98)}.{r.randint(10, 99)}",
                     "shade": f"{r.choice(SHADES)} {r.randint(10, 99)}",
                     "date": (date(2032, 1, 1) + timedelta(r.randrange(366))).strftime(self.form)}[kind]
            if value not in self.used:
                self.used.add(value)
                return value

def norm(text):
    return " ".join(text.casefold().split())

def words(text):
    return set(re.findall(r"[a-z0-9]+", text.casefold()))

def slot(rng, template):
    return template.format(e=rng.choice(ELEMENTS), b=rng.choice(BLOCKS), f=rng.choice(FIRMS))

def pad(rng, core):
    """Bury a statement in neutral prose; evidence and distractors share one length distribution."""
    most = rng.choice((1, 3, 9))
    before, after = ([slot(rng, rng.choice(FILLER)) for _ in range(rng.randint(0, most))] for _ in range(2))
    return rng.choice((" ", "\n")).join(before + [core] + after)

def state(pool, template, **where):
    """One passage making one claim with a fresh value: (passage, statement, value)."""
    kind = re.search(r"\{(days|weeks|pct|sum|shade|date)\}", template)[1]
    value = pool.get(kind)
    core = template.format(**{kind: value}, **where)
    return pad(pool.rng, core), core, value

# Each family returns (question, notes, needed); the first `needed` notes are the evidence, the rest distractors.
def revision(pool, index):
    rng, last = pool.rng, pool.rng.randint(2, 4)
    (e, e2), (b, b2) = rng.sample(ELEMENTS, 2), rng.sample(BLOCKS, 2)
    first = "Original programme issued {on}: completion of the {e} at {b} is set for {date}."
    later = ("Programme revision {k} issued {on}: completion of the {e} at {b} moves to {date}, "
             "replacing the date given before.")
    target, *others = [[state(pool, later if k else first, k=k, e=el, b=bl,
                              on=date(2031, 2 * k + 1, rng.randint(1, 28)).strftime(pool.form))
                        for k in range(last + 1)] for el, bl in ((e, b), (e2, b), (e, b2))]
    declined = state(pool, "{f} asked for completion of the {e} at {b} to move to {date}; the request was declined.",
                     f=rng.choice(FIRMS), e=e, b=b)
    pick, question = last, f"After all programme revisions, what completion date now applies to the {e} at {b}?"
    if index % 2:
        pick = rng.randint(1, last)
        question = f"What completion date did programme revision {pick} set for the {e} at {b}?"
    return question, [target.pop(pick), *target, *sum(others, []), declined], 1

def table(pool, index):
    rng, paged, blocks = pool.rng, index % 2 == 0, pool.rng.sample(BLOCKS, 4)
    cells = rng.sample([(i, r) for i in ITEMS for r in ROOMS], 15)
    b, (item, room), golds = blocks[0], cells[0], []
    decoys = [(f"Rates for {b} were checked against the tender and entered in the schedule.",)]
    for block in blocks:
        lines = []
        for i, r in rng.sample(cells, len(cells)):
            rate, place = pool.get("rate"), "" if paged else f"{block} | "
            line = f"{rng.choice('ABCD')}{rng.randint(100, 999)} | {place}{i} | {r} | {rate} | {rng.choice(FIRMS)}"
            lines.append(((block, i, r) == (b, item, room), line, rate))
        title = f"Schedule of rates for {block}\nRef | Item | Room | Rate | Firm\n" if paged else ""
        for group in [lines] if paged else [[entry] for entry in lines]:
            text, hits = title + "\n".join(line for _, line, _ in group), [entry for entry in group if entry[0]]
            golds += [(text, line, rate) for _, line, rate in hits]
            decoys += [] if hits else [(text,)]
    question = rng.choice([f"What rate is scheduled for the {item} in the {room} at {b}?",
                           f"How much was priced for a {item} in the {b} {room}?"])
    return question, golds + decoys, 1

def identifier(pool, index):
    rng, e, b = pool.rng, pool.rng.choice(ELEMENTS), pool.rng.choice(BLOCKS)
    kind, other = rng.sample(["RFI", "CVI", "TQ", "SI"], 2)
    x, y, z = rng.sample("123456789", 3)
    num = f"0{x}{y}{z}"
    refs = [f"{kind}-{n}" for n in (num, f"0{x}{z}{y}", f"1{x}{y}{z}", f"{x}{y}{z}0", f"{num}A")] + [f"{other}-{num}"]
    notes = [state(pool, "Reply to {ref}: the finish for the {e} at {b} is {shade}.", ref=ref, e=e, b=b)
             for ref in refs]
    logged = pad(rng, f"{refs[0]} about the {e} at {b} was logged; its reply is filed separately.")
    asked = (refs[0], f"{kind} {num}", f"{kind} no. {num}", f"{kind} {num[1:]}")[index % 4]
    question = rng.choice([f"What finish did the reply to {asked} give for the {e} at {b}?",
                           f"In the answer to {asked}, which finish was chosen for the {b} {e}?"])
    return question, [*notes, (logged,)], 1

def minutes(pool, index):
    rng, blocks = pool.rng, pool.rng.sample(BLOCKS, 3)
    pairs = [(el, bl) for el in rng.sample(ELEMENTS, 4) for bl in blocks]
    rng.shuffle(pairs)
    (e, b), notes = pairs[0], []
    actions = [state(pool, "{f} agreed to send the revised {e} sample for {b} by {date}.",
                     f=rng.choice(FIRMS), e=el, b=bl) for el, bl in pairs]
    for k in range(0, len(actions), 3):
        lines = [core for _, core, _ in actions[k:k + 3]]
        lines += [slot(rng, rng.choice(FILLER)) for _ in range(rng.randint(14, 30))]
        rng.shuffle(lines)
        held = date(2031, rng.randint(1, 12), rng.randint(1, 28)).strftime(pool.form)
        notes.append((f"Minutes of coordination meeting held {held}\n" + " ".join(lines), *actions[k][1:]))
    shown = pad(rng, f"The revised {e} sample for {b} will be displayed in the site office once received.")
    question = rng.choice([f"Which firm agreed to send the revised {e} sample for {b}, and by what date?",
                           f"Who is sending the revised sample of the {e} for {b}, and when is it due?"])
    return question, [*notes, (shown,)], 1

def multipart(pool, index):
    rng = pool.rng
    (e, e2), (b, b2) = rng.sample(ELEMENTS, 2), rng.sample(BLOCKS, 2)
    one, two, spare = rng.sample(FACTS, 3)
    notes = [state(pool, fact[1], e=e, b=b) for fact in (one, two, spare)]
    notes += [state(pool, fact[1], e=el, b=bl) for fact in (one, two) for el, bl in ((e, b2), (e2, b), (e2, b2))]
    return f"For the {e} at {b}, {one[0]}, and {two[0]}?", notes, 2

def wording(pool, index):
    pick = index % len(CLAUSES)
    notes = [state(pool, text) for _, *pair in CLAUSES for text in pair]
    return CLAUSES[pick][0], [notes.pop(2 * pick), *notes], 1

FAMILIES = [revision, table, identifier, minutes, multipart, wording]

def validate(question, file, truth):
    bags, texts = {loc: words(text) for loc, text in file}, {loc: norm(text) for loc, text in file}
    golds, asked = {loc for loc, _, _ in truth}, words(question) - STOP
    elsewhere = set().union(*(bag for loc, bag in bags.items() if loc not in golds))
    assert len(bags) == len(file) and len(golds) == len(truth) > 0, "locators must be unique"
    for loc, proof, answer in truth:
        assert proof in texts[loc] and answer in proof and len(proof) <= 130, "proof must be planted and short"
        assert sum(answer in text for text in texts.values()) == 1, "answer must occur in one passage only"
        assert answer not in norm(question), "question must not leak the answer"
        assert len(asked & bags[loc]) >= 2, "question must be connected to its evidence"
        assert asked & bags[loc] <= elsewhere, "no single question word may isolate the evidence"

def build(family, index):
    rng = random.Random(f"{SEED}/{family.__name__}/{index}")
    question, notes, needed = family(Pool(rng), index)
    rows = [(text, norm(core.split(": ")[-1].split(answer)[0] + answer), norm(answer))
            for text, core, answer in notes[:needed]] + [(note[0], None, None) for note in notes[needed:]]
    sizes = [rng.randint(1, 6) for _ in range(rng.randint(16, 28))]  # enough to use every filler sentence
    noise = [slot(rng, FILLER[k % len(FILLER)]) for k in range(sum(sizes))]
    rng.shuffle(noise)
    rows += [(" ".join(noise.pop() for _ in range(size)), None, None) for size in sizes]
    rows += [(INDEX_PAGE, None, None)] if index % 3 == 0 else []
    rng.shuffle(rows)
    style, start = rng.choice(LOCATORS), rng.randint(1, 60)
    file = [(style.format(start + k), text) for k, (text, _, _) in enumerate(rows)]
    truth = [(file[k][0], proof, answer) for k, (_, proof, answer) in enumerate(rows) if proof]
    validate(question, file, truth)
    return family.__name__, question, file, truth

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def score(mod, question, file, truth):
    query = Counter(mod.tokens(question))
    _, hits, _ = mod.collect_rows(list(file), query, time.monotonic() + BUDGET, mod.tokens)
    seen = [(hit[0], norm(hit[1])) for hit in hits[:7]]
    return [all(any(loc == at and proof in text for at, text in seen[:k]) for loc, proof, _ in truth) for k in (2, 7)]

def main():
    sys.dont_write_bytecode = True
    paths = [Path(__file__).resolve().parent.parent / "docket.py", *(Path(arg).resolve() for arg in sys.argv[1:2])]
    mods = [load(path, f"transfer_candidate_{k}") for k, path in enumerate(paths)]
    trials = [build(family, index) for family in FAMILIES for index in range(PER_FAMILY)]
    results, seconds = [], [0.0] * len(mods)
    for name, *trial in trials:
        row = []
        for k, mod in enumerate(mods):
            began = time.perf_counter()
            try:
                row.append(score(mod, *trial))
            except Exception as error:  # a crash is reported and counts as a miss for that model
                print(f"{'AB'[k]} crashed in {name}: {error!a}")
                row.append([False, False])
            seconds[k] += time.perf_counter() - began
        results.append((name, row))
    print(*(f"{'AB'[k]} = {path} ({seconds[k]:.2f}s)" for k, path in enumerate(paths)), sep="\n")
    for name in [*(family.__name__ for family in FAMILIES), "ALL"]:
        rows = [row for label, row in results if name in (label, "ALL")]
        cells = [f"{'AB'[k]}@{(2, 7)[d]} {sum(row[k][d] for row in rows) / len(rows):6.1%}"
                 for k in range(len(mods)) for d in (0, 1)]
        for d in (0, 1) if len(mods) == 2 else ():
            pairs = Counter((row[0][d], row[1][d]) for row in rows)
            cells.append(f"B wins/losses@{(2, 7)[d]} {pairs[False, True]}/{pairs[True, False]}")
        print(f"{name:<11}n={len(rows):<4}", *cells, sep="  ")

if __name__ == "__main__":
    main()
