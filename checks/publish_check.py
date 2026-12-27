"""Offline archive ownership and tool output checks on synthetic files."""
import asyncio
import hashlib
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import zipfile

from contract import Session, serve
import harness
import workshop

class Packer(Session):
    """Run the build and the real PACK script. Other commands return nothing."""
    limits={"exec_timeout_sec":60}
    async def write_file(self,path,text,append=False):
        assert not append
        Path(path).write_text(text,encoding="utf8")
    async def exec(self,command,timeout):
        header,_,body=command.partition("\n")
        args=[]
        if header.startswith("python3 - < "):
            script=Path(header.split("< ",1)[1]).read_text(encoding="utf8")
        elif header.endswith("<<'END_PACK'"):
            args=shlex.split(header)[2:4]
            script,end=body.rsplit("\nEND_PACK",1)
            assert not end and script==workshop.PACK
        else:
            return {"exit_code":0,"output":""}
        p=subprocess.run([sys.executable,"-I","-",*args],input=script,text=True,
                         capture_output=True,timeout=timeout)
        return {"exit_code":p.returncode,"output":p.stdout+p.stderr}

def project(root):
    scratch,dst=root/"fabricate.abc12345",root/"outputs"/"bundle.zip"
    stage=scratch/"stage"
    stage.mkdir(parents=True)
    agent=serve.Agent(Packer())
    bench=agent.bench
    bench.folder,bench.archive=scratch.as_posix(),dst.as_posix()
    bench.names=[bench.archive]
    async def build(text):
        (stage/"note.txt").write_text(text,encoding="utf8")
        bench.step+=1
        report=await bench.run(agent,"<python>print('built')</python>")
        assert f"Staging folder {bench.folder}/stage feeds {bench.archive}" in report
        return report
    return scratch,dst,build

def members(path):
    with zipfile.ZipFile(path) as z:
        return {name:z.read(name).decode() for name in z.namelist()}

async def ownership(root):
    scratch,dst,build=project(root)
    marker=scratch/"packed"
    def owned():return marker.read_text()==hashlib.sha256(dst.read_bytes()).hexdigest()
    assert "Packed" in await build("one")  # also creates the output directory
    assert members(dst)=={"note.txt":"one"} and owned()
    other=dst.parent/"keep.txt"
    other.write_text("unrelated",encoding="utf8")
    assert dst.stat().st_mode==other.stat().st_mode
    dst.chmod(0o640)
    mode=dst.stat().st_mode
    assert "Packed" in await build("two")
    assert members(dst)=={"note.txt":"two"} and owned() and dst.stat().st_mode==mode
    # A replacement that cannot be prepared leaves the published archive alone.
    before=dst.read_bytes()
    obstacle=dst.parent/(".fabricate.abc12345.tmp")
    obstacle.mkdir()
    assert "Packed" not in await build("unpublished")
    assert dst.read_bytes()==before and owned()
    obstacle.rmdir()
    obstacle.write_text("keep",encoding="utf8")
    assert "Packed" not in await build("unpublished")
    assert dst.read_bytes()==before and owned()
    assert obstacle.read_text(encoding="utf8")=="keep"
    obstacle.unlink()
    # A direct edit with the normal tools outlives a later successful build.
    with zipfile.ZipFile(dst,"a") as z:z.writestr("fix.txt","manual")
    edited=dst.read_bytes()
    report=await build("three")
    assert "changed after the last automatic pack" in report and "NOT published" in report
    assert "Packed" not in report and dst.read_bytes()==edited and not owned()
    # Moving the edited archive aside, as the message suggests, resumes packing.
    dst.replace(scratch/"edited.zip")
    assert "Packed" in await build("four")
    assert members(dst)=={"note.txt":"four"} and owned()
    assert (scratch/"edited.zip").read_bytes()==edited
    assert sorted(p.name for p in dst.parent.iterdir())==["bundle.zip","keep.txt"]
    assert other.read_text(encoding="utf8")=="unrelated"
    (scratch/"stage"/"__init__.py").touch()
    assert "Packed" in await build("five")
    assert members(dst)=={"note.txt":"five","__init__.py":""} and owned()

async def prior(root):
    scratch,dst,build=project(root)
    dst.parent.mkdir()
    with zipfile.ZipFile(dst,"w") as z:z.writestr("input.txt","original")
    before=dst.read_bytes()
    for text in ("one","two"):
        report=await build(text)
        assert "An archive existed before packing" in report and "NOT published" in report
        assert (scratch/"stage").as_posix() in report
        assert dst.read_bytes()==before and not (scratch/"packed").exists()

class Console(Session):
    limits={"exec_timeout_sec":60}
    async def exec(self,command,timeout):return self.reply

async def output():
    sess=Console()
    agent=serve.Agent(sess)
    async def call(name,args):return "m"*500000
    agent.mcp["site__dump"]=(NS(call=call),{"name":"dump"})
    for reply,first in (({"exit_code":0,"output":"rows"},"exit code 0"),
                        ({"exit_code":-1,"output":"","timed_out":True},"exit code -1 (timed out)")):
        sess.reply=reply
        plain=await agent.bash("dump")
        sess.reply={**reply,"truncated":True}
        cut=await agent.bash("dump")
        assert plain.splitlines()[0]==cut.splitlines()[0]==first
        assert "truncated" not in plain and cut.startswith(plain+"\n[the bridge truncated")
    sess.reply={"exit_code":0,"output":"q"*500000,"truncated":True}
    size=len(await agent.bash("dump"))
    limit=harness.LIMIT
    try:
        for profile,budget in ((harness.LOCAL,6100),(harness.NEON,12500)):
            harness.LIMIT=profile
            for name,args,total in (("bash",{"command":"dump"},size),("site__dump",{},500000)):
                text=await agent.run_tool(name,args)
                assert re.findall(r"\[\.\.\. (\d+) characters cut",text)==[str(total-budget)],name
                assert len(text)<budget+1000
                assert text.startswith("exit code 0\n")==(name=="bash")
                assert ("the bridge truncated" in text)==(name=="bash")
    finally:
        harness.LIMIT=limit

async def main():
    await serve.client.close()
    for trial in (ownership,prior):
        with TemporaryDirectory(prefix="publish-") as td:
            await trial(Path(td))
    print("PASS archive create, update, failed swap, edit conflict, recovery and prior archive")
    await output()
    print("PASS 500k omission size on both profiles and bridge truncation notice")

if __name__=="__main__":asyncio.run(main())
