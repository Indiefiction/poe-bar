#!/bin/bash
# Build the Windows edition in an MSYS2 UCRT64 shell (GitHub Actions: .github/workflows/windows.yml).
#   bash packaging/windows/build.sh
# Needs: mingw-w64-ucrt-x86_64-{gtk4,python,python-gobject,python-cairo,pyinstaller,webp-pixbuf-loader,
#        python-numpy,python-pillow,tesseract-ocr,tesseract-data-eng}
# Result: dist/PoE-Bar-<version>-windows-x64.zip, its package list and .sha256
set -euo pipefail
cd "$(dirname "$0")/../.."
# the version the build calls itself (selfupdate.py compares it with the releases): POEBAR_VERSION=0.2.0-dev.16
ver=${POEBAR_VERSION:-$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/poe_bar/app.py)-dev}
W=build/windows
rm -rf "$W" dist/PoE-Bar
mkdir -p "$W/licenses/packages" dist
printf '%s\n' "$ver" > "$W/version.txt"

# icon, drawn by the bar's own code
PYTHONPATH=src python packaging/windows/make-ico.py "$W/poe-bar.ico"

# licenses: PoE Bar's own, the credits, the fonts, and the license files of the
# MSYS2 packages the bundled libraries come from, with their versions
cp LICENSE CREDITS.md "$W/licenses/"
cp packaging/fonts/OFL.txt "$W/licenses/OFL-NotoSerif.txt"
pacman -Q > "$W/licenses/packages.txt"
for pkg in $(pacman -Qq | grep '^mingw-w64-ucrt-x86_64-'); do
	name=${pkg#mingw-w64-ucrt-x86_64-}
	[ -d "/ucrt64/share/licenses/$name" ] && cp -r "/ucrt64/share/licenses/$name" "$W/licenses/packages/" || true
done

pyinstaller --noconfirm --distpath dist --workpath "$W/pyinstaller" packaging/windows/poe-bar.spec

zip="PoE-Bar-$ver-windows-x64.zip"
rm -f "dist/$zip"
(cd dist && powershell -NoProfile -Command "Compress-Archive -Path 'PoE-Bar' -DestinationPath '$zip'")
cp "$W/licenses/packages.txt" "dist/PoE-Bar-$ver-windows-packages.txt"
(cd dist && sha256sum "$zip" > "$zip.sha256")
du -sh dist/PoE-Bar
ls -la dist
