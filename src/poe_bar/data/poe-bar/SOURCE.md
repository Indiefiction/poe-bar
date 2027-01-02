# PoE 2 1.0: Acts 5 and 6 (PoE Bar's own data)

Path of Exile 2 1.0 (11 December 2026) finished the campaign with Acts 5 and 6 and removed the
Interludes. Exile UI and domistae's poe2-leveling cover Acts 1-4 for 1.0 but not yet the new acts,
so PoE Bar writes them itself, in the formats of those two sources:

| File | Format | What |
|---|---|---|
| `areas-poe2-1.0.json` | Exile UI area list | Act 5 and Act 6 zones: area code, name, area level, recommended character level |
| `guide-poe2-1.0.json` | Exile UI guide pages | the route through Act 5 and Act 6, one page per zone |
| `act5.html`, `act6.html` | domistae's checklist pages | the same route as a checklist with rewards and tips |

All three are written by `tools/build-act56.py`: change the route there and run it again.

The text is PoE Bar's own (same license as PoE Bar). Facts were taken, checked against each other, from:

- [poe2db: Act 5](https://poe2db.tw/us/Act_5), [Act 6](https://poe2db.tw/us/Act_6) and the area pages: area
  codes as the game writes them to `Client.txt` (`G5_1` … `G5_16`, `G6_town` … `G6_6_2`, `G_Endgame_Town`), area
  levels, bosses, quests
- [pathofexile.gg: Act 5](https://pathofexile.gg/path-of-exile-2-act-5-walkthrough) and
  [Act 6 walkthrough](https://pathofexile.gg/path-of-exile-2-act-6-walkthrough) (1.0): route order and quest steps
- [Output Lag: Act 5](https://outputlag.com/guides/path-of-exile-2-act-5-secrets-lumerius-gemcrust-skull-oriath/) and
  [Act 6](https://outputlag.com/guides/path-of-exile-2-act-6-secrets-the-beast-dreams-oriana/): rewards, side zones,
  boss tips and launch-night player reports
- [MetaBot: Act 5](https://metabot.gg/en/path-of-exile-2/campaign/act-5), [Act 6](https://metabot.gg/en/path-of-exile-2/campaign/act-6):
  waypoints, permanent rewards
- [MetaBot: leveling route](https://metabot.gg/en/path-of-exile-2/leveling) and
  [Maxroll: permanent stats](https://maxroll.gg/poe2/getting-started/permanent-stats-from-campaign):
  cross-check of every permanent reward
- [Output Lag: 1.0 leveling guide](https://outputlag.com/guides/path-of-exile-2-1-0-leveling-guide-level-fast/): level targets per act, exits along the outer walls
- [PoE Vault: 1.0 patch notes](https://www.poe-vault.com/poe2/news/path-of-exile-2-1-0-patch-notes-the-biggest-changes):
  interludes removed, characters in an interlude moved back to Kingsmarch

Where the sources disagree, the pages say so or leave it out:

- MetaBot alone lists +5% Chaos Resistance for a book in the Estate's library: shown as optional, "one source only".
- MetaBot alone lists +1 passive point for "catching the fish" in Act 5 and files it under Endgame: left out.
- MetaBot's Act 5 page and its leveling route name different boss weaknesses: left out.
- The last Act 6 book: Output Lag, MetaBot and PoE2Dex tie it to The Beast, Maxroll to Doryani in the
  Ziggurat Refuge. The pages say to check the bag after The Beast, else Doryani.
- How exactly Act 5 is reached from Kingsmarch.

The recommended character levels follow Exile UI's Acts 1-4 (a speedrun pace about five levels under the
area level: 48 at the end of Act 4), so they end near 56 for Lumerius and 59 for The Beast. Guides for a
normal run suggest being at the boss's area level (59-61 for Lumerius, 64-65 for The Beast). Checked
12 December 2026.

# Prices of past PoE 2 leagues

`leagues.json` holds what goods were worth in past trade leagues, in Divine Orbs, on every fifth league day.
Written by `tools/build-leagues.py` from the daily averages of [poe2scout.com](https://poe2scout.com); used by
`holding.py` for the card *Worth holding*.
