#!/bin/sh
# Build the phase-0 prototype AppImage. Runs inside the clean Arch build root:
#   packaging/buildroot.sh sh packaging/build-prototype.sh
# Result: build/appimage-proto/out/*.AppImage
set -e
cd /src
PY=$(python3 -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')

# 1. install into /usr like a distribution package (quick-sharun deploys from there)
install -Dm755 packaging/prototype/poe-bar-proto /usr/bin/poe-bar-proto
rm -rf "$PY/poe_bar"
cp -r src/poe_bar "$PY/poe_bar"
find "$PY/poe_bar" -name __pycache__ -prune -exec rm -rf {} +
install -Dm644 packaging/prototype/poe-bar-proto.desktop /usr/share/applications/poe-bar-proto.desktop
mkdir -p /usr/share/icons/hicolor/256x256/apps
python3 packaging/prototype/make-icon.py /usr/share/icons/hicolor/256x256/apps/poe-bar-proto.png 256

# 2. deploy with quick-sharun: Python, GTK 4, gtk4-layer-shell, own glibc loader
W=/src/build/appimage-proto
rm -rf "$W"
mkdir -p "$W/out" /src/build/tools/cache
cd "$W"
export TMPDIR=/src/build/tools/cache          # keeps sharun/appimagetool between builds
export TAR_OPTIONS=--no-same-owner             # the build root has no other users to own files
export APPDIR="$W/AppDir" OUTPATH="$W/out"
export DESKTOP=/usr/share/applications/poe-bar-proto.desktop
export ICON=/usr/share/icons/hicolor/256x256/apps/poe-bar-proto.png
export DEPLOY_PYTHON=1 DEPLOY_GTK=1
export ALWAYS_SOFTWARE=1                       # GTK draws with cairo: no GPU drivers inside
export UPINFO="zsync|none"                     # no update channel for the prototype
sh /src/build/tools/quick-sharun.sh \
	/usr/bin/poe-bar-proto \
	/usr/lib/libgtk4-layer-shell.so* \
	"$PY"/../lib-dynload/_ssl.* "$PY"/../lib-dynload/_hashlib.*
sh /src/build/tools/quick-sharun.sh --make-appimage

# 3. record what went in
pacman -Q > "$W/out/packages.txt"
cd "$W/out" && sha256sum ./*.AppImage > SHA256SUMS
ls -la "$W/out"
