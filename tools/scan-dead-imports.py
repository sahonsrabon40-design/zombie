#!/usr/bin/env python3
"""
scan-dead-imports.py — finds dead imports: required but never used.

- stdin: get_file_contents JSON (api.js text).
- Catches `const NAME = require('...')` and `const { a, b } = require('...')`,
  counts how many times each name appears in the whole file (word boundary).
- 1 time means it appears only on the require line — dead import (suspect, needs hand verification).
- Saves no file, runs no JS code.
- Usage: github call-read-tool ... | python3 scan-dead-imports.py
"""
import json
import re
import sys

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

# const NAME = require('path')  /  let NAME = require('path')
single = re.findall(
    r"(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)",
    text,
)
# const { a, b } = require('path')
destruct = re.findall(
    r"(?:const|let|var)\s*\{\s*([^}]+)\}\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)",
    text,
)
# require('path') without assignment (side effect)
bare = re.findall(r"(?m)^\s*require\(\s*['\"]([^'\"]+)['\"]\s*\);?\s*$", text)

print(f"single bindings: {len(single)}, destructured: {len(destruct)}, bare requires: {len(bare)}")
print("== possibly dead (used once = only the require line) ==")
dead = []
for name, path in single:
    count = len(re.findall(r"\b" + re.escape(name) + r"\b", text))
    if count <= 1:
        dead.append((name, path, count))
for names, path in destruct:
    for part in names.split(","):
        name = part.strip().split(":")[0].strip().split(" as ")[-1].strip()
        if not name or not re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", name):
            continue
        count = len(re.findall(r"\b" + re.escape(name) + r"\b", text))
        if count <= 1:
            dead.append((name, path, count))
for name, path, count in sorted(dead):
    print(f"  DEAD? {name} <- {path} (uses: {count})")
print(f"dead candidates: {len(dead)}")
print("== bare requires (side-effect only) ==")
for p in sorted(set(bare)):
    print(f"  {p}")
print("== lightly used (2-3 uses) ==")
light = []
for name, path in single:
    count = len(re.findall(r"\b" + re.escape(name) + r"\b", text))
    if 2 <= count <= 3:
        light.append((name, path, count))
for name, path, count in sorted(light):
    print(f"  {name} <- {path} (uses: {count})")
