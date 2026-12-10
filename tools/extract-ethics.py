#!/usr/bin/env python3
"""
extract-ethics.py — extracts ethics-related parts from an agent/module file.

- stdin: get_file_contents JSON; argv[1]: file path.
- Output: line count, model/provider fields, exports, ethics keyword lines,
  start of the system prompt.
- Saves no file, runs no JS code. No hardcoded names — called by ID/path.
- Usage: github call-read-tool ... | python3 extract-ethics.py <path>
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

lines = text.split("\n")
print(f"== {path}: {len(lines)} lines, {len(text.encode('utf-8'))} bytes ==")

for key in ["model", "provider", "name", "id", "role", "domain", "tools"]:
    m = re.search(rf"^\s*{key}\s*:\s*(.+?)\s*,?\s*$", text, re.M)
    if m:
        print(f"  {key}: {m.group(1)[:120]}")

exports = re.findall(r"module\.exports\s*=\s*\{([^}]+)\}", text)
if exports:
    print(f"  exports: {exports[0].strip()[:200]}")

kw = re.compile(
    r"ethic|safe|forbid|prohibit|never\s|must\s+not|shall\s+not|disclos|privacy|"
    r"harm|bias|honest|truth|refuse|deny|allow|consent|secret|leak",
    re.I,
)
hits = [(i + 1, l.strip()) for i, l in enumerate(lines) if kw.search(l)]
print(f"  ethics-keyword lines: {len(hits)}")
for n, l in hits[:30]:
    print(f"    {n}: {l[:160]}")
if len(hits) > 30:
    print(f"    ... and {len(hits) - 30} more")

m = re.search(r"(systemPrompt|prompt|system)\s*[:=]\s*[`\"']", text)
if m:
    start = m.start()
    print(f"  prompt excerpt: {text[start:start + 400]!r}"[:500])
