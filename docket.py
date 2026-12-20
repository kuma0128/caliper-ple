# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Bounded, project-only source finder. Runs in the supplied workspace.

Make it cheap to locate quantitative passages again after the dialogue has
been compacted. No search of the host, command history, tests, or solutions.
"""
from collections import Counter
from pathlib import Path
from itertools import islice
from heapq import nlargest
import json
import math
import os
import re
import sys
import time

EXT = {".csv",".tsv",".json",".xml",".txt",".md",".pdf",".docx",".xlsx",
       ".xlsm",".yml",".yaml",".ifc",".dxf",".rtf",".pptx",".svg",".png",
       ".jpg",".jpeg",".tiff",".dwg",".geojson"}
BLOCK = re.compile(r"(?i)(^|[ _.-])(tests?|graders?|solution|evaluators?|secrets?|"
                   r"private[-_ ]?key|passwords?|credentials?|answers?|outputs?|"
                   r"submission|__pycache__|node_modules|artifacts)(?:$|[ _.-])")
STOP = set("""that this with your must each from them they which include all more
required data items shall should into only output enough provide includes
under following specified will using without their work and the document
have every when what report name information file files where open write
calculation calculations deliverable deliverables before after zip should
been include just make package based full exactly total please used format
project than other save final provide whenever missing given appropriate
brief also make separate answer return through additional instructions
exact relevant example about submission submit show evidence part paths
traceable value values required sources source folder including list
called tables records table case prepare criteria directory write task
them filesystem avoid verify clearly needs needed include explicitly these
such next complete supported supplied read summary schema""".split())


def tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9]{2,34}", text.casefold()) if t not in STOP]


def project_roots(brief):
    # Only a project explicitly named under the task's file mount qualifies.
    # MCP-only workspaces are handled by the ordinary agent, via those tools.
    paths = re.findall(r"(?<![\w/.:])/filesystem/[\w-]+(?=[\s/.,;:)\x60]|$)", brief)
    return [p for p in dict.fromkeys(paths) if not BLOCK.search(Path(p).name)][:4]


def find_files(root):
    if root.is_symlink() or not root.is_dir() or root.resolve() != root:
        return
    for base, dirs, files in os.walk(root, followlinks=False):
        depth = len(Path(base).relative_to(root).parts)
        dirs[:] = sorted(d for d in dirs if depth < 7 and not d.startswith(".")
                         and not BLOCK.search(d) and not (Path(base)/d).is_symlink())[:100]
        for name in sorted(files)[:2000]:
            p = Path(base)/name
            if (name.startswith(".") or p.suffix.lower() not in EXT or BLOCK.search(name)
                    or p.is_symlink() or not p.is_file() or root not in p.resolve().parents):
                continue
            yield p


def lines(path):
    """Yield (locator, text) from a project document or sheet."""
    p = Path(path)
    if p.is_symlink() or p.stat().st_size > 110 * 1024**2:
        return
    kind = p.suffix.lower()
    if kind == ".pdf":
        try:
            import fitz
        except ImportError:
            fitz = None
        if fitz is not None:
            with fitz.open(p) as doc:
                for i, page in enumerate(islice(doc, 180)):
                    for x,y,_,_,txt,*_ in page.get_text("blocks")[:1800]:
                        yield "p%d (%d,%d)"%(i+1, x, y), txt
        else:
            from pypdf import PdfReader
            for i, page in enumerate(islice(PdfReader(p).pages,120)):
                for s in (page.extract_text() or "").splitlines():
                    yield "p%d"%(i+1), s
    elif kind in (".xlsx",".xlsm"):
        from openpyxl import load_workbook
        w = load_workbook(p,read_only=True,keep_links=False,data_only=False)
        try:
            for sheet in w.worksheets[:35]:
                for i, row in enumerate(sheet.iter_rows(max_col=40,values_only=True)):
                    if i >= 2500:
                        break
                    yield sheet.title+"!"+str(i+1), " | ".join(
                        str(x) if x is not None else "" for x in row).strip("| ")
        finally:
            w.close()
    elif kind == ".docx":
        from docx import Document
        doc = Document(p)
        for i, par in enumerate(doc.paragraphs[:5000]):
            yield "par%d"%(i+1), par.text
        for i, table in enumerate(doc.tables[:40]):
            for j, row in enumerate(table.rows[:280]):
                yield "t%d r%d"%(i+1,j+1), " | ".join(c.text for c in row.cells)
    elif kind in {".csv",".tsv",".json",".xml",".txt",".md",".yml",".yaml",".ifc",".dxf",".geojson",".svg"}:
        with p.open(encoding="utf-8-sig", errors="replace") as f:
            for i,s in enumerate(islice(f,26000)):
                yield "line %d"%(i+1), s[:3400]


def excerpts(path, query, stop):
    counter = Counter()
    candidates = []
    first = ""
    seen = set()
    for i,(loc, raw) in enumerate(lines(path)):
        if i > 38000 or (i % 40 == 0 and time.monotonic() >= stop):
            break
        s = re.sub(r"\s+", " ", raw[:2000]).strip()
        if len(s) < 4 or s[:125] in seen:
            continue
        seen.add(s[:125])
        if not first:
            first = loc+" "+s[:130]
        terms = set(tokens(s))
        hits = query.keys() & terms
        if not hits and i>4:
            continue
        score = sum(query[w] for w in hits) / (1.2 + len(s)/210)**.45
        numbers = len(re.findall(r"(?<![a-zA-Z])\b\d+(?:\.\d+)?",s))
        if numbers >= 1:
            score *= 1.23
        if re.search(r"(?i)\b(?:shall|except|supersedes|revision|limit|maximum|deviation|exclud\w*)\b",s):
            score *= 1.10
        if hits:
            word = max(sorted(hits), key=query.get)
            pos = max(0,s.lower().find(word)-88)
        else:
            pos = 0
        candidates.append((score, loc, s[pos:pos+242], sorted(hits)))
        counter.update(hits)
    pooled = nlargest(40,candidates,key=lambda r:r[0])
    chosen = []
    coverage = Counter()
    while pooled and len(chosen)<7:
        best = max(pooled,key=lambda r: r[0]/(1+.35*sum(coverage[w] for w in r[-1])))
        pooled.remove(best)
        chosen.append([best[1],best[2]])
        coverage.update(best[-1])
    return first, chosen, counter


def index(roots,terms,output):
    stop = time.monotonic()+32
    picks = []
    for root in roots:
        r = Path(root)
        if not re.fullmatch(r"/filesystem/[\w-]+",str(r)) or BLOCK.search(r.name):
            continue
        picks.extend(islice(find_files(r),600))
    query = Counter({s: 1+math.log(v+.5) for s,v in Counter(terms).most_common(130)})
    def priority(p):
        title = set(tokens(p.name))
        return sum(query[t] for t in title) + .4*(p.suffix.lower() in (".xlsx",".csv",".docx"))
    names = sorted(picks,key=priority,reverse=True)
    matches = {}
    known = Counter()
    print("PROJECT INDEX (not exhaustive). Root(s):", ", ".join(roots), flush=True)
    print("Files found:",len(names),"; exact paths in",output,flush=True)
    if not names:
        print("No accessible project files at named paths. Use provided project tools.")
        return
    for i,p in enumerate(names[:75]):
        label = next((str(p.relative_to(r)) for r in roots if Path(r) in p.parents),str(p))
        print(i, label[:170], flush=True)
    for i,p in enumerate(names[:32]):
        if time.monotonic()>=stop: break
        try:
            head,rows,counts = excerpts(p,query,stop)
        except Exception as exc:
            matches[str(i)] = {"status":type(exc).__name__}
            continue
        if not head and not rows:
            continue
        matches[str(i)] = {"first":head,"hits":rows}
        known.update(counts)
    Path(output).write_text(json.dumps({"paths":list(map(str,names)), "notes":matches},
                                       ensure_ascii=False),encoding="utf8")
    print("LOCATORS. Reopen originals to check units and governing revision.",flush=True)
    for key,note in matches.items():
        if 'first' in note:
            print("#"+key,note['first'])
            for loc, fragment in note["hits"][:2]:
                print("  ",loc,fragment)
    print("Frequent terms located:",", ".join(k for k,n in known.most_common(12)))


if __name__=="__main__":
    spec=json.loads(sys.argv[1])
    index(**spec)
