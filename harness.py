# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Control one task from discovery to handoff.

The endpoint determines the profile. No project identifier or score enters
the policy. The rolling counters are soft thresholds. A completion or a
tool batch can cross a threshold, and a closing reply may still be needed.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shlex
import time

import docket
import sheet

@dataclass(frozen=True)
class Limits:
    actions: int
    generated: int
    seconds: int
    per_call: int
    context: int
    compact_at: int
    effort: str
    build_actions: tuple[int,...]
    build_tokens: tuple[int,...]
    build_seconds: tuple[int,...]
    reminders: tuple[int,...]

    @property
    def script_chars(self):
        # Model output is bounded in tokens, the wire protocol chunks bytes.
        # Leave space for one continuation on a larger completion.
        return max(41000,6*self.per_call)

    def elapsed(self, ledger):
        return time.monotonic()-ledger.started

    def close(self, ledger):
        return (ledger.calls >= self.actions or ledger.output_tokens >= self.generated
                or self.elapsed(ledger) >= self.seconds)

    def review_soon(self, ledger):
        return (ledger.output_tokens >= .80*self.generated or
                ledger.calls >= self.reminders[-1]-2 or self.elapsed(ledger) >= .82*self.seconds)

    def due(self, step, ledger, elapsed):
        return (ledger.calls>=self.build_actions[step]
                or ledger.output_tokens>=self.build_tokens[step]
                or elapsed>=self.build_seconds[step])

    def budget(self, ledger):
        return (f"{max(0,self.actions-ledger.calls)} actions, "
                f"{max(0,self.generated-ledger.output_tokens)} output tokens, "
                f"{max(0,int(self.seconds-self.elapsed(ledger)))}s left in the work phase")

    def note(self, calls):
        notes = (
            "Move from survey to a concrete result. Keep the exact output paths.",
            "Check the governing revision and one limiting case independently.",
            "Reopen the saved outputs. Compare row identity, units and coverage to the source.",
            "Check missing deliverables and resolve discrepancies before handoff."
        )
        return notes[self.reminders.index(calls)] if calls in self.reminders else ""

# One local development profile and one submitted, sponsored model.
LOCAL=Limits(42,28600,1510,6144,32768,16600,"none",
             (6,12,19,27),(3900,9050,15100,21300),(230,455,705,970),(8,18,26,35))
NEON=Limits(84,114688,8100,24576,196608,114688,"high",
            (9,24,42,61),(13500,37000,62500,85900),(800,2200,4150,5900),(12,31,53,70))

def select(model):
    return NEON if model.rsplit("/",1)[-1]=="gemini-4-neon" else LOCAL

LIMIT=select(os.environ.get("MODEL_NAME",""))

def visual_for(instruction):
    # The renderer only accepts pages under a named project mount.
    return LIMIT is NEON and bool(docket.project_roots(instruction))


def guide(with_detail):
    visual=("""
* Use read_detail selectively on a project page or a crop for labels and
  symbols that text extraction omits. Prefer printed dimensions to scale.
  Locate the revision and legend. Verify ambiguous detail on another view.
""" if with_detail else "")
    return f"""
* You have up to {LIMIT.actions} actions, {LIMIT.generated} generated tokens and about
  {LIMIT.seconds//60} minutes for the work phase. A call can stop after {LIMIT.per_call}
  output tokens, including reasoning. Stop early when the brief is satisfied.
* Decide how to disprove the most consequential result before producing it.
  Establish one independent check from primary sources, e.g. recount a second
  view or reverse a load path. Fix the design basis, units, scope and time
  origin before comparing alternatives. Recover context from the project
  when a citation is missing. Explain uncertainty without inventing evidence.
* For multipart briefs, account for each requested fact. A two-hit preview
  can cover only one part. Check all saved hits in the relevant source
  first. If evidence is missing, search that part with its location and
  revision. Reopen the original passage or table with its column headers.
* For runnable deliverables, exercise your saved entry point on a small
  independent case through the requested interface. Check the returned
  value, output or exported geometry against an expected result. A builder
  can exit cleanly after writing a stub. For geometric conflicts, check
  full extents and clearances in a common coordinate system.
* For lists, check record identity, quantity and scope as well as totals.
  If useful, make separate UTF-8 CSV extracts in scratch space and call
  reconcile. Extract the reference independently from the source. Reopening
  the submission twice cannot reveal an omission shared by the two extracts.
  If a separate register names groups that must be present in both lists,
  use it as a roster. Include only groups known to require a row. A missing
  item in a covered group still needs a separate check. Distinguish repeated
  views from additional items.
* For linked records, test the links on the saved result. Derive a bound
  from a chain of dependencies and compare it to the claimed outcome.
  State which rules make that bound valid, including any allowed overlap.
* A program exit, a balanced total and an intact file are different checks.
  Reread the final output in its native format. Verify the requested units,
  coordinate system, stable identifiers, sheet references and required fields.
  If a tool provides the only delivery channel, confirm receipt using it.
  Do not create unrequested files in the output folder.{visual}"""

def specialized(tool, with_detail):
    return [register(tool)] + ([sheet.specification(tool)] if with_detail else [])


def register(tool):
    text={"type":"string"}
    return tool("reconcile",
                "Compare two independently derived CSV/TSV extracts in project scratch. "
                "Provide 1-8 shared case-sensitive key columns (include location and unit "
                "when relevant) and an optional numeric amount column. Compares exact sums "
                "per key or, without amount, row counts. Repeated keys are grouped. "
                "Optionally supply a third CSV/TSV path (roster) and scope_keys, a subset "
                "of keys such as issue and sheet. Each listed group must occur in both files.",
                ["reference","observed","keys"],reference=text,observed=text,
                keys={"type":"array","items":text},amount=text,roster=text,
                scope_keys={"type":"array","items":text})

async def compare(agent, args):
    if (not isinstance(args,dict) or set(args)-{"reference","observed","keys","amount","roster","scope_keys"} or
        not all(isinstance(args.get(k),str) and 0<len(args[k])<=600 and "\0" not in args[k]
                for k in ("reference","observed","roster") if k!="roster" or k in args)):
        return "Supply two distinct CSV or TSV paths and their shared identifying columns."
    payload=json.dumps(args,ensure_ascii=True)
    if len(payload)>5400:
        return "Use short column names and file paths."
    script=Path(__file__).with_name("reconcile.py").read_text(encoding="utf-8")
    cmd=f"python3 - {shlex.quote(payload)} <<'END_CALIPER_TABLES'\n{script}\nEND_CALIPER_TABLES"
    result=await agent.bash(cmd, timeout_sec=48)
    try:
        rec=json.loads(result.partition("\n")[2])
        tag={True:"agree",False:"differ",None:"unchecked"}[rec["match"]]
        check=rec.get("coverage")
        reminder=(f"Of {check['required']} required groups, the reference omits "
                  f"{check['missing_reference']}, the output {check['missing_observed']} "
                  f"and both omit {check['missing_both']}. Check the items within groups."
                  if check else "Check source coverage.")
        agent.ledger.evidence.append(f"Tables {tag}. {reminder} "+
                                     json.dumps(rec.get("differences",{}))[:170])
    except (ValueError,TypeError,KeyError):
        return "Reconciliation did not return a comparison. "+result[:600]
    return result

async def switch_to_review(agent):
    """A fourth generation is optional. A successful exit is never a sign-off."""
    bench=agent.bench
    if (bench.step!=3 or not bench.parsed or
        not bench.result.startswith("exit code 0\n") or not bench.names or
        bench.archive or len(bench.names)>12 or agent.ledger.warning or
        any(Path(name).suffix.casefold() in {".zip",".tar",".gz",".tgz",".7z",".rar",".bz2",".xz"}
            for name in bench.names)):
        return False
    # Recheck the exact current outputs. The previous run may have been
    # superseded by a direct edit. A missing member keeps the build slot.
    report=await agent.ledger.act(agent,"inspect_outputs",{"paths":bench.names})
    if not report or not report.startswith("exit code 0\n"):
        return False
    try:
        records=json.loads(report.splitlines()[1])
        if (not isinstance(records,list) or len(records)!=len(bench.names) or
            not all(isinstance(row,dict) and row["path"]==path and
                    row["check"]=="structure" and type(row["bytes"]) is int and
                    row["bytes"]>0 for row,path in zip(records,bench.names))):
            return False
    except (ValueError,KeyError,IndexError,TypeError):
        return False
    # An intact file can still be the untouched starter. Require proof
    # of a change as well as structure before redirecting the last slot.
    if not await bench.altered(agent):
        return False
    bench.ready=True
    agent.ledger.calls+=1
    agent.messages.append({"role":"user","content":(
        "All named files reopened. This confirms structure alone. Use the "
        "last scheduled build slot for one independent review with the normal tools. "
        "Read the saved result and try to disprove the most consequential claim "
        "directly from a primary source, independently of your generator. Check "
        "for missing deliverables, cited units, revisions and scope. A tool-only "
        "delivery may still need a confirmed receipt. If a specific error appears, "
        "repair it and recheck. Keep verified work intact. Follow the original "
        "answer format.\nCurrent file checks:\n"+report[:2400])})
    return True


async def run(session, factory):
    # Per-session tools, evidence and cost counters. No previous task state.
    agent=factory(session)
    return await agent.run()
