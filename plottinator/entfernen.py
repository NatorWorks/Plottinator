"""Deinstallation aus dem Programm heraus: über die Paketverwaltung, auf Wunsch samt eigener Daten."""
import os
import shutil
import subprocess
import sys

from PyQt6.QtCore import QProcess, QProcessEnvironment, QStandardPaths
from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from . import appimage

START = "/usr/bin/plottinator"


def _out(*cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def find():
    if appimage.ACTIVE:
        return ["appimage"]
    if sys.platform == "win32":
        return None
    """(Befehl zum Entfernen) für das installierte Paket oder None, wenn nicht als Paket installiert."""
    if shutil.which("dpkg-query"):
        o = _out("dpkg-query", "-S", START).split(":")[0]
        if o == "plottinator":
            return ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "-y", "purge", o]
    if shutil.which("rpm") and _out("rpm", "-qf", "--qf", "%{NAME}", START) == "plottinator":
        for d in ("dnf", "yum"):
            if shutil.which(d):
                return [d, "-y", "--setopt=clean_requirements_on_remove=False", "remove", "plottinator"]
        return ["rpm", "-e", "plottinator"]
    return None


def user_dirs():
    P = QStandardPaths
    r = [os.path.join(P.writableLocation(k), "plottinator") for k in
         (P.StandardLocation.GenericConfigLocation, P.StandardLocation.GenericDataLocation, P.StandardLocation.GenericCacheLocation)]
    return [d for d in dict.fromkeys(r) if os.path.isdir(d) and not os.path.islink(d)]


class Remove(QDialog):
    def __init__(self, window=None):
        super().__init__()
        self.window_, self.cmd, self.proc = window, find(), None
        self.setWindowTitle("Plottinator deinstallieren")
        self.setMinimumWidth(460)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 20, 22, 18)
        v.setSpacing(14)
        self.t = QLabel("Plottinator wird vollständig von diesem Rechner entfernt. Dafür wird dein Passwort abgefragt.")
        self.t.setWordWrap(True)
        v.addWidget(self.t)
        self.data = QCheckBox("Auch meine Einstellungen und die Bibliothek löschen")
        v.addWidget(self.data)
        self.n = QLabel("Entwürfe, die du selbst gespeichert hast, bleiben in jedem Fall erhalten.")
        self.n.setWordWrap(True)
        v.addWidget(self.n)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.hide()
        v.addWidget(self.bar)
        h = QHBoxLayout()
        h.addStretch()
        self.no, self.go = QPushButton("Abbrechen"), QPushButton("Deinstallieren")
        self.no.setDefault(True)
        self.no.clicked.connect(self.reject)
        self.go.clicked.connect(self.start)
        h.addWidget(self.no)
        h.addWidget(self.go)
        v.addLayout(h)
        if self.cmd == ["appimage"]:
            self.t.setText("Gelöscht werden diese AppImage-Datei, der Startmenü-Eintrag und die USB-Zugriffsregel. Für die Regel wird dein Passwort abgefragt.\n\n" + appimage.FILE)
        if not self.cmd:
            self.t.setText("Plottinator ist auf diesem Rechner nicht als Paket installiert und kann deshalb nicht von hier aus entfernt werden.")
            for w in (self.data, self.n, self.go):
                w.hide()
            self.no.setText("Schließen")

    def busy(self, on):
        self.bar.setVisible(on)
        for w in (self.no, self.go, self.data):
            w.setEnabled(not on)

    def start(self):
        if self.cmd == ["appimage"]:
            return self.start_appimage()
        if not shutil.which("pkexec"):
            self.t.setText("Die Passwortabfrage fehlt auf diesem System. Bitte im Terminal ausführen:\n\nsudo " + " ".join(self.cmd))
            return
        if self.window_ is not None:
            if not self.window_.close():        # fragt nach nicht gespeicherten Entwürfen
                return
            self.window_ = None
        self.dirs = user_dirs()
        self.busy(True)
        self.t.setText("Plottinator wird entfernt ...")
        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(QProcessEnvironment.systemEnvironment())
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.finished.connect(self.done_)
        self.proc.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart and self.done_(127))
        self.proc.start("pkexec", self.cmd)

    def start_appimage(self):
        if self.window_ is not None and not self.window_.close():
            return
        dirs = user_dirs() if self.data.isChecked() else []
        self.busy(True)
        QApplication.processEvents()
        bad = appimage.remove()
        for d in dirs:
            shutil.rmtree(d, ignore_errors=True)
        self.busy(False)
        self.t.setText("Plottinator wurde entfernt." if not bad else "Das konnte nicht entfernt werden:")
        self.n.setText("\n".join(bad))
        self.n.setVisible(bool(bad))
        for w in (self.data, self.go):
            w.hide()
        self.no.setText("Schließen")

    def done_(self, code, *_):
        out = bytes(self.proc.readAll()).decode("utf-8", "replace").strip()
        self.busy(False)
        if code in (126, 127) and os.path.exists(START):
            self.t.setText("Abgebrochen, Plottinator ist weiterhin installiert.")
            return
        if code or os.path.exists(START):
            self.t.setText("Das Entfernen hat nicht geklappt:")
            self.n.setText("\n".join(out.splitlines()[-6:]))
            return
        bad = []
        if self.data.isChecked():
            for d in self.dirs:
                shutil.rmtree(d, ignore_errors=True)
                bad += [d] if os.path.exists(d) else []
        self.t.setText("Plottinator wurde entfernt.")
        self.n.setText("\n".join(bad))
        for w in (self.data, self.go):
            w.hide()
        self.n.setVisible(bool(bad))
        self.no.setText("Schließen")

    def reject(self):
        if self.proc is None or self.proc.state() == QProcess.ProcessState.NotRunning:
            super().reject()
