"""Offline test of the real page renderer and metering path with a synthetic sheet."""
import asyncio
import base64
import io
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw
import pymupdf as pdf
from contract import Session, MODEL, serve, httpx, openai, sse, part, usage
import sheet
import raster

project='/filesystem/fixture'
def advertised():
    h=serve.harness
    old=h.LIMIT
    try:
        for profile in (h.NEON,h.LOCAL):
            h.LIMIT=profile
            for brief,mount in (("Use the project tools.",False),
                                ("Read /filesystem/tests/.",False),
                                ("Review /filesystem/fixture/.",True)):
                s=Session()
                s.instruction=brief
                a=serve.Agent(s)
                visible=mount and profile is h.NEON
                names={t['function']['name'] for t in a.tools}
                assert ('read_detail' in names)==visible
                assert ('read_detail' in h.guide(a.with_detail))==visible
                assert 'reconcile' in names
    finally:
        h.LIMIT=old


class DrawingSession(Session):
    instruction=f"Read the drawing in {project}/, using the source file."
    def __init__(self,root):
        super().__init__()
        self.root=root
        self.owned=set()
        self.left=500
    def time_left(self):return self.left
    async def read_file(self,filename):
        assert filename in self.owned
        return Path(filename).read_bytes()
    async def execute(self,command,timeout_sec):
        # Only this test's owned temporary files can be read or removed.
        if command.startswith('unlink '):
            filename=shlex.split(command)[1]
            self.owned.remove(filename)
            Path(filename).unlink()
            return ''
        line,payload=command.split('\n',1)
        parts=shlex.split(line)
        assert parts[:3]==['python3','-I','-']
        params=json.loads(parts[3])
        assert Path(params['path']).parent==Path(project)
        resource=self.root/Path(params['path']).name
        params['path']=str(resource)
        code=payload.rsplit('\nEND_CALIPER_VIEW',1)[0]
        assert code.strip()==Path(raster.__file__).read_text().strip()
        res=subprocess.run([sys.executable,"-I","-",json.dumps(params)],
            input=code,capture_output=True,text=True,timeout=timeout_sec,check=True)
        mark=res.stdout.strip()
        if mark.startswith('VIEW_FILE '):
            name=mark.split()[1]
            assert re.fullmatch(r"/tmp/caliper-view-[a-z0-9_]{8,20}[.]jpg",name)
            self.owned.add(name)
        return res.stdout

def drawings(root):
    fig=Image.new("RGBA",(960,360),(255,255,255,0))
    pen=ImageDraw.Draw(fig)
    pen.rectangle((0,0,479,359),fill=(210,50,44,255))
    pen.rectangle((480,0,959,359),fill=(17,77,217,255))
    fig.save(root/"Two bays.png")
    with pdf.open() as doc:
        doc.new_page(width=250,height=160)
        page=doc.new_page(width=250,height=160)
        page.draw_rect(pdf.Rect(0,0,125,160),color=None,fill=(.86,.12,.09))
        page.draw_rect(pdf.Rect(125,0,250,160),color=None,fill=(.10,.22,.85))
        page.insert_text((34,65),"VALVE A",fontsize=12)
        page.insert_text((145,65),"VALVE B",fontsize=12)
        doc.save(str(root/"plant.pdf"))

async def trial(root):
    session=DrawingSession(root)
    agent=serve.Agent(session)
    agent.bash=session.execute
    agent.messages=[{"role":"user","content":"Find the marked half."}]
    previous=agent.messages
    requests=[]
    async def handler(req):
        payload=json.loads(req.content)
        assert payload["model"]==MODEL
        c=payload["messages"][-1]["content"]
        assert c[1]["type"]=="image_url"
        uri=c[1]["image_url"]["url"]
        assert uri.startswith("data:image/jpeg;base64,")
        image=Image.open(io.BytesIO(base64.b64decode(uri.partition(',')[2],validate=True)))
        assert max(image.size)<=1902
        r,g,b=image.getpixel((image.width//2,image.height*3//4))
        assert b-r>120 if not requests else r-b>120
        requests.append(image.size)
        return sse(part(role="assistant",content="Blue bay." if b>r else "Red bay."),part("stop"),usage(1673,77))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as tr:
        serve.client=openai.AsyncOpenAI(http_client=tr,base_url=os.environ['MODEL_BASE_URL'],
                                       api_key="not-used",max_retries=0)
        args=dict(path=project+'/Two bays.png',question="Which bay?",crop=[.52,.05,.98,.93])
        answer=await agent.run_tool('read_detail',args)
        assert 'Blue bay.' in answer,answer[:145]
        assert agent.messages is previous and not session.owned
        args.update(path=project+'/plant.pdf',page=2,crop=[0,0,.49,1])
        answer=await agent.run_tool('read_detail',args)
        assert 'Red bay.' in answer,answer[:145]
        assert agent.messages is previous and not session.owned
        assert agent.ledger.output_tokens==154
        assert session.ledger==[(MODEL,1673,77,836)]*2
        for override in [dict(page=3),dict(path=project+'/absent.pdf')]:
            answer=await agent.run_tool('read_detail',{**args,**override})
            assert 'Could not view' in answer,answer[:145]
        for override in [dict(crop=[.7,.5,.5,.1]),dict(page=True),dict(page=0),
                         dict(path=project+'/../other.pdf'),dict(path='/filesystem/unknown/test.pdf'),
                         dict(path=project+'/test.txt')]:
            try:sheet.validate(session.instruction,{**args,**override})
            except ValueError:pass
            else:raise AssertionError("Validation missing")
        session.left=120
        assert 'No more detail' in await sheet.examine(agent,args)
        session.left=360
        agent.ledger.views=8
        assert 'No more detail' in await sheet.examine(agent,args)
    assert len(requests)==2 and not session.owned
    assert 'data:image/' not in str(agent.messages)
    print('PASS sheet',requests,'captures, 2 metered calls, 2 failures, 6 invalid inputs, 2 budget guards, no temporary files remain')
async def main():
    advertised()
    await serve.client.close()
    with TemporaryDirectory(prefix='fixture-') as td:
        drawings(Path(td))
        await trial(Path(td))
if __name__=="__main__":asyncio.run(main())
