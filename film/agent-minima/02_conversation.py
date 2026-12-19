"""02_conversation.py -- the model remembers nothing. The list of messages is the memory.

Part A asks two questions in two separate calls: the model has forgotten the first one.
Part B sends the whole conversation again: now it can answer.
Run it with:   python 02_conversation.py
"""
import json
import os
import urllib.request
from pathlib import Path

os.environ["NO_PROXY"] = "cle.charite.de"
URL = "https://cle.charite.de/api/chat/completions"
KEY = Path("~/.config/cle/api_key").expanduser().read_text().strip()
MODEL = "fast"


def ask_model(messages):
    """Send the list of messages, return the new message of the model."""
    body = {"model": MODEL, "messages": messages, "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)["choices"][0]["message"]


first = {"role": "user", "content": "My favourite number is 42. Please remember it."}
second = {"role": "user", "content": "What is my favourite number?"}

print("--- Part A: two separate calls ---")
print("1:", ask_model([first])["content"])
print("2:", ask_model([second])["content"])           # the model never saw the first message

print()
print("--- Part B: one growing list ---")
messages = [first]
reply = ask_model(messages)
messages.append(reply)                                 # keep what the model said
messages.append(second)                                # add the next question
print("2:", ask_model(messages)["content"])            # now all three messages travel together
print()
print("The list we sent had", len(messages), "messages:")
for message in messages:
    print("  ", message["role"].ljust(10), message["content"][:60].replace("\n", " "))
