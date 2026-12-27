"""Updates aus den Veröffentlichungen (Releases) eines GitHub-Projekts suchen, prüfen und installieren.

Das Projekt steht in update.json ({"github": "NAME/plottinator"}). Ist dort nichts eingetragen, lässt es sich
im Update-Fenster angeben. Übertragen wird nur die Anfrage selbst, keine Angaben über den Benutzer."""
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from PyQt6.QtCore import QObject, QProcess, QStandardPaths, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout

from . import APP, __version__, appimage

API, WEB, SAFE = "https://api.github.com", "https://github.com", ("https://",)
MAX = 600_000_000


class UpdateError(Exception):
    pass


def fixed_repo():
    try:
        with open(os.path.join(os.path.dirname(__file__), "update.json"), encoding="utf-8") as f:
            return clean(json.load(f).get("github", ""))
    except (OSError, ValueError, AttributeError):
        return ""


def clean(s):
    """NAME/PROJEKT aus einer Eingabe wie https://github.com/NAME/PROJEKT; leer, wenn es keine ist."""
    s = re.sub(r"^(https?://)?(www\.)?github\.com/", "", str(s).strip(), flags=re.I)
    m = re.match(r"([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100})(?:/.*)?$", s)
    if not m:
        return ""
    n = re.sub(r"\.git$", "", m[2])
    return "" if n in ("", ".", "..") else f"{m[1]}/{n}"


def version(s):
    """Vergleichbare Zahlenfolge aus „v0.5.0“, None wenn keine Version darin steckt."""
    m = re.match(r"\s*v?\.?(\d+(?:\.\d+)*)", str(s), re.I)
    if not m:
        return None
    t = [int(x) for x in m[1].split(".")]
    while len(t) > 1 and t[-1] == 0:
        t.pop()
    return tuple(t)


def kind():
    """Wie dieses Plottinator installiert ist: exe, appimage, deb, rpm oder None."""
    if sys.platform == "win32":
        return "exe" if os.path.exists(os.path.join(sys.prefix, "uninstall.exe")) else None
    from .entfernen import find
    c = find()
    if not c or not os.path.abspath(__file__).startswith("/opt/plottinator/") and c != ["appimage"]:
        return None
    return "appimage" if c == ["appimage"] else "deb" if "apt-get" in c else "rpm"


PATTERN = {"exe": r"setup\.exe$", "appimage": r"x86_64\.appimage$", "deb": r"\.deb$", "rpm": r"\.rpm$"}


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(SAFE):
            raise UpdateError("Die Verbindung zu GitHub ist nicht sicher und wurde abgebrochen.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _context():
    """Zertifikate des Systems und zusätzlich die mitgelieferten."""
    c = ssl.create_default_context()
    try:
        import certifi
        c.load_verify_locations(certifi.where())
    except (ImportError, OSError, ssl.SSLError):
        for p in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
            if os.path.exists(p):
                c.load_verify_locations(p)
    return c


def _open(url, timeout=20):
    if not url.startswith(SAFE):
        raise UpdateError("Die Verbindung zu GitHub ist nicht sicher und wurde abgebrochen.")
    o = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_context()), _Redirect())
    return o.open(urllib.request.Request(url, headers={"User-Agent": f"Plottinator/{__version__}", "Accept": "application/vnd.github+json, */*"}), timeout=timeout)


def _message(e):
    if isinstance(e, UpdateError):
        return str(e)
    if isinstance(e, urllib.error.HTTPError):
        if e.code == 404:
            return "Bei diesem GitHub-Projekt gibt es noch keine Veröffentlichung."
        if e.code in (403, 429):
            return "GitHub nimmt gerade keine weiteren Anfragen an. Bitte später noch einmal versuchen."
        return f"GitHub meldet einen Fehler ({e.code})."
    if isinstance(e, (OSError, ValueError, KeyError, TypeError)):
        return "GitHub ist nicht erreichbar. Besteht eine Internetverbindung?"
    return str(e)


def latest(repo, how):
    """Neueste Veröffentlichung: {version, name, notes, page, url, size, sha}; url None, wenn kein passendes Paket dabei ist."""
    with _open(f"{API}/repos/{repo}/releases/latest") as r:
        d = json.loads(r.read(4_000_000))
    v = version(d.get("tag_name"))
    if v is None:
        raise UpdateError("Die Veröffentlichung auf GitHub hat keine lesbare Versionsnummer.")
    out = dict(version=v, name=str(d["tag_name"]).strip().lstrip("vV."), notes=str(d.get("body") or ""), page=f"{WEB}/{repo}/releases/latest", url=None, size=0, sha="")
    if how:
        fit = [a for a in d.get("assets") or [] if re.search(PATTERN[how], a.get("name", ""), re.I) and a.get("state", "uploaded") == "uploaded"]
        fit.sort(key=lambda a: "komplett" not in a["name"].lower())
        if fit:
            sha = re.fullmatch(r"sha256:([0-9a-f]{64})", str(fit[0].get("digest") or "").lower())
            out.update(url=fit[0]["browser_download_url"], size=int(fit[0].get("size") or 0), sha=sha[1] if sha else "")
    return out


def newer(info):
    return info["version"] > version(__version__)


def folder():
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericCacheLocation), "plottinator", "update")


def download(info, how, progress, stop):
    """Paket laden und prüfen, gibt den Pfad zurück. Ohne passende Prüfsumme wird nichts behalten."""
    if not info["sha"]:
        raise UpdateError("Zu dieser Datei fehlt auf GitHub die Prüfsumme. Bitte das Paket von Hand herunterladen.")
    if how == "appimage":           # daneben ablegen, damit der Austausch in einem Schritt geht
        p = appimage.FILE + ".neu"
        if not os.access(os.path.dirname(appimage.FILE), os.W_OK):
            raise UpdateError("In den Ordner des AppImage kann nicht geschrieben werden.")
    else:
        shutil.rmtree(folder(), ignore_errors=True)
        os.makedirs(folder(), exist_ok=True)
        p = os.path.join(folder(), "Plottinator-Setup.exe" if how == "exe" else "plottinator." + how)
    h, n, ok = hashlib.sha256(), 0, False
    try:
        with _open(info["url"], 30) as r, open(p, "wb") as f:
            while True:
                b = r.read(1 << 18)
                if not b:
                    break
                n += len(b)
                if stop.is_set():
                    raise UpdateError("Abgebrochen")
                if n > MAX:
                    raise UpdateError("Die Datei ist unerwartet groß.")
                h.update(b)
                f.write(b)
                progress(n, info["size"])
        if h.hexdigest() != info["sha"]:
            raise UpdateError("Die geladene Datei ist beschädigt oder verändert und wurde verworfen.")
        ok = True
    finally:
        if not ok and os.path.exists(p):
            os.remove(p)
    return p


# Der Administrator-Teil prüft die Datei selbst noch einmal, an einem Ort, an dem sie niemand mehr ändern kann
ROOT = """set -e
T=$(mktemp -d /tmp/plottinator-update.XXXXXX); trap 'rm -rf "$T"' EXIT; chmod 755 "$T"
cp -- "$1" "$T/plottinator.$3"; chmod 644 "$T/plottinator.$3"
echo "$2  $T/plottinator.$3" | sha256sum -c - >/dev/null
if [ "$3" = deb ]; then DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=60 -y install "$T/plottinator.deb"
elif command -v dnf >/dev/null 2>&1; then dnf -y install "$T/plottinator.rpm"
else rpm -U "$T/plottinator.rpm"; fi
"""


def install(path, how, sha):
    """Unter Linux installieren. True, wenn es geklappt hat; False, wenn abgebrochen wurde."""
    if how == "appimage":
        os.chmod(path, 0o755)
        os.replace(path, appimage.FILE)
        return True
    if not shutil.which("pkexec"):
        raise UpdateError("Die Passwortabfrage fehlt auf diesem System. Bitte im Terminal ausführen:\n\nsudo " + ("apt" if how == "deb" else "dnf") + " install " + path)
    r = subprocess.run(["pkexec", "/bin/sh", "-c", ROOT, "sh", path, sha, how], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode in (126, 127):
        return False
    if r.returncode:
        raise UpdateError("Das Update ließ sich nicht installieren:\n\n" + "\n".join(r.stdout.decode("utf-8", "replace").strip().splitlines()[-5:]))
    os.remove(path)
    return True


class Job(QObject):
    """Arbeit im Hintergrund, Ergebnis kommt im Fensterfaden an."""
    done, failed, moved = pyqtSignal(object), pyqtSignal(str), pyqtSignal(int, int)

    def run(self, fn):
        def work():
            try:
                r = fn()
            except Exception as e:
                self._send(self.failed, _message(e))
            else:
                self._send(self.done, r)
        threading.Thread(target=work, daemon=True).start()
        return self

    def _send(self, sig, *a):
        try:
            sig.emit(*a)
        except RuntimeError:            # Fenster ist inzwischen geschlossen
            pass


def repo(cfg):
    return fixed_repo() or clean(cfg.get("update_repo", ""))


def auto(window, found):
    """Beim Start höchstens einmal am Tag still nachsehen; Fehler bleiben unsichtbar."""
    r = repo(window.cfg)
    today = time.strftime("%Y-%m-%d")
    if not r or not window.cfg.get("update_auto", True) or window.cfg.get("update_last") == today:
        return None
    j = Job(window)

    def ok(info):
        window.set_cfg("update_last", today)
        if newer(info):
            found(info)
    j.done.connect(ok)
    return j.run(lambda: latest(r, kind()))


class UpdateDialog(QDialog):
    def __init__(self, window, info=None):
        super().__init__(window)
        self.w, self.how, self.info, self.job, self.stop, self.fertig = window, kind(), None, None, threading.Event(), False
        self.setWindowTitle("Updates")
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 20, 22, 18)
        v.setSpacing(12)
        self.t = QLabel(f"Installiert ist Plottinator {__version__}.")
        self.t.setWordWrap(True)
        v.addWidget(self.t)
        self.adr = QLineEdit(window.cfg.get("update_repo", ""))
        self.adr.setPlaceholderText("github.com/NAME/plottinator")
        self.adr.returnPressed.connect(self.search)
        self.al = QLabel("GitHub-Projekt, aus dem die Updates kommen. Bitte nur eine Adresse eintragen, der du vertraust:")
        self.al.setWordWrap(True)
        v.addWidget(self.al)
        v.addWidget(self.adr)
        for x in (self.al, self.adr):
            x.setVisible(not fixed_repo())
        self.notes = QTextBrowser()
        self.notes.setOpenExternalLinks(True)
        self.notes.setMinimumHeight(170)
        self.notes.hide()
        v.addWidget(self.notes)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.hide()
        v.addWidget(self.bar)
        self.auto = QCheckBox("Beim Start automatisch nach Updates suchen")
        self.auto.setChecked(window.cfg.get("update_auto", True))
        self.auto.toggled.connect(lambda on: window.set_cfg("update_auto", on))
        v.addWidget(self.auto)
        h = QHBoxLayout()
        self.page = QPushButton("Auf GitHub ansehen")
        self.page.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.info["page"])))
        self.page.hide()
        h.addWidget(self.page)
        h.addStretch()
        self.no, self.go = QPushButton("Schließen"), QPushButton("Jetzt suchen")
        self.no.clicked.connect(self.reject)
        self.go.setObjectName("primary")
        self.go.setDefault(True)
        self.go.clicked.connect(self.next)
        h.addWidget(self.no)
        h.addWidget(self.go)
        v.addLayout(h)
        if info:
            self.show_info(info)
        elif repo(window.cfg):
            self.search()

    def busy(self, on, text=None):
        self.bar.setRange(0, 0)
        self.bar.setVisible(on)
        self.go.setEnabled(not on)
        self.adr.setEnabled(not on)
        if text:
            self.t.setText(text)

    def fail(self, text):
        self.busy(False, text)
        self.no.setEnabled(True)
        self.no.setText("Schließen")

    def next(self):
        if self.fertig:
            self.restart()
        elif self.info and newer(self.info) and self.info["url"]:
            self.load()
        else:
            self.search()

    def search(self):
        r = fixed_repo() or clean(self.adr.text())
        if not r:
            self.t.setText("Bitte die Adresse eines GitHub-Projekts eintragen, zum Beispiel github.com/NAME/plottinator.")
            return
        if not fixed_repo():
            self.adr.setText("github.com/" + r)
            self.w.set_cfg("update_repo", r)
        self.info = None
        self.notes.hide()
        self.page.hide()
        self.busy(True, "GitHub wird gefragt ...")
        self.job = Job(self)
        self.job.done.connect(self.show_info)
        self.job.failed.connect(self.fail)
        self.job.run(lambda: latest(r, self.how))

    def show_info(self, info):
        self.info = info
        self.busy(False)
        self.page.show()
        if not newer(info):
            self.t.setText(f"Plottinator {__version__} ist aktuell.")
            self.go.setText("Jetzt suchen")
            return
        self.notes.setMarkdown(info["notes"] or info["name"])
        self.notes.show()
        s = f"Plottinator {info['name']} ist da, installiert ist {__version__}."
        if info["url"]:
            self.t.setText(s)
            self.go.setText("Jetzt aktualisieren")
        else:
            self.t.setText(s + "\n" + "Für diese Installation gibt es kein passendes Paket. Bitte auf GitHub nachsehen.")
            self.go.hide()

    def load(self):
        if self.w.cutting():
            self.t.setText("Bitte erst den laufenden Schneidauftrag beenden.")
            return
        self.stop.clear()
        self.busy(True, "Update wird geladen ...")
        self.no.setText("Abbrechen")
        self.job = Job(self)
        self.job.moved.connect(self.moved)
        self.job.done.connect(self.loaded)
        self.job.failed.connect(self.fail)
        j, info = self.job, self.info
        self.job.run(lambda: download(info, self.how, lambda a, b: j._send(j.moved, a // 1024, b // 1024), self.stop))

    def moved(self, a, b):
        if b:
            self.bar.setRange(0, b)
            self.bar.setValue(a)

    def loaded(self, path):
        if self.how == "exe":
            self.busy(False)
            if self.w.close():              # fragt nach nicht gespeicherten Entwürfen
                QProcess.startDetached(path, [])
                self.accept()
            else:
                self.fail("Das Update wurde nicht installiert, weil noch Entwürfe offen sind.")
            return
        self.busy(True, "Update wird installiert ...")
        self.no.setEnabled(False)
        self.job = Job(self)
        self.job.done.connect(self.installed)
        self.job.failed.connect(self.fail)
        sha = self.info["sha"]
        self.job.run(lambda: install(path, self.how, sha))

    def installed(self, ok):
        if not ok:
            self.fail("Abgebrochen, es wurde nichts verändert.")
            return
        self.fertig = True
        self.fail(f"Plottinator {self.info['name']} ist installiert und läuft nach einem Neustart des Programms.")
        self.no.setText("Später")
        self.go.setText("Jetzt neu starten")

    def restart(self):
        if self.w.close():
            QProcess.startDetached(appimage.FILE if self.how == "appimage" else "/usr/bin/plottinator", [])
            self.accept()

    def reject(self):
        if self.job and not self.no.isEnabled():
            return                          # während der Installation nicht schließen
        self.stop.set()
        super().reject()
