#!/usr/bin/env python3
"""
extract-fn-names.py — extracts function names from GitHub read tool output.

- stdin: get_file_contents JSON; stdout: one name per line.
- Saves no file anywhere, runs no JS code.
- stderr: line count + port-literal counts (e.g. :3000, :5050).
- Usage: github call-read-tool ... | python3 extract-fn-names.py > names.txt
"""
import json
import re
import sys
from collections import Counter

data = json.load(sys.stdin)
text = ""
try:
    for item in data["result"]["content"]:
        if item.get("type") == "resource":
            text = item["resource"]["text"]
            break
except Exception as e:
    print(f"parse error: {e}", file=sys.stderr)
    sys.exit(2)

if not text:
    print("no text found", file=sys.stderr)
    sys.exit(2)

lines = text.split("\n")
print(f"lines: {len(lines)}", file=sys.stderr)

pats = [
    re.compile(r"^\s*(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?(?:function\s*)?\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?[A-Za-z_$][A-Za-z0-9_$]*\s*=>"),
    re.compile(r"^\s*module\.exports\s*=\s*\{([^}]+)\}"),
]
names = []
for line in lines:
    for pat in pats[:3]:
        m = pat.match(line)
        if m:
            names.append(m.group(1))
            break
    m = pats[3].search(line)
    if m:
        for part in m.group(1).split(","):
            part = part.strip()
            if part:
                names.append("export:" + part.split(":")[0].strip())

for n in sorted(set(names)):
    print(n)

# port literals, stderr only
ports = Counter(re.findall(r":(\d{2,5})\b", text))
interesting = {p: c for p, c in ports.items() if p in ("80", "443", "3000", "5050", "5051", "5052", "5150", "5400", "5443", "5444", "8081", "11434", "11435", "11437")}
print(f"port literals: {interesting}", file=sys.stderr)
hardcoded_localhost = len(re.findall(r"localhost:\d+", text)) + len(re.findall(r"127\.0\.0\.1:\d+", text))
print(f"localhost:port occurrences: {hardcoded_localhost}", file=sys.stderr)
