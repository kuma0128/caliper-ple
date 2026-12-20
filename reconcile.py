# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Compare two independently extracted schedules in the project workspace.

Provide matching CSV/TSV columns in both files. An omitted measure counts
rows instead of summing a quantity. Revision, item, unit, and location are
examples of identifying columns. Exact decimal sums, no implicit rounding.
"""
from __future__ import annotations
import csv
from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path
import re
import sys

NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,3})?$", re.ASCII)

def totals(file, keys, amount):
    path = Path(file)
    if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {".csv",".tsv"}:
        raise ValueError("Use regular CSV or TSV files.")
    if path.stat().st_size > 12 * 1024**2:
        raise ValueError("Use smaller tables or break them into disjoint sections.")
    groups = {}
    lines = 0
    total = Decimal(0)
    with path.open(encoding="utf-8-sig",newline="") as stream, localcontext() as dc:
        dc.prec = 148
        records = csv.reader(stream, delimiter="\t" if path.suffix.lower()==".tsv" else ",",strict=True)
        names = [k.strip() for k in next(records,[])]
        if not names or len(names)!=len(set(names)) or not all(names):
            raise ValueError("Missing or ambiguous column headings.")
        use = keys+([amount] if amount else [])
        if not all(k in names for k in use):
            raise ValueError("Column absent. Available headers: "+str(names)[:200])
        columns = [names.index(k) for k in keys]
        amt = names.index(amount) if amount else None
        for line,record in enumerate(records,2):
            if not record:
                continue
            if len(record)!=len(names):
                raise ValueError(f"Unequal column count in record {line}.")
            lines += 1
            if lines>100000:
                raise ValueError("More than 100,000 records.")
            group = tuple(record[i].strip() for i in columns)
            if not all(group) or any(len(s)>300 for s in group):
                raise ValueError(f"Missing or long identifier in record {line}.")
            raw = record[amt].strip() if amount else "1"
            if len(raw)>48 or not NUMBER.fullmatch(raw):
                raise ValueError(f"Non-numeric value in record {line}.")
            value = Decimal(raw)
            if not value.is_finite() or abs(value.as_tuple().exponent)>40:
                raise ValueError(f"Check the scale in record {line}.")
            count,subtotal,first = groups.get(group,(0,Decimal(0),line))
            groups[group] = count+1,subtotal+value,first
            total += value
    if not lines:
        raise ValueError("Empty table.")
    return groups,lines,total

def coverage(reference, observed, keys, roster, scope_keys, x, y):
    """A third source can specify keys that must be present in both extracts.

    This checks coverage at the granularity of scope_keys only. A required
    sheet can still contain an omitted device even when the sheet is present.
    """
    if (not isinstance(roster,str) or not roster or not isinstance(scope_keys,list)
            or not scope_keys or not all(isinstance(k,str) and k in keys for k in scope_keys)
            or len(scope_keys)!=len(set(scope_keys))):
        raise ValueError("Provide a roster path and a nonempty subset of keys in scope_keys.")
    if Path(roster).samefile(reference) or Path(roster).samefile(observed):
        raise ValueError("Use a separate roster drawn from a third source.")
    expected,_,_=totals(roster,scope_keys,"")
    ids=[keys.index(k) for k in scope_keys]
    def absent(source):
        found={tuple(v[i] for i in ids) for v in source}
        return expected.keys()-found
    left,right=absent(x),absent(y)
    return {"keys":scope_keys,"required":len(expected),"missing_reference":len(left),
            "missing_observed":len(right),"missing_both":len(left&right),
            "examples":[{"id":[a[:70] for a in k],"reference":k not in left,
                         "observed":k not in right} for k in sorted(left|right)[:4]]}

def reconcile(reference,observed,keys,amount="",roster="",scope_keys=None):
    if (not isinstance(keys,list) or not 1<=len(keys)<=8 or not isinstance(amount,str)
            or not all(isinstance(k,str) and 0<len(k)<=120 for k in keys)
            or len(set(keys))!=len(keys) or amount in keys):
        raise ValueError("Use 1 to 8 distinct identifying columns, and a separate measure.")
    if Path(reference).samefile(observed):
        raise ValueError("Choose two independent sources.")
    x,n,a = totals(reference,keys,amount)
    y,m,b = totals(observed,keys,amount)
    counts = {"missing":0,"unexpected":0,"quantity_changed":0}
    examples = []
    for key in sorted(x.keys()|y.keys()):
        left = x.get(key)
        right = y.get(key)
        if left is None:
            reason = "unexpected"
        elif right is None:
            reason = "missing"
        elif left[1]!=right[1]:
            reason = "quantity_changed"
        else:
            continue
        counts[reason] += 1
        if len(examples)<6:
            def describe(row):
                if row is None:return None
                return {"first_record":row[2],"rows":row[0],"value":str(row[1])}
            examples.append({"id":[s[:70] for s in key],"issue":reason,
                             "reference":describe(left),"observed":describe(right)})
    result={"match":not any(counts.values()),"keys":keys,"measure":amount or "row count",
            "rows":[n,m],"groups":[len(x),len(y)],"same_grand_total":a==b,
            "differences":counts,"examples":examples,
            "scope":"Checks only the supplied columns. Check source independence and coverage separately."}
    if roster!="" or scope_keys is not None:
        audit=coverage(reference,observed,keys,roster,scope_keys,x,y)
        result["coverage"]=audit
        result["match"] &= not (audit["missing_reference"] or audit["missing_observed"])
        result["scope"]="Roster checks required groups only, not the completeness of each group."
    return result

if __name__=="__main__":
    try:
        result = reconcile(**json.loads(sys.argv[1]))
    except (OSError,TypeError,ValueError,InvalidOperation,csv.Error) as exc:
        result = {"match":None,"error":str(exc)[:210]}
    print(json.dumps(result,ensure_ascii=True))
