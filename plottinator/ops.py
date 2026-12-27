"""Befehle mit Parametern. Jeder Effekt: (Beschreibung, Parameter, Funktion).

Parameter: Name -> (Art, Beschriftung, Start, min, max) mit Art f, i, b, c (Auswahl) oder t (Text).
Funktion(doc, objekte, p) -> (neue Objekte, ersetzt die alten?).
"""
import csv
import math

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import polygonize, unary_union

from . import effects as E
from . import geom as G
from .geom import Sub
from .model import Item, group


def leaves(items):
    return [q for i in items for q in i.leaves() if q.kind != "image"]


def each(fn, **kw):
    """Je Einzelform umwandeln, Gruppen bleiben erhalten."""
    def conv(i, p):
        if i.kind == "group":
            c = i.clone()
            c.children = [conv(q, p) for q in i.children]
            return c
        if i.kind == "image":
            return i
        s = fn(i.subs(), p)
        return i.derive(s, **kw) if s else i

    def run(doc, items, p):
        return [conv(i, p) for i in items], True
    return run


def allsubs(items):
    return [s for i in leaves(items) for s in i.subs()]


def _offset(doc, items, p):
    if p["joint"]:
        s = G.offset(allsubs(items), p["d"], p["corner"], p["holes"])
        return ([items[0].derive(s, name="Versatz", fill=None)] if s else []), False
    out = []
    for i in items:
        s = G.offset(allsubs([i]), p["d"], p["corner"], p["holes"])
        if s:
            out.append(next(i.leaves()).derive(s, name="Versatz", fill=None))
    return out, False


def _shadow(doc, items, p):
    a = math.radians(p["a"])
    s = E.shadow(allsubs(items), p["d"] * math.cos(a), p["d"] * math.sin(a), p["g"], p["block"])
    sh = items[0].derive(s, name="Schatten", fill={"t": "solid", "c": p["col"]}, stroke=p["col"])
    return [sh, *items], True


def _weed(doc, items, p):
    s = E.weed_lines(allsubs(items), p["m"], p["nx"], p["ny"], p["gap"])
    return [Item("path", s, name="Entgitterlinien", role="weed", stroke="#1d4ed8", layer=items[0].layer)], False


def _sketch(doc, items, p):
    out = []
    for i in leaves(items):
        s = E.sketch(i.subs(), p["mode"], p["step"], p["a"], p["seed"])
        if p["edge"] and p["mode"] not in ("Kontur", "Handgezeichnet"):
            s = list(i.subs()) + s
        out.append(i.derive(s, name="Skizze", fill=None, role="sketch"))
    return out, True


def _stones(doc, items, p):
    d = E.STONES[p["size"]] if p["size"] in E.STONES else p["d"]
    pts = []
    for i in leaves(items):
        pts += E.rhinestones(i.subs(), p["mode"], d + p["extra"], p["gap"])
    it = Item("path", [E.circle(x, y, d + p["extra"]) for x, y in pts], name=f"Strass {p['size']} ({len(pts)} Stück)", role="stone",
              stroke="#7e22ce", fill={"t": "solid", "c": "#e9d5ff"}, layer=items[0].layer)
    return ([it] if pts else []), p["replace"]


def _puzzle(doc, items, p):
    if p["shape"]:
        reg = G.outer(G.region(allsubs(items)))
        if reg.is_empty:
            return [], False
        o, l = E.puzzle(reg.bounds, p["cols"], p["rows"], p["size"], p["jit"], p["seed"], reg)
    else:
        o, l = E.puzzle(G.bbox([s for i in items for s in i.subs()]), p["cols"], p["rows"], p["size"], p["jit"], p["seed"])
    return [Item("path", o, name="Puzzle-Umriss", layer=items[0].layer), Item("path", l, name="Puzzle-Schnitte", role="puzzle", layer=items[0].layer)], False


def _popup(doc, items, p):
    c, f = E.popup(allsubs(items), p["w"], p["d"], p["on"], p["off"])
    return [group([Item("path", c, name="Schnitt"), Item("path", f, name="Falz", stroke="#1d4ed8")], name="Klappkarte", layer=items[0].layer)], True


def _warp(doc, items, p):
    bx = G.bbox(allsubs(items))
    return each(lambda s, q: E.warp_named(s, p["form"], p["s"] / 100, p["h"] / 100, bx))(doc, items, p)


def _persp(doc, items, p):
    bx = G.bbox(allsubs(items))
    x0, y0, x1, y1 = bx
    w, h = (x1 - x0) / 100, (y1 - y0) / 100
    M = E.homography([(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                     [(x0 + p["ox"] * w, y0 + p["ly"] * h), (x1 - p["ox"] * w, y0 + p["ry"] * h), (x1 - p["ux"] * w, y1 - p["ry"] * h), (x0 + p["ux"] * w, y1 - p["ly"] * h)])

    def fn(q):
        r = np.column_stack([q, np.ones(len(q))]) @ M.T
        return r[:, :2] / r[:, 2:]
    return each(lambda s, q: G.warp(s, fn, max(.3, w * .7)))(doc, items, p)


def _matrix(doc, items, p):
    b = G.bbox([s for i in items for s in i.subs()])
    W, H = doc.size()
    w, h = b[2] - b[0], b[3] - b[1]
    cols, rows = p["cols"], p["rows"]
    if p["fill"]:
        cols = max(1, int((W - b[0] - p["m"] + p["gx"]) // (w + p["gx"])))
        rows = max(1, int((H - b[1] - p["m"] + p["gy"]) // (h + p["gy"])))
    out = []
    for r in range(rows):
        for c in range(cols):
            if r == c == 0:
                continue
            for i in items:
                q = i.fresh()
                q.transform(G.translate(c * (w + p["gx"]), r * (h + p["gy"])))
                out.append(q)
    return out, False


def _radial(doc, items, p):
    b = G.bbox([s for i in items for s in i.subs()])
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2 + p["r"]
    out = []
    for k in range(1, p["n"]):
        a = p["sweep"] * k / (p["n"] if abs(p["sweep"]) >= 360 else p["n"] - 1)
        for i in items:
            q = i.fresh()
            q.transform(G.rotate(a, cx, cy))
            if not p["turn"]:
                x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                X, Y = G.apply(G.rotate(a, cx, cy), x, y)
                q.transform(G.rotate(-a, X, Y))
            out.append(q)
    return out, False


def _onpath(doc, items, p):
    if len(items) < 2:
        raise ValueError("Bitte zuerst das Motiv, dann den Pfad auswählen.")
    path, obj = items[-1], items[:-1]
    b = G.bbox([s for i in obj for s in i.subs()])
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    out = []
    for s in path.subs():
        f, L = s.flat(), s.length()
        for k in range(p["n"]):
            q, a = G.point_at(f, L * k / (p["n"] if s.closed else max(1, p["n"] - 1)))
            for i in obj:
                c = i.fresh()
                c.transform(G.mul(G.translate(q[0], q[1]), G.mul(G.rotate(a if p["turn"] else 0), G.translate(-cx, -cy))))
                out.append(c)
    return out, False


def _mirror(doc, items, p):
    b = G.bbox([s for i in items for s in i.subs()])
    g = p["gap"] / 2
    m = {"rechts": G.scale(-1, 1, b[2] + g, 0), "links": G.scale(-1, 1, b[0] - g, 0), "oben": G.scale(1, -1, 0, b[1] - g), "unten": G.scale(1, -1, 0, b[3] + g)}[p["side"]]
    out = []
    for i in items:
        q = i.fresh()
        q.transform(m)
        out.append(q)
    return out, False


def _tiles(doc, items, p):
    W, H = doc.size()
    w, h = p["w"] or W - 10, p["h"] or H - 10
    if min(w, h) <= p["o"] * 2:
        raise ValueError("Die Kacheln sind kleiner als die Überlappung.")
    out = []
    for i in leaves(items):
        bx = G.bbox(allsubs(items))
        # gemeinsames Raster für alle Farben
        frame = Sub.poly([(bx[0], bx[1]), (bx[2], bx[3])])
        cols, rows, ts = E.tiles(i.subs() + [frame], w, h, p["o"])
        for c, r, _ in ts:
            from shapely.geometry import box
            X, Y = bx[0] + c * (w - p["o"]), bx[1] + r * (h - p["o"])
            b = box(X, Y, X + w, Y + h)
            g = G.region(i.subs())
            s = G.from_region(g.intersection(b)) if not g.is_empty else []
            op = [q for q in i.subs() if not q.closed]
            if op:
                s += G.from_lines(G.lines_geom(op).intersection(b), fit=True)
            if s:
                k = r * cols + c
                out.append(i.derive(G.subs_transform(s, G.translate(5 - X + k * (W + 40), 5 - Y)), name=f"Kachel {k + 1}"))
    return out, True


def _serial(doc, items, p):
    t = next((i for i in leaves(items) if i.kind == "text"), None)
    if not t or "{" not in t.data["text"]:
        raise ValueError("Das Textfeld braucht einen Platzhalter, zum Beispiel „Nr. {nr}“ oder „{Name}“ mit CSV-Datei.")
    rows = []
    if p["csv"]:
        with open(p["csv"], encoding="utf-8-sig", newline="") as f:
            txt = f.read()
        dlm = ";" if txt.count(";") > txt.count(",") else ","
        rows = list(csv.DictReader(txt.splitlines(), delimiter=dlm))
    else:
        rows = [{} for _ in range(p["n"])]
    b = G.bbox([s for i in items for s in i.subs()])
    w, h = b[2] - b[0] + p["gap"], b[3] - b[1] + p["gap"]
    out = []
    for k, r in enumerate(rows[:2000]):
        nr = str(p["start"] + k).zfill(p["dig"])
        for i in items:
            q = i.fresh()
            for lf in q.leaves():
                if lf.kind == "text":
                    s = lf.data["text"].replace("{nr}", nr)
                    for a, v in r.items():
                        s = s.replace("{" + str(a) + "}", str(v))
                    lf.data = {**lf.data, "text": s}
            q.transform(G.translate((k % p["cols"]) * w, (k // p["cols"]) * h))
            out.append(q)
    return out, True


F, I, B, C, T = "f", "i", "b", "c", "t"
EFFECTS = {
    "Versatz": ("Kontur mit Abstand nach außen oder innen", dict(d=(F, "Abstand (mm)", 3, -100, 100), corner=(C, "Ecken", ["rund", "spitz"]),
                holes=(B, "Innenkonturen behalten", False), joint=(B, "Alle Formen gemeinsam", True)), _offset),
    "Schatten": ("Schlagschatten für mehrfarbige Folien", dict(d=(F, "Länge (mm)", 5, 0, 200), a=(F, "Richtung (°)", 45, -360, 360),
                 g=(F, "Verbreitern (mm)", 0, 0, 50), block=(B, "Als Block verbinden", True), col=(T, "Farbe", "#333333")), _shadow),
    "Entgitterlinien": ("Rahmen und Hilfsschnitte zum leichten Abziehen", dict(m=(F, "Rand (mm)", 3, 0, 50), ny=(I, "Waagrechte Linien", 3, 0, 60),
                        nx=(I, "Senkrechte Linien", 0, 0, 60), gap=(F, "Abstand zum Motiv (mm)", .5, 0, 10)), _weed),
    "Perforation": ("Linie in Striche und Stege zerlegen", dict(on=(F, "Schnitt (mm)", 3, .1, 50), off=(F, "Steg (mm)", 1, .1, 50)),
                    each(lambda s, p: E.dashes(s, p["on"], p["off"]))),
    "Zierkante": ("Kante mit Wellen, Zacken oder Bögen", dict(kind=(C, "Art", ["Wellen", "Zacken", "Bogen", "Briefmarke"]), size=(F, "Länge (mm)", 5, .5, 100),
                  amp=(F, "Höhe (mm)", 2, .1, 50)), each(lambda s, p: E.edge_effect(s, p["kind"], p["size"], p["amp"]))),
    "Ecken runden": ("Alle Ecken mit einem Radius versehen", dict(r=(F, "Radius (mm)", 2, .1, 100)), each(lambda s, p: G.round_corners(s, p["r"]))),
    "Vereinfachen": ("Überflüssige Punkte entfernen", dict(t=(F, "Toleranz (mm)", .1, .005, 5)), each(lambda s, p: G.simplify(s, p["t"]))),
    "Glätten": ("Unruhige Linien beruhigen", dict(k=(I, "Stärke", 5, 1, 60)), each(lambda s, p: G.smooth(s, p["k"]))),
    "Warp": ("Objekte und Text in Form bringen", dict(form=(C, "Form", list(E.WARPS)), s=(F, "Stärke (%)", 40, -100, 100), h=(F, "Trapez (%)", 0, -100, 100)), _warp),
    "Perspektive": ("Über die vier Ecken neigen", dict(ox=(F, "Oben schmaler (%)", 20, -100, 49), ux=(F, "Unten schmaler (%)", 0, -100, 49),
                    ly=(F, "Links kürzer (%)", 0, -100, 49), ry=(F, "Rechts kürzer (%)", 0, -100, 49)), _persp),
    "Skizze": ("Flächen für Stifte und Prägewerkzeuge füllen", dict(mode=(C, "Art", E.SKETCH[1:]), step=(F, "Linienabstand (mm)", 1.5, .2, 30), a=(F, "Winkel (°)", 45, -180, 180),
               edge=(B, "Kontur mitzeichnen", True), seed=(I, "Zufall", 1, 1, 999)), _sketch),
    "Strass": ("Steine auf Kanten und Flächen verteilen", dict(size=(C, "Steingröße", list(E.STONES) + ["Eigene"], 3), d=(F, "Eigene Größe (mm)", 3, 1, 30),
               mode=(C, "Verteilung", ["Radial", "Kante", "Versetzt", "Raster"]), gap=(F, "Abstand (mm)", .5, 0, 20), extra=(F, "Loch größer als Stein (mm)", .4, 0, 2),
               replace=(B, "Vorlage ersetzen", False)), _stones),
    "Puzzle": ("Puzzleteile aus Fläche oder Bild", dict(cols=(I, "Spalten", 5, 1, 60), rows=(I, "Reihen", 4, 1, 60), size=(F, "Zapfengröße", .2, .08, .3),
               jit=(F, "Unregelmäßigkeit", .05, 0, .12), seed=(I, "Variante", 1, 1, 999), shape=(B, "Umriss der Form verwenden", True)), _puzzle),
    "Klappkarte": ("Motiv, das aus der Karte aufsteht", dict(d=(F, "Abstand zur Rückwand (mm)", 15, 3, 100), w=(F, "Stegbreite (mm)", 10, 2, 60),
                   on=(F, "Falz: Schnitt (mm)", 3, .1, 20), off=(F, "Falz: Steg (mm)", 1, .1, 20)), _popup),
    "Matrixkopie": ("Reihen und Spalten, auf Wunsch blattfüllend", dict(cols=(I, "Spalten", 3, 1, 200), rows=(I, "Reihen", 3, 1, 200), gx=(F, "Abstand waagrecht (mm)", 3, -500, 500),
                    gy=(F, "Abstand senkrecht (mm)", 3, -500, 500), fill=(B, "Blatt füllen", False), m=(F, "Rand beim Füllen (mm)", 3, 0, 100)), _matrix),
    "Kreiskopie": ("Kopien im Kreis", dict(n=(I, "Anzahl", 8, 2, 360), r=(F, "Radius (mm)", 40, -1000, 1000), sweep=(F, "Bogen (°)", 360, -360, 360), turn=(B, "Mitdrehen", True)), _radial),
    "Kopien auf Pfad": ("Motiv entlang des zuletzt gewählten Pfads", dict(n=(I, "Anzahl", 10, 2, 500), turn=(B, "Mitdrehen", True)), _onpath),
    "Spiegelkopie": ("Gespiegelte Kopie daneben", dict(side=(C, "Seite", ["rechts", "links", "oben", "unten"]), gap=(F, "Abstand (mm)", 0, -100, 500)), _mirror),
    "Kacheln": ("Großes Motiv auf mehrere Bögen teilen", dict(w=(F, "Kachelbreite (mm, 0 = Seite)", 0, 0, 2000), h=(F, "Kachelhöhe (mm, 0 = Seite)", 0, 0, 5000),
                o=(F, "Überlappung (mm)", 5, 0, 100)), _tiles),
    "Serientext": ("Nummern oder CSV-Daten in Kopien einsetzen", dict(start=(I, "Startnummer", 1, 0, 999999), n=(I, "Anzahl", 10, 1, 2000), dig=(I, "Stellen", 1, 1, 8),
                   cols=(I, "Spalten", 3, 1, 100), gap=(F, "Abstand (mm)", 5, 0, 200), csv=("file", "CSV-Datei", "")), _serial),
}


# ---------- Befehle ohne Parameter ----------
def weld(items):
    g = unary_union([G.region(i.subs()) for i in leaves(items)])
    op = [s for i in leaves(items) for s in i.subs() if not s.closed]
    return [next(items[0].leaves()).derive(G.from_region(g) + op, name="Verschweißt")]


def subtract(items, all_=False):
    """Obere Formen von der untersten abziehen; all_: jede Form von allen darunter."""
    lv = leaves(items)
    if not all_:
        cut = unary_union([G.region(i.subs()) for i in lv[1:]])
        lv = lv[:1]
        regs = [G.region(lv[0].subs()).difference(cut)]
    else:
        reg = [G.region(i.subs()) for i in lv]
        regs = [r.difference(unary_union(reg[k + 1:])) if reg[k + 1:] else r for k, r in enumerate(reg)]
    return [i.derive(G.from_region(r)) for i, r in zip(lv, regs) if r.area > 1e-4]


def intersect(items):
    lv = leaves(items)
    g = G.region(lv[0].subs())
    for i in lv[1:]:
        g = g.intersection(G.region(i.subs()))
    return [lv[0].derive(G.from_region(g), name="Schnittmenge")] if g.area > 1e-4 else []


def crop(items):
    """Alles auf Bereiche beschneiden, die mindestens zwei Formen bedecken; Farben bleiben."""
    lv = leaves(items)
    reg = [G.region(i.subs()) for i in lv]
    out = []
    for k, i in enumerate(lv):
        o = unary_union([r for j, r in enumerate(reg) if j != k])
        r = reg[k].intersection(o)
        if r.area > 1e-4:
            out.append(i.derive(G.from_region(r)))
    return out


def divide(items):
    """In alle Teilflächen zerlegen."""
    lv = leaves(items)
    reg = [G.region(i.subs()) for i in lv]
    out = []
    for f in polygonize(unary_union([l for r in reg for l in G.lines_of(r)])):
        q = f.representative_point()
        top = [k for k, r in enumerate(reg) if r.contains(q)]
        if top and f.area > 1e-3:
            out.append(lv[top[-1]].derive(G.from_region(f)))
    return out


def compound(items):
    lv = leaves(items)
    return [lv[0].derive([s for i in lv for s in i.subs()], name="Verbundpfad")]


def release(items):
    """Verbundpfad lösen; Löcher werden eigene Formen."""
    return [i.derive([s]) for i in leaves(items) for s in i.subs()]


def split_parts(items):
    """Getrennte Teile, Löcher bleiben bei ihrer Form (z. B. einzelne Buchstaben)."""
    out = []
    for i in leaves(items):
        closed = [(s, G.region([s])) for s in i.subs() if s.closed]
        for p in G.polys_of(G.region(i.subs())):
            part = []
            for ring in [p.exterior, *p.interiors]:
                r = Polygon(ring)
                # ursprüngliche Kurve verwenden, wenn sie dem Ring entspricht
                s = next((s for s, g in closed if abs(g.area - r.area) < 1e-3 * max(1, r.area) and g.symmetric_difference(r).area < 1e-2 * max(1, r.area)), None)
                part.append(s or G.fit_curve(np.array(ring.coords), .05, True))
            out.append(i.derive(part))
        out += [i.derive([s]) for s in i.subs() if not s.closed]
    return out


def nesting(doc, items, gap, rotations, progress=None):
    """Objekte auf der Seite verschachteln. Gibt die Zahl der nicht untergebrachten zurück."""
    W, H = doc.size()
    shapes = []
    for i in items:
        g = G.region(allsubs([i])) if i.kind != "image" else G.region(i.subs())
        op = [s for s in allsubs([i]) if not s.closed]
        if op:
            g = g.union(G.lines_geom(op).buffer(.1))
        shapes.append(unary_union([*G.polys_of(g)]) if not g.is_empty else G.region(i.subs()).envelope)
    res = E.nest(shapes, W, H, gap, rotations, max(2.0, doc.page.get("margin", 0)), progress=progress)
    bad = 0
    for i, r in zip(items, res):
        if r is None:
            bad += 1
            continue
        a, dx, dy, sheet = r
        i.transform(G.mul(G.translate(dx + sheet * (W + 40), dy), G.rotate(a)))
    return bad


def usage(doc):
    """Genutzter Anteil der Seite: (Prozent der Fläche, belegte Höhe in mm)."""
    W, H = doc.size()
    gs = [G.outer(G.region(i.subs())) for i in doc.items if doc.visible(i) and i.cut != "none"]
    if not gs:
        return 0.0, 0.0
    u = unary_union(gs)
    return u.area / (W * H) * 100, min(H, max(0, u.bounds[3]))
