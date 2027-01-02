#!/usr/bin/env python3
"""Writes src/poe_bar/data/poe-bar/leagues.json: what the goods of PoE 2 were worth in past leagues.

  tools/build-leagues.py            (one to two minutes; run it when a league has ended)

Source: poe2scout.com, the average of each day. Kept: the price in Divine Orbs on every fifth day of a
league (the middle one of three days, for uniques of five; three digits), for everything that poe.ninja
says is traded now, if only a little; uniques as "name|base". Day 0 is the first day on which the Divine
Orb is really traded. Only trade leagues that were played for 60 days.
"""
import json
import os
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from statistics import median

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from poe_bar.economy import SCOUT, UA_PLAIN, Economy, http_json, league_start  # noqa: E402
from poe_bar.holding import key  # noqa: E402
from poe_bar.pricebook import UNIQUES, WROUGHT, Book  # noqa: E402

OUT = os.path.join(ROOT, "src", "poe_bar", "data", "poe-bar", "leagues.json")
LAST, STEP, AT_ONCE = 150, 5, 4
TRADED, OFFERS, WORTH = 10, 20, 0.2      # Divine a day; of a unique: offers, Divine
DEMANDED = 60


def days(league, item):
    q = urllib.parse.urlencode({"dayCount": 250})
    d = http_json(f"{SCOUT}{urllib.parse.quote(league)}/Items/{item}/DailyStatsHistory?{q}", UA_PLAIN)
    return [x for x in d["DailyStats"] if x and x.get("Average")]


def main():
    leagues = [l for l in http_json(SCOUT.rstrip("/"), UA_PLAIN)
               if not l["IsCurrent"] and not l["Value"].startswith(("HC ", "Hardcore", "Standard"))]
    book = Book(Economy({}))
    if book.stale():
        book.fetch()
    now = book.league
    leagues = [l["Value"] for l in leagues if l["Value"] != now]
    numbers = {i["Text"]: i["ItemId"] for i in http_json(f"{SCOUT}{urllib.parse.quote(now)}/Items", UA_PLAIN) if i.get("Text")}
    ids = {"Divine Orb": numbers["Divine Orb"]}
    for g in book.data["goods"]:
        if g["group"] in UNIQUES:
            if (g["offers"] or 0) >= OFFERS and g["div"] >= WORTH and not g["base"].startswith(WROUGHT):
                ids[key(g)] = numbers.get(f"{g['name']} {g['base']}")
        elif (g["traded"] or 0) >= TRADED:
            ids[key(g)] = numbers.get(g["name"])
    ids = {k: v for k, v in ids.items() if v}
    print(len(ids), "goods,", sum("|" in k for k in ids), "of them uniques")
    out = {"step": STEP, "leagues": {}}
    for league in leagues:
        stats = days(league, ids["Divine Orb"])
        divine = {x["Time"][:10]: x["Average"] for x in stats}
        start = league_start(stats)
        if start is None or (date.fromisoformat(max(divine)) - start).days < DEMANDED:
            continue
        with ThreadPoolExecutor(AT_ONCE) as pool:
            logs = dict(zip(ids, pool.map(lambda i: days(league, i), ids.values())))
        goods = {}
        for name, log in logs.items():
            by = {(date.fromisoformat(x["Time"][:10]) - start).days: x["Average"] / divine[x["Time"][:10]]
                  for x in log if x["Time"][:10] in divine}
            row = []
            for d in range(0, LAST + 1, STEP):
                w = 2 if "|" in name else 1
                near = [by[k] for k in range(d - w, d + w + 1) if k in by]
                row.append(float(f"{median(near):.3g}") if near else None)
            while row and row[-1] is None:
                row.pop()
            if name != "Divine Orb" and len(row) > 4:
                goods[name] = row
        out["leagues"][league] = {"start": start.isoformat(), "goods": dict(sorted(goods.items()))}
        print(league, start, len(goods), "goods")
    out["leagues"] = dict(sorted(out["leagues"].items(), key=lambda kv: kv[1]["start"]))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
