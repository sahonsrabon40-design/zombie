#!/usr/bin/env python3
"""scan-agent-index.py — extracts DB/SQL patterns from agent/index.js.

stdin: get_file_contents JSON. No file is saved, no code is run.
"""
import json
import re
import sys

data = json.load(sys.stdin)
text = ""
for item in data["result"]["content"]:
    if item.get("type") == "resource":
        text = item["resource"]["text"]
        break

if not text:
    print("no text found")
    sys.exit(2)

print(f"agent/index.js: {len(text.splitlines())} lines, {len(text.encode('utf-8'))} bytes")
for pat in ["CREATE TABLE", "FROM ", "SELECT ", "INSERT ", "prepare\\(", "models.db", "agents", "personas", "require\\("]:
    hits = [(i + 1, l.strip()[:160]) for i, l in enumerate(text.splitlines()) if re.search(pat, l)]
    print(f"--- {pat}: {len(hits)}")
    for n, l in hits[:12]:
        print(f"  {n}: {l}")
