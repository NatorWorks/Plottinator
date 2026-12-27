#!/bin/bash
# Windows-Installer unter Linux bauen. $1: Ordner mit py (Python für Windows), whl (Pakete), gs (Ghostscript), potrace.exe, laufzeit (msvcp140*.dll)
set -eu
S=$(readlink -f "$1"); cd "$(dirname "$0")/.."; PROJ=$PWD; V=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' plottinator/__init__.py)
B=$(mktemp -d /tmp/pl-win.XXXXXX); O=$B/app; W=$B/exe; mkdir "$W"
python3 paket/windows_ordner.py "$S" "$O"
# Startprogramm mit Symbol
cp paket/plottinator.c paket/plottinator.manifest "$W/"; sed "s/@V@/$V/g; s/@K@/$(printf "%s.0.0" "$V" | cut -d. -f1-3 | tr . ,)/g" paket/plottinator.rc.in > "$W/plottinator.rc"
for s in 16 24 32 48 64 128 256; do rsvg-convert -w $s -h $s plottinator/plottinator.svg -o "$W/$s.png"; done
(cd "$W"; icotool -c -o plottinator.ico 16.png 24.png 32.png 48.png 64.png 128.png -r 256.png; x86_64-w64-mingw32-windres -c 65001 plottinator.rc -O coff r.o; x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows plottinator.c r.o -o Plottinator.exe)
cp "$W/Plottinator.exe" "$W/plottinator.ico" "$O/"
python3.12 -m compileall -q -j2 --invalidation-mode unchecked-hash -s "$O" "$O/Lib" || true
# Liste für die Deinstallation: nur eigene Dateien löschen, nie einen ganzen Ordner
python3 - "$O" > "$B/liste.nsh" <<'P'
import os, sys
r = sys.argv[1]
for d, _, f in os.walk(r, topdown=False):
    p = os.path.relpath(d, r).replace("/", "\\").replace("$", "$$")
    p = "" if p == "." else "\\" + p
    for x in f:
        print('Delete "$INSTDIR%s\\%s"' % (p, x.replace("$", "$$")))
    if p:
        print('RMDir "$INSTDIR%s"' % p)
P
mkdir -p dist; V4=$(printf "%s.0.0.0" "$V" | cut -d. -f1-4); makensis -V2 -INPUTCHARSET UTF8 -DV=$V -DV4=$V4 "-DSTAGE=$O" "-DLISTE=$B/liste.nsh" -DGROESSE=$(du -sk "$O" | cut -f1) "-DAUS=$PROJ/dist/Plottinator-${V}-Windows-Setup.exe" paket/plottinator.nsi
du -sh "$O"; ls -la dist/*Setup.exe
