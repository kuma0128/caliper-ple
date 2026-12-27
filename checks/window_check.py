# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Offline checks on excerpt_window, using synthetic rows only.

    python checks/window_check.py
    python checks/window_check.py --baseline PATH/TO/original_docket.py

With --baseline the same rows go through both versions. A dense index
can win an isolated window. Check the end-to-end two-excerpt result too.
"""
from collections import Counter
from pathlib import Path
import argparse
import importlib.util
import random
import re
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import docket

LIMIT=242
TERMS="pump duty flow head motor power seal valve pressure casing".split()
PROSE=("Install on the concrete plinth and leave clear access for lifting.",
       "Paint finish to match adjoining steelwork in the plant room.",
       "Contractor to confirm anchor positions on site.",
       "Handover notes are kept by the maintenance team.",
       "Insulation is by others and is not shown here.",
       "Local isolation is provided beside the door.")
# Ligatures as PDF extraction leaves them. Folding adds nine characters.
FOLDED=("O\ufb03ce \ufb01le: \ufb01nal \ufb01nish, \ufb02at \ufb01xings, \ufb02ush \ufb01t.",)
KINDS=("plain","prose","header","spam","folded","index")


def filler(rng,size,prose=PROSE):
    out=[]
    while sum(map(len,out))<size:
        out.append("Note %d: %s"%(rng.randrange(100,1000),rng.choice(prose)))
    return " ".join(out)


def make(kind,rng):
    """One normalized row, its query weights and the quantity a reader needs."""
    words=rng.sample(TERMS,6)
    code="P-%d"%rng.randrange(100,1000)
    # Binary fractions: sums are exact, so equality checks are fair.
    weights={w:rng.choice((1.,1.25,1.5,2.)) for w in words}
    weights[docket.split_codes(code)[0]]=rng.choice((2.,2.5,3.))
    mark="%d.%d l/s"%(rng.randrange(10,100),rng.randrange(10))
    brief="Tag %s: %s rated %s."%(code,", ".join(words[:3]),mark)
    record=brief[:-1]+", "+", ".join(words[3:])+"."
    def gap():
        return filler(rng,rng.randrange(250,600))
    if kind=="plain":      # control: no term repeats
        parts=[gap(),brief,filler(rng,rng.randrange(200)),"Fit "+", ".join(words[3:])+".",gap()]
    elif kind=="prose":    # ordinary scattered mentions
        parts=[filler(rng,40)+" The %s next to the %s was checked."%tuple(rng.sample(words,2))
               for _ in range(10)]
        parts.insert(rng.randrange(11),brief)
    elif kind=="header":   # column names first, the full record later
        parts=["Schedule columns: "+", ".join(words[:4])+".",gap(),record,gap()]
    elif kind=="spam":     # one term repeated, on either side of the record
        parts=[record,gap(),(words[0]+" ")*rng.randrange(20,40),gap()]
        if rng.random()<.5:parts.reverse()
    elif kind=="folded":   # no repeats: isolates the offset shift
        parts=[filler(rng,rng.randrange(500,900),FOLDED),record,gap()]
    else:                  # a later word list outscores the useful record
        parts=[brief,gap(),"Index: "+", ".join(words+[code])+".",gap()]
    s=" ".join(" ".join(parts).split())
    assert LIMIT<len(s)<=2000
    return s,weights,mark


def whole_terms(clip,s,weights):
    """Weighted terms uncut by the clip edges, judged by the row tokenizer."""
    a=s.index(clip)        # raises unless the clip is an exact substring
    b=a+len(clip)
    while 0<a<b and s[a-1].isalnum() and s[a].isalnum():a+=1
    while a<b<len(s) and s[b-1].isalnum() and s[b].isalnum():b-=1
    return weights.keys() & set(docket.tokens(s[a:b]))


def best_possible(s,weights):
    """Slow separate answer: try a window at every word start."""
    top=0.
    for m in re.finditer(r"\S+",s):
        end=m.start()+LIMIT
        piece=s[m.start():end]
        if end<len(s) and s[end]!=" ":piece=piece.rsplit(" ",1)[0]
        top=max(top,sum(weights[w] for w in weights.keys() & set(docket.tokens(piece))))
    return top


def cases(modules):
    gap=" ".join(PROSE)
    header=("Pump schedule: duty, flow, head, motor, power, seal. "+gap+
            " Tag P-204: pump duty flow 38.4 l/s, head 21 m, motor power 11 kW, double seal.")
    query=Counter(docket.tokens("pump duty flow head motor power seal P-204"))
    folded=" ".join(FOLDED*12)+" P-204 rated 38.4 l/s. "+gap
    for name,mod in modules:
        _,rows,_=mod.collect_rows([("t1 r2",header)],query,time.monotonic()+5,mod.tokens)
        found="38.4 l/s" in rows[0][1]
        clip,visible=mod.excerpt_window(folded,{"p204":1.},("p204",))
        print("%-9s repeated header shows quantity: %s; ligature row shows claimed code: %s"
              %(name,found,"P-204" in clip))
        if mod is docket:
            assert found and "P-204" in clip and visible==("p204",)
    # Forty mentions of the heaviest term must not beat two distinct terms.
    s="Pump seal 5 mm. "+gap+" "+"flow "*40+gap
    clip,visible=docket.excerpt_window(s,{"pump":1.,"seal":1.,"flow":1.5},("flow","pump","seal"))
    assert "5 mm" in clip and visible==("pump","seal")
    # Same terms twice: the earlier window stays.
    s="Pump seal 5 mm. "+gap+" Pump seal. "+gap
    assert "5 mm" in docket.excerpt_window(s,{"pump":1.,"seal":1.},("pump","seal"))[0]
    # Punctuation, split codes and a folded term, as the row tokenizer sees them.
    s=gap+" Set at T-12bar, (PN-4821A) and \ufb02ow; K-5119, K-5. "+gap
    hit=tuple(sorted({"bar","pn4821a","flow","k511","k5"} & set(docket.tokens(s))))
    assert hit==("bar","flow","k5","pn4821a")
    clip,visible=docket.excerpt_window(s,dict.fromkeys(hit,1.),hit)
    assert clip in s and len(clip)==LIMIT and tuple(sorted(visible))==hit
    # Short rows and rows without hits keep their old results.
    assert docket.excerpt_window("Pump 5 mm",{"pump":1.},("pump",))==("Pump 5 mm",("pump",))
    assert docket.excerpt_window(gap,{},())==(gap[:LIMIT],())
    print("fixed cases OK")


def measure(modules,rows=400):
    print("\ncoverage: query weight in the clip / in the row. quantity: rows showing the")
    print("wanted value. miscounted: rows whose reported terms differ from the clip.")
    for number,kind in enumerate(KINDS):
        rng=random.Random(4100+number)
        total={name:[0.,0,0] for name,_ in modules}
        for i in range(rows):
            s,weights,mark=make(kind,rng)
            hit=tuple(sorted(weights.keys() & set(docket.tokens(s))))
            out={}
            for name,mod in modules:
                clip,visible=mod.excerpt_window(s,weights,hit)
                terms=whole_terms(clip,s,weights)
                gain=sum(weights[w] for w in terms)
                total[name][0]+=gain/sum(weights[w] for w in hit)
                total[name][1]+=mark in clip
                total[name][2]+=set(visible)!=terms
                out[name]=(clip,visible,gain)
            clip,visible,gain=out["proposed"]
            assert len(clip)==LIMIT and len(visible)==len(set(visible))
            if i<40:assert gain>=best_possible(s,weights),(kind,i)
            if "baseline" in out:
                assert gain>=out["baseline"][2],(kind,i)
                if kind=="plain":assert out["proposed"]==out["baseline"],i
        for name,(cover,quantity,wrong) in total.items():
            print("%-7s %-9s coverage %6.1f%%  quantity %6.1f%%  miscounted %d/%d"
                  %(kind,name,100*cover/rows,100*quantity/rows,wrong,rows))
        assert total["proposed"][2]==0


def pipeline(modules,rows=400):
    # A term-dense directory can win a single isolated excerpt. Does the
    # evidence still appear among the two passages the model sees first?
    for number,kind in enumerate(KINDS):
        rng=random.Random(4100+number)
        totals=Counter()
        for _ in range(rows):
            s,weights,mark=make(kind,rng)
            for name,mod in modules:
                _,chosen,_=mod.collect_rows([('A',s)],weights,time.monotonic()+3,mod.tokens)
                assert len(chosen)<=7 and all(x in s and len(x)<=LIMIT for _,x in chosen)
                totals[name]+=any(mark in x for _,x in chosen[:2])
        print("records",kind,dict(totals),"out of",rows)
        assert totals['proposed']==rows


def load(modules,calls=500):
    # Longest row collect_rows can pass: 400 mentions of 120 query terms.
    s=" ".join("x%03d"%(i%120) for i in range(400))
    hit=tuple(sorted(set(docket.tokens(s))))
    weights=dict.fromkeys(hit,1.)
    print()
    for name,mod in modules:
        start=time.perf_counter()
        for _ in range(calls):mod.excerpt_window(s,weights,hit)
        each=(time.perf_counter()-start)/calls
        print("%-9s dense 2000-char row: %.0f us"%(name,each*1e6))
        # Loose on purpose: catches a blow-up, not a slow machine.
        if mod is docket:assert each<.005


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Checks on docket.excerpt_window")
    parser.add_argument("--baseline",help="path to the original docket (.py) to compare")
    args=parser.parse_args()
    modules=[("proposed",docket)]
    if args.baseline:
        spec=importlib.util.spec_from_file_location("baseline_docket",args.baseline)
        original=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        modules.insert(0,("baseline",original))
    cases(modules)
    measure(modules)
    pipeline(modules)
    load(modules)
