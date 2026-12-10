#!/usr/bin/env python3
"""
scan-behavior-dups.py — finds behavior duplicates: same work under different names.

- stdin: get_file_contents JSON (api.js text).
- Lines are normalized (string literal -> S, number -> N, spaces collapsed) —
  then 3-line windows that appear 3+ times are reported.
- Saves no file, runs no JS code.
- Usage: github call-read-tool ... | python3 scan-behavior-dups.py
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
except Exception as e:
    print(f"parse error: {e}", file=sys.stderr)
    sys.exit(2)

if not text:
    print("no text found", file=sys.stderr)
    sys.exit(2)

lines = text.split("\n")


def norm(line):
    s = line.strip()
    s = re.sub(r'"(?:[^"\\]|\\.)*"', '"S"', s)
    s = re.sub(r"'(?:[^'\\]|\\.)*'", "'S'", s)
    s = re.sub(r"`(?:[^`\\]|\\.)*`", "`S`", s)
    s = re.sub(r"\b\d+(?:\.\d+)?\b", "N", s)
    s = re.sub(r"\s+", " ", s)
    return s


normed = [norm(l) for l in lines]

# repeated single normalized lines (ignore trivial)
single = Counter(n for n in normed if len(n) > 12 and n not in ("}", "});", "});", "};", "break;", "return;"))
print("== repeated single lines (>=10 times) ==")
for n, c in single.most_common(25):
    if c >= 10:
        print(f"  {c}x: {n[:120]}")

# repeated 3-line windows
windows = defaultdict(list)
for i in range(len(normed) - 2):
    w = (normed[i], normed[i + 1], normed[i + 2])
    if all(len(x) > 4 for x in w) and not all(x in ("}", "});", "};", "{") for x in w):
        windows[w].append(i + 1)

print("== repeated 3-line blocks (>=3 times) ==")
shown = 0
for w, locs in sorted(windows.items(), key=lambda kv: -len(kv[1])):
    if len(locs) >= 3 and shown < 15:
        shown += 1
        print(f"  {len(locs)}x at lines {locs[:8]}")
        for x in w:
            print(f"    | {x[:130]}")

# specific behavior patterns
pats = {
    "MCP text return  content: [{ type: \"text\"": r'content:\s*\[\{\s*type:\s*"text"',
    "try {": r"\btry\s*\{",
    "catch {": r"\bcatch\s*(?:\([^)]*\))?\s*\{",
    "catch {} empty": r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}",
    "String(x || \"\")": r"String\([^)]*\|\|\s*\"\"\)",
    "(req && req.headers) || {}": r"\(req && req\.headers\) \|\| \{\}",
    "typeof X === \"function\" guard": r"typeof \w+ === \"function\"",
    "transport.stream({": r"transport\.stream\(\{",
    "JSON.parse(": r"JSON\.parse\(",
    "JSON.stringify(": r"JSON\.stringify\(",
    "fs.readFileSync": r"fs\.readFileSync\(",
    "fs.readdirSync": r"fs\.readdirSync\(",
    "console.warn": r"console\.warn\(",
    "console.log": r"console\.log\(",
    ".slice(0, ": r"\.slice\(0,",
    "new URL(": r"new URL\(",
}
print("== behavior pattern counts ==")
for name, pat in pats.items():
    print(f"  {name}: {len(re.findall(pat, text))}")
