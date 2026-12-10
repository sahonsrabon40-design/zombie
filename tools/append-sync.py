#!/usr/bin/env python3
"""Append one push to the GitHub snapshot sync record.

Usage: python3 tools/append-sync.py <commit_sha> <paths-file>
The paths file is NUL-separated (as built for github push-files).
"""
import json
import sys

REC_PATH = "/home/hatch/workspace/zombie-coder-runbook.muse-github-snapshot-sync.json"

sha, paths_file = sys.argv[1], sys.argv[2]
raw = open(paths_file, "rb").read()
paths = [p for p in raw.decode("utf-8").split("\0") if p]
rec = json.load(open(REC_PATH))
rec.append({
    "owner": "sahonsrabon40-design",
    "repo": "Zombie-Coder",
    "branch": "main",
    "source_dir": "/home/hatch/workspace/zombie-coder-runbook",
    "commit_sha": sha,
    "paths": paths,
})
json.dump(rec, open(REC_PATH, "w"), indent=2, ensure_ascii=False)
print("entries:", len(rec), "last:", sha, "paths:", len(paths))
