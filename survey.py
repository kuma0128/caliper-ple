# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Bounded project-file index. Run inside a task container, on explicitly named files."""
from pathlib import Path
import json
import re
import sys
from itertools import islice


def scan(path, phrases):
    p = Path(path)
    rows = []
    out = {"file": str(p)[-176:], "sample": rows}
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 120 * 1024**2:
            return {**out, "status": "choose a regular file below 120 MiB"}
        anchors = [s.casefold().strip() for s in phrases if s.strip()]
        def sample(loc, txt):
            clean = re.sub(r"\s+", " ", str(txt)).strip()
            if len(clean) < 2 or len(rows) >= 7:
                return
            i = min((clean.casefold().find(a) for a in anchors if a in clean.casefold()), default=-1)
            if anchors and i < 0:
                return
            i = max(0, i-80)
            rows.append([loc, clean[i:i+206]])
        kind = p.suffix.lower()
        if kind == ".pdf":
            try:
                import fitz
                with fitz.open(p) as doc:
                    out["pages"] = len(doc)
                    for i, page in enumerate(islice(doc, 180)):
                        if len(rows) == 7:
                            break
                        for block in page.get_text("blocks")[:1200]:
                            sample("page %d at %d,%d" % (i+1, block[0], block[1]), block[4])
                            if not anchors and rows and rows[-1][0].startswith("page %d " % (i+1)):
                                break
            except ImportError:
                from pypdf import PdfReader
                pages = PdfReader(p).pages
                out["pages"] = len(pages)
                for i, page in enumerate(islice(pages, 120)):
                    if len(rows) == 7:
                        break
                    sample("page %d" % (i+1), page.extract_text() or "")
        elif kind in {".xlsx", ".xlsm"}:
            from openpyxl import load_workbook
            w = load_workbook(p, read_only=True, data_only=False, keep_links=False)
            try:
                out["sheets"] = w.sheetnames[:18]
                for s in w.worksheets[:18]:
                    if len(rows) == 7:
                        break
                    for i, row in enumerate(s.iter_rows(max_col=32, max_row=1200, values_only=True)):
                        sample("%s row %d" % (s.title,i+1), " | ".join(str(x) for x in row if x is not None))
                        if len(rows) == 7 or (not anchors and rows and rows[-1][0].startswith(s.title+" row ")):
                            break
            finally:
                w.close()
        elif kind == ".docx":
            from docx import Document
            doc = Document(p)
            out["tables"] = len(doc.tables)
            for i, par in enumerate(doc.paragraphs[:8000]):
                sample("paragraph %d" % (i+1), par.text)
                if len(rows) == 7:
                    break
            for i, table in enumerate(doc.tables[:36]):
                if len(rows) == 7:
                    break
                for j, row in enumerate(table.rows[:180]):
                    sample("table %d row %d" % (i+1,j+1), " | ".join(c.text for c in row.cells))
                    if len(rows) == 7:
                        break
        elif kind in {".txt",".md",".csv",".tsv",".json",".log",".xml",".ifc",".yml",".yaml",".py",".dxf"}:
            with p.open("r", encoding="utf-8-sig", errors="replace") as f:
                for i, line in enumerate(islice(f, 60000)):
                    sample("line %d" % (i+1),line[:7000])
                    if len(rows) == 7:
                        break
        else:
            out["status"] = "use an appropriate reader for this file type"
        if not rows:
            out.setdefault("status","no sample within limits, inspect directly")
    except Exception as ex:
        out["status"] = type(ex).__name__ + ": " + str(ex)[:95]
    return out

if __name__ == "__main__":
    info = json.loads(sys.argv[1])
    for name in info["paths"]:
        print(json.dumps(scan(name,info["phrases"]),ensure_ascii=False))
