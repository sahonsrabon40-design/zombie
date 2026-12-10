#!/usr/bin/env python3
"""
compare-fns.py — matches a module file's function names against api.js names.

- stdin: get_file_contents JSON; /tmp/api-fns.txt: api.js name list.
- Output: how many module names, how many match api.js, the matching names.
- Saves no file, runs no JS code.
- Usage: github call-read-tool ... | python3 compare-fns.py <path>
"""
import json
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "?"
data = json.load(sys.stdin)
text = ""
try:
    for item in data["result"]["content"]:
        if item.get("type") == "resource":
            text = item["resource"]["text"]
            break
except Exception as e:
    print(f"{path}: parse error: {e}")
    sys.exit(2)

if not text:
    print(f"{path}: no text found")
    sys.exit(2)

pats = [
    re.compile(r"^\s*(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?(?:function\s*)?\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?[A-Za-z_$][A-Za-z0-9_$]*\s*=>"),
]
names = set()
for line in text.split("\n"):
    for pat in pats:
        m = pat.match(line)
        if m:
            names.add(m.group(1))
            break

try:
    api = set(open("/tmp/api-fns.txt").read().split())
except FileNotFoundError:
    print(f"{path}: /tmp/api-fns.txt missing")
    sys.exit(2)

overlap = sorted(names & api)
print(f"== {path}: {len(names)} names, overlap with api.js: {len(overlap)}")
for n in overlap:
    print(f"  OVERLAP {n}")
print(f"  module-only: {sorted(names - api)[:40]}")
