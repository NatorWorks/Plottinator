"""Bausteine für die Bedienfelder."""
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout, QWidget)

from . import icons
from .sprache import Combo, T
from .tips import BUTTONS, FIELDS, set_tip

SWATCHES = ["#000000", "#ffffff", "#d62828", "#f77f00", "#fcbf49", "#2a9d5c", "#0b7a75", "#1d4ed8", "#7e22ce", "#e0008a", "#8d5524", "#8a9593"]


def num(v=0.0, lo=-1e4, hi=1e4, dec=2, step=1.0, suffix="", slot=None, tip=""):
    w = QDoubleSpinBox() if dec else QSpinBox()
    if dec:
        w.setDecimals(dec)
        w.setSingleStep(step)
    w.setRange(lo if dec else int(lo), hi if dec else int(hi))
    w.setValue(v if dec else int(v))
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)
    w.setMinimumWidth(80)
    w.setToolTip(tip)
    if slot:
        w.valueChanged.connect(slot)
    return w


def combo(items, slot=None, cur=0):
    w = Combo()
    w.addItems(items)
    w.setCurrentIndex(cur)
    w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    w.setMinimumContentsLength(8)
    if slot:
        w.currentIndexChanged.connect(slot)
    return w


def check(t, on=False, slot=None):
    w = QCheckBox(t)
    w.setChecked(on)
    if slot:
        w.toggled.connect(slot)
    return w


def btn(t, slot, primary=False, tip=""):
    w = QPushButton(t)
    w.clicked.connect(lambda *_: slot())
    if primary:
        w.setObjectName("primary")
    ic, text = BUTTONS.get(t, (None, ""))
    if ic and not primary:
        w.setText(" " + T(t))
        icons.bind(w, ic)
        w.setIconSize(QSize(18, 18))
    if tip or text:
        set_tip(w, t.rstrip(" …"), text or tip)
    return w


def tile(ic, t, slot, tip="", key="", small=False):
    """Schaltfläche mit Symbol, bei small ohne Beschriftung."""
    w = QToolButton()
    w.setObjectName("tile")
    w.setText(t)
    w.setIconSize(QSize(24, 24) if small else QSize(28, 28))
    w.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if small else Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    icons.bind(w, ic)
    w.clicked.connect(lambda *_: slot())
    set_tip(w, t, tip, key)
    return w


def field_tips(root):
    """Erklärungen an beschriftete Eingabefelder hängen."""
    for f in root.findChildren(QFormLayout):
        for i in range(f.rowCount()):
            a, b = f.itemAt(i, QFormLayout.ItemRole.LabelRole), f.itemAt(i, QFormLayout.ItemRole.FieldRole)
            if a and b and isinstance(a.widget(), QLabel) and b.widget():
                t = a.widget().property("de") or a.widget().text()
                if t in FIELDS:
                    for w in (a.widget(), b.widget()):
                        set_tip(w, t, FIELDS[t])


def row(*ws, stretch=False):
    w = QWidget()
    q = QHBoxLayout(w)
    q.setContentsMargins(0, 0, 0, 0)
    q.setSpacing(5)
    for x in ws:
        q.addWidget(QLabel(x) if isinstance(x, str) else x)
    if stretch:
        q.addStretch()
    return w


def label(t, small=False):
    w = QLabel(t)
    w.setWordWrap(True)
    if small:
        w.setObjectName("hint")
    return w


class ColorButton(QPushButton):
    picked = pyqtSignal(str)

    def __init__(self, c="#000000"):
        super().__init__()
        self.set(c)
        self.setFixedHeight(26)
        self.clicked.connect(self.choose)

    def set(self, c):
        self.c = c
        self.setStyleSheet(f"background:{c};border:1px solid rgba(100,115,130,.45);border-radius:7px;min-width:40px;min-height:0;padding:0")
        self.setToolTip(c)

    def choose(self):
        q = QColorDialog.getColor(QColor(self.c), self, "Farbe wählen")
        if q.isValid():
            self.set(q.name())
            self.picked.emit(self.c)


class Panel(QScrollArea):
    """Scrollbares Bedienfeld mit Überschrift und Abschnitten."""

    def __init__(self, title):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        w = QWidget()
        w.setObjectName("panel")
        self.v = QVBoxLayout(w)
        self.v.setContentsMargins(14, 12, 14, 14)
        self.v.setSpacing(10)
        t = QLabel(title)
        t.setObjectName("title")
        self.v.addWidget(t)
        self.setWidget(w)

    def add(self, *ws):
        for w in ws:
            self.v.addWidget(w)
        return ws[0]

    def section(self, title):
        b = QGroupBox(title)
        f = QFormLayout(b)
        f.setContentsMargins(8, 8, 8, 8)
        f.setSpacing(6)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.v.addWidget(b)
        return f

    def done(self):
        self.v.addStretch()
        field_tips(self)
        return self


class ParamForm(QWidget):
    """Formular aus einer Parameterbeschreibung (siehe ops.EFFECTS)."""
    changed = pyqtSignal()

    def __init__(self, spec, saved=None):
        super().__init__()
        f = QFormLayout(self)
        f.setContentsMargins(0, 0, 0, 0)
        f.setSpacing(6)
        f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.get = {}
        sig = lambda *_: self.changed.emit()
        saved = saved or {}
        for k, v in spec.items():
            kind, text, start = v[:3]
            if k in saved and kind != "c":
                start = saved[k]
            if kind in ("f", "i"):
                span = v[4] - v[3]
                w = num(start, v[3], v[4], 2 if kind == "f" else 0, 0.01 if span < 2 else 0.5 if span < 1000 else 1, slot=sig)
                self.get[k] = w.value
            elif kind == "b":
                w = check(text, start, sig)
                self.get[k] = w.isChecked
                f.addRow(w)
                continue
            elif kind == "c":
                w = combo(start, sig, start.index(saved[k]) if saved.get(k) in start else v[3] if len(v) > 3 else 0)
                self.get[k] = w.currentText
            elif kind == "file":
                e = QLineEdit(start)
                b = QPushButton("…")
                b.setFixedWidth(30)
                b.clicked.connect(lambda _, e=e: (lambda p: p and e.setText(p))(QFileDialog.getOpenFileName(self, "CSV wählen", "", "CSV (*.csv *.txt)")[0]))
                e.textChanged.connect(sig)
                self.get[k] = e.text
                w = row(e, b)
            else:
                w = ColorButton(start)
                w.picked.connect(sig)
                self.get[k] = lambda w=w: w.c
            f.addRow(text, w)

    def values(self):
        return {k: g() for k, g in self.get.items()}
