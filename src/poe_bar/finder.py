"""Search through everything poe.ninja prices in PoE 2: by name and by tags such as Omens or Body Armour.

No GTK here. The goods are those of the price book (pricebook.py). A tag is a kind of good; the words
typed are looked for in a good's name, its base, its kind and the names of its tags, in English and in
the bar's language, so "omen" and "body armour" (or "körperrüstung") find what the tags find.
"""
import base64
import binascii
import json
import re

from .i18n import T
from .pricebook import MARKUP, UNIQUES, WROUGHT

MOST = 150              # tiles at most: more would only be scrolled past
GEN = re.compile(r"/gen/image/([\w=-]+)/")

# the folder of a unique's picture says what it is, for price books from before poe.ninja's kind was kept
FOLDERS = (("Armours/BodyArmours", "Body Armour"), ("Armours/Helmets", "Helmet"), ("Armours/Gloves", "Gloves"),
           ("Armours/Boots", "Boots"), ("Offhand/Shields", "Shield"), ("Offhand/Foci", "Focus"),
           ("Offhand/Talismans", "Talisman"), ("Quivers", "Quiver"), ("Rings", "Ring"), ("Amulets", "Amulet"),
           ("Belts", "Belt"))
SHIELDS = ("Shield", "Tower Shield", "Buckler", "Crest Shield", "Targe")


def _is(*groups):
    return lambda g, kind: g["group"] in groups


def _kind(*kinds):
    return lambda g, kind: kind in kinds


# (id, label, does a good belong to it): the game's mechanics first, then the uniques by slot; five rows
# of five fit beside the market's tiles. The Ritual's sagas are found by their name, charms, tablets and
# relics by their kind as well
TAGS = (
    ("currency", "Currency", _is("Currency")),
    ("omens", "Omens", lambda g, kind: "Omen" in g["name"].split()),
    ("essences", "Essences", _is("Essences")),
    ("runes", "Runes", _is("Runes")),
    ("soulcores", "Soul Cores", _is("SoulCores")),
    ("idols", "Idols", _is("Idols")),
    ("fragments", "Fragments", _is("Fragments")),
    ("gems", "Gems", _is("UncutGems", "LineageSupportGems")),
    ("abyss", "Abyss", _is("Abyss")),
    ("breach", "Breach", _is("Breach")),
    ("delirium", "Delirium", _is("Delirium")),
    ("expedition", "Expedition", _is("Expedition")),
    ("verisium", "Verisium", _is("Verisium")),
    ("uniques", "Uniques", lambda g, kind: g["group"] in UNIQUES),
    ("weapons", "Weapons", _is("UniqueWeapons")),
    ("body", "Body Armour", _kind("Body Armour")),
    ("helmets", "Helmets", _kind("Helmet")),
    ("gloves", "Gloves", _kind("Gloves")),
    ("boots", "Boots", _kind("Boots", "Socketless Boots")),
    ("offhands", "Off-hands", _kind(*SHIELDS, "Focus", "Quiver")),
    ("rings", "Rings", _kind("Ring")),
    ("amulets", "Amulets", _kind("Amulet")),
    ("belts", "Belts", _kind("Belt")),
    ("jewels", "Jewels", _is("UniqueJewels")),
    ("more", "Flasks & more", _is("UniqueFlasks", "UniqueCharms", "UniqueTablets", "UniqueSanctumRelics")),
)
TIPS = {"offhands": "Shields, foci and quivers", "more": "Flasks, charms, tablets and relics",
        "omens": "Every omen, the Ritual's and the others"}
BY_ID = {t[0]: t for t in TAGS}


def clean_kind(text):
    """poe.ninja's "[Mace|Two Hand Mace]" as "Two Hand Mace"."""
    return MARKUP.sub(r"\1", text or "").strip()


def kind_of(g):
    """What a good is ("Body Armour", "Ring", "Two Hand Mace" …), or "" for goods without a slot."""
    if g.get("kind"):
        return g["kind"]
    if g["group"] not in UNIQUES:
        return ""
    m = GEN.search(g.get("image") or "")
    if not m:
        return ""
    s = m.group(1)
    try:
        f = json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))[2]["f"]
    except (ValueError, binascii.Error, IndexError, KeyError, TypeError):
        return ""
    return next((kind for folder, kind in FOLDERS if f"/{folder}/" in f), "")


def tags_of(g, kind=None):
    kind = kind_of(g) if kind is None else kind
    return [t[0] for t in TAGS if t[2](g, kind)]


def words(text):
    return [w for w in re.split(r"\s+", text.casefold().strip()) if w]


def haystack(g, kind, tags):
    """All a good can be found by, in one lower-case string."""
    parts = [g["name"], g.get("base") or "", kind, T(kind) if kind else ""]
    for t in tags:
        label = BY_ID[t][1]
        parts += [label, T(label)]
    return " ".join(parts).casefold()


def find(goods, text="", tag=None, most=MOST):
    """(found, how many there are): goods whose every word is found in them and that have the tag, the
    most valuable first. Variants of a unique (a Runeforged base, a corrupted one) make one entry:
    the ordinary one, with the others in "variants"."""
    want = words(text)
    if not want and not tag:
        return [], 0
    by = {}
    for g in goods:
        if not g.get("div"):
            continue
        kind = kind_of(g)
        tags = tags_of(g, kind)
        if tag and tag not in tags:
            continue
        hay = haystack(g, kind, tags)
        if not all(w in hay for w in want):
            continue
        by.setdefault((g["group"], g["name"]), []).append(dict(g, kind=kind))
    found = []
    for same in by.values():
        plain = [g for g in same if not (g.get("base") or "").startswith(WROUGHT)] or same
        first = min(plain, key=lambda g: g["div"])
        found.append(dict(first, variants=sorted((g for g in same if g is not first), key=lambda g: g["div"])))
    found.sort(key=lambda g: (-g["div"], g["name"]))
    return found[:most], len(found)
