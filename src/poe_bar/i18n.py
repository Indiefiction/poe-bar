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
    "Button: Chart": "Knopf: Chart",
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
