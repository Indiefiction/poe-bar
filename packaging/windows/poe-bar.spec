# PyInstaller spec for the Windows build. Run from the repository root:
#   pyinstaller --noconfirm packaging/windows/poe-bar.spec
# Result: dist/PoE-Bar/PoE-Bar.exe with everything next to it.
import os

ROOT = os.path.abspath(".")
PKG = os.path.join(ROOT, "src", "poe_bar")

datas = []
for sub in ("assets", "data", "kwin"):
    datas.append((os.path.join(PKG, sub), os.path.join("poe_bar", sub)))
datas.append((os.path.join(ROOT, "packaging", "fonts"), os.path.join("poe_bar", "fonts")))
datas.append((os.path.join(ROOT, "build", "windows", "licenses"), "licenses"))

a = Analysis(
    [os.path.join(ROOT, "packaging", "windows", "poe-bar-windows.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=datas,
    hiddenimports=["poe_bar.win32", "poe_bar.tray_win", "poe_bar.customize", "poe_bar.settings", "poe_bar.editmode", "poe_bar.linkeditor",
                   "poe_bar.chatview", "poe_bar.twitch", "poe_bar.emotes", "cairo", "gi.repository.PangoCairo",
                   "gi.repository.Graphene", "gi.repository.GdkPixbuf"],
    hooksconfig={"gi": {"module-versions": {"Gtk": "4.0", "Gdk": "4.0"},
                        "icons": ["Adwaita"], "themes": ["Adwaita"], "languages": ["en_US"]}},
    excludes=["tkinter", "Xlib"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PoE-Bar", console=False,
          icon=os.path.join(ROOT, "build", "windows", "poe-bar.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="PoE-Bar")
