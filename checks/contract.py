"""Offline SDK contract test. Run from the submitted harness directory.

No task data, models or keys. The synthetic transport cannot open sockets.
"""
import asyncio
import json
import os
import sys
from pathlib import Path
import httpx2 as httpx
import openai

MODEL = "google-cloud/gemini-4-neon"
sys.path.insert(0,str(Path.cwd()))
os.environ["MODEL_NAME"] = MODEL
os.environ["MODEL_BASE_URL"] = "http://127.0.0.1:1/v1"
os.environ.pop("MODEL_API_KEY",None)
import serve

class Session:
    instruction="Check the two independent lengths and identify any discrepancy."
    workdir="/work"
    def __init__(self):
        self.ledger=[]
        self.logs=[]
    def time_left(self):return 300
    async def log(self,msg):self.logs.append(len(msg))
    async def usage(self,model,n,m,cached):self.ledger.append((model,n,m,cached))

def part(kind=None,**delta):
    return {"choices":[{"index":0,"finish_reason":kind,"delta":delta}]}

def sse(*parts):
    def serialize(i,data):
        return "data: "+json.dumps(dict(id="sim",model=MODEL,created=123456789,
            object="chat.completion.chunk",**data))+"\n\n"
    data=''.join(serialize(i,q) for i,q in enumerate(parts))+'data: [DONE]\n\n'
    return httpx.Response(200,text=data,headers={"Content-Type":"text/event-stream"})

def error(key):
    return httpx.Response(400,json={"error":{"type":"invalid_request_error",
        "message":"Unsupported parameter: '"+key+"'","param":key}})

def usage(n,m):
    return {"choices":[],"usage":{"prompt_tokens":n,"completion_tokens":m,
        "total_tokens":n+m,"prompt_tokens_details":{"cached_tokens":n//2}}}

async def run(mode,parallel=False):
    session=Session()
    agent=serve.Agent(session)
    agent.messages=[{"role":"system","content":"Review an assembly."},
                    {"role":"user","content":session.instruction}]
    calls=[]
    async def handler(request):
        assert request.url.path=="/v1/chat/completions"
        body=json.loads(request.content)
        calls.append(body)
        assert body["model"]==MODEL and body["stream"] and body["stream_options"]["include_usage"]
        if len(calls)==1:
            import harness
            assert harness.LIMIT is harness.NEON
            assert body.get("reasoning_effort")=="high"
            assert body.get("max_completion_tokens")==harness.NEON.per_call
        if mode and len(calls)==1:return error(mode)
        if mode:assert mode not in body
        if len(body["messages"])==2:
            assert body["tool_choice"]=="auto"
            tools=body["tools"]
            assert all(x["type"]=="function" for x in tools)
            names=[x["function"]["name"] for x in tools]
            assert set(["crosscheck","survey","inspect_outputs"]).issubset(set(names))
            assert len(set(names))==len(tools)
            if parallel:
                more={"extra_content":{"google":{"thought_signature":"test-only"}}}
                return sse(
                    part(role="assistant",tool_calls=[{"index":0,"id":"op1","type":"function",
                             "function":{"name":"crosscheck","arguments":'{"label":"length",'}}]),
                    part(tool_calls=[{"index":0,**more,"function":{"arguments":'"a":1,"unit_a":"m",'}},
                        {"index":1,"id":"op2","type":"function",
                         "function":{"name":"crosscheck","arguments":'{"label":"span","a":1,"unit_a":"m",'}}]),
                    part(tool_calls=[{"index":1,"function":{"arguments":'"b":50,"unit_b":"cm","tolerance_percent":1}'}},
                        {"index":0,"function":{"arguments":'"b":100,"unit_b":"cm","tolerance_percent":1}'}}]),
                    part("tool_calls"),usage(146,52))
            return sse(
                part(role="assistant",tool_calls=[{"index":0,"id":"op1","type":"function",
                    "provider_specific_fields":{"thought_signature":"fixture-only"},
                    "function":{"name":"crosscheck","arguments":'{"label":"length",'}}]),
                part(tool_calls=[{"index":0,"function":{"arguments":'"a":1,"unit_a":"m",'}}]),
                part(tool_calls=[{"index":0,"function":{"arguments":'"b":100,"unit_b":"cm","tolerance_percent":1}'}}]),
                part("tool_calls"),usage(146,52))
        assert len(body["messages"])==(5 if parallel else 4)
        assert "tools" not in body
        operation=body["messages"][2]["tool_calls"][0]
        if parallel:
            assert len(body["messages"][2]["tool_calls"])==2
            assert operation["extra_content"]["google"]["thought_signature"]=="test-only"
            second=body["messages"][2]["tool_calls"][1]
            assert second["id"]=="op2" and "extra_content" not in second
            assert json.loads(second["function"]["arguments"])["b"]==50
            assert body["messages"][4]["tool_call_id"]=="op2"
            assert body["messages"][4]["content"].startswith("MISMATCH span")
            return sse(part(role="assistant",content="Recheck span."),part("stop"),usage(204,8))
        assert operation["provider_specific_fields"]["thought_signature"]=="fixture-only"
        assert json.loads(operation["function"]["arguments"])["b"]==100
        assert body["messages"][3]["tool_call_id"]==operation["id"]
        return sse(part(role="assistant",content="The lengths "),part(content="agree."),part("stop"),usage(204,8))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport:
        serve.client=openai.AsyncOpenAI(http_client=transport,base_url=os.environ["MODEL_BASE_URL"],
                                       api_key="not-used",max_retries=0)
        first=await agent.complete()
        message=first.message()
        assert len(message["tool_calls"])==(2 if parallel else 1)
        operation=message["tool_calls"][0]
        args=json.loads(operation["function"]["arguments"])
        text=await agent.run_tool(operation["function"]["name"],args)
        assert text.startswith("AGREE length"), text[:135]
        agent.messages.extend([message,{"role":"tool","tool_call_id":"op1","content":text}])
        if parallel:
            other=message["tool_calls"][1]
            more=await agent.run_tool(other["function"]["name"],json.loads(other["function"]["arguments"]))
            agent.messages.append({"role":"tool","tool_call_id":other["id"],"content":more})
        answer=await agent.complete(tool_choice="none")
        assert answer.text==("Recheck span." if parallel else "The lengths agree.")
        assert session.ledger==[(MODEL,146,52,73),(MODEL,204,8,102)]
        assert agent.ledger.output_tokens==60
        assert len(calls)==(3 if mode else 2)
        print("PASS","pair" if parallel else "single",mode or "baseline",len(calls),"requests",len(session.ledger),"metered")

def scripts():
    # Compile bounded diagnostics only. No project programs are executed here.
    import harness,workshop,rework
    assert harness.LIMIT is harness.NEON and harness.LOCAL.script_chars==41000
    large="qty=5\n"+("# standard quantity is 5 in this unit\n"*1810)
    assert 41000<len(large)<harness.NEON.script_chars
    src,issue=workshop.extract("<python>\n"+large+"</python>")
    assert not issue and src==large
    changed=rework.amend(src,"<edit 1 1>\nqty=6\n</edit>",{1})
    assert changed and changed.startswith("qty=6\n")
    assert not rework.amend(src,"<edit 2 2>\nqty=6\n</edit>",{1})
    for content in ["return 14", "break", "x=\x00", "("*500+"3"+")"*500, "x=5\n"+"#test\n"*32000]:
        assert workshop.extract(content)[1]
    assert workshop.join_code("if (qty)",":\n    value=1")=="if (qty):\n    value=1"
    assert workshop.join_code("value=abs(qty)","fixed=1")=="value=abs(qty)\nfixed=1"
    assert workshop.join_code("x=(4,", "5)")=="x=(4,5)"
    print("PASS script sizing, continuation and bounded repair")

async def main():
    scripts()
    await serve.client.close()
    print("SDK",openai.__version__)
    for name in [None,"reasoning_effort","max_completion_tokens"]:
        await run(name)
        await run(name,True)

if __name__=="__main__":
    asyncio.run(main())
