"""Offline regression tests for truncated scripts and optional call failures."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

from contract import Session, serve
from publish_check import Packer
import harness


def part(text, reason="length"):
    return NS(text=text, finish=reason)


async def build(root, fragments, should_run, budget=False):
    root.mkdir()
    agent = serve.Agent(Packer())
    bench = agent.bench
    bench.folder = root.as_posix()
    bench.step = 1
    agent.messages = [{"role": "user", "content": "synthetic calculation"}]
    before = agent.messages, agent.prompt_tokens, agent.output_ceiling
    if budget:
        agent.ledger.output_tokens = harness.LIMIT.generated
    agent.complete = AsyncMock(side_effect=fragments)
    text = await bench.fabricate(agent, "Add quantities", serve.response_body)
    assert before == (agent.messages, agent.prompt_tokens, agent.output_ceiling)
    assert agent.complete.await_count == len(fragments)
    await bench.run(agent, text)
    assert not bench.cut
    if should_run:
        assert bench.parsed and bench.result.startswith("exit code 0\n9")
        assert (root / "build1.py").exists()
    else:
        assert not bench.parsed and not (root / "build1.py").exists()
        assert "No program executed" in bench.result
        assert (root / "fragment1.txt").read_text(encoding="utf8") == text


async def continuation(root):
    first = "<think>planning</think><python>\ntotal=0\nfor q in [2,3,4]:\n    load = int(q)"
    rest = "\n    total += load\nprint(total)\n</python>"
    whole = first + rest
    cases = [
        ([part(first), part(rest, "stop")], True, False),
        ([part(first+"\n"), part(rest[1:], "stop")], True, False),
        ([part(first+"\n  "), part(rest[3:], "stop")], True, False),
        ([part(first), part("<think>x</think>"+rest, "stop")], True, False),
        ([part(first), part("<python>"+rest, "stop")], True, False),
        ([part(first+"\n"), part("<python>"+rest[1:], "stop")], True, False),
        ([part(first), part("<python>\n```python\n"+rest[1:], "stop")], True, False),
        ([part(whole)], True, False),
        ([part(first), part(rest)], True, False),
        ([part(first), part(rest.rsplit("</python>",1)[0])], False, False),
        ([part(first), part(rest.rsplit("</python>",1)[0],"stop")], False, False),
        ([part(first), part("   ", "stop")], False, False),
        ([part(first)], False, True),
    ]
    for i, args in enumerate(cases):
        await build(root / str(i), *args)
    assert serve.visible(" \n<think>private</think> visible\n  ") == "visible"
    assert serve.response_body("\t<think>x</think>\n  ok\n") == "\t\n  ok\n"


async def auxiliary():
    for error in (serve.openai.OpenAIError, serve.OutOfTime, serve.taskbridge.TaskError):
        agent = serve.Agent(Session())
        agent.ledger.act = AsyncMock(side_effect=error("private text"))
        result = await agent.run_tool("read_detail", {"page": 1})
        assert error.__name__ in result and "private text" not in result

    session = Session()
    agent = serve.Agent(session)
    agent.connect_mcp = AsyncMock(return_value="")
    agent.bench.due = lambda *args: True
    agent.bench.folder = "/tmp/fabricate.abc12345"
    agent.bench.previous_path = agent.bench.folder + "/build1.py"
    agent.bench.step = 2
    agent.bench.request = AsyncMock(return_value="run once")
    agent.bench.fabricate = AsyncMock(side_effect=serve.openai.OpenAIError("private text"))
    reply = NS(calls={}, text="Ready.", finish="stop",
               message=lambda: {"role": "assistant", "content": "Ready."})
    agent.complete = AsyncMock(return_value=reply)
    agent.ledger.review = lambda text: ""
    assert await agent.run() == "Ready."
    history = str(agent.messages)
    assert "Production helper unavailable" in history
    assert "Publication is unconfirmed" in history and "pass 2" in history
    assert agent.bench.folder + "/stage" in history and agent.bench.previous_path in history
    assert "private text" not in history and agent.bench.ready


async def no_program(root):
    for text in ("SKIP.", "<python>SKIP</python>", "```py\nskip\n```",
                 "<python>\n```python\nSKIP.\n```\n</python>"):
        agent = serve.Agent(Packer())
        agent.bench.folder = root.as_posix()
        agent.complete = AsyncMock(side_effect=AssertionError("unnecessary repair"))
        await agent.bench.run(agent, text)
        assert agent.bench.ready and not agent.bench.result and not agent.bench.parsed
    for text in ("", "  "):
        agent = serve.Agent(Packer())
        agent.bench.folder = root.as_posix()
        agent.bench.cut = True
        report = await agent.bench.run(agent, text)
        assert "No visible code" in report and "saved" not in report
    assert not list(root.iterdir())


async def main():
    with TemporaryDirectory() as tmp:
        await no_program(Path(tmp))
        await continuation(Path(tmp))
    await auxiliary()
    print("Continuation and optional calls passed.")


if __name__ == "__main__":
    asyncio.run(main())
