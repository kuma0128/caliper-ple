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


# Also recognize widely used drawing IDs like "AHU 124", and keep
# floor, grid and zone numbers that a word-only tokenizer would lose.
KEY = re.compile(r"(?<![\w.-])([A-Z]{1,6})[ ]+(\d{2,6}[A-Za-z]?)(?!\w)|"
                 r"(?i:\b(level|floor|grid|zone|area|type|phase|option|unit)\s+([0-9]{1,3}[a-z]?|[a-z])\b)")

def linked_codes(text):
    for m in KEY.finditer(text):
        a,b,c,d=m.groups()
        yield m.start(),m.end(),((a or c)+(b or d)).casefold()


def split_codes(text):
    # Retain ordinary words in the caller. An explicit drawing/equipment
    # number may also be written as a single string on another sheet.
    return [w for _,_,w in linked_codes(text)] + [m[1]+m[2] for m in re.finditer(
        r"(?<![a-z0-9])([a-z]{1,7})[._/-](\d{1,7}[a-z]?)(?![a-z0-9])",text.casefold())]


def term_spans(s, wanted):
    """Every whole occurrence of a wanted term, as sorted offsets into s.

    The patterns must stay in step with tokens() and split_codes().
    """
    lower=s.casefold()
    spans=[]
    for a in re.finditer(r"[a-z][a-z0-9]{2,34}",lower):
        if a[0] in wanted:spans.append((a.start(),a.end(),a[0]))
    for a in re.finditer(r"(?<![a-z0-9])([a-z]{1,7})[._/-](\d{1,7}[a-z]?)(?![a-z0-9])",lower):
        word=a[1]+a[2]
        if word in wanted:spans.append((a.start(),a.end(),word))
    if len(lower)!=len(s):
        # Folding can expand a character (a PDF "fi" ligature, sharp s) but
        # never drops one, so equal lengths mean the offsets already agree.
        at=[i for i,c in enumerate(s) for _ in c.casefold()]
        spans=[(at[start],at[end-1]+1,w) for start,end,w in spans]
    spans.extend((a,b,w) for a,b,w in linked_codes(s) if w in wanted)
    return sorted(spans)


def excerpt_window(s, weights, hit, limit=242):
    if len(s)<=limit:
        return s,hit
    # Evaluate windows at terms, not at every character. Leave room after
    # the locator for a quantity or an exception in the same record.
    count=dict.fromkeys(hit,0)
    ordered=term_spans(s,count)
    if not ordered:return s[:limit],()
    left=0;value=0.;best=-1.
    for right,(start,end,w) in enumerate(ordered):
        if not count[w]:value+=weights[w]
        count[w]+=1
        # Shed terms that no longer fit, and leading repeats: a second
        # mention earns no weight, so it must not hold the window open.
        while left<right and (end-ordered[left][0]>limit or count[ordered[left][2]]>1):
            old=ordered[left][2];left+=1
            count[old]-=1
            if not count[old]:value-=weights[old]
        # Ties keep the earliest window; the margin absorbs float drift.
        if value>best+1e-9:
            best=value
            low=ordered[left][0];high=end
    pos=max(0,min(len(s)-limit,low-min(55,(limit-high+low)//3)))
    visible=dict.fromkeys(w for start,end,w in ordered if pos<=start and end<=pos+limit)
    return s[pos:pos+limit],tuple(visible)


# A limited set of unit strings can help locate engineering quantities.
# Numeric values here never enter a calculation or determine correctness.
MEASURE = re.compile(
    r"(?i)(?<![\w./-])(?:[+-]?\d[\d,]*(?:\.\d+)?|\.\d+)\s*"
    r"(?:%|°(?:[cf])?|(?:[mkcguµμ]?pa|[kmg]?n|[kmg]?w(?:h)?|[km]?v(?:a)?|"
    r"[kmg]?j|[km]?hz|[mk]?a|[cµμmk]?m|[mk]?g|[mk]?l|psi|kips?|lb[sf]?|"
    r"ft|inches|inch|yd|gal|rpm|cfm|gpm|btu|knots?|deg)[²³23]?)"
    r"(?![a-z0-9])"
)


# PDF extraction can concatenate unrelated records, repeated section labels
# and nearby notes. Keep precise locators while competing at sentence scale.
# Avoid splitting decimals, abbreviations, table cells and numbered lists.
BREAK = re.compile(r"(?<!\b[A-Z])(?<!\b[Nn]o)(?<!\b[Ff]ig)(?<!\b[Rr]ef)[.!?]\s+(?=[A-Za-z])")


def passages(text):
    start=0
    # Keep a short record whole. A decision often refers back to a name
    # or tag in the preceding sentence, especially in a two-part question.
    if len(text)>242:
        for cut in BREAK.finditer(text):
            end=cut.start()+1
            if end-start<17:continue
            if len(text)-end<18:break
            yield text[start:end]
            start=cut.end()
    yield text[start:]

# A passage that merely restates the request often shares more nouns with
# it than the line that supplies an answer. Prefer observations, decisions,
# units and scope boundaries. These are hints for ranking, never filters.
VALUE = re.compile(r"(?<![\w./-])(?:\d[\d,.]*)(?![\w-])")
DECISION = re.compile(
    r"(?i)\b(?:approved|issued|confirmed|installed|recorded|measured at|as[- ]built|"
    r"supersedes|replaces|accept\w*|clarif\w*|response|reply|recommend\w*|"
    r"except\w*|instead|override\w*|exclu\w*|omit\w*|by others|responsib\w*)\b")
OPEN = re.compile(
    r"(?i)\?|^\s*(?:check|find|see|compare|verify|calculate|provide|what|which)\b|"
    r"\b(?:tbd|await\w*|pending|propos\w*|draft|provisional|unconfirmed|"
    r"subject to|on hold|to be confirmed|refer to|see (?:also|the|drawing|notes)|confirm|query|question)\b")
TAG = re.compile(r"[a-z]\d")

QUANTITATIVE=set("""size units capacity energy weight thickness span dimension length
flow rate load spacing clearance diameter count quantity mass power area losses
allowable height width total voltage pressure compare verify design forces volume""".split())

RESPONSIBILITY=set("""scope inclusion exclusion inclusions exclusions excluded included
obligations covers deductible contractual exception procurement alternative""".split())
BOUNDARY=re.compile(r"(?i)\b(?:includ\w*|exclu\w*|obligation\w*|contractor|"
                    r"responsib\w*|applies|assign\w*|allowance|others|no part|outside)\b")

def content_weight(s,terms,quantitative,scope):
    factor=1.
    if MEASURE.search(s):factor=2. if quantitative else 1.30
    elif VALUE.search(s):factor=1.58 if quantitative else 1.17
    elif quantitative:factor=.70
    # IDs already receive a per-term bonus. Limit the additional row
    # bonus so a second, unnumbered question still has a chance to surface.
    if any(TAG.search(w) for w in terms):factor*=1.30
    if DECISION.search(s):factor*=1.55
    if scope:
        factor*=1.8 if BOUNDARY.search(s) else .83
    if s.count('|')>=3:factor*=1.21
    if not quantitative and re.search(r"(?i)\b(?:scope|contractor|supply only|not included|in lieu)\b",s):
        factor*=1.26
    if OPEN.search(s):factor*=.48
    return factor

def collect_rows(stream, query, stop, tokenize, *, rarity=True, preserve=True, status=True):
    seen=set()
    rows=[]
    freq=Counter()
    first=""
    for i,(loc,raw) in enumerate(stream):
        if i>38000 or (i%40==0 and time.monotonic()>=stop-.65):break
        text=re.sub(r"\s+"," ",raw[:2000]).strip()
        if not first and len(text)>=4:first=loc+" "+text[:130]
        if len(seen)>=38000:break
        for s in passages(text):
            if len(s)<4 or s in seen:continue
            seen.add(s)
            hit=tuple(sorted(query.keys() & set(tokenize(s))))
            if not hit and i>4:continue
            rows.append((loc,s,hit))
            freq.update(hit)
    # Use document frequencies, not raw counts. Stopping a scan early only
    # changes this file's ranking, never its source text or its file path.
    weights={}
    prefixes={m[1] for w in freq if (m:=re.fullmatch(r"([a-z]{3,7})\d{1,7}[a-z]?",w))}
    for w,n in freq.items():
        bonus=min(5., math.log((len(seen)+.5)/(n+.5))) if rarity else 0.
        weights[w]=query[w]*(1.65+0.60*bonus)
        if rarity and re.search(r"[a-z]\d",w):
            weights[w]*=1.65
        if w in prefixes:weights[w]*=.25
    candidates=[]
    anchors={}
    retired={'archived','obsolete','withdrawn','void','retired','superseded','cancelled','canceled'}
    prior=retired|{'history','historical','previous','earlier','former','changes'}
    # A brief asking for a previous issue can need both versions.
    old_requested=prior.intersection(query)
    # In a mixed brief, several measurement requests can outweigh one scope marker.
    scope=bool(RESPONSIBILITY.intersection(query))
    quantitative=len(QUANTITATIVE.intersection(query))>int(scope)
    for i,(loc,s,hit) in enumerate(rows):
        if i%128==0 and time.monotonic()>=stop:break
        clip,visible=excerpt_window(s,weights,hit)
        strength=1./(1.2+len(clip)/210)**.45
        strength*=content_weight(clip,visible,quantitative,scope)
        # A stale flag affects rank, never removes the text. Preserve the
        # full evidence if the request mentions a historical state.
        if status and not old_requested:
            tags=set(re.findall(r"[a-z]+",clip.casefold()))
            if retired.intersection(tags) and ";" not in clip and not tags.intersection({'not','never','unless'}):
                strength*=.62
        # Answers often use fewer matching terms than a cross-reference.
        # Diminishing returns keep a repeated title from crowding out facts.
        strength/=max(1,len(visible))**.36
        total=strength*sum(weights[w] for w in visible)
        candidates.append((total,i,loc,clip,visible,strength))
        if preserve:
            for w in visible:
                old=anchors.get(w)
                if old is None or candidates[old][0]<total:anchors[w]=i
    best=nlargest(40,range(len(candidates)),key=lambda j:candidates[j][0])
    pool=[candidates[i] for i in dict.fromkeys(best+list(anchors.values()))]
    coverage=Counter(); chosen=[]
    while pool and len(chosen)<7:
        def utility(row):
            return row[-1]*sum(weights[w]/(1+1.6*coverage[w]) for w in row[-2])
        row=max(pool,key=utility)
        pool.remove(row)
        coverage.update(row[-2])
        chosen.append([row[2],row[3]])
    return first,chosen,freq


def tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9]{2,34}", text.casefold()) if t not in STOP] + split_codes(text)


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
    return collect_rows(lines(path),query,stop,tokens)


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
