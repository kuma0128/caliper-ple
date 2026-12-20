"""Offline dispatch from real tools to synthetic CSVs in a temporary directory."""
import asyncio
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from contract import Session, serve
import reconcile

class Pair(Session):
    limits={"exec_timeout_sec":60}
    def __init__(self,folder):
        super().__init__()
        self.folder=folder
        self.execs=0

    async def exec(self,command,timeout):
        header,body=command.split('\n',1)
        args=shlex.split(header)
        assert args[:2]==['python3','-'] and timeout==48
        param=json.loads(args[2])
        assert all(Path(param[k]).parent==self.folder for k in ('reference','observed','roster'))
        script,end=body.rsplit('\nEND_CALIPER_TABLES',1)
        assert end=='' and script.strip()==Path(reconcile.__file__).read_text().strip()
        proc=subprocess.run([sys.executable,"-I","-",args[2]],cwd=self.folder,
            input=script,text=True,capture_output=True,timeout=timeout)
        self.execs+=1
        assert proc.returncode==0
        return {"exit_code":proc.returncode, "output":proc.stdout,"timed_out":False}

async def run(root):
    session=Pair(root)
    a=serve.Agent(session)
    p,q,r=(root/k for k in ["reference's list.csv","observed list.tsv","register.csv"])
    hdr="rev,sheet,type,qty\n"
    p.write_text(hdr+"B,01,X,0.1\nB,01,X,0.2\nB,02,X,2.0\n",encoding="utf8")
    q.write_text((hdr+"B,01,X,0.3\nB,02,X,2\n").replace(",","\t"),encoding="utf8")
    roster="rev,sheet\nB,01\nB,02\n"
    r.write_text(roster,encoding="utf8")
    cfg=dict(reference=str(p),observed=str(q),roster=str(r),
             keys=["rev","sheet","type"],amount="qty",scope_keys=["rev","sheet"])
    async def tool(**overrides):
        msg=await a.run_tool("reconcile",{**cfg,**overrides})
        assert msg.startswith("exit code 0\n"),msg[:128]
        return json.loads(msg.splitlines()[1])
    assert (await tool())['match'] is True and "Tables agree" in a.ledger.evidence[-1]
    r.write_text(roster+"B,03\n",encoding="utf8")
    missed=await tool()
    assert missed["match"] is False and missed["coverage"]["missing_both"]==1
    assert "Tables differ" in a.ledger.evidence[-1] and "both omit 1" in a.ledger.evidence[-1]
    q.write_text((hdr+"B,01,X,1.3\nB,02,X,1\n").replace(",","\t"),encoding="utf8")
    offsets=await tool()
    assert offsets["same_grand_total"] and offsets["differences"]["quantity_changed"]==2
    assert (await tool(scope_keys=["absent"]))["match"] is None
    assert "Tables unchecked" in a.ledger.evidence[-1]
    assert "Supply two" in await a.run_tool("reconcile",{"keys":[]})
    bad=await a.run_tool("read_detail",{"question":"Where is the label?"})
    assert bad.startswith("error: ValueError"),bad
    assert a.ledger.calls==6 and session.execs==4
    print("PASS dispatch, 6 actions, 4 isolated invocations, 3 handled input errors")

async def main():
    await serve.client.close()
    with TemporaryDirectory(prefix="tables-") as tmp:
        await run(Path(tmp))

if __name__=="__main__":asyncio.run(main())
