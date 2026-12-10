#!/usr/bin/env python3
"""Fix stale Phase N rows in document/FEATURE-GAP-CHECK.md.

#81/#82/#83 (GET /v1/models, /api/v0/models, /api/v1/models) and #129
(GET /api/version) were wired in Phase N (progress table, "bonus" row)
but their main-table rows still said PRESENT-NOT-WIRED. Mark them
WIRED-COPIED (Phase N) and correct the summary counts (WIRED-COPIED
26 -> 30, PRESENT-NOT-WIRED 37 -> 33) and the remaining line.
Run once from the runbook dir:
  python3 tools/fix-gap-check-provider-health-rows.py
"""
import re

PATH = "document/FEATURE-GAP-CHECK.md"

WIRED_N = {
    81: "GET /v1/models",
    82: "GET /api/v0/models",
    83: "GET /api/v1/models",
    129: "GET /api/version",
}


def main():
    with open(PATH, encoding="utf-8") as f:
        text = f.read()

    updated = 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^\| (\d+) \|", line)
        if not m:
            continue
        num = int(m.group(1))
        if num not in WIRED_N:
            continue
        cells = line.split("|")
        if len(cells) != 7:
            print("WARN: unexpected cell count in row %d" % num)
            continue
        cells[3] = " WIRED-COPIED (Phase N) "
        proof = cells[4].rstrip()
        cells[4] = proof + " Phase N: `%s` রুট ওয়্যার — লাইভে প্রমাণিত। " % WIRED_N[num]
        lines[i] = "|".join(cells)
        updated += 1
    print("rows updated: %d (expected %d)" % (updated, len(WIRED_N)))
    text = "\n".join(lines)

    text = text.replace(
        "| WIRED-COPIED (কপি করা ফাইল + ওয়্যার করা) | ২৬ |",
        "| WIRED-COPIED (কপি করা ফাইল + ওয়্যার করা) | ৩০ |",
    )
    text = text.replace(
        "| PRESENT-NOT-WIRED (কোড আছে, ওয়্যার হয়নি) | ৩৭ |",
        "| PRESENT-NOT-WIRED (কোড আছে, ওয়্যার হয়নি) | ৩৩ |",
    )

    old = "বাকি: PRESENT-NOT-WIRED ৩৭টা (স্ট্রিমিং SSE #১৯/#১০৫ + POST রুট #১০০/#১০৭/#১০৮/#১০৯/#১১০/#১১৫/#১১৮ + নন-রুট মডিউল #২/#৯/#১১/#২৪/#২৬/#৩০/#৩৬/#৪১/#৪২/#৪৩/#৪৪/#৫২/#৫৩/#৫৪/#৫৫/#৫৬/#৫৭/#৫৮/#৬৩/#৬৪/#৬৭/#৬৯/#৭০/#৭৩ + অ্যাডমিন প্যানেল #৯০/#৯১) + P1-এর ১৪টা (#৮, #২২, #২৯, #৩২, #৩৩, #৩৪, #৪৬, #৭১, #৯২, #৯৩, #৯৫, #১১৬, #১১৭, #১৩২) + P2-এর ১৯টা — পরের ধাপে (ফেজ P: স্ট্রিমিং + POST রুট)।"
    new = "বাকি: PRESENT-NOT-WIRED ৩৩টা (স্ট্রিমিং #১৯ + POST রুট #১০০/#১০৭/#১০৮/#১০৯/#১১০/#১১৫/#১১৮ + নন-রুট মডিউল #২/#৯/#১১/#২৪/#২৬/#৩০/#৩৬/#৪১/#৪২/#৪৩/#৫২/#৫৩/#৫৪/#৫৫/#৫৬/#৫৭/#৫৮/#৬৩/#৬৪/#৬৭/#৬৯/#৭০/#৭৩ + অ্যাডমিন প্যানেল #৯০/#৯১) + P1-এর ১৪টা (#৮, #২২, #২৯, #৩২, #৩৩, #৩৪, #৪৬, #৭১, #৯২, #৯৩, #৯৫, #১১৬, #১১৭, #১৩২) + P2-এর ১৯টা — পরের ধাপে (ফেজ P: স্ট্রিমিং + POST রুট)। (#৪৪ PARTIAL, #১০৫ COVERED-NEW (আংশিক) — ওরা PRESENT-NOT-WIRED নয়। #৮১–৮৩/#১২৯ ফেজ N-এ ওয়্যার হয়েছিল, কিন্তু মূল টেবিলে ভুল করে PRESENT-NOT-WIRED লেখা ছিল — এই ধাপে ঠিক করা হয়েছে।)"
    if old in text:
        text = text.replace(old, new, 1)
    else:
        print("WARN: remaining line not found")

    with open(PATH, "w", encoding="utf-8") as f:
        f.write(text)
    print("done")


if __name__ == "__main__":
    main()
