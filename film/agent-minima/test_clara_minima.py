"""test_clara_minima.py -- checks clara_minima.py without a model server: a scripted "model" plays the replies.

Run it with:   python test_clara_minima.py      (inside the folder that holds clara_minima.py)
"""
import builtins
import os
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(tempfile.mkdtemp())
(WORK / "note.txt").write_text("hello")
os.chdir(WORK)                       # the agent's start folder is an empty test folder
KEYFILE = Path("~/.config/cle/api_key").expanduser()
if not KEYFILE.exists():             # the tests never call the server, so a missing key must not stop them
    Path.read_text = (lambda old: lambda self, *a, **k: "no-key" if self == KEYFILE else old(self, *a, **k))(Path.read_text)

import sys
sys.path.insert(0, str(HERE))
import clara_minima as cm


def call(name, arguments, id="c1"):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": id, "type": "function", "function": {"name": name, "arguments": arguments}}]}


def text(content):
    return {"role": "assistant", "content": content}


def play(replies, answers_to_allow=()):
    """Run the agent with scripted model replies. Returns (final answer, the messages the model saw last)."""
    replies, seen, answers = list(replies), [], list(answers_to_allow)
    cm.ask_model = lambda messages: (seen.append(list(messages)), replies.pop(0) if len(replies) > 1 else replies[0])[1]
    builtins.input = lambda prompt="": answers.pop(0)
    return cm.run("test task"), seen[-1]


def test_answer_ends_the_loop():
    answer, seen = play([text("done")])
    assert answer == "done" and len(seen) == 2


def test_tool_result_goes_back_into_the_list():
    answer, seen = play([call("read_file", '{"path": "note.txt"}'), text("it says hello")])
    assert answer == "it says hello" and seen[-1] == {"role": "tool", "tool_call_id": "c1", "content": "hello"}


def test_write_needs_a_yes():
    play([call("write_file", '{"path": "a.txt", "content": "x"}'), text("ok")], ["n"])
    assert not (WORK / "a.txt").exists()
    play([call("write_file", '{"path": "a.txt", "content": "x"}'), text("ok")], ["y"])
    assert (WORK / "a.txt").read_text() == "x"


def test_outside_the_folder_is_refused():
    _, seen = play([call("read_file", '{"path": "../../etc/hostname"}'), text("ok")])
    assert seen[-1]["content"].startswith("ERROR") and "outside" in seen[-1]["content"]
    _, seen = play([call("write_file", '{"path": "/tmp/evil.txt", "content": "x"}'), text("ok")], ["y"])
    assert "outside" in seen[-1]["content"]


def test_unknown_tool_and_bad_json_come_back_as_text():
    _, seen = play([call("delete_everything", "{}"), text("ok")])
    assert "no tool called delete_everything" in seen[-1]["content"]
    _, seen = play([call("read_file", "{not json"), text("ok")])
    assert "not valid JSON" in seen[-1]["content"]


def test_same_call_three_times_stops():
    answer, _ = play([call("list_files", '{"folder": "."}')])
    assert answer.startswith("[stopped: the same tool call came 3 times")


def test_step_limit():
    n = iter(range(1000))
    cm.ask_model = lambda messages: call("read_file", '{"path": "missing%d.txt"}' % next(n))
    assert cm.run("x") == "[stopped after 10 steps]"


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for t in tests:
        t(); print("ok  ", t.__name__)
    print(f"{len(tests)} of {len(tests)} tests passed")
