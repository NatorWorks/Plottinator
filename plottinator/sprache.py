"""Umschaltbare Oberfläche: Deutsch ist die Quelle, Englisch kommt aus englisch.txt.

Intern arbeitet das Programm immer mit den deutschen Bezeichnungen (Materialien, Formen, Effekte), damit
gespeicherte Entwürfe in beiden Sprachen gleich bleiben. Übersetzt wird erst beim Anzeigen: install()
legt sich dafür vor die Qt-Aufrufe, die Text auf den Bildschirm bringen."""
import functools
import os
import re

from PyQt6 import QtWidgets as W
from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator, Qt
from PyQt6.QtGui import QAction

LANG = "de"
_exact, _pat, _qt = {}, [], None


def _load():
    with open(os.path.join(os.path.dirname(__file__), "englisch.txt"), encoding="utf-8") as f:
        for ln in f:
            if "⇒" not in ln:
                continue
            a, b = ln.rstrip("\n").split("⇒", 1)
            if "{}" in a:
                rx = re.compile("([^\n]+?)".join(re.escape(x) for x in a.split("{}")) + r"\Z")
                _pat.append((len(a.replace("{}", "")), rx, b))
            else:
                _exact[a] = b
    _pat.sort(key=lambda p: -p[0])


_load()


@functools.lru_cache(4000)
def _en(s):
    if s in _exact:
        return _exact[s]
    if "\n" in s:
        return "\n".join(_en(x) for x in s.split("\n"))
    t = s.strip()
    if t != s and t:
        return s.replace(t, _en(t), 1)
    if s.startswith("• "):
        return "• " + _en(s[2:])
    if "Strg+" in s:
        return s.replace("Strg", "Ctrl").replace("Umschalt", "Shift")
    for _, rx, b in _pat:
        m = rx.match(s)
        if m:
            it = iter(m.groups())
            return re.sub(r"\{\}", lambda _: _en(next(it)), b)
    return s


def T(s):
    """Text in der gewählten Sprache."""
    return _en(s) if LANG == "en" and isinstance(s, str) and s else s


def komma():
    return "." if LANG == "en" else ","


class Combo(W.QComboBox):
    """Auswahlfeld, das übersetzt anzeigt, nach außen aber die deutschen Bezeichnungen führt."""

    def addItem(self, s, *_):
        super().addItem(T(s), s)

    def addItems(self, xs):
        for s in xs:
            self.addItem(s)

    def setItemText(self, i, s):
        super().setItemText(i, T(s))
        self.setItemData(i, s)

    def findText(self, s, *_):
        return self.findData(s)

    def currentText(self):
        i = self.currentIndex()
        shown = super().currentText()
        if self.isEditable():
            i = super().findText(shown, Qt.MatchFlag.MatchFixedString)
        d = self.itemData(i) if i >= 0 else None
        return d if d is not None else shown

    def setCurrentText(self, s):
        i = self.findData(s)
        if i >= 0:
            self.setCurrentIndex(i)
            if self.isEditable():
                self.setEditText(self.itemText(i))
        elif self.isEditable():
            self.setEditText(s)


def _wrap(cls, name, static=False, only=None):
    """Alle Textargumente (oder nur die Positionen in only) vor dem Aufruf übersetzen."""
    org = getattr(cls, name)

    @functools.wraps(org, assigned=("__name__", "__doc__"), updated=())
    def f(*a, **k):
        a = [T(x) if isinstance(x, str) and (only is None or i in only) else x for i, x in enumerate(a)]
        return org(*a, **k)
    setattr(cls, name, staticmethod(f) if static else f)


def install():
    if getattr(W.QLabel, "_plottinator", False):
        return
    W.QLabel._plottinator = True
    for c in (W.QLabel, W.QPushButton, W.QCheckBox, W.QGroupBox, W.QMessageBox, W.QListWidgetItem, QAction):
        _wrap(c, "__init__")
    for c, names in ((W.QLabel, ("setText",)), (W.QAbstractButton, ("setText",)), (W.QWidget, ("setWindowTitle", "setToolTip", "setAccessibleName", "setAccessibleDescription")),
                     (W.QLineEdit, ("setPlaceholderText",)), (W.QPlainTextEdit, ("setPlaceholderText",)), (W.QMessageBox, ("setText", "setInformativeText", "addButton")),
                     (W.QMenuBar, ("addMenu",)), (W.QMenu, ("addMenu", "addAction")), (W.QStatusBar, ("showMessage",)), (W.QTabWidget, ("addTab", "setTabText"))):
        for n in names:
            _wrap(c, n)
    for n in ("information", "warning", "question", "about"):
        _wrap(W.QMessageBox, n, True)
    for n in ("getText", "getInt", "getDouble"):
        _wrap(W.QInputDialog, n, True, (1, 2))
    for n in ("getOpenFileName", "getOpenFileNames", "getSaveFileName"):
        _wrap(W.QFileDialog, n, True, (1, 3))
    item = W.QInputDialog.getItem

    def get_item(parent, title, text, items, *a):
        items = list(items)
        shown = [T(x) for x in items]
        r, ok = item(parent, T(title), T(text), shown, *a)
        return (items[shown.index(r)] if r in shown else r), ok
    W.QInputDialog.getItem = staticmethod(get_item)
    row = W.QFormLayout.addRow

    def add_row(self, *a):
        if a and isinstance(a[0], str):
            lb = W.QLabel(a[0])
            lb.setProperty("de", a[0])          # Schlüssel für die Hinweistexte
            a = (lb, *a[1:])
        return row(self, *a)
    W.QFormLayout.addRow = add_row


def apply(app, lang):
    """Sprache setzen, auch für Qt-eigene Schaltflächen und Zahlenfelder."""
    global LANG, _qt
    LANG = "en" if lang == "en" else "de"
    if _qt is not None:
        app.removeTranslator(_qt)
        _qt = None
    if LANG == "de":
        t = QTranslator(app)
        if t.load(QLocale(QLocale.Language.German), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(t)
            _qt = t
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom) if LANG == "en" else QLocale(QLocale.Language.German))


def guess(cfg):
    """Startsprache: gespeicherte Wahl, sonst Systemsprache; wer das Programm schon nutzte, behält Deutsch."""
    return cfg.get("lang") or ("de" if cfg or QLocale.system().language() == QLocale.Language.German else "en")
