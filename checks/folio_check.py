"""Verify a code-only handoff using invented work records. No benchmark inputs."""
import asyncio
from pathlib import Path
import random
import sys
from types import SimpleNamespace as NS

sys.path.insert(0,str(Path.cwd()))
import folio
import harness
import workshop


def context(b, agent, profile, prompt):
    harness.LIMIT = profile
    out = b.build_context(agent, prompt)
    assert len(out) == 2
    assert [row["role"] for row in out] == ["system", "user"]
    return out[-1]["content"]


def compare():
    rng=random.Random(10430)
    tag="QF-381"
    brief=f"Review {tag} and its capacity for the revised duty schedule. Save outputs/pump.csv."
    call={"role":"assistant","content":"assistant-free-text-must-stay-out",
          "tool_calls":[{"function":{"name":"read","arguments":"unit list page 2"}}]}
    session=NS(instruction=brief,workdir="/work")
    b=workshop.Workshop(brief)
    b.folder="/tmp/trial"
    b.sources="SOURCE DIRECTORY\n"+"inventory "*950
    b.previous_path=b.folder+"/build1.py"
    b.material=["table "+str(i)+"\n"+("row "+str(i)+"\n")*180 for i in range(12)]
    b.material[6]+="\nEarlier reference QF381 value accepted\n"
    hits=[0,0]
    code_hits=[0,0]
    sample="QF381: capacity 96.3 kW (sheet 5; revision C)"
    for n in range(100):
        line=("unrelated register entry; easting 100.2 northing 225.1\n")
        prefix=[line*rng.randrange(76,260) for _ in range(38)]
        loc=rng.randrange(4,30)
        pos=rng.randrange(100,len(prefix[loc])-100)
        prefix[loc]=prefix[loc][:pos]+"\n"+sample+"\n"+prefix[loc][pos:]
        msgs=[{"role":"system","content":""},{"role":"user","content":brief}]
        for i,s in enumerate(prefix):
            msgs += [call,{"role":"tool","content":f"page {i}\n{s}"}]
        msgs.append({"role":"tool","content":"RUNTIME ISSUE IN LAST BUILD"})
        agent=NS(messages=msgs,session=session)
        b.previous="# build\n"+"# scratch\n"*rng.randrange(1500,2800)+"KEEP_CODE = 1\n"+"# other\n"*2000
        for i,p in enumerate((harness.LOCAL,harness.NEON)):
            note=context(b,agent,p,"Calculate pump head.")
            assert "assistant-free-text-must-stay-out" not in note
            assert "RUNTIME ISSUE IN LAST BUILD" in note and brief in note
            assert "Calculate pump head." in note
            hits[i]+=int(sample in note)
            code_hits[i]+=int("KEEP_CODE = 1" in note)
            if i:
                assert "Earlier reference QF381 value accepted" in note
                assert b.previous_path in note and len(note)<119000
    print("synthetic 100: retained reference",hits,"code",code_hits)
    assert hits[1] >= 95 and code_hits[1]==100
    b.previous="A"*75321+"# LAST LINE"
    for length in (0,100,52000,103000,153000):
        instruction=brief+"x "* (length//2)
        base,text=folio.notebook(b,msgs,instruction,"Check.")
        assert len(base)+len(text)<=max(13500,118000-len(instruction)-6)
        assert "# LAST LINE" in base and "omitted; read saved build" in base
    for n in [0,1,2,6,18,19,25,79,400,2560,2700,3000,12300]:
        assert len(folio.ends(note,n))<=n
        assert len(folio.passages(note,n,{"qf381"}))<=n
    print("context bounds, omission markers, free text exclusion passed")


async def path():
    class Temp:
        async def write_file(self, path, program, append):
            self.file=path
            assert not append
    async def bash(*args):
        return "exit code 1\nrunning fixture"
    agent=NS(session=Temp(),bash=bash,ledger=NS(act=bash))
    w=workshop.Workshop("Write outputs/u.csv.")
    w.folder="/tmp/trial"
    w.step=1
    await w.run(agent,"<python>print(77)</python>")
    assert w.previous_path=="/tmp/trial/build1.py"
    w.step=2
    await w.run(agent,"<python>x=(((")
    assert w.previous_path=="/tmp/trial/build1.py" and '77' in w.previous
    print("build path survives a failed pass")


if __name__=="__main__":
    compare()
    asyncio.run(path())
