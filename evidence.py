"""Portable file probes for Caliper. This module runs in the task workspace.

It opens only caller-named regular files, never grades a solution, and reports
structure rather than transmitting artifact bytes.
"""
# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
import ast
import collections
import csv
import itertools
import json
from pathlib import Path
import re
import sys
import zipfile
import xml.etree.ElementTree as ET


def _strict_number(s):
    raise ValueError("non-finite number: " + s[:24])


def _ooxml(z, kind):
    names = z.namelist()
    if len(names) > 18000 or sum(i.file_size for i in z.infolist()) > 224 * 1024**2:
        return {"check": "partial", "note": "large archive; test with the generating library"}
    damaged = z.testzip()
    if damaged:
        raise ValueError("damaged archive member " + damaged[:70])
    if kind == ".docx":
        data = ET.fromstring(z.read("word/document.xml"))
        text = "".join(e.text or "" for e in data.iter() if e.tag.endswith("}t")).strip()
        if not text:
            return {"check": "partial", "note": "no document text; check image-only output"}
        return {"text_characters": len(text), "tables": len(data.findall(".//{*}tbl"))}
    if kind == ".pptx":
        n = sum(bool(re.fullmatch(r"ppt/slides/slide\d+\.xml", s)) for s in names)
        if not n:
            raise ValueError("missing slide files")
        return {"slides": n}
    if kind not in (".xlsx", ".xlsm"):
        return {"entries": len(names)}
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    titles = [e.attrib.get("name", "")[:60] for e in wb.findall(".//{*}sheet")]
    if not titles:
        raise ValueError("workbook has no worksheets")
    counters = collections.Counter()
    for f in names:
        if not re.fullmatch(r"xl/worksheets/sheet\d+\.xml", f):
            continue
        with z.open(f) as handle:
            for _, e in ET.iterparse(handle):
                if not e.tag.endswith("}c"):
                    continue
                v, formula = e.find("{*}v"), e.find("{*}f")
                if v is not None or formula is not None or e.find("{*}is") is not None:
                    counters["populated"] += 1
                if formula is not None:
                    counters["formulas"] += 1
                    if v is None or v.text is None:
                        counters["no_cached_value"] += 1
                if e.get("t") == "e" or (formula is not None and "#REF!" in (formula.text or "")):
                    counters["errors"] += 1
                e.clear()
    if not counters["populated"]:
        raise ValueError("empty workbook")
    if counters["errors"]:
        counters["check"] = "inspect"
    return {"sheets": titles[:18], **counters}


def probe(path):
    p = Path(path)
    result = {"path": str(p)[:380], "check": "structure"}
    try:
        if p.is_symlink() or not p.is_file():
            raise ValueError("not a regular file at this path")
        size = p.stat().st_size
        result["bytes"] = size
        if size == 0:
            raise ValueError("empty file")
        kind = p.suffix.lower()
        with p.open("rb") as f:
            start = f.read(96)
            f.seek(max(0, size - 4096))
            end = f.read()
        if kind in (".docx", ".pptx", ".xlsx", ".xlsm", ".zip"):
            with zipfile.ZipFile(p) as z:
                result.update(_ooxml(z, kind))
        elif kind == ".pdf":
            if b"%PDF-" not in start or b"%%EOF" not in end:
                raise ValueError("check PDF header and end marker")
            result["check"] = "partial"
            result["note"] = "PDF markers only. Verify page text and page size separately."
        elif kind in (".csv", ".tsv"):
            with p.open("r", encoding="utf-8-sig", newline="") as stream:
                rd = csv.reader(stream, delimiter="," if kind == ".csv" else "\t")
                header = next(rd)
                lens = collections.Counter(len(row) for row in itertools.islice(rd, 10001))
                result.update(columns=len(header), sampled_rows=sum(lens.values()), widths=dict(lens.most_common(4)))
                if not lens or any(k != len(header) for k in lens) or len(header) != len(set(header)):
                    result.update(check="inspect", note="empty, ragged rows, or duplicate headers")
        elif kind in (".json", ".geojson", ".py", ".txt", ".md", ".ifc", ".svg", ".xml"):
            if size > 16 * 1024**2:
                return {**result, "check": "partial", "note": "large text; use a streaming validator"}
            s = p.read_text(encoding="utf-8-sig")
            if not s.strip():
                raise ValueError("whitespace only")
            if kind in (".json", ".geojson"):
                obj = json.loads(s, parse_constant=_strict_number)
                result.update(root=type(obj).__name__)
                if isinstance(obj, (dict, list)):
                    result["count"] = len(obj)
                    if not obj:
                        result.update(check="inspect", note="empty root")
            elif kind == ".py":
                ast.parse(s)
                result["note"] = "syntax only; run on an independent case"
            elif kind == ".ifc":
                if not s.lstrip().startswith("ISO-10303-21;") or "END-ISO-10303-21;" not in s[-1024:]:
                    raise ValueError("IFC STEP markers missing")
                result["entities"] = len(re.findall(r"(?im)^\s*#\d+\s*=\s*IFC", s))
                result.update(check="partial", note="use IFC tools to verify units, placement and clashes")
            elif kind in (".xml", ".svg"):
                result["root"] = ET.fromstring(s).tag[:100]
            else:
                result["characters"] = len(s)
                if re.search(r"(?i)\b(?:TODO|FIXME|TBD|NaN|placeholder)\b", s):
                    result.update(check="inspect", note="possible unfinished text or missing value")
        else:
            result.update(check="partial", note="exists; format not inspected")
    except Exception as exc:
        result.update(check="failed", reason=(type(exc).__name__ + " " + str(exc))[:210])
    return result


if __name__ == "__main__":
    print(json.dumps([probe(path) for path in sys.argv[1:]], ensure_ascii=True))
