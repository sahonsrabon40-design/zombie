#!/usr/bin/env python3
"""Update document/FEATURE-GAP-CHECK.md for Phase O (API integration).

Marks the 21 wired routes WIRED-COPIED (Phase O), updates the summary
counts (WIRED-COPIED 5 -> 26, PRESENT-NOT-WIRED 58 -> 37), and adds a
Phase O block to the progress section. Run once from the runbook dir:
  python3 tools/update-gap-check-api-integration.py
"""
import re
import sys

PATH = "document/FEATURE-GAP-CHECK.md"

# feature number -> (route, note)
WIRED = {
    76: ("GET /api/system (admin)", "compact form only"),
    80: ("GET /identity", "identity.json created"),
    84: ("GET /api/tools/manifest", ""),
    85: ("GET /api/mcp-clients", ""),
    86: ("GET /api/clients", ""),
    87: ("GET /api/domain (admin)", ""),
    89: ("GET /api/agents", "persona stripped"),
    97: ("POST /api/normalize", ""),
    98: ("GET /api/normalize-list", "DIALECTS export added to normalizer"),
    99: ("GET /api/config (admin)", "GET only; POST mutation is still gap #8"),
    101: ("GET /api/ssot", ""),
    102: ("GET /api/sessions", ""),
    103: ("GET /api/sessions/{id}", ""),
    113: ("GET /api/mcp-remote", ""),
    114: ("GET /api/mcp-external", "same registry as #113"),
    119: ("GET /api/verify-session", "local only; remote verify not wired (SSRF)"),
    125: ("GET /api/admin/agents-status (admin)", ""),
    126: ("GET /api/admin/mcp-connections (admin)", ""),
    128: ("GET /status", ""),
    130: ("GET /api/syllabus", ""),
    131: ("GET /api/memory", "readState only; recent/search not wired (migration)"),
}

BN = {"5": "২৬", "58": "৩৭"}

def main():
    with open(PATH, encoding="utf-8") as f:
        text = f.read()

    # 1. Per-feature rows.
    updated = 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^\| (\d+) \|", line)
        if not m:
            continue
        num = int(m.group(1))
        if num not in WIRED:
            continue
        cells = line.split("|")
        # ['', ' num ', ' feature ', ' status ', ' proof ', ' priority ', '']
        if len(cells) != 7:
            print("WARN: unexpected cell count in row %d: %s" % (num, line[:80]))
            continue
        route, note = WIRED[num]
        cells[3] = " WIRED-COPIED (Phase O) "
        proof = cells[4].rstrip()
        suffix = " Phase O: `%s` ওয়্যার" % route
        if note:
            suffix += " (%s)" % note
        suffix += " — টেস্ট ৪৬/৪৬, লাইভে প্রমাণিত।"
        cells[4] = proof + suffix + " "
        lines[i] = "|".join(cells)
        updated += 1
    if updated != len(WIRED):
        print("WARN: updated %d rows, expected %d" % (updated, len(WIRED)))
        missing = [n for n in WIRED if n not in [int(re.match(r"^\| (\d+) \|", l).group(1)) for l in lines if re.match(r"^\| (\d+) \|", l)]]
        print("missing rows:", missing)
    text = "\n".join(lines)

    # 2. Summary counts.
    text = text.replace(
        "| WIRED-COPIED (কপি করা ফাইল + ওয়্যার করা) | ৫ |",
        "| WIRED-COPIED (কপি করা ফাইল + ওয়্যার করা) | ২৬ |",
    )
    text = text.replace(
        "| PRESENT-NOT-WIRED (কোড আছে, ওয়্যার হয়নি) | ৫৮ |",
        "| PRESENT-NOT-WIRED (কোড আছে, ওয়্যার হয়নি) | ৩৭ |",
    )

    # 3. Progress section: Phase O block after the bonus row.
    bonus = "| বোনাস (গ্যাপ নয়, PRESENT-NOT-WIRED) | `GET /v1/models`, `/api/v0/models`, `/api/v1/models` (#৮১–৮৩), `GET /api/version` (#১২৯), `POST /api/mission` alias (#১০৬) | লাইভে প্রমাণিত (models খালি তালিকা, version, mission alias ৪০০) |"
    phase_o = """
| ফেজ O — API ইন্টিগ্রেশন (২১ রুট, ৪৬/৪৬ টেস্ট) | `GET /api/system` (#৭৬), `GET /identity` (#৮০), `GET /api/domain` (#৮৭), `GET /api/agents` (#৮৯), `GET /api/admin/agents-status` (#১২৫), `GET /api/tools/manifest` (#৮৪), `GET /api/sessions` + `/{id}` (#১০২/#১০৩), `GET /api/syllabus` (#১৩০), `GET /api/ssot` (#১০১), `GET /api/memory` (#১৩১), `GET /api/mcp-clients` (#৮৫), `GET /api/clients` (#৮৬), `GET /api/normalize-list` (#৯৮), `GET /api/mcp-remote` (#১১৩), `GET /api/mcp-external` (#১১৪), `GET /api/admin/mcp-connections` (#১২৬), `GET /status` (#১২৮), `GET /api/config` (#৯৯, GET only), `GET /api/verify-session` (#১১৯, local only), `POST /api/normalize` (#৯৭) | লাইভে প্রমাণিত (boot + curl: identity/system/agents ২০০, no-auth ৪০১) |
| ফেজ O — বুট ধাপ | `integrate` (session registry + SessionStore + MCP manager + working-dir + project-memory + identity) + `mcp` (loadAll শুধু কনফিগ থাকলে) | লাইভ বুট লগে দেখা গেছে |
| ফেজ O — `identity.json` (নতুন ফাইল) | ১২ ফিল্ড (name/product/version/tagline/branding.*/contact.*/license/identity_anchor) — রিপোতে কোথাও ছিল না, এমনকি staging কপিতেও নয় | `GET /identity` ২০০ (ZombieCoder 3.2.1, Sahon Srabon) |
| ফেজ O — rename-পরবর্তী ভাঙা পাথ ঠিক | `external-mcp.js` FOLDER_DIR `"external mcp"` → `__dirname`; `normalizer/api-response.js` `"../external tools/tool.js"` → `"../external-tools/tool.js"` (stub ফলব্যাক লুকিয়ে ছিল); `mcp-client.js` ডুপ্লিকেট `getServerStatus` (প্রথমটা মৃত কোড) সরানো | `node --check` + টেস্টে প্রমাণিত; normalizer-এর আসল adapter লোড হয় |
| ফেজ O — ইচ্ছে করে ওয়্যার হয়নি | `lib/admin-routes.js` `handle()` (১৭ ফিল্ডের ctx লাগে, thin entry-তে নেই; auth মডেলও আলাদা), `project-memory` recent/search/find (legacy ফাইল মাইগ্রেশন + ডিলিট — GET-এ চলবে না), `session-registry` `getSession()` (৭ দিনের purge ট্রিগার করে), `lib/session-verify.js` রিমোট ভেরিফাই (caller-controlled URL = SSRF) | ডক: `document/api-integration/PHASE-O-API-INTEGRATION.md` |"""
    if bonus not in text:
        print("WARN: bonus row not found; progress block not added")
    else:
        text = text.replace(bonus, bonus + phase_o, 1)

    # 4. Remaining line.
    old_remaining = "বাকি: P1-এর বাকি ১৪টা (#৮, #২২, #২৯, #৩২, #৩৩, #৩৪, #৪৬, #৭১, #৯২, #৯৩, #৯৫, #১১৬, #১১৭, #১৩২) + P2-এর ১৯টা — পরের ধাপে।"
    new_remaining = "বাকি: PRESENT-NOT-WIRED ৩৭টা (স্ট্রিমিং SSE #১৯/#১০৫ + POST রুট #১০০/#১০৭/#১০৮/#১০৯/#১১০/#১১৫/#১১৮ + নন-রুট মডিউল #২/#৯/#১১/#২৪/#২৬/#৩০/#৩৬/#৪১/#৪২/#৪৩/#৪৪/#৫২/#৫৩/#৫৪/#৫৫/#৫৬/#৫৭/#৫৮/#৬৩/#৬৪/#৬৭/#৬৯/#৭০/#৭৩ + অ্যাডমিন প্যানেল #৯০/#৯১) + P1-এর ১৪টা (#৮, #২২, #২৯, #৩২, #৩৩, #৩৪, #৪৬, #৭১, #৯২, #৯৩, #৯৫, #১১৬, #১১৭, #১৩২) + P2-এর ১৯টা — পরের ধাপে (ফেজ P: স্ট্রিমিং + POST রুট)।"
    if old_remaining in text:
        text = text.replace(old_remaining, new_remaining, 1)
    else:
        print("WARN: remaining line not found")

    with open(PATH, "w", encoding="utf-8") as f:
        f.write(text)
    print("done: %d rows updated" % updated)


if __name__ == "__main__":
    main()
