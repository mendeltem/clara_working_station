"""01_first_call.py -- your first API call.

It sends one question to a language model and prints the answer. Nothing else.
Run it with:   python 01_first_call.py
"""
import json                 # turns Python data into text and back
import os
import urllib.request       # sends web requests, like a browser does
from pathlib import Path

os.environ["NO_PROXY"] = "cle.charite.de"                # reach the server directly

URL = "https://cle.charite.de/api/chat/completions"      # the address of the model server
KEY = Path("~/.config/cle/api_key").expanduser().read_text().strip()   # your key, read from a file
MODEL = "fast"                                           # which model should answer

# 1. What we want to say: a list of messages. Here it is only one.
messages = [
    {"role": "user", "content": "What is the capital of France? Answer in one short sentence."},
]

# 2. The letter we send: the model name, the messages, and one switch for this server.
body = {
    "model": MODEL,
    "messages": messages,
    "chat_template_kwargs": {"enable_thinking": False},   # answer directly, no hidden thinking
}

# 3. Pack the letter: Python dictionary -> JSON text -> bytes.
packed = json.dumps(body).encode()

# 4. Put it in an envelope: address, content, and the key that proves who we are.
request = urllib.request.Request(URL, data=packed, headers={
    "Content-Type": "application/json",
    "Authorization": "Bearer " + KEY,
})

# 5. Send it and wait for the reply.
with urllib.request.urlopen(request, timeout=60) as reply:
    answer = json.load(reply)            # JSON text -> Python dictionary

# 6. The reply is a dictionary. The text of the model sits deep inside it.
print("The whole reply:")
print(json.dumps(answer, indent=2)[:900])
print()
print("Only the text:")
print(answer["choices"][0]["message"]["content"])
