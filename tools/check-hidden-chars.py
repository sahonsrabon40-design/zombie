#!/usr/bin/env python3
"""
check-hidden-chars.py — check our own situation first, before anything else.

What it catches:
- zero-width: U+200B, U+200C, U+200D, U+FEFF, U+2060
- bidi override: U+202A-202E, U+2066-2069 — invisible, changes text direction
- non-character / control: U+00AD, U+061C, U+180E, C0/C1 control (except tab/newline/CR)
- invisible variation selectors: U+FE00-FE0F
- homoglyph suspects: Cyrillic/Greek letters that look like Latin (а, е, о, р, с...)

Rule: reads text only, runs no code, changes nothing.
Usage: python3 check-hidden-chars.py --root <dir> --out report.md
"""
import argparse
import pathlib
import sys

CHECKS = {
    "zero-width": {"\u200b", "\u200c", "\u200d", "\ufeff", "\u2060"},
    "bidi-override": {"\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"},
    "soft-hyphen": {"\u00ad"},
    "arabic-letter-mark": {"\u061c"},
    "variation-selector": {chr(c) for c in range(0xFE00, 0xFE10)},
}
HOMOGLYPHS = {
    "а": "Cyrillic a (looks like Latin a)", "е": "Cyrillic e", "о": "Cyrillic o",
    "р": "Cyrillic p", "с": "Cyrillic c", "х": "Cyrillic x", "у": "Cyrillic y",
    "Α": "Greek A", "Β": "Greek B", "Ε": "Greek E", "Η": "Greek H",
    "Ι": "Greek I", "Κ": "Greek K", "Μ": "Greek M", "Ν": "Greek N",
    "Ο": "Greek O", "Ρ": "Greek P", "Τ": "Greek T", "Χ": "Greek X",
}


def scan_file(path: pathlib.Path):
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return [("unreadable", 0, str(e))]
    findings = []
    for name, chars in CHECKS.items():
        for i, ch in enumerate(text):
            if ch in chars:
                line = text[:i].count("\n") + 1
                findings.append((name, line, f"U+{ord(ch):04X}"))
    for i, ch in enumerate(text):
        if ord(ch) < 32 and ch not in ("\t", "\n", "\r"):
            line = text[:i].count("\n") + 1
            findings.append(("control-char", line, f"U+{ord(ch):04X}"))
        elif 0x7F <= ord(ch) < 0xA0:
            line = text[:i].count("\n") + 1
            findings.append(("c1-control", line, f"U+{ord(ch):04X}"))
        elif ch in HOMOGLYPHS:
            line = text[:i].count("\n") + 1
            findings.append(("homoglyph?", line, f"{ch} = {HOMOGLYPHS[ch]}"))
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", default="document/hidden-chars-report.md")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    out_path = pathlib.Path(args.out).resolve()
    files = sorted(
        p for p in root.rglob("*")
        if p.is_file() and ".git" not in p.parts
        and "__pycache__" not in p.parts and p.suffix != ".pyc"
        and p.resolve() != out_path
        and p.name != "hidden-chars-report.md"
    )
    total = 0
    lines = ["# Hidden-chars report — text read only, no code run\n"]
    for f in files:
        found = scan_file(f)
        if found:
            total += len(found)
            lines.append(f"\n## {f.relative_to(root)}\n")
            for kind, line, detail in found[:50]:
                lines.append(f"- {kind} — line {line} — {detail}")
            if len(found) > 50:
                lines.append(f"- ...and {len(found)-50} more\n")
    lines.append(f"\n## Result\n- files: {len(files)}\n- suspects: {total}\n")
    if total == 0:
        lines.append("- No hidden chars / watermark found — in this check.\n")
    else:
        lines.append("- Decide each line above by reading it yourself — do not auto-delete.\n")
    pathlib.Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"files: {len(files)}, suspects: {total}, report: {args.out}")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
