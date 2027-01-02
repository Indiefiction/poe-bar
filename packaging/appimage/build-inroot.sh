#!/bin/sh
# Second half of packaging/build-appimage.sh; runs inside the clean Arch build root.
set -e
cd /src
PY=$(python3 -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/poe_bar/app.py)-dev

# 1. install into /usr like a distribution package (quick-sharun deploys from there)
rm -rf "$PY/poe_bar"
cp -r src/poe_bar "$PY/poe_bar"
find "$PY/poe_bar" -name __pycache__ -prune -exec rm -rf {} +
# shims/xdg-open and kwin/poe-layout.js stay: on KDE Plasma the AppImage runs like the source edition
mkdir -p "$PY/poe_bar/fonts"
cp build/fonts/* "$PY/poe_bar/fonts/"                  # Noto Serif (+ Display), OFL 1.1
[ -f build/version-appimage.txt ] && cp build/version-appimage.txt "$PY/poe_bar/version.txt"   # selfupdate.py
install -Dm755 packaging/appimage/poe-bar /usr/bin/poe-bar
install -Dm644 packaging/appimage/poe-bar.desktop /usr/share/applications/poe-bar.desktop
mkdir -p /usr/share/icons/hicolor/256x256/apps
python3 packaging/appimage/make-icon.py /usr/share/icons/hicolor/256x256/apps/poe-bar.png 256
rm -f /usr/bin/poe-bar-proto /usr/share/applications/poe-bar-proto.desktop  # the phase-0 prototype

# 2. deploy with quick-sharun: Python, GTK 4, gtk4-layer-shell, own glibc loader
W=/src/build/appimage
rm -rf "$W"
mkdir -p "$W/out" /src/build/tools/cache
cd "$W"
export TMPDIR=/src/build/tools/cache          # keeps sharun/appimagetool between builds
export TAR_OPTIONS=--no-same-owner             # the build root has no other users to own files
export APPDIR="$W/AppDir" OUTPATH="$W/out" VERSION
export DESKTOP=/usr/share/applications/poe-bar.desktop
export ICON=/usr/share/icons/hicolor/256x256/apps/poe-bar.png
export DEPLOY_PYTHON=1 DEPLOY_GTK=1
export ALWAYS_SOFTWARE=1                       # GTK draws with cairo: no GPU drivers inside
export UPINFO="${UPINFO:-zsync|none}"          # no update channel until there is a release page
sh /src/build/tools/quick-sharun.sh \
	/usr/bin/poe-bar /usr/bin/tesseract \
	/usr/lib/libgtk4-layer-shell.so* \
	"$PY"/../lib-dynload/_ssl.* "$PY"/../lib-dynload/_hashlib.* \
	$(find "$PY/numpy" "$PY/PIL" -name '*.so')

# tesseract's English data (PoE 2: remnants, tooltips, Ritual; ocr.py sets TESSDATA_PREFIX)
mkdir -p "$APPDIR/share/tessdata"
cp /usr/share/tessdata/eng.traineddata "$APPDIR/share/tessdata/"

# licenses: PoE Bar's own, the credits (statue photos, Exile UI, fonts), and the
# license files of the Arch packages the libraries come from, with their versions
mkdir -p "$APPDIR/share/doc/poe-bar" "$APPDIR/share/licenses"
cp /src/LICENSE /src/CREDITS.md "$APPDIR/share/doc/poe-bar/"
cp -r /usr/share/licenses/. "$APPDIR/share/licenses/"
pacman -Q > "$APPDIR/share/doc/poe-bar/packages.txt"

sh /src/build/tools/quick-sharun.sh --make-appimage

# 3. record what went in
pacman -Q > "$W/out/packages.txt"
