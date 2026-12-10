#!/usr/bin/env python3
"""
scan-api-text.py — extracts only statistics from GitHub read tool output.

- stdin: get_file_contents JSON; only its text field is read.
- api.js file is never saved anywhere; no JS code is run or imported.
- Output: line count, duplicate function names, hardcoded URLs/models, multiAgent mentions.
- Usage: github call-read-tool ... | python3 scan-api-text.py
"""
import json
import re
import sys
from collections import Counter, defaultdict

data = json.load(sys.stdin)
text = ""
try:
    for item in data["result"]["content"]:
        if item.get("type") == "resource":
            text = item["resource"]["text"]
            break
        if item.get("type") == "text" and "successfully" not in item.get("text", ""):
            text = item.get("text", "")
except Exception as e:
    print(f"parse error: {e}", file=sys.stderr)
    sys.exit(2)

if not text:
    print("no text found", file=sys.stderr)
    sys.exit(2)

lines = text.split("\n")
print(f"lines: {len(lines)}")
print(f"bytes: {len(text.encode('utf-8'))}")

# function definitions
pats = [
    re.compile(r"^\s*(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?(?:function\s*)?\("),
    re.compile(r"^\s*const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?[A-Za-z_$][A-Za-z0-9_$]*\s*=>"),
]
found = defaultdict(list)
for i, line in enumerate(lines, 1):
    for pat in pats:
        m = pat.match(line)
        if m:
            found[m.group(1)].append(i)
            break

dups = {n: v for n, v in found.items() if len(v) > 1}
print(f"function names: {len(found)}")
print(f"duplicate function names: {len(dups)}")
for name, locs in sorted(dups.items(), key=lambda kv: -len(kv[1]))[:50]:
    print(f"  DUP {name}: lines {locs}")

# key markers
for marker in ["multiAgent", "executeSingleAgent", "stream", "write_file", "shutdown", "require(", "provider"]:
    count = text.count(marker)
    print(f"marker '{marker}': {count}")

# hardcoded URLs
urls = Counter(re.findall(r"https?://[A-Za-z0-9._\-:/%?=&#]+", text))
print(f"distinct URLs: {len(urls)}")
for u, c in urls.most_common(20):
    print(f"  URL {u}: {c}")

# model-like names
models = Counter(re.findall(r"[A-Za-z0-9_]+/[A-Za-z0-9_.\-]+", text))
print(f"model-like tokens (a/b): {len(models)}")
for m, c in models.most_common(20):
    print(f"  MODEL {m}: {c}")

# zero-width / hidden chars in api.js itself
hidden = Counter()
for ch in text:
    if ch in ("\u200b", "\u200c", "\u200d", "\ufeff", "\u2060", "\u00ad"):
        hidden[f"U+{ord(ch):04X}"] += 1
print(f"hidden chars: {dict(hidden) if hidden else 'none'}")
