#!/bin/bash
# Komplettpakete ohne Nachladen. Erwartet die Bausteine in $1 (pybase, site, bin, xl, libxcb-cursor.so.0).
set -e
S=$(readlink -f "$1"); cd "$(dirname "$0")/.."; PROJ=$PWD
V=1.0.1; R=$(mktemp -d); chmod 755 $R; O=$R/opt/plottinator; mkdir -p dist $O/bin
cp -a "$(ls -d $S/pybase/cpython-3.12.*-linux-x86_64-gnu | head -1)" $O/python
PL=$O/python/lib/python3.12
rm -rf $O/python/{include,share} $O/python/lib/{pkgconfig,itcl*,tcl*,tk*,thread*,libtcl*,libtk*} $PL/{test,tkinter,idlelib,lib2to3,ensurepip,turtledemo,config-3.12*} $PL/lib-dynload/_tkinter*
find $O/python/bin -mindepth 1 ! -name python3.12 -delete
rm -rf $PL/site-packages; cp -a $S/site $PL/site-packages; SP=$PL/site-packages
rm -rf $SP/bin $SP/share $SP/fonttools*.data
find $SP -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -r {} +
find $O/python -name __pycache__ -prune -exec rm -r {} +
find $SP -name "*.pyi" -delete
rm -rf $SP/pymupdf/mupdf-devel $SP/numpy/f2py $SP/numpy/_core/include
cd $SP/PyQt6; rm -rf bindings Qt6/qml Qt6/qsci uic lupdate
for f in *.abi3.so; do case $f in QtCore.*|QtGui.*|QtWidgets.*|QtSvg.*|QtPrintSupport.*|QtTest.*|QtDBus.*) ;; *) rm $f;; esac; done
cd Qt6; find translations -type f ! -name "qtbase_de.qm" -delete
find plugins -mindepth 1 -maxdepth 1 ! -name iconengines ! -name imageformats ! -name platforms ! -name platforminputcontexts ! -name platformthemes ! -name printsupport ! -name "wayland-*" ! -name xcbglintegrations -exec rm -r {} +
rm -f plugins/platforms/lib{qeglfs,qlinuxfb,qminimalegl,qvkkhrdisplay,qvnc}.so plugins/platformthemes/libqgtk3.so plugins/imageformats/libqpdf.so plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so
# nur Qt-Bibliotheken behalten, die wirklich gebraucht werden
need() { objdump -p "$1" 2>/dev/null | awk '/NEEDED/{print $2}'; }
declare -A K; todo=(../*.abi3.so $(find plugins -name "*.so"))
while [ ${#todo[@]} -gt 0 ]; do n=(); for f in "${todo[@]}"; do for d in $(need "$f"); do if [ -z "${K[$d]}" ] && [ -e lib/$d ]; then K[$d]=1; n+=(lib/$d); fi; done; done; todo=("${n[@]}"); done
for f in lib/*; do [ -n "${K[$(basename $f)]}" ] || rm -rf "$f"; done
X=$S/xl/usr/lib/x86_64-linux-gnu
for l in libxcb-icccm.so.4 libxcb-image.so.0 libxcb-keysyms.so.1 libxcb-render-util.so.0 libxcb-util.so.1 libxcb-xkb.so.1 libxcb-shape.so.0 libxcb-xinerama.so.0 libxcb-randr.so.0 libxcb-shm.so.0 libxcb-sync.so.1 libxcb-xfixes.so.0 libxcb-render.so.0; do cp -L $X/$l lib/; done
cp $S/libxcb-cursor.so.0 lib/
# Beide Teile müssen dieselbe Version haben, sonst stürzt Qt unter X11 ab. Darum nie einen davon vom System nehmen.
cp $S/xkb/libxkbcommon.so.0 $S/xkb/libxkbcommon-x11.so.0 lib/
for l in lib/libxcb-*.so.* lib/libxkbcommon-x11.so.0; do $S/t/bin/patchelf --set-rpath '$ORIGIN' $l; done
cd "$PROJ"
cp $S/bin/gs $S/bin/potrace $O/bin/
cp -r plottinator $SP/; find $SP/plottinator -name __pycache__ -prune -exec rm -r {} +
mkdir $SP/plottinator/schriften; cp /usr/share/fonts/truetype/dejavu/DejaVu{Sans,Sans-Bold,Serif,Serif-Bold}.ttf $SP/plottinator/schriften/
D=$R/usr; L=$D/share/doc/plottinator
install -d $D/bin $D/share/{applications,icons/hicolor/scalable/apps,mime/packages,metainfo} $D/lib/udev/rules.d $L
install -m755 paket/plottinator-voll $D/bin/plottinator
install -m644 paket/plottinator.desktop $D/share/applications/
install -m644 paket/plottinator.xml $D/share/mime/packages/
install -m644 paket/plottinator.metainfo.xml $D/share/metainfo/
install -m644 paket/70-plottinator.rules $D/lib/udev/rules.d/
install -m644 plottinator/plottinator.svg $D/share/icons/hicolor/scalable/apps/
install -m644 LICENSE LIESMICH.md AENDERUNGEN.txt paket/QUELLEN.txt lizenzen/*.txt $L/
cp LICENSE $L/copyright; cp $S/b2/ghostscript-*/doc/COPYING $L/AGPL-3.txt; cp /usr/share/common-licenses/LGPL-3 /usr/share/common-licenses/LGPL-2.1 $L/
cp /usr/share/doc/fonts-dejavu-core/copyright $L/DejaVu.txt; cp $S/xl/usr/share/doc/libxcb-cursor0/copyright $L/xcb.txt; cp $S/xl/usr/share/doc/libxkbcommon0/copyright $L/xkbcommon.txt
chmod -R u=rwX,go=rX $R; chown -R 0:0 $R
sed -e "s/^Version:.*/Version: $V/" -e '/^%post$/r paket/schreibtisch.sh' -e '/^%postun$/r paket/schreibtisch.sh' paket/plottinator-voll.spec > /tmp/v.spec
rpmbuild -bb --quiet --target x86_64 --define "_rpmdir $PWD/dist" --define "_rpmfilename plottinator-${V}_Fedora_komplett.rpm" --define "quelle $R" --define "__os_install_post %{nil}" --define "_build_id_links none" --define "debug_package %{nil}" --define "_binary_payload w6.xzdio" /tmp/v.spec
mkdir $R/DEBIAN
cat > $R/DEBIAN/control <<X
Package: plottinator
Version: $V
Section: graphics
Priority: optional
Architecture: amd64
Replaces: cutout, plotterling
Conflicts: cutout, plotterling
Maintainer: Plottinator-Projekt <plottinator@localhost>
Installed-Size: $(du -sk $R | cut -f1)
Depends: libc6 (>= 2.28), libgl1, libegl1, libfontconfig1, libfreetype6, libglib2.0-0t64 | libglib2.0-0, libdbus-1-3, xkb-data, libx11-6, libx11-xcb1, libxcb1
Description: Entwürfe gestalten und mit dem Schneideplotter schneiden (Komplettpaket)
 Vektorzeichnen, Text, Nachzeichnen, Effekte, Drucken und Schneiden
 und direkte Ansteuerung gängiger Hobby-Schneideplotter.
 Python, Qt und alle Hilfsprogramme sind enthalten.
X
install -m755 paket/postinst paket/postrm $R/DEBIAN/
sed -i '1r paket/schreibtisch.sh' $R/DEBIAN/postinst $R/DEBIAN/postrm  # Symbol auf dem Schreibtisch
dpkg-deb --root-owner-group -Zxz -z6 -b $R dist/plottinator_${V}_Debian-Mint_komplett.deb
du -sh $O $O/*; rm -r "$R"
