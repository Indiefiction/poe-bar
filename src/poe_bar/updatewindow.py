"""The window of the self-update (Windows build and AppImage): what is new, download, install, restart.

Opened from the tray menu (Updates → Check for updates…) and the settings (Version). The work is done by
selfupdate.py in a thread; this window only shows it.
"""
import threading
import time

from gi.repository import GLib, Gtk

from . import selfupdate
from .i18n import T

NOTES = 900         # characters of the release notes shown


def mb(n):
    return f"{n / 1e6:.0f} MB"


class UpdateWindow(Gtk.Window):
    def __init__(self, app, found=None):
        super().__init__(application=app.app, title=T("PoE Bar update"))
        self.bar, self.found, self.busy = app, found, False
        self.add_css_class("poebar")
        self.add_css_class("update-window")
        self.set_default_size(560, -1)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("top", "bottom", "start", "end"):
            getattr(root, f"set_margin_{side}")(16)
        self.head = Gtk.Label(xalign=0, wrap=True)
        self.head.add_css_class("title-3")
        self.body = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.body.set_max_width_chars(70)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=60, max_content_height=320,
                                    propagate_natural_height=True)
        scroll.set_child(self.body)
        self.progress = Gtk.ProgressBar(show_text=True, visible=False)
        tests = Gtk.CheckButton(label=T("Offer test builds too"),
                                active=bool(app.config.get("update_tests", True)))
        tests.connect("toggled", self.on_tests)
        buttons = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        self.page = Gtk.Button(label=T("Release page"), visible=False)
        self.page.connect("clicked", lambda *_: self.found and app.open_external(self.found["page"]))
        self.later = Gtk.Button(label=T("Close"))
        self.later.connect("clicked", lambda *_: self.close())
        self.go = Gtk.Button(label=T("Update and restart"), visible=False)
        self.go.add_css_class("suggested-action")
        self.go.connect("clicked", lambda *_: self.start())
        for b in (self.page, self.later, self.go):
            buttons.append(b)
        for w in (self.head, scroll, self.progress, tests, buttons):
            root.append(w)
        self.set_child(root)
        if found:
            self.show_found(found, True)
        else:
            self.check()

    # --- looking ---------------------------------------------------------------------------------
    def on_tests(self, btn):
        self.bar.config["update_tests"] = btn.get_active()
        self.bar.save_config()
        if not self.busy:
            self.check()

    def check(self):
        self.head.set_text(T("Looking for a newer build…"))
        self.body.set_text(T("This build: {version}", version=selfupdate.current()))
        self.go.set_visible(False)
        tests = bool(self.bar.config.get("update_tests", True))

        def work():
            try:
                found, newer = selfupdate.check(tests)
                err = None
            except Exception as e:      # no network, GitHub's limit, an odd answer
                found, newer, err = None, False, e
            GLib.idle_add(self.checked, found, newer, err)

        threading.Thread(target=work, daemon=True).start()

    def checked(self, found, newer, err):
        self.bar.config["update_last"] = int(time.time())
        self.bar.save_config()
        if err is not None:
            self.head.set_text(T("Could not look for updates"))
            self.body.set_text(f"{err}")
            return False
        self.bar.update_found = found if newer else None
        self.bar.update_tray()
        if not found:
            self.head.set_text(T("No build for this edition on GitHub yet"))
            return False
        self.show_found(found, newer)
        return False

    def show_found(self, found, newer):
        self.found = found
        self.page.set_visible(True)
        cur = selfupdate.current()
        if not newer:
            self.head.set_text(T("PoE Bar is up to date ({version})", version=cur))
            self.body.set_text(T("Newest on GitHub: {version}", version=found["version"]))
            self.go.set_visible(False)
            return
        kind = T("test build") if found["test"] else T("release")
        self.head.set_text(T("New: PoE Bar {version} ({kind})", version=found["version"], kind=kind))
        notes = found["notes"]
        if len(notes) > NOTES:
            notes = notes[:NOTES].rsplit("\n", 1)[0] + "\n…"
        self.body.set_text(T("This build: {version}", version=cur) + (f" · {mb(found['size'])}" if found["size"] else "")
                           + "\n\n" + notes)
        self.go.set_visible(True)

    # --- updating --------------------------------------------------------------------------------
    def start(self):
        if self.busy or not self.found:
            return
        self.busy = True
        self.go.set_sensitive(False)
        self.progress.set_visible(True)
        self.progress.set_fraction(0)
        self.head.set_text(T("Downloading {version}…", version=self.found["version"]))
        found = self.found

        def progress(done, total):
            GLib.idle_add(self.show_progress, done, total)

        def work():
            try:
                path = selfupdate.download(found, selfupdate.where(), progress)
                GLib.idle_add(self.downloaded, path, None)
            except Exception as e:
                GLib.idle_add(self.downloaded, None, e)

        threading.Thread(target=work, daemon=True).start()

    def show_progress(self, done, total):
        self.progress.set_fraction(done / total if total else 0)
        self.progress.set_text(f"{mb(done)} / {mb(total)}" if total else mb(done))
        return False

    def downloaded(self, path, err):
        if err is None:
            try:
                self.head.set_text(T("Installing…"))
                selfupdate.install(path)
            except Exception as e:
                err = e
        if err is not None:
            self.busy = False
            self.go.set_sensitive(True)
            self.progress.set_visible(False)
            self.head.set_text(T("The update did not work; nothing was changed"))
            self.body.set_text(f"{err}")
            return False
        self.head.set_text(T("PoE Bar restarts with the new build…"))
        GLib.timeout_add(600, lambda: (self.bar.quit(), False)[1])
        return False
