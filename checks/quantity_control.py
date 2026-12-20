"""An offline, synthetic mutation test. No benchmark material or model calls.

The checker gets two CSV schedules that a model would have to extract. One
contains every instance, the other has quantities grouped by revision,
drawing, zone, code and unit. The grounded source is known in this test.
"""
import csv
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import random,sys,json

# The harness supplies evidence.py and reconcile.py when tested in the kit.
sys.path.insert(0,str(Path.cwd()))
from evidence import probe
from reconcile import reconcile

KEYS = ["issue","sheet","zone","code","unit"]
HEADER = KEYS+["qty"]

def dump(p,records):
    with p.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(records)

def make_case(seed):
    rng=random.Random(seed)
    rows=[]
    for sheet in ["E01","E02","E03"]:
        for zone in ("X","Y"):
            for code in ("L","J","A","S"):
                key=["C",sheet,zone,code,"ea"]
                rows.extend([*key,1] for _ in range(rng.randrange(2,9)))
    rng.shuffle(rows)
    summary=Counter(tuple(row[:-1]) for row in rows)
    base=[[*k,q] for k,q in summary.items()]
    rng.shuffle(base)
    yield "control",rows,base,False
    # Each mutant is derived independently from the clean aggregate.
    for kind in ["omission","offsetting","location","issue","unit","duplicate",
                 "shared_omission","split_row"]:
        x,y=deepcopy(rows),deepcopy(base)
        if kind=="omission":
            del y[0]
        elif kind=="offsetting":
            y[0][-1]+=1
            j=next(i for i,r in enumerate(y) if i and r[3]==y[0][3])
            y[j][-1]-=1
        elif kind=="location":
            y[0][2]="Z"
        elif kind=="issue":
            y[0][0]="A"
        elif kind=="unit":
            y[0][4]="box"
        elif kind=="duplicate":
            y.append(y[0].copy())
        elif kind=="shared_omission":
            ref=y.pop(0)
            x=[r for r in x if r[:-1]!=ref[:-1]]
        elif kind=="split_row":
            y[0][-1]-=1
            y.append([*y[0][:-1],1])
        yield kind,x,y,kind!="split_row"

def flags(a,b):
    return {
        "structure":probe(b)["check"]!="structure",
        "grand_total":not reconcile(a,b,KEYS,"qty")["same_grand_total"],
        "by_code":not reconcile(a,b,["code"],"qty")["match"],
        "by_identity":not reconcile(a,b,KEYS,"qty")["match"]
    }

def control(rounds=100):
    out={}
    with TemporaryDirectory() as temp:
        a=Path(temp)/"schedule.csv";b=Path(temp)/"list.csv"
        for run in range(rounds):
            for kind,source,result,wrong in make_case(90125+run):
                dump(a,source);dump(b,result)
                answers=flags(a,b)
                row=out.setdefault(kind,dict(records=0,wrong=wrong,**{k:0 for k in answers}))
                row["records"]+=1
                for k,v in answers.items():row[k]+=int(v)
                assert not answers["structure"]
                assert answers["grand_total"]==(kind in {"omission","duplicate"})
                assert answers["by_code"]==answers["grand_total"]
                assert answers["by_identity"]==(wrong and kind!="shared_omission")
    return out
def edge_cases():
    with TemporaryDirectory() as temp:
        a=Path(temp)/"input.csv";b=Path(temp)/"calc.tsv"
        a.write_text("\ufeffrack,note,count\n01,\"x, y\",0.1\n01,z,0.20\n",encoding="utf-8")
        b.write_text("rack\tcount\n01\t.3\n",encoding="utf-8")
        assert reconcile(a,b,["rack"],"count")["match"]
        assert not reconcile(a,b,["rack"])["match"]
        for qty in ("NaN","nan","1e400","-inf","None","", "2,0","X","0x1","12\tEA"):
            b.write_text(f"rack\tcount\n01\t{qty}\n",encoding="utf-8")
            try:reconcile(a,b,["rack"],"count")
            except ValueError:pass
            else:raise AssertionError(qty)
        b.write_text("rack\tcount\n01\t0.3\n1\t0\n",encoding="utf-8")
        assert not reconcile(a,b,["rack"],"count")["match"]
        for params in ((a,a,["rack"],""),(a,b,["absent"],""),(a,b,["rack","rack"],""),(a,b,["count"],"count")):
            try:reconcile(*params)
            except ValueError:pass
            else:raise AssertionError(params)
if __name__=="__main__":
    edge_cases()
    table=control()
    for k,row in table.items():print(k,*map(int,row.values()))
    if len(sys.argv)>1:
        p=Path(sys.argv[1])
        assert p.name=="quantity-results.json"
        p.write_text(json.dumps(table,indent=2)+"\n",encoding="utf-8")
