"""Independent register control for joint omissions in fabricated schedules."""
from collections import Counter
import csv
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

from quantity_control import KEYS, dump, make_case
from reconcile import reconcile

SCOPE = ["issue", "sheet"]

def roster(path, entries):
    with path.open("w", encoding="utf8", newline="") as f:
        out=csv.writer(f)
        out.writerow(SCOPE)
        out.writerows(entries)

def challenge(path, rounds=100):
    a,b,reg=[path/v for v in ["instances.csv","quantities.csv","register.csv"]]
    scores={}
    for seed in range(rounds):
        rng=random.Random(81690+seed)
        # The issuing office identifies required drawings. The other two
        # lists represent a takeoff and a report independently of this file.
        issue="C"
        names=["E01","E02","E03"]
        target=rng.choice(names)
        _,rows,result,_=next(make_case(81690+seed))
        tab=[(issue,k) for k in names]
        tab.append(tab[0])   # repeated references only impose one obligation
        rng.shuffle(tab)
        roster(reg,tab)
        tag=next(row[:-1] for row in result if row[1]==target)
        for kind in ("clean","split","shared_sheet","shared_item","shared_old_issue","one_sheet"):
            x,y=rows,result
            if kind=="split":
                y=[row.copy() for row in result]
                y[0][-1]-=1
                y.append(y[0][:-1]+[1])
            elif kind in ("shared_sheet","one_sheet"):
                if kind=="shared_sheet":x=[r for r in rows if r[1]!=target]
                y=[r for r in result if r[1]!=target]
            elif kind=="shared_item":
                x=[r for r in rows if r[:-1]!=tag]
                y=[r for r in result if r[:-1]!=tag]
            elif kind=="shared_old_issue":
                def stale(line):
                    return ["B",*line[1:]] if line[1]==target else line
                x=list(map(stale,x))
                y=list(map(stale,y))
            dump(a,x)
            dump(b,y)
            base=reconcile(a,b,KEYS,"qty")
            test=reconcile(a,b,KEYS,"qty",str(reg),SCOPE)
            expected=kind in ("shared_sheet","shared_old_issue","one_sheet")
            check=test["coverage"]
            assert check["required"]==3
            assert check["missing_both"]==int(kind in ("shared_sheet","shared_old_issue"))
            assert check["missing_observed"]==int(expected)
            assert check["missing_reference"]==check["missing_both"]
            assert base["match"]==(kind!="one_sheet")
            assert test["match"]== (not expected)
            z=scores.setdefault(kind,Counter())
            z.update(records=1,wrong=int(kind not in ("clean","split")),
                     discrepancies=int(not base["match"]),with_register=int(not test["match"]))
    for p,c in [(str(a),SCOPE),(str(b),SCOPE),(str(reg),["unknown"]),
                (str(reg),[]),(str(reg),None),(str(reg),["sheet","sheet"]),("",SCOPE),
                (str(reg),[{}])]:
        try:reconcile(a,b,KEYS,"qty",p,c)
        except ValueError:pass
        else:raise AssertionError("Invalid coverage declaration passed")
    return scores

if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        table=challenge(Path(tmp))
    for k,row in table.items():
        print(k, row["records"],row["discrepancies"],row["with_register"])
    if len(sys.argv)>1:
        p=Path(sys.argv[1])
        assert p.name=="coverage-results.json"
        p.write_text(json.dumps(table,indent=2)+"\n",encoding="utf8")
