#!/bin/sh
# Baut .deb und .rpm nach dist/
set -e
cd "$(dirname "$0")/.."
V=1.0.1; R=$(mktemp -d); mkdir -p dist
chmod 755 "$R"
D=$R/usr
install -d $D/bin $D/share/plottinator $D/share/applications $D/share/icons/hicolor/scalable/apps $D/share/mime/packages $D/share/metainfo $D/lib/udev/rules.d $D/share/doc/plottinator
cp -r plottinator $D/share/plottinator/; cp paket/start.py $D/share/plottinator/
find $D -name __pycache__ -prune -exec rm -r {} +
install -m755 paket/plottinator $D/bin/
install -m644 paket/plottinator.desktop $D/share/applications/
install -m644 paket/plottinator.xml $D/share/mime/packages/
install -m644 paket/plottinator.metainfo.xml $D/share/metainfo/
install -m644 paket/70-plottinator.rules $D/lib/udev/rules.d/
install -m644 plottinator/plottinator.svg $D/share/icons/hicolor/scalable/apps/
install -m644 LICENSE LIESMICH.md lizenzen/*.txt $D/share/doc/plottinator/
cp LICENSE $D/share/doc/plottinator/copyright
chmod -R u=rwX,go=rX $R
# RPM zuerst, dann DEBIAN-Ordner ergänzen
if command -v rpmbuild >/dev/null; then
sed -e '/^%post$/r paket/schreibtisch.sh' -e '/^%postun$/r paket/schreibtisch.sh' paket/plottinator.spec > /tmp/v.spec
  rpmbuild -bb --quiet --define "_rpmdir $PWD/dist" --define "_rpmfilename %%{NAME}-%%{VERSION}-%%{RELEASE}.%%{ARCH}.rpm" --define "quelle $R" --define "__os_install_post %{nil}" --define "_build_id_links none" /tmp/v.spec
fi
mkdir $R/DEBIAN
cat > $R/DEBIAN/control <<X
Package: plottinator
Version: $V
Section: graphics
Priority: optional
Architecture: all
Replaces: cutout, plotterling
Conflicts: cutout, plotterling
Maintainer: Plottinator-Projekt <plottinator@localhost>
Installed-Size: $(du -sk $R/usr | cut -f1)
Depends: python3 (>= 3.10), python3-pyqt6, python3-pyqt6.qtsvg, python3-shapely, python3-numpy, python3-pil, python3-usb, python3-fonttools, potrace, poppler-utils, libxcb-cursor0
Recommends: ghostscript, qttranslations6-l10n, python3-bleak, fonts-dejavu-core
Suggests: inkscape, bluez
Description: Entwürfe gestalten und mit dem Schneideplotter schneiden
 Vektorzeichnen, Text, Nachzeichnen, Effekte, Drucken und Schneiden
 und direkte Ansteuerung gängiger Hobby-Schneideplotter.
X
install -m755 paket/postinst paket/postrm $R/DEBIAN/
sed -i '1r paket/schreibtisch.sh' $R/DEBIAN/postinst $R/DEBIAN/postrm  # Symbol auf dem Schreibtisch
cat > $R/DEBIAN/prerm <<'X'
#!/bin/sh
set -e
find /usr/share/plottinator -name __pycache__ -prune -exec rm -r {} + 2>/dev/null || true
X
chmod 755 $R/DEBIAN/prerm
dpkg-deb --root-owner-group -Zxz -b $R dist/plottinator_${V}_all.deb
rm -r "$R"
