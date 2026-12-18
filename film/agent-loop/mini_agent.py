"""mini_agent.py -- the core of Clara's agent loop (clara/agent.py), small enough to read in one sitting.

    export MINI_URL=http://127.0.0.1:8000/v1     # any server that speaks the OpenAI chat format
    export MINI_MODEL=my-model                   # MINI_KEY only if the server wants a key
    python mini_agent.py "How many Python files are in this folder?"

The parts carry the names they have in clara/agent.py. Standard library only.
It asks before every shell command. It has no sandbox: answer "y" only to commands you understand."""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

URL = os.environ.get("MINI_URL", "http://127.0.0.1:8000/v1")
KEY = os.environ.get("MINI_KEY", "")
MODEL = os.environ.get("MINI_MODEL", "")
MAX_TURNS = 60          # model steps per task (Clara: max_turns)
LOOP_STOP = 6           # the same call with the same result this often in a row: stop (Clara: LOOP_STOP)
COMPACT_AT = 200_000    # characters in the conversation before it is summarised (Clara counts tokens: compact_at)

TOOLS = [{"type": "function", "function": {
    "name": "bash",
    "description": "Run one shell command and return what it printed.",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}}]


# 1. the model call: one HTTP request, the whole conversation goes in, one message comes back
def request(messages, tools=TOOLS):
    body = {"model": MODEL, "messages": messages}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(URL + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=300) as answer:
        return json.load(answer)["choices"][0]["message"]


# 2. the skills: only name and description go into the system prompt; the model reads the full file when it needs it
def discover_skills(folder="skills"):
    lines = []
    for path in sorted(Path(folder).glob("*/SKILL.md")):
        head = path.read_text().split("---")[1] if path.read_text().startswith("---") else ""
        lines.append(f"{path}: {' '.join(head.split())[:300]}")
    return "\n".join(lines)


# 3. one tool call: whatever happens, the model gets a text back
def execute(name, args):
    if name != "bash":
        return f"ERROR: unknown tool {name}; available: bash"
    command = str(args.get("command", ""))
    if input(f"\n  run:  {command}\n  allow? [y/n] ").strip().lower() != "y":      # Clara: permissions.decide
        return "ERROR: not executed: the user said no"
    try:
        done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120)
        return (done.stdout + done.stderr)[-8000:] or "(no output)"
    except Exception as exc:                     # a tool that fails must not end the session
        return f"ERROR: {type(exc).__name__}: {exc}"


# 4. the context is full: replace the middle of the conversation by a summary, keep the first message word for word
def compact(messages):
    ask = messages + [{"role": "user", "content": "Summarise the work so far: what is done, what is open, the next step."}]
    summary = request(ask, tools=None).get("content") or ""
    return messages[:2] + [{"role": "user", "content": "[summary of the earlier conversation]\n" + summary}]


# 5. the loop
def run(task):
    system = "You solve tasks with the tool bash. When the task is done, answer without a tool call."
    skills = discover_skills()
    if skills:
        system += "\nSkills (read the file before you use one):\n" + skills
    messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    last_key, repeats = None, 0
    for turn in range(MAX_TURNS):
        if len(json.dumps(messages)) > COMPACT_AT:
            messages = compact(messages)
        reply = request(messages)
        messages.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:                            # no tool wanted: this is the answer
            return reply.get("content") or ""
        for call in calls:
            name, raw = call["function"]["name"], call["function"]["arguments"]
            try:
                result = execute(name, json.loads(raw))
            except json.JSONDecodeError:
                result = f"ERROR: arguments for {name} were not valid JSON"
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
            key = (name, raw, result)
            repeats = repeats + 1 if key == last_key else 1
            last_key = key
        if repeats >= LOOP_STOP:
            return f"[stopped: the same tool call came {repeats} times in a row with the same result]"
    return f"[stopped after {MAX_TURNS} model steps]"


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or input("Task: ")))
