"""Builds PoE Bar's own PoE 2 Act 5/6 data: Exile UI guide pages, the domistae-style checklist
and the recommended levels in areas-poe2-1.0.json. Sources are listed in src/poe_bar/data/poe-bar/SOURCE.md.

Usage: python3 tools/build-act56.py src/poe_bar/data/poe-bar
"""
import html, json, sys, os

OUT = sys.argv[1]

# ---------------------------------------------------------------- Exile UI pages
A5 = [
    ["(img:quest_2) tavakai is dead: travel from kingsmarch",
     "(hint)__ world map / ship to oriath",
     "enter areaidg5_1 ;; oriath harbour"],
    ["speak to the hooded one, travel inland",
     "free (img:quest_2) cedrus at the (color:cc99ff)city_walls",
     "find & defeat arena:odyg before he reports the hideaway",
     "optional: (color:cc99ff)the_admiral (key) opens the chest on (color:cc99ff)the_fair_marylene",
     "follow cedrus to areaidg5_town ;; the hideaway"],
    ["(img:quest_2) cedrus || (img:quest_2) the_hooded_one",
     "(img:quest_2) elwynian: take (color:cc99ff)restoring_the_supply",
     "optional: (color:cc99ff)league: varric's battles start here",
     "enter areaidg5_2 ;; slums of theopolis"],
    ["(color:red)no_waypoint in this zone: do it in one go",
     "(hint)__ exits sit along the outer walls: hug the edges",
     "optional: defeat arena:ursea (area boss)",
     "find areaidg5_3_1 ;; the cisterns"],
    ["activate the (img:waypoint)",
     "find the blockage: destroy the (color:cc99ff)roach_nests on the (color:cc99ff)waterwheel",
     "(hint)__ done when the marker says (color:cc99ff)the_water_flows_once_more",
     "optional: (color:cc99ff)smugglers'_stashes || (color:cc99ff)rafe's_confession",
     "find & defeat arena:vermin_lord",
     "enter areaidg5_5 ;; plaza of patrons"],
    ["activate the (img:waypoint)",
     "defeat arena:profane_colossus",
     "summon (img:quest_2) cedrus: (color:cc99ff)dear_veronica",
     "(img:in-out) side zone: areaidg5_6 ;; the grand arena"],
    ["find & defeat arena:thrax",
     "(hint)__ also here: undead gladiator, starved beasts",
     "pick up (quest:veronica)",
     "(img:portal) to areaidg5_town ;; the hideaway"],
    ["(img:quest_2) cedrus / elwynian: (quest:book) +2 weapon set points",
     "(img:quest_2) elwynian: (quest:buff) mysterious vial: +5% life",
     "(hint)__ right-click books, vial and skull: they do nothing in the bag",
     "(img:waypoint) to plaza of patrons, enter areaidg5_7 ;; eternal pantheon"],
    ["find the (color:cc99ff)temple_of_innocence",
     "summon cedrus & the hooded one, speak to (img:quest_2) innocence",
     "optional: phanos behind (color:cc99ff)auria's_last_disciple",
     "optional: hidden ladder (color:cc99ff)dark_descent || (color:cc99ff)ring_of_statues",
     "enter areaidg5_8_1 ;; the hallowed tombs"],
    ["activate the (img:waypoint)",
     "find & defeat arena:caelus",
     "optional: (color:cc99ff)league: sanguar_tomb (blood basin)",
     "(img:in-out) side zone: areaidg5_8_2 ;; blighted crypt",
     "(hint)__ (color:red)don't_skip: +40 spirit, area level 58"],
    ["summon (img:quest_2) elwynian",
     "find the (color:cc99ff)source_of_the_blight and defeat arena:heart_of_the_blight",
     "defeat arena:blighted_revulsion and use the (quest:buff) gemcrust skull: +40 spirit",
     "optional: (color:cc99ff)guarded_nest || (color:cc99ff)notable_sarcophagus",
     "(img:portal) to areaidg5_town ;; the hideaway"],
    ["(img:quest_2) elwynian: (img:skill) level 14",
     "(img:waypoint) to the hallowed tombs",
     "enter areaidg5_9 ;; gardens of cecilia"],
    ["optional: anatolia (rare painter) || (color:cc99ff)hedge_maze || greenhouse",
     "enter areaidg5_10 ;; fallen estates"],
    ["reach the gate of the estate, summon cedrus & elwynian",
     "(hint)__ one door of the (color:cc99ff)den_of_pleasure is here, the other in the undercroft",
     "optional: (color:cc99ff)wine_cellar (stash) || the gemling commander",
     "enter areaidg5_11 ;; estate of the high templar"],
    ["speak to elwynian, find the (color:ff00ff)4_busts",
     "place them on the plinths in the (color:cc99ff)dining_hall",
     "(hint)__ a bust won't pick up: leave and re-enter the zone",
     "find & defeat arena:siro",
     "optional: (color:cc99ff)gemling_apparatus || (color:cc99ff)exhibit_of_wealth || (color:cc99ff)hidden_room",
     "optional: book in the (color:cc99ff)library: +5% chaos res (one source only)",
     "enter areaidg5_12 ;; the undercroft"],
    ["optional: rafe (deranged man) in the (color:cc99ff)makeshift_prison",
     "optional: (color:cc99ff)suspicious_vase || (color:cc99ff)smuggler's_stash",
     "(img:in-out) side zone: areaidg5_4 ;; den of pleasure"],
    ["find the (color:cc99ff)theater_of_flesh",
     "defeat arena:armando for a (quest:book): +2 weapon set points",
     "(hint)__ the quest also pays 5 rogue's markers",
     "back to the undercroft, enter areaidg5_13 ;; cradle of the nine"],
    ["witness the (color:cc99ff)choosing_ceremony, speak to essie at the sarcophagus",
     "find & defeat arena:paulius",
     "speak to innocence, witness the transference",
     "optional: (color:cc99ff)twilight_doctrine (exp scroll) || rector austerus",
     "enter areaidg5_14 ;; the procession hall"],
    ["find & defeat arena:nero",
     "enter areaidg5_15 ;; noble terraces"],
    ["find the (color:cc99ff)sea_gate, listen to lumerius",
     "defeat arena:magnus",
     "(hint)__ (color:red)cap_lightning_res, then fire, before the lever",
     "pull the lever, enter areaidg5_16 ;; square of the saviour"],
    ["speak to the hooded one",
     "find & defeat arena:lumerius",
     "(hint)__ phase 1: dodge roll the donut and dunk slams (unblockable)",
     "(hint)__ phase 2: mostly lightning, stay at mid range",
     "(hint)__ stuck? go back for missing books, vial, skull",
     "continue to areaidg6_town ;; all that remains"],
]
A6 = [
    ["(img:quest_2) the_hooded_one: (color:cc99ff)the_edge_of_oblivion",
     "enter areaidg6_1 ;; corrupted expanse"],
    ["activate the (img:waypoint)",
     "explore, speak to the hooded one",
     "(hint)__ hub: three dreams branch off here, any order",
     "(hint)__ malformed fleshmass: the rare with the most life",
     "enter areaidg6_2 ;; asala's dream"],
    ["speak to the hooded one, find a way to free asala",
     "defeat arena:asala and open the cocoon",
     "(hint)__ ice walls burst: step away from them",
     "optional: (color:cc99ff)serene_interloper frees kaladi",
     "back to the expanse, enter areaidg6_3 ;; doryani's dream"],
    ["(hint)__ (color:red)cap_lightning_res: beams, crystals, chest blast",
     "free doryani: defeat arena:doryani and open the cocoon",
     "optional: discarded prototype (rare)",
     "back to the expanse, enter areaidg6_4 ;; tavakai's dream"],
    ["free tavakai: defeat arena:tavakai and open the cocoon",
     "(hint)__ pure melee: stay out of the slam circles",
     "(img:quest_2) the hooded one in the expanse",
     "enter areaidg6_5 ;; oriana's dream"],
    ["find oriana and listen to her",
     "defeat arena:oriana in the (color:cc99ff)church_of_the_fractured: (quest:book) +2",
     "(hint)__ sword barrages: keep moving sideways, roll the slams",
     "enter areaidg6_6_1 ;; domain of the beast"],
    ["(hint)__ take the essences on the way",
     "(hint)__ three rares with ~0.5m life: skip them if your damage is low",
     "find areaidg6_6_2 ;; nexus of nightmare"],
    ["open the (color:cc99ff)strongboxes first: the quest moves you on after the fight",
     "(hint)__ mostly physical: armour & life, cap all res",
     "find & defeat arena:the_beast",
     "(hint)__ phase 1: step out of the laser early",
     "(hint)__ check the bag for a (quest:book) and use it",
     "speak to doryani, travel to areaidg_endgame_town ;; the ziggurat refuge"],
    ["(img:quest_2) doryani: first waystone for the map device",
     "(hint)__ no book from the beast? doryani may give the last +2",
     "<the_campaign_ends_here>"],
]

# recommended character level "enter | leave", Exile UI style: about 5 below area level
REC = {
    "g5_1": "49 | 49.5", "g5_2": "49.5 | 50", "g5_3_1": "50 | 50.5", "g5_5": "50.5 | 51",
    "g5_6": "51 | 51.5", "g5_7": "51.5 | 52", "g5_8_1": "52 | 52.5", "g5_8_2": "52.5 | 53",
    "g5_9": "53 | 53", "g5_10": "53 | 53.5", "g5_11": "53.5 | 54", "g5_12": "54 | 54",
    "g5_4": "54 | 54.5", "g5_13": "54.5 | 55", "g5_14": "55 | 55", "g5_15": "55 | 55.5",
    "g5_16": "55.5 | 56",
    "g6_1": "56 | 56.5", "g6_2": "56.5 | 57", "g6_3": "57 | 57", "g6_4": "57 | 57.5",
    "g6_5": "57.5 | 58", "g6_6_1": "58 | 58.5", "g6_6_2": "58.5 | 59",
}

# ---------------------------------------------------------------- checklist
e = html.escape
npc = lambda s: f'<span class="npc">{e(s)}</span>'
boss = lambda s: f'<span class="boss">{e(s)}</span>'
loc = lambda s: f'<span class="loc">{e(s)}</span>'
item = lambda s: f'<span class="item">{e(s)}</span>'
perm = lambda s: f'<span class="reward-tag perm">{e(s)}</span>'
gem = lambda s: f'<span class="reward-tag gem">{e(s)}</span>'
opt = lambda s: f'<span class="reward-tag optional">{e(s)}</span>'
SKIP = '<span class="skip">(Opt)</span> '


def S(h):
    return ('<div class="step"><div class="step-check"><div class="checkbox"></div></div>'
            f'<div class="step-content">{h}</div></div>')


def N(kind, label, text, league=False):
    data = ' data-league="conquerors"' if league else ''
    lab = f'<span class="label">{e(label)}</span>' if label else ''
    return f'<div class="note {kind}"{data}>{lab}{text}</div>'


def Z(name, lvl, kind="wp"):
    tag = {"wp": ' <span class="wp">WAYPOINT</span>', "town": ' <span class="wp town">TOWN</span>',
           "": " "}[kind]
    return f'\n<div class="zone-header">{e(name)}{tag} <span class="lvl">Lvl {lvl}</span></div>'


C5 = [
    Z("Oriath Harbour", 54),
    S(f"From {loc('Kingsmarch')} (after Tavakai) travel to Oriath"),
    S(f"Speak to {npc('The Hooded One')}, travel inland"),
    S(f"Free the crucified man at the City Walls: {npc('Cedrus')}"),
    S(f"Kill {boss('Odyg, the Watch Sergeant')} before he reports the safe house"),
    S(f"{SKIP}{item('The Admiral')}: key for the locked chest on {item('The Fair Marylene')}"),
    S(f"Follow {npc('Cedrus')} to {loc('The Hideaway')}"),
    Z("The Hideaway", 60, "town"),
    S(f"Talk to {npc('Cedrus')} and {npc('The Hooded One')}"),
    S(f"Talk to {npc('Elwynian')} → accept <strong>Restoring the Supply</strong>"),
    N("league", "", "Conquerors of Wraeclast: <strong>Varric</strong> runs his Act 5 battles from here: "
      "Enslavement Quarry, Twilight Watchtower, Garrisoned Estate, Heretical Temple.", True),
    Z("Slums of Theopolis", 54, ""),
    S(f"{SKIP}{boss('Ursea, Matron of the Slumborn')} (area boss)"),
    S(f"Find the entrance to {loc('The Cisterns')}"),
    N("warning", "No waypoint", "Do what you want here in one trip. Exits usually sit along the outer walls."),
    Z("The Cisterns", 55),
    S(f"Find the blockage → destroy the {item('Roach Nests')} on the Waterwheel "
      f"(“The water flows once more”) {perm('+5% max. Life (Elwynian)')}"),
    S(f"Kill {boss('The Vermin Lord')}"),
    S(f"{SKIP}{item('Smugglers’ Stashes')}, {item('Rafe’s Confession')}"),
    S(f"Enter {loc('Plaza of Patrons')}"),
    Z("Plaza of Patrons", 55),
    S(f"Kill {boss('The Profane Colossus')}"),
    S(f"Summon {npc('Cedrus')} → <strong>Dear Veronica</strong>"),
    S(f"Find the entrances to {loc('The Grand Arena')} and {loc('Eternal Pantheon')}"),
    Z("The Grand Arena", 56),
    S(f"Kill {boss('Thrax, Cyclops of Trarthus')}"),
    S(f"Pick up {item('Veronica')}, portal to town"),
    Z("The Hideaway (Return)", 60, "town"),
    S(f"{npc('Cedrus')} / {npc('Elwynian')}: {item('Book of Specialisation')} {perm('+2 Weapon Set Points')}"),
    S(f"{npc('Elwynian')}: {item('Mysterious Vial')} {perm('+5% max. Life')}"),
    N("tip", "Use them", "Right-click books, vial and skull: in the bag they do nothing."),
    S(f"Waypoint back to {loc('Plaza of Patrons')} → {loc('Eternal Pantheon')}"),
    Z("Eternal Pantheon", 56),
    S(f"Find the Temple of Innocence, summon {npc('Cedrus')} and {npc('The Hooded One')}, "
      f"speak to {npc('Innocence')}"),
    S(f"{SKIP}{boss('Phanos, Last Disciple of Auria')} behind the Auria’s Last Disciple marker"),
    S(f"{SKIP}Dark Descent (hidden ladder), Ring of Statues"),
    S(f"Enter {loc('The Hallowed Tombs')}"),
    Z("The Hallowed Tombs", 56),
    S(f"Kill {boss('Caelus, Blighted Knight')}"),
    S(f"Side zone: {loc('Blighted Crypt')}, don’t skip it {perm('+40 Spirit')}"),
    N("league", "", "Blood Beneath the Tombs: summon Varric, kill the Sanguar Acolyte at the "
      "<strong>Sanguar Tomb</strong>.", True),
    Z("Blighted Crypt", 58),
    S(f"Summon {npc('Elwynian')}, find the Source of the Blight"),
    S(f"Kill {boss('Heart of the Blight')} and the {boss('Blighted Revulsion')}"),
    S(f"Pick up and use the {item('Gemcrust Skull')} {perm('+40 Spirit')}"),
    S(f"{SKIP}Guarded Nest, Notable Sarcophagus"),
    S(f"Portal to town: {npc('Elwynian')} {gem('Uncut Skill Gem 14')}"),
    N("tip", "Area level 58", "Two levels above the zones around it. Under-levelled? Do it later: "
      "Rafe in the Undercroft points you back here."),
    Z("Gardens of Cecilia", 57),
    S(f"Waypoint to {loc('The Hallowed Tombs')}, cross to the Gardens"),
    S(f"{SKIP}Anatolia, the Dawn Artist (rare), Hedge Maze, Overgrown Greenhouse"),
    S(f"Enter {loc('Fallen Estates')}"),
    Z("Fallen Estates", 57),
    S(f"{SKIP}Wine Cellar, The Gemling Commander"),
    S(f"Reach the gate, summon {npc('Cedrus')} and {npc('Elwynian')}"),
    N("tip", "Den of Pleasure", "One door is here, the other in the Undercroft: take it on whichever way suits you."),
    S(f"Enter {loc('Estate of the High Templar')}"),
    Z("Estate of the High Templar", 58),
    S(f"Speak to {npc('Elwynian')}, find the four {item('Busts')}"),
    S("Place them on the plinths in the Dining Hall"),
    N("warning", "Stuck bust", "If a bust won’t pick up, leave and re-enter the zone."),
    S(f"Kill {boss('Siro, the Tortured Beast')}"),
    S(f"{SKIP}Gemling Apparatus, Exhibit of Wealth, Hidden Room, Inert Map Device"),
    S(f"{SKIP}Read the book in the library (only MetaBot lists it) {opt('+5% Chaos Res')}"),
    S(f"Enter {loc('The Undercroft')}"),
    Z("The Undercroft", 58),
    S(f"{SKIP}The Deranged Man in the Makeshift Prison: {npc('Rafe')} → <em>The Rat Eater</em>"),
    S(f"{SKIP}Suspicious Vase, Smuggler’s Stash"),
    S(f"Side zone: {loc('Den of Pleasure')}"),
    Z("Den of Pleasure", 59),
    S(f"Kill {boss('Armando, the Showman')} in the Theater of Flesh"),
    S(f"Use the {item('Book of Specialisation')} {perm('+2 Weapon Set Points')} {opt('5 Rogue’s Markers')}"),
    S(f"Back to {loc('The Undercroft')}, find the exit to {loc('Cradle of the Nine')}"),
    Z("Cradle of the Nine", 59),
    S(f"Witness the Choosing Ceremony, reach the sarcophagus and speak to {npc('Essie')}"),
    S(f"Kill {boss('Paulius, Protector of the Nine')}"),
    S(f"Speak to {npc('Innocence')}, witness the Transference"),
    S(f"{SKIP}Children’s Library: {item('Twilight Doctrine')} {opt('experience')}, "
      f"{boss('Rector Austerus')} (rare)"),
    S(f"Enter {loc('The Procession Hall')}"),
    Z("The Procession Hall", 59),
    S(f"Kill {boss('Nero, Pontifex of Utopia')}"),
    S(f"Enter {loc('Noble Terraces')}"),
    Z("Noble Terraces", 60),
    S("Find the Sea Gate, listen to Lumerius’ speech"),
    S(f"Kill {boss('Magnus, Gavel of the Saviour')}"),
    N("warning", "Lumerius", "Cap <strong>Lightning</strong> resistance before you pull the lever, then Fire."),
    S(f"Pull the lever → {loc('Square of the Saviour')}"),
    Z("Square of the Saviour", 60),
    S(f"Speak to {npc('The Hooded One')}"),
    S(f"Defeat {boss('Lumerius, the Saviour')}"),
    N("tip", "Phase 1", "The donut and dunk slams can’t be blocked or parried: watch the ground and dodge roll. "
      "Leave the artillery circles."),
    N("tip", "Phase 2", "Mostly lightning, plus a flamethrower and dashes: stay at mid range. "
      "Players call him the hardest campaign boss; if you are stuck, fetch missing books, vial and skull first."),
    S(f"Continue to {loc('All That Remains')} (Act 6)"),
]

C6 = [
    Z("All That Remains", 64, "town"),
    S(f"Speak to {npc('The Hooded One')} → <strong>The Edge of Oblivion</strong>"),
    S(f"Enter {loc('Corrupted Expanse')}"),
    Z("Corrupted Expanse", 61),
    S(f"Explore and speak to {npc('The Hooded One')}"),
    N("tip", "Dreams", "Asala's, Doryani's and Tavakai's dreams branch off here; any order (all level 61). "
      "You come back here between them."),
    S(f"Enter {loc("Asala's Dream")}"),
    Z("Asala's Dream", 61),
    S(f"Speak to {npc('The Hooded One')}, find a way to free Asala"),
    S(f"Defeat {boss('Asala, the Divine Sekhema')}, open the cocoon and talk to her"),
    N("tip", "Ice walls", "Her walls burst for big physical hits, and the arrow rain can’t be blocked: step away."),
    S(f"{SKIP}Serene Interloper marker: free {npc('Kaladi, the Water Priestess')}; Ivory Allegiance (rare)"),
    Z("Doryani's Dream", 61),
    N("warning", "Lightning", "Doryani's beams, crystals and chest blast are lightning: cap it first."),
    S(f"Defeat {boss('Doryani, the Prodigium')}, open the cocoon and talk to him"),
    S(f"{SKIP}Discarded Prototype (rare)"),
    Z("Tavakai's Dream", 61),
    S(f"Defeat {boss('Tavakai, the Ngakuramakoi')}, open the cocoon and talk to him"),
    N("tip", "Melee", "Jade stomps, leaps and spinning slams: stay out of the circles, hit after each combo."),
    S(f"{SKIP}Jade Legacy (rare)"),
    S(f"Back in {loc('Corrupted Expanse')}: speak to {npc('The Hooded One')}"),
    Z("Oriana's Dream", 63),
    S(f"Find {npc('Oriana')} and listen to her"),
    S(f"Defeat {boss('Oriana, the Fractured')} in the Church of the Fractured"),
    S(f"Use the {item('Book of Specialisation')} {perm('+2 Weapon Set Points')}"),
    N("tip", "Swords", "Barrages come from both sides and out of portals: keep moving sideways, save the roll for the slams."),
    Z("Domain of the Beast", 64),
    S(f"{SKIP}Essences on the way"),
    N("warning", "Three big rares", "Dread Abomination, Aperture of Nightmare, Sentient Carapace: about half a million life each. "
      "Skip them if your damage is low."),
    S(f"Find {loc('Nexus of Nightmare')}"),
    Z("Nexus of Nightmare", 64),
    S(f"Open the Strongboxes <strong>before</strong> the fight"),
    N("warning", "The Beast", "Mostly physical (armour and life help), with a fire, cold and lightning phase in the middle: "
      "cap all three. Phase 1: leave the laser line early."),
    S(f"Defeat {boss('The Beast')}"),
    S(f"Check the bag for a {item('Book of Specialisation')} and use it {perm('+2 Weapon Set Points')}"),
    S(f"Speak to {npc('Doryani')}, travel to {loc('The Ziggurat Refuge')}"),
    Z("The Ziggurat Refuge", 65, "town"),
    S(f"{npc('Doryani')}: first Waystone for the Map Device"),
    N("tip", "Last book", "No book after The Beast? One source says Doryani hands out the last +2 here."),
]


def page(title, rows):
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<title>{e(title)}</title></head><body><main>\n'
            '<!-- PoE Bar campaign checklist, see SOURCE.md -->'
            + "\n".join(rows) + "\n</main></body></html>\n")


open(os.path.join(OUT, "act5.html"), "w").write(page("Act 5 — Oriath", C5))
open(os.path.join(OUT, "act6.html"), "w").write(page("Act 6 — All That Remains", C6))
json.dump([A5, A6], open(os.path.join(OUT, "guide-poe2-1.0.json"), "w"), indent=1, ensure_ascii=False)
ap = os.path.join(OUT, "areas-poe2-1.0.json")
areas = json.load(open(ap))
for act in areas:
    for z in act:
        if z["id"] in REC:
            z["recommendation"] = REC[z["id"]]
json.dump(areas, open(ap, "w"), indent=1, ensure_ascii=False)
print("ok", sum(map(len, (A5, A6))), "pages")
