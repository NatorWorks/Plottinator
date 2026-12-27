"""Formen und Effekte: Flexformen, Strass, Skizze, Puzzle, Warp, Verschachteln, Kacheln ..."""
import math
import random

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

from . import geom as G
from .geom import Sub

K = 0.5522847498


# ---------- Grundformen im Einheitsquadrat 0..1 ----------
def ellipse(cx=.5, cy=.5, rx=.5, ry=.5):
    return Sub([[cx + rx, cy, cx + rx, cy - ry * K, cx + rx, cy + ry * K],
                [cx, cy + ry, cx + rx * K, cy + ry, cx - rx * K, cy + ry],
                [cx - rx, cy, cx - rx, cy + ry * K, cx - rx, cy - ry * K],
                [cx, cy - ry, cx - rx * K, cy - ry, cx + rx * K, cy - ry]], True)


def rect(w=1, h=1, r=0, x=0, y=0):
    if r <= 0:
        return Sub.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)
    r = min(r, w / 2, h / 2)
    k = r * (1 - K)
    X, Y = x + w, y + h
    return Sub([[x + r, y, x + k, y, x + r, y], [X - r, y, X - r, y, X - k, y],
                [X, y + r, X, y + k, X, y + r], [X, Y - r, X, Y - r, X, Y - k],
                [X - r, Y, X - k, Y, X - r, Y], [x + r, Y, x + r, Y, x + k, Y],
                [x, Y - r, x, Y - k, x, Y - r], [x, y + r, x, y + r, x, y + k]], True)


def _polar(fn, k=360, close=True):
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    r = fn(a)
    return np.column_stack([.5 + r * np.sin(a) / 2, .5 - r * np.cos(a) / 2])


def _star(p):
    n, q = int(p["n"]), p["tiefe"]
    a = np.arange(2 * n) * np.pi / n
    r = np.where(np.arange(2 * n) % 2 == 0, 1, q)
    return [Sub.poly(np.column_stack([.5 + r * np.sin(a) / 2, .5 - r * np.cos(a) / 2]), True)]


def _gear(p):
    n, t = int(p["n"]), p["tiefe"]
    pts = []
    for i in range(n):
        for f, r in ((-.30, 1 - t), (-.18, 1), (.18, 1), (.30, 1 - t)):
            a = 2 * np.pi * (i + f) / n
            pts.append((.5 + r * math.sin(a) / 2, .5 - r * math.cos(a) / 2))
    g = Polygon(pts)
    out = G.from_region(g)
    if p["loch"] > 0:
        out.append(ellipse(rx=p["loch"] / 2, ry=p["loch"] / 2))
    return out


def _flower(p):
    n, t = int(p["n"]), p["tiefe"]
    return [G.fit_curve(_polar(lambda a: 1 - t + t * np.abs(np.cos(n * a / 2))), .003, True)]


def _heart(p):
    s = p["spitze"]
    return [Sub([[.5, .22, .5, .05, .5, .05], [.27, 0, .4, 0, .1, 0], [0, .3, 0, .12, 0, .3 + .25 * (1 - s) + .1],
                 [.5, 1, .5 - .2 * s, .82, .5 + .2 * s, .82], [1, .3, 1, .3 + .25 * (1 - s) + .1, 1, .12],
                 [.73, 0, .9, 0, .6, 0]], True)]


def _spiral(p):
    a = np.linspace(0, 2 * np.pi * p["n"], int(90 * p["n"]))
    r = a / a[-1]
    return [G.fit_curve(np.column_stack([.5 + r * np.cos(a) / 2, .5 + r * np.sin(a) / 2]), .002)]


def _arrow(p):
    k, d = p["kopf"], p["dicke"] / 2
    return [Sub.poly([(0, .5 - d), (1 - k, .5 - d), (1 - k, 0), (1, .5), (1 - k, 1), (1 - k, .5 + d), (0, .5 + d)], True)]


def _bubble(p):
    r = p["rund"] / 2
    body = box(r, r, 1 - r, .78 - r).buffer(r, 32) if r > 0 else box(0, 0, 1, .78)
    x = p["pos"]
    return G.from_region(body.union(Polygon([(x - .07, .7), (x + .09, .7), (x - .06, 1)])), tol=.003)


def _cross(p):
    d = p["dicke"] / 2
    return G.from_region(box(.5 - d, 0, .5 + d, 1).union(box(0, .5 - d, 1, .5 + d)))


def _moon(p):
    c = Point(.5, .5).buffer(.5, 64)
    g = c.difference(Point(.5 + p["phase"], .5).buffer(.5 * p["innen"], 64))
    return G.from_region(g, tol=.002)


def _ring(p):
    q = p["innen"] / 2
    return [ellipse(), ellipse(rx=q, ry=q)]


def _drop(p):
    return [Sub([[.5, 0, .5, .0, .5, 0], [1, .65, .95, .4, 1, .85], [.5, 1, .78, 1, .22, 1], [0, .65, 0, .85, .05, .4]], True)]


def _tag(p):
    c, r = p["ecke"], p["loch"] / 2
    return [Sub.poly([(c, 0), (1, 0), (1, 1), (c, 1), (0, 1 - c), (0, c)], True), ellipse(.14 + r / 2, .5, r, r)]


def _banner(p):
    e = p["ecke"]
    return [Sub.poly([(0, 0), (1, 0), (1 - e, .5), (1, 1), (0, 1), (e, .5)], True)]


def _cloud(p):
    g = unary_union([Point(x, y).buffer(r, 32) for x, y, r in ((.2, .65, .2), (.42, .4, .26), (.68, .45, .22), (.82, .67, .18), (.5, .7, .22))])
    x0, y0, x1, y1 = g.bounds
    return G.from_region(affinity.scale(affinity.translate(g, -x0, -y0), 1 / (x1 - x0), 1 / (y1 - y0), origin=(0, 0)), tol=.003)


def _snow(p):
    arms = []
    t = .035 * p["dicke"]
    for i in range(6):
        a = math.radians(60 * i)
        L = [LineString([(0, 0), (0, -.48)])]
        for y, l in ((-.2, .1), (-.32, .12)):
            L += [LineString([(0, y), (s * l, y - l * .7)]) for s in (1, -1)]
        arms += [affinity.rotate(q, math.degrees(a), origin=(0, 0)) for q in L]
    g = unary_union(arms).buffer(t, cap_style=1)
    return G.from_region(affinity.translate(g, .5, .5), tol=.002)


def _ngon(p):
    n = int(p["n"])
    a = np.arange(n) * 2 * np.pi / n
    return [Sub.poly(np.column_stack([.5 + np.sin(a) / 2, .5 - np.cos(a) / 2]), True)]


def _wedge(p):
    a = np.radians(np.linspace(-90, -90 + p["winkel"], 90))
    return [G.fit_curve(np.vstack([[(.5, .5)], np.column_stack([.5 + np.cos(a) / 2, .5 + np.sin(a) / 2])]), .002, True)]


# Name: (Funktion, {Parameter: (Start, min, max, Beschriftung)})
FLEX = {
    "Rechteck": (lambda p: [rect(r=p["rund"] / 2)], {"rund": (0, 0, 1, "Eckenrundung")}),
    "Ellipse": (lambda p: [ellipse()], {}),
    "Vieleck": (_ngon, {"n": (6, 3, 40, "Ecken")}),
    "Stern": (_star, {"n": (5, 3, 60, "Zacken"), "tiefe": (.45, .05, .98, "Innenradius")}),
    "Herz": (_heart, {"spitze": (.6, 0, 1, "Spitze")}),
    "Blume": (_flower, {"n": (6, 3, 24, "Blätter"), "tiefe": (.45, .05, .95, "Tiefe")}),
    "Zahnrad": (_gear, {"n": (12, 4, 60, "Zähne"), "tiefe": (.2, .05, .6, "Zahntiefe"), "loch": (.3, 0, .8, "Loch")}),
    "Ring": (_ring, {"innen": (.7, .05, .98, "Innenradius")}),
    "Mond": (_moon, {"phase": (.25, .02, .9, "Phase"), "innen": (.85, .3, 1.3, "Innenkreis")}),
    "Tropfen": (_drop, {}),
    "Kreuz": (_cross, {"dicke": (.3, .05, .9, "Dicke")}),
    "Pfeil": (_arrow, {"kopf": (.4, .1, .9, "Kopf"), "dicke": (.45, .05, 1, "Dicke")}),
    "Sprechblase": (_bubble, {"rund": (.35, 0, .78, "Eckenrundung"), "pos": (.25, .1, .9, "Zipfel")}),
    "Anhänger": (_tag, {"ecke": (.2, 0, .5, "Ecke"), "loch": (.1, 0, .3, "Loch")}),
    "Banner": (_banner, {"ecke": (.1, 0, .4, "Einschnitt")}),
    "Wolke": (_cloud, {}),
    "Schneeflocke": (_snow, {"dicke": (1, .3, 2, "Dicke")}),
    "Spirale": (_spiral, {"n": (4, 1, 20, "Windungen")}),
    "Tortenstück": (_wedge, {"winkel": (270, 5, 355, "Winkel")}),
}


def flex_subs(kind, params, bx):
    fn, spec = FLEX[kind]
    p = {k: params.get(k, v[0]) for k, v in spec.items()}
    x, y, w, h = bx
    if kind == "Rechteck" and p["rund"] > 0:
        s = [rect(abs(w), abs(h), p["rund"] / 2 * min(abs(w), abs(h)))]
        return G.subs_transform(s, (math.copysign(1, w), 0, 0, math.copysign(1, h), x, y))
    return G.subs_transform(fn(p), (w, 0, 0, h, x, y))


# ---------- Strass ----------
STONES = {"SS5": 1.8, "SS6": 2.0, "SS8": 2.4, "SS10": 2.8, "SS12": 3.1, "SS16": 4.0, "SS20": 4.7, "SS30": 6.4, "SS34": 7.2, "SS40": 8.6}


def rhinestones(subs, mode, d, gap):
    """Mittelpunkte der Steine. Lochdurchmesser d, Lücke gap in mm."""
    step = d + gap
    pts = []
    if mode == "Kante":
        for s in subs:
            L = s.length()
            k = int(L // step)
            if k < 1:
                continue
            f = s.flat()
            for i in range(k if s.closed else k + 1):
                pts.append(G.point_at(f, i * L / k)[0])
        return _spread(pts, step)
    g = G.region(subs).buffer(-d / 2)
    if g.is_empty:
        return []
    if mode == "Radial":
        while not g.is_empty:
            for ring in G.lines_of(g):
                L = ring.length
                k = max(1, int(L // step))
                f = np.array(ring.coords)
                pts += [G.point_at(f, i * L / k)[0] for i in range(k)]
            g = g.buffer(-step)
        return _spread(pts, step)
    x0, y0, x1, y1 = g.bounds
    dy = step * (math.sqrt(3) / 2 if mode == "Versetzt" else 1)
    r, y = 0, y0
    while y <= y1:
        x = x0 + (step / 2 if mode == "Versetzt" and r % 2 else 0)
        while x <= x1:
            if g.covers(Point(x, y)):
                pts.append(np.array((x, y)))
            x += step
        y += dy
        r += 1
    return pts


def _spread(pts, step):
    """Steine entfernen, die sich überlappen würden."""
    cell, out = {}, []
    lim = (step * .93) ** 2
    for p in pts:
        cx, cy = int(p[0] // step), int(p[1] // step)
        if all((p[0] - q[0])**2 + (p[1] - q[1])**2 >= lim
               for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cell.get((cx + i, cy + j), ())):
            cell.setdefault((cx, cy), []).append(p)
            out.append(p)
    return out


def circle(x, y, d):
    return ellipse(x, y, d / 2, d / 2)


# ---------- Skizze, Schraffur, Punktieren ----------
def hatch(g, step, angle):
    if g.is_empty:
        return []
    c = g.centroid
    r = affinity.rotate(g, -angle, origin=c)
    x0, y0, x1, y1 = r.bounds
    ys = np.arange(y0 + step / 2, y1, step)
    if not len(ys):
        return []
    L = MultiLineString([[(x0 - 1, y), (x1 + 1, y)] for y in ys]).intersection(r)
    rows = {}
    for ln in G.lines_of(L):
        rows.setdefault(round(ln.coords[0][1], 4), []).append(ln)
    out = []
    for i, y in enumerate(sorted(rows)):
        ls = sorted(rows[y], key=lambda q: q.coords[0][0], reverse=bool(i % 2))
        for q in ls:
            q = affinity.rotate(q, angle, origin=c)
            co = list(q.coords)
            out.append(Sub.poly(co[::-1] if i % 2 else co))
    return out


SKETCH = ["Kontur", "Schraffur", "Kreuzschraffur", "Konzentrisch", "Wellen", "Zickzack", "Punkte", "Handgezeichnet"]


def sketch(subs, mode, step=1.5, angle=45, seed=1):
    g = G.region(subs)
    if mode == "Kontur":
        return list(subs)
    if mode == "Handgezeichnet":
        rnd = random.Random(seed)
        out = []
        for _ in range(3):
            for s in subs:
                f = G.resample(s.flat(), max(2, step * 3))
                j = np.array([[rnd.gauss(0, step / 5), rnd.gauss(0, step / 5)] for _ in f])
                f = f + j
                if s.closed:
                    f[-1] = f[0]
                out.append(G.fit_curve(f, .1, s.closed, 80))
        return out
    if g.is_empty:
        return list(subs)
    if mode == "Schraffur":
        return hatch(g, step, angle)
    if mode == "Kreuzschraffur":
        return hatch(g, step, angle) + hatch(g, step, angle + 90)
    if mode == "Konzentrisch":
        out = []
        g = g.buffer(-step / 2)
        while not g.is_empty:
            out += G.from_region(g)
            g = g.buffer(-step)
        return out
    if mode == "Punkte":
        return [circle(p[0], p[1], .3) for p in rhinestones(subs, "Versetzt", .3, step - .3)]
    c = g.centroid
    r = affinity.rotate(g, -angle, origin=c)
    x0, y0, x1, y1 = r.bounds
    L = []
    for y in np.arange(y0, y1 + step, step):
        x = np.arange(x0 - 1, x1 + 1, step / 6)
        if mode == "Wellen":
            q = y + np.sin(x * 2 * np.pi / (step * 3)) * step / 3
        else:
            q = y + (np.abs((x / (step * 1.5)) % 2 - 1) - .5) * step * .7
        L.append(LineString(np.column_stack([x, q])))
    h = affinity.rotate(MultiLineString(L).intersection(r), angle, origin=c)
    return G.from_lines(G.merge_lines(h), fit=True)


# ---------- Linieneffekte ----------
def dashes(subs, on=3.0, off=1.0):
    """Perforation: in einzelne Striche zerlegen."""
    out = []
    for s in subs:
        f, L = s.flat(), s.length()
        k = max(1, round(L / (on + off)))
        u = L / k
        c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(f, axis=0).T))])
        for i in range(k):
            a, b = i * u, i * u + u * on / (on + off)
            mid = f[(c > a) & (c < b)]
            out.append(Sub.poly(np.vstack([[G.point_at(f, a)[0]], mid, [G.point_at(f, b)[0]]])))
    return out


def edge_effect(subs, kind, size=2.0, amp=1.0):
    """Zierkanten: Wellen, Zacken, Briefmarke, Bogen."""
    out = []
    for s in subs:
        L = s.length()
        k = max(3, round(L / size))
        f = G.resample(s.flat(), L / (k * 16))
        d = np.gradient(f, axis=0)
        if s.closed:
            d[0] = d[-1] = f[1] - f[-2]
        ln = np.hypot(d[:, 0], d[:, 1])[:, None]
        nrm = np.column_stack([d[:, 1], -d[:, 0]]) / np.maximum(ln, 1e-9)
        t = np.linspace(0, k, len(f))
        w = {"Wellen": np.sin(t * 2 * np.pi) / 2, "Zacken": np.abs((t % 1) * 2 - 1) - .5,
             "Bogen": np.sqrt(np.clip(1 - ((t % 1) * 2 - 1)**2, 0, 1)), "Briefmarke": -np.sqrt(np.clip(1 - ((t % 1) * 3 - 1.5)**2, 0, 1))}[kind]
        out.append(G.fit_curve(f + nrm * w[:, None] * amp, .04, s.closed, 40))
    return out


# ---------- Folie: Entgitterlinien, Schatten, Klebelasche ----------
def weed_box(bx, m=3.0):
    x0, y0, x1, y1 = bx
    return rect(x1 - x0 + 2 * m, y1 - y0 + 2 * m, 0, x0 - m, y0 - m)


def weed_lines(subs, m=3.0, nx=0, ny=3, gap=0.5):
    """Rahmen und Hilfslinien, die das Motiv nicht berühren."""
    x0, y0, x1, y1 = G.bbox(subs)
    fr = box(x0 - m, y0 - m, x1 + m, y1 + m)
    g = G.region(subs).buffer(gap)
    L = [LineString([(x0 - m, y), (x1 + m, y)]) for y in np.linspace(y0 - m, y1 + m, ny + 2)[1:-1]]
    L += [LineString([(x, y0 - m), (x, y1 + m)]) for x in np.linspace(x0 - m, x1 + m, nx + 2)[1:-1]]
    out = [Sub.poly(fr.exterior.coords, True)]
    if L:
        out += G.from_lines(MultiLineString(L).difference(g))
    return out


def shadow(subs, dx, dy, grow=0.0, block=True):
    g = G.region(subs)
    if grow:
        g = g.buffer(grow)
    if block:       # Schlagschatten als zusammenhängender Block
        n = max(2, int(math.hypot(dx, dy) / .15))
        parts = [g]
        for p in G.polys_of(g):
            for r in [p.exterior, *p.interiors]:
                c = list(r.coords)
                parts += [q for a, b in zip(c, c[1:]) if (q := Polygon([a, b, (b[0] + dx, b[1] + dy), (a[0] + dx, a[1] + dy)])).area > 1e-9 and q.is_valid]
        g = unary_union(parts + [affinity.translate(g, dx, dy)]) if n else g
    else:
        g = affinity.translate(g, dx, dy)
    return G.from_region(g)


# ---------- Puzzle ----------
def _tab(a, b, sign, size, rnd, jitter):
    """Kante mit Zapfen von a nach b."""
    a, b = np.array(a, float), np.array(b, float)
    u = b - a
    v = np.array([u[1], -u[0]]) * sign
    c = .5 + rnd.uniform(-1, 1) * jitter
    s = size
    P = [(0, 0), (c - .2, 0), (c - .02 - s * .3, .03), (c - s * .35, s * .25), (c - s * .75, s * .5), (c - s * .7, s), (c, s * 1.1),
         (c + s * .7, s), (c + s * .75, s * .5), (c + s * .35, s * .25), (c + .02 + s * .3, .03), (c + .2, 0), (1, 0)]
    # Catmull-Rom durch die Punkte
    q = np.array([a + u * x + v * y for x, y in P])
    n = np.hstack([q, q, q])
    for i in range(1, len(q) - 1):
        t = (q[i + 1] - q[i - 1]) / 6
        n[i, 2:4], n[i, 4:6] = q[i] - t, q[i] + t
    return Sub(n)


def puzzle(bx, cols, rows, size=.2, jitter=.05, seed=1, shape=None):
    x0, y0, x1, y1 = bx
    rnd = random.Random(seed)
    w, h = (x1 - x0) / cols, (y1 - y0) / rows
    lines = []
    for r in range(1, rows):
        for c in range(cols):
            lines.append(_tab((x0 + c * w, y0 + r * h), (x0 + (c + 1) * w, y0 + r * h), rnd.choice((1, -1)), size, rnd, jitter))
    for c in range(1, cols):
        for r in range(rows):
            lines.append(_tab((x0 + c * w, y0 + r * h), (x0 + c * w, y0 + (r + 1) * h), rnd.choice((1, -1)), size, rnd, jitter))
    if shape is None:
        return [Sub.poly(box(*bx).exterior.coords, True)], lines
    cut = MultiLineString([s.flat(.02) for s in lines]).intersection(shape) if lines else MultiLineString()
    return G.from_region(shape), G.from_lines(G.merge_lines(cut), fit=True)


# ---------- Klappkarte ----------
def popup(subs, base=12.0, depth=15.0, on=3.0, off=1.0):
    """Motiv, das aus einer gefalteten Karte aufsteht.

    Liefert Schnitt- und Faltlinien. Die Karte wird an der waagrechten Mittellinie gefaltet;
    zwei Stege der Länge depth halten das Motiv im Abstand vor der Rückwand."""
    x0, y0, x1, y1 = G.bbox(subs)
    g = G.outer(G.region(subs))
    w = x1 - x0
    m = max(15.0, depth * .8)
    fold = y1 - depth                 # Mittelfalz der Karte
    half = max(fold - (y0 - m), (y1 - fold) + m)
    card = box(x0 - m, fold - half, x1 + m, fold + half)
    # unten zwei Haltestreifen, oben Stege zur Rückwand
    foot = box(x0 + w * .15, y1 - max(3.0, (y1 - y0) * .12), x0 + w * .85, y1)
    fig = g.union(foot)
    if fig.geom_type != "Polygon":
        fig = max(G.polys_of(fig), key=lambda p: p.area)
    tw = max(4.0, min(base, w * .18))
    tabs = []
    folds = [LineString([(x0 - m, fold), (x1 + m, fold)]).difference(fig.buffer(.01)), LineString([(x0 + w * .15, y1), (x0 + w * .85, y1)])]
    for fx in (.3, .7):
        cx = x0 + w * fx
        col = fig.intersection(box(cx - tw / 2, y0 - 1, cx + tw / 2, y1 + 1))
        if col.is_empty:
            continue
        # Steg beginnt in Höhe "fold - depth" am Motivrand oben
        top = col.bounds[1]
        tabs.append(box(cx - tw / 2, top - depth, cx + tw / 2, top + .5))
        folds += [LineString([(cx - tw / 2, top - depth), (cx + tw / 2, top - depth)]), LineString([(cx - tw / 2, top), (cx + tw / 2, top)])]
        card = card.union(box(x0 - m, min(card.bounds[1], top - depth - m), x1 + m, card.bounds[3]))
    body = unary_union([fig, *tabs])
    hold = [LineString([(x0 + w * .15, y1), (x0 + w * .85, y1)])] + [f for f in folds[2::2]]
    outline = body.boundary.difference(unary_union(hold).buffer(.05))
    inner = [s for s in G.from_region(G.region(subs)) if G.region([s]).area < g.area * .98 and g.buffer(-.05).contains(G.region([s]))]
    cuts = G.from_region(card) + G.from_lines(G.merge_lines(outline), fit=True) + inner
    return cuts, dashes(G.from_lines(unary_union(folds)), on, off)


# ---------- Warp ----------
def _wrap(f):
    """f arbeitet auf u, v in -1..1 und gibt u, v zurück."""
    def make(bx, s, h):
        x0, y0, x1, y1 = bx
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, max((x1 - x0) / 2, 1e-6), max((y1 - y0) / 2, 1e-6)

        def fn(p):
            u, v = f((p[:, 0] - cx) / rx, (p[:, 1] - cy) / ry, s, h, rx / ry)
            return np.column_stack([cx + u * rx, cy + v * ry])
        return fn
    return make


def _arc(u, v, s, h, q):
    if abs(s) < 1e-3:
        return u, v
    A = s * np.pi * .95 / 1                       # Halbwinkel bei s = 1 fast ein Vollkreis
    R = q / A                                     # Radius in Einheiten von ry
    r = R - v * 1.0 if s > 0 else R - v
    return r * np.sin(u * A) / q, R - r * np.cos(u * A)


def _cone(u, v, s, h, q):
    """Konische Verformung für Becher: obere Kante breiter oder schmaler, gekrümmt."""
    return _arc(u, v, s * .5, h, q)


def _fish(u, v, s, h, q):
    r2 = np.clip(u * u + v * v, 0, 2)
    k = 1 + s * .6 * (1 - r2 / 2)
    return u * k, v * k


def _twist(u, v, s, h, q):
    r = np.hypot(u, v)
    a = s * np.pi * .7 * np.clip(1 - r / 1.45, 0, 1)
    return u * np.cos(a) - v * np.sin(a) / q, u * q * np.sin(a) + v * np.cos(a)


WARPS = {
    "Bogen": _wrap(_arc),
    "Konisch (Becher)": _wrap(_cone),
    "Bogen oben": _wrap(lambda u, v, s, h, q: (u, v - s * (1 - u * u) * (1 - v) / 2)),
    "Bogen unten": _wrap(lambda u, v, s, h, q: (u, v + s * (1 - u * u) * (1 + v) / 2)),
    "Bauch": _wrap(lambda u, v, s, h, q: (u, v * (1 + s * (1 - u * u)))),
    "Fliege": _wrap(lambda u, v, s, h, q: (u, v * (1 - s * .9 * (1 - u * u)))),
    "Flagge": _wrap(lambda u, v, s, h, q: (u, v + s * np.sin(u * np.pi) * .6)),
    "Welle": _wrap(lambda u, v, s, h, q: (u, v + s * np.sin(u * 2 * np.pi) * .5)),
    "Fisch": _wrap(lambda u, v, s, h, q: (u, v * (1 + s * .8 * np.sin((u + .3) * np.pi)))),
    "Ansteigend": _wrap(lambda u, v, s, h, q: (u, v - s * u)),
    "Trapez": _wrap(lambda u, v, s, h, q: (u * (1 + s * .8 * (v if s else 0)), v)),
    "Keil": _wrap(lambda u, v, s, h, q: (u, v * (1 + s * .85 * u))),
    "Fischauge": _wrap(_fish),
    "Wirbel": _wrap(_twist),
}


def warp_named(subs, name, s, h=0.0, bx=None):
    bx = bx or G.bbox(subs)
    fn = WARPS[name](bx, s, h)
    if h:
        base = fn

        def fn(p):
            q = base(p)
            cy, ry = (bx[1] + bx[3]) / 2, (bx[3] - bx[1]) / 2 or 1
            cx = (bx[0] + bx[2]) / 2
            return np.column_stack([cx + (q[:, 0] - cx) * (1 + h * .8 * (q[:, 1] - cy) / ry), q[:, 1]])
    step = max(.3, max(bx[2] - bx[0], bx[3] - bx[1]) / 150)
    return G.warp(subs, fn, step)


def homography(src, dst):
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.append(np.linalg.solve(np.array(A, float), np.array(b, float)), 1).reshape(3, 3)


def warp_grid(subs, bx, pts):
    """Freies Verzerren über ein 4×4-Bézier-Netz. pts: Feld 4×4×2."""
    x0, y0, x1, y1 = bx
    P = np.asarray(pts, float)

    def B(t):
        s = 1 - t
        return np.stack([s**3, 3 * t * s * s, 3 * t * t * s, t**3], 1)

    def fn(p):
        u = (p[:, 0] - x0) / max(x1 - x0, 1e-9)
        v = (p[:, 1] - y0) / max(y1 - y0, 1e-9)
        return np.einsum("ni,nj,ijk->nk", B(v), B(u), P)
    return G.warp(subs, fn, max(.3, max(x1 - x0, y1 - y0) / 150))


def grid_points(bx):
    x0, y0, x1, y1 = bx
    return [[[x0 + (x1 - x0) * i / 3, y0 + (y1 - y0) * j / 3] for i in range(4)] for j in range(4)]


# ---------- Verschachteln ----------
def nest(shapes, w, h, gap=2.0, rotations=4, margin=2.0, res=None, progress=None):
    """Platzsparend anordnen. shapes: Flächen. Ergebnis: je Form (Winkel, dx, dy, Bogen) oder None.

    Rasterverfahren: belegte Fläche wird mit der Form gefaltet (FFT); der freie Platz mit der
    kleinsten y-, dann x-Lage gewinnt. Abstand steckt in der aufgeblähten Form."""
    from PIL import Image, ImageDraw
    res = res or max(0.5, math.sqrt(w * h) / 500)
    W, H = int((w - 2 * margin) / res), int((h - 2 * margin) / res)
    if W < 1 or H < 1:
        return [None] * len(shapes)
    fw, fh = W * 2, H * 2
    order = sorted(range(len(shapes)), key=lambda i: -shapes[i].area)
    result = [None] * len(shapes)
    sheets = []

    def raster(g):
        x0, y0, x1, y1 = g.bounds
        a, b = int(math.ceil((x1 - x0) / res)) + 1, int(math.ceil((y1 - y0) / res)) + 1
        im = Image.new("1", (a, b))
        d = ImageDraw.Draw(im)
        for p in sorted(G.polys_of(g), key=lambda p: -p.area):
            d.polygon([((x - x0) / res, (y - y0) / res) for x, y in p.exterior.coords], fill=1, outline=1)
        return np.array(im, dtype=np.float32), x0, y0

    cache = {}
    for n, i in enumerate(order):
        g = shapes[i].buffer(gap / 2 + res * .75)
        best = None
        for si in range(len(sheets) + 1):
            if si == len(sheets):
                sheets.append(np.zeros((H, W), np.float32))
            F = np.fft.rfft2(sheets[si], (fh, fw))
            for r in range(rotations):
                ang = 360 * r / rotations
                key = (shapes[i].wkb, r)
                if key not in cache:
                    cache[key] = raster(affinity.rotate(g, ang, origin=(0, 0)))
                m, x0, y0 = cache[key]
                a, b = m.shape
                if a > H or b > W:
                    continue
                c = np.fft.irfft2(F * np.conj(np.fft.rfft2(m, (fh, fw))), (fh, fw))[:H - a + 1, :W - b + 1]
                free = c < .5
                if not free.any():
                    continue
                k = int(free.argmax())
                y, x = divmod(k, free.shape[1])
                score = (y + a, x + b)
                if best is None or score < best[0]:
                    best = (score, si, ang, x, y, m, x0, y0)
            if best:
                break
            if not sheets[si].any():      # passt auf keinen leeren Bogen
                break
        if best:
            _, si, ang, x, y, m, x0, y0 = best
            sheets[si][y:y + m.shape[0], x:x + m.shape[1]] += m
            result[i] = (ang, x * res + margin - x0, y * res + margin - y0, si)
        if progress and progress(n + 1, len(order)):
            break
    return result


# ---------- Kacheln ----------
def tiles(subs, w, h, overlap=5.0):
    """Großes Motiv in Bögen teilen: Liste (Spalte, Zeile, Teilpfade)."""
    x0, y0, x1, y1 = G.bbox(subs)
    cols = max(1, math.ceil((x1 - x0 - overlap) / (w - overlap) - 1e-9))
    rows = max(1, math.ceil((y1 - y0 - overlap) / (h - overlap) - 1e-9))
    g = G.region(subs)
    op = [s for s in subs if not s.closed]
    out = []
    for r in range(rows):
        for c in range(cols):
            X, Y = x0 + c * (w - overlap), y0 + r * (h - overlap)
            b = box(X, Y, X + w, Y + h)
            part = G.from_region(g.intersection(b)) if not g.is_empty else []
            if op:
                part += G.from_lines(G.lines_geom(op).intersection(b), fit=True)
            if part:
                out.append((c, r, G.subs_transform(part, G.translate(-X, -Y))))
    return cols, rows, out
