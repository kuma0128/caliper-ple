"""Offline tests on synthetic programs. No project files or service calls."""
import asyncio
from types import SimpleNamespace as S
import pathlib
import random
import sys
import time
sys.path.insert(0,str(pathlib.Path.cwd()))
import rework

def oneline(src,n,replacement):
    ids=rework.locate(src,f'  File "<stdin>", line {n}, in <module>\n')
    text,allowed=rework.window(src,ids)
    assert text
    return rework.amend(src,f"<edit {n} {n}>\n{replacement}\n</edit>",allowed)

def visible_test():
    randomizer=random.Random(7710)
    for length in (50,200,440,900):
        first=second=equal=0
        for _ in range(100):
            # Position is drawn independently of the error, not from a trace corpus.
            pos=randomizer.randint(3,length-1)
            lines=[f"v{i:04d} = sum(({i+10:04d}.0, {i+20:04d}.0))\n" for i in range(length)]
            broken="force = reference_value * area\n"
            lines[pos-1]=broken
            src="".join(lines)
            old=src if len(src)<5300 else src[:2300]+"\n# ...\n"+src[-2600:]
            first+=int(broken in old)
            trace=f'  File "<stdin>", line {pos}, in <module>\n  File "external.py", line 5\n'
            rows,allowed=rework.window(src,rework.locate(src,trace))
            second+=int(broken in rows)
            matched,_=rework.window(src,rework.locate(src,trace),cap=4800)
            assert len(matched)<=4900
            equal+=int(broken in matched)
            assert len(rows)<=12000 and pos in allowed
            fixed=oneline(src,pos,"force = 4.0 * 2.0")
            assert fixed==src.replace(broken,"force = 4.0 * 2.0\n")
        print("line visible",length,"prefix/suffix",first,"equal cap",equal,"repair window",second)
    a="mass = 12\narea = 4\npressure = mass / area\n"
    assert rework.locate(a,'  File "/project/file.py", line 1')==()
    assert rework.locate(a,'  File "<stdin>", line 7')==()
    assert rework.locate(a,'  File "<stdin>", line 1\n  File "<stdin>", line 3')==(3,1)
    for text in ("SKIP","<edit 1 9>\nx = 2\n</edit>","<edit 1 1>\nx = 2\n</edit>",
                 "<edit 2 3>\nx = 2\n</edit>\n<edit 3 3>\nx = 4\n</edit>",
                 "<edit 3 3>\npressure =\n</edit>","<edit 3 3>\n0003|pressure = 8\n</edit>",
                 "comment\n<edit 2 2>\narea=3\n</edit>","<edit 2 2>\narea = 4\n</edit>"):
        assert rework.amend(a,text,{2,3}) is None,text
    assert rework.amend(a,"<edit 3 3>\nz = 2\n</edit>\n<edit 2 2>\nx = 4\n</edit>",{2,3})=="mass = 12\nx = 4\nz = 2\n"
    assert rework.window("z"*18000,(1,))==("",set())

class Fake:
    instruction="Calculate the reaction and write it to outputs/result.txt"
    workdir="/job"
    finish_margin=180
    def __init__(self):
        self.session=self
        self.ledger=self
        self.calls,self.output_tokens=5,2000
        self.started=time.monotonic()
        self.left=1300
        self.output_ceiling=6144
        self.prompt_tokens=915
        self.stashed={}
        self.messages=[{"role":"user","content":"initial"}]
        self.events=[]
        self.valid=False
        self.edits='<edit 2 2>\ntotal = sum(weights)\n</edit>'
        self.trial=0
    def time_left(self):return self.left
    def estimate_prompt_tokens(self):return 246
    async def complete(self,**kwargs):
        assert kwargs=={"tool_choice":"none"} and self.output_ceiling==1650
        assert "0002|total = sum(weight)" in self.messages[-1]["content"]
        self.trial+=1
        return S(text=self.edits,finish="stop")
    async def log(self,msg):self.events.append(msg)
    async def write_file(self,path,text,append=False):
        assert not append and path.startswith("/tmp/")
        self.stashed[path]=text
    async def act(self,agent,name,args):return "Synthetic inspection"
    async def bash(self,command,timeout):
        if command.startswith("python3 - < "):
            self.valid="total = sum(weights)" in self.stashed[command.split()[-1]]
            return "exit code 0\nsuccessful" if self.valid else 'exit code 1\n  File "<stdin>", line 2\nNameError'
        assert command.startswith("for f in ")
        return "exit code 0\n2 bytes in outputs/result.txt" if self.valid else "exit code 0\nnot at outputs/result.txt"

async def simulate():
    for name in ("valid","near_deadline","over_tokens","bad_patch","retry_limit"):
        case=Fake()
        bench=rework.Rework(case.instruction,lambda s:s)
        bench.folder="/tmp/fabricate.abc12345";bench.step=1
        if name=="near_deadline":case.left=201
        if name=="over_tokens":case.output_tokens=24000
        if name=="bad_patch":case.edits='<edit 2 2>\n  ?!\n</edit>'
        if name=="retry_limit":bench.repairs=2
        await bench.run(case,'<python>\nweights=[2,4]\ntotal = sum(weight)\nprint(total)\n</python>')
        assert case.trial==int(name in ("valid","bad_patch"))
        assert case.calls==5+int(name=="valid")
        assert case.valid==(name=="valid")
        assert case.prompt_tokens==915 and case.output_ceiling==6144
        assert case.messages==[{"role":"user","content":"initial"}]
    print("runtime scenarios 5/5 passed")
async def boundary_cases():
    # Reproduce a rejected edit followed by a deliberate decision to skip.
    case=Fake()
    bench=rework.Rework(case.instruction,lambda s:s)
    bench.folder="/tmp/fabricate.abc12345"
    bench.step=1
    case.edits="SKIP"
    failed="<python>\nweights=[2,4]\ntotal = sum(weight)\nprint(total)\n</python>"
    await bench.run(case,failed)
    assert case.trial==1 and not case.valid
    bench.step=2
    case.edits="<edit 2 2>\ntotal = sum(weights)\n</edit>"
    await bench.run(case," SKIP.\n")
    assert bench.ready and not bench.parsed and not bench.result
    assert case.trial==1 and case.calls==5 and not case.valid
    assert not any("build2.py" in k for k in case.stashed)
    broken=failed.replace("sum(weight)","sum(weight))")
    for name in ("closed","truncated","empty","near_deadline","reject","over_budget","wrong_line"):
        case=Fake()
        bench=rework.Rework(case.instruction,lambda s:s)
        bench.folder="/tmp/fabricate.abc12345"
        bench.step=1
        text=broken
        if name=="truncated":text=text.replace("</python>","")
        if name=="empty":text="<python></python>"
        if name=="near_deadline":case.left=201
        if name=="reject":case.edits="SKIP"
        if name=="over_budget":bench.repairs=2
        if name=="wrong_line":case.edits="<edit 100 100>\npass\n</edit>"
        await bench.run(case,text)
        assert case.trial==int(name in ("closed","reject","wrong_line")),name
        assert case.valid==bench.parsed==(name=="closed"),name
        assert case.calls==5+int(name=="closed")
        assert bool([p for p in case.stashed if p.endswith('.py')])==case.valid
        assert case.messages==[{"role":"user","content":"initial"}]
    print("skip and syntax boundaries 8/8 passed")

if __name__=="__main__":
    visible_test()
    asyncio.run(simulate())
    asyncio.run(boundary_cases())
