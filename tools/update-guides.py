#!/usr/bin/env python3
"""Fetch the zone guide data into src/poe_bar/data/.

PoE Bar's zone guide (the second layer of the bar) uses two sources, both MIT licensed:

  exile-ui/       default leveling guides and area lists of Exile UI by Lailloken
                  (https://github.com/Lailloken/Exile-UI), PoE 1 and PoE 2
  poe2-leveling/  the campaign checklist of domistae's PoE2 Guide
                  (https://github.com/domistae/poe2-leveling), PoE 2 acts and interludes

The files are copied unchanged, only renamed, from one pinned commit per source, so
every byte can be compared with the source. Run this script by hand to update:

    tools/update-guides.py [exile-ui|poe2-leveling] [COMMIT]

Without arguments it fetches both at the pinned commits. It writes the files, the
source's license and SOURCE.md (commit, file mapping, SHA-256). PoE Bar itself never
downloads guide data; it only reads the copies in the repository.
"""
import hashlib
import os
import sys
import urllib.parse
import urllib.request

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "poe_bar", "data")
SOURCES = {
    "exile-ui": {
        "repo": "Lailloken/Exile-UI", "title": "Exile UI", "author": "Lailloken",
        "commit": "e4f40d32aa7c9cafadfd6823af874c9b1166bc2b",  # 2026-11-26
        "files": {
            "guide-poe1.json": "data/english/[leveltracker] default guide.json",
            "guide-poe2.json": "data/english/[leveltracker] default guide 2.json",
            "areas-poe1.json": "data/english/[leveltracker] areas.json",
            "areas-poe2.json": "data/english/[leveltracker] areas 2.json",
            "gems-poe1.json": "data/english/[leveltracker] gems.json",
            "LICENSE.md": "LICENSE.md",
        },
    },
    "poe2-leveling": {
        "repo": "domistae/poe2-leveling", "title": "PoE2 Guide (poe2-leveling)", "author": "domistae",
        "commit": "f682e2b99c4a5a4f31882f3674bba4dcefc6ab46",  # 2026-11-08, patch 0.5.5
        "files": {
            "act1.html": "poe2_act1_guide.html",
            "act2.html": "poe2_act2_guide.html",
            "act3.html": "poe2_act3_guide.html",
            "act4.html": "poe2_act4_guide.html",
            "interludes.html": "poe2_interludes_guide.html",
            "LICENSE.md": "LICENSE",
        },
    },
}


def fetch(key, commit=None):
    src = SOURCES[key]
    repo, commit = src["repo"], commit or src["commit"]
    out = os.path.join(DATA, key)
    os.makedirs(out, exist_ok=True)
    rows = []
    for name, path in src["files"].items():
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/{urllib.parse.quote(path)}"
        req = urllib.request.Request(url, headers={"User-Agent": "poe-bar update-guides"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(os.path.join(out, name), "wb") as f:
            f.write(data)
        rows.append(f"| `{name}` | `{path}` | {len(data)} | `{hashlib.sha256(data).hexdigest()}` |")
        print(f"{key}/{name:18} {len(data):7} bytes  <- {path}")
    with open(os.path.join(out, "SOURCE.md"), "w", encoding="utf-8") as f:
        f.write(f"""# Zone guide data from {src["title"]}

These files are unchanged copies from [{src["title"]}](https://github.com/{repo}) by {src["author"]},
commit [`{commit[:10]}`](https://github.com/{repo}/tree/{commit}), under the MIT license
(`LICENSE.md` in this folder). They were fetched with `tools/update-guides.py`.

| File | Original path | Bytes | SHA-256 |
|---|---|---|---|
""" + "\n".join(rows) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fetch(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        for k in SOURCES:
            fetch(k)
