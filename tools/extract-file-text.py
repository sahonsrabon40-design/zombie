#!/usr/bin/env python3
"""Extract a GitHub get_file_contents result (stdin JSON) to a file (argv[1]).

Reads the resource text from result.content[1].resource.text and writes it
as-is. Text-only: never executes the fetched content.
Usage: github call-read-tool --name get_file_contents ... | python3 extract-file-text.py <out-path>
"""
import json
import sys

with open(sys.argv[1], "w", encoding="utf-8") as out:
    data = json.load(sys.stdin)
    text = data["result"]["content"][1]["resource"]["text"]
    out.write(text)
print("wrote", sys.argv[1], len(text), "chars")
