"""The Windows build and the AppImage: look for a newer build on GitHub, fetch it and put it in place.

Only these two editions update themselves (a checkout updates with git).
  check()     asks GitHub's release list of Indiefiction/poe-bar for the newest build of this edition
  download()  fetches the file beside the program and compares it with the release's .sha256
  install()   Windows: unpacks the zip beside the program folder and starts update.ps1, which waits for the bar
              to end, swaps the two folders (the old one stays as PoE-Bar.old) and starts the new PoE-Bar.exe;
              if the new folder cannot take the old one's place, the old one is put back.
              AppImage: the new file takes the old one's name (the old one stays as <name>.old, so autostart
              and menu entries keep working) and starts; the bar then quits.
The builds are not signed: what is installed is what GitHub serves for this repository over HTTPS; the
.sha256 only proves that the download is whole. Settings (%APPDATA%\\poe-bar, ~/.config/poe-bar) are not touched.
Network: api.github.com (the release list, when you check) and github.com (the files, when you update).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

REPO = "Indiefiction/poe-bar"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
ASSETS = {"windows": re.compile(r"^PoE-Bar-(.+)-windows-x64\.zip$"),
          "appimage": re.compile(r"^PoE-Bar-(.+)-x86_64\.AppImage$")}
DAY = 24 * 3600
AGENT = "poe-bar-updater"


def version_key(v):
    """'0.2.0' > '0.2.0-dev.15' > '0.2.0-dev.9' > '0.2.0-dev'; unreadable ones count as oldest."""
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)\.?(\d*))?", v or "")
    if not m:
        return (-1,)
    nums = tuple(int(x) for x in m.groups()[:3])
    if m[4] is None:
        return nums + (1, 0)
    return nums + (0, int(m[5] or 0))


def current():
    """The running build's version: version.txt in the package (written by the build scripts), else __version__."""
    try:
        v = (Path(__file__).resolve().parent / "version.txt").read_text(encoding="utf-8").strip()
        if v:
            return v
    except OSError:
        pass
    from .app import __version__
    return __version__


def kind():
    """'windows', 'appimage' or None (this edition does not update itself)."""
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        return "windows"
    if os.environ.get("APPIMAGE") and os.path.isfile(os.environ["APPIMAGE"]):
        return "appimage"
    return None


def install_dir():
    """Windows: the folder with PoE-Bar.exe, or None."""
    if kind() != "windows":
        return None
    return Path(sys.executable).resolve().parent


def pick(releases, tests=True, edition="windows"):
    """The newest usable release in GitHub's list -> {version, zip, sha, page, size, notes} or None."""
    best = None
    for r in releases:
        if r.get("draft") or (r.get("prerelease") and not tests):
            continue
        files = {a.get("name", ""): a for a in r.get("assets") or []}
        for name, a in files.items():
            m = ASSETS[edition].match(name)
            if not m or name + ".sha256" not in files:
                continue
            item = {"version": m[1], "zip": a["browser_download_url"], "size": a.get("size", 0),
                    "sha": files[name + ".sha256"]["browser_download_url"], "name": name,
                    "page": r.get("html_url", f"https://github.com/{REPO}/releases"),
                    "notes": (r.get("body") or "").strip(), "test": bool(r.get("prerelease"))}
            if best is None or version_key(item["version"]) > version_key(best["version"]):
                best = item
    return best


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def check(tests=True):
    """-> (newest release or None, is it newer than the running build). Raises OSError/ValueError."""
    with _get(API) as r:
        releases = json.loads(r.read().decode("utf-8"))
    best = pick(releases, tests, kind() or "windows")
    return best, bool(best and version_key(best["version"]) > version_key(current()))


def sha_of(text, name):
    """The hash for name in a sha256sum line ('<hex>  <name>' or '<hex> *<name>')."""
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
        if len(parts) == 1 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
    raise ValueError(f"no checksum for {name}")


def download(item, folder, progress=None):
    """Fetch the zip into folder and check it. progress(done_bytes, total_bytes). -> path of the zip"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with _get(item["sha"]) as r:
        want = sha_of(r.read().decode("utf-8", "replace"), item["name"])
    path, part = folder / item["name"], folder / (item["name"] + ".part")
    h, done = hashlib.sha256(), 0
    with _get(item["zip"], timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or item.get("size") or 0)
        while chunk := r.read(1 << 16):
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if h.hexdigest() != want:
        part.unlink(missing_ok=True)
        raise ValueError("the download does not match its checksum")
    part.replace(path)
    return path


def unpack(zip_path, into):
    """Unpack the zip (one folder PoE-Bar inside) to into/PoE-Bar.new -> that folder. Refuses odd paths."""
    into = Path(into)
    new = into / "PoE-Bar.new"
    shutil.rmtree(new, ignore_errors=True)
    tmp = into / "PoE-Bar.unpack"
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            p = Path(n.replace("\\", "/"))
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(f"odd path in the zip: {n}")
        z.extractall(tmp)
    inner = tmp / "PoE-Bar"
    if not (inner / "PoE-Bar.exe").is_file():
        shutil.rmtree(tmp, ignore_errors=True)
        raise ValueError("the zip has no PoE-Bar\\PoE-Bar.exe")
    inner.rename(new)
    shutil.rmtree(tmp, ignore_errors=True)
    return new


def helper_path(install):
    """update.ps1 comes with the build, next to PoE-Bar.exe (or in _internal)."""
    for p in (install / "update.ps1", install / "_internal" / "update.ps1"):
        if p.is_file():
            return p
    raise FileNotFoundError("update.ps1 is missing from the program folder")


def where():
    """The folder the download goes to: beside the program."""
    if kind() == "appimage":
        return Path(os.environ["APPIMAGE"]).resolve().parent
    return install_dir().parent


def install(path, pid=None):
    """Put the download in place and start it (AppImage) or the helper (Windows); the caller then quits."""
    if kind() == "appimage":
        return install_appimage(path)
    return install_windows(path, pid)


def install_appimage(path, start=True):
    """The new AppImage takes the old one's name, the old one is kept as <name>.old."""
    old = Path(os.environ["APPIMAGE"]).resolve()
    path = Path(path)
    with open(path, "rb") as f:
        head = f.read(16)
    if head[:4] != b"\x7fELF":
        raise ValueError("the download is not an AppImage")
    path.chmod(0o755)
    backup = old.with_name(old.name + ".old")
    shutil.copy2(old, backup)              # a copy: the running file stays where it is until the rename
    os.replace(path, old)                  # the running AppImage keeps its open file; the name gets the new one
    if start:
        env = {k: v for k, v in os.environ.items() if k not in ("APPIMAGE", "APPDIR", "ARGV0", "OWD")}
        env["POEBAR_UPDATED"] = "1"
        # only once this bar has ended: the new one would otherwise hand itself over to this one (one instance)
        wait = 'for i in $(seq 100); do kill -0 "$1" 2>/dev/null || break; sleep 0.2; done; exec "$0"'
        subprocess.Popen(["sh", "-c", wait, str(old), str(os.getpid())], env=env, start_new_session=True,
                         stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def install_windows(zip_path, pid=None):
    """Unpack beside the program folder and start the helper."""
    inst = install_dir()
    if inst is None:
        raise RuntimeError("only the Windows build updates itself")
    if not os.access(inst.parent, os.W_OK):
        raise PermissionError(f"cannot write beside {inst}: move the PoE-Bar folder somewhere you may write to")
    new = unpack(zip_path, inst.parent)
    # the helper runs from a copy in the temp folder: the program folder is about to be moved
    tmp = Path(os.environ.get("TEMP") or inst.parent) / f"poe-bar-update-{int(time.time())}.ps1"
    shutil.copy2(helper_path(inst), tmp)
    log = Path(os.environ.get("LOCALAPPDATA") or inst.parent) / "poe-bar" / "update.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = 0x00000008 | 0x00000200 | 0x08000000   # DETACHED_PROCESS, NEW_PROCESS_GROUP, CREATE_NO_WINDOW
    subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                      "-WindowStyle", "Hidden", "-File", str(tmp), "-Wait", str(pid or os.getpid()),
                      "-Old", str(inst), "-New", str(new), "-Log", str(log), "-Zip", str(zip_path)],
                     creationflags=flags, close_fds=True)


def tidy():
    """After a successful update: remove what it left (a second start finds nothing to do)."""
    if kind() == "appimage":
        for z in Path(os.environ["APPIMAGE"]).resolve().parent.glob("PoE-Bar-*-x86_64.AppImage.part"):
            z.unlink(missing_ok=True)
        return
    inst = install_dir()
    if inst is None:
        return
    for p in (inst.parent / "PoE-Bar.new", inst.parent / "PoE-Bar.unpack"):
        shutil.rmtree(p, ignore_errors=True)
    for z in inst.parent.glob("PoE-Bar-*-windows-x64.zip*"):
        try:
            if time.time() - z.stat().st_mtime > 60:
                z.unlink()
        except OSError:
            pass
