#!/usr/bin/env python3
"""Fetch the zone guide data of Exile UI into src/poe_bar/data/exile-ui/.

PoE Bar's zone guide (the second layer of the bar) uses the default leveling guides
and area lists of Exile UI by Lailloken (https://github.com/Lailloken/Exile-UI,
MIT license). They are copied unchanged, only renamed, from one pinned commit, so
every byte can be compared with the source. Run this script by hand to update:

    tools/update-guides.py [COMMIT]

It writes the files, Exile UI's license and SOURCE.md (commit, file mapping, SHA-256).
PoE Bar itself never downloads guide data; it only reads the copies in the repository.
"""
import hashlib
import os
import sys
import urllib.parse
import urllib.request

REPO = "Lailloken/Exile-UI"
COMMIT = "e4f40d32aa7c9cafadfd6823af874c9b1166bc2b"  # 2026-11-26
FILES = {
    "guide-poe1.json": "data/english/[leveltracker] default guide.json",
    "guide-poe2.json": "data/english/[leveltracker] default guide 2.json",
    "areas-poe1.json": "data/english/[leveltracker] areas.json",
    "areas-poe2.json": "data/english/[leveltracker] areas 2.json",
    "gems-poe1.json": "data/english/[leveltracker] gems.json",
    "LICENSE.md": "LICENSE.md",
}
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "poe_bar", "data", "exile-ui")


def main(commit):
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, path in FILES.items():
        url = f"https://raw.githubusercontent.com/{REPO}/{commit}/{urllib.parse.quote(path)}"
        req = urllib.request.Request(url, headers={"User-Agent": "poe-bar update-guides"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(data)
        rows.append(f"| `{name}` | `{path}` | {len(data)} | `{hashlib.sha256(data).hexdigest()}` |")
        print(f"{name:18} {len(data):7} bytes  <- {path}")
    with open(os.path.join(OUT, "SOURCE.md"), "w", encoding="utf-8") as f:
        f.write(f"""# Zone guide data from Exile UI

These files are unchanged copies from [Exile UI]({'https://github.com/' + REPO}) by Lailloken,
commit [`{commit[:10]}`](https://github.com/{REPO}/tree/{commit}), under the MIT license
(`LICENSE.md` in this folder). They were fetched with `tools/update-guides.py`.

| File | Original path | Bytes | SHA-256 |
|---|---|---|---|
""" + "\n".join(rows) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else COMMIT)
