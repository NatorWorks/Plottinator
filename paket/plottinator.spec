Name: plottinator
Version: 1.0.1
Release: 1
Summary: Entwürfe gestalten und mit dem Schneideplotter schneiden
License: GPL-3.0-or-later AND MIT
BuildArch: noarch
AutoReqProv: no
Obsoletes: cutout < 0.3
Obsoletes: plotterling < 0.3
Requires: python3 >= 3.10, python3-pyqt6, python3-shapely, python3-numpy, python3-pillow, python3-pyusb, python3-fonttools, potrace, poppler-utils
Recommends: python3-bleak, ghostscript, qt6-qttranslations, dejavu-sans-fonts
Suggests: inkscape, bluez

%description
Vektorzeichnen, Text, Nachzeichnen, Effekte, Drucken und Schneiden
und direkte Ansteuerung gängiger Hobby-Schneideplotter.

%install
cp -a %{quelle}/usr %{buildroot}/

%post
# Listen der Softwareverwaltungen auffrischen, damit Plottinator dort sofort auftaucht bzw. verschwindet.
# Mint merkt sich die Pakete bis zu 7 Tage. Läuft erst, wenn die Paketverwaltung fertig ist.
auffrischen() {
  ( command -v mintinstall-update-pkgcache || command -v appstreamcli ) >/dev/null 2>&1 || return 0
  setsid sh -c 'n=0; while [ $n -lt 150 ] && pgrep -x "dpkg|rpm|dnf|dnf5|yum" >/dev/null 2>&1; do sleep 2; n=$((n+1)); done; sleep 1
    command -v appstreamcli >/dev/null 2>&1 && timeout 120 appstreamcli refresh-cache --force
    command -v mintinstall-update-pkgcache >/dev/null 2>&1 && timeout 300 mintinstall-update-pkgcache' </dev/null >/dev/null 2>&1 &
}
geraete() { if command -v udevadm >/dev/null 2>&1; then udevadm control --reload >/dev/null 2>&1 || true; udevadm trigger --subsystem-match=usb >/dev/null 2>&1 || true; fi; }
geraete; auffrischen
:

%postun
# Listen der Softwareverwaltungen auffrischen, damit Plottinator dort sofort auftaucht bzw. verschwindet.
# Mint merkt sich die Pakete bis zu 7 Tage. Läuft erst, wenn die Paketverwaltung fertig ist.
auffrischen() {
  ( command -v mintinstall-update-pkgcache || command -v appstreamcli ) >/dev/null 2>&1 || return 0
  setsid sh -c 'n=0; while [ $n -lt 150 ] && pgrep -x "dpkg|rpm|dnf|dnf5|yum" >/dev/null 2>&1; do sleep 2; n=$((n+1)); done; sleep 1
    command -v appstreamcli >/dev/null 2>&1 && timeout 120 appstreamcli refresh-cache --force
    command -v mintinstall-update-pkgcache >/dev/null 2>&1 && timeout 300 mintinstall-update-pkgcache' </dev/null >/dev/null 2>&1 &
}
geraete() { if command -v udevadm >/dev/null 2>&1; then udevadm control --reload >/dev/null 2>&1 || true; udevadm trigger --subsystem-match=usb >/dev/null 2>&1 || true; fi; }
if [ "$1" = 0 ]; then rm -rf /opt/plottinator /usr/share/plottinator; geraete; auffrischen; fi
:

%preun
find /usr/share/plottinator -name __pycache__ -prune -exec rm -r {} + 2>/dev/null || :

%files
%attr(755,root,root) /usr/bin/plottinator
%defattr(644,root,root,755)
/usr/share/plottinator
/usr/share/applications/plottinator.desktop
/usr/share/icons/hicolor/scalable/apps/plottinator.svg
/usr/share/mime/packages/plottinator.xml
/usr/share/metainfo/plottinator.metainfo.xml
/usr/lib/udev/rules.d/70-plottinator.rules
/usr/share/doc/plottinator
