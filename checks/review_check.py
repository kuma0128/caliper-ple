"""Check the handoff decision with scratch outputs and the real structure probe."""
import asyncio
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from contract import Session, serve
import harness
import evidence

class Files(Session):
    limits={"exec_timeout_sec":60}
    def __init__(self,root):
        super().__init__()
        self.files=[root/"quantities.csv",root/"note.txt"]
        self.requests=0
    async def exec(self,command,timeout):
        header,tail=command.split("\n",1)
        parts=shlex.split(header)
        assert parts[:2]==["python3","-"] and parts[2:4]==list(map(str,self.files))
        script=tail.rsplit("\nEND_CALIPER",1)[0]
        assert script.strip()==Path(evidence.__file__).read_text().strip()
        self.requests+=1
        p=subprocess.run([sys.executable,"-I","-",*parts[2:4]],input=script,text=True,
                         capture_output=True,timeout=timeout)
        return {"exit_code":p.returncode,"output":p.stdout}

async def trial(root):
    sess=Files(root)
    f,g=sess.files
    f.write_text("code,qty\nX,8\n",encoding="utf8")
    async def use(expect=False,step=3,parsed=True,succeeded=True,alert="",packed=False,brief=""):
        agent=serve.Agent(sess)
        agent.messages=[{"role":"user","content":"Check files."}]
        agent.ledger.warning=alert
        obj=agent.bench
        obj.step=step
        if brief:
            import workshop
            obj=agent.bench=workshop.Workshop(brief)
            assert len(obj.names)==len(brief.split())
        else:
            obj.names=list(map(str,sess.files))
        # Test integrity here. The origin suite covers real before/after probes.
        from unittest.mock import AsyncMock
        obj.altered=AsyncMock(return_value=True)
        obj.result="exit code 0\nOK" if succeeded else "exit code 1\nfailed"
        obj.parsed=parsed
        obj.archive="parts.zip" if packed else ""
        calls=harness.LIMIT.build_actions[-1]
        agent.ledger.calls=calls
        assert obj.due(agent.ledger,0)==(step<4)
        assert await harness.switch_to_review(agent) is expect
        assert obj.ready is expect and agent.ledger.calls==calls+int(expect)
        assert len(agent.messages)==1+int(expect)
        if expect:
            assert "independent review" in agent.messages[-1]["content"]
            assert not obj.due(agent.ledger,0)
        else:
            assert obj.due(agent.ledger,0)==(step<4)
    await use()  # absent second member
    g.write_text("TBD",encoding="utf8")
    await use()  # unfinished report
    g.write_text("Unit test inventory.",encoding="utf8")
    await use(True)
    for args in (dict(step=2),dict(step=4),dict(parsed=False),dict(succeeded=False),
                 dict(alert="check"),dict(packed=True)):
        await use(**args)
    await use(brief=" ".join(f"/outputs/set{j}.csv" for j in range(13)))
    await use(brief="/outputs/spec.csv /outputs/bundle.ZIP")
    await use(brief="deliverables/document.zip")
    assert sess.requests==3
    f.write_text("code,qty\nX,9,8\n",encoding="utf8")
    await use()  # malformed
    f.write_text("code,qty\nX,9999999\n",encoding="utf8")
    await use(True)  # deliberately wrong amount, still requires independent review
    assert sess.requests==5
    # Ambiguous labels or fields cannot justify giving up a repair slot.
    for sample,expected in (
        ("code, code\nA,B\n",False),
        (",qty\nX,2\n",False),
        ('code,qty\nX,"2\n',False),
        ("code,qty\n"+"X,1\n"*10001+"Y,1,2\n",False),
        ("code,qty\n"+"X,1\n"*100001,False),  # incompletely inspected
        ('code,qty\n"line 1,\nline 2",1\n',True),
    ):
        f.write_text(sample,encoding="utf8")
        await use(expected)
    j=root/"table.json"
    sess.files[0]=j
    j.write_text('{"group":{"qty":3,"qty":4}}',encoding="utf8")
    await use()
    j.write_text('[{"qty":3},{"qty":4}]',encoding="utf8")
    await use(True)
    assert sess.requests==13

async def main():
    await serve.client.close()
    limit=harness.LIMIT
    try:
        for profile in (harness.LOCAL,harness.NEON):
            harness.LIMIT=profile
            with TemporaryDirectory(prefix="example-") as td:
                await trial(Path(td))
    finally:
        harness.LIMIT=limit
    print("PASS review decision on both profiles, 22 cases and 13 file probes per profile")

if __name__=="__main__":asyncio.run(main())
