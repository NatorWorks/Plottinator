"""Bedienfelder der rechten Seite."""
import base64
import os

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QFontDatabase, QIcon, QPixmap, QRawFont, QFont
from PyQt6.QtWidgets import (QComboBox, QDialog, QFileDialog, QGridLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
                             QPushButton, QSlider, QVBoxLayout, QWidget)

from . import effects as E
from . import geom as G
from . import icons, ops, trace
from .canvas import PATTERNS, render
from .model import MACHINES, MATS, MEDIA, Doc, Item, group
from .sprache import Combo, T
from .text import DEFAULT, LINE_FONTS, export_font, to_qpath
from .widgets import SWATCHES, ColorButton, Panel, ParamForm, btn, check, combo, label, num, row, tile


class Base(Panel):
    def __init__(self, win, title):
        super().__init__(title)
        self.win = win
        self.busy = False

    @property
    def cv(self):
        return self.win.cv

    @property
    def doc(self):
        return self.win.cv.doc

    def edit(self, name, fn):
        """Änderung an allen gewählten Einzelobjekten mit Rückgängig-Schritt."""
        if self.busy or not self.cv.sel:
            return
        self.doc.checkpoint(name)
        for i in self.cv.sel:
            for lf in i.leaves():
                fn(lf)
        self.cv.update()
        self.win.refresh(skip=self)

    def sync(self):
        pass


class PagePanel(Base):
    def __init__(self, win):
        super().__init__(win, "Seite")
        f = self.section("Gerät und Matte")
        self.machine = combo(list(MACHINES), self.on_machine)
        self.mat = combo(list(MATS), self.apply)
        f.addRow("Plotter", self.machine)
        f.addRow("Matte", self.mat)
        f = self.section("Material")
        self.media = combo(list(MEDIA), self.apply)
        self.w, self.h = num(100, 5, 700, 1, slot=self.custom), num(100, 5, 20000, 1, slot=self.custom)
        self.land = check("Querformat", slot=self.apply)
        self.col = ColorButton("#ffffff")
        self.col.picked.connect(lambda c: self.put("color", c))
        self.margin = num(0, 0, 100, 1, slot=lambda v: self.put("margin", v))
        f.addRow("Größe", self.media)
        f.addRow("Breite (mm)", self.w)
        f.addRow("Höhe (mm)", self.h)
        f.addRow(self.land)
        f.addRow("Farbe", self.col)
        f.addRow("Randlinie (mm)", self.margin)
        f = self.section("Drucken und Schneiden")
        self.reg = combo(["Aus", "3 Marken", "4 Marken"], lambda i: self.put("regmarks", (0, 3, 4)[i]))
        self.inset = num(15, 8, 60, 1, slot=lambda v: self.put("reg_inset", v))
        f.addRow("Passermarken", self.reg)
        f.addRow("Randabstand (mm)", self.inset)
        f.addRow(label("Seite zuerst drucken, dann das Blatt auf die Matte legen und schneiden. Vier Marken lesen nur Cameo 5 Alpha und Cameo Pro MK-II.", True))
        f = self.section("Raster und Einrasten")
        c = win.cfg
        f.addRow(check("Raster zeigen", c.get("show_grid", True), lambda v: win.set_cfg("show_grid", v)))
        f.addRow("Rasterweite (mm)", num(c.get("grid", 10), .5, 200, 1, slot=lambda v: win.set_cfg("grid", v)))
        f.addRow(check("Am Raster einrasten", c.get("snap_grid", False), lambda v: win.set_cfg("snap_grid", v)))
        f.addRow(check("An Objekten einrasten", c.get("snap_obj", True), lambda v: win.set_cfg("snap_obj", v)))
        f.addRow(btn("Hilfslinien löschen", self.no_guides))
        f.addRow(label("Hilfslinien aus den Linealen ziehen. Zum Löschen zurückschieben.", True))
        self.use = label("")
        self.add(self.use)
        self.done()

    def put(self, k, v):
        if self.busy:
            return
        self.doc.checkpoint("Seite")
        self.doc.page[k] = v
        self.cv.update()
        self.win.refresh(skip=self)

    def on_machine(self):
        if self.busy:
            return
        n = self.machine.currentText()
        self.busy = True
        w = MACHINES[n]
        self.mat.setCurrentText("8,5 × 12 Zoll (Portrait 4)" if n == "Portrait 4" else "8 × 12 Zoll (Portrait)" if w < 220 else "12 × 12 Zoll (Cameo)" if w < 340
                                else "15 × 15 Zoll (Plus)" if w < 400 else "24 × 24 Zoll (Pro)")
        self.busy = False
        self.apply()

    def apply(self, *_):
        if self.busy:
            return
        self.doc.checkpoint("Seite")
        p = self.doc.page
        p.update(machine=self.machine.currentText(), mat=self.mat.currentText(), media=self.media.currentText(), landscape=self.land.isChecked())
        m = MEDIA[p["media"]]
        if p["media"] == "Wie Matte":
            m = MATS[p["mat"]] or (MACHINES[p["machine"]], 1000)
        if m:
            p["w"], p["h"] = m
        self.sync()
        self.cv.fit()
        self.win.refresh(skip=self)

    def custom(self, *_):
        if self.busy:
            return
        self.doc.checkpoint("Seite")
        self.doc.page.update(w=self.w.value(), h=self.h.value(), media="Benutzerdefiniert")
        self.sync()
        self.cv.update()

    def no_guides(self):
        self.doc.checkpoint("Hilfslinien")
        self.doc.guides = []
        self.cv.update()

    def sync(self):
        self.busy = True
        p = self.doc.page
        self.machine.setCurrentText(p["machine"])
        self.mat.setCurrentText(p["mat"])
        self.media.setCurrentText(p["media"])
        self.w.setValue(p["w"])
        self.h.setValue(p["h"])
        self.land.setChecked(p["landscape"])
        self.col.set(p["color"])
        self.margin.setValue(p["margin"])
        self.reg.setCurrentIndex({0: 0, 3: 1, 4: 2}[p["regmarks"]])
        self.inset.setValue(p["reg_inset"])
        if len(self.doc.items) < 400 and self.isVisible():
            a, h = ops.usage(self.doc)
            self.use.setText(f"Materialnutzung: {a:.0f} % der Seite, belegte Länge {h:.0f} mm")
        self.busy = False


class StylePanel(Base):
    def __init__(self, win):
        super().__init__(win, "Füllung und Linie")
        f = self.section("Füllung")
        self.kind = combo(["Keine", "Farbe", "Verlauf linear", "Verlauf radial", "Muster", "Eigenes Muster …"], self.on_fill)
        self.c1, self.c2 = ColorButton("#d62828"), ColorButton("#fcbf49")
        self.c1.picked.connect(self.on_fill)
        self.c2.picked.connect(self.on_fill)
        self.ang = num(0, -360, 360, 0, slot=self.on_fill)
        self.pat = combo(PATTERNS, self.on_fill)
        self.ps = num(10, .5, 300, 1, slot=self.on_fill)
        self.alpha = QSlider(Qt.Orientation.Horizontal)
        self.alpha.setRange(5, 100)
        self.alpha.setValue(100)
        self.alpha.sliderReleased.connect(lambda: self.edit("Deckkraft", lambda i: setattr(i, "alpha", self.alpha.value() / 100)))
        f.addRow("Art", self.kind)
        f.addRow("Farben", row(self.c1, self.c2))
        f.addRow(self.swatches(lambda c: (self.c1.set(c), self.kind.setCurrentIndex(max(1, self.kind.currentIndex())), self.on_fill())))
        f.addRow("Winkel (°)", self.ang)
        f.addRow("Muster", self.pat)
        f.addRow("Mustergröße (mm)", self.ps)
        f.addRow("Deckkraft", self.alpha)
        f = self.section("Linie")
        self.lc = ColorButton("#d62828")
        self.lc.picked.connect(lambda c: self.edit("Linienfarbe", lambda i: setattr(i, "stroke", c)))
        self.sw = num(.2, 0, 50, 2, .1, slot=lambda v: self.edit("Linienstärke", lambda i: setattr(i, "sw", v)))
        self.dash = combo(["Durchgezogen", "Gestrichelt", "Kurz gestrichelt", "Perforation 3/1", "Perforation 5/0,5", "Punkte"], self.on_dash)
        f.addRow("Farbe", self.lc)
        f.addRow(self.swatches(lambda c: (self.lc.set(c), self.edit("Linienfarbe", lambda i: setattr(i, "stroke", c)))))
        f.addRow("Stärke (mm)", self.sw)
        f.addRow("Strichart", self.dash)
        f.addRow(label("Gestrichelte Linien werden auch gestrichelt geschnitten.", True))
        f = self.section("Beim Schneiden")
        self.cut = combo(["Alle Linien schneiden", "Nur Außenkante", "Nicht schneiden"], lambda k: self.edit("Schnittart", lambda i: setattr(i, "cut", ("cut", "edge", "none")[k])))
        f.addRow(self.cut)
        self.add(btn("Gleiche Linienfarbe auswählen", lambda: win.select_same("stroke")), btn("Gleiche Füllung auswählen", lambda: win.select_same("fill")),
                 btn("Als Vorgabe für neue Formen", self.default))
        self.done()

    DASH = ["", "4 2", "2 1", "3 1", "5 0.5", "0.3 1.2"]

    def swatches(self, slot):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(4)
        for k, c in enumerate(SWATCHES):
            b = QPushButton()
            b.setFixedSize(24, 20)
            b.setStyleSheet(f"background:{c};border:1px solid rgba(100,115,130,.45);border-radius:6px;min-width:0;min-height:0;padding:0")
            b.setToolTip(c)
            b.clicked.connect(lambda _, c=c: slot(c))
            g.addWidget(b, k // 6, k % 6)
        return w

    def on_fill(self, *_):
        if self.busy:
            return
        k = self.kind.currentIndex()
        c, c2 = self.c1.c, self.c2.c
        f = [None, dict(t="solid", c=c), dict(t="lin", c=c, c2=c2, a=self.ang.value()), dict(t="rad", c=c, c2=c2),
             dict(t="pat", name=self.pat.currentText(), c=c, c2=c2, s=self.ps.value()), None][k]
        if k == 5:
            cur = next((i.fill for s in self.cv.sel for i in s.leaves() if i.fill and i.fill.get("png")), None)
            if self.sender() is self.ps and cur:
                f = {**cur, "s": self.ps.value()}
            else:
                p = QFileDialog.getOpenFileName(self, "Musterbild wählen", "", "Bilder (*.png *.jpg *.jpeg)")[0]
                if not p:
                    return
                from PIL import Image
                im = Image.open(p).convert("RGBA")
                im.thumbnail((512, 512))
                f = dict(t="pat", png=base64.b64encode(trace.to_png(im)).decode(), s=self.ps.value(), c="#cccccc")
        self.edit("Füllung", lambda i: setattr(i, "fill", dict(f) if f else None))

    def on_dash(self, k):
        self.edit("Strichart", lambda i: setattr(i, "dash", self.DASH[k]))

    def default(self):
        if self.cv.sel:
            self.win.set_cfg("style", next(self.cv.sel[0].leaves()).style())
            self.win.say("Neue Formen erhalten jetzt dieses Aussehen.")

    def sync(self):
        s = self.cv.sel
        if not s:
            return
        i = next(s[0].leaves())
        self.busy = True
        f = i.fill
        self.kind.setCurrentIndex(0 if not f else {"solid": 1, "lin": 2, "rad": 3}.get(f["t"], 5 if f.get("png") else 4))
        if f:
            self.c1.set(f.get("c", "#000000"))
            self.c2.set(f.get("c2", self.c2.c))
            self.ang.setValue(int(f.get("a", 0)))
            self.ps.setValue(f.get("s", 10))
            if f.get("name"):
                self.pat.setCurrentText(f["name"])
        self.alpha.setValue(int(i.alpha * 100))
        self.lc.set(i.stroke)
        self.sw.setValue(i.sw)
        self.dash.setCurrentIndex(self.DASH.index(i.dash) if i.dash in self.DASH else 1)
        self.cut.setCurrentIndex(("cut", "edge", "none").index(s[0].cut))
        self.busy = False


class TextPanel(Base):
    def __init__(self, win):
        super().__init__(win, "Text")
        self.t = QPlainTextEdit()
        self.t.setFixedHeight(84)
        self.t.setPlaceholderText("Text eingeben")
        self._typing = QTimer(self, singleShot=True, interval=1200)
        self.t.textChanged.connect(self.on_text)
        self.add(self.t)
        f = self.section("Schrift")
        self.fam = Combo()
        self.fam.setEditable(True)
        self.fam.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.fam.setMaxVisibleItems(18)
        self.load_fonts()
        self.fam.activated.connect(lambda *_: self.put("family", self.fam.currentText()))
        self.size = num(72, 2, 5000, 1, 2, slot=lambda v: self.put("size", v))
        self.b, self.i = check("Fett", slot=lambda v: self.put("bold", v)), check("Kursiv", slot=lambda v: self.put("italic", v))
        self.al = combo(["Links", "Mitte", "Rechts"], lambda k: self.put("align", "lcr"[k]))
        self.sp = num(0, -100, 500, 2, .1, slot=lambda v: self.put("spacing", v))
        self.ln = num(100, 10, 500, 0, slot=lambda v: self.put("line", v))
        f.addRow(self.fam)
        f.addRow(label("Schriften mit „Strich:“ bestehen aus einer einzigen Linie, ideal für Stifte.", True))
        f.addRow("Größe (pt)", self.size)
        f.addRow(row(self.b, self.i))
        f.addRow("Ausrichtung", self.al)
        f.addRow("Zeichenabstand (mm)", self.sp)
        f.addRow("Zeilenabstand (%)", self.ln)
        f.addRow(btn("Zeichentabelle …", self.glyphs))
        f.addRow(btn("Schriftdatei laden …", self.load_font))
        f = self.section("Text auf Pfad")
        self.sh = num(0, -5000, 5000, 1, slot=lambda v: self.put("shift", v))
        self.gap = num(0, -200, 200, 1, .5, slot=lambda v: self.put("gap", v))
        self.fl = check("Seite wechseln", slot=lambda v: self.put("flip", v))
        f.addRow(btn("An gewählten Pfad binden", self.bind, tip="Text und Pfad zusammen auswählen"))
        f.addRow("Verschieben (mm)", self.sh)
        f.addRow("Abstand (mm)", self.gap)
        f.addRow(self.fl)
        f.addRow(btn("Vom Pfad lösen", lambda: self.put("path", None)))
        f = self.section("Eigene Schrift bauen")
        f.addRow(label("Form auswählen, Zeichen zuweisen, am Ende als TTF speichern.", True))
        self.ch = QLineEdit()
        self.ch.setMaxLength(1)
        self.ch.setFixedWidth(40)
        f.addRow(row("Zeichen", self.ch, btn("Zuweisen", self.assign), stretch=True))
        self.have = label("", True)
        f.addRow(self.have)
        f.addRow(btn("Als TTF speichern …", self.save_font))
        self.done()

    def load_fonts(self):
        cur = self.fam.currentText()
        self.fam.clear()
        self.fam.addItems(list(LINE_FONTS) + QFontDatabase.families())
        if cur:
            self.fam.setCurrentText(cur)

    def texts(self):
        return [q for i in self.cv.sel for q in i.leaves() if q.kind == "text"]

    def put(self, k, v):
        if self.busy:
            return
        ts = self.texts()
        if not ts:
            return
        self.doc.checkpoint("Text")
        for t in ts:
            t.data = {**t.data, k: v}
        if k == "family":
            self.win.set_cfg("family", v)
        self.cv.update()
        self.win.refresh(skip=self)

    def on_text(self):
        if self.busy:
            return
        ts = self.texts()
        if not ts:
            return
        if not self._typing.isActive():     # ein Rückgängig-Schritt je Tipppause
            self.doc.checkpoint("Text")
        self._typing.start()
        s = self.t.toPlainText()
        for t in ts[:1]:
            t.data = {**t.data, "text": s}
            t.name = s[:30].replace("\n", " ") or "Text"
        self.cv.update()

    def bind(self):
        ts = self.texts()
        p = next((i for i in self.cv.sel if i.kind == "path"), None)
        if not ts or not p:
            self.win.say("Bitte Text und Pfad zusammen auswählen.")
            return
        self.doc.checkpoint("Text auf Pfad")
        s = max(p.subs(), key=lambda s: s.length())
        ts[0].data = {**ts[0].data, "path": s.to_list(), "text": ts[0].data["text"].replace("\n", " ")}
        ts[0].m = G.ID
        self.cv.update()

    def glyphs(self):
        d = QDialog(self)
        d.setWindowTitle("Zeichentabelle: " + self.fam.currentText())
        d.resize(620, 520)
        v = QVBoxLayout(d)
        v.addWidget(label("Klick fügt das Zeichen in den Text ein. Sonderformen vieler Zierschriften liegen am Ende der Liste.", True))
        L = QListWidget()
        L.setViewMode(QListWidget.ViewMode.IconMode)
        L.setResizeMode(QListWidget.ResizeMode.Adjust)
        L.setGridSize(QSize(52, 52))
        q = QFont(self.fam.currentText(), 20)
        raw = QRawFont.fromFont(q)
        for lo, hi in ((0x21, 0x250), (0x370, 0x530), (0x1E00, 0x1F00), (0x2010, 0x2800), (0xE000, 0xF900), (0xFB00, 0xFB07)):
            for c in range(lo, hi):
                if raw.supportsCharacter(c):
                    it = QListWidgetItem(chr(c))
                    it.setFont(q)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    it.setToolTip(f"U+{c:04X}")
                    L.addItem(it)
        L.itemClicked.connect(lambda it: self.t.insertPlainText(it.text()))
        v.addWidget(L)
        d.show()

    def load_font(self):
        for p in QFileDialog.getOpenFileNames(self, "Schrift laden", "", "Schriften (*.ttf *.otf)")[0]:
            i = QFontDatabase.addApplicationFont(p)
            fams = QFontDatabase.applicationFontFamilies(i)
            if fams:
                self.load_fonts()
                self.fam.setCurrentText(fams[0])
                self.put("family", fams[0])
                self.win.set_cfg("fonts", sorted({*self.win.cfg.get("fonts", []), p}))
            else:
                self.win.say("Diese Schriftdatei ist nicht lesbar.")

    def assign(self):
        c = self.ch.text()
        s = [q for i in self.cv.sel for q in i.subs() if q.closed]
        if not c or not s:
            self.win.say("Bitte ein Zeichen eintragen und eine geschlossene Form auswählen.")
            return
        self.doc.checkpoint("Zeichen zuweisen")
        b = G.bbox(s)
        # Grundlinie = Unterkante der Form; für Unterlängen „0 mm“-Linie über Hilfslinie h
        base = next((v for k, v in self.doc.guides if k == "h" and b[1] < v <= b[3] + 1), b[3])
        self.doc.glyphs[c] = G.subs_transform(s, G.translate(-b[0], -base))
        self.sync()

    def save_font(self):
        if not self.doc.glyphs:
            self.win.say("Es sind noch keine Zeichen zugewiesen.")
            return
        n, ok = QInputDialog.getText(self, "Eigene Schrift", "Name der Schrift:", text="Meine Schrift")
        if not ok or not n:
            return
        p = QFileDialog.getSaveFileName(self, "Schrift speichern", n.replace(" ", "") + ".ttf", "TrueType (*.ttf)")[0]
        if p:
            caps = [G.bbox(s) for c, s in self.doc.glyphs.items() if c.isupper()] or [G.bbox(s) for s in self.doc.glyphs.values()]
            export_font(self.doc.glyphs, p, n, max(b[3] - b[1] for b in caps))
            self.win.say("Schrift gespeichert.")

    def sync(self):
        self.busy = True
        ts = self.texts()
        self.t.setEnabled(bool(ts))
        if ts:
            d = {**DEFAULT, **ts[0].data}
            if self.t.toPlainText() != d["text"]:
                self.t.setPlainText(d["text"])
            self.fam.setCurrentText(d["family"])
            self.size.setValue(d["size"])
            self.b.setChecked(d["bold"])
            self.i.setChecked(d["italic"])
            self.al.setCurrentIndex("lcr".index(d["align"]))
            self.sp.setValue(d["spacing"])
            self.ln.setValue(int(d["line"]))
            self.sh.setValue(d["shift"])
            self.gap.setValue(d["gap"])
            self.fl.setChecked(d["flip"])
        else:
            self.t.setPlainText("")
        g = "".join(sorted(self.doc.glyphs))
        self.have.setText("Zugewiesen: " + (g or "noch nichts"))
        self.busy = False


class ArrangePanel(Base):
    def __init__(self, win):
        super().__init__(win, "Anordnen")
        f = self.section("Lage und Größe")
        self.n = [num(0, -1e4, 1e4, 2, slot=lambda _, k=k: self.on_geo(k)) for k in range(4)]
        self.lock = check("Seitenverhältnis behalten", True)
        for t, w in zip(("Links (mm)", "Oben (mm)", "Breite (mm)", "Höhe (mm)"), self.n):
            f.addRow(t, w)
        f.addRow(self.lock)
        self.pc = num(100, 1, 5000, 1)
        f.addRow("Skalieren (%)", row(self.pc, btn("OK", self.scale, tip="Ändert die Größe um diesen Prozentwert.")))
        self.rot = num(45, -360, 360, 1)
        f.addRow("Drehen (°)", row(self.rot, btn("OK", self.rotate, tip="Dreht die Auswahl gegen den Uhrzeigersinn.")))
        self.shx = num(15, -80, 80, 1)
        f.addRow("Neigen (°)", row(self.shx, btn("OK", self.shear, tip="Stellt die Auswahl schräg.")))
        d = win.do
        f.addRow(row(tile("fliph", "Waagrecht", lambda: d("fliph"), "Spiegelt die Auswahl von links nach rechts."), tile("flipv", "Senkrecht", lambda: d("flipv"), "Spiegelt die Auswahl von oben nach unten.")))
        f = self.section("Ausrichten")
        al = lambda k, t, x: tile("al_" + k, t, lambda: win.align(k), x, small=True)
        f.addRow(row(al("l", "Links ausrichten", "Linke Kanten auf eine Linie."), al("c", "Waagrecht mittig", "Mitten übereinander."), al("r", "Rechts ausrichten", "Rechte Kanten auf eine Linie."),
                     al("dh", "Waagrecht verteilen", "Gleiche Abstände nebeneinander, ab drei Objekten.")))
        f.addRow(row(al("t", "Oben ausrichten", "Obere Kanten auf eine Linie."), al("m", "Senkrecht mittig", "Mitten nebeneinander."), al("b", "Unten ausrichten", "Untere Kanten auf eine Linie."),
                     al("dv", "Senkrecht verteilen", "Gleiche Abstände untereinander, ab drei Objekten.")))
        f.addRow(btn("Auf der Seite zentrieren", lambda: win.align("page")))
        f = self.section("Reihenfolge und Verbund")
        f.addRow(row(tile("front", "Vorn", lambda: d("front"), "Auswahl vor alle anderen Objekte legen."), tile("back", "Hinten", lambda: d("back"), "Auswahl hinter alle anderen Objekte legen."),
                     tile("compound", "Verbund", lambda: d("compound"), "Fasst Formen zu einem Pfad zusammen, innen liegende werden Löcher.", "Strg+K")))
        f.addRow(row(tile("group", "Gruppe", lambda: d("group"), "Mehrere Objekte zu einem zusammenfassen.", "Strg+G"), tile("ungroup", "Auflösen", lambda: d("ungroup"), "Gruppe wieder trennen."),
                     tile("release", "Lösen", lambda: d("release"), "Trennt einen Verbundpfad in einzelne Formen.")))
        f = self.section("Verschachteln")
        self.gap, self.rn = num(2, 0, 50, 1), combo(["Nicht drehen", "180°", "90°", "45°", "22,5°"], cur=2)
        f.addRow("Abstand (mm)", self.gap)
        f.addRow("Drehung", self.rn)
        f.addRow(btn("Platz sparend anordnen", lambda: win.nest(self.gap.value(), (1, 2, 4, 8, 16)[self.rn.currentIndex()]), True))
        f.addRow(label("Ordnet die Auswahl oder alle Objekte an. Was nicht mehr passt, kommt auf weitere Bögen rechts neben der Seite.", True))
        self.done()

    def _m(self, name, make):
        b = self.cv.sel_box()
        if self.busy or not b:
            return
        self.doc.checkpoint(name)
        m = make(b)
        for i in self.cv.sel:
            i.transform(m)
        self.cv.update()
        self.win.refresh()

    def on_geo(self, k):
        v = self.n[k].value()

        def make(b):
            if k == 0:
                return G.translate(v - b[0], 0)
            if k == 1:
                return G.translate(0, v - b[1])
            o = b[k] - b[k - 2]
            if o < 1e-6 or v <= 0:
                return G.ID
            s = v / o
            both = self.lock.isChecked()
            return G.scale(s if k == 2 or both else 1, s if k == 3 or both else 1, b[0], b[1])
        self._m("Größe", make)

    def scale(self):
        s = self.pc.value() / 100
        self._m("Skalieren", lambda b: G.scale(s, s, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def rotate(self):
        self._m("Drehen", lambda b: G.rotate(-self.rot.value(), (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def shear(self):
        self._m("Neigen", lambda b: G.shear(-self.shx.value(), 0, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def sync(self):
        self.busy = True
        b = self.cv.sel_box() if self.cv.sel else None
        for w in self.n:
            w.setEnabled(bool(b))
        if b:
            for w, v in zip(self.n, (b[0], b[1], b[2] - b[0], b[3] - b[1])):
                w.setValue(v)
        self.busy = False


class ModifyPanel(Base):
    def __init__(self, win):
        super().__init__(win, "Formen verändern")
        d = win.do
        f = self.section("Formen verrechnen")
        for q in ((("weld", "Verschweißen", "Verbindet alle Formen zu einer."), ("subtract", "Abziehen", "Stanzt die oberen Formen aus der untersten aus."), ("intersect", "Schnittmenge", "Behält nur die gemeinsame Fläche.")),
                  (("crop", "Zuschneiden", "Behält nur Bereiche, in denen sich Formen überlappen."), ("divide", "Zerteilen", "Zerlegt alles in seine Teilflächen."), ("subtract_all", "Alle abziehen", "Jede Form stanzt alles darunter aus."))):
            f.addRow(row(*(tile(n, t, lambda n=n: d(n), x) for n, t, x in q)))
        f = self.section("Umwandeln")
        f.addRow(btn("In Pfad umwandeln", lambda: d("topath")))
        f.addRow(btn("Getrennte Teile auseinandernehmen", lambda: d("split")))
        f.addRow(btn("Linienstärke in Fläche umwandeln", lambda: d("stroke2path")))
        f.addRow(btn("Offene Linien verbinden", lambda: d("join")))
        f.addRow(btn("Bild mit Form freistellen", lambda: d("cropimage"), tip="Bild und Form auswählen"))
        f = self.section("Punkte bearbeiten")
        n = lambda o: self.cv.node_op(o)
        for q in ((("corner", "Ecke", "Macht aus dem Punkt eine spitze Ecke."), ("smooth", "Glatt", "Führt die Linie rund durch den Punkt."), ("straight", "Gerade", "Macht das folgende Linienstück gerade.")),
                  (("add", "Punkt +", "Setzt einen Punkt in die Mitte des folgenden Stücks."), ("delete", "Löschen", "Entfernt die gewählten Punkte."), ("break", "Auftrennen", "Trennt die Linie an diesem Punkt."))):
            f.addRow(row(*(tile("n_" + o, t, lambda o=o: n(o), x) for o, t, x in q)))
        f.addRow(btn("Pfad öffnen oder schließen", lambda: n("close")))
        f.addRow(label("Werkzeug „Punkte“ wählen. Doppelklick auf eine Linie setzt einen neuen Punkt, Umschalt bricht verbundene Griffe.", True))
        self.flex = self.section("Flexform")
        self.fw = None
        f = self.section("Radierer")
        f.addRow("Breite (mm)", num(win.cfg.get("eraser", 5), .2, 100, 1, slot=lambda v: win.set_cfg("eraser", v)))
        self.done()

    def sync(self):
        s = self.cv.sel
        i = s[0] if len(s) == 1 else None
        key = (i.uid, i.data.get("flex")) if i and i.data.get("flex") else None
        if key == self.fw:
            return
        self.fw = key
        while self.flex.rowCount():
            self.flex.removeRow(0)
        if not key:
            self.flex.addRow(label("Eine frisch gezeichnete Form auswählen, um Zacken, Rundung oder Tiefe zu ändern.", True))
            return
        kind = i.data["flex"]
        for k, (st, lo, hi, t) in E.FLEX[kind][1].items():
            whole = isinstance(st, int) and hi > 2 or t in ("Ecken", "Zacken", "Zähne", "Blätter")
            self.flex.addRow(t, num(i.data["p"].get(k, st), lo, hi, 0 if whole else 2, .05 if hi <= 2 else 5, slot=lambda v, k=k: self.on_flex(k, v)))
        if not E.FLEX[kind][1]:
            self.flex.addRow(label(kind + " hat keine Einstellungen.", True))

    def on_flex(self, k, v):
        i = self.cv.sel[0] if self.cv.sel else None
        if not i or "flex" not in i.data:
            return
        self.doc.checkpoint("Flexform")
        i.data = {**i.data, "p": {**i.data["p"], k: v}}
        i.set_subs(E.flex_subs(i.data["flex"], i.data["p"], i.data["box"]))
        self.cv.update()


class EffectsPanel(Base):
    def __init__(self, win):
        super().__init__(win, "Effekte")
        self.pick = QListWidget()
        self.pick.setObjectName("fx")
        self.pick.setViewMode(QListWidget.ViewMode.IconMode)
        self.pick.setMovement(QListWidget.Movement.Static)
        self.pick.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.pick.setIconSize(QSize(30, 30))
        self.pick.setGridSize(QSize(80, 66))
        self.pick.setWordWrap(True)
        self.pick.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for n, (d, _, _) in ops.EFFECTS.items():
            it = QListWidgetItem(icons.icon(n), n)
            it.setData(Qt.ItemDataRole.UserRole, n)
            it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            it.setData(Qt.ItemDataRole.UserRole + 9, [n, d + ".", ""])
            self.pick.addItem(it)
        self.pick.setFixedHeight(66 * 5 + 6)
        self.pick.currentItemChanged.connect(lambda i, _: i and self.choose(i.data(Qt.ItemDataRole.UserRole)))
        self.desc = label("", True)
        self.host = QWidget()
        self.hl = QVBoxLayout(self.host)
        self.hl.setContentsMargins(0, 0, 0, 0)
        self.live = check("Vorschau", True, self.later)
        self.ok = btn("Anwenden", self.apply, True)
        self.info = label("", True)
        self.add(self.pick, self.desc, self.host, self.live, self.ok, self.info)
        self.form, self.saved = None, {}
        self.timer = QTimer(self, singleShot=True, interval=180, timeout=self.preview)
        self.done()
        self.pick.setCurrentRow(0)

    def retheme(self):
        for k in range(self.pick.count()):
            it = self.pick.item(k)
            it.setIcon(icons.icon(it.data(Qt.ItemDataRole.UserRole)))

    def choose(self, n):
        if self.form:
            self.saved[self.name] = self.form.values()
            self.form.deleteLater()
        self.name = n
        self.desc.setText(ops.EFFECTS[n][0])
        self.form = ParamForm(ops.EFFECTS[n][1], self.saved.get(n))
        self.form.changed.connect(self.later)
        self.hl.addWidget(self.form)
        self.later()

    def later(self, *_):
        if hasattr(self, "timer"):
            self.timer.start()

    def compute(self):
        s = [i for i in self.cv.sel if i.kind != "image" or self.name in ("Puzzle", "Matrixkopie", "Kreiskopie", "Spiegelkopie", "Kopien auf Pfad")]
        if not s:
            raise ValueError("Bitte zuerst eine Form oder einen Text auswählen.")
        return s, ops.EFFECTS[self.name][2](self.doc, s, self.form.values())

    def preview(self):
        self.cv.preview = []
        self.info.setText("")
        if self.isVisible() and self.live.isChecked() and self.cv.sel:
            try:
                s, (out, rep) = self.compute()
                self.cv.preview = [to_qpath(i.subs()) for i in out[:600]]
                if not out:
                    self.info.setText("Mit diesen Werten bleibt nichts übrig.")
                elif self.name == "Strass":
                    self.info.setText(f"{sum(len(i.subs()) for i in out if i.role == 'stone')} Steine")
            except Exception as e:
                self.info.setText(str(e) if isinstance(e, (ValueError, OSError)) else f"Nicht möglich: {e}")
        self.cv.update()

    def apply(self):
        try:
            s, (out, rep) = self.compute()
        except Exception as e:
            self.info.setText(str(e))
            return
        self.cv.preview = []
        if out:
            self.win.replace(s, out, rep, self.name)
        self.cv.preview = []
        self.timer.stop()
        self.cv.update()

    def sync(self):
        self.later()


class TracePanel(Base):
    MODES = ["Schwarz-Weiß", "Nach Farben", "Eine Farbe", "Transparenz (Umriss)"]

    def __init__(self, win):
        super().__init__(win, "Nachzeichnen")
        self.add(label("Bild auswählen, Vorschau einstellen, nachzeichnen.", True))
        f = self.section("Erkennung")
        self.mode = combo(self.MODES, self.later)
        self.th = self.sl(1, 255, 128)
        self.hp = self.sl(0, 120, 0)
        self.lp = self.sl(0, 20, 0)
        self.nc = num(5, 2, 32, 0, slot=self.later)
        self.col = ColorButton("#000000")
        self.col.picked.connect(self.later)
        self.tol = self.sl(2, 200, 50)
        self.inv = check("Umkehren", slot=self.later)
        self.turd = num(10, 0, 5000, 0, slot=self.later)
        self.sm = self.sl(0, 13, 10)
        self.outer = check("Nur Außenkante", slot=self.later)
        self.stack = check("Farben lückenlos übereinander", slot=self.later)
        self.bg = check("Hintergrund weglassen", True, self.later)
        for t, w in (("Verfahren", self.mode), ("Schwelle", self.th), ("Beleuchtung ausgleichen", self.hp), ("Rauschen glätten", self.lp), ("Farben", self.nc), ("Farbe", self.col),
                     ("Farbtoleranz", self.tol), ("Flecken bis (px)", self.turd), ("Kurvenglätte", self.sm)):
            f.addRow(t, w)
        for w in (self.inv, self.outer, self.stack, self.bg):
            f.addRow(w)
        self.info = label("", True)
        self.add(self.info, btn("Nachzeichnen", lambda: self.apply(False), True), btn("Nachzeichnen und freistellen", lambda: self.apply(True)))
        f = self.section("Bild bearbeiten")
        self.br, self.co, self.sa = self.sl(10, 200, 100, False), self.sl(10, 250, 100, False), self.sl(0, 250, 100, False)
        self.fx = combo(["Keiner", "Graustufen", "Sepia", "Negativ", "Poster", "Schärfen", "Weichzeichnen"])
        for t, w in (("Helligkeit", self.br), ("Kontrast", self.co), ("Sättigung", self.sa), ("Filter", self.fx)):
            f.addRow(t, w)
        f.addRow(btn("Auf Bild anwenden", self.adjust))
        f = self.section("Foto der Matte")
        f.addRow(label("Lädt ein Foto deiner Matte mit aufgelegtem Material und entzerrt es über die vier Ecken der Schneidfläche.", True))
        f.addRow(btn("Mattenfoto laden …", self.pix))
        self.timer = QTimer(self, singleShot=True, interval=250, timeout=self.preview)
        self.done()

    def sl(self, lo, hi, v, live=True):
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setValue(v)
        s.valueChanged.connect(lambda v: s.setToolTip(str(v)))
        if live:
            s.valueChanged.connect(self.later)
        return s

    def later(self, *_):
        if hasattr(self, "timer"):
            self.timer.start()

    def image(self):
        return next((q for i in self.cv.sel for q in i.leaves() if q.kind == "image"), None)

    def compute(self, small=False):
        it = self.image()
        im = trace.open_png(it.png)
        k = 1.0
        if small and max(im.size) > 1200:
            k = max(im.size) / 1200
            im = im.resize((round(im.width / k), round(im.height / k)))
        turd = self.turd.value() / k / k
        sm = self.sm.value() / 10
        m = self.mode.currentIndex()
        if m == 1:
            res = trace.color_layers(im, self.nc.value(), turd, sm, self.bg.isChecked(), self.stack.isChecked())
        else:
            if m == 0:
                mask = trace.mask_threshold(im, self.th.value(), self.hp.value() / k, self.lp.value() / k / 2, self.inv.isChecked())
            elif m == 2:
                c = self.col.c
                mask = trace.color_mask(im, [int(c[i:i + 2], 16) for i in (1, 3, 5)], self.tol.value())
                mask = ~mask if self.inv.isChecked() else mask
            else:
                mask = trace.mask_threshold(im, alpha=True, invert=self.inv.isChecked())
            s = trace.potrace(mask, turd, sm)
            res = [("#000000", s)] if s else []
        if self.outer.isChecked():
            res = [(c, trace.outer_only(s)) for c, s in res]
        M = G.mul(it.m, G.scale(it.size[0] / im.width, it.size[1] / im.height))
        return it, [(c, G.subs_transform(s, M)) for c, s in res]

    def preview(self):
        self.cv.preview = []
        self.info.setText("")
        if self.isVisible():
            if not self.image():
                self.info.setText("Kein Bild ausgewählt.")
            else:
                try:
                    _, res = self.compute(True)
                    self.cv.preview = [to_qpath(s) for _, s in res]
                    self.info.setText(f"{sum(len(s) for _, s in res)} Pfade")
                except Exception as e:
                    self.info.setText(str(e))
        self.cv.update()

    def apply(self, cut):
        if not self.image():
            self.info.setText("Kein Bild ausgewählt.")
            return
        try:
            it, res = self.compute()
        except Exception as e:
            self.info.setText(str(e))
            return
        if not res:
            self.info.setText("Nichts erkannt. Schwelle oder Verfahren ändern.")
            return
        colr = self.mode.currentIndex() == 1
        out = [Item("path", s, name=f"Farbe {c}" if colr else "Nachzeichnung", stroke=c if colr else "#d62828", fill={"t": "solid", "c": c} if colr else None, layer=it.layer) for c, s in res]
        out = [group(out, name="Farben", layer=it.layer)] if len(out) > 1 else out
        rep = []
        if cut:
            im = trace.crop(trace.open_png(it.png), G.subs_transform([q for _, s in res for q in s], G.inv(it.m)))
            n = Item("image", png=trace.to_png(im), size=it.size, m=it.m, layer=it.layer, cut="none", name="Freigestellt")
            rep, out = [it], [n, *out]
        self.win.replace(rep, out, bool(rep), "Nachzeichnen")
        self.timer.stop()
        self.cv.preview = []
        self.cv.update()

    def adjust(self):
        it = self.image()
        if not it:
            return
        self.doc.checkpoint("Bild bearbeiten")
        it.png = trace.to_png(trace.adjust(trace.open_png(it.png), self.br.value() / 100, self.co.value() / 100, self.sa.value() / 100, self.fx.currentText()))
        for s in (self.br, self.co, self.sa):
            s.setValue(100)
        self.fx.setCurrentIndex(0)
        self.cv.update()

    def pix(self):
        p = QFileDialog.getOpenFileName(self, "Mattenfoto", "", "Bilder (*.png *.jpg *.jpeg *.webp *.tif)")[0]
        if p:
            d = CornerDialog(self, p, self.doc.page["mat"])
            if d.exec():
                w, h = MATS[d.mat.currentText()]
                im = trace.rectify(d.im, d.corners(), w, h)
                self.doc.checkpoint("Mattenfoto")
                it = Item("image", png=trace.to_png(im), size=im.size, m=(w / im.width, 0, 0, h / im.height, 0, 0), cut="none", name="Mattenfoto", locked=True)
                self.doc.items.insert(0, it)
                self.cv.set_sel([])
                self.win.say("Mattenfoto liegt gesperrt im Hintergrund. Über „Ebenen“ entsperren oder löschen.")

    def sync(self):
        self.later()


class CornerDialog(QDialog):
    """Vier Ecken der Schneidfläche im Foto setzen."""

    def __init__(self, parent, path, mat):
        super().__init__(parent)
        from PIL import Image, ImageOps
        from PyQt6.QtCore import QPointF
        self.setWindowTitle("Ecken der Schneidfläche markieren")
        self.im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
        self.k = min(860 / self.im.width, 560 / self.im.height)
        w, h = int(self.im.width * self.k), int(self.im.height * self.k)
        self.px = QPixmap()
        self.px.loadFromData(trace.to_png(self.im.resize((w, h))))
        self.P = [QPointF(w * a, h * b) for a, b in ((.1, .1), (.9, .1), (.9, .9), (.1, .9))]
        outer = self

        class View(QWidget):
            cur = None

            def paintEvent(s, e):
                from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
                p = QPainter(s)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.drawPixmap(0, 0, outer.px)
                p.setPen(QPen(QColor("#e0008a"), 2))
                p.drawPolygon(QPolygonF(outer.P))
                p.setBrush(QColor("white"))
                for i, q in enumerate(outer.P):
                    p.drawEllipse(q, 9, 9)
                    p.drawText(int(q.x()) - 4, int(q.y()) + 5, str(i + 1))

            def mousePressEvent(s, e):
                d = [(q - e.position()).manhattanLength() for q in outer.P]
                s.cur = d.index(min(d))
                outer.P[s.cur] = e.position()
                s.update()

            def mouseMoveEvent(s, e):
                if s.cur is not None:
                    outer.P[s.cur] = e.position()
                    s.update()
        v = QVBoxLayout(self)
        v.addWidget(label("Die Punkte 1 bis 4 auf die Ecken der bedruckten Schneidfläche ziehen: oben links, oben rechts, unten rechts, unten links."))
        c = View()
        c.setFixedSize(w, h)
        v.addWidget(c)
        ms = [m for m in MATS if MATS[m]]
        self.mat = combo(ms, cur=ms.index(mat) if mat in ms else 0)
        v.addWidget(row("Matte", self.mat, btn("Übernehmen", self.accept, True), btn("Abbrechen", self.reject)))

    def corners(self):
        return [(p.x() / self.k, p.y() / self.k) for p in self.P]


class LayersPanel(Base):
    def __init__(self, win):
        super().__init__(win, "Ebenen und Objekte")
        self.L = QListWidget()
        self.L.setFixedHeight(130)
        self.L.currentRowChanged.connect(self.on_layer)
        self.L.itemChanged.connect(self.on_vis)
        self.L.itemDoubleClicked.connect(self.rename)
        self.add(self.L)
        self.add(row(btn("Neu", self.new), btn("Löschen", self.rm), tile("up", "Ebene nach oben", lambda: self.move(1), "Legt die Ebene weiter nach vorn.", small=True), tile("down", "Ebene nach unten", lambda: self.move(-1), "Legt die Ebene weiter nach hinten.", small=True)))
        self.add(row(btn("Sperren", self.lock), btn("Auswahl hierher", self.put)))
        self.add(label("Häkchen: sichtbar. Doppelklick: umbenennen. Oben liegt vorn.", True))
        self.O = QListWidget()
        self.O.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.O.setMinimumHeight(230)
        self.O.itemSelectionChanged.connect(self.on_obj)
        self.O.itemDoubleClicked.connect(self.rename_obj)
        self.add(self.O)
        self.add(row(btn("Objekt sperren", lambda: win.do("lock")), btn("Alles entsperren", lambda: win.do("unlock"))))
        self.done()

    def idx(self):
        return len(self.doc.layers) - 1 - max(0, self.L.currentRow())

    def _do(self, name, fn):
        self.doc.checkpoint(name)
        fn()
        self.cv.update()
        self.sync()

    def on_layer(self, r):
        if not self.busy and r >= 0:
            self.doc.layer = self.idx()

    def on_vis(self, it):
        if not self.busy:
            i = len(self.doc.layers) - 1 - self.L.row(it)
            self._do("Sichtbarkeit", lambda: self.doc.layers[i].update(visible=it.checkState() == Qt.CheckState.Checked))

    def rename(self, *_):
        i = self.idx()
        n, ok = QInputDialog.getText(self, "Ebene", "Name:", text=self.doc.layers[i]["name"])
        if ok and n:
            self._do("Umbenennen", lambda: self.doc.layers[i].update(name=n))

    def rename_obj(self, it):
        o = it.data(Qt.ItemDataRole.UserRole)
        n, ok = QInputDialog.getText(self, "Objekt", "Name:", text=o.name)
        if ok and n:
            self._do("Umbenennen", lambda: setattr(o, "name", n))

    def new(self):
        def f():
            self.doc.layers.append(dict(name=f"Ebene {len(self.doc.layers) + 1}", visible=True, locked=False, color="#1d4ed8"))
            self.doc.layer = len(self.doc.layers) - 1
        self._do("Neue Ebene", f)

    def rm(self):
        i = self.idx()
        if len(self.doc.layers) < 2:
            return
        n = sum(o.layer == i for o in self.doc.items)
        if n and QMessageBox.question(self, "Ebene löschen", f"Mit der Ebene werden {n} Objekte gelöscht. Fortfahren?") != QMessageBox.StandardButton.Yes:
            return

        def f():
            self.doc.items = [o for o in self.doc.items if o.layer != i]
            for o in self.doc.items:
                o.layer -= o.layer > i
            self.doc.layers.pop(i)
            self.doc.layer = min(self.doc.layer, len(self.doc.layers) - 1)
            self.cv.sel = []
        self._do("Ebene löschen", f)

    def move(self, d):
        i, j = self.idx(), self.idx() + d
        if not 0 <= j < len(self.doc.layers):
            return

        def f():
            L = self.doc.layers
            L[i], L[j] = L[j], L[i]
            for o in self.doc.items:
                o.layer = j if o.layer == i else i if o.layer == j else o.layer
            self.doc.layer = j
        self._do("Ebene verschieben", f)

    def lock(self):
        L = self.doc.layers[self.idx()]
        self._do("Sperren", lambda: L.update(locked=not L["locked"]))

    def put(self):
        i = self.idx()
        self._do("Ebene wechseln", lambda: [setattr(o, "layer", i) for o in self.cv.sel])

    def on_obj(self):
        if not self.busy:
            self.busy = True
            self.cv.set_sel([i.data(Qt.ItemDataRole.UserRole) for i in self.O.selectedItems()])
            self.busy = False

    def sync(self):
        if self.busy:
            return
        self.busy = True
        self.L.clear()
        for i in reversed(range(len(self.doc.layers))):
            l = self.doc.layers[i]
            it = QListWidgetItem(l["name"] + ("  🔒" if l["locked"] else ""))
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if l["visible"] else Qt.CheckState.Unchecked)
            self.L.addItem(it)
        self.L.setCurrentRow(len(self.doc.layers) - 1 - self.doc.layer)
        self.O.clear()
        for o in list(reversed(self.doc.items))[:1000]:
            it = QListWidgetItem(o.name + ("  🔒" if o.locked else ""))
            it.setData(Qt.ItemDataRole.UserRole, o)
            self.O.addItem(it)
            it.setSelected(o in self.cv.sel)
        self.busy = False


class LibraryPanel(Base):
    def __init__(self, win):
        super().__init__(win, "Bibliothek")
        self.dir = os.path.join(win.data_dir, "bibliothek")
        os.makedirs(self.dir, exist_ok=True)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Suchen")
        self.q.textChanged.connect(self.reload)
        self.folder = combo(["Alle"], self.reload)
        self.L = QListWidget()
        self.L.setViewMode(QListWidget.ViewMode.IconMode)
        self.L.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.L.setMovement(QListWidget.Movement.Static)
        self.L.setIconSize(QSize(72, 72))
        self.L.setGridSize(QSize(92, 104))
        self.L.setMinimumHeight(360)
        self.L.itemDoubleClicked.connect(self.insert)
        self.add(row(self.folder, btn("Neuer Ordner", self.mk)), self.q, self.L, btn("Auswahl in Bibliothek legen", self.store, True), btn("Eintrag löschen", self.rm),
                 label("Doppelklick setzt den Entwurf auf die Seite.", True))
        self.loaded = False
        self.done()

    def sync(self):
        if self.isVisible() and not self.loaded:
            self.loaded = True
            self.folders()

    def folders(self, cur=None):
        self.folder.blockSignals(True)
        self.folder.clear()
        self.folder.addItems(["Alle"] + sorted(d for d in os.listdir(self.dir) if os.path.isdir(os.path.join(self.dir, d))))
        if cur:
            self.folder.setCurrentText(cur)
        self.folder.blockSignals(False)
        self.reload()

    def reload(self, *_):
        self.L.clear()
        f = self.folder.currentText()
        root = self.dir if f == "Alle" else os.path.join(self.dir, f)
        for d, _, fs in os.walk(root):
            for n in sorted(fs):
                if n.endswith((".plott", ".cutout")) and self.q.text().lower() in n.lower():
                    p = os.path.join(d, n)
                    it = QListWidgetItem(QIcon(os.path.splitext(p)[0] + ".png"), os.path.splitext(n)[0])
                    it.setData(Qt.ItemDataRole.UserRole, p)
                    self.L.addItem(it)

    def mk(self):
        n, ok = QInputDialog.getText(self, "Ordner", "Name:")
        n = n.replace("/", "-").strip(". ")
        if ok and n:
            os.makedirs(os.path.join(self.dir, n), exist_ok=True)
            self.folders(n)

    def store(self):
        if not self.cv.sel:
            self.win.say("Bitte zuerst etwas auswählen.")
            return
        n, ok = QInputDialog.getText(self, "Bibliothek", "Name:", text=self.cv.sel[0].name)
        n = n.replace("/", "-").strip(". ")
        if not ok or not n:
            return
        f = self.folder.currentText()
        base = os.path.join(self.dir, "" if f == "Alle" else f, n)
        if os.path.exists(base + ".plott") and QMessageBox.question(self, "Bibliothek", f"„{n}“ gibt es schon. Ersetzen?") != QMessageBox.StandardButton.Yes:
            return
        d = Doc()
        d.items = [i.clone() for i in self.cv.sel]
        for i in d.items:
            i.layer = 0
        d.save(base + ".plott")
        b = self.cv.sel_box()
        s = max(b[2] - b[0], b[3] - b[1], 1) * 1.1
        c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        render(d, 144 * 25.4 / s, True, d.items, crop=(c[0] - s / 2, c[1] - s / 2, c[0] + s / 2, c[1] + s / 2)).save(base + ".png")
        self.reload()

    def insert(self, it):
        self.win.import_file(it.data(Qt.ItemDataRole.UserRole))

    def rm(self):
        it = self.L.currentItem()
        if it and QMessageBox.question(self, "Bibliothek", f"„{it.text()}“ endgültig aus der Bibliothek löschen?") == QMessageBox.StandardButton.Yes:
            p = it.data(Qt.ItemDataRole.UserRole)
            for q in (p, os.path.splitext(p)[0] + ".png"):
                if os.path.exists(q):
                    os.remove(q)
            self.reload()
