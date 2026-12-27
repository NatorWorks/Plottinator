"""Hauptfenster und Programmstart."""
import json
import os
import shutil
import sys
import threading
import traceback

from PyQt6.QtCore import QEventLoop, QMimeData, QSize, QStandardPaths, Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFontDatabase, QFont, QIcon, QKeySequence, QPageLayout, QPageSize, QPainter, QPalette, QImage
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox,
                             QScrollArea, QStackedWidget, QTabWidget, QTextBrowser, QToolBar, QToolButton, QVBoxLayout, QWidget)

from . import APP, __version__
from . import files, geom as G, ops, trace
from .canvas import Canvas, paint_doc, render
from .effects import FLEX
from . import appimage, icons, sprache, tips
from .icons import icon
from .sprache import T, komma
from .model import Doc, Item, group

TOOLS = [("Auswahl", ["select", "nodes", "lasso", "hand"]), ("Zeichnen", ["line", "pen", "free", "smooth"]), ("Formen", ["rect", "ellipse", "flex", "text"]),
         ("Ändern", ["eraser", "grid", "knife", "knife_free"]), ("Hilfen", ["magnet", "stone", "pipette", "measure"])]

sprache.install()
# Spendenseite, dieselbe PayPal-Adresse wie in Alignator
SPENDEN = "https://www.paypal.com/donate/?business=sascha.pape%40gmx.net&no_recurring=0&item_name=Plottinator&currency_code=EUR"
BILDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bilder").replace("\\", "/")
QSS = """
QWidget { font-size: 13px; color: %(tx)s; }
QMainWindow, QDialog, #panel, QScrollArea, QStackedWidget { background: %(bg)s; }
#side { border-left: 1px solid %(ln)s; }
#title { font-size: 17px; font-weight: 600; padding: 0 0 2px 0; }
#hint { color: %(mut)s; font-size: 12px; }
QGroupBox { border: 1px solid %(ln)s; border-radius: 10px; margin-top: 0; padding: 30px 4px 4px 4px; font-weight: 600; background: %(card)s; }
QGroupBox::title { subcontrol-origin: border; subcontrol-position: top left; left: 12px; top: 9px; padding: 0; color: %(tx)s; }
QGroupBox QWidget { font-weight: 400; }
QPushButton { background: %(btn)s; border: 1px solid %(ln)s; border-radius: 8px; padding: 6px 10px; min-height: 18px; }
QPushButton:hover { background: %(hov)s; border-color: %(ln2)s; }
QPushButton:pressed { background: %(sel)s; }
QPushButton:disabled { color: %(mut)s; }
QPushButton#primary { background: %(ac)s; color: white; border: none; font-weight: 600; padding: 10px; }
QPushButton#primary:hover { background: %(ac2)s; }
QPushButton#primary:disabled { background: %(ln)s; color: %(mut)s; }
QToolButton { border: 1px solid transparent; border-radius: 8px; padding: 4px; background: transparent; }
QToolButton:hover { background: %(hov)s; }
QToolButton:pressed, QToolButton:checked { background: %(sel)s; }
QToolButton:checked { border-color: %(selb)s; }
QToolButton#tile { background: %(btn)s; border: 1px solid %(ln)s; font-size: 11px; padding: 6px 1px; }
QToolButton#tile:hover { background: %(hov)s; border-color: %(ln2)s; }
QToolButton#tile:pressed { background: %(sel)s; border-color: %(selb)s; }
QToolBar { background: %(card)s; border: none; border-bottom: 1px solid %(ln)s; spacing: 1px; padding: 5px 8px; }
QToolBar QToolButton { font-size: 11px; min-width: 50px; padding: 4px 2px; color: %(mut)s; }
QToolBar QToolButton:hover { color: %(tx)s; }
QToolBar QToolButton:disabled { color: %(dis)s; }
QToolBar::separator { width: 1px; background: %(ln)s; margin: 7px 6px; }
QToolButton#go { background: #e8691b; color: white; font-size: 14px; font-weight: 600; padding: 10px 22px; border-radius: 10px; }
QToolButton#go:hover { background: #f57c2e; color: white; }
QToolButton#neu { background: %(sel)s; border: 1px solid %(selb)s; font-size: 12px; font-weight: 600; padding: 3px 12px; margin-right: 6px; }
QToolButton#coffee { background: #ffdd00; color: #1c1917; font-size: 12px; font-weight: 600; padding: 4px 14px; border: none; border-radius: 8px; }
QToolButton#coffee:hover { background: #ffe84d; color: #1c1917; }
#tools { background: %(card)s; border-right: 1px solid %(ln)s; }
#cap { color: %(mut)s; font-size: 10px; padding: 7px 0 1px 0; }
#rail { background: %(card)s; border-left: 1px solid %(ln)s; }
#rail QToolButton { font-size: 11px; min-width: 70px; padding: 7px 2px 6px 2px; color: %(mut)s; }
#rail[flach="true"] QToolButton { padding: 2px 2px 1px 2px; }
#rail QToolButton:hover, #rail QToolButton:checked { color: %(tx)s; }
QTabWidget::pane { border: none; }
QTabBar { background: %(bg)s; }
QTabBar::tab { background: transparent; color: %(mut)s; padding: 8px 12px; border: none; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: %(tx)s; border-bottom: 2px solid %(ac)s; }
QTabBar::tab:hover { color: %(tx)s; }
QTabBar::close-button { image: url(%(img)s/zu-%(m)s.svg); border-radius: 4px; }
QTabBar::close-button:hover { background: %(ln)s; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit, QListWidget, QTextBrowser { background: %(fld)s; border: 1px solid %(ln)s; border-radius: 7px; selection-background-color: %(ac)s; selection-color: white; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit { padding: 4px 8px; min-height: 19px; }
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QLineEdit:hover { border-color: %(ln2)s; }
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus { border-color: %(ac)s; }
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QPlainTextEdit:disabled { color: %(dis)s; background: %(bg)s; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow { image: url(%(img)s/ab-%(m)s.svg); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: %(card)s; border: 1px solid %(ln)s; outline: none; padding: 3px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 18px; border: none; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border: none; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(%(img)s/auf-%(m)s.svg); width: 10px; height: 10px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(%(img)s/ab-%(m)s.svg); width: 10px; height: 10px; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator, QListWidget::indicator { width: 15px; height: 15px; border: 1px solid %(ln2)s; border-radius: 4px; background: %(fld)s; }
QCheckBox::indicator:checked, QListWidget::indicator:checked { background: %(ac)s; border-color: %(ac)s; image: url(%(img)s/haken.svg); }
QListWidget { outline: none; padding: 3px; }
QListWidget::item { padding: 4px; border-radius: 6px; }
QListWidget::item:hover { background: %(hov)s; }
QListWidget::item:selected { background: %(sel)s; color: %(tx)s; }
QListWidget#fx { background: transparent; border: none; padding: 0; font-size: 11px; }
QListWidget#fx::item { padding: 5px 0 2px 0; border: 1px solid transparent; }
QListWidget#fx::item:selected { border-color: %(selb)s; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: %(ln)s; }
QSlider::sub-page:horizontal { background: %(ac)s; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -6px 0; border-radius: 8px; background: %(card)s; border: 2px solid %(ac)s; }
QMenuBar { background: %(card)s; padding: 2px 6px; }
QWidget#appname, QWidget#appname QLabel { background: transparent; font-weight: 600; }
QMenuBar::item { padding: 5px 10px; border-radius: 6px; background: transparent; }
QMenuBar::item:selected { background: %(hov)s; }
QMenu { background: %(card)s; border: 1px solid %(ln)s; padding: 5px; }
QMenu::item { padding: 6px 26px 6px 12px; border-radius: 6px; }
QMenu::item:selected { background: %(sel)s; }
QMenu::item:disabled { color: %(dis)s; }
QMenu::separator { height: 1px; background: %(ln)s; margin: 5px 8px; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
QScrollBar:horizontal { background: transparent; height: 9px; margin: 2px; }
QScrollBar::handle { background: %(ln2)s; border-radius: 2px; min-height: 28px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; border: none; width: 0; height: 0; }
QProgressBar { border: none; border-radius: 4px; background: %(ln)s; height: 8px; text-align: center; color: transparent; }
QProgressBar::chunk { background: %(ac)s; border-radius: 4px; }
QStatusBar { background: %(card)s; border-top: 1px solid %(ln)s; color: %(mut)s; }
QStatusBar::item { border: none; }
"""


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        P = QStandardPaths
        self.data_dir = os.path.join(P.writableLocation(P.StandardLocation.GenericDataLocation), "plottinator")
        self.cfg_path = os.path.join(P.writableLocation(P.StandardLocation.GenericConfigLocation), "plottinator", "einstellungen.json")
        self.auto_dir = os.path.join(self.data_dir, "sicherung")
        for new in (self.data_dir, os.path.dirname(self.cfg_path)):      # Daten früherer Versionen übernehmen
            for name in ("cutout", "plotterling"):                     # frühere Namen, neuester zuerst
                old = os.path.join(os.path.dirname(new), name)
                if os.path.isdir(old) and not os.path.exists(new):
                    shutil.copytree(old, new)
        for d in (self.data_dir, self.auto_dir, os.path.dirname(self.cfg_path)):
            os.makedirs(d, exist_ok=True)
        try:
            self.cfg = json.load(open(self.cfg_path, encoding="utf-8"))
        except (OSError, ValueError):
            self.cfg = {}
        own = os.path.join(os.path.dirname(__file__), "schriften")
        self.lang = sprache.guess(self.cfg)
        sprache.apply(QApplication.instance(), self.lang)
        self.setLocale(sprache.QLocale())       # Zahlenformat an alle Felder vererben
        self.switching = False
        for p in [os.path.join(own, n) for n in (os.listdir(own) if os.path.isdir(own) else [])] + self.cfg.get("fonts", []):
            QFontDatabase.addApplicationFont(p)
        self.setWindowTitle(APP)
        a = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1440, a.width() - 16), min(900, a.height() - 48))      # Platz für Rahmen und Titelleiste
        self.move(a.x() + (a.width() - self.width()) // 2, a.y() + max(0, (a.height() - 40 - self.height()) // 2))
        self.setAcceptDrops(True)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.panels, self.stack = {}, QStackedWidget()
        self.stack.setFixedWidth(356)
        self.stack.setObjectName("side")
        mid = QWidget()
        h = QHBoxLayout(mid)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self.tabs, 1)
        h.addWidget(self.stack)
        self.rail = QWidget()
        self.rail.setObjectName("rail")
        self.flach = a.height() < 880          # niedriger Bildschirm: enge Leisten, damit unten nichts abgeschnitten wird
        self.rail.setProperty("flach", self.flach)
        self.rl = QVBoxLayout(self.rail)
        self.rl.setContentsMargins(4, 6, 4, 6)
        self.rl.setSpacing(1 if self.flach else 2)
        h.addWidget(self.rail)
        self.setCentralWidget(mid)
        self.pos = QLabel()
        self.statusBar().addPermanentWidget(self.pos)
        self.add_doc(Doc())
        self.build_panels()
        self.build_actions()
        self.build_tools()
        self.apply_theme()
        self.hints = tips.Hints(QApplication.instance(), self.cfg)
        self.refresh()
        self.tabs.currentChanged.connect(self.on_tab)
        self.auto = QTimer(self, interval=60000, timeout=self.autosave)
        self.auto.start()
        self.show_panel("page")

    # ---------- Aufbau ----------
    @property
    def cv(self):
        return self.tabs.currentWidget()

    def add_doc(self, doc, name=None):
        c = Canvas(doc, self.cfg)
        c.changed.connect(self.refresh)
        c.status.connect(self.say)
        c.mouse_at.connect(lambda x, y: self.pos.setText(f"x {x:.1f}   y {y:.1f} mm".replace(".", komma())))
        c.text_requested.connect(self.edit_text)
        i = self.tabs.addTab(c, name or (os.path.basename(doc.path) if doc.path else "Unbenannt"))
        self.tabs.setCurrentIndex(i)
        return c

    def build_panels(self):
        from .cutpanel import CutPanel
        from .panels import ArrangePanel, EffectsPanel, LayersPanel, LibraryPanel, ModifyPanel, PagePanel, StylePanel, TextPanel, TracePanel
        g = QButtonGroup(self)
        self.rail_btn = {}
        for k, t, c in (("page", "Seite", PagePanel), ("style", "Farbe", StylePanel), ("text", "Text", TextPanel), ("arrange", "Anordnen", ArrangePanel), ("modify", "Formen", ModifyPanel),
                        ("effects", "Effekte", EffectsPanel), ("trace", "Bild", TracePanel), ("layers", "Ebenen", LayersPanel), ("library", "Bibliothek", LibraryPanel), ("cut", "Schneiden", CutPanel)):
            p = c(self)
            self.panels[k] = p
            self.stack.addWidget(p)
            b = QToolButton()
            b.setText(t)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            n = 21 if self.flach else 28
            b.setIconSize(QSize(n, n))
            icons.bind(b, k)
            tips.set_tip(b, *tips.RAIL[k])
            b.clicked.connect(lambda _, k=k: self.show_panel(k))
            g.addButton(b)
            if k == "cut":
                self.rl.addStretch()
            self.rl.addWidget(b)
            self.rail_btn[k] = b

    def show_panel(self, k):
        self.cv.preview = []
        self.stack.setCurrentWidget(self.panels[k])
        self.rail_btn[k].setChecked(True)
        self.panels[k].sync()
        if k == "cut" and not self.panels["cut"].devs:
            self.panels["cut"].scan(True)
        self.cv.update()

    def act(self, menu, text, fn, key=None, ic=None, check=None):
        a = QAction(text, self)
        if key:
            a.setShortcut(QKeySequence(key))
        if check is not None:
            a.setCheckable(True)
            a.setChecked(check)
            a.toggled.connect(fn)
        else:
            a.triggered.connect(lambda *_: fn())
        a.icon_name = ic
        menu.addAction(a)
        return a

    def build_actions(self):
        m, A, d = self.menuBar(), self.act, lambda n: (lambda: self.do(n))
        # Symbol und Name links neben dem Menü
        w = QWidget(m)
        w.setObjectName("appname")
        row = QHBoxLayout(w)
        row.setContentsMargins(6, 0, 8, 0)
        row.setSpacing(7)
        logo = QLabel()
        logo.setPixmap(QIcon(os.path.join(os.path.dirname(__file__), "plottinator.svg")).pixmap(QSize(20, 20), self.devicePixelRatioF()))
        row.addWidget(logo)
        row.addWidget(QLabel(APP))
        m.setCornerWidget(w, Qt.Corner.TopLeftCorner)
        f = m.addMenu("&Datei")
        top = [A(f, "Neu", lambda: self.add_doc(Doc()), "Ctrl+N", "new"), A(f, "Öffnen …", self.open, "Ctrl+O", "open")]
        self.recent = f.addMenu("Zuletzt geöffnet")
        self.recent.aboutToShow.connect(self.fill_recent)
        top += [A(f, "Speichern", self.save, "Ctrl+S", "save")]
        A(f, "Speichern unter …", lambda: self.save(True), "Ctrl+Shift+S")
        f.addSeparator()
        top += [A(f, "Importieren …", self.import_dialog, "Ctrl+I", "import")]
        top += [A(f, "Exportieren …", self.export, "Ctrl+E", "export")]
        A(f, "Auswahl exportieren …", lambda: self.export(True))
        f.addSeparator()
        top += [A(f, "Drucken …", self.print, "Ctrl+P", "print")]
        A(f, "Reiter schließen", lambda: self.close_tab(self.tabs.currentIndex()), "Ctrl+W")
        A(f, "Beenden", self.close, "Ctrl+Q")
        e = m.addMenu("&Bearbeiten")
        top += [None, A(e, "Rückgängig", self.undo, "Ctrl+Z", "undo"), A(e, "Wiederholen", self.redo, "Ctrl+Shift+Z", "redo")]
        e.addSeparator()
        for t, n, k in (("Ausschneiden", "cut", "Ctrl+X"), ("Kopieren", "copy", "Ctrl+C"), ("Einfügen", "paste", "Ctrl+V"), ("An gleicher Stelle einfügen", "paste_here", "Ctrl+Shift+V"),
                        ("Duplizieren", "duplicate", "Ctrl+D"), ("Löschen", "delete", None)):
            A(e, t, d(n), k)
        e.addSeparator()
        A(e, "Alles auswählen", d("all"), "Ctrl+A")
        A(e, "Auswahl umkehren", d("invert"))
        A(e, "Gleiche Linienfarbe", lambda: self.select_same("stroke"))
        A(e, "Gleiche Füllung", lambda: self.select_same("fill"))
        o = m.addMenu("&Objekt")
        for x in (("Gruppieren", "group", "Ctrl+G"), ("Gruppe auflösen", "ungroup", "Ctrl+Shift+G"), None, ("Verbundpfad erstellen", "compound", "Ctrl+K"), ("Verbundpfad lösen", "release", "Ctrl+Shift+K"),
                        ("In Pfad umwandeln", "topath", "Ctrl+Shift+P"), ("Getrennte Teile auseinandernehmen", "split", None), None, ("Verschweißen", "weld", "Ctrl+Shift+W"), ("Abziehen", "subtract", None),
                        ("Schnittmenge", "intersect", None), ("Zerteilen", "divide", None), None, ("Nach vorn", "front", "Ctrl+Shift+Up"), ("Nach hinten", "back", "Ctrl+Shift+Down"),
                        ("Waagrecht spiegeln", "fliph", None), ("Senkrecht spiegeln", "flipv", None), None, ("Sperren", "lock", None), ("Alles entsperren", "unlock", None)):
            A(o, *x[:1], d(x[1]), x[2]) if x else o.addSeparator()
        fx = m.addMenu("&Effekte")
        for n in ops.EFFECTS:
            A(fx, n, lambda n=n: self.open_effect(n))
        v = m.addMenu("&Ansicht")
        top += [None, A(v, "Seite einpassen", lambda: self.cv.fit(), "Ctrl+0", "fit")]
        A(v, "Auswahl einpassen", lambda: self.cv.sel and self.cv.fit(self.cv.sel_box()), "Ctrl+3")
        A(v, "Vergrößern", lambda: self.cv.zoom_by(1.25), "Ctrl++")
        A(v, "Verkleinern", lambda: self.cv.zoom_by(.8), "Ctrl+-")
        A(v, "Dunkles Aussehen", lambda x: (self.set_cfg("dark", x), self.apply_theme()), check=bool(self.cfg.get("dark")))
        A(v, "Mausrad verschiebt statt zu zoomen", lambda x: self.set_cfg("wheel_pan", x), check=bool(self.cfg.get("wheel_pan")))
        A(v, "Hinweise beim Überfahren", lambda x: self.set_cfg("hints", x), check=self.cfg.get("hints", True))
        lg = v.addMenu("Sprache")
        for t, k in (("Deutsch", "de"), ("English", "en")):
            a = A(lg, t, lambda _, k=k: self.set_language(k), check=self.lang == k)
            a.setEnabled(self.lang != k)
        u = v.addMenu("Einheit der Lineale")
        for t, k in (("Millimeter", "mm"), ("Zentimeter", "cm"), ("Zoll", "in")):
            A(u, t, lambda k=k: self.set_cfg("unit", k))
        h = m.addMenu("&Hilfe")
        A(h, "Kurzanleitung", self.help, "F1")
        A(h, "Nach Updates suchen …", self.updates)
        A(h, "Buy me a Coffee", self.donate)
        A(h, "Über Plottinator", self.about)
        h.addSeparator()
        if appimage.ACTIVE:
            A(h, "AppImage einrichten …", self.setup_appimage)
        A(h, "Plottinator deinstallieren …", self.uninstall)
        self.bar = QToolBar("Datei")
        self.bar.setMovable(False)
        self.bar.setIconSize(QSize(26, 26))
        self.bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(self.bar)
        file = {a.icon_name: a.trigger for a in top if a}
        self.bar_btn = {}
        for k in ("new", "open", "save", "import", "export", "print", None, "undo", "redo", None, "copy", "paste", "duplicate", "delete", None, "group", "ungroup", "front", "back", None, "fit"):
            if not k:
                self.bar.addSeparator()
                continue
            b = QToolButton()
            b.setText({"redo": "Wiederh.", "undo": "Zurück", "import": "Import", "export": "Export", "duplicate": "Duplikat", "group": "Gruppe", "ungroup": "Auflösen", "front": "Vorn", "back": "Hinten"}.get(k, tips.BAR[k][0]))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            icons.bind(b, k)
            tips.set_tip(b, *tips.BAR[k])
            b.clicked.connect(lambda _, k=k: file[k]() if k in file else self.do(k))
            self.bar.addWidget(b)
            self.bar_btn[k] = b
        sp = QWidget()
        sp.setSizePolicy(sp.sizePolicy().Policy.Expanding, sp.sizePolicy().Policy.Preferred)
        self.bar.addWidget(sp)
        lb = QToolButton()
        lb.setText("Deutsch" if self.lang == "en" else "English")
        lb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        icons.bind(lb, "lang")
        tips.set_tip(lb, "Sprache", "Schaltet die Oberfläche zwischen Deutsch und Englisch um.")
        lb.clicked.connect(lambda: self.set_language("de" if self.lang == "en" else "en"))
        self.bar.addWidget(lb)
        self.lang_btn = lb
        go = QToolButton()
        go.setObjectName("go")
        go.setText("Schneiden")
        tips.set_tip(go, *tips.RAIL["cut"])
        go.clicked.connect(lambda: self.show_panel("cut"))
        self.bar.addWidget(go)
        cf = QToolButton()
        cf.setObjectName("coffee")
        cf.setText("Buy me a Coffee")
        cf.setCursor(Qt.CursorShape.PointingHandCursor)
        tips.set_tip(cf, "Buy me a Coffee", "Öffnet PayPal im Browser. Danke für deine Unterstützung!")
        cf.clicked.connect(self.donate)
        ub = QToolButton()
        ub.setObjectName("neu")
        ub.setCursor(Qt.CursorShape.PointingHandCursor)
        ub.hide()
        self.upd_btn = ub
        self.statusBar().addPermanentWidget(ub)
        self.statusBar().addPermanentWidget(cf)
        self.coffee_btn = cf

    def build_tools(self):
        box = QWidget()
        box.setObjectName("tools")
        g = QGridLayout(box)
        g.setContentsMargins(7, 2, 7, 6)
        g.setSpacing(2)
        self.tg = QButtonGroup(self)
        self.tool_btn = {}
        r = 0
        for cap, keys in TOOLS:
            c = QLabel(cap)
            c.setObjectName("cap")
            c.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            g.addWidget(c, r, 0, 1, 2)
            for i, k in enumerate(keys):
                b = QToolButton()
                b.setCheckable(True)
                b.setIconSize(QSize(26, 26))
                b.setFixedSize(40, 33 if self.flach else 38)
                icons.bind(b, k)
                tips.set_tip(b, *tips.TOOLS[k])
                b.clicked.connect(lambda _, k=k: self.pick_tool(k))
                self.tg.addButton(b)
                g.addWidget(b, r + 1 + i // 2, i % 2)
                self.tool_btn[k] = b
                key = tips.TOOLS[k][2]
                if key:
                    a = QAction(self)
                    a.setShortcut(QKeySequence(key))
                    a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
                    a.triggered.connect(lambda _, k=k: self.pick_tool(k))
                    self.addAction(a)
            r += 3
        g.setRowStretch(r, 1)
        self.shapes = QMenu(self)
        from PyQt6.QtWidgets import QWidgetAction
        w = QWidget()
        sg = QGridLayout(w)
        sg.setContentsMargins(6, 6, 6, 6)
        sg.setSpacing(3)
        self.shape_btn = {}
        for i, n in enumerate(FLEX):
            b = QToolButton()
            b.setText(n)
            b.setIconSize(QSize(34, 34))
            b.setFixedSize(82, 64)
            b.setStyleSheet("font-size:11px")
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.clicked.connect(lambda _, n=n: (self.shapes.close(), self.set_flex(n)))
            sg.addWidget(b, i // 5, i % 5)
            self.shape_btn[n] = b
        wa = QWidgetAction(self)
        wa.setDefaultWidget(w)
        self.shapes.addAction(wa)
        fb = self.tool_btn["flex"]
        fb.clicked.connect(lambda: self.shapes.exec(fb.mapToGlobal(fb.rect().topRight())))
        sc = QScrollArea()
        sc.setWidget(box)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sc.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        sc.setFixedWidth(98)
        self.tb = sc
        self.centralWidget().layout().insertWidget(0, sc)
        self.tool_btn["select"].setChecked(True)

    def set_flex(self, n):
        for i in range(self.tabs.count()):
            self.tabs.widget(i).flex = n
        self.pick_tool("flex")
        self.say(n + ": aufziehen. Umschalt hält das Seitenverhältnis, Alt zeichnet aus der Mitte.")

    def pick_tool(self, k):
        self.tool_btn[k].setChecked(True)
        self.cv.preview = []
        self.cv.set_tool(k)
        self.cv.setFocus()
        if k in ("nodes", "eraser") and self.stack.currentWidget() is not self.panels["cut"]:
            self.show_panel("modify")

    def apply_theme(self):
        dark = bool(self.cfg.get("dark"))
        c = (dict(bg="#1d2227", card="#252b32", ln="#38414b", ln2="#56616d", tx="#e8edf2", mut="#9aa7b4", dis="#5c6772", btn="#2c333b", hov="#343d47", sel="#1f4a4a", selb="#2f7f7a", fld="#1d2227", ac="#12968c", ac2="#17aca1", m="dark") if dark else
             dict(bg="#f4f6f8", card="#ffffff", ln="#e1e6eb", ln2="#bcc6cf", tx="#1f2933", mut="#5f6c79", dis="#b3bcc5", btn="#ffffff", hov="#eef3f6", sel="#d9f0ee", selb="#8fd0ca", fld="#ffffff", ac="#0d857c", ac2="#0f988e", m="light"))
        c["img"] = BILDER
        p = QPalette()
        R = QPalette.ColorRole
        for r, v in ((R.Window, c["bg"]), (R.WindowText, c["tx"]), (R.Base, c["fld"]), (R.AlternateBase, c["card"]), (R.Text, c["tx"]), (R.Button, c["btn"]), (R.ButtonText, c["tx"]),
                     (R.Highlight, c["ac"]), (R.HighlightedText, "#ffffff"), (R.ToolTipBase, c["card"]), (R.ToolTipText, c["tx"]), (R.PlaceholderText, c["mut"])):
            p.setColor(r, QColor(v))
        for r in (R.WindowText, R.Text, R.ButtonText):
            p.setColor(QPalette.ColorGroup.Disabled, r, QColor(c["mut"]))
        QApplication.instance().setPalette(p)
        self.setStyleSheet(QSS % c)
        icons.retheme(dark)
        self.panels["effects"].retheme()
        for n, b in self.shape_btn.items():
            b.setIcon(icons.shape_icon(n))
        self.cv.update()

    # ---------- Sprache ----------
    def set_language(self, lang):
        """Fenster in der anderen Sprache neu aufbauen; offene Entwürfe ziehen samt Verlauf um."""
        from .cutpanel import JobDialog
        if lang == self.lang:
            return
        if any(j.running for j in self.findChildren(JobDialog)):
            self.say("Bitte erst den laufenden Schneidauftrag beenden, dann die Sprache wechseln.")
            return
        self.cv.finish_pen()
        self.set_cfg("lang", lang)
        cur, panel = self.tabs.currentIndex(), next(k for k, p in self.panels.items() if p is self.stack.currentWidget())
        new = Window()
        for i in range(self.tabs.count()):
            c = self.tabs.widget(i)
            n = new.add_doc(c.doc)
            n.zoom, n.off, n._fitted, n.flex = c.zoom, c.off, True, c.flex
            new.refresh()
            self.drop_auto(c)
        new.tabs.removeTab(0)
        new.tabs.setCurrentIndex(cur)
        new.show_panel(panel)
        new.restoreGeometry(self.saveGeometry())
        if getattr(self, "upd", None):
            new.update_found(self.upd)
        app = QApplication.instance()
        app.fenster = new
        new.showMaximized() if self.isMaximized() else new.show()
        self.hints.stop()
        self.auto.stop()
        self.switching = True
        self.close()
        self.deleteLater()

    def uninstall(self):
        from .cutpanel import JobDialog
        from .entfernen import Remove
        if any(j.running for j in self.findChildren(JobDialog)):
            self.say("Bitte erst den laufenden Schneidauftrag beenden.")
            return
        un = os.path.join(sys.prefix, "uninstall.exe")
        if sys.platform == "win32" and os.path.exists(un):
            if self.close():
                os.startfile(un)
            return
        Remove(self).exec()

    def setup_appimage(self):
        """Startmenü-Eintrag und USB-Zugriff; das AppImage bringt beides nicht von allein mit."""
        self.set_cfg("appimage", True)
        r = QMessageBox.question(self, APP, "Plottinator auf diesem Rechner einrichten?\n\nEs wird ins Startmenü eingetragen und der USB-Zugriff auf den Plotter freigeschaltet. Dafür wird dein Passwort abgefragt.")
        if r != QMessageBox.StandardButton.Yes:
            return
        try:
            appimage.add_menu()
        except OSError as e:
            QMessageBox.warning(self, APP, str(e))
        ok = not appimage.rule_missing()
        if not ok:
            loop, res = QEventLoop(), []
            th = threading.Thread(target=lambda: res.append(appimage.add_rule()), daemon=True)
            th.start()
            t = QTimer(interval=60)
            t.timeout.connect(lambda: th.is_alive() or loop.quit())
            t.start()
            loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            ok = bool(res and res[0])
        QMessageBox.information(self, APP, "Fertig eingerichtet. Bitte den Plotter einmal aus- und wieder einstecken." if ok else
                                "Der Startmenü-Eintrag ist angelegt, der USB-Zugriff wurde aber nicht freigeschaltet. Bluetooth funktioniert trotzdem.")

    # ---------- Zustand ----------
    def set_cfg(self, k, v):
        self.cfg[k] = v
        t = self.cfg_path + ".neu"
        with open(t, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, ensure_ascii=False, indent=1)
        os.replace(t, self.cfg_path)
        if hasattr(self, "tb"):
            self.cv.update()

    def say(self, t):
        self.statusBar().showMessage(t, 8000)

    def refresh(self, *_, skip=None):
        if not self.panels:
            return
        p = self.stack.currentWidget()
        if p is not skip:
            p.sync()
        d = self.cv.doc
        if hasattr(self, "bar_btn"):
            s = self.cv.sel
            for k, on in (("undo", bool(d._undo)), ("redo", bool(d._redo)), ("group", len(s) > 1), ("ungroup", any(x.kind == "group" for x in s)), *((k, bool(s)) for k in ("copy", "duplicate", "delete", "front", "back"))):
                self.bar_btn[k].setEnabled(on)
        i = self.tabs.currentIndex()
        self.tabs.setTabText(i, ("● " if d.dirty else "") + (os.path.basename(d.path) if d.path else "Unbenannt"))

    def on_tab(self, *_):
        if self.cv:
            for k, b in self.tool_btn.items():
                if k == self.cv.tool:
                    b.setChecked(True)
            self.panels["modify"].fw = 0
            self.refresh()

    def undo(self):
        n = self.cv.doc.undo()
        self.say("Rückgängig: " + n if n else "Nichts rückgängig zu machen.")
        self.cv.restore_sel()

    def redo(self):
        n = self.cv.doc.redo()
        self.say("Wiederholt: " + n if n else "Nichts zu wiederholen.")
        self.cv.restore_sel()

    def edit_text(self):
        self.pick_tool("select")
        self.show_panel("text")
        t = self.panels["text"].t
        t.setFocus()
        t.selectAll()

    def open_effect(self, n):
        self.show_panel("effects")
        p = self.panels["effects"]
        p.pick.setCurrentRow(list(ops.EFFECTS).index(n))

    # ---------- Befehle ----------
    def replace(self, old, new, remove, name):
        cv = self.cv
        cv.doc.checkpoint(name)
        if remove and old:
            c = cv.container(old[0]) or cv.doc.items
            at = c.index(old[0]) if old[0] in c else len(c)
            for o in old:
                q = cv.container(o)
                if q is c and q.index(o) < at:
                    at -= 1
                if q is not None:
                    q.remove(o)
            ids = {id(o) for o in old}
            new = [n.fresh() if id(n) in ids else n for n in new]
            c[at:at] = new
        else:
            cv.doc.items += new
        cv.set_sel(new)

    def do(self, cmd):
        cv, d = self.cv, self.cv.doc
        s = cv.sel
        clip = QApplication.clipboard()
        if cmd == "all":
            cv.set_sel(cv.selectable())
            return
        if cmd == "invert":
            cv.set_sel([i for i in cv.selectable() if i not in s])
            return
        if cmd in ("paste", "paste_here"):
            self.paste(cmd == "paste")
            return
        if cmd == "unlock":
            d.checkpoint("Entsperren")
            for i in d.items:
                i.locked = False
            cv.update()
            self.refresh()
            return
        if not s:
            self.say("Bitte zuerst etwas auswählen.")
            return
        # Reihenfolge wie im Dokument: unten zuerst
        order = {id(q): k for k, q in enumerate(q for i in d.items for q in [i, *([] if i.kind != "group" else i.leaves())])}
        s = sorted(s, key=lambda i: order.get(id(i), 0))
        if cmd in ("copy", "cut"):
            m = QMimeData()
            m.setData("application/x-plottinator", json.dumps([i.to_json() for i in s]).encode())
            clip.setMimeData(m)
        if cmd in ("cut", "delete"):
            d.checkpoint("Löschen")
            for i in s:
                c = cv.container(i)
                if c is not None:
                    c.remove(i)
            d.items = [i for i in d.items if i.kind != "group" or i.children]
            cv.set_sel([])
        elif cmd == "duplicate":
            d.checkpoint("Duplizieren")
            new = [i.fresh() for i in s]
            for i in new:
                i.transform(G.translate(5, 5))
            d.items += new
            cv.set_sel(new)
        elif cmd == "group" and len(s) > 1:
            self.replace(s, [group([i.fresh() for i in s], layer=s[0].layer)], True, "Gruppieren")
        elif cmd == "ungroup":
            gs = [i for i in s if i.kind == "group"]
            if gs:
                out = [c for g in gs for c in g.children]
                for g in gs:
                    for c in g.children:
                        c.layer = g.layer
                self.replace(gs, out, True, "Gruppe auflösen")
        elif cmd in ("front", "back"):
            d.checkpoint("Reihenfolge")
            for i in s if cmd == "front" else reversed(s):
                c = cv.container(i)
                c.remove(i)
                c.append(i) if cmd == "front" else c.insert(0, i)
            cv.update()
        elif cmd in ("fliph", "flipv"):
            d.checkpoint("Spiegeln")
            b = cv.sel_box()
            for i in s:
                i.transform(G.scale(-1 if cmd == "fliph" else 1, 1 if cmd == "fliph" else -1, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))
            cv.update()
        elif cmd == "lock":
            d.checkpoint("Sperren")
            for i in s:
                i.locked = True
            cv.set_sel([])
        elif cmd == "topath":
            def conv(i):
                if i.kind == "group":
                    c = i.clone()
                    c.children = [conv(q) for q in i.children]
                    return c
                return i.to_path() if i.kind == "text" else i
            self.replace(s, [conv(i) for i in s], True, "In Pfad umwandeln")
        elif cmd == "cropimage":
            im = next((i for i in s if i.kind == "image"), None)
            sh = [q for i in s if i is not im for q in i.subs()]
            if not im or not sh:
                self.say("Bitte ein Bild und eine geschlossene Form auswählen.")
                return
            r = trace.crop(trace.open_png(im.png), G.subs_transform(sh, G.inv(im.m)))
            self.replace([im], [Item("image", png=trace.to_png(r), size=im.size, m=im.m, layer=im.layer, cut="none", name="Freigestellt")], True, "Freistellen")
        else:
            v = [i for i in s if i.kind != "image"]
            fn = {"weld": ops.weld, "subtract": ops.subtract, "subtract_all": lambda q: ops.subtract(q, True), "intersect": ops.intersect, "crop": ops.crop, "divide": ops.divide,
                  "compound": ops.compound, "release": ops.release, "split": ops.split_parts,
                  "stroke2path": lambda q: [i.derive(G.from_region(G.lines_geom(i.subs()).buffer(max(i.sw, .1) / 2)), name="Linienfläche") for i in ops.leaves(q)],
                  "join": lambda q: [next(q[0].leaves()).derive(files.join_subs([x for i in ops.leaves(q) for x in i.subs()], .5))]}.get(cmd)
            if not fn or not v:
                return
            if cmd in ("subtract", "subtract_all", "intersect", "crop") and len(ops.leaves(v)) < 2:
                self.say("Dafür werden mindestens zwei Formen gebraucht.")
                return
            try:
                out = fn(v)
            except Exception as e:
                self.say(f"Nicht möglich: {e}")
                return
            if not out:
                self.say("Das Ergebnis wäre leer, nichts geändert.")
                return
            self.replace(v, out, True, "Formen verändern")
        self.refresh()

    def paste(self, move):
        md = QApplication.clipboard().mimeData()
        if md.hasFormat("application/x-plottinator"):
            its = [Item.from_json(j) for j in json.loads(bytes(md.data("application/x-plottinator")))]
            for i in its:
                i.layer = min(i.layer, len(self.cv.doc.layers) - 1)
                if move:
                    i.transform(G.translate(6, 6))
            self.replace([], its, False, "Einfügen")
        elif md.hasUrls():
            for u in md.urls():
                self.import_file(u.toLocalFile())
        elif md.hasImage():
            from PyQt6.QtCore import QBuffer
            b = QBuffer()
            b.open(QBuffer.OpenModeFlag.WriteOnly)
            QImage(md.imageData()).save(b, "PNG")
            import io
            self.place([files.load_image(io.BytesIO(bytes(b.data())))], "Bild einfügen")
        elif md.hasText():
            self.place([Item("text", data=dict(text=md.text()[:2000], family=self.cfg.get("family", "DejaVu Sans"), size=48.0))], "Text einfügen")

    def select_same(self, k):
        s = self.cv.sel
        if s:
            v = getattr(next(s[0].leaves()), k)
            self.cv.set_sel([i for i in self.cv.selectable() if getattr(next(i.leaves()), k) == v])

    def align(self, how):
        cv = self.cv
        s = [i for i in cv.sel if i.bbox()]
        if not s:
            self.say("Bitte zuerst etwas auswählen.")
            return
        cv.doc.checkpoint("Ausrichten")
        W, H = cv.doc.size()
        B = cv.sel_box()
        if how == "page":
            m = G.translate(W / 2 - (B[0] + B[2]) / 2, H / 2 - (B[1] + B[3]) / 2)
            for i in s:
                i.transform(m)
        elif how in ("dh", "dv"):
            a = 0 if how == "dh" else 1
            if len(s) > 2:
                s.sort(key=lambda i: i.bbox()[a] + i.bbox()[a + 2])
                free = (B[a + 2] - B[a]) - sum(i.bbox()[a + 2] - i.bbox()[a] for i in s)
                p = B[a]
                for i in s:
                    b = i.bbox()
                    i.transform(G.translate(p - b[0], 0) if a == 0 else G.translate(0, p - b[1]))
                    p += b[a + 2] - b[a] + free / (len(s) - 1)
        else:
            T = B if len(s) > 1 else (0, 0, W, H)       # einzelnes Objekt: an der Seite
            for i in s:
                b = i.bbox()
                dx = {"l": T[0] - b[0], "c": (T[0] + T[2] - b[0] - b[2]) / 2, "r": T[2] - b[2]}.get(how, 0)
                dy = {"t": T[1] - b[1], "m": (T[1] + T[3] - b[1] - b[3]) / 2, "b": T[3] - b[3]}.get(how, 0)
                i.transform(G.translate(dx, dy))
        cv.update()
        self.refresh()

    def nest(self, gap, rot):
        cv = self.cv
        s = cv.sel or cv.selectable()
        if not s:
            return
        cv.doc.checkpoint("Verschachteln")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            bad = ops.nesting(cv.doc, s, gap, rot, lambda a, n: (self.say(f"Verschachteln: {a} von {n}"), QApplication.processEvents())[0])
        finally:
            QApplication.restoreOverrideCursor()
        cv.update()
        self.refresh()
        a, h = ops.usage(cv.doc)
        self.say(f"Angeordnet, belegte Länge {h:.0f} mm." + (f" {bad} Objekte sind größer als die Seite." if bad else ""))

    def context_menu(self, pos):
        m = QMenu(self)
        for t in (("Ausschneiden", "cut"), ("Kopieren", "copy"), ("Einfügen", "paste"), ("Duplizieren", "duplicate"), ("Löschen", "delete"), None, ("Gruppieren", "group"), ("Gruppe auflösen", "ungroup"),
                  ("Verschweißen", "weld"), ("Abziehen", "subtract"), ("In Pfad umwandeln", "topath"), ("Verbundpfad lösen", "release"), None, ("Nach vorn", "front"), ("Nach hinten", "back"), ("Sperren", "lock")):
            m.addAction(t[0], lambda n=t[1]: self.do(n)) if t else m.addSeparator()
        m.exec(pos)

    # ---------- Dateien ----------
    def remember(self, p):
        self.set_cfg("recent", [p] + [q for q in self.cfg.get("recent", []) if q != p][:9])
        self.set_cfg("dir", os.path.dirname(p))

    def fill_recent(self):
        self.recent.clear()
        for p in self.cfg.get("recent", []):
            if os.path.exists(p):
                self.recent.addAction(p, lambda p=p: self.open_path(p))

    def open(self):
        for p in QFileDialog.getOpenFileNames(self, "Öffnen", self.cfg.get("dir", ""), files.OPEN_FILTER)[0]:
            self.open_path(p)

    def open_path(self, p):
        if not p.endswith((".plott", ".cutout")):
            self.import_file(p)
            return
        try:
            d = Doc.load(p)
        except Exception as e:
            QMessageBox.warning(self, "Öffnen", f"„{os.path.basename(p)}“ lässt sich nicht öffnen.\n{e}")
            return
        old = self.cv
        empty = not old.doc.items and not old.doc.dirty and not old.doc.path
        self.add_doc(d)
        if empty:
            self.tabs.removeTab(self.tabs.indexOf(old))
        self.remember(p)

    def import_dialog(self):
        for p in QFileDialog.getOpenFileNames(self, "Importieren", self.cfg.get("dir", ""), files.OPEN_FILTER)[0]:
            self.import_file(p)

    def import_file(self, p):
        page = 1
        if p.lower().endswith(".pdf"):
            n = files.pdf_pages(p)
            if n > 1:
                page, ok = QInputDialog.getInt(self, "PDF", f"Welche Seite (1 bis {n})?", 1, 1, n)
                if not ok:
                    return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            its = Doc.load(p).items if p.endswith((".plott", ".cutout")) else files.load(p, page)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Importieren", str(e) if isinstance(e, files.ImportFehler) else f"„{os.path.basename(p)}“ lässt sich nicht lesen.\n{e}")
            return
        QApplication.restoreOverrideCursor()
        for i in its:
            for q in [i, *i.leaves()]:
                q.layer = 0
        self.place(its, "Importieren", os.path.splitext(os.path.basename(p))[0])

    def place(self, its, name, title=None):
        """Neue Objekte in den sichtbaren Seitenbereich setzen."""
        d = self.cv.doc
        b = G.bbox([s for i in its for s in i.subs()])
        W, H = d.size()
        if b and (b[0] < 0 or b[1] < 0 or b[2] > W or b[3] > H):
            for i in its:
                i.transform(G.translate(10 - b[0], 10 - b[1]))
        if len(its) > 1:
            its = [group(its, name=title or "Import")]
        for i in its:
            i.layer = d.layer
        self.replace([], its, False, name)

    def save(self, as_=False):
        d = self.cv.doc
        p = d.path
        if as_ or not p:
            p = QFileDialog.getSaveFileName(self, "Speichern", os.path.join(self.cfg.get("dir", ""), T("Entwurf.plott")), "Plottinator (*.plott)")[0]
            if not p:
                return False
            p += "" if p.endswith((".plott", ".cutout")) else ".plott"
        try:
            d.save(p)
        except OSError as e:
            QMessageBox.warning(self, "Speichern", f"Speichern nicht möglich:\n{e}")
            return False
        self.drop_auto(self.cv)
        self.remember(p)
        self.refresh()
        self.say("Gespeichert.")
        return True

    def export(self, only=False):
        p, f = QFileDialog.getSaveFileName(self, "Exportieren", os.path.join(self.cfg.get("dir", ""), "export.svg"), files.SAVE_FILTER)
        if not p:
            return
        e = os.path.splitext(p)[1].lower()
        if not e:
            e = f[f.index("*") + 1:-1]
            p += e
        try:
            self.export_to(p, self.cv.sel if only and self.cv.sel else None)
            self.say("Exportiert: " + os.path.basename(p))
        except Exception as x:
            QMessageBox.warning(self, "Exportieren", str(x))

    def export_to(self, p, items=None):
        d = self.cv.doc
        e = os.path.splitext(p)[1].lower()
        if e == ".svg":
            files.save_svg(d, p, items)
        elif e == ".dxf":
            files.save_dxf(d, p, items)
        elif e in (".png", ".jpg", ".jpeg"):
            crop = G.bbox([s for i in items for s in i.subs()]) if items else None
            if not render(d, 300, True, items, transparent=e == ".png", crop=crop).save(p, quality=-1 if e == ".png" else 94):
                raise OSError("Datei konnte nicht geschrieben werden.")
        elif e == ".pdf":
            from PyQt6.QtCore import QMarginsF, QSizeF
            from PyQt6.QtGui import QPdfWriter
            w = QPdfWriter(p)
            W, H = d.size()
            w.setPageSize(QPageSize(QSizeF(W, H), QPageSize.Unit.Millimeter, matchPolicy=QPageSize.SizeMatchPolicy.ExactMatch))
            w.setPageMargins(QMarginsF(0, 0, 0, 0))
            w.setResolution(1200)
            q = QPainter(w)
            q.scale(1200 / 25.4, 1200 / 25.4)
            paint_doc(q, d, True, items)
            q.end()
        elif e in (".plt", ".hpgl"):
            from . import cutter as C
            open(p, "w", encoding="utf-8", newline="\n").write(C.hpgl(C.build(C.collect(d, "line", items), {}), d.size()[1]))
        else:
            raise ValueError("Unbekanntes Exportformat: " + e)

    def print(self):
        from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
        d = self.cv.doc
        bleed, ok = QInputDialog.getDouble(self, "Drucken", "Füllungen über die Schnittkante hinaus drucken (Anschnitt in mm):", self.cfg.get("bleed", 1.0), 0, 10, 1)
        if not ok:
            return
        self.set_cfg("bleed", bleed)
        pr = QPrinter(QPrinter.PrinterMode.HighResolution)
        W, H = d.size()
        pr.setFullPage(True)
        if d.page["media"] in ("DIN A3", "DIN A4", "DIN A5", "DIN A6", "Letter", "Legal"):
            pr.setPageSize(QPageSize(getattr(QPageSize.PageSizeId, d.page["media"].split()[-1])))
        pr.setPageOrientation(QPageLayout.Orientation.Landscape if d.page["landscape"] else QPageLayout.Orientation.Portrait)
        if QPrintDialog(pr, self).exec() != QDialog.DialogCode.Accepted:
            return
        q = QPainter(pr)
        k = pr.resolution() / 25.4
        q.scale(k, k)                       # immer Originalgröße, sonst passen die Passermarken nicht
        paint_doc(q, d, False, None, bleed)
        q.end()

    # ---------- Sicherung ----------
    def auto_path(self, cv):
        return os.path.join(self.auto_dir, f"{os.getpid()}-{id(cv)}.plott")

    def drop_auto(self, cv):
        try:
            os.remove(self.auto_path(cv))
        except OSError:
            pass

    def autosave(self):
        for i in range(self.tabs.count()):
            c = self.tabs.widget(i)
            if c.doc.dirty and c.doc.items:
                try:
                    with open(self.auto_path(c), "wb") as f:
                        f.write(c.doc.dumps())
                except OSError:
                    pass

    def recover(self):
        """Sicherungen abgestürzter Sitzungen anbieten."""
        old = []
        for n in os.listdir(self.auto_dir):
            pid = n.split("-")[0]
            if n.endswith((".plott", ".cutout")) and pid.isdigit() and not alive(int(pid)):
                old.append(os.path.join(self.auto_dir, n))
        if not old:
            return
        r = QMessageBox.question(self, APP, f"Es gibt {len(old)} nicht gespeicherte Entwürfe aus einer früheren Sitzung. Wiederherstellen?")
        for p in old:
            if r == QMessageBox.StandardButton.Yes:
                try:
                    d = Doc.load(p)
                    d.path, d.dirty = None, True
                    self.add_doc(d, "● Wiederhergestellt")
                except Exception:
                    continue
            os.remove(p)

    def close_tab(self, i):
        c = self.tabs.widget(i)
        if not self.ask_save(c):
            return
        self.drop_auto(c)
        if self.tabs.count() == 1:
            self.add_doc(Doc())
        self.tabs.removeTab(self.tabs.indexOf(c))

    def ask_save(self, c):
        if not c.doc.dirty or not c.doc.items:
            return True
        self.tabs.setCurrentWidget(c)
        B = QMessageBox.StandardButton
        r = QMessageBox.question(self, APP, "Änderungen speichern?", B.Save | B.Discard | B.Cancel)
        return self.save() if r == B.Save else r == B.Discard

    def closeEvent(self, e):
        if self.switching:
            e.accept()
            return
        for i in range(self.tabs.count()):
            if not self.ask_save(self.tabs.widget(i)):
                e.ignore()
                return
        for i in range(self.tabs.count()):
            self.drop_auto(self.tabs.widget(i))
        e.accept()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.open_path(u.toLocalFile())

    # ---------- Hilfe ----------
    def help(self):
        d = QDialog(self)
        d.setWindowTitle("Kurzanleitung")
        d.resize(620, 640)
        t = QTextBrowser()
        t.setHtml(help_text(self.lang))
        QVBoxLayout(d).addWidget(t)
        d.show()

    def cutting(self):
        from .cutpanel import JobDialog
        return any(j.running for j in self.findChildren(JobDialog))

    def updates(self, info=None):
        from .update import UpdateDialog
        UpdateDialog(self, info if isinstance(info, dict) else None).exec()

    def update_found(self, info):
        """Dezenter Hinweis unten in der Leiste statt eines Fensters."""
        self.upd = info
        self.upd_btn.setText(f"Update {info['name']} verfügbar")
        tips.set_tip(self.upd_btn, "Update", "Zeigt, was neu ist. Installiert wird erst, wenn du zustimmst.")
        try:
            self.upd_btn.clicked.disconnect()
        except TypeError:
            pass
        self.upd_btn.clicked.connect(lambda: self.updates(info))
        self.upd_btn.show()

    def donate(self):
        if not QDesktopServices.openUrl(QUrl(SPENDEN)):
            QMessageBox.information(self, APP, "Der Browser ließ sich nicht öffnen. Hier ist die Adresse zum Kopieren:\n\n" + SPENDEN)

    def about(self):
        de = f"<h3>{APP} {__version__}</h3><p>© 2026 Sascha Pape</p><p>Freies Gestaltungs- und Schneideprogramm für Schneideplotter unter Linux und Windows.</p>" \
             "<p>Lizenz: GPL 3 oder neuer. Enthält svgelements, pyembroidery und Hershey-Fonts (MIT-Lizenz). Dank an das Projekt inkscape-silhouette, das die Gerätebefehle erforscht hat.</p>" \
             "<p>Unabhängiges Projekt ohne Verbindung zu Silhouette America, Inc. oder Graphtec. Gerätenamen gehören ihren Eigentümern und dienen nur der Angabe der Verträglichkeit.</p>"
        en = f"<h3>{APP} {__version__}</h3><p>© 2026 Sascha Pape</p><p>Free design and cutting program for vinyl cutters on Linux and Windows.</p>" \
             "<p>License: GPL 3 or later. Contains svgelements, pyembroidery and Hershey fonts (MIT license). Thanks to the inkscape-silhouette project, which researched the device commands.</p>" \
             "<p>Independent project, not affiliated with Silhouette America, Inc. or Graphtec. Device names belong to their owners and only indicate compatibility.</p>"
        QMessageBox.about(self, "Über " + APP, en if self.lang == "en" else de)


HELP_EN = """<h2>Getting started</h2>
<ol><li><b>Page:</b> choose cutter and mat.</li><li><b>Design:</b> pick a tool on the left or drag a file onto the window.</li>
<li><b>Cut:</b> choose material and tool, first <i>Test cut</i>, then <i>Cut</i>.</li></ol>
<h3>Controls</h3><ul><li>The mouse wheel zooms, space bar or middle button pans the view.</li>
<li>Shift-click selects several objects. Ctrl-click picks an object inside a group.</li>
<li>Alt while dragging makes a copy. Arrow keys: 1 mm, with Shift 10 mm, with Alt 0.1 mm.</li>
<li>Double-click a shape to edit its points.</li></ul>
<h3>Setting up material</h3><p>The values for force and speed are starting points. Blades and materials differ, so make a test cut for every new material.
When it fits, save the values as a custom material.</p>
<h3>Print and cut</h3><p>Under <i>Page</i> choose paper size and registration marks, print at original size, place the sheet flush at the top left of the mat, cut.
The black marks must stay clear of any design.</p>
<h3>Several colours or tools</h3><p>Under <i>Cut</i> choose "By line colour". Each colour gets its own settings or can be switched off.
"Second action" runs the same lines twice, for example pen first, then blade.</p>
<h3>Cutter not found</h3><p>Unplug the device and plug it in again after installation. The access rule is in <code>/usr/lib/udev/rules.d/70-plottinator.rules</code>.
No other program may be connected to the cutter at the same time.</p>
<h3>Bluetooth</h3><p>Pair the cutter in your system's Bluetooth settings and click <i>Search</i>. If nothing is found via USB or pairing, Plottinator also searches via Bluetooth LE.
If you have problems, the USB cable is the most reliable way.</p>"""
HELP = """<h2>Erste Schritte</h2>
<ol><li><b>Seite:</b> Plotter und Matte wählen.</li><li><b>Gestalten:</b> links ein Werkzeug nehmen oder eine Datei auf das Fenster ziehen.</li>
<li><b>Schneiden:</b> Material und Werkzeug wählen, zuerst <i>Testschnitt</i>, dann <i>Schneiden</i>.</li></ol>
<h3>Bedienung</h3><ul><li>Mausrad zoomt, Leertaste oder mittlere Taste schiebt die Ansicht.</li>
<li>Umschalt beim Klicken wählt mehrere Objekte. Strg-Klick greift ein Objekt in einer Gruppe.</li>
<li>Alt beim Verschieben legt eine Kopie an. Pfeiltasten: 1 mm, mit Umschalt 10 mm, mit Alt 0,1 mm.</li>
<li>Doppelklick auf eine Form öffnet die Punkte.</li></ul>
<h3>Material einstellen</h3><p>Die Werte für Druck und Tempo sind Startwerte. Messer und Material unterscheiden sich, deshalb vor jedem neuen Material einen Testschnitt machen.
Passt er, die Werte als eigenes Material speichern.</p>
<h3>Drucken und Schneiden</h3><p>Unter <i>Seite</i> Papiergröße und Passermarken einschalten, in Originalgröße drucken, Blatt oben links bündig auf die Matte legen, schneiden.
Schwarze Marken müssen frei von Motiven bleiben.</p>
<h3>Mehrere Farben oder Werkzeuge</h3><p>Unter <i>Schneiden</i> „Nach Linienfarbe“ wählen. Jede Farbe bekommt eigene Einstellungen oder wird abgewählt.
Mit „Zweite Aktion“ laufen dieselben Linien zweimal, etwa erst Stift, dann Messer.</p>
<h3>Plotter wird nicht gefunden</h3><p>Gerät nach der Installation einmal aus- und einstecken. Die Zugriffsregel liegt in <code>/usr/lib/udev/rules.d/70-plottinator.rules</code>.
Kein anderes Programm darf gleichzeitig mit dem Plotter verbunden sein.</p>
<h3>Bluetooth</h3><p>Den Plotter in den Bluetooth-Einstellungen des Systems koppeln und auf <i>Suchen</i> klicken. Ist über USB und Kopplung nichts da, sucht Plottinator auch über Bluetooth LE.
Bei Problemen ist das USB-Kabel der sicherste Weg.</p>"""


def help_text(lang):
    """Hilfe mit den Hinweisen des jeweiligen Systems."""
    t = HELP_EN if lang == "en" else HELP
    a, b = ("<h3>Cutter not found</h3><p>", "\nNo other") if lang == "en" else ("<h3>Plotter wird nicht gefunden</h3><p>", "\nKein anderes")
    i, j = t.index(a) + len(a), t.index(b)
    if sys.platform == "win32":
        n = ("Switch the cutter on and connect it by USB. Windows sets it up by itself, no extra driver is needed. In Device Manager it appears as \"USB Printing Support\". Close Silhouette Studio while cutting." if lang == "en" else
             "Plotter einschalten und per USB anschließen. Windows richtet ihn selbst ein, ein Zusatztreiber ist nicht nötig. Im Geräte-Manager erscheint er als „USB-Druckerunterstützung“. Silhouette Studio beim Schneiden schließen.")
    elif appimage.ACTIVE:
        n = ("Choose <i>Help → Set up AppImage</i> once to allow USB access, then unplug the device and plug it in again." if lang == "en" else
             "Einmal <i>Hilfe → AppImage einrichten</i> wählen, damit der USB-Zugriff erlaubt ist, danach das Gerät aus- und wieder einstecken.")
    else:
        return t
    return t[:i] + n + t[j:]


def ui_font(app):
    """Mitgelieferte Oberflächenschrift Inter, sonst die des Systems."""
    d = os.path.join(os.path.dirname(__file__), "oberflaeche")
    if os.path.isdir(d):
        for n in os.listdir(d):
            QFontDatabase.addApplicationFont(os.path.join(d, n))
    if "Inter" in QFontDatabase.families():
        f = QFont("Inter")
        f.setPixelSize(13)
        app.setFont(f)


def alive(pid):
    if sys.platform == "win32":
        from .windows import alive as win_alive
        return win_alive(pid)
    return os.path.exists(f"/proc/{pid}")


def started():
    """Dem Startskript melden, dass das Fenster steht (sonst versucht es abgesicherte Starts)."""
    m = os.environ.get("PLOTTINATOR_MARKE")
    if m:
        try:
            open(m, "w").close()
        except OSError:
            pass


def main():
    if sys.platform == "win32":
        from .windows import start
        start()
    QApplication.setApplicationName("plottinator")
    QApplication.setDesktopFileName("plottinator")
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(APP)
    app.setStyle("Fusion")
    ui_font(app)
    ic = os.path.join(os.path.dirname(__file__), "plottinator.svg")
    app.setWindowIcon(QIcon(ic))
    if "--deinstallieren" in app.arguments():
        from .entfernen import Remove
        try:
            cfg = json.load(open(os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation), "plottinator", "einstellungen.json"), encoding="utf-8"))
        except (OSError, ValueError):
            cfg = {}
        sprache.apply(app, sprache.guess(cfg))
        QTimer.singleShot(0, started)
        Remove().exec()
        return
    app.fenster = Window()

    def hook(t, v, tb):
        """Fehler anzeigen statt abstürzen; vorher sichern."""
        s = "".join(traceback.format_exception(t, v, tb))
        sys.stderr.write(s)
        w = app.fenster
        w.autosave()
        b = QMessageBox(QMessageBox.Icon.Warning, APP, "Da ist etwas schiefgegangen. Dein Entwurf wurde gesichert, du kannst weiterarbeiten.", parent=w)
        b.setDetailedText(s)
        b.exec()
    sys.excepthook = hook
    w = app.fenster
    app.aboutToQuit.connect(lambda: app.fenster.hints.stop())
    w.showMaximized()
    QTimer.singleShot(0, started)
    w.recover()
    if appimage.ACTIVE and not w.cfg.get("appimage"):
        QTimer.singleShot(600, lambda: app.fenster.setup_appimage())
    def nachsehen():
        from . import update
        update.auto(app.fenster, lambda i: app.fenster.update_found(i))
    QTimer.singleShot(4000, nachsehen)
    for p in app.arguments()[1:]:
        if os.path.exists(p):
            w.open_path(p)
    del w
    r = app.exec()
    sys.excepthook = sys.__excepthook__
    del app.fenster             # Fenster vor der Anwendung abbauen
    sys.exit(r)
