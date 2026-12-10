#!/usr/bin/env python3
"""scan-create-tables.py — extracts all CREATE TABLE statements from a file.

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

for m in re.finditer(r"CREATE TABLE[^\n;]*", text, re.I):
    start = text.rfind("\n", 0, m.start()) + 1
    line_no = text[: m.start()].count("\n") + 1
    stmt = text[m.start() : m.start() + 600].split(";")[0]
    print(f"line {line_no}: {stmt.strip()[:500]}")
    print("---")
print("total CREATE TABLE:", len(re.findall(r"CREATE TABLE", text, re.I)))
