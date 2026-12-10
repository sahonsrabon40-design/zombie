#!/usr/bin/env python3
"""
scan-shapes.py — counts MCP return shapes, auth call sites, DB access.

- stdin: get_file_contents JSON (api.js text).
- Saves no file, runs no JS code.
- Usage: github call-read-tool ... | python3 scan-shapes.py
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


def count(pat):
    return len(re.findall(pat, text))


def word(name):
    return count(r"\b" + re.escape(name) + r"\b")


print("== MCP return shapes ==")
print("content: [{ type: text:", count(r'content:\s*\[\{\s*type:\s*"text"'))
print("return { content: [{:", count(r"return\s*\{\s*content:\s*\["))
print("isError: true:", count(r"isError:\s*true"))
print("== auth call sites ==")
for name in [
    "adminAuthorized",
    "adminRouteAuthorized",
    "mcpAuthFromHeaders",
    "mcpAdminTokenOk",
    "adminSession.verify",
    "adminAuth.constantTimeEqual",
    "missionPrivilege",
]:
    print(f"{name}: {word(name)}")
print("== stream events ==")
print("transport.stream({:", count(r"transport\.stream\(\{"))
print('type: "cross_verify:', count(r'type:\s*"cross_verify'))
print("== DB access in api.js ==")
print("node:sqlite require:", count(r"require\(\s*['\"]node:sqlite['\"]\s*\)"))
print(".prepare(:", count(r"\.prepare\("))
print("MODELS_DB.prepare:", count(r"MODELS_DB\.prepare\("))
print("== guard patterns ==")
print('if (typeof X === "function"):', count(r'typeof \w+ === "function"'))
print("Array.isArray:", count(r"Array\.isArray\("))
print('String( || ""):', count(r"String\([^)]*\|\|"))
print("== agent exports used in api.js ==")
for name in ["getAgentById", "listAgentIds", "loadAgentFiles", "persona", "resolveAgentModel"]:
    print(f"{name}: {word(name)}")
print("== provider exports used in api.js ==")
for name in ["estimateTokens", "expandEnv"]:
    print(f"{name}: {word(name)}")
