# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Independent checks on the bundled, network-free retrieval code."""
from collections import Counter
from pathlib import Path
import random
import math
import sys
import tempfile
import time
sys.path.insert(0,str(Path.cwd()))
import docket


def budget():
    # A long description is repeated by a form. One unusually terse update
    # sits below the 40-row cutoff, even though its code is unique.
    rng=random.Random(776402)
    common="East West North Site Exterior Access Connection Surface Mechanical Service Drainage Fixing Revision Opening"
    counts=Counter()
    for m in range(6,15,2):
        text=' '.join(common.split()[:m])
        for i in range(100):
            code1,code2=rng.sample(range(1000,9000),2)
            lines=[text+f", row {k}, overlap {k+3} mm" for k in range(53)]
            lines.extend([f"secondary information, note {j}, access route" for j in range(72)])
            lines.extend([text+f" PN-{code1}, seal 4 mm",f"RX-{code2}, 7 mm"])
            rng.shuffle(lines)
            keys=[i for i,s in enumerate(lines) if 'PN-' in s or 'RX-' in s]
            q=Counter(docket.tokens(text+f" PN{code1} RX{code2}"))
            assert len(lines)==127 and len(keys)==2
            for keep in (False,True):
                _,rows,_=docket.collect_rows(((str(j),s) for j,s in enumerate(lines)),q,time.monotonic()+3,docket.tokens,preserve=keep)
                success=set(keys)<=set(int(x[0]) for x in rows)
                counts[m,keep]+=success
            assert counts[m,True]>=counts[m,False]
        print("prefix length",m,counts[m,False],counts[m,True])


def cases():
    assert 'k511' in docket.tokens('sheet K-511')
    assert 'k511' not in docket.tokens('sheet K-5119')
    assert 'ab218z' in docket.tokens('note AB.218Z')
    terms=Counter(docket.tokens("Column count for K-511 late revision type G-411"))
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/"notes.csv"
        lines=["column count G411 121",("record "*93)+" K-511 481 mm","column count G411 121"]
        f.write_text('\n'.join(lines),encoding='utf8')
        first,rows,count=docket.excerpts(f,terms,time.monotonic()+5)
        assert len(rows)==2 and 'G411' in first
        assert any(k=='line 2' and '481 mm' in s for k,s in rows)
        assert count['k511']==count['g411']==1
        before=time.monotonic()
        assert not docket.excerpts(f,terms,before-1)[1]
        assert time.monotonic()-before<.5
    assert all(docket.project_roots("/filesystem/"+p)==[] for p in ("tests","answers","submission","artifacts"))
    for q in (Counter(),terms):
        head,rows,frequencies=docket.collect_rows([],q,time.monotonic()+2,docket.tokens)
        assert head=="" and not rows and not frequencies
    print("codes, stream, cutoff, scope and empty input OK")


if __name__=="__main__":
    cases()
    budget()
