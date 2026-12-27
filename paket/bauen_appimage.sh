#!/bin/bash
# AppImage aus dem fertigen Komplettpaket (.deb). $1: AppImage-Laufzeit (type2-runtime, x86_64)
set -eu
RT=$(readlink -f "$1"); cd "$(dirname "$0")/.."; V=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' plottinator/__init__.py)
A=$(mktemp -d /tmp/pl-appdir.XXXXXX); chmod 755 "$A"; dpkg-deb -x "dist/plottinator_${V}_Debian-Mint_komplett.deb" "$A"
sed 's#^D=/opt/plottinator#H=$(dirname "$(readlink -f "$0")"); D="$H/opt/plottinator"; export APPDIR="$H"#' "$A/usr/bin/plottinator" > "$A/AppRun"
grep -q 'export APPDIR' "$A/AppRun"; chmod 755 "$A/AppRun"; rm "$A/usr/bin/plottinator"
cp "$A/usr/share/applications/plottinator.desktop" "$A/usr/share/icons/hicolor/scalable/apps/plottinator.svg" "$A/"; ln -s plottinator.svg "$A/.DirIcon"
F=$(mktemp /tmp/pl-sqfs.XXXXXX)
mksquashfs "$A" "$F" -root-owned -noappend -comp zstd -Xcompression-level 19 -b 256K -quiet -no-progress
O=dist/Plottinator-${V}-x86_64.AppImage; cat "$RT" "$F" > "$O"; chmod 755 "$O"; rm "$F"; ls -la "$O"
