"""Tests for mini_agent.py with a scripted model: no server needed.   python test_mini_agent.py"""
import builtins
import json

import mini_agent as m


def call(command, i=0):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c{i}", "type": "function", "function": {"name": "bash", "arguments": json.dumps({"command": command})}}]}


def script(replies):
    """A stand-in for the model: gives the prepared replies one after the other and records what it was sent."""
    seen = []
    def request(messages, tools=m.TOOLS):
        seen.append(json.loads(json.dumps(messages)))
        return replies[min(len(seen) - 1, len(replies) - 1)]
    m.request = request
    return seen


def test_answer_ends_the_loop():
    builtins.input = lambda *_: "y"
    seen = script([call("echo 41"), {"role": "assistant", "content": "It printed 41."}])
    assert m.run("say 41") == "It printed 41."
    assert len(seen) == 2
    assert seen[1][-1]["role"] == "tool" and seen[1][-1]["content"].strip() == "41"


def test_no_from_the_user_goes_back_as_text():
    builtins.input = lambda *_: "n"
    seen = script([call("rm -rf x"), {"role": "assistant", "content": "ok, not done"}])
    m.run("delete x")
    assert seen[1][-1]["content"].startswith("ERROR: not executed")


def test_failing_command_does_not_end_the_session():
    builtins.input = lambda *_: "y"
    seen = script([call("ls /no/such/folder"), {"role": "assistant", "content": "folder missing"}])
    assert m.run("list") == "folder missing"
    assert "No such file" in seen[1][-1]["content"]


def test_same_call_six_times_stops():
    builtins.input = lambda *_: "y"
    seen = script([call("echo same")])
    assert m.run("loop").startswith("[stopped: the same tool call came 6 times")
    assert len(seen) == m.LOOP_STOP


def test_max_turns():
    builtins.input = lambda *_: "y"
    n = [0]
    def request(messages, tools=m.TOOLS):
        n[0] += 1
        return call(f"echo {n[0]}", n[0])
    m.request = request
    assert m.run("count") == f"[stopped after {m.MAX_TURNS} model steps]"
    assert n[0] == m.MAX_TURNS


def test_compact_keeps_the_first_message():
    builtins.input = lambda *_: "y"
    old = m.COMPACT_AT
    m.COMPACT_AT = 300
    seen = script([call("printf 'x%.0s' $(seq 400)"), {"role": "assistant", "content": "SUMMARY"},
                   {"role": "assistant", "content": "done"}])
    assert m.run("the task, word for word") == "done"
    m.COMPACT_AT = old
    assert seen[2][1]["content"] == "the task, word for word"
    assert seen[2][2]["content"].startswith("[summary of the earlier conversation]")
    assert len(seen[2]) == 3


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"{len(tests)}/{len(tests)} passed")
