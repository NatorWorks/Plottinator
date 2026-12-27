"""Schneiden: Aktionen, Simulation, Senden."""
import threading

from PyQt6.QtCore import QEventLoop, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPixmap, QIcon
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QVBoxLayout

from . import cutter as C
from . import effects as E
from .sprache import T, komma
from .panels import Base
from .widgets import btn, check, combo, label, num, row

MODES = [("simple", "Einfach: alles gleich"), ("line", "Nach Linienfarbe"), ("fill", "Nach Füllfarbe"), ("layer", "Nach Ebene")]


class CutPanel(Base):
    note = pyqtSignal(str)

    def __init__(self, win):
        super().__init__(win, "Schneiden")
        f = self.section("Plotter")
        self.dev = combo([])
        f.addRow(self.dev)
        self.cap = label("", True)
        f.addRow(self.cap)
        f.addRow(row(btn("Suchen", self.scan), btn("Bluetooth-Adresse …", self.bt)))
        f = self.section("Was wird wie geschnitten?")
        self.mode = combo([m[1] for m in MODES], self.on_mode)
        f.addRow(self.mode)
        self.L = QListWidget()
        self.L.setFixedHeight(112)
        self.L.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.L.currentRowChanged.connect(self.load)
        self.L.itemChanged.connect(self.on_check)
        f.addRow(self.L)
        f.addRow(row(btn("Zweite Aktion", self.add_action, tip="Dieselben Linien noch einmal, etwa erst Stift, dann Messer"), btn("Entfernen", self.del_action)))
        f = self.section("Material und Werkzeug")
        self.mats = {**C.MATERIALS, **{k: tuple(v) for k, v in win.cfg.get("materials", {}).items()}}
        self.mat = combo(list(self.mats), self.on_mat)
        self.mat.setMaxVisibleItems(20)
        self.tool = combo(list(C.TOOLS), self.store)
        self.holder = combo(["Halter 1", "Halter 2"], self.store)
        self.p, self.s = num(10, 1, 40, 0, slot=self.store), num(5, 1, 30, 0, slot=self.store)
        self.d, self.n = num(1, 0, 10, 0, slot=self.store), num(1, 1, 20, 0, slot=self.store)
        self.oc = num(0, 0, 5, 2, .1, slot=self.store)
        self.sp = check("Strecke für Strecke (Ecken einzeln)", slot=self.store)
        for t, w in (("Material", self.mat), ("Werkzeug", self.tool), ("Position", self.holder), ("Druck", self.p), ("Tempo", self.s), ("Messertiefe", self.d), ("Durchgänge", self.n), ("Überschnitt (mm)", self.oc)):
            f.addRow(t, w)
        f.addRow(self.sp)
        f.addRow(btn("Als eigenes Material speichern …", self.save_mat))
        f = self.section("Auftrag")
        self.only = check("Nur Auswahl", slot=self.upd)
        self.inner = check("Innen vor außen", True, self.upd)
        self.mir = check("Spiegeln (Flex- und Flockfolie)", slot=self.upd)
        self.sharp = check("An Ecken anheben", True)
        self.track = check("Material vorher einziehen (Rollen)")
        self.feed = check("Danach weiterschieben statt zurückfahren")
        for w in (self.only, self.inner, self.mir, self.sharp, self.track, self.feed):
            f.addRow(w)
        self.info = label("")
        self.add(self.info)
        self.add(row(btn("Testschnitt", self.test, tip="Kleines Quadrat mit Dreieck oben links"), btn("Simulation", self.simulate)))
        self.go = btn("Schneiden", self.cut, True)
        self.add(self.go, btn("Als Datei speichern (HPGL, GPGL) …", self.export))
        self.acts, self.cur = {}, None
        self.timer = QTimer(self, singleShot=True, interval=200, timeout=self.rebuild)
        self.sim_t = QTimer(self, interval=33, timeout=self.tick)
        self.done()
        self.devs = []
        self.note.connect(win.say)
        self.dev.currentIndexChanged.connect(self.limits)
        self.limits()

    # Geräte
    def scan(self, quiet=False):
        if not quiet:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            self.win.say("Plotter werden gesucht ...")
            QApplication.processEvents()
        try:
            known = self.win.cfg.get("usb_models", {})
            devs = [(n or known.get(a), a, ("usb", d)) for n, a, d in C.find_usb()] + [(n, a, ("bt", a)) for n, a in C.find_bluetooth()]
            if not quiet and all(x[2][0] == "usb" for x in devs):
                devs += [(n, a, ("bt", a)) for n, a in self.wait(C.find_ble)]
        finally:
            if not quiet:
                QApplication.restoreOverrideCursor()
        a = self.win.cfg.get("bt")
        if a and all(a != x[2][1] for x in devs):
            devs.append((self.win.cfg.get("bt_model"), a, ("bt", a)))
        self.devs = devs
        self.dev.clear()
        self.dev.addItems([f"{n or 'Unbekanntes Modell'} ({a})" for n, a, _ in self.devs] or ["Kein Plotter gefunden"])
        self.limits()
        if not quiet:
            self.win.say(f"{len(self.devs)} Plotter gefunden." if self.devs else "Kein Plotter gefunden. Kabel, Strom und Einschalter prüfen.")

    def model(self):
        """Modell des gewählten Plotters, sonst das der Seite."""
        i = self.dev.currentIndex()
        m = self.devs[i][0] if self.devs and 0 <= i < len(self.devs) else self.doc.page["machine"]
        return m if m in C.PROFILE else "Cameo 4"

    def limits(self, *_):
        """Regler auf das beschränken, was der Plotter kann."""
        p = C.PROFILE[self.model()]
        self.busy, was = True, self.busy
        self.p.setMaximum(p["pmax"])
        self.s.setMaximum(p["vmax"])
        self.holder.setEnabled(p["holders"] == 2)
        self.d.setEnabled(p["auto"])
        self.busy = was
        self.cap.setText(f"{self.model()}: {p['width']:.0f} mm breit, Druck bis {p['pmax']}, Tempo bis {p['vmax']}, " + ("zwei Halter" if p["holders"] == 2 else "ein Halter"))

    def wait(self, fn):
        """Langsame Arbeit im Hintergrund, das Fenster bleibt dabei lebendig."""
        res = {}

        def work():
            try:
                res["ok"] = fn()
            except Exception as e:
                res["err"] = e if isinstance(e, C.CutError) else C.CutError(f"Verbindung gestört: {e}")
        th = threading.Thread(target=work, daemon=True)
        th.start()
        loop, t = QEventLoop(), QTimer(interval=40)
        t.timeout.connect(lambda: th.is_alive() or loop.quit())
        t.start()
        loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        if "err" in res:
            raise res["err"]
        return res["ok"]

    def ask_model(self, i):
        n, a, how = self.devs[i]
        m, ok = QInputDialog.getItem(self, "Plotter", "Dieses Silhouette-Gerät ist noch nicht bekannt. Welches Modell ist es?", list(C.MODELS), 0, False)
        if not ok:
            return None
        if how[0] == "usb":
            self.win.set_cfg("usb_models", {**self.win.cfg.get("usb_models", {}), a: m})
        self.devs[i] = (m, a, how)
        self.dev.setItemText(i, f"{m} ({a})")
        self.limits()
        return m

    def bt(self):
        a, ok = QInputDialog.getText(self, "Bluetooth", "Adresse des Plotters (AA:BB:CC:DD:EE:FF):", text=self.win.cfg.get("bt", ""))
        if ok and len(a.strip()) == 17:
            m, ok = QInputDialog.getItem(self, "Bluetooth", "Modell:", list(C.MODELS), 0, False)
            if ok:
                self.win.set_cfg("bt", a.strip().upper())
                self.win.set_cfg("bt_model", m)
                self.scan(True)

    # Aktionen
    def modekey(self):
        return MODES[self.mode.currentIndex()][0]

    def on_mode(self, *_):
        if self.busy:
            return
        self.doc.job["mode"] = self.modekey()
        self.rebuild()

    def groups(self):
        return C.collect(self.doc, self.modekey(), self.cv.sel if self.only.isChecked() else None)

    def upd(self, *_):
        if hasattr(self, "timer"):
            self.timer.start()

    def sync(self):
        if self.isVisible():
            self.timer.start()

    def rebuild(self):
        if not self.isVisible():
            return
        self.busy = True
        m = self.doc.job.get("mode", "simple")
        self.mode.setCurrentIndex([k for k, _ in MODES].index(m))
        self.acts = self.doc.job.setdefault("acts", {}).setdefault(m, {})
        g = self.groups()
        keep = self.cur
        self.L.clear()
        for k in g:
            if k not in self.acts:
                # neue Farbe übernimmt die zuletzt benutzte Einstellung
                self.acts[k] = [dict(C.default_action(), **self.win.cfg.get("last_action", {}))]
            for j, a in enumerate(self.acts[k]):
                name = self.doc.layers[int(k)]["name"] if m == "layer" else "Alle Linien" if m == "simple" else k
                it = QListWidgetItem(f"{T(name)}: {T(a['tool'])}, {T(a['material'])}")
                if k.startswith("#"):
                    px = QPixmap(16, 16)
                    px.fill(QColor(k))
                    it.setIcon(QIcon(px))
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked if a["on"] else Qt.CheckState.Unchecked)
                it.setData(Qt.ItemDataRole.UserRole, (k, j))
                self.L.addItem(it)
        rows = [self.L.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.L.count())]
        self.L.setCurrentRow(rows.index(keep) if keep in rows else 0 if rows else -1)
        self.busy = False
        self.load(self.L.currentRow())
        self.summary()

    def act(self):
        if self.cur and self.cur[0] in self.acts and self.cur[1] < len(self.acts[self.cur[0]]):
            return self.acts[self.cur[0]][self.cur[1]]

    def load(self, r):
        if self.busy:
            return
        it = self.L.item(r)
        self.cur = tuple(it.data(Qt.ItemDataRole.UserRole)) if it else None
        a = self.act()
        if not a:
            return
        self.busy = True
        if a["material"] not in self.mats:
            self.mats[a["material"]] = (a["pressure"], a["speed"], a["depth"], a["passes"])
            self.mat.addItem(a["material"])
        self.mat.setCurrentText(a["material"])
        self.tool.setCurrentText(a["tool"])
        self.holder.setCurrentIndex(a["holder"] - 1)
        for w, k in ((self.p, "pressure"), (self.s, "speed"), (self.d, "depth"), (self.n, "passes"), (self.oc, "overcut")):
            w.setValue(a[k])
        self.sp.setChecked(a["split"])
        self.busy = False

    def on_mat(self, *_):
        if self.busy or not self.act():
            return
        m = self.mat.currentText()
        p, s, d, n = self.mats[m]
        self.busy = True
        for w, v in ((self.p, p), (self.s, s), (self.d, d), (self.n, n)):
            w.setValue(v)
        t = {"Skizzenstift": "Stift", "Prägewerkzeug": "Prägewerkzeug", "Punktierwerkzeug": "Prägewerkzeug"}.get(m)
        if t:
            self.tool.setCurrentText(t)
        elif self.tool.currentText() in C.NO_BLADE:
            self.tool.setCurrentIndex(0)
        self.busy = False
        self.store()

    def store(self, *_):
        a = self.act()
        if self.busy or not a:
            return
        a.update(material=self.mat.currentText(), tool=self.tool.currentText(), holder=self.holder.currentIndex() + 1, pressure=self.p.value(), speed=self.s.value(),
                 depth=self.d.value(), passes=self.n.value(), overcut=self.oc.value(), split=self.sp.isChecked())
        self.win.set_cfg("last_action", {k: a[k] for k in ("material", "tool", "holder", "pressure", "speed", "depth", "passes")})
        self.doc.dirty = True
        self.upd()

    def on_check(self, it):
        if not self.busy:
            k, j = it.data(Qt.ItemDataRole.UserRole)
            self.acts[k][j]["on"] = it.checkState() == Qt.CheckState.Checked
            self.summary()

    def add_action(self):
        if self.cur:
            self.acts[self.cur[0]].insert(0, dict(self.act(), tool="Stift", material="Skizzenstift", pressure=12, speed=8, depth=0, passes=1))
            self.cur = (self.cur[0], 0)
            self.rebuild()

    def del_action(self):
        if self.cur and len(self.acts[self.cur[0]]) > 1:
            self.acts[self.cur[0]].pop(self.cur[1])
            self.cur = None
            self.rebuild()

    def save_mat(self):
        n, ok = QInputDialog.getText(self, "Eigenes Material", "Name:")
        if ok and n:
            v = (self.p.value(), self.s.value(), self.d.value(), self.n.value())
            self.mats[n] = v
            self.win.set_cfg("materials", {**self.win.cfg.get("materials", {}), n: v})
            if self.mat.findText(n) < 0:
                self.mat.addItem(n)
            self.mat.setCurrentText(n)

    # Auftrag
    def steps(self):
        g = self.groups()
        return C.build(g, self.acts, self.inner.isChecked(), self.doc.size()[0] if self.mir.isChecked() else None)

    def summary(self):
        s = self.steps()
        if not s:
            self.info.setText("Nichts zu schneiden. Objekte brauchen eine Schnittlinie auf der Seite.")
            self.go.setEnabled(False)
            return
        self.go.setEnabled(True)
        cut, _, sec = C.stats(s, C.PROFILE[self.model()]["vmax"])
        W, H = self.doc.size()
        out = any((p[:, 0] < -.05).any() or (p[:, 1] < -.05).any() or (p[:, 0] > W + .05).any() or (p[:, 1] > H + .05).any() for _, ps in s for p in ps)
        t = f"Schnittlänge {cut / 1000:.2f} m, geschätzt {int(sec // 60)} min {int(sec % 60)} s".replace(".", komma())
        if out:
            t += "<br><b>Achtung:</b> Teile liegen außerhalb der Seite und werden dort nicht geschnitten."
        self.info.setText(t)

    def commands(self, model, steps, reg=True):
        pg = self.doc.page
        W, H = self.doc.size()
        r = (pg["reg_inset"], pg["reg_inset"], W - 2 * pg["reg_inset"], H - 2 * pg["reg_inset"]) if pg["regmarks"] and reg else None
        return C.gpgl(steps, model, pg["mat"], W, H, r, self.feed.isChecked(), self.track.isChecked(), self.sharp.isChecked(), pg["regmarks"] == 4)

    def test(self):
        a = self.act() or C.default_action()
        s = [q.flat() for q in E.flex_subs("Rechteck", {}, (10, 10, 12, 12)) + E.flex_subs("Vieleck", {"n": 3}, (12.5, 12, 7, 7))]
        self.send([(dict(a, key="Test"), s[::-1])], "Testschnitt", False)

    def cut(self):
        s = self.steps()
        if s:
            self.send(s, "Schneiden")

    def send(self, steps, title, reg=True):
        i = self.dev.currentIndex()
        if not self.devs or i < 0:
            self.scan(True)
            if not self.devs:
                QMessageBox.information(self, title, "Es ist kein Plotter verbunden.\n\nGerät einschalten, USB-Kabel einstecken und auf „Suchen“ klicken. "
                                        "Zum Ausprobieren ohne Gerät gibt es die Simulation.")
                return
            i = 0
        name, addr, how = self.devs[i]
        if name is None:
            name = self.ask_model(i)
            if name is None:
                return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        link = None
        try:
            if how[0] == "usb":
                link = C.open_usb(how[1])
                info = C.Session(link).identify(name)
            else:
                link = self.wait(lambda: C.connect_bluetooth(how[1], self.note.emit))
                info = self.wait(lambda: C.Session(link).identify(name))
        except C.CutError as e:
            QApplication.restoreOverrideCursor()
            if link:
                link.close()
            QMessageBox.warning(self, title, str(e))
            return
        QApplication.restoreOverrideCursor()
        cmds, lost = self.commands(name, steps, reg)
        if not any(c[0] == "D" for c in cmds if isinstance(c, str)):
            link.close()
            QMessageBox.warning(self, title, "Alle Linien liegen außerhalb des Schneidbereichs.")
            return
        P = C.PROFILE[name]
        t = f"Plotter: {name} ({info['fw']})\n" + "\n".join(f"{a['tool']} in Halter {min(a['holder'], P['holders'])}: Druck {min(a['pressure'], P['pmax'])}, Tempo {min(a['speed'], P['vmax'])}, {a['passes']}×" for a, _ in steps)
        warn = C.check(name, steps, info["tools"], self.doc.size() if reg else None)
        seen = C.model_from_name(info["fw"])
        if seen and seen != name and how[0] != "usb":
            warn.insert(0, f"Der Plotter meldet sich als {seen}, eingestellt ist {name}.")
        if reg and self.doc.page["regmarks"] == 4 and not P["quad"]:
            warn.append(f"{name} liest nur drei Passermarken. Die vierte wird nicht beachtet.")
        if lost:
            warn.append("Teile liegen außerhalb des Schneidbereichs und fehlen.")
        b = QMessageBox(QMessageBox.Icon.Warning if warn else QMessageBox.Icon.Question, title, "Ist die Matte geladen und das Messer eingesetzt?", parent=self)
        b.setInformativeText(t + ("\n\nBitte beachten:\n• " + "\n• ".join(warn) if warn else ""))
        ok = b.addButton("Jetzt schneiden", QMessageBox.ButtonRole.AcceptRole)
        b.addButton("Abbrechen", QMessageBox.ButtonRole.RejectRole)
        b.exec()
        if b.clickedButton() is ok:
            JobDialog(self.win, f"{title}: {name}", link, cmds).show()
        else:
            link.close()

    def export(self):
        s = self.steps()
        if not s:
            return
        p, f = QFileDialog.getSaveFileName(self, "Schneiddatei speichern", "auftrag.plt", "HPGL (*.plt);;GPGL für Silhouette-Geräte (*.gpgl)")
        if not p:
            return
        if "GPGL" in f or p.endswith(".gpgl"):
            m = self.doc.page["machine"]
            c, _ = self.commands(m if m in C.MODELS else "Cameo 4", s)
            data = C.encode([x for x in c if isinstance(x, str)])
        else:
            data = C.hpgl(s, self.doc.size()[1]).encode()
        open(p, "wb").write(data)
        self.win.say("Schneiddatei gespeichert.")

    # Simulation
    def simulate(self):
        if self.cv.sim:
            self.stop_sim()
            return
        s = self.steps()
        if s:
            total = C.stats(s)[0]
            self.cv.sim = dict(steps=s, at=0.0, total=total, v=max(total / 240, .5))
            self.sim_t.start()

    def tick(self):
        s = self.cv.sim
        if not s:
            self.sim_t.stop()
            return
        s["at"] += s["v"]
        if s["at"] > s["total"] + s["v"] * 40:
            self.stop_sim()
        self.cv.update()

    def stop_sim(self):
        self.sim_t.stop()
        self.cv.sim = None
        self.cv.update()


class Bridge(QObject):
    prog = pyqtSignal(int, int)
    note = pyqtSignal(str)
    end = pyqtSignal(str)


class JobDialog(QDialog):
    """Laufender Auftrag in eigenem Faden; mehrere Plotter können gleichzeitig laufen."""

    def __init__(self, parent, title, link, cmds):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumWidth(380)
        v = QVBoxLayout(self)
        self.t, self.bar = label("Verbinde ..."), QProgressBar()
        self.pb, self.cb = btn("Pause", self.pause), btn("Abbrechen", self.stop)
        v.addWidget(self.t)
        v.addWidget(self.bar)
        v.addWidget(row(self.pb, self.cb))
        self.s, self.running = C.Session(link), True
        self.b = Bridge()
        self.b.prog.connect(lambda a, n: (self.bar.setMaximum(n), self.bar.setValue(a)))
        self.b.note.connect(self.t.setText)
        self.b.end.connect(self.finish)

        def work():
            try:
                self.s.run(cmds, self.b.prog.emit, self.b.note.emit)
                r = "Fertig geschnitten. Die Matte kann heraus."
            except Exception as e:
                r = "Nicht geschnitten: " + str(e) if not isinstance(e, C.CutError) else str(e)
            self.b.end.emit(r)
        self.th = threading.Thread(target=work, daemon=True)
        self.th.start()

    def pause(self):
        self.s.pause = not self.s.pause
        self.pb.setText("Weiter" if self.s.pause else "Pause")
        self.t.setText("Pause. Der Plotter beendet noch die laufenden Linien." if self.s.pause else "Weiter ...")

    def stop(self):
        if self.running:
            self.s.cancel = True
            self.t.setText("Wird abgebrochen ...")
        else:
            self.close()

    def finish(self, r):
        self.running = False
        self.t.setText(r)
        self.pb.setEnabled(False)
        self.cb.setText("Schließen")

    def reject(self):
        self.stop()

    def closeEvent(self, e):
        if self.running:
            self.s.cancel = True
            self.th.join(6)
        e.accept()
