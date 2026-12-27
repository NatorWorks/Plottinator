"""Zeichenfläche mit Werkzeugen."""
import base64
import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QCursor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen,
                         QPixmap, QPolygonF, QRadialGradient, QTransform)
from PyQt6.QtWidgets import QWidget
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from . import effects as E
from . import geom as G
from .geom import Sub
from .model import MATS, Item
from .sprache import komma
from .text import from_qpath, to_qpath

RULER = 22
PATTERNS = ["Streifen", "Punkte", "Karo", "Gitter", "Zickzack", "Schachbrett", "Sterne"]
_pix = {}


def pattern(f):
    """Musterkachel; s ist die Kachelgröße in mm."""
    key = (f.get("name"), f.get("c"), f.get("c2"), f.get("png", "")[:200], len(f.get("png", "")))
    if key in _pix:
        return _pix[key]
    if f.get("png"):
        im = QImage.fromData(base64.b64decode(f["png"]))
    else:
        im = QImage(64, 64, QImage.Format.Format_ARGB32)
        im.fill(QColor(f.get("c2", "#ffffff")))
        p = QPainter(im)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(f.get("c", "#d62828"))
        n = f.get("name")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        if n == "Streifen":
            p.drawPolygon(QPolygonF([QPointF(*q) for q in ((0, 32), (32, 0), (64, 0), (0, 64))]))
            p.drawPolygon(QPolygonF([QPointF(*q) for q in ((64, 32), (64, 64), (32, 64))]))
        elif n == "Punkte":
            for x, y in ((16, 16), (48, 48)):
                p.drawEllipse(QPointF(x, y), 10, 10)
        elif n == "Karo":
            c.setAlpha(120)
            p.setBrush(c)
            p.drawRect(0, 0, 32, 64)
            p.drawRect(0, 0, 64, 32)
        elif n == "Gitter":
            p.drawRect(0, 0, 64, 6)
            p.drawRect(0, 0, 6, 64)
        elif n == "Zickzack":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(c, 9))
            for y in (0, 32, 64):
                p.drawPolyline(QPolygonF([QPointF(0, y + 8), QPointF(32, y - 8), QPointF(64, y + 8)]))
        elif n == "Schachbrett":
            p.drawRect(0, 0, 32, 32)
            p.drawRect(32, 32, 32, 32)
        else:
            p.drawPath(to_qpath(E.flex_subs("Stern", {}, (12, 12, 40, 40))))
        p.end()
    _pix[key] = im
    return im


def brush_for(it, rect):
    f = it.fill
    if not f:
        return Qt.BrushStyle.NoBrush
    if f["t"] == "solid":
        return QBrush(QColor(f["c"]))
    c = rect.center()
    if f["t"] == "lin":
        a = math.radians(f.get("a", 0))
        dx, dy = math.cos(a) * rect.width() / 2, math.sin(a) * rect.height() / 2
        g = QLinearGradient(c.x() - dx, c.y() - dy, c.x() + dx, c.y() + dy)
    elif f["t"] == "rad":
        g = QRadialGradient(c, max(rect.width(), rect.height()) / 2)
    else:
        im = pattern(f)
        b = QBrush(im)
        k = f.get("s", 10) / max(1, im.width())
        b.setTransform(QTransform(k, 0, 0, k, rect.x(), rect.y()))
        return b
    g.setColorAt(0, QColor(f["c"]))
    g.setColorAt(1, QColor(f["c2"]))
    return QBrush(g)


def qpath(it):
    subs = it.subs()
    c = getattr(it, "_qp", None)
    if c is None or len(c[0]) != len(subs) or any(a is not b for a, b in zip(c[0], subs)):
        c = (list(subs), to_qpath(subs))
        it._qp = c
    return c[1]


def qimage(it):
    c = getattr(it, "_qi", None)
    if c is None or c[0] is not it.png:
        im = QImage.fromData(it.png)
        c = (it.png, im)
        it._qi = c
    return c[1]


def paint_item(p, it, cutlines=True, min_pen=0.0, bleed=0.0, prints=True):
    if it.kind == "group":
        for c in it.children:
            paint_item(p, c, cutlines, min_pen, bleed, prints)
        return
    p.save()
    p.setOpacity(p.opacity() * it.alpha)
    if it.kind == "image":
        p.setTransform(QTransform(*it.m), True)
        p.drawImage(QRectF(0, 0, *it.size), qimage(it))
        p.restore()
        return
    path = qpath(it)
    if it.fill and prints:
        b = brush_for(it, path.boundingRect())
        if bleed and it.fill["t"] == "solid":
            p.strokePath(path, QPen(b, bleed * 2))
        p.fillPath(path, b)
    if cutlines or (it.sw > 0.35 and prints):
        pen = QPen(QColor(it.stroke), max(it.sw, min_pen))
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        if it.dash and pen.widthF() > 0:
            v = [float(x) / pen.widthF() for x in it.dash.replace(",", " ").split()]
            if len(v) % 2 == 0:
                pen.setDashPattern(v)
        p.strokePath(path, pen)
    p.restore()


class Canvas(QWidget):
    changed = pyqtSignal()          # Auswahl oder Inhalt geändert
    status = pyqtSignal(str)
    text_requested = pyqtSignal()
    mouse_at = pyqtSignal(float, float)

    def __init__(self, doc, settings):
        super().__init__()
        self.doc, self.cfg = doc, settings
        self.sel = []
        self.zoom, self.off = 2.0, QPointF(60, 50)
        self.tool, self.flex, self.stone = "select", "Stern", 2.8
        self.preview, self.sim, self.grid_pts = [], None, None
        self.nodes, self.drag, self.pts, self.pen = set(), None, [], []
        self.xf = None                 # Vorschau-Verschiebung während des Ziehens
        self.space = False
        self.hover = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(300, 200)
        self._fitted = False

    # Koordinaten
    def to_doc(self, q):
        return (q.x() - self.off.x()) / self.zoom, (q.y() - self.off.y()) / self.zoom

    def to_scr(self, x, y):
        return QPointF(x * self.zoom + self.off.x(), y * self.zoom + self.off.y())

    def fit(self, bx=None):
        w, h = self.doc.size()
        bx = bx or (0, 0, w, min(h, w * 2.2))
        W, H = self.width() - RULER - 50, self.height() - RULER - 50
        self.zoom = max(.05, min(60, min(W / max(1, bx[2] - bx[0]), H / max(1, bx[3] - bx[1]))))
        self.off = QPointF(RULER + 25 + W / 2 - (bx[0] + bx[2]) / 2 * self.zoom, RULER + 25 + H / 2 - (bx[1] + bx[3]) / 2 * self.zoom)
        self.update()

    def resizeEvent(self, e):
        if not self._fitted and self.width() > 320:
            self._fitted = True
            self.fit()

    def zoom_by(self, f, at=None):
        at = at or QPointF(self.width() / 2, self.height() / 2)
        x, y = self.to_doc(at)
        self.zoom = max(.05, min(200, self.zoom * f))
        self.off = QPointF(at.x() - x * self.zoom, at.y() - y * self.zoom)
        self.update()

    # Auswahl
    def container(self, it, where=None):
        where = self.doc.items if where is None else where
        for q in where:
            if q is it:
                return where
            if q.kind == "group":
                r = self.container(it, q.children)
                if r is not None:
                    return r
        return None

    def set_sel(self, items):
        self.sel = list(items)
        self.nodes = set()
        self.grid_pts = None
        if self.tool == "grid":
            self.init_grid()
        self.update()
        self.changed.emit()

    def restore_sel(self):
        ids = {i.uid for i in self.sel}
        found = []

        def walk(xs):
            for i in xs:
                if i.uid in ids:
                    found.append(i)
                elif i.kind == "group":
                    walk(i.children)
        walk(self.doc.items)
        self.set_sel(found)

    def sel_box(self):
        return G.bbox([s for i in self.sel for s in i.subs()])

    def selectable(self):
        return [i for i in self.doc.items if self.doc.visible(i) and not self.doc.locked(i)]

    def hit(self, x, y, deep=False):
        tol = 5 / self.zoom
        pool = self.selectable()
        if deep:
            pool = [q for i in pool for q in i.leaves()]
        for it in reversed(pool):
            for lf in it.leaves():
                qp = qpath(lf)
                r = qp.boundingRect().adjusted(-tol, -tol, tol, tol)
                if not r.contains(QPointF(x, y)):
                    continue
                if (lf.fill or lf.kind in ("image", "text")) and qp.contains(QPointF(x, y)):
                    return it
                if lf.kind == "text" and r.contains(QPointF(x, y)):
                    return it
                if qp.elementCount() < 4000:
                    st = QPainterPathStroker()
                    st.setWidth(2 * tol)
                    if st.createStroke(qp).contains(QPointF(x, y)):
                        return it
                elif qp.intersects(QRectF(x - tol, y - tol, 2 * tol, 2 * tol)):
                    return it
        # leere Formen auch über ihre Fläche greifbar
        for it in reversed(pool):
            if any(lf.kind == "path" and not lf.fill and any(s.closed for s in lf.subs()) and qpath(lf).contains(QPointF(x, y)) for lf in it.leaves()):
                return it
        return None

    # Einrasten
    def snap(self, x, y):
        t = 6 / self.zoom
        if self.cfg.get("snap_grid"):
            s = self.cfg.get("grid", 10)
            gx, gy = round(x / s) * s, round(y / s) * s
            x, y = (gx if abs(gx - x) < t * 2 else x), (gy if abs(gy - y) < t * 2 else y)
        for k, v in self.doc.guides:
            if k == "v" and abs(v - x) < t:
                x = v
            if k == "h" and abs(v - y) < t:
                y = v
        return x, y

    def snap_move(self, dx, dy):
        b = self.drag["box"]
        X = [b[0] + dx, (b[0] + b[2]) / 2 + dx, b[2] + dx]
        Y = [b[1] + dy, (b[1] + b[3]) / 2 + dy, b[3] + dy]
        t = 6 / self.zoom
        tx, ty = list(self.drag["sx"]), list(self.drag["sy"])
        if self.cfg.get("snap_grid"):
            s = self.cfg.get("grid", 10)
            tx += [round(v / s) * s for v in X]
            ty += [round(v / s) * s for v in Y]
        self.lines = []

        def best(vals, targets):
            c = min(((abs(a - q), q - a, q) for a in vals for q in targets), default=None)
            return (c[1], c[2]) if c and c[0] < t else (0, None)
        ax, lx = best(X, tx)
        ay, ly = best(Y, ty)
        self.lines = [("v", lx)] * (lx is not None) + [("h", ly)] * (ly is not None)
        return dx + ax, dy + ay

    def snap_targets(self):
        sx, sy = [v for k, v in self.doc.guides if k == "v"], [v for k, v in self.doc.guides if k == "h"]
        if self.cfg.get("snap_obj", True):
            w, h = self.doc.size()
            sx += [0, w / 2, w]
            sy += [0, h / 2, h]
            ids = {id(i) for i in self.sel}
            for i in self.selectable()[:200]:
                if id(i) not in ids and (b := i.bbox()):
                    sx += [b[0], (b[0] + b[2]) / 2, b[2]]
                    sy += [b[1], (b[1] + b[3]) / 2, b[3]]
        return sx, sy

    # Anfasser
    def handles(self):
        b = self.sel_box()
        if not b or self.tool != "select":
            return {}
        a, c = self.to_scr(b[0], b[1]), self.to_scr(b[2], b[3])
        x0, y0, x1, y1 = a.x() - 5, a.y() - 5, c.x() + 5, c.y() + 5
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        h = {"nw": (x0, y0), "ne": (x1, y0), "se": (x1, y1), "sw": (x0, y1), "rot": (mx, y0 - 26)}
        if x1 - x0 > 40:
            h.update(n=(mx, y0), s=(mx, y1))
        if y1 - y0 > 40:
            h.update(e=(x1, my), w=(x0, my))
        return {k: QPointF(*v) for k, v in h.items()}

    # ---------- Zeichnen ----------
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = self.cfg.get("dark")
        p.fillRect(self.rect(), QColor("#171b1f" if dark else "#e9edf0"))
        w, h = self.doc.size()
        T = QTransform(self.zoom, 0, 0, self.zoom, self.off.x(), self.off.y())
        p.setTransform(T)
        px = 1 / self.zoom
        mat = MATS.get(self.doc.page["mat"])
        if mat:
            r = QRectF(-12, -18, mat[0] + 24, mat[1] + 30)
            p.setPen(QPen(QColor("#5f8f88"), px))
            p.setBrush(QColor("#2f4442" if dark else "#c5ddd8"))
            p.drawRoundedRect(r, 6, 6)
            p.setBrush(QColor("#5f8f88"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPolygon(QPolygonF([QPointF(mat[0] / 2 - 4, -8), QPointF(mat[0] / 2 + 4, -8), QPointF(mat[0] / 2, -14)]))
            p.setBrush(QColor("#38504d" if dark else "#dcebe7"))
            p.drawRect(QRectF(0, 0, *mat))
        p.setPen(QPen(QColor("#8a9593"), px))
        p.setBrush(QColor(self.doc.page["color"]))
        p.drawRect(QRectF(0, 0, w, h))
        if self.cfg.get("show_grid", True):
            self.draw_grid(p, w, h, px)
        m = self.doc.page.get("margin", 0)
        if m:
            p.setPen(QPen(QColor("#e08a00"), px, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(m, m, w - 2 * m, h - 2 * m))
        if self.doc.page["regmarks"]:
            from .cutter import regmarks
            pg = self.doc.page
            for g in regmarks(w, h, pg["reg_inset"], pg["reg_len"], pg["reg_thick"], pg["regmarks"] == 4):
                p.fillPath(to_qpath([Sub.poly(g.exterior.coords, True)]), QColor("black"))
        ids = {id(i) for i in self.sel}

        def draw(it):
            if self.xf and id(it) in ids:
                p.save()
                p.setTransform(QTransform(*self.xf), True)
                paint_item(p, it, True, px * 1.3)
                p.restore()
            elif it.kind == "group" and self.xf:
                for c in it.children:
                    draw(c)
            else:
                paint_item(p, it, True, px * 1.3)
        for k in range(len(self.doc.layers)):
            for it in self.doc.items:
                if it.layer == k and self.doc.visible(it) and self.sim is None:
                    draw(it)
                elif it.layer == k and self.doc.visible(it):
                    p.setOpacity(.15)
                    draw(it)
                    p.setOpacity(1)
        p.setPen(QPen(QColor("#1289a7"), px, Qt.PenStyle.DashLine))
        big = 1e4
        for k, v in self.doc.guides + getattr(self, "lines", []) * bool(self.xf):
            p.drawLine(QPointF(v, -big) if k == "v" else QPointF(-big, v), QPointF(v, big) if k == "v" else QPointF(big, v))
        if self.preview:
            pen = QPen(QColor("#e0008a"), 1.6 * px)
            p.setPen(pen)
            p.setBrush(QColor(224, 0, 138, 28))
            for q in self.preview:
                p.drawPath(q)
        if self.sim:
            self.draw_sim(p, px)
        self.draw_tool(p, px)
        p.resetTransform()
        self.draw_sel(p)
        self.draw_rulers(p)
        p.end()

    def draw_grid(self, p, w, h, px):
        s = self.cfg.get("grid", 10)
        while s * self.zoom < 7:
            s *= 5
        c = QColor("#000000")
        for major in (False, True):
            c.setAlpha(34 if major else 14)
            p.setPen(QPen(c, px))
            st = s * (5 if major else 1)
            L = QPainterPath()
            for i in range(1, int(w / st) + 1):
                L.moveTo(i * st, 0)
                L.lineTo(i * st, h)
            for i in range(1, int(h / st) + 1):
                L.moveTo(0, i * st)
                L.lineTo(w, i * st)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(L)

    def draw_sim(self, p, px):
        left = self.sim["at"]
        cols = ["#d62828", "#1d4ed8", "#15803d", "#a16207", "#7e22ce", "#0e7490"]
        pos = np.zeros(2)
        for i, (a, paths) in enumerate(self.sim["steps"]):
            cut = QPen(QColor(cols[i % 6]), 1.8 * px)
            trav = QPen(QColor(120, 120, 120, 140), .8 * px, Qt.PenStyle.DashLine)
            for q in paths:
                L = float(np.hypot(*np.diff(q, axis=0).T).sum())
                p.setPen(trav)
                p.drawLine(QPointF(*pos), QPointF(*q[0]))
                p.setPen(cut)
                if L > left:
                    c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
                    tip = G.point_at(q, left)[0]
                    q = np.vstack([q[c < left], tip[None]])
                    p.drawPolyline(QPolygonF([QPointF(*v) for v in q]))
                    p.setBrush(QColor(cols[i % 6]))
                    p.drawEllipse(QPointF(*tip), 4 * px, 4 * px)
                    return
                p.drawPolyline(QPolygonF([QPointF(*v) for v in q]))
                left -= L
                pos = q[-1]

    def draw_tool(self, p, px):
        d = self.drag or {}
        p.setBrush(Qt.BrushStyle.NoBrush)
        acc = QColor("#0d857c")
        p.setPen(QPen(acc, 1.5 * px))
        k = d.get("k")
        if k == "band":
            p.setBrush(QColor(11, 122, 117, 30))
            p.drawRect(QRectF(QPointF(*d["a"]), QPointF(*d["b"])).normalized())
        elif k == "shape":
            p.drawPath(to_qpath(self.shape_subs(d)))
        elif k in ("line", "knife", "measure"):
            p.drawLine(QPointF(*d["a"]), QPointF(*d["b"]))
        if self.pts:
            if self.tool == "eraser":
                p.setPen(QPen(QColor(200, 60, 60, 110), self.cfg.get("eraser", 5), cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(*q) for q in self.pts]))
        if self.pen:
            n = [q for q in self.pen]
            s = Sub(n)
            p.drawPath(to_qpath([s]))
            if self.hover:
                p.setPen(QPen(acc, px, Qt.PenStyle.DashLine))
                q = QPainterPath(QPointF(*n[-1][:2]))
                q.cubicTo(QPointF(*n[-1][4:6]), QPointF(*self.hover), QPointF(*self.hover))
                p.drawPath(q)
            p.setPen(QPen(acc, 1.5 * px))
            p.setBrush(QColor("white"))
            for q in n:
                p.drawEllipse(QPointF(*q[:2]), 3.5 * px, 3.5 * px)
            p.drawLine(QPointF(*n[-1][2:4]), QPointF(*n[-1][4:6]))
        if self.tool == "grid" and self.grid_pts is not None:
            P = np.array(self.grid_pts)
            for i in range(4):
                p.drawPolyline(QPolygonF([QPointF(*q) for q in P[i]]))
                p.drawPolyline(QPolygonF([QPointF(*q) for q in P[:, i]]))
            p.setBrush(QColor("white"))
            for q in P.reshape(-1, 2):
                p.drawEllipse(QPointF(*q), 5 * px, 5 * px)
            p.setPen(QPen(QColor("#e0008a"), 1.5 * px))
            p.setBrush(Qt.BrushStyle.NoBrush)

    def draw_sel(self, p):
        acc = QColor("#0d857c")
        T = QTransform(self.zoom, 0, 0, self.zoom, self.off.x(), self.off.y())
        if self.tool == "nodes":
            for it in self.sel:
                if it.kind != "path":
                    continue
                for si, s in enumerate(it._subs):
                    for ni, n in enumerate(s.n):
                        a = self.to_scr(*n[:2])
                        on = (it.uid, si, ni) in self.nodes
                        if on:
                            p.setPen(QPen(acc, 1))
                            for c in (n[2:4], n[4:6]):
                                if np.abs(c - n[:2]).max() > 1e-6:
                                    b = self.to_scr(*c)
                                    p.drawLine(a, b)
                                    p.setBrush(acc)
                                    p.drawEllipse(b, 3.5, 3.5)
                        p.setPen(QPen(acc, 1.3))
                        p.setBrush(acc if on else QColor("white"))
                        smooth = np.abs(n[2:] - np.tile(n[:2], 2)).max() > 1e-6
                        p.drawEllipse(a, 4, 4) if smooth else p.drawRect(QRectF(a.x() - 3.5, a.y() - 3.5, 7, 7))
            return
        b = self.sel_box() if self.sel else None
        if not b:
            return
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(acc, 1, Qt.PenStyle.DashLine))
        if self.xf:
            q = QTransform(*self.xf) * T
            p.drawPolygon(q.map(QPolygonF([QPointF(b[0], b[1]), QPointF(b[2], b[1]), QPointF(b[2], b[3]), QPointF(b[0], b[3])])))
            return
        p.drawRect(QRectF(self.to_scr(b[0], b[1]), self.to_scr(b[2], b[3])).adjusted(-5, -5, 5, 5))
        for k, q in self.handles().items():
            p.setPen(QPen(acc, 1.4))
            p.setBrush(QColor("white"))
            if k == "rot":
                p.drawLine(QPointF(q.x(), q.y() + 5), QPointF(q.x(), q.y() + 26))
                p.setBrush(acc)
                p.drawEllipse(q, 5.5, 5.5)
            else:
                p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        p.setFont(QFont(self.font().family(), 9))
        u = 25.4 if self.cfg.get("unit") == "in" else 1
        t = f"{(b[2] - b[0]) / u:.1f} × {(b[3] - b[1]) / u:.1f} {'in' if u > 1 else 'mm'}".replace(".", komma())
        c = self.to_scr(b[2], b[3])
        r = p.fontMetrics().boundingRect(t).adjusted(-6, -3, 6, 3)
        r.moveTopRight(QPointF(c.x() + 6, c.y() + 12).toPoint())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(acc)
        p.drawRoundedRect(r, 4, 4)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, t)

    def draw_rulers(self, p):
        dark = self.cfg.get("dark")
        p.fillRect(0, 0, self.width(), RULER, QColor("#252b32" if dark else "#ffffff"))
        p.fillRect(0, 0, RULER, self.height(), QColor("#252b32" if dark else "#ffffff"))
        p.setPen(QColor("#8b98a5" if dark else "#7b8794"))
        p.setFont(QFont(self.font().family(), 7))
        u = 25.4 if self.cfg.get("unit") == "in" else 10 if self.cfg.get("unit") == "cm" else 1
        step = next((s for s in (.1, .5, 1, 5, 10, 50, 100, 500, 1000) if s * u * self.zoom >= 38), 1000)
        for ax in (0, 1):
            o = self.off.x() if ax == 0 else self.off.y()
            L = self.width() if ax == 0 else self.height()
            for i in range(math.floor((RULER - o) / (step * u * self.zoom)), math.ceil((L - o) / (step * u * self.zoom)) + 1):
                for k in range(5):
                    v = int(o + (i + k / 5) * step * u * self.zoom)
                    if v < RULER:
                        continue
                    n = 0 if k == 0 else RULER - 5
                    p.drawLine(v, n, v, RULER) if ax == 0 else p.drawLine(n, v, RULER, v)
                v = int(o + i * step * u * self.zoom)
                if v < RULER:
                    continue
                t = f"{i * step:g}".replace(".", komma())
                if ax == 0:
                    p.drawText(v + 3, 9, t)
                else:
                    p.save()
                    p.translate(9, v + 3)
                    p.rotate(90)
                    p.drawText(0, 3, t)
                    p.restore()
        p.fillRect(0, 0, RULER, RULER, QColor("#252b32" if dark else "#ffffff"))

    # ---------- Maus ----------
    def shape_subs(self, d):
        x0, y0 = d["a"]
        x1, y1 = d["b"]
        w, h = x1 - x0, y1 - y0
        if d["sq"]:
            s = max(abs(w), abs(h))
            w, h = math.copysign(s, w or 1), math.copysign(s, h or 1)
        if d["cen"]:
            x0, y0, w, h = x0 - w, y0 - h, 2 * w, 2 * h
        if w < 0:
            x0, w = x0 + w, -w
        if h < 0:
            y0, h = y0 + h, -h
        d["box"] = (x0, y0, w, h)
        kind = {"rect": "Rechteck", "ellipse": "Ellipse"}.get(self.tool, self.flex)
        return E.flex_subs(kind, {}, d["box"])

    def set_tool(self, t):
        self.finish_pen()
        self.tool, self.pts, self.nodes, self.grid_pts = t, [], set(), None
        cross = Qt.CursorShape.ArrowCursor if t in ("select", "nodes", "grid") else Qt.CursorShape.OpenHandCursor if t == "hand" else Qt.CursorShape.CrossCursor
        self.setCursor(QCursor(cross))
        if t == "nodes" and self.sel:
            conv = [i for i in self.sel if i.kind == "text"]
            if conv:
                self.status.emit("Text muss zuerst in einen Pfad umgewandelt werden (Strg+Umschalt+P).")
        if t == "grid":
            self.init_grid()
        self.update()

    def init_grid(self):
        b = self.sel_box()
        self.grid_pts = E.grid_points(b) if b else None
        self.grid_box = b
        if not b:
            self.status.emit("Bitte zuerst ein Objekt auswählen, dann das Verzerrungsnetz ziehen.")

    def new_style(self):
        s = dict(self.cfg.get("style") or {})
        s["layer"] = self.doc.layer
        return s

    def add(self, subs, name="Form", **kw):
        self.doc.checkpoint("Zeichnen")
        it = Item("path", subs, name=name, **{**self.new_style(), **kw})
        self.doc.items.append(it)
        self.set_sel([it])
        return it

    def mousePressEvent(self, e):
        q = e.position()
        x, y = self.to_doc(q)
        mod = e.modifiers()
        shift, ctrl = bool(mod & Qt.KeyboardModifier.ShiftModifier), bool(mod & Qt.KeyboardModifier.ControlModifier)
        if e.button() == Qt.MouseButton.MiddleButton or self.space or self.tool == "hand":
            self.drag = dict(k="pan", s=q, o=QPointF(self.off))
            return
        if e.button() == Qt.MouseButton.RightButton:
            if self.pen:
                self.finish_pen()
                return
            it = self.hit(x, y)
            if it and it not in self.sel:
                self.set_sel([it])
            self.window().context_menu(e.globalPosition().toPoint())
            return
        if q.x() < RULER or q.y() < RULER:
            self.doc.checkpoint("Hilfslinie")
            self.doc.guides.append(("v" if q.x() < RULER else "h", 0))
            self.drag = dict(k="guide", i=len(self.doc.guides) - 1)
            return
        t = self.tool
        if t == "select":
            for k, h in self.handles().items():
                if abs(h.x() - q.x()) < 8 and abs(h.y() - q.y()) < 8:
                    self.drag = dict(k="handle", h=k, a=(x, y), box=self.sel_box())
                    return
            for i, (k, v) in enumerate(self.doc.guides):
                if abs((x if k == "v" else y) - v) < 4 / self.zoom and not self.hit(x, y):
                    self.doc.checkpoint("Hilfslinie")
                    self.drag = dict(k="guide", i=i)
                    return
            it = self.hit(x, y, deep=ctrl and not shift)
            inside_sel = any(it is s or (s.kind == "group" and it in list(s.leaves())) for s in self.sel) if it else False
            if not it:
                self.drag = dict(k="band", a=(x, y), b=(x, y), add=shift)
                if not shift:
                    self.set_sel([])
                return
            if shift:
                self.set_sel([s for s in self.sel if s is not it] if it in self.sel else self.sel + [it])
            elif not inside_sel:
                self.set_sel([it])
            sx, sy = self.snap_targets()
            self.drag = dict(k="move", a=(x, y), box=self.sel_box(), sx=sx, sy=sy, copy=bool(mod & Qt.KeyboardModifier.AltModifier)) if self.sel else None
        elif t == "nodes":
            self.node_press(q, x, y, shift)
        elif t in ("rect", "ellipse", "flex"):
            a = self.snap(x, y)
            self.drag = dict(k="shape", a=a, b=a, sq=False, cen=False)
        elif t in ("line", "knife", "measure"):
            a = self.snap(x, y) if t != "knife" else (x, y)
            self.drag = dict(k=t, a=a, b=a)
        elif t in ("free", "smooth", "eraser", "lasso", "magnet", "knife_free"):
            self.pts = [(x, y)]
            self.drag = dict(k="stroke")
        elif t == "pen":
            x, y = self.snap(x, y)
            if len(self.pen) > 1 and math.hypot(self.pen[0][0] - x, self.pen[0][1] - y) < 8 / self.zoom:
                n = [list(v) for v in self.pen]
                self.pen = []
                self.add([Sub(n, True)], "Kurve")
                return
            self.pen.append([x, y] * 3)
            self.drag = dict(k="pen")
        elif t == "text":
            self.doc.checkpoint("Text")
            st = self.new_style()
            it = Item("text", data=dict(text="Text", family=self.cfg.get("family", "DejaVu Sans"), size=72.0), **st)
            # Klick auf einen Pfad: Text folgt dem Pfad
            on = self.hit(x, y)
            if on and on.kind == "path" and on.subs():
                s = min(on.subs(), key=lambda s: G.nearest_on([s], x, y)[0])
                it.data["path"] = s.to_list()
            else:
                it.m = G.translate(x, y)
            self.doc.items.append(it)
            self.set_sel([it])
            self.text_requested.emit()
        elif t == "stone":
            self.doc.checkpoint("Strassstein")
            tgt = self.sel[0] if len(self.sel) == 1 and self.sel[0].role == "stone" else None
            if tgt:
                tgt.set_subs(tgt.subs() + [E.circle(x, y, self.stone)])
                self.changed.emit()
            else:
                it = Item("path", [E.circle(x, y, self.stone)], name="Strass", role="stone", **self.new_style())
                self.doc.items.append(it)
                self.set_sel([it])
        elif t == "pipette":
            it = self.hit(x, y, True)
            if it and self.sel:
                self.doc.checkpoint("Eigenschaften übertragen")
                for i in self.sel:
                    for lf in i.leaves():
                        for k, v in it.style().items():
                            setattr(lf, k, v)
                self.changed.emit()
        elif t == "grid" and self.grid_pts is not None:
            for j in range(4):
                for i in range(4):
                    h = self.to_scr(*self.grid_pts[j][i])
                    if abs(h.x() - q.x()) < 10 and abs(h.y() - q.y()) < 10:
                        self.drag = dict(k="grid", i=i, j=j)
        self.update()

    def mouseMoveEvent(self, e):
        q = e.position()
        x, y = self.to_doc(q)
        self.hover = (x, y)
        self.mouse_at.emit(x, y)
        d = self.drag
        if not d:
            if self.pen:
                self.update()
            elif self.tool == "select":
                c = Qt.CursorShape.ArrowCursor
                for k, h in self.handles().items():
                    if abs(h.x() - q.x()) < 8 and abs(h.y() - q.y()) < 8:
                        c = {"nw": Qt.CursorShape.SizeFDiagCursor, "se": Qt.CursorShape.SizeFDiagCursor, "ne": Qt.CursorShape.SizeBDiagCursor,
                             "sw": Qt.CursorShape.SizeBDiagCursor, "n": Qt.CursorShape.SizeVerCursor, "s": Qt.CursorShape.SizeVerCursor,
                             "rot": Qt.CursorShape.PointingHandCursor}.get(k, Qt.CursorShape.SizeHorCursor)
                self.setCursor(QCursor(c))
            return
        mod = e.modifiers()
        shift, ctrl = bool(mod & Qt.KeyboardModifier.ShiftModifier), bool(mod & Qt.KeyboardModifier.ControlModifier)
        k = d["k"]
        if k == "pan":
            self.off = d["o"] + (q - d["s"])
        elif k == "guide":
            g = self.doc.guides[d["i"]]
            self.doc.guides[d["i"]] = (g[0], x if g[0] == "v" else y)
        elif k == "band":
            d["b"] = (x, y)
        elif k == "move":
            dx, dy = x - d["a"][0], y - d["a"][1]
            if self.xf is None and math.hypot(dx, dy) * self.zoom < 4:
                return
            if ctrl:
                dx, dy = (dx, 0) if abs(dx) > abs(dy) else (0, dy)
            else:
                dx, dy = self.snap_move(dx, dy)
            self.xf = G.translate(dx, dy)
            self.status.emit(f"Verschieben um {dx:.1f} / {dy:.1f} mm".replace(".", komma()))
        elif k == "handle":
            self.xf = self.handle_xf(d, x, y, shift, ctrl)
        elif k == "shape":
            d["b"], d["sq"], d["cen"] = self.snap(x, y), shift, bool(mod & Qt.KeyboardModifier.AltModifier)
        elif k in ("line", "knife", "measure"):
            b = self.snap(x, y) if k != "knife" else (x, y)
            if shift:
                L = math.hypot(b[0] - d["a"][0], b[1] - d["a"][1])
                a = round(math.atan2(b[1] - d["a"][1], b[0] - d["a"][0]) / (math.pi / 12)) * math.pi / 12
                b = (d["a"][0] + L * math.cos(a), d["a"][1] + L * math.sin(a))
            d["b"] = b
            L = math.hypot(b[0] - d["a"][0], b[1] - d["a"][1])
            a = math.degrees(math.atan2(d["a"][1] - b[1], b[0] - d["a"][0]))
            self.status.emit(f"Länge {L:.2f} mm, Winkel {a:.1f}°".replace(".", komma()))
        elif k == "stroke":
            if math.hypot(self.pts[-1][0] - x, self.pts[-1][1] - y) * self.zoom > 2:
                self.pts.append((x, y))
        elif k == "pen":
            n = self.pen[-1]
            n[4], n[5] = x, y
            n[2], n[3] = 2 * n[0] - x, 2 * n[1] - y
        elif k == "node":
            self.node_drag(x, y, shift)
        elif k == "grid":
            self.grid_pts[d["j"]][d["i"]] = [x, y]
            if not getattr(self, "_gt", None):
                self._gt = QTimer(self, singleShot=True, interval=60, timeout=self.grid_preview)
            if not self._gt.isActive():
                self._gt.start()
        self.update()

    def handle_xf(self, d, x, y, shift, ctrl):
        x0, y0, x1, y1 = d["box"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        h = d["h"]
        if h == "rot":
            a = math.degrees(math.atan2(y - cy, x - cx) - math.atan2(d["a"][1] - cy, d["a"][0] - cx))
            if shift:
                a = round(a / 15) * 15
            self.status.emit(f"Drehen um {-a:.1f}°".replace(".", komma()))
            return G.rotate(a, cx, cy)
        w, H = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        dx, dy = x - d["a"][0], y - d["a"][1]
        sx = (w + dx) / w if "e" in h else (w - dx) / w if "w" in h else 1
        sy = (H + dy) / H if "s" in h else (H - dy) / H if "n" in h else 1
        if len(h) == 2 and not shift:              # Ecken: Seitenverhältnis behalten
            sx = sy = sx if abs(sx - 1) > abs(sy - 1) else sy
        sx, sy = (v if abs(v) > .01 else .01 for v in (sx, sy))
        ax, ay = (cx, cy) if ctrl else (x0 if "e" in h else x1 if "w" in h else cx, y0 if "s" in h else y1 if "n" in h else cy)
        self.status.emit(f"{abs(w * sx):.1f} × {abs(H * sy):.1f} mm ({sx * 100:.0f} %)".replace(".", komma()))
        return G.scale(sx, sy, ax, ay)

    def mouseReleaseEvent(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        x, y = self.to_doc(e.position())
        k = d["k"]
        if k in ("move", "handle"):
            if self.xf:
                self.doc.checkpoint("Verschieben" if k == "move" else "Umformen")
                if d.get("copy"):
                    new = [i.fresh() for i in self.sel]
                    self.doc.items += new
                    self.sel = new
                for i in self.sel:
                    i.transform(self.xf)
            self.xf = None
            self.changed.emit()
        elif k == "guide":
            if e.position().x() < RULER or e.position().y() < RULER:
                self.doc.guides.pop(d["i"])
        elif k == "band":
            r = QRectF(QPointF(*d["a"]), QPointF(*d["b"])).normalized()
            if self.tool == "nodes":
                for it in self.sel:
                    for si, s in enumerate(it._subs):
                        for ni, n in enumerate(s.n):
                            if r.contains(QPointF(*n[:2])):
                                self.nodes.add((it.uid, si, ni))
                self.changed.emit()
            elif r.width() * self.zoom > 3 or r.height() * self.zoom > 3:
                hits = [i for i in self.selectable() if (b := i.bbox()) and r.contains(QRectF(QPointF(b[0], b[1]), QPointF(b[2], b[3])))]
                self.set_sel(self.sel + [i for i in hits if i not in self.sel] if d["add"] else hits)
        elif k == "shape":
            subs = self.shape_subs(d)
            _, _, w, h = d["box"]
            if w * self.zoom > 3 or h * self.zoom > 3:
                kind = {"rect": "Rechteck", "ellipse": "Ellipse"}.get(self.tool, self.flex)
                self.add(subs, kind, data=dict(flex=kind, p={}, box=d["box"]))
        elif k == "line":
            if d["a"] != d["b"]:
                self.add([Sub.poly([d["a"], d["b"]])], "Linie")
        elif k == "knife":
            if d["a"] != d["b"]:
                self.knife([d["a"], d["b"]])
        elif k == "stroke":
            self.stroke_done()
        elif k == "node":
            self.doc.dirty = True
            self.changed.emit()
        elif k == "grid":
            self.grid_preview()
        self.lines = []
        self.update()

    def stroke_done(self):
        p, self.pts = self.pts, []
        if len(p) < 3:
            return
        t = self.tool
        tol = 1.5 / self.zoom
        if t in ("free", "smooth"):
            closed = math.hypot(p[0][0] - p[-1][0], p[0][1] - p[-1][1]) < 10 / self.zoom and len(p) > 8
            s = G.fit_curve(p, tol if t == "free" else tol * 3, closed, 35 if t == "free" else 80)
            if t == "smooth":
                s = G.smooth([s], 12)[0]
            self.add([s], "Freihand")
        elif t == "lasso":
            g = Polygon(p).buffer(0)
            self.set_sel([i for i in self.selectable() if (b := i.bbox()) and g.intersects(G.lines_geom(i.subs()))
                          and g.contains(Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))])
        elif t == "eraser":
            self.erase(LineString(p).buffer(self.cfg.get("eraser", 5) / 2))
        elif t == "knife_free":
            self.knife(list(LineString(p).simplify(.05).coords))
        elif t == "magnet":
            self.magnet(p)

    def magnet(self, p):
        from .trace import magnet, open_png
        im = next((i for i in self.sel if i.kind == "image"), None) or next((i for i in reversed(self.doc.items) if i.kind == "image"), None)
        if not im:
            self.status.emit("Die Magnetspur braucht ein Bild auf der Seite.")
            return
        m = G.inv(im.m)
        q = magnet(open_png(im.png), [G.apply(m, *v) for v in p], max(5, 14 / self.zoom / abs(im.m[0] or 1)))
        q = np.array([G.apply(im.m, *v) for v in q])
        closed = np.hypot(*(q[0] - q[-1])) < 12 / self.zoom
        self.add([G.fit_curve(q, abs(im.m[0]) * 1.2, closed)], "Magnetspur")

    def targets(self):
        """Pfade, auf die Radierer und Messer wirken: Auswahl oder alles Sichtbare."""
        return [i for i in (self.sel or self.selectable()) if i.kind == "path"]

    def erase(self, area):
        hit = [i for i in self.targets() if G.lines_geom(i.subs()).intersects(area) or G.region(i.subs()).intersects(area)]
        if not hit:
            return
        self.doc.checkpoint("Radieren")
        for i in hit:
            g = G.region(i.subs())
            new = G.from_region(g.difference(area)) if not g.is_empty else []
            op = [s for s in i.subs() if not s.closed]
            if op:
                new += G.from_lines(G.lines_geom(op).difference(area), fit=True)
            i.data = {}
            if new:
                i.set_subs(new)
            else:
                self.container(i).remove(i)
        self.restore_sel()

    def knife(self, pts):
        k = LineString(pts)
        new_sel, did = [], False
        for i in self.targets():
            if not G.lines_geom(i.subs()).intersects(k):
                continue
            g = G.region(i.subs())
            parts = []
            if not g.is_empty:
                for f in polygonize(unary_union([*G.lines_of(g), k])):
                    if g.contains(f.representative_point()):
                        parts.append(G.from_region(f))
            op = [s for s in i.subs() if not s.closed]
            if op:
                parts += [[s] for s in G.from_lines(G.lines_geom(op).difference(k.buffer(1e-4)), fit=True)]
            if len(parts) < 2:
                continue
            if not did:
                self.doc.checkpoint("Zerschneiden")
                did = True
            c = self.container(i)
            at = c.index(i)
            c[at:at + 1] = q = [i.derive(s) for s in parts]
            new_sel += q
        if did:
            self.set_sel(new_sel)

    def finish_pen(self):
        if len(self.pen) > 1:
            n, self.pen = self.pen, []
            self.add([Sub(n)], "Kurve")
        self.pen = []
        self.update()

    def grid_preview(self):
        if self.grid_pts is None:
            return
        self.preview = [to_qpath(E.warp_grid(i.subs(), self.grid_box, self.grid_pts)) for i in self.sel if i.kind != "image"]
        self.update()

    def grid_apply(self):
        if self.grid_pts is None:
            return
        self.doc.checkpoint("Freies Verzerren")
        for i in self.sel:
            for lf in list(i.leaves()):
                if lf.kind == "image":
                    continue
                new = lf.derive(E.warp_grid(lf.subs(), self.grid_box, self.grid_pts))
                c = self.container(lf)
                c[c.index(lf)] = new
                if lf is i:
                    self.sel[self.sel.index(i)] = new
        self.preview = []
        self.set_sel(self.sel)

    # ---------- Punkte ----------
    def node_press(self, q, x, y, shift):
        t = 8 / self.zoom
        for it in self.sel:
            if it.kind != "path":
                continue
            for u, si, ni in self.nodes:
                if u != it.uid:
                    continue
                n = it._subs[si].n[ni]
                for side in (4, 2):
                    if np.abs(n[side:side + 2] - n[:2]).max() > 1e-6 and math.hypot(n[side] - x, n[side + 1] - y) < t:
                        self.doc.checkpoint("Griff ziehen")
                        self.drag = dict(k="node", it=it, si=si, ni=ni, side=side)
                        return
            for si, s in enumerate(it._subs):
                d = np.hypot(s.n[:, 0] - x, s.n[:, 1] - y)
                if len(d) and d.min() < t:
                    key = (it.uid, si, int(d.argmin()))
                    if shift:
                        self.nodes ^= {key}
                    elif key not in self.nodes:
                        self.nodes = {key}
                    self.doc.checkpoint("Punkt verschieben")
                    self.drag = dict(k="node", it=it, side=0, a=(x, y), org={i.uid: list(i._subs) for i in self.sel if i.kind == "path"})
                    self.changed.emit()
                    return
        it = self.hit(x, y, True)
        if it and it not in self.sel and it.kind == "path":
            self.set_sel([it])
            return
        if not shift:
            self.nodes = set()
        self.drag = dict(k="band", a=(x, y), b=(x, y), add=shift)
        self.changed.emit()

    def node_drag(self, x, y, shift):
        d = self.drag
        it = d["it"]
        if d["side"]:
            s = it._subs[d["si"]]
            n = s.n.copy()
            r = n[d["ni"]]
            o = 6 - d["side"]
            a, b = r[d["side"]:d["side"] + 2] - r[:2], r[o:o + 2] - r[:2]
            la, lb = np.hypot(*a), np.hypot(*b)
            smooth = la > 1e-9 and lb > 1e-9 and (a @ b) / (la * lb) < -.999
            r[d["side"]:d["side"] + 2] = x, y
            if smooth and not shift:
                v = np.array((x, y)) - r[:2]
                r[o:o + 2] = r[:2] - v / (np.hypot(*v) or 1) * lb
            it._subs[d["si"]] = Sub(n, s.closed)
        else:
            x, y = self.snap(x, y)
            dx, dy = x - d["a"][0], y - d["a"][1]
            for i in self.sel:
                org = d["org"].get(i.uid)
                if not org:
                    continue
                for si in {b for a, b, _ in self.nodes if a == i.uid}:
                    n = org[si].n.copy()
                    idx = [c for a, b, c in self.nodes if a == i.uid and b == si]
                    n[idx] += [dx, dy] * 3
                    i._subs[si] = Sub(n, org[si].closed)
        it.data = {}

    def node_op(self, op):
        """corner, smooth, straight, delete, break, close, add"""
        done = False
        for it in self.sel:
            if it.kind != "path":
                continue
            for si in sorted({b for a, b, _ in self.nodes if a == it.uid}, reverse=True):
                idx = sorted(c for a, b, c in self.nodes if a == it.uid and b == si)
                s = it._subs[si]
                n = s.n.copy()
                if not done:
                    self.doc.checkpoint("Punkte bearbeiten")
                    done = True
                it.data = {}
                L = len(n)
                if op == "corner":
                    for i in idx:
                        n[i, 2:4] = n[i, 4:6] = n[i, :2]
                elif op == "smooth":
                    for i in idx:
                        a, b = n[(i - 1) % L, :2], n[(i + 1) % L, :2]
                        if not s.closed and i in (0, L - 1):
                            continue
                        v = b - a
                        v = v / (np.hypot(*v) or 1)
                        n[i, 2:4] = n[i, :2] - v * np.hypot(*(a - n[i, :2])) / 3
                        n[i, 4:6] = n[i, :2] + v * np.hypot(*(b - n[i, :2])) / 3
                elif op == "straight":
                    for i in idx:
                        j = (i + 1) % L
                        if s.closed or i + 1 < L:
                            n[i, 4:6], n[j, 2:4] = n[i, :2], n[j, :2]
                elif op == "add":
                    for i in reversed(idx):
                        if s.closed or i + 1 < len(s.n):
                            s = s.split_segment(i, .5)
                    n = s.n
                elif op == "delete":
                    n = np.delete(n, idx, 0)
                elif op == "close":
                    it._subs[si] = Sub(n, not s.closed)
                    continue
                elif op == "break":
                    i = idx[0]
                    if s.closed:
                        n = np.vstack([n[i:], n[:i + 1]])
                        it._subs[si] = Sub(n, False)
                    elif 0 < i < L - 1:
                        it._subs[si:si + 1] = [Sub(n[:i + 1]), Sub(n[i:])]
                    continue
                if len(n) < 2:
                    it._subs.pop(si)
                else:
                    it._subs[si] = Sub(n, s.closed)
            if not it._subs:
                self.container(it).remove(it)
        self.sel = [i for i in self.sel if i.kind != "path" or i._subs]
        self.nodes = set()
        self.update()
        self.changed.emit()

    def mouseDoubleClickEvent(self, e):
        x, y = self.to_doc(e.position())
        if self.tool == "pen":
            if self.pen and len(self.pen) > 2:
                self.pen.pop()
            self.finish_pen()
        elif self.tool == "nodes":
            for it in self.sel:
                if it.kind == "path" and it._subs:
                    d, si, k, t = G.nearest_on(it._subs, x, y)
                    if d < 8 / self.zoom:
                        self.doc.checkpoint("Punkt einfügen")
                        it._subs[si] = it._subs[si].split_segment(k, t)
                        it.data = {}
                        self.nodes = {(it.uid, si, k + 1)}
                        self.update()
                        return
        elif self.tool == "select":
            it = self.hit(x, y, True)
            if it:
                top = self.hit(x, y)
                if top is not it and it not in self.sel:
                    self.set_sel([it])
                elif it.kind == "text":
                    self.text_requested.emit()
                elif it.kind == "path":
                    self.set_sel([it])
                    self.window().pick_tool("nodes")

    def wheelEvent(self, e):
        m = e.modifiers()
        d = e.angleDelta()
        if m & Qt.KeyboardModifier.ShiftModifier:
            self.off += QPointF(d.y() / 2 or d.x() / 2, 0)
            self.update()
        elif m & Qt.KeyboardModifier.ControlModifier or not self.cfg.get("wheel_pan"):
            self.zoom_by(1.0015 ** d.y(), e.position())
        else:
            self.off += QPointF(d.x() / 2, d.y() / 2)
            self.update()

    def keyPressEvent(self, e):
        k = e.key()
        K = Qt.Key
        if k == K.Key_Space and not e.isAutoRepeat():
            self.space = True
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        elif k in (K.Key_Return, K.Key_Enter):
            self.grid_apply() if self.tool == "grid" else self.finish_pen()
        elif k == K.Key_Escape:
            self.pen, self.pts, self.drag, self.xf = [], [], None, None
            if self.tool != "select":
                self.window().pick_tool("select")
            else:
                self.set_sel([])
        elif k in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down) and self.sel:
            s = 10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else .1 if e.modifiers() & Qt.KeyboardModifier.AltModifier else 1
            dx, dy = {K.Key_Left: (-s, 0), K.Key_Right: (s, 0), K.Key_Up: (0, -s), K.Key_Down: (0, s)}[k]
            self.doc.checkpoint("Verschieben")
            for i in self.sel:
                i.transform(G.translate(dx, dy))
            self.update()
            self.changed.emit()
        elif k in (K.Key_Delete, K.Key_Backspace):
            if self.tool == "nodes" and self.nodes:
                self.node_op("delete")
            else:
                self.window().do("delete")
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space = False
            self.set_tool(self.tool)

    def leaveEvent(self, e):
        self.hover = None


def render(doc, dpi=150, cutlines=True, items=None, bleed=0.0, transparent=False, crop=None):
    """Seite oder Objekte als Bild."""
    bx = crop or (0, 0, *doc.size())
    k = dpi / 25.4
    k = min(k, 12000 / max(bx[2] - bx[0], bx[3] - bx[1], 1e-6))
    im = QImage(max(1, round((bx[2] - bx[0]) * k)), max(1, round((bx[3] - bx[1]) * k)), QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(QColor(0, 0, 0, 0) if transparent else QColor("white"))
    p = QPainter(im)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.scale(k, k)
    p.translate(-bx[0], -bx[1])
    paint_doc(p, doc, cutlines, items, bleed)
    p.end()
    return im


def paint_doc(p, doc, cutlines=False, items=None, bleed=0.0):
    if doc.page["regmarks"] and items is None:
        from .cutter import regmarks
        pg = doc.page
        for g in regmarks(*doc.size(), pg["reg_inset"], pg["reg_len"], pg["reg_thick"], pg["regmarks"] == 4):
            p.fillPath(to_qpath([Sub.poly(g.exterior.coords, True)]), QColor("black"))
    for k in range(len(doc.layers)):
        for it in items or doc.items:
            if it.layer == k and doc.visible(it):
                paint_item(p, it, cutlines, 0.1 if cutlines else 0, bleed)


