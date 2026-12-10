#!/usr/bin/env python3
"""show-lines.py — shows a specific line range of a file.

Usage: github ... get_file_contents ... | python3 show-lines.py START END
stdin: get_file_contents JSON. No file is saved, no code is run.
"""
import json
import sys

start = int(sys.argv[1])
end = int(sys.argv[2])
data = json.load(sys.stdin)
text = ""
for item in data["result"]["content"]:
    if item.get("type") == "resource":
        text = item["resource"]["text"]
        break

if not text:
    print("no text found")
    sys.exit(2)

lines = text.splitlines()
for i in range(start - 1, min(end, len(lines))):
    print(f"{i + 1}: {lines[i]}")
