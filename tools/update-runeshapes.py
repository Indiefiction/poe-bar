#!/usr/bin/env python3
"""Writes src/poe_bar/data/expedition/runeshapes.json: every runeshape of a Verisium Remnant.

Source: the tables Expedition2Recipes, Expedition2Runes, ExpeditionCategory and BaseItemTypes of the
installed game, exported (read only) with pathofexile-dat (https://github.com/SnosMe/poe-dat-viewer):

    bun add pathofexile-dat          # in an empty folder, with this config.json:
    {"steam": "/path/to/steamapps/common/Path of Exile 2", "translations": ["English"], "files": [],
     "tables": [{"name": "Expedition2Recipes", "columns": ["Id", "Runes", "Description", "RuneCountRequired",
                 "MinLevelReq", "MaxLevelReq", "Reward", "RewardCount", "RewardGemLevel", "Category"]},
                {"name": "Expedition2Runes", "columns": ["Id"]},
                {"name": "ExpeditionCategory", "columns": ["Id", "Name"]},
                {"name": "BaseItemTypes", "columns": ["Id", "Name"]}]}
    bun node_modules/pathofexile-dat/dist/cli/run.js

    tools/update-runeshapes.py tables/English
"""
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src/poe_bar/data/expedition/runeshapes.json"
RUNES = {"Gasp": "Volcanic"}  # the table's id -> the name in the game, where they differ


def main(folder):
    recipes, runes, cats, bases = (json.loads((Path(folder) / f"{n}.json").read_text(encoding="utf-8"))
                                   for n in ("Expedition2Recipes", "Expedition2Runes", "ExpeditionCategory",
                                             "BaseItemTypes"))
    out = []
    for r in recipes:
        text = re.sub(r"\[[^|\]]*\|([^\]]*)\]|\[([^\]]*)\]", lambda m: m[1] or m[2], r["Description"] or "")
        name = bases[r["Reward"]]["Name"] if r["Reward"] is not None else text
        e = {"id": r["Id"], "name": name.strip(), "n": r["RewardCount"] or 1,
             "cat": cats[r["Category"]]["Name"],
             "runes": [RUNES.get(runes[x]["Id"], runes[x]["Id"]) for x in r["Runes"]]}
        if r["Reward"] is None:
            e["text"] = True  # shown as it is, without "1x"
        if r["RewardGemLevel"] and e["cat"] == "Gems":  # 3x Greater Exalted Orb carries a level as well
            e["gem"] = r["RewardGemLevel"]
        if r["MinLevelReq"] > 1 or r["MaxLevelReq"] < 100:
            e["area"] = [r["MinLevelReq"], r["MaxLevelReq"]]
        out.append(e)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in out) + "\n]\n", encoding="utf-8")
    print(f"{OUT}: {len(out)} runeshapes")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__))
