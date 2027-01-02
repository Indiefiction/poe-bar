"""Language of the interface: English (as written in the code) or German.

T("English text") returns the text in the chosen language; placeholders are filled
with keyword arguments: T("{name} started", name=x). A text missing from the German
table stays English. Setting: "language" in config.json, "auto" (the system's language),
"en" or "de"; the bar starts anew in its own process when it changes (app.set_language).

Only the bar's own words are translated. The zone guide's content (Exile UI, domistae's
PoE2 Guide), area and item names and the rates from poe.ninja stay as their sources write them.
"""
import locale
import os
import sys

LANG = "en"
CHOICES = (("auto", "Automatic (system language)"), ("en", "English"), ("de", "Deutsch"))


def system_language():
    """'de' if the desktop speaks German, else 'en'."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var)
        if v:
            return "de" if v.split(":")[0].lower().startswith("de") else "en"
    if sys.platform == "win32":
        try:
            import ctypes
            return "de" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"
        except Exception:
            pass
    try:
        loc = locale.getlocale()[0] or ""
    except Exception:
        loc = ""
    return "de" if loc.lower().startswith("de") else "en"


def setup(setting):
    """Choose the language from the config value ("auto", "en", "de")."""
    global LANG
    LANG = setting if setting in ("en", "de") else system_language()
    return LANG


def T(text, **kw):
    s = DE.get(text, text) if LANG == "de" else text
    return s.format(**kw) if kw else s


DE = {
    # --- language menu
    "Automatic (system language)": "Automatisch (Systemsprache)",
    "Language": "Sprache",
    "Language / Sprache": "Sprache / Language",
    "The bar starts anew in the chosen language.": "Die Bar startet in der gewählten Sprache neu.",
    # --- tray menu
    "{game} is running": "{game} läuft",
    "waiting for Path of Exile": "wartet auf Path of Exile",
    "Automatic ({px} px)": "Automatisch ({px} px)",
    "Automatic": "Automatisch",
    "{px} px (settings)": "{px} px (Einstellungen)",
    "Screen of the game ({screen})": "Bildschirm des Spiels ({screen})",
    "Main screen": "Hauptbildschirm",
    "Small": "Klein",
    "Medium": "Mittel",
    "Large (bar of 170 px or more)": "Groß (Bar ab 170 px)",
    "Show the bar without the game": "Bar ohne Spiel zeigen",
    "Show the bar again": "Bar wieder einblenden",
    "Hide the bar (the game keeps its place)": "Bar ausblenden (das Spiel behält seinen Platz)",
    "Map timer while the bar is hidden": "Map-Timer bei ausgeblendeter Bar",
    "Placement": "Platzierung",
    "Bottom edge of the screen, over the taskbar": "Unterer Bildschirmrand, über der Taskleiste",
    "Above the taskbar": "Oberhalb der Taskleiste",
    "Free: drag to move, drag the edges to resize": "Frei: ziehen zum Verschieben, Ränder ziehen für die Größe",
    "Back to the bottom of the screen": "Zurück an den unteren Bildschirmrand",
    "Width": "Breite",
    "Left": "Links",
    "Centered": "Mittig",
    "Right": "Rechts",
    "Fit the game window above the bar": "Spielfenster über der Bar einpassen",
    "Height": "Höhe",
    "Screen": "Bildschirm",
    "Font size": "Schriftgröße",
    "Start with login": "Mit der Anmeldung starten",
    "Customize the bar…": "Bar anpassen…",
    "Settings…": "Einstellungen…",
    "Quit": "Beenden",
    "Browser over the game: show / hide": "Browser über dem Spiel: zeigen / ausblenden",
    "Theme": "Design",
    "Salon: marble, statues, mouldings": "Salon: Marmor, Statuen, Stuck",
    "Calm: less visual clutter": "Ruhig: weniger visuelle Unruhe",
    "Calm: no statues, mouldings or marble, flat surfaces and plain type.":
        "Ruhig: keine Statuen, kein Stuck und Marmor, flache Flächen und schlichte Schrift.",
    # --- the bar: main layer
    "Browser\n▲ ▼": "Browser\n▲ ▼",
    "Show or hide the browser over the game (Meta+Shift+B)": "Browser über dem Spiel zeigen oder ausblenden (Meta+Shift+B)",
    "Trade\nTool": "Trade-\nTool",
    "Click an entry to copy it, right-click to edit or delete it":
        "Klick kopiert einen Eintrag, Rechtsklick bearbeitet oder löscht ihn",
    "+ paste": "+ einfügen",
    "Copy a regex on {site}, then click here": "Regex auf {site} kopieren, dann hier klicken",
    "Chart\n▸": "Chart\n▸",
    "Price history of the selected currency (or click a price card)":
        "Preisverlauf der gewählten Währung (oder eine Preiskarte anklicken)",
    "Refresh the rates now": "Kurse jetzt aktualisieren",
    "Settings: bar height, screen, font size, animations": "Einstellungen: Höhe, Bildschirm, Schriftgröße, Animationen",
    "Settings": "Einstellungen",
    "Quit PoE Bar (the game window is maximized again, the overlay browser closes)":
        "PoE Bar beenden (das Spielfenster wird wieder maximiert, der Overlay-Browser schließt)",
    "Hide the bar (the game window keeps its place; the tray icon shows the bar again)":
        "Bar ausblenden (das Spielfenster behält seinen Platz; das Tray-Symbol blendet sie wieder ein)",
    "No tray icon: the bar stays": "Kein Tray-Symbol: die Bar bleibt",
    "◂ Main": "◂ Haupt",
    "Main": "Haupt",
    "Back to the main layer": "Zurück zur Hauptebene",
    "All": "Alle",
    "the whole league": "die ganze Liga",
    "the last {days} days": "die letzten {days} Tage",
    "Start {name} (price check overlay for {game})": "{name} starten (Preis-Check-Overlay für {game})",
    "Could not open the link: {error}": "Link ließ sich nicht öffnen: {error}",
    "{name} is already running": "{name} läuft schon",
    "{name} started": "{name} gestartet",
    "{name} is not installed ({cmd})": "{name} ist nicht installiert ({cmd})",
    "start menu": "Startmenü",
    "Could not start {name}: {error}": "{name} ließ sich nicht starten: {error}",
    "Could not start Firefox: {error}": "Firefox ließ sich nicht starten: {error}",
    "Autostart: {error}": "Autostart: {error}",
    # link tooltips
    "Official trade site": "Offizielle Handelsseite",
    "Official trade site (PoE 2)": "Offizielle Handelsseite (PoE 2)",
    "Prices, builds, characters": "Preise, Builds, Charaktere",
    "Database: items, mods, skills": "Datenbank: Items, Mods, Fertigkeiten",
    "Path of Building in the browser (pob.cool)": "Path of Building im Browser (pob.cool)",
    "Path of Building 2 in the browser (pob.cool)": "Path of Building 2 im Browser (pob.cool)",
    "Regex generator (maps, vendors, stash)": "Regex-Generator (Karten, Händler, Truhe)",
    "Regex workbench: short, in-game-safe search strings (Renly's Tools)":
        "Regex-Werkbank: kurze, im Spiel sichere Suchtexte (Renly's Tools)",
    "Loot filter editor": "Lootfilter-Editor",
    "Crafting simulator": "Crafting-Simulator",
    "Wealth tracker: your stash's worth over time (log in with your PoE account)":
        "Vermögens-Tracker: Wert deiner Truhe über die Zeit (Login mit dem PoE-Konto)",
    "Wealth tracker for PoE 2: your stash's worth (PoE login and a small Windows scanner;\n"
    "PoE 2 has no stash API yet)":
        "Vermögens-Tracker für PoE 2: Wert deiner Truhe (PoE-Login und ein kleiner Windows-Scanner;\n"
        "PoE 2 hat noch keine Truhen-API)",
    "Bug Reports (PoE 1)": "Fehlerberichte (PoE 1)",
    "Bug Reports (PoE 2)": "Fehlerberichte (PoE 2)",
    "Cluster jewel notable calculator": "Rechner für Cluster-Juwelen",
    "Timeless jewel calculator (Vilsol)": "Rechner für Zeitlose Juwelen (Vilsol)",
    # --- run panel
    "Game log": "Spiel-Log",
    "Client.txt not found": "Client.txt nicht gefunden",
    "waiting for the game": "wartet auf das Spiel",
    "Area, map timer and deaths come from logs/Client.txt in the game folder.\n"
    "If the game is elsewhere, set \"client_log_{game}\" in config.json.":
        "Gebiet, Karten-Timer und Tode stammen aus logs/Client.txt im Spielordner.\n"
        "Liegt das Spiel woanders, \"client_log_{game}\" in config.json setzen.",
    "Waiting for an area change": "Wartet auf einen Gebietswechsel",
    "Level {lvl}": "Stufe {lvl}",
    "Area level {lvl}": "Gebietsstufe {lvl}",
    "{me} ({cls}): Level {lvl}": "{me} ({cls}): Stufe {lvl}",
    "full experience within ±{r} levels": "volle Erfahrung innerhalb von ±{r} Stufen",
    "Guide ▸": "Guide ▸",
    "Zone guide: route, rewards and speedrun timer for the campaign":
        "Zonen-Guide: Route, Belohnungen und Speedrun-Timer für die Kampagne",
    "This area in the wiki": "Dieses Gebiet im Wiki",
    "Lab layout": "Lab-Layout",
    "Today's Labyrinth layout (poelab)": "Das heutige Labyrinth (poelab)",
    "paused": "pausiert",
    "Deaths in this map: {run} · this session: {session}": "Tode in dieser Karte: {run} · in dieser Sitzung: {session}",
    "Deaths this session: {n}": "Tode in dieser Sitzung: {n}",
    "Session {h}:{m} h": "Sitzung {h}:{m} h",
    "Session {m} min": "Sitzung {m} min",
    "{n} Map": "{n} Karte",
    "{n} Maps": "{n} Karten",
    "⚠ Game in {mode}: set Display Mode to Windowed": "⚠ Spiel in {mode}: Anzeigemodus auf Fenster stellen",
    "The game's display mode is {mode}, so the game covers the bar.\n"
    "In the game: Options → Graphics → Display Mode: Windowed. PoE Bar then puts the game "
    "above the bar, without a border.":
        "Der Anzeigemodus des Spiels ist {mode}, deshalb verdeckt das Spiel die Bar.\n"
        "Im Spiel: Optionen → Grafik → Anzeigemodus: Fenster. PoE Bar setzt das Spiel dann "
        "ohne Rahmen über die Bar.",
    # --- regex clipboard
    "Empty.\nCopy a regex on {site},\nthen “+ paste”.": "Leer.\nRegex auf {site} kopieren,\ndann „+ einfügen“.",
    "{regex}\n({n} characters)": "{regex}\n({n} Zeichen)",
    "✓ Copied": "✓ Kopiert",
    "Edit regex": "Regex bearbeiten",
    "New regex": "Neue Regex",
    "Name": "Name",
    "Regex (paste from {site})": "Regex (von {site} einfügen)",
    "Paste the regex here (Ctrl+V)": "Regex hier einfügen (Strg+V)",
    "{n} / 250 characters": "{n} / 250 Zeichen",
    "  – too long for the in-game search!": "  – zu lang für die Suche im Spiel!",
    "Delete": "Löschen",
    "Cancel": "Abbrechen",
    "Save": "Speichern",
    # --- rates and chart
    "updating…": "aktualisiere…",
    "No rates": "Keine Kurse",
    "Loading rates…": "Lade Kurse…",
    "Error: {error}": "Fehler: {error}",
    "offline – {when}": "offline – {when}",
    "as of {when}": "Stand {when}",
    "Rates from poe.ninja, league {league}, fetched at {when}\nRequests to poe.ninja since start: {n}":
        "Kurse von poe.ninja, Liga {league}, geholt um {when}\nAnfragen an poe.ninja seit dem Start: {n}",
    "Change in 7 days": "Änderung in 7 Tagen",
    "Change in 3 days, measured in {unit}": "Änderung in 3 Tagen, gemessen in {unit}",
    "Rising": "Steigt",
    "The currencies that rose most in the last three days, in place of the links":
        "Die Währungen, die in den letzten drei Tagen am meisten gestiegen sind, anstelle der Links",
    "Back to the links": "Zurück zu den Links",
    "Nothing rose in the last three days": "In den letzten drei Tagen ist nichts gestiegen",
    "Flip": "Flip",
    "good to flip": "gut flippbar",
    "flippable": "flippbar",
    "little trade, orders fill slowly": "wenig Handel, Orders füllen sich langsam",
    "falling: sell soon, don't hold": "fällt: bald verkaufen, nicht halten",
    "rising: buy early, sell into the rise": "steigt: früh kaufen, in den Anstieg verkaufen",
    "stable: earn the spread between buy and sell orders":
        "stabil: Spanne zwischen Kauf- und Verkaufsorders abschöpfen",
    "Volume {vol} Div · 7 days {trend}": "Volumen {vol} Div · 7 Tage {trend}",
    "Price history": "Preisverlauf",
    "{span}: low {low} · high {high}": "{span}: Tief {low} · Hoch {high}",
    "loading history…": "lade Verlauf…",
    # --- guide layer
    "Previous guide page": "Vorige Guide-Seite",
    "Next guide page": "Nächste Guide-Seite",
    "Settings: zone guide, height, screen…": "Einstellungen: Zonen-Guide, Höhe, Bildschirm…",
    "Now": "Jetzt",
    "Next": "Danach",
    "Zone": "Zone",
    "Now · {zone}": "Jetzt · {zone}",
    "Next · {zone}": "Danach · {zone}",
    "Zone · {act}": "Zone · {act}",
    "Speedrun · Campaign": "Speedrun · Kampagne",
    "Zone guide": "Zonen-Guide",
    "waiting for the game log": "wartet auf das Spiel-Log",
    "The guide follows the zone changes in logs/Client.txt.": "Der Guide folgt den Gebietswechseln in logs/Client.txt.",
    "{act} · page {n}/{total}": "{act} · Seite {n}/{total}",
    "{act} · zone {n}/{total}": "{act} · Zone {n}/{total}",
    "The guide does not know this zone yet (new game version?). It shows the last known page.":
        "Der Guide kennt dieses Gebiet noch nicht (neue Spielversion?). Er zeigt die letzte bekannte Seite.",
    "Waypoint": "Wegpunkt",
    "Town": "Stadt",
    "Hub town": "Hauptstadt",
    "Map": "Karte",
    "Route: domistae's PoE2 Guide (poe2-leveling, MIT) for Acts 1–4, PoE Bar's own pages for Acts 5–6 (1.0).\n"
    "Settings → Guide route switches to Exile UI's compass route.":
        "Route: domistaes PoE2 Guide (poe2-leveling, MIT) für Akt 1–4, eigene Seiten von PoE Bar für Akt 5–6 (1.0).\n"
        "Einstellungen → Guide-Route wechselt zur Kompass-Route von Exile UI.",
    "Rewards": "Belohnungen",
    "Bosses": "Bosse",
    "Crafting": "Crafting",
    "(opt.)": "(opt.)",
    "no special rewards on this page": "keine besonderen Belohnungen auf dieser Seite",
    "{n} gems to choose from": "{n} Edelsteine zur Wahl",
    "{n} at the vendor": "{n} beim Händler",
    "gem reward (class known after the first level-up)": "Edelstein-Belohnung (Klasse erst nach dem ersten Stufenaufstieg bekannt)",
    "The guide is at {zone}. ◀ ▶ turn the pages by hand.": "Der Guide steht bei {zone}. ◀ ▶ blättern von Hand.",
    "rec. {lo} | {me} | {hi}": "empf. {lo} | {me} | {hi}",
    "you {me}": "du {me}",
    "starts with a new character": "startet mit einem neuen Charakter",
    "Reset the speedrun": "Speedrun zurücksetzen",
    "Starts by itself when a new character enters the first zone. Right-click: reset the speedrun":
        "Startet von selbst, wenn ein neuer Charakter die erste Zone betritt. Rechtsklick: Speedrun zurücksetzen",
    "in {zone}": "in {zone}",
    "Campaign done": "Kampagne geschafft",
    "  (Best {t})": "  (Bestzeit {t})",
    " · paused": " · pausiert",
    "Look for:": "Achte auf:",
    "{league} only:": "Nur {league}:",
    # guide.py: act names and reward words
    "Act {n}": "Akt {n}",
    "Interlude {n}": "Interlude {n}",
    "Endgame": "Endgame",
    "Checkpoint": "Checkpoint",
    "Portal": "Portal",
    "Quest": "Quest",
    "Arena": "Arena",
    "Hideout": "Versteck",
    "Uncut Skill Gem": "Ungeschliffener Fertigkeitsedelstein",
    "Uncut Support Gem": "Ungeschliffener Unterstützungsedelstein",
    "Uncut Spirit Gem": "Ungeschliffener Geistedelstein",
    "Rune": "Rune",
    "Ring": "Ring",
    "Flasks": "Fläschchen",
    "Trial": "Prüfung",
    "Crafting Recipe": "Crafting-Rezept",
    "skip": "überspringen",
    "Book: skill points": "Buch: Fertigkeitspunkte",
    "Permanent buff": "Dauerhafter Bonus",
    "Ascendancy trial": "Aszendenz-Prüfung",
    # --- settings window
    "PoE Bar – Settings": "PoE Bar – Einstellungen",
    "automatic": "automatisch",
    "about a ninth of the screen height (160 px at 1440p)": "etwa ein Neuntel der Bildschirmhöhe (160 px bei 1440p)",
    "Bar height": "Höhe der Bar",
    "Back to the bottom": "Zurück nach unten",
    "Put the free bar back at the bottom of its screen, full width":
        "Die freie Bar wieder in voller Breite an den unteren Bildschirmrand setzen",
    "Bottom edge: the bar covers the taskbar while the game runs. Above the taskbar: Windows keeps a strip "
    "free for it, so a maximized window ends above both. Free: the bar stays on top where you put it; "
    "everything in it grows and shrinks with its size.":
        "Unterer Rand: Die Bar verdeckt die Taskleiste, solange das Spiel läuft. Oberhalb der Taskleiste: "
        "Windows hält einen Streifen frei, ein maximiertes Fenster endet über beiden. Frei: Die Bar bleibt "
        "oben, wo du sie hinlegst; alles darin wächst und schrumpft mit ihrer Größe.",
    "Width of the docked bar, in % of the screen.": "Breite der angedockten Bar in % des Bildschirms.",
    "Game window": "Spielfenster",
    "With the bar on the bottom edge: while the game runs, its window becomes borderless, as wide as the "
    "screen and ends exactly at the bar. In the game use Display mode: Windowed. Off: the frame comes back.":
        "Mit der Bar am unteren Rand: Solange das Spiel läuft, wird sein Fenster rahmenlos, so breit wie der "
        "Bildschirm und endet genau an der Bar. Im Spiel Anzeigemodus: Fenster wählen. Aus: Der Rahmen kommt zurück.",
    "Screen of the game (automatic)": "Bildschirm des Spiels (automatisch)",
    "Main screen (automatic)": "Hauptbildschirm (automatisch)",
    "Layout": "Aufbau",
    "Move, hide and resize the parts of the bar and its layers.":
        "Teile der Bar und ihrer Ebenen verschieben, ausblenden und in der Größe ändern.",
    "automatic (small below 160 px height)": "automatisch (klein unter 160 px Höhe)",
    "small": "klein",
    "medium": "mittel",
    "large (bar of 170 px or more)": "groß (Bar ab 170 px)",
    "Autostart": "Autostart",
    "Starts in the tray when you log in; the bar appears as soon as PoE runs.":
        "Startet bei der Anmeldung im Tray; die Bar erscheint, sobald PoE läuft.",
    "Animations": "Animationen",
    "Short effects every 16–31 s (≈ 0.5 % of one CPU core). Off: 0 %.":
        "Kurze Effekte alle 16–31 s (≈ 0,5 % eines CPU-Kerns). Aus: 0 %.",
    "Site icons": "Seiten-Symbole",
    "Each site's icon on its link button, fetched once from that site and cached.":
        "Das Symbol jeder Seite auf ihrem Link-Knopf, einmal von der Seite geladen und zwischengespeichert.",
    "Area, map timer and deaths from the game's logs/Client.txt. Read only, nothing leaves your PC.":
        "Gebiet, Karten-Timer und Tode aus logs/Client.txt des Spiels. Nur gelesen, nichts verlässt deinen PC.",
    "show by itself in the campaign": "in der Kampagne von selbst zeigen",
    "optional rewards": "optionale Belohnungen",
    "Route, rewards (uncut gems, books, recipes) and speedrun timer per zone. "
    "Data: Exile UI and, for PoE 2, domistae's PoE2 Guide (both MIT).":
        "Route, Belohnungen (ungeschliffene Edelsteine, Bücher, Rezepte) und Speedrun-Timer pro Gebiet. "
        "Daten: Exile UI und für PoE 2 domistaes PoE2 Guide (beide MIT). Die Inhalte sind englisch.",
    "League start (no gear)": "Ligastart (ohne Ausrüstung)",
    "Twink (with gear)": "Twink (mit Ausrüstung)",
    "Bandits: kill all": "Banditen: alle töten",
    "Help Alira": "Alira helfen",
    "Help Kraityn": "Kraityn helfen",
    "Help Oak": "Oak helfen",
    "PoE 1 only, act 2": "Nur PoE 1, Akt 2",
    "PoE 2: checklist with visual cues (domistae)": "PoE 2: Checkliste mit Orientierungshilfen (domistae)",
    "PoE 2: compass route (Exile UI)": "PoE 2: Kompass-Route (Exile UI)",
    "domistae's PoE2 Guide: steps, rewards, tips and the patch's visual cues per zone.\n"
    "Exile UI: compass directions per zone. The mode and bandit choice apply to Exile UI.":
        "domistaes PoE2 Guide: Schritte, Belohnungen, Tipps und die Orientierungshilfen des Patches pro Gebiet.\n"
        "Exile UI: Himmelsrichtungen pro Gebiet. Modus und Banditen-Wahl gelten für Exile UI.",
    "Guide route": "Guide-Route",
    "Overlay over the game (own Firefox profile)": "Overlay über dem Spiel (eigenes Firefox-Profil)",
    "Default browser": "Standardbrowser",
    "Open links in": "Links öffnen in",
    "Saved in {path}": "Gespeichert in {path}",
    "Close": "Schließen",
    "The bar is free ({w} × {h} px): drag its edges to resize it, drag an empty spot to move it.":
        "Die Bar ist frei ({w} × {h} px): Ränder ziehen ändert die Größe, eine leere Stelle ziehen verschiebt sie.",
    "the game window becomes {w} × {h} px": "das Spielfenster wird {w} × {h} px groß",
    "the game window stays as it is": "das Spielfenster bleibt, wie es ist",
    "The bar will be {w} × {h} px on the bottom edge; {game}. Changes apply at once.":
        "Die Bar wird {w} × {h} px am unteren Rand; {game}. Änderungen gelten sofort.",
    "The bar will be {w} × {h} px; a maximized game window ends above it ({w} × {gh} px). Changes apply at once.":
        "Die Bar wird {w} × {h} px; ein maximiertes Spielfenster endet darüber ({w} × {gh} px). Änderungen gelten sofort.",
    "The game window will be {w} × {gh} px, the bar {w} × {h} px. Changes apply at once.":
        "Das Spielfenster wird {w} × {gh} px, die Bar {w} × {h} px. Änderungen gelten sofort.",
    # --- customize window
    "PoE Bar – Customize": "PoE Bar – Anpassen",
    "Customize the bar": "Bar anpassen",
    "{layer} layer": "Ebene {layer}",
    "Hidden": "Ausgeblendet",
    "Statues at both ends (on wide screens)": "Statuen an beiden Enden (auf breiten Bildschirmen)",
    "Reset to default": "Auf Standard zurücksetzen",
    "Drag to move": "Ziehen zum Verschieben",
    "Drag to move; stays in this layer": "Ziehen zum Verschieben; bleibt in dieser Ebene",
    "Further left": "Weiter links",
    "Further right": "Weiter rechts",
    "Width in % of the automatic width": "Breite in % der automatischen Breite",
    "Layer": "Ebene",
    # module and layer names (app.MODULES, app.LAYERS)
    "Browser / Trade tool": "Browser / Trade-Tool",
    "Links": "Links",
    "Game log: area, run timer, deaths": "Spiel-Log: Gebiet, Run-Timer, Tode",
    "Regex clipboard": "Regex-Ablage",
    "Buttons: chart, refresh, settings": "Knöpfe: Chart, Aktualisieren, Einstellungen",
    "Currency card": "Währungskarte",
    "Price cards": "Preiskarten",
    "Price chart": "Preis-Chart",
    "Guide: zone card": "Guide: Zonenkarte",
    "Guide: now": "Guide: jetzt",
    "Guide: next zone": "Guide: nächstes Gebiet",
    "Guide: zone facts": "Guide: Gebietsdaten",
    "Guide: speedrun": "Guide: Speedrun",
    "Chart": "Chart",
    "Guide": "Guide",
    "stays": "bleibt",
    "Each layer lists its parts from left to right. Drag a part to another place, into another layer or to "
    "Hidden; or use ◀ ▶ and its layer menu. Size: wider or narrower than the automatic width. Parts marked "
    "“stays” keep their layer. Changes apply at once.":
        "Jede Ebene zeigt ihre Teile von links nach rechts. Ziehe ein Teil an eine andere Stelle, in eine andere "
        "Ebene oder nach Ausgeblendet, oder nutze ◀ ▶ und das Ebenen-Menü. Größe: breiter oder schmaler als die "
        "automatische Breite. Teile mit „bleibt“ behalten ihre Ebene. Änderungen gelten sofort.",
    "e.g. good waystones / vendor movement speed": "z. B. gute Wegsteine / Händler Bewegungsgeschwindigkeit",
    "more than ±{r} levels apart: less experience": "mehr als ±{r} Stufen Abstand: weniger Erfahrung",
    # --- edit mode on the bar (editmode.py) and the list window
    "Edit the bar": "Bar bearbeiten",
    "Edit the bar…": "Bar bearbeiten…",
    "Finish editing": "Bearbeiten beenden",
    "Customize the bar (list)…": "Bar anpassen (Liste)…",
    "Hidden:": "Ausgeblendet:",
    "nothing hidden": "nichts ausgeblendet",
    "Undo": "Rückgängig",
    "Undo the last change (Ctrl+Z)": "Letzte Änderung rückgängig machen (Strg+Z)",
    "Default": "Standard",
    "The default arrangement, all widths 100 %": "Die Standard-Anordnung, alle Breiten 100 %",
    "Statues": "Statuen",
    "List…": "Liste…",
    "The same as a list, in a window": "Dasselbe als Liste, in einem Fenster",
    "Done": "Fertig",
    "Finish editing (Esc)": "Bearbeiten beenden (Esc)",
    "Drag into the bar, or click to add it at the end of this layer":
        "In die Bar ziehen, oder klicken, um es hinten in dieser Ebene anzufügen",
    "Hide": "Ausblenden",
    "Move to layer": "In Ebene verschieben",
    "Reset width": "Breite zurücksetzen",
    "This part stays in its layer": "Dieser Teil bleibt in seiner Ebene",
    "stays in its layer": "bleibt in seiner Ebene",
    "Edit on the bar": "Auf der Bar bearbeiten",
    "Drag the parts around on the bar itself": "Die Teile direkt auf der Bar verschieben",
    "drop parts here": "Teile hierher ziehen",
    # --- settings pages, link editor, menus
    "General": "Allgemein",
    "Bar": "Bar",
    "Advanced": "Erweitert",
    "Twitch": "Twitch",
    "Appearance": "Aussehen",
    "As lists…": "Als Listen…",
    "Parts of the bar": "Teile der Bar",
    "Move, hide and resize the parts of the bar and its layers: drag them on the bar, or arrange them as lists.":
        "Teile der Bar und ihrer Ebenen verschieben, ausblenden und in der Breite ändern: direkt auf der Bar "
        "ziehen oder als Listen anordnen.",
    "Your own links": "Eigene Links",
    "Shown after the bar's own links, per game. Drag a row to change the order.":
        "Erscheinen nach den Links der Bar, je Spiel. Eine Zeile ziehen, um die Reihenfolge zu ändern.",
    "Twitch chat": "Twitch-Chat",
    "Coming with the Twitch chat module.": "Kommt mit dem Twitch-Chat-Modul.",
    "found by itself": "wird selbst gefunden",
    "Choose…": "Auswählen…",
    "Client.txt ({game})": "Client.txt ({game})",
    "Only if the bar does not find the game's log by itself (logs/Client.txt in the game's folder). Empty: found by itself.":
        "Nur nötig, wenn die Bar das Log des Spiels nicht selbst findet (logs/Client.txt im Spielordner). "
        "Leer: wird selbst gefunden.",
    "Choose the game's Client.txt": "Client.txt des Spiels auswählen",
    "Open the config folder": "Konfigurationsordner öffnen",
    "Reset all settings…": "Alle Einstellungen zurücksetzen…",
    "Settings file": "Einstellungsdatei",
    "Version": "Version",
    "Reset all settings?": "Alle Einstellungen zurücksetzen?",
    "Every setting, your own links, the layout of the bar and the regex entries go back to the defaults. The bar starts anew.":
        "Alle Einstellungen, eigenen Links, die Anordnung der Bar und die Regex-Einträge kehren zum Standard "
        "zurück. Die Bar startet neu.",
    "Reset": "Zurücksetzen",
    "+ Add link": "+ Link hinzufügen",
    "No links of your own yet.": "Noch keine eigenen Links.",
    "Drag to change the order": "Ziehen, um die Reihenfolge zu ändern",
    "Further up (further left on the bar)": "Weiter nach oben (auf der Bar weiter links)",
    "Further down (further right on the bar)": "Weiter nach unten (auf der Bar weiter rechts)",
    "Delete this link": "Diesen Link löschen",
    "A link starts with https:// (or http://)": "Ein Link beginnt mit https:// (oder http://)",
    "Hide “{part}”": "„{part}“ ausblenden",
    # --- Twitch chat (chatview.py, settings → Twitch)
    "No Twitch channel set.": "Kein Twitch-Kanal eingestellt.",
    "Set a channel…": "Kanal einstellen…",
    "▼ new messages": "▼ neue Nachrichten",
    "connecting…": "verbinde…",
    "live": "live",
    "off": "aus",
    "offline, trying again": "offline, neuer Versuch",
    "Channel": "Kanal",
    "channel name or twitch.tv/… link": "Kanalname oder twitch.tv/…-Link",
    "Read only and anonymous: no login, no token, nothing is ever sent to the chat.":
        "Nur lesend und anonym: kein Login, kein Token, es wird nie etwas in den Chat geschickt.",
    "Show the chat": "Chat zeigen",
    "Connects only while the chat is part of the bar and the bar is shown.":
        "Verbindet sich nur, solange der Chat Teil der Bar ist und die Bar angezeigt wird.",
    "Emotes": "Emotes",
    "Besides Twitch's own: channel emotes before global ones, 7TV before BTTV before FFZ. Images are loaded once and kept in the cache folder.":
        "Neben Twitchs eigenen: Kanal-Emotes vor globalen, 7TV vor BTTV vor FFZ. Bilder werden einmal geladen "
        "und im Cache-Ordner gespeichert.",
    "Time stamps": "Uhrzeit",
    "Chat text size": "Schriftgröße des Chats",
    "Add to the bar": "Zur Bar hinzufügen",
    "On the bar": "Auf der Bar",
    "in the {layer} layer": "in der Ebene {layer}",
    "hidden: add it, or drag it in while editing the bar": "ausgeblendet: hinzufügen oder beim Bearbeiten der Bar hineinziehen",
    "large": "groß",
    # --- elements (elements.py)
    "Button: browser over the game": "Knopf: Browser über dem Spiel",
    "Button: trade tool": "Knopf: Trade-Tool",
    # --- Expedition price list and the hint beside a remnant (expeditionview.py)
    "Button: Expedition prices (PoE 2)": "Knopf: Expedition-Preise (PoE 2)",
    "What are the rewards of a remnant worth? All of them with live prices":
        "Was sind die Belohnungen eines Remnants wert? Alle mit aktuellen Preisen",
    "Expedition: what is a remnant worth?": "Expedition: Was ist ein Remnant wert?",
    "Prices beside the remnant's list": "Preise direkt neben der Remnant-Liste",
    "Not available here: {what} is missing": "Hier nicht möglich: {what} fehlt",
    "Looks at the game window only, about once a second; never clicks or types":
        "Schaut etwa einmal pro Sekunde nur ins Spielfenster; klickt und tippt nie",
    "Close (Esc)": "Schließen (Esc)",
    "Price of the whole reward. Red edge: worth 1 Divine or more. ~ hardly traded, a guess. "
    "The number after the name: waves of monsters.":
        "Preis der ganzen Belohnung. Roter Rand: mindestens 1 Divine wert. ~ kaum gehandelt, nur geschätzt. "
        "Zahl nach dem Namen: Monsterwellen.",
    "{n} waves": "{n} Wellen",
    "bonus": "Bonus",
    "permanent bonus": "dauerhafter Bonus",
    "no price": "kein Preis",
    "Better, scroll: {what}": "Besser, scrollen: {what}",
    "No remnant read yet": "Noch kein Remnant gelesen",
    "Open a remnant in the game: its rewards are read and compared here by themselves.":
        "Öffne im Spiel ein Remnant: Seine Belohnungen werden von selbst gelesen und hier verglichen.",
    "This remnant": "Dieses Remnant",
    "Last remnant": "Letztes Remnant",
    "no reward with a price": "keine Belohnung mit Preis",
    "Permanent bonus: {what}. Take it if your character does not have it yet.":
        "Dauerhafter Bonus: {what}. Nimm ihn, wenn dein Charakter ihn noch nicht hat.",
    "Prices are being fetched …": "Preise werden geholt …",
    "No prices: {error}": "Keine Preise: {error}",
    "poe.ninja, {time}": "poe.ninja, {time} Uhr",
    "last refresh failed": "letzte Aktualisierung fehlgeschlagen",
    # --- prices on the items of the game's windows (panelview.py)
    "Button: prices in the game's windows (PoE 2)": "Knopf: Preise in den Spielfenstern (PoE 2)",
    "Prices": "Preise",
    "Prices on": "Preise an",
    "Prices off": "Preise aus",
    "Prices in the game (PoE 2)": "Preise im Spiel (PoE 2)",
    "Button for the prices over the game": "Preis-Knopf über dem Spiel",
    "Prices in the stash, inventory, Ritual, at merchants and beside a remnant: on. Click: switch off":
        "Preise in Truhe, Inventar, Ritual, bei Händlern und neben einem Remnant: an. Klick: ausschalten",
    "Prices in the stash, inventory, Ritual, at merchants and beside a remnant: off. Click: switch on":
        "Preise in Truhe, Inventar, Ritual, bei Händlern und neben einem Remnant: aus. Klick: einschalten",
    "Inventory": "Inventar",
    "Stash": "Truhe",
    "Your shop": "Dein Laden",
    "Merchant": "Händler",
    "Ritual": "Ritual",
    "Items": "Gegenstände",
    "Currency Exchange": "Währungsbörse",
    "Your goods in the part of the list that is in view": "Deine Waren im sichtbaren Teil der Liste",
    "within 7 days, against the Divine Orb: {n} %": "in 7 Tagen, gegenüber dem Divine Orb: {n} %",
    "Currency": "Währung",
    "Essences": "Essenzen",
    "Fragments": "Fragmente",
    "Runes": "Runen",
    "Runes 2": "Runen 2",
    "Soul Cores": "Seelenkerne",
    "Idols": "Idole",
    "Augments": "Verstärkungen",
    "Gems": "Gemmen",
    "Search everything on poe.ninja…": "Alles auf poe.ninja suchen…",
    "Market: your currencies, what rose, what to hold, search": "Markt: deine Währungen, Aufsteiger, Halten, Suche",
    "Currencies": "Währungen",
    "Your currencies: price, change in 7 days. Click: chart": "Deine Währungen: Preis, Änderung in 7 Tagen. Klick: Chart",
    "↑ {days} d": "↑ {days} T",
    "Hold {n} d": "{n} T halten",
    "Worth holding for {n} days: what gained from this league day on in past leagues and rises now (an estimate, no promise)":
        "{n} Tage halten: was in früheren Ligen ab diesem Ligatag zulegte und jetzt steigt (eine Schätzung, kein Versprechen)",
    "A name or a part of it, or a kind: omen, essence, body armour, ring …":
        "Ein Name oder ein Teil davon, oder eine Art: Omen, Essenz, Körperrüstung, Ring …",
    "Show all: {tag}": "Alle zeigen: {tag}",
    "All categories": "Alle Kategorien",
    "Look once a day": "Einmal am Tag nachsehen",
    "Check for updates…": "Nach Updates suchen…",
    "Update to {version}…": "Auf {version} aktualisieren…",
    "PoE Bar {version} is ready: tray menu → Updates": "PoE Bar {version} ist da: Tray-Menü → Updates",
    "PoE Bar restarts with the new build…": "PoE Bar startet mit der neuen Version neu…",
    "The update did not work; nothing was changed": "Das Update hat nicht geklappt; nichts wurde geändert",
    "Installing…": "Installiere…",
    "Downloading {version}…": "Lade {version} herunter…",
    "New: PoE Bar {version} ({kind})": "Neu: PoE Bar {version} ({kind})",
    "release": "Version",
    "test build": "Testversion",
    "Newest on GitHub: {version}": "Neueste auf GitHub: {version}",
    "PoE Bar is up to date ({version})": "PoE Bar ist aktuell ({version})",
    "No build for this edition on GitHub yet": "Auf GitHub gibt es für diese Ausgabe noch keine Version",
    "Could not look for updates": "Die Suche nach Updates hat nicht geklappt",
    "This build: {version}": "Diese Version: {version}",
    "Looking for a newer build…": "Suche nach einer neueren Version…",
    "Update and restart": "Aktualisieren und neu starten",
    "Release page": "Seite der Version",
    "Offer test builds too": "Auch Testversionen anbieten",
    "PoE Bar update": "PoE-Bar-Update",
    "⤢ Market window": "⤢ Marktfenster",
    "Market": "Markt",
    "✕ Close": "✕ Schließen",
    "Back to the game (Esc)": "Zurück zum Spiel (Esc)",
    "The market in a window of its own: more tiles, a large chart and every detail":
        "Der Markt in einem eigenen Fenster: mehr Kacheln, ein großer Chart und alle Details",
    "Click a tile: its price history and every detail": "Kachel anklicken: Preisverlauf und alle Details",
    "poe.ninja, 7 days: {change}": "poe.ninja, 7 Tage: {change}",
    "Show everything of one kind: currency, omens, essences, body armour, rings …":
        "Alles einer Art zeigen: Währung, Omen, Essenzen, Körperrüstung, Ringe …",
    "{n} more: type more to narrow it down": "{n} weitere: mehr tippen, um einzugrenzen",
    "Nothing found": "Nichts gefunden",
    "No prices yet: they are loading": "Noch keine Preise: sie werden geladen",
    "Omens": "Omen",
    "Abyss": "Abgrund",
    "Breach": "Breach",
    "Delirium": "Delirium",
    "Expedition": "Expedition",
    "Verisium": "Verisium",
    "Uniques": "Uniques",
    "Weapons": "Waffen",
    "Body Armour": "Körperrüstung",
    "Helmets": "Helme",
    "Helmet": "Helm",
    "Gloves": "Handschuhe",
    "Boots": "Stiefel",
    "Shields": "Schilde",
    "Shield": "Schild",
    "Foci & Quivers": "Foki & Köcher",
    "Off-hands": "Nebenhand",
    "Flasks & more": "Fläschchen & Co.",
    "Shields, foci and quivers": "Schilde, Foki und Köcher",
    "Flasks, charms, tablets and relics": "Fläschchen, Talismane, Tafeln und Reliquien",
    "Every omen, the Ritual's and the others": "Alle Omen, die des Rituals und die anderen",
    "Focus": "Fokus",
    "Quiver": "Köcher",
    "Talisman": "Talisman",
    "Rings": "Ringe",
    "Amulets": "Amulette",
    "Amulet": "Amulett",
    "Belts": "Gürtel",
    "Belt": "Gürtel",
    "Jewels": "Juwelen",
    "Charm": "Talisman",
    "Relic": "Reliquie",
    "Tablets": "Tafeln",
    "some pictures did not load": "einige Bilder ließen sich nicht laden",
    "Show the card with the most valuable things": "Karte mit den wertvollsten Dingen zeigen",
    "Tags only on stacks worth at least this much. Click: next step":
        "Preisschilder nur an Stapeln, die mindestens so viel wert sind. Klick: nächste Stufe",
    "Tags": "Schilder",
    "Refresh the prices now": "Preise jetzt aktualisieren",
    "Fold the card away": "Karte einklappen",
    "from {n} Ex": "ab {n} Ex",
    "all": "alle",
    "Price tags on the items: show them again in this window": "Preisschilder in diesem Fenster wieder zeigen",
    "Price tags on the items: hide them in this window": "Preisschilder in diesem Fenster ausblenden",
    "one piece: {price}": "ein Stück: {price}",
    "Click: copy the name · right-click: wiki": "Klick: Namen kopieren · Rechtsklick: Wiki",
    "Good values: this one can be worth more than the usual price shown here":
        "Gute Werte: Dieses Stück kann mehr wert sein als der übliche Preis, der hier steht",
    "Nothing with a price in here": "Hier liegt nichts mit einem Preis",
    "Ritual: show what to defer (PoE 2)": "Ritual: zeigen, was sich zum Zurückstellen (Defer) lohnt (PoE 2)",
    "thousands,": "thousands.",
    "DEFER": "DEFER",
    "BUY": "KAUFEN",
    "The Tribute could not be read": "Das Tribute ließ sich nicht lesen",
    "{n} Tribute · {r} rerolls": "{n} Tribute · {r} Würfe",
    "fees {n}": "Gebühren {n}",
    "purchases {n}": "Käufe {n}",
    "{n} left": "{n} übrig",
    "Point at the ones with “?” once: their cost decides": "Einmal auf die mit „?“ zeigen: Ihr Preis entscheidet",
    "Do what is marked, then reroll": "Erst das Markierte, dann neu würfeln",
    "Nothing here is worth it: reroll": "Hier lohnt sich nichts: neu würfeln",
    "Do what is marked, no more reroll": "Nur das Markierte, nicht mehr würfeln",
    "Too little Tribute for another reroll": "Zu wenig Tribute für einen weiteren Wurf",
    "Nothing here is worth it": "Hier lohnt sich nichts",
    "Deferring pays from about {price} per 1,000 Tribute of the original cost":
        "Zurückstellen (Defer) lohnt ab etwa {price} je 1.000 Tribute vom ursprünglichen Preis",
    "Deferring takes {fee} % of the original cost and makes a favour 6 % of it cheaper the next time. All in all "
    "it costs as much Tribute as buying, only in parts: that pays for what brings more than the same Tribute "
    "does elsewhere. The small omens are the measure, at today's prices.":
        "Zurückstellen (Defer) kostet {fee} % vom ursprünglichen Preis und macht das Stück beim nächsten Mal um 6 % davon "
        "billiger. Insgesamt kostet es so viel Tribute wie der Kauf, nur in Raten: Das lohnt sich für alles, was mehr "
        "bringt als dasselbe Tribute anderswo. Maßstab sind die kleinen Omen zu heutigen Preisen.",
    "Finish all the altars of a map first: their Tribute adds up, and what is left is lost with the map.":
        "Erst alle Altäre der Karte abschließen: Ihr Tribute kommt zusammen, und was übrig bleibt, ist mit der Karte verloren.",
    "costs about {n} Tribute, not read yet": "kostet etwa {n} Tribute, noch nicht gelesen",
    "costs {n} Tribute": "kostet {n} Tribute",
    "fee now {n}, {all} in all after {r} times": "Gebühr jetzt {n}, nach {r}-mal insgesamt {all}",
    "fee now {n}": "Gebühr jetzt {n}",
    "the fee of {n} is more than you have": "für die Gebühr von {n} reicht dein Tribute nicht",
    "deferring pays up to {n}": "Zurückstellen lohnt bis {n}",
    "{n} special tabs seen: {sum}": "{n} Spezialfächer gesehen: {sum}",
    "found since the last town or hideout: +{sum}": "gefunden seit Stadt oder Versteck: +{sum}",
    "Item pictures: {n} of {of}": "Bilder der Gegenstände: {n} von {of}",
    "copied": "kopiert",
    "Button: Chart": "Knopf: Chart",
    "Button: what rose most": "Knopf: stärkste Aufsteiger",
    "Button: Top 30 (PoE 2)": "Knopf: Top 30 (PoE 2)",
    "Top 30: what rose most": "Top 30: stärkste Aufsteiger",
    "Worth holding: crafting and other": "Halten lohnt: Crafting und anderes",
    "Hold {n} d: crafting": "{n} T halten: Crafting",
    "Hold {n} d: other": "{n} T halten: anderes",
    "The start of the league is not known": "Der Beginn der Liga ist nicht bekannt",
    "Picks from league day {n} on, today is day {day}": "Empfehlungen ab Ligatag {n}, heute ist Tag {day}",
    "From league day {n} on, past leagues say nothing reliable any more":
        "Ab Ligatag {n} sagen frühere Ligen nichts Verlässliches mehr",
    "Nothing fits today": "Heute passt nichts",
    "In past leagues, bought on day {day} and held for {n} days:":
        "In früheren Ligen, an Tag {day} gekauft und {n} Tage gehalten:",
    "This league, last {n} days: {change}": "Diese Liga, letzte {n} Tage: {change}",
    "Shown is the middle league, measured in Divine Orbs. An estimate, no promise: a patch can change everything.":
        "Gezeigt ist die mittlere Liga, in Divine Orbs gemessen. Eine Schätzung, kein Versprechen: Ein Patch kann alles ändern.",
    "Button: back to the main layer (Top 30)": "Knopf: zurück zur Hauptebene (Top 30)",
    "Button: refresh the prices (Top 30)": "Knopf: Preise aktualisieren (Top 30)",
    "Top 30": "Top 30",
    "1 d": "1 d",
    "10 d": "10 d",
    "Price histories of the 30 items that rose most in 1, 3, 7 or 10 days":
        "Preisverläufe der 30 Gegenstände, die in 1, 3, 7 oder 10 Tagen am stärksten gestiegen sind",
    "What rose most in the last day": "Was am letzten Tag am stärksten gestiegen ist",
    "What rose most in the last {days} days": "Was in den letzten {days} Tagen am stärksten gestiegen ist",
    "Refresh the prices now": "Preise jetzt aktualisieren",
    "Loading price histories…": "Preisverläufe werden geladen…",
    "Loading price histories… {n} of {of}": "Preisverläufe werden geladen… {n} von {of}",
    "No price histories: {error}": "Keine Preisverläufe: {error}",
    "Nothing rose in this time": "In dieser Zeit ist nichts gestiegen",
    "Only for PoE 2": "Nur für PoE 2",
    "{n} offers": "{n} Angebote",
    "Volume {vol} Div": "Handel {vol} Div",
    "Change measured in Divine Orbs": "Veränderung in Divine Orbs gemessen",
    "Click: chart · Right-click: wiki": "Klick: Chart · Rechtsklick: Wiki",
    "Time of the rates": "Uhrzeit der Kurse",
    "Button: refresh the rates": "Knopf: Kurse aktualisieren",
    "Button: settings": "Knopf: Einstellungen",
    "Button: hide the bar": "Knopf: Bar ausblenden",
    "Button: quit": "Knopf: Beenden",
    "Button: back to the main layer (chart)": "Knopf: zurück zur Hauptebene (Chart)",
    "Button: refresh the rates (chart)": "Knopf: Kurse aktualisieren (Chart)",
    "Button: settings (chart)": "Knopf: Einstellungen (Chart)",
    "Button: previous guide page": "Knopf: vorige Guide-Seite",
    "Button: next guide page": "Knopf: nächste Guide-Seite",
    "Button: back to the main layer (guide)": "Knopf: zurück zur Hauptebene (Guide)",
    "Button: settings (guide)": "Knopf: Einstellungen (Guide)",
    "Button: hide the bar (guide)": "Knopf: Bar ausblenden (Guide)",
    "Button: quit (guide)": "Knopf: Beenden (Guide)",
    "Show layer": "Ebene zeigen",
    "Each layer lists its elements from left to right: cards, every link and every button. Drag one to another place, into another layer or to Hidden; or use ◀ ▶ and its layer menu. Width: wider or narrower than the automatic width. Changes apply at once.": "Jede Ebene zeigt ihre Elemente von links nach rechts: Karten, jeden Link und jeden Knopf. Ziehe eines an eine andere Stelle, in eine andere Ebene oder nach Ausgeblendet, oder nutze ◀ ▶ und sein Ebenen-Menü. Breite: breiter oder schmaler als die automatische Breite. Änderungen gelten sofort.",
}
