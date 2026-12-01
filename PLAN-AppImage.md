# PoE Bar als AppImage – Plan

Stand: 1. Dezember 2026. Phase 0 und Phase 1 sind fertig, das AppImage ist gebaut und getestet. Offen: GNOME-Test, Veröffentlichung, Zusatzfunktionen aus Phase 3.

## Stand Phase 1 (1.12.)

- **Bau:** `packaging/build-appimage.sh` baut `dist/PoE-Bar-<version>-dev-x86_64.AppImage` (64 MB). Daneben liegen die Paketliste und die SHA-256-Prüfsumme.
  - Startskript: `packaging/appimage/poe-bar`. Es lädt zuerst gtk4-layer-shell, setzt `GSK_RENDERER=cairo` und die AppImage-Edition.
  - Schriften: Noto Serif und Noto Serif Display, 12 Dateien vom System, mit OFL-Text.
  - Lizenzen: Im AppImage liegen alle Lizenztexte der Pakete (`share/licenses`), dazu `LICENSE`, `CREDITS.md` und `packages.txt` (`share/doc/poe-bar`).
- **Code:** `edition.py`, `layout/dock.py`, `dock.py`, `screens.py`, `tray.py`, `autostart.py`, `fonts.py`; Weiche in `app.py` und `settings.py`.
- **Getestet:**
  - im Test-KWin: Andocken per Layer-Shell auf dem Bildschirm des Spiels, ohne Knopfspalte, mit mitgelieferten Schriften
  - in sechs Distributionen
  - ohne FUSE
  - Schriften auf Alpine, das selbst keine hat
  - auf dem echten Plasma mit eigenem Test-Home: Tray-Symbol und Menü, Autostart an und aus, Höhe, Beenden
  - PC-Version mit dem neuen Code: Einstellungen, Vorschaubilder, echter Neustart mit KWin-Skript
- **Messwerte:** CPU-Last mit cairo bei sichtbarer Leiste: 0,17 % eines Kerns. Schriftgröße „groß“ braucht 167 px Höhe.
- **Projektseite:** `docs/index.html`, schlicht und auf Englisch; keine fremden Schriften oder Skripte.
- **Offen:**
  - GNOME-Test (rund 600 MB Download)
  - Veröffentlichung: Repository, Releases, GitHub Pages
  - Quellcode der LGPL-Bibliotheken zu jedem Release
  - Build in GitHub Actions mit Attestierung
  - Update-Hinweis, englische Oberfläche, Ersteinrichtung (Phase 3)

## Stand Phase 0 (1.12.)

- **Bauumgebung:** `build/arch/` ist ein sauberes Arch-Grundsystem (Image vom 1.11., Signatur geprüft) und läuft ohne Root über bubblewrap (`packaging/buildroot.sh`).
- **Bau:** `packaging/build-prototype.sh` baut mit quick-sharun `build/appimage-proto/out/*.AppImage`, eine Kopie liegt in `dist/`. Größe 62 MB; drin sind Python 3.14, GTK 4.24, gtk4-layer-shell 1.3 und der eigene glibc-Lader. GTK zeichnet mit cairo, Grafiktreiber sind nicht dabei.
- **Neue Bausteine:**
  - `src/poe_bar/dock.py`: Andocken über Layer-Shell, Ersatzweg X11
  - `src/poe_bar/tray.py`: Tray über StatusNotifierItem und DBusMenu
  - `src/poe_bar/screens.py`: Spielfenster und Bildschirm über XWayland/RandR
  - Prototyp: `packaging/prototype/poe-bar-proto`
- **Getestet in einem unsichtbaren KWin** (2 virtuelle Bildschirme, Ersatz-Spielfenster; `packaging/tests/run-nested.sh`):
  - Die Leiste dockt per Layer-Shell auf dem Bildschirm des Spielfensters an.
  - Ein maximiertes Fenster endet genau über der Leiste.
  - Die X11-Namen der Bildschirme stimmen mit denen von GTK überein.
  - X11-Ersatzweg: Fenstertyp, Streifen und Position sind richtig gesetzt. KWin unter Wayland hält den Streifen für X11-Fenster aber nicht frei; das spielt keine Rolle, weil KWin Layer-Shell nutzt.
- **Getestet auf dem echten Plasma, ohne Leiste:**
  - Das laufende PoE 1 wurde per Prozess-ID auf DP-3 gefunden.
  - Das Tray-Symbol wurde angenommen.
  - Das Menü funktioniert: Ein Klick auf eine Höhe stellt sie um.
- **Getestet auf sechs Distributionen** (`packaging/tests/indistro.sh`; Grundsysteme in `build/distros/`, jeweils im unsichtbaren Test-KWin):
  - Ubuntu 22.04.5, Ubuntu 24.04.5, Debian 12, Fedora 45, openSUSE Tumbleweed und Alpine 3.24 (musl statt glibc).
  - Überall: Andocken per Layer-Shell, Bildschirm des Spiels, freier Streifen für maximierte Fenster.
  - Der X11-Ersatzweg funktioniert auch unter Ubuntu 24.04 und Fedora 45.
  - Ohne FUSE wechselt die AppImage-Datei von selbst auf Entpacken und Starten.
  - HTTPS: Das eingepackte Python nutzt die Zertifikate des Systems. Getestet mit Fedora, openSUSE und Alpine, sowie Debian und Ubuntu mit `/etc/ssl/certs`. Die nackten Basisbilder von Debian und Ubuntu haben gar keine Zertifikate; jede Desktop-Installation hat sie.
- **Für Phase 1 gemerkt:**
  - Schriften mitliefern; Minimal-Systeme haben keine.
  - Wenn das System keine Zertifikate hat, eine klare Meldung statt eines stillen Fehlers beim Abruf der Kurse.
- **Offen:**
  - GNOME: Hält Mutter den X11-Streifen frei, erscheint das Tray-Symbol? Dafür bräuchte es eine GNOME-Shell (rund 600 MB) oder eine VM.
  - Bedienung von Hand durch dich

## Ziel

- Das AppImage startet als **Tray-Symbol**, ohne sichtbare Leiste.
- Startet PoE 1 oder PoE 2, öffnet sich die Leiste **auf dem Bildschirm, auf dem PoE läuft**, automatisch **am unteren Rand angedockt**. Endet das Spiel, verschwindet sie wieder.
- Die **Höhe** wird im Menü eingestellt (Tray-Menü und Einstellungsfenster).
- Läuft auf **anderen Distributionen und Desktops**, nicht nur auf CachyOS mit KDE.

Übernommen aus dem ersten AppImage-Plan vom 30.11.:
- Kein KWin.
- Das Tool verändert das PoE-Fenster nicht selbst.
- Kein Trade-Tool-Knopf.
- Die PC-Version bleibt, wie sie ist.

## Was schon da ist und weiterverwendet wird

- **Hintergrundbetrieb:** Die Leiste läuft heute schon ohne Fenster weiter. Sie erkennt PoE über `/proc`, zeigt sich beim Spielstart und verschwindet nach dem Spielende (`poll_game`). Genau dieses Verhalten braucht das AppImage; dazu kommt nur das Tray-Symbol.
- **Austauschbare Platzierung:** Die Platzierung steckt in `layout/` (`make_layout`, heute nur `kwin.py`). Neue Varianten kommen daneben.
- **Einstellungsfenster:** Höhe und Bildschirm sind schon live einstellbar.
- **Spiel-Log:** Die Suche nach `Client.txt` über `/proc/PID/cwd` funktioniert unabhängig vom Installationsort. Damit klappt sie auch mit Steam als Flatpak oder Snap, mit Lutris und mit Heroic.

## Aufbau

### 1. Andocken mit Layer-Shell (Wayland)

Die Bibliothek gtk4-layer-shell meldet die Leiste beim Compositor als Panel an, wie eine Taskleiste:
- **Verankerung:** unten, links und rechts; Höhe aus der Einstellung.
- **Reservierter Streifen:** Der Compositor hält den Streifen frei („exclusive zone“). Maximierte Fenster enden darüber, auch PoE im Anzeigemodus *Fenster*. Das Tool selbst fasst das Spielfenster dabei nicht an.
- **Desktops:** KDE Plasma, Hyprland, Sway, niri, COSMIC, labwc und Wayfire. GNOME bietet Layer-Shell nicht an.
- **Python-Eigenheit:** Die Bibliothek muss vor `libwayland-client` geladen sein. Das erledigt der Startcode des AppImage, per `LD_PRELOAD` oder per `ctypes` vor `import gi`.
- **Ebene:** Standard ist „top“, also unter einem Vollbild-Fenster. Die Ebene „overlay“ läge über einem Vollbild-Spiel, würde dann aber den unteren Spielrand verdecken: Lebens- und Manakugeln und die Skillleiste (offene Entscheidung 1).

### 2. Ersatzweg X11 (GNOME und X11-Sitzungen)

- **X11-Sitzungen** (Plasma X11, Cinnamon, Xfce, MATE): Die Leiste wird ein Fenster vom Typ *Dock* mit `_NET_WM_STRUT_PARTIAL`. Die Position setzt sie über Xlib. Diese Fenstermanager halten den Streifen dann frei.
- **GNOME unter Wayland:** Die Leiste läuft über XWayland (`GDK_BACKEND=x11`) mit demselben Verfahren. Ob Mutter Struts von XWayland-Fenstern beachtet, ist ungeprüft und kommt in Phase 0. Wenn nicht, wird die Leiste auf GNOME ein normales Fenster: eingeschränkte Unterstützung.

### 3. Den Bildschirm von PoE finden

- **Abfrage über XWayland:** PoE läuft über Proton als X11-Fenster in XWayland. Der Wayland-Treiber von Proton ist weiterhin nur auf Wunsch aktiv. Die Leiste sucht das Fenster mit `_NET_WM_PID` = PID von PoE, liest seine Position und ordnet sie einem RandR-Ausgang zu.
- **Zuordnung zum Monitor:** Seit Xwayland 23.1 tragen die Ausgänge die Wayland-Namen, etwa `DP-3`. Der Name passt also direkt zum `GdkMonitor` und zu gtk4-layer-shell `set_monitor`.
- **Monitorwechsel:** Zieht man das Spiel auf einen anderen Monitor, dockt die Leiste dort neu an. Geprüft wird nur, solange das Spiel läuft, alle paar Sekunden.
- **Fallback:** der im Menü gewählte Bildschirm, sonst der Hauptbildschirm. Das gilt, wenn kein X11 erreichbar ist oder das Spiel mit dem Wayland-Treiber von Proton läuft.

### 4. Tray-Symbol (StatusNotifierItem)

- **Eigene Umsetzung:** GTK 4 hat kein Tray. libappindicator ist GTK 3 und lässt sich nicht mit GTK 4 mischen. Deshalb kommt eine eigene Umsetzung von StatusNotifierItem und DBusMenu über Gio, ohne Zusatzbibliothek. Vorlagen sind SafeEyes und eduVPN, beide Gio-basiert. Die fertige Bibliothek *trayer* bräuchte dbus-python.
- **Sichtbar** auf KDE, Xfce, Cinnamon und Hyprland mit Waybar, außerdem auf Ubuntu, wo die AppIndicator-Erweiterung vorinstalliert ist. Fedora und reines GNOME brauchen die Erweiterung „AppIndicator support“.
- **Ohne Tray-Host:** Beim Start öffnet das Einstellungsfenster mit einem Hinweis, wie man die Leiste beendet.
- **Menü:**
  - Status („PoE 1 läuft“ / „wartet auf PoE“)
  - Leiste zeigen/verstecken
  - Höhe ▸ Automatisch · 120 · 140 · 160 · 180 · 200 · 240 · Eigene …
  - Bildschirm ▸ Wie PoE · Hauptbildschirm · einzelne Anschlüsse
  - Schriftgröße ▸ Klein · Mittel · Groß
  - Mit der Anmeldung starten ✓
  - Einstellungen …
  - Nach Updates suchen
  - Über
  - Beenden

### 5. Paket

- **Saubere Bauumgebung:** Gebaut wird in einer sauberen Arch-Umgebung ohne Root, über bubblewrap. Die CachyOS-Pakete scheiden aus, weil sie für neuere CPUs übersetzt sind.
- **Werkzeug: quick-sharun** aus dem Projekt *Anylinux AppImages*.
  - Es packt alle Bibliotheken samt eigenem Lader für glibc ein. Damit läuft das AppImage auch auf alten oder ungewöhnlichen Distributionen.
  - Python bündelt es über `DEPLOY_PYTHON=1`.
  - **Risiko:** Für PyGObject mit GTK 4 habe ich keine Erfahrungsberichte gefunden. Deshalb kommt zuerst ein Prototyp (Phase 0).
  - **Plan B:** linuxdeploy mit linuxdeploy-plugin-gtk und Python aus conda-forge.
- **Laufzeit:** die statische type2-runtime oder uruntime; libfuse2 ist dann auf dem Zielsystem nicht nötig. Ohne FUSE bleibt `--appimage-extract-and-run`.
- **Mit im Paket:**
  - die Schriften Noto Serif und Noto Serif Display (OFL), heute kommen sie vom System
  - Lizenztexte
  - Icon, `.desktop`-Datei und AppStream-Metadaten
- **Saubere Umgebung für gestartete Programme:** Gestartete Programme, etwa der Browser, bekommen eine bereinigte Umgebung ohne die Bibliothekspfade des AppImage.
- **Nicht Flatpak:** Die Sandbox verbirgt fremde Prozesse. Die Spielerkennung wäre unmöglich.
- **Erwartete Größe:** 60–100 MB.

### 6. Was im AppImage wegfällt

- **Overlay-Browser:** Der Firefox über PoE braucht die KWin-Platzierung. Links öffnen deshalb im Standardbrowser (offene Entscheidung 3).
- **Trade-Tool:** Der Trade-Tool-Knopf und der `xdg-open`-Umweg dafür fallen weg.
- **Spielfenster:** Das KWin-Skript, das das Spiel rahmenlos macht und einpasst, entfällt.
  - Stattdessen stellt man PoE auf *Fenster* und maximiert es.
  - Auf Plasma schaltet man zusätzlich „Rahmenlose maximierte Fenster“ ein.
  - Die Ersteinrichtung zeigt das an.

## Schritte

**Phase 0 – Prototyp, Risiko klären (1–2 Tage)**
- **Mini-AppImage:** PyGObject + GTK 4 + gtk4-layer-shell, gebaut mit quick-sharun. Es zeigt einen angedockten Streifen und ein Tray-Symbol.
- **Testsysteme:** Arch, Ubuntu 22.04 und 24.04, Fedora, Debian 12, openSUSE Tumbleweed (VMs oder distrobox).
- **Ebenso prüfen:** Struts unter GNOME/XWayland und die Monitor-Zuordnung über XWayland.
- **Abbruchkriterium:** Startet es auf zwei der Systeme nicht, wechseln wir zu Plan B.

**Phase 1 – Code (eine Codebasis, Schalter „Edition“: PC oder AppImage)**
1. `layout/layershell.py` und `layout/x11.py`; die Auswahl geschieht automatisch. KWin bleibt nur in der PC-Version.
2. Monitor des Spiels über XWayland und RandR finden.
3. `tray.py` mit StatusNotifierItem und DBusMenu.
4. Höhe, Bildschirm, Schriftgröße und Autostart im Menü, sofort wirksam.
5. Overlay-Browser und Trade-Tool in der AppImage-Edition abschalten.
6. Schriften und Daten über `$APPDIR` laden.

**Phase 2 – Paket**
- **Build-Skript:** `packaging/build-appimage.sh`, ein kommentiertes Skript.
- **Nachvollziehbarkeit:** Neben dem AppImage liegen die Liste der eingepackten Pakete mit Versionen und eine SHA256-Prüfsumme.
- **Updates:** Update-Information für zsync, Format `gh-releases-zsync|…`.
- **Paketdaten:** `.desktop`, AppStream und Icon.

**Phase 3 – Rund machen:** die Zusatzfunktionen unten.

**Phase 4 – Testmatrix:** siehe unten.

**Phase 5 – Veröffentlichung:** Wo und unter welchem Namen, entscheidest du. Nichts wird ohne dein OK hochgeladen.

## Zusatzfunktionen für ein rundes Produkt

**Wichtig**
- **Ersteinrichtung beim ersten Start:**
  - welches Spiel gefunden wurde, Pfad zu `Client.txt`, Liga
  - Höhe und Bildschirm
  - Autostart
  - Hinweis zum Anzeigemodus von PoE
- **Autostart-Schalter:** schreibt `~/.config/autostart/poe-bar.desktop` mit dem Pfad aus `$APPIMAGE`. Verschiebt man die Datei, wird der Pfad beim nächsten Start nachgeführt.
- **Startmenü:** „Ins Startmenü aufnehmen“ legt den Eintrag mit Icon an. „Entfernen“ räumt Autostart, Menüeintrag, Einstellungen und Cache wieder weg.
- **Sprachen:** Englische Oberfläche neben der deutschen, mit gettext; die Sprache folgt dem System.
- **Updates:** Einmal am Tag fragt die Leiste die Releases ab (abschaltbar). Aktualisiert wird per zsync, das lädt nur die geänderten Teile.
- **Diagnose:**
  - Logdatei `~/.cache/poe-bar/poe-bar.log`
  - Knopf „Diagnose kopieren“ mit Version, Distribution, Desktop, Wayland/X11, Layer-Shell ja/nein, Tray ja/nein und gefundenen Logs
- **Spielerkennung:** auch für Lutris, Heroic, Bottles und Steam als Flatpak oder Snap.
- **Warnung zum Seitenverhältnis:** Wird die Spielfläche durch die Leiste breiter als 12:5, zeigt PoE schwarze Ränder. Die Einstellungen zeigen die entstehende Spielfläche und warnen.

**Sinnvoll**
- **Globale Tastenkürzel** über das Desktop-Portal (GlobalShortcuts; KDE, GNOME ab 48, Hyprland): Leiste zeigen oder verstecken, zwischen Markt und Guide wechseln.
- **Schriftgröße** Klein/Mittel/Groß im Menü statt fester Werte.
- **Benachrichtigung**, wenn ein Update bereitliegt.
- **Steam Deck im Desktop-Modus** (KDE).

**Optional**
- **Guide-Daten im Menü aktualisieren:** Exile UI auf einem festen Commit, mit Prüfsummen.
- **Getrennte Einstellungen** für PoE 1 und PoE 2, etwa Höhe und Bildschirm.

## Lizenzen und Regeln

- **Lizenzen:**
  - PoE Bar: MIT
  - Exile-UI-Daten: MIT
  - Statuen: CC BY 2.0, Namensnennung im Über-Dialog
  - Noto: OFL
  - GTK und PyGObject: LGPL, Lizenztexte liegen bei
- **Währungssymbole:** Sie kommen weiter zur Laufzeit vom GGG-CDN und nicht ins Paket.
- **GGG-Regeln:** Die Leiste liest nur das Log und sendet nichts ans Spiel, wie Exile UI und Awakened PoE Trade.
- **Markenhinweis:** Fan-Projekt; Path of Exile ist eine Marke von Grinding Gear Games.

## Testmatrix

| System | Desktop | Erwartung |
|---|---|---|
| Arch / CachyOS | KDE Plasma 6, Wayland | alles |
| Fedora | KDE / GNOME | KDE alles; GNOME Tray nur mit Erweiterung |
| Ubuntu 24.04 | GNOME | X11-Ersatzweg, Tray vorhanden |
| Ubuntu 22.04 | GNOME | startet trotz älterer glibc? |
| Debian 12 / 13 | GNOME / KDE | wie oben |
| openSUSE Tumbleweed | KDE | alles |
| Linux Mint | Cinnamon (X11) | X11-Weg |
| beliebig | Hyprland, Sway | Layer-Shell, Tray über Waybar |
| Steam Deck | Desktop-Modus | alles; im Spielmodus (gamescope) nicht möglich |

Dazu je einmal NVIDIA und AMD.

## Offene Entscheidungen

1. **Vollbild-PoE:**
   - Streifen frei halten; PoE läuft dann im Fenstermodus, maximiert (Empfehlung).
   - Über das Spiel legen; das verdeckt Kugeln und Skillleiste.
2. **GNOME:** Ist eine eingeschränkte Unterstützung in Ordnung?
3. **Links:** Öffnen sie im Standardbrowser statt im Overlay-Firefox?
4. **Veröffentlichung:** wo, öffentlich oder nicht, und unter welchem Namen.
5. **Downloads für den Bau:**
   - Arch-Grundsystem: rund 150 MB
   - Pakete: rund 300 MB
   - quick-sharun und Laufzeit: wenige MB

   Sie landen in `build/`, nicht im Git, und kommen erst nach deinem OK.

## Quellen

- [Anylinux AppImages – How to make these](https://pkgforge-dev.github.io/Anylinux-AppImages/HOW-TO-MAKE-THESE.html)
- [quick-sharun.sh](https://github.com/pkgforge-dev/Anylinux-AppImages/blob/main/useful-tools/quick-sharun.sh)
- [gtk4-layer-shell](https://github.com/wmww/gtk4-layer-shell)
- [gtk4-layer-shell: linking.md](https://sources.debian.org/src/gtk4-layer-shell/1.3.0-1/linking.md)
- [KDE Discuss: Dock-App unter Wayland](https://discuss.kde.org/t/how-do-i-write-a-dock-app-which-works-on-wayland/44641)
- [AppImage type2-runtime](https://github.com/AppImage/type2-runtime)
- [AppImage-Doku: FUSE](https://docs.appimage.org/user-guide/troubleshooting/fuse.html)
- [AppImage-Doku: Updates](https://docs.appimage.org/packaging-guide/optional/updates.html)
- [AppImageSpec](https://github.com/AppImage/AppImageSpec/blob/master/draft.md)
- [SafeEyes: Tray über StatusNotifierItem](https://www.github.com/slgobinath/SafeEyes/pull/558)
- [eduVPN: Tray über StatusNotifierItem](https://codeberg.org/eduVPN/linux-app/pulls/712)
- [trayer (PyPI)](https://pypi.org/project/trayer/)
- [GNOME Discourse: Tray in GTK 4](https://discourse.gnome.org/t/system-tray-icons-in-gtk4/22615)
- [AppIndicator-Erweiterung](https://extensions.gnome.org/extension/615/appindicator-support/)
- [Fedora: Tray-Unterstützung](https://pagure.io/fedora-workstation/issue/246)
- [GNOME Status-Icons-Erweiterung (OMG! Ubuntu)](https://www.omgubuntu.co.uk/2024/08/gnome-official-status-icons-extension)
- [Xwayland: Ausgangsnamen für RandR](https://gitlab.freedesktop.org/xorg/xserver/-/merge_requests/1056)
- [KWin: Ausgänge per Name zuordnen](https://invent.kde.org/plasma/kwin/-/merge_requests/7670)
- [CachyOS: Proton-Wayland weiter experimentell](https://discuss.cachyos.org/t/how-to-activate-proton-enable-wayland-1-permanently/20250)
- [PoE 3.19.0b: Seitenverhältnis 12:5](https://pathofexile.com/forum/view-thread/3296830/filter-account-type/staff)
