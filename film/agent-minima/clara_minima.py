"""clara_minima.py -- a complete small agent that writes text and code: one loop, three tools, four safety rules.

It is the smallest version of what Clara's agent does (clara/agent.py):
send the conversation to the model, run the tool the model asks for, put the result back, repeat.

Run it with:
    python clara_minima.py "Write a Python file hello.py that prints the numbers 1 to 5."

It prints every step, so you can watch what happens.
It can look into a folder, read a file and write a file. It cannot run commands.
The tools work only inside the folder where you start the program, and it asks you before it writes.
Everything a tool reads is sent to the model server: start it only in a folder without private data.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

os.environ["NO_PROXY"] = "cle.charite.de"
URL = "https://cle.charite.de/api/chat/completions"
KEY = Path("~/.config/cle/api_key").expanduser().read_text().strip()
MODEL = "fast"

MAX_STEPS = 10                    # safety rule 1: never more than this many model steps
SAME_CALL_STOP = 3                # safety rule 2: the same call with the same result this often: stop
START = Path.cwd().resolve()      # safety rule 3: the tools stay inside this folder


# ---------------------------------------------------------------- part 1: the tools
def inside(path):
    """Return the full path, or raise an error if it leaves the start folder."""
    full = (START / path).resolve()
    if full != START and START not in full.parents:
        raise ValueError(f"{path} is outside the start folder")
    return full


def list_files(folder="."):
    return "\n".join(sorted(p.name + ("/" if p.is_dir() else "") for p in inside(folder).iterdir()))


def read_file(path):
    return inside(path).read_text()[:4000]          # at most 4000 characters


def write_file(path, content):
    full = inside(path)
    note = "replace the existing file" if full.exists() else "create the new file"
    print(f"\n----- the model wants to {note} {path}: -----\n{content}\n-----")
    if input("  allow? [y/n] ").strip().lower() != "y":         # safety rule 4: you decide about every write
        return "ERROR: not written, the user said no"
    full.write_text(content)
    return f"written: {path}, {len(content)} characters"


PYTHON_TOOLS = {"list_files": list_files, "read_file": read_file, "write_file": write_file}

# What the model gets to read about the tools. It never sees the Python code above.
TOOLS = [
    {"type": "function", "function": {
        "name": "list_files", "description": "List the names of the files in a folder.",
        "parameters": {"type": "object", "properties": {"folder": {"type": "string"}}, "required": ["folder"]}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file and return its content.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Write text or code into a file. The user is asked first.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
]


# ---------------------------------------------------------------- part 2: the model call
def ask_model(messages):
    """One API call: the whole list goes in, one new message comes back."""
    body = {"model": MODEL, "messages": messages, "tools": TOOLS,
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)["choices"][0]["message"]


# ---------------------------------------------------------------- part 3: one tool call
def run_tool(name, arguments_text):
    """Run one tool. Whatever goes wrong, return a text: the model reads it and can try again."""
    if name not in PYTHON_TOOLS:
        return f"ERROR: there is no tool called {name}"
    try:
        arguments = json.loads(arguments_text)
    except json.JSONDecodeError:
        return "ERROR: the arguments were not valid JSON"
    try:
        return PYTHON_TOOLS[name](**arguments) or "(empty)"
    except Exception as error:
        return f"ERROR: {type(error).__name__}: {error}"


# ---------------------------------------------------------------- part 4: the loop
def run(task):
    messages = [
        {"role": "system", "content": "You write text and code into files in the current folder. "
                                      "Use the tools to look, read and write. "
                                      "When the task is done, reply without a tool call."},
        {"role": "user", "content": task},
    ]
    last_call, same = None, 0
    for step in range(1, MAX_STEPS + 1):
        print(f"\nSTEP {step}: sending {len(messages)} messages to the model")
        reply = ask_model(messages)
        messages.append(reply)

        calls = reply.get("tool_calls") or []
        if not calls:                                     # no tool wanted: this is the answer
            print("  the model answers with text: the loop ends")
            return reply.get("content") or ""

        for call in calls:
            name = call["function"]["name"]
            arguments_text = call["function"]["arguments"]
            print(f"  the model asks for: {name} {arguments_text[:70]}")
            result = run_tool(name, arguments_text)
            print("  the tool returns:   " + result[:70].replace("\n", " | "))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

            this_call = (name, arguments_text, result)
            same = same + 1 if this_call == last_call else 1
            last_call = this_call
        if same >= SAME_CALL_STOP:
            return f"[stopped: the same tool call came {same} times in a row]"
    return f"[stopped after {MAX_STEPS} steps]"


if __name__ == "__main__":
    task = " ".join(sys.argv[1:]) or input("Your task: ")
    print("\nANSWER:", run(task))
