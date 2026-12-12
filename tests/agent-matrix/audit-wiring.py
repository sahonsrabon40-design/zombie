#!/usr/bin/env python3
"""Wiring audit: which in-repo modules/symbols are never required or never used.

Scans every production JS file (api.js, start.js, lib/, modules/, provider/,
transport/, external-mcp/, agent/, normalizer/, tools/) for
`require("./local/path")`, following multi-line destructured imports, then
reports per required symbol whether it is used in the requiring file. After
that it lists in-repo JS files nobody requires (dead files) and files whose
callers are tests only (present, not wired into a route).

Usage: python3 tests/agent-matrix/audit-wiring.py [--tests-only]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ENTRY = ["api.js", "start.js"]
TREES = ["lib", "modules", "provider", "transport", "external-mcp", "agent", "normalizer", "tools"]
SKIP_DIRS = {"node_modules", "dist", "tests", "data", ".git", "public"}

REQUIRE_RE = re.compile(
    r"require\(\s*['\"](?P<mod>(?:\.{1,2}/)[^'\"]+)['\"]\s*\)", re.S,
)
DECL_RE = re.compile(
    r"(?:const|let|var)\s+(?P<target>\{[^}]*\}|[A-Za-z_$][\w$]*)\s*=\s*require\(\s*['\"]"
    r"(?P<mod>(?:\.{1,2}/)[^'\"]+)['\"]\s*\)",
    re.S,
)


def js_files():
    out = [ROOT / name for name in ENTRY if (ROOT / name).exists()]
    for tree in TREES:
        base = ROOT / tree
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.js")):
            if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
                continue
            if path.name.startswith("test-") or path.name.endswith(".test.js"):
                continue
            out.append(path)
    return out


def imports_of(text):
    """Yield (module, [symbols]) for every local require in one file."""
    for m in DECL_RE.finditer(text):
        target, mod = m.group("target"), m.group("mod")
        if target.startswith("{"):
            inner = target.strip("{} ")
            names = []
            for part in inner.split(","):
                part = part.strip()
                if not part:
                    continue
                name = part.split(":")[0].strip().lstrip(".")
                if name:
                    names.append(name)
        else:
            names = [target]
        yield mod, names


def main(argv):
    tests_only = "--tests-only" in argv
    files = js_files()
    dead_symbols = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for mod, names in imports_of(text):
            body = DECL_RE.sub("", text)
            unused = [n for n in names if not re.search(r"(?<![\w$.])" + re.escape(n) + r"(?![\w$])", body)]
            if not unused:
                continue
            rel = path.relative_to(ROOT).as_posix()
            if len(unused) == len(names):
                dead_symbols.append((rel, mod, "DEAD", unused))
            else:
                dead_symbols.append((rel, mod, "PARTIAL", unused))

    required_by = {}

    def mark(cand, user):
        required_by.setdefault(cand, set()).add(user)
        if cand.name == "index.js":
            for sib in sorted(cand.parent.glob("*.js")):
                if sib.name != "index.js":
                    required_by.setdefault(sib, set()).add(user)

    for path in files + [p for p in (ROOT / "tests").rglob("*.js")]:
        text = path.read_text(encoding="utf-8", errors="replace")
        for mod, _names in imports_of(text):
            target = (path.parent / mod).resolve()
            for cand in (target.with_suffix(".js"), target / "index.js"):
                if cand.is_file():
                    mark(cand, path)
                    break

    all_modules = {p.resolve() for p in files}
    never = sorted(p for p in all_modules if p not in required_by)
    test_only = []
    for p, users in required_by.items():
        if p not in all_modules:
            continue
        if users and all((ROOT / "tests") in u.parents or "test-" in u.name for u in users):
            test_only.append(p)

    print("== unused symbols per requiring file ==")
    for rel, mod, flag, unused in sorted(dead_symbols):
        print(f"{flag:7} {rel:52} <- {mod:44} unused={','.join(unused)}")
    print(f"\n== in-repo JS files nobody requires ({len(never)}) ==")
    for p in never:
        print("   " + p.relative_to(ROOT).as_posix())
    print(f"\n== files required only by tests ({len(test_only)}) ==")
    for p in sorted(test_only):
        print("   " + p.relative_to(ROOT).as_posix())
    if tests_only:
        return 0
    print(f"\nfiles scanned: {len(files)} | dead/partial imports: {len(dead_symbols)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
