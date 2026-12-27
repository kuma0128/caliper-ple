"""Compare named outputs with their state before work began. Synthetic files only."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from contract import Session, serve
import harness
import workshop

PLAN,NOTE=(str(Path("outputs",name)) for name in ("plan.csv","note.txt"))
STARTER="code,qty\nX,0\n"

def put(path,text):
    path.write_bytes(text.encode("utf8"))  # no newline translation

def execute(root,script,args):
    return subprocess.run([sys.executable,"-I","-",*args],cwd=root,input=script,text=True,
                          capture_output=True,timeout=25)

class Box(Session):
    """Run the real fingerprint and structure probes. Count the plain listing."""
    limits={"exec_timeout_sec":60}
    def __init__(self,root):
        super().__init__()
        self.root,self.looks,self.plain,self.fault=root,0,0,None
    async def exec(self,command,timeout):
        header,_,body=command.partition("\n")
        args=shlex.split(header)
        if header.startswith("python3 -I - "):
            self.looks+=1
            if isinstance(self.fault,Exception):raise self.fault
            if self.fault:return self.fault
            script,end=body.rsplit("\nEND_ORIGIN",1)
            assert not end and script==workshop.ORIGIN
            p=execute(self.root,script,args[3:-1])
        elif header.startswith("python3 - "):
            p=execute(self.root,body.rsplit("\nEND_CALIPER",1)[0],args[2:-1])
        elif header.startswith("mktemp "):
            return {"exit_code":0,"output":"/tmp/fabricate.abc12345\n"}
        else:
            raise AssertionError("Unexpected command")
        return {"exit_code":p.returncode,"output":p.stdout+p.stderr}

def start(root):
    put(root/PLAN,STARTER)
    (root/NOTE).unlink(missing_ok=True)
    sess=Box(root)
    agent=serve.Agent(sess)
    agent.bench.names=[PLAN,NOTE]
    return sess,agent,agent.bench

async def decide(agent,expected):
    bench=agent.bench
    bench.step,bench.parsed,bench.ready,bench.result=3,True,False,"exit code 0\nOK"
    agent.messages=[]
    assert await harness.switch_to_review(agent) is expected
    assert bench.ready is expected and len(agent.messages)==int(expected)

async def lifecycle(root):
    sess,agent,bench=start(root)
    await bench.begin(agent)
    assert sess.looks==1 and bench.origin[NOTE][0]=="missing"
    (root/NOTE).write_text("Quantities follow the schedule.",encoding="utf8")
    report=await bench.observe_files(agent)
    assert report.startswith("exit code 0\n13 bytes in "+PLAN+" [unchanged from input]\n")
    assert f"31 bytes in {NOTE} [new]" in report and "Do not edit" in report
    assert sess.looks==2 and not sess.plain  # one command per observation
    await decide(agent,False)
    put(root/PLAN,STARTER)  # a new timestamp is not a change
    await decide(agent,False)
    put(root/PLAN,"code,qty\nX,8\n")  # same size
    report=await bench.observe_files(agent)
    assert PLAN+" [changed]" in report and "Do not edit" not in report
    await decide(agent,True)
    (root/PLAN).unlink()
    assert f"not at {PLAN} [missing]" in await bench.observe_files(agent)
    (root/PLAN).write_text("",encoding="utf8")
    report=await bench.observe_files(agent)
    assert f"empty file at {PLAN} [changed]" in report and "0 bytes in" not in report
    await decide(agent,False)

async def handoff(root):
    from unittest.mock import AsyncMock
    from resilience_check import reply
    # A short "Done" would bypass the ordinary textual review. Verify the
    # complete loop against the task directory, including a correct response.
    for state in ("unchanged from input", "missing", "empty", "filled", "unknown"):
        session,agent,bench=start(root)
        session.instruction=f"Deliver {PLAN}."
        bench.names=[PLAN]
        session.final_message=""
        agent.connect_mcp=AsyncMock(return_value="")
        async def answer(head):
            if session.final_message:
                note=agent.messages[-1]["content"]
                assert state in note and PLAN in note and "Do not edit" in note
                return reply("Rechecked.")
            if state=="missing":(root/PLAN).unlink()
            if state=="empty":put(root/PLAN,"")
            if state=="filled":put(root/PLAN,"code,qty\nX,8\n")
            if state=="unknown":session.fault=serve.taskbridge.TaskError("private text")
            return reply("Done.")
        agent.turn=answer
        sent=await agent.run()
        need=state not in ("filled","unknown")
        assert sent==("Rechecked." if need else "Done.") and session.looks==2
        assert agent.ledger.nudges==int(need) and "private text" not in str(agent.messages)
    sess,agent,bench=start(root)
    await bench.begin(agent)
    sess.time_left=lambda:55
    assert await bench.delivery_warning(agent)=="" and sess.looks==1
    sess.time_left=lambda:300
    agent.ledger.calls=harness.LIMIT.actions
    assert await bench.delivery_warning(agent)=="" and sess.looks==1

async def failures(root):
    faults=(serve.taskbridge.TaskError("private text"),{"exit_code":127,"output":"no python3"},
            {"exit_code":0,"output":""},{"exit_code":0,"output":"[[1]]"},
            {"exit_code":-1,"output":"","timed_out":True})
    for fault in faults:
        for early in (True,False):
            sess,agent,bench=start(root)
            sess.fault=fault if early else None
            await bench.begin(agent)
            assert bool(bench.origin) is not early
            (root/PLAN).write_text("code,qty\nX,8\n",encoding="utf8")
            (root/NOTE).write_text("Done.",encoding="utf8")
            sess.fault=fault
            report=await bench.observe_files(agent)
            assert "bytes in" not in report and "is unknown" in report
            assert sess.plain==0 and "private text" not in report
            await decide(agent,False)
    # A run without the opening step cannot claim a baseline later.
    sess,agent,bench=start(root)
    (root/NOTE).write_text("Done.",encoding="utf8")
    await decide(agent,False)  # no production pass, no baseline
    assert not sess.looks
    bench.step=2
    assert "is unknown" in await bench.request(agent)
    await decide(agent,False)
    assert bench.origin=={} and not sess.looks
    sess,agent,bench=start(root)
    sess.fault=serve.taskbridge.Cancelled()
    try:
        await bench.begin(agent)
    except serve.taskbridge.Cancelled:
        return
    raise AssertionError("cancellation was swallowed")

def kinds(root):
    """Return the special cases this platform could not create."""
    skipped=[]
    def look(*names):
        p=execute(root,workshop.ORIGIN,names)
        assert p.returncode==0,p.stderr
        return json.loads(p.stdout)
    for name in (".hidden","grader"):
        (root/name/"results").mkdir(parents=True)
        (root/name/"results"/"x.json").write_text("{}",encoding="utf8")
        assert look(name+"/results/x.json")==[["private",None,""]]
    (root/"empty.txt").touch()
    (root/"folder.txt").mkdir()
    assert look("empty.txt","folder.txt","gone.txt","empty.txt/x.txt")==[
        ["file",0,hashlib.sha256().hexdigest()],["special",None,""],
        ["missing",None,""],["missing",None,""]]
    for name,size in (("big.bin",(32<<20)+1),("a.bin",24<<20),("b.bin",24<<20),("c.bin",24<<20)):
        with (root/name).open("wb") as f:f.truncate(size)
    assert [row[0] for row in look("big.bin","a.bin","b.bin","c.bin")]==["large","file","file","large"]
    target=root/"target.txt"
    target.write_text("not to be read",encoding="utf8")
    try:
        (root/"link.txt").symlink_to(target)
        (root/"alias").symlink_to(root/"grader"/"results",target_is_directory=True)
    except (OSError,NotImplementedError):
        skipped.append("links")
    else:
        assert look("alias/gone.txt")==[["linked",None,""]]
        assert look("link.txt","alias/x.json")==[["link",None,""],["linked",None,""]]
    if hasattr(os,"mkfifo"):
        os.mkfifo(root/"pipe.txt")
        assert look("pipe.txt")==[["special",None,""]]
    else:
        skipped.append("pipe")
    if hasattr(os,"geteuid") and os.geteuid():
        target.chmod(0)
        assert look("target.txt")==[["unread",14,""]]
    else:
        skipped.append("unreadable")
    return skipped

def labels():
    a,b=["file",5,"a"],["file",5,"b"]
    gone,large=["missing",None,""],["large",9,""]
    for before,now,expected in (
        (a,a,"unchanged from input"),(a,b,"changed"),(gone,a,"new"),(a,gone,"missing"),
        (gone,large,"new"),(a,large,"changed"),(large,large,"unknown"),(None,a,"unknown"),
        (["link",None,""],a,"unknown"),(gone,["link",None,""],"unknown"),
        (gone,["linked",5,""],"unknown"),(gone,["unstable",5,""],"unknown"),
        (["unread",5,""],a,"unknown"),(a,["unread",None,""],"unknown"),
    ):
        assert workshop.standing(before,now).partition(":")[0]==expected,(before,now)

async def main():
    await serve.client.close()
    labels()
    for trial in (lifecycle,handoff,failures):
        with TemporaryDirectory(prefix="origin-") as td:
            (Path(td)/"outputs").mkdir()
            await trial(Path(td))
    with TemporaryDirectory(prefix="origin-") as td:
        skipped=kinds(Path(td))
    print("PASS baseline labels, review decision, failures and file kinds. Not available here:",
          ", ".join(skipped) or "none")

if __name__=="__main__":asyncio.run(main())
