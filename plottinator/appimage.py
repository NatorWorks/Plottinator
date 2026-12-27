"""Nur im AppImage: Startmenü-Eintrag, USB-Zugriffsregel und beides wieder entfernen."""
import os
import shutil
import subprocess

from PyQt6.QtCore import QStandardPaths

FILE, DIR = os.environ.get("APPIMAGE", ""), os.environ.get("APPDIR", "")
ACTIVE = bool(FILE and DIR and os.path.isfile(FILE) and os.path.abspath(__file__).startswith(os.path.abspath(DIR) + os.sep))
RULE = "/etc/udev/rules.d/70-plottinator.rules"


def _data(*p):
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation), *p)


def entries():
    return [_data("applications", "plottinator.desktop"), _data("icons", "hicolor", "scalable", "apps", "plottinator.svg"), _data("mime", "packages", "plottinator.xml")]


def _refresh():
    for c in (["update-desktop-database", _data("applications")], ["update-mime-database", _data("mime")]):
        if shutil.which(c[0]):
            subprocess.run(c, capture_output=True, timeout=60)


def rule_missing():
    return not any(os.path.exists(os.path.join(d, "70-plottinator.rules")) for d in ("/etc/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d"))


def add_menu():
    src = [os.path.join(DIR, "usr", "share", p) for p in ("applications/plottinator.desktop", "icons/hicolor/scalable/apps/plottinator.svg", "mime/packages/plottinator.xml")]
    for a, b in zip(src, entries()):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        t = open(a, encoding="utf-8").read()
        if b.endswith(".desktop"):
            q = '"' + "".join("\\\\" + c if c in '"`$\\' else "%%" if c == "%" else c for c in FILE) + '"'
            t = t.replace("Exec=plottinator", "Exec=" + q)
        with open(b, "w", encoding="utf-8") as f:
            f.write(t)
    _refresh()


def root(script):
    """Kurzes Skript nach Passwortabfrage ausführen; True wenn es geklappt hat."""
    if not shutil.which("pkexec"):
        return False
    return subprocess.run(["pkexec", "/bin/sh", "-c", script], capture_output=True).returncode == 0


def add_rule():
    t = open(os.path.join(DIR, "usr", "lib", "udev", "rules.d", "70-plottinator.rules"), encoding="utf-8").read()
    return root(f"set -e; mkdir -p /etc/udev/rules.d; cat > {RULE} <<'ENDE_REGEL'\n{t.rstrip()}\nENDE_REGEL\nchmod 644 {RULE}; udevadm control --reload; udevadm trigger --subsystem-match=usb; true")


def remove():
    """Alles entfernen, was das AppImage angelegt hat, und die Datei selbst. Liste dessen, was blieb."""
    if os.path.exists(RULE):
        root(f"rm -f {RULE}; udevadm control --reload; true")
    for p in [*entries(), FILE]:
        try:
            os.remove(p)
        except OSError:
            pass
    _refresh()
    return [p for p in [RULE, *entries(), FILE] if os.path.exists(p)]
