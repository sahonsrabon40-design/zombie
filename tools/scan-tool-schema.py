#!/usr/bin/env python3
"""scan-tool-schema.py — measures tool schema size from api.js (text-only).

stdin: get_file_contents JSON. Output: description literal count and total bytes,
inputSchema count. api.js is not saved, no code is run.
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

print(f"api.js: {len(text.splitlines())} lines, {len(text.encode('utf-8'))} bytes")
descs = re.findall(r"description\s*:\s*['\"`](.*?)['\"`]", text, re.S)
print(f"description literals: {len(descs)}, total bytes: {sum(len(d.encode('utf-8')) for d in descs)}")
print(f"inputSchema occurrences: {len(re.findall(r'inputSchema', text))}")
print(f"tools/list markers: {len(re.findall(r'tools/list', text))}")
