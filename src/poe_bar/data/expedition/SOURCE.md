# Rewards of Verisium Remnants (PoE 2 Expedition)

`runeshapes.json`: the 324 runeshapes of PoE 2 1.0.1 (December 2026), one per line: the game's id, the
reward's name and amount, its category in the game, the runes, for a gem its level (`gem`), and the area
levels it is limited to (`area`). `text`: the reward is a description ("Unique Bow"), not one item.

Written by `tools/update-runeshapes.py` from the tables of the installed game, read only, exported with
[pathofexile-dat](https://github.com/SnosMe/poe-dat-viewer) (MIT). Its head says how; run it again after a
patch that changes the rewards. Checked against [poe2db](https://poe2db.tw/us/Runeshape_Combinations).

Waves of monsters = runes - 1. Prices are not in here: `runeshapes.py` asks poe.ninja for them.
