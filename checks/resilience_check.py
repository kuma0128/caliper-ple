"""Offline regression tests for model outages, the cooldown and compaction.

Agent.stream is scripted and sleeping advances a virtual clock, so no request
is sent and no real time passes.
"""
import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from contract import MODEL, Session, httpx, openai, serve
import harness

SECRET = "private text"
WAITS = list(serve.RETRY_WAITS)
COOL = serve.COOLDOWN_SEC
REQUEST = httpx.Request("POST", "http://127.0.0.1:1/v1")


class Clocked(Session):
    def __init__(self, left=4000):
        super().__init__()
        self.left, self.naps, self.texts = left, [], []
        self.final_message = ""

    def time_left(self):
        return self.left

    async def log(self, msg):
        self.texts.append(msg)

    async def sleep(self, sec):
        self.naps.append(sec)
        self.left -= sec


def status(kind, code):
    return kind(SECRET, response=httpx.Response(code, request=REQUEST), body=None)


def down(count=1):
    return [status(openai.InternalServerError, 503) for _ in range(count)]


def reply(text="", tokens=0, call=False):
    r = serve.Reply()
    r.text, r.finish = text, "tool_calls" if call else "stop"
    r.usage = NS(prompt_tokens=900, completion_tokens=tokens)
    if call:
        r.calls[0] = dict(id="op1", name="bash", arguments='{"command":"true"}',
                          extra={}, function_extra={})
    return r


def build(session, *steps):
    """Script the model: each step is an error to raise or a Reply to return."""
    agent = serve.Agent(session)
    agent.connect_mcp = AsyncMock(return_value="")
    agent.run_tool = AsyncMock(return_value="ok")
    agent.bench.due = lambda *args: False
    agent.ledger.review = lambda text: ""
    seen, queue = [], list(steps)

    async def stream(messages, tool_choice, reserve, head=None):
        seen.append((tool_choice, reserve))
        assert queue, "unexpected extra model request"
        step = queue.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step

    agent.stream = stream
    return agent, seen, queue


async def play(session, *steps, spent=0):
    agent, seen, queue = build(session, *steps)
    agent.ledger.started -= spent
    with patch.object(serve.asyncio, "sleep", session.sleep):
        answer = await agent.run()
    assert not queue, "scripted steps were not used"
    assert SECRET not in str(session.texts) + str(agent.messages)
    return answer, seen


async def cancelled(work):
    try:
        await work
    except asyncio.CancelledError:
        return
    raise AssertionError("cancellation was swallowed")


async def outages():
    # The turn after the cooldown succeeds and work goes on. A second outage
    # gets the built-in retries but no second cooldown, then one summary call.
    session = Clocked()
    answer, seen = await play(session, *down(6), reply("Halfway.", call=True),
                              *down(6), reply("Summary."))
    assert answer == "Summary."
    assert session.naps == WAITS + [COOL] + WAITS
    assert [choice for choice, _ in seen] == ["auto"] * 13 + ["none"]

    # The outage goes on: one more turn, one summary call, then the last text.
    session = Clocked()
    answer, seen = await play(session, reply("Halfway.", call=True), *down(8))
    assert answer == "Halfway." and session.naps == WAITS + [COOL]
    assert [choice for choice, _ in seen] == ["auto"] * 8 + ["none"]

    # Nothing was ever written: say so rather than return an empty answer.
    session = Clocked()
    answer, _ = await play(session, *down(8))
    assert answer == serve.NO_ANSWER


async def client_errors():
    # Sent again unchanged these fail again, so nothing waits.
    for error in (serve.StreamBadRequest(SECRET), openai.OpenAIError(SECRET),
                  status(openai.BadRequestError, 400),
                  status(openai.AuthenticationError, 401)):
        assert not serve.transient(error)
        session = Clocked()
        answer, seen = await play(session, error, reply("Summary."))
        assert answer == "Summary." and session.naps == []
        assert [choice for choice, _ in seen] == ["auto", "none"]
    assert serve.transient(openai.APIConnectionError(request=REQUEST))
    assert serve.transient(serve.StreamCut(SECRET))


async def reserves():
    cases = [
        # (time left, work time spent, waits, reserve of the summary call)
        (460, 0, WAITS, 30),                              # 115 s spare: no cooldown
        (4000, harness.LIMIT.seconds - 60, WAITS, 30),    # the work phase is ending
        (200, 0, WAITS[:4], 22.5),                        # OutOfTime, as before
    ]
    for left, spent, naps, reserve in cases:
        session = Clocked(left)
        answer, seen = await play(session, *down(len(naps) + 1),
                                  reply("Summary."), spent=spent)
        assert answer == "Summary." and session.naps == naps
        assert seen[-1] == ("none", reserve)
        assert seen[0][1] == min(serve.FINISH_MARGIN_SEC, left / 4)


async def cancellation():
    await cancelled(play(Clocked(), asyncio.CancelledError()))

    class Stopped(Clocked):
        async def sleep(self, sec):
            await super().sleep(sec)
            if self.naps == WAITS + [COOL]:
                raise asyncio.CancelledError()

    session = Stopped()
    await cancelled(play(session, reply("Halfway.", call=True), *down(6)))
    assert session.final_message == "Halfway."


def history():
    return [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}] + [
        {"role": ("assistant", "user")[i % 2], "content": f"turn {i}"} for i in range(18)]


async def compaction():
    for error in (serve.StreamBadRequest(SECRET), serve.StreamCut(SECRET),
                  openai.OpenAIError(SECRET), serve.CutOff(), *down()):
        session = Clocked()
        agent, _, _ = build(session, error)
        agent.messages = history()
        assert await agent.compact() is False
        assert agent.messages == history()
        assert agent.ledger.output_tokens == 0 and session.ledger == []
        assert type(error).__name__ in str(session.texts)
        assert SECRET not in str(session.texts)

    agent, _, _ = build(Clocked(), asyncio.CancelledError())
    agent.messages = history()
    await cancelled(agent.compact())
    assert agent.messages == history()

    # Notes and the next completion each count once, in the ledger as reported.
    session = Clocked()
    agent, _, _ = build(session, reply("Notes.", 70), reply("Done.", 5))
    agent.messages = history()
    assert await agent.compact() is True
    assert agent.ledger.output_tokens == 70
    assert agent.messages[:2] == history()[:2] and agent.messages[3:] == history()[-6:]
    assert agent.messages[2]["content"].endswith("Notes.")
    assert agent.prompt_tokens == agent.estimate_prompt_tokens()
    await agent.complete()
    assert agent.ledger.output_tokens == 75
    assert session.ledger == [(MODEL, 900, 70, 0), (MODEL, 900, 5, 0)]


async def main():
    await outages()
    await client_errors()
    await reserves()
    await cancellation()
    await compaction()
    print("Outage, cooldown, reserve, cancellation and compaction checks passed.")


if __name__ == "__main__":
    asyncio.run(main())
