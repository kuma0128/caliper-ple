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


def _python(s):
    """Compile without importing. Suggest inspection of a direct entry point.

    A program can legitimately finish with pass after doing all its work.
    This is a request for an execution check, never an inferred grade.
    """
    tree = ast.parse(s)
    compile(tree, "<deliverable>", "exec", dont_inherit=True)
    basic = {"note": "compiled only. Run an independent case and verify its output."}

    def empty(node):
        if isinstance(node, ast.Pass):
            return True
        return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and (isinstance(node.value.value, str) or node.value.value is Ellipsis))

    if all(empty(stmt) for stmt in tree.body):
        return {"check": "inspect", "note": "No executable work found. Check the required interface."}

    def main_guard(expr):
        if not (isinstance(expr, ast.Compare) and len(expr.ops) == 1
                and isinstance(expr.ops[0], ast.Eq)):
            return False
        a, b = expr.left, expr.comparators[0]
        if isinstance(b, ast.Name):
            a, b = b, a
        return (isinstance(a, ast.Name) and a.id == "__name__"
                and isinstance(b, ast.Constant) and b.value == "__main__")

    # Limit inspection to top-level calls and direct calls under a main guard.
    # A library can include abstract methods, protocol stubs and unused helpers.
    functions = {}
    for item in tree.body:
        if isinstance(item, ast.FunctionDef):
            functions[item.name] = item
        body = item.body if isinstance(item, ast.If) and main_guard(item.test) else (item,)
        for stmt in body:
            if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                    and isinstance(stmt.value.func, ast.Name)):
                continue
            func = functions.get(stmt.value.func.id)
            if not func or func.decorator_list:
                continue
            end = func.body[-1]
            if isinstance(end, ast.Raise):
                exc = end.exc.func if isinstance(end.exc, ast.Call) else end.exc
                if not isinstance(exc, ast.Name) or exc.id != "NotImplementedError":
                    continue
            elif not empty(end) or (len(func.body) > 1 and not isinstance(end, ast.Pass)
                                    and not all(empty(node) for node in func.body)):
                continue
            return {"check": "inspect", "line": end.lineno,
                    "note": "Possible unfinished entry point. Run a separate case and verify the required result."}
    return basic


def _strict_number(s):
    raise ValueError("non-finite number: " + s[:24])


def _unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field name in JSON object")
    return obj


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


def _pdf(path, size):
    """Render a small sample. Invisible text and a legible page are different."""
    limited = {"check": "partial", "note": "PDF markers only. Verify the printed pages in a reader."}
    if size>96*1024**2:
        return limited
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
            if not hasattr(fitz, "csGRAY"):return limited
        except ImportError:
            return limited
    with fitz.open(str(path)) as doc:
        if doc.needs_pass:
            return {"check":"inspect","note":"Password required to open the PDF."}
        n=doc.page_count
        if n<1:raise ValueError("PDF has no pages")
        sample=sorted({(j*(n-1)+2)//4 for j in range(5)})
        result={"pages":n,"rendered":[i+1 for i in sample]}
        if doc.is_repaired:
            result["check"]="inspect"
            result["reader_repaired"]=True
        uniform=[]
        clipped=[]
        scales=[]
        for i in sample:
            page=doc[i]
            w,h=page.rect.width,page.rect.height
            if not min(w,h)>0:
                raise ValueError(f"Empty page rectangle on page {i+1}")
            scales.append([round(w,2),round(h,2)])
            factor=min(2.,840/max(w,h))
            px=page.get_pixmap(matrix=fitz.Matrix(factor,factor), colorspace=fitz.csGRAY, alpha=False)
            data=px.samples
            if not data or max(data)-min(data)<6:
                uniform.append(i+1)
            # Text in the crop whose printed words straddle a page boundary.
            # Use unrotated coordinates even if the view is rotated.
            crop=page.rect*page.derotation_matrix
            if hasattr(fitz,"INFINITE_RECT"):
                bounds=fitz.INFINITE_RECT()
                words=page.get_text("words",clip=bounds)
                for left,top,right,bottom,word,*_ in words:
                    if not str(word).strip():continue
                    overlap=min(right,crop.x1)-max(left,crop.x0)
                    height=min(bottom,crop.y1)-max(top,crop.y0)
                    if overlap>0 and height>0 and (overlap<.84*(right-left) or height<.65*(bottom-top)):
                        clipped.append(i+1)
                        break
        result["page_size_pt"]=scales if any(s!=scales[0] for s in scales) else scales[0]
        if uniform:
            result.update(check="inspect",uniform_pages=uniform)
        if clipped:
            result.update(check="inspect",possible_cut_text=clipped)
        if result.get("check")=="inspect":
            result["note"]="Reopen marked pages. Check visible content and the print boundary."
        elif n>len(sample):
            result.update(check="partial",note="Only sampled pages were rendered. Inspect the others.")
        else:
            result["note"]="Appearance sampled. Check readability, evidence and dimensions separately."
        return result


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
            result.update(_pdf(p,size))
        elif kind in (".csv", ".tsv"):
            if size > 16 * 1024**2:
                return {**result, "check": "partial", "note": "large table; check all rows separately"}
            with p.open("r", encoding="utf-8-sig", newline="") as stream:
                rd = csv.reader(stream, delimiter="," if kind == ".csv" else "\t", strict=True)
                header = [field.strip() for field in next(rd, [])]
                lens = collections.Counter(len(row) for row in itertools.islice(rd, 100001))
                n = sum(lens.values())
                result.update(columns=len(header), sampled_rows=n, widths=dict(lens.most_common(4)))
                if (not lens or not header or not all(header) or any(k != len(header) for k in lens)
                        or len(header) != len(set(header))):
                    result.update(check="inspect", note="empty table, ragged rows or ambiguous headings")
                elif n > 100000:
                    result.update(check="partial", note="large table; check all rows separately")
        elif kind in (".json", ".geojson", ".py", ".txt", ".md", ".ifc", ".svg", ".xml"):
            if size > 16 * 1024**2:
                return {**result, "check": "partial", "note": "large text; use a streaming validator"}
            s = p.read_text(encoding="utf-8-sig")
            if not s.strip():
                raise ValueError("whitespace only")
            if kind in (".json", ".geojson"):
                obj = json.loads(s, parse_constant=_strict_number, object_pairs_hook=_unique_fields)
                result.update(root=type(obj).__name__)
                if isinstance(obj, (dict, list)):
                    result["count"] = len(obj)
                    if not obj:
                        result.update(check="inspect", note="empty root")
            elif kind == ".py":
                result.update(_python(s))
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
