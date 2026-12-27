# Listen der Softwareverwaltungen auffrischen, damit Plottinator dort sofort auftaucht bzw. verschwindet.
# Mint merkt sich die Pakete bis zu 7 Tage. Läuft erst, wenn die Paketverwaltung fertig ist.
auffrischen() {
  ( command -v mintinstall-update-pkgcache || command -v appstreamcli ) >/dev/null 2>&1 || return 0
  setsid sh -c 'n=0; while [ $n -lt 150 ] && pgrep -x "dpkg|rpm|dnf|dnf5|yum" >/dev/null 2>&1; do sleep 2; n=$((n+1)); done; sleep 1
    command -v appstreamcli >/dev/null 2>&1 && timeout 120 appstreamcli refresh-cache --force
    command -v mintinstall-update-pkgcache >/dev/null 2>&1 && timeout 300 mintinstall-update-pkgcache' </dev/null >/dev/null 2>&1 &
}
geraete() { if command -v udevadm >/dev/null 2>&1; then udevadm control --reload >/dev/null 2>&1 || true; udevadm trigger --subsystem-match=usb >/dev/null 2>&1 || true; fi; }
