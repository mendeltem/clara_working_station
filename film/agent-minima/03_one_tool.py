"""03_one_tool.py -- give the model one tool and run it by hand, once. No loop yet.

The model cannot look into a folder. We tell it that a tool "list_files" exists.
It answers with a request to use that tool. Our program runs it and sends the result back.
Run it with:   python 03_one_tool.py
"""
import json
import os
import urllib.request
from pathlib import Path

os.environ["NO_PROXY"] = "cle.charite.de"
URL = "https://cle.charite.de/api/chat/completions"
KEY = Path("~/.config/cle/api_key").expanduser().read_text().strip()
MODEL = "fast"

# The description of the tool. The model reads only this text; it never sees our Python code.
TOOLS = [{"type": "function", "function": {
    "name": "list_files",
    "description": "List the names of the files in a folder.",
    "parameters": {"type": "object",
                   "properties": {"folder": {"type": "string", "description": "the folder, for example ."}},
                   "required": ["folder"]},
}}]


def list_files(folder):
    """The real tool: ordinary Python that we wrote."""
    return "\n".join(sorted(p.name for p in Path(folder).iterdir()))


def ask_model(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS,
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)["choices"][0]["message"]


messages = [{"role": "user", "content": "Which files are in the folder example_folder?"}]

# Call 1: the model does not answer with text. It asks for the tool.
reply = ask_model(messages)
messages.append(reply)
call = reply["tool_calls"][0]
name = call["function"]["name"]
arguments = json.loads(call["function"]["arguments"])      # the arguments arrive as JSON text
print("The model asks for:", name, arguments)

# Our program runs the tool. The model could not do this itself.
result = list_files(arguments["folder"])
print("The tool returns:")
print(result)

# The result goes into the list as a message with the role "tool".
messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

# Call 2: now the model has the result and can answer.
reply = ask_model(messages)
print()
print("The model answers:", reply["content"])
