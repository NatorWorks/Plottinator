"""Dokument und Objekte."""
import base64
import copy
import io
import itertools
import json
import zipfile

from . import geom as G
from .geom import Sub

STYLE = dict(stroke="#d62828", sw=0.2, dash="", fill=None, alpha=1.0)
MACHINES = {  # Name: Schneidbreite in mm
    "Cameo 5 Alpha": 330.2, "Cameo 5 Alpha Plus": 372, "Cameo 5": 330.2, "Cameo 5 Plus": 372,
    "Cameo Pro MK-II": 609, "Cameo 4": 304.8, "Cameo 4 Plus": 372, "Cameo 4 Pro": 600,
    "Cameo 3": 304.8, "Cameo 2": 304, "Cameo": 304, "Portrait 4": 216, "Portrait 3": 203,
    "Portrait 2": 203, "Portrait": 206, "Curio": 216, "Curio 2": 304.8, "SD": 200,
    "Craft Robo CC200-20": 200, "Craft Robo CC300-20": 300, "Anderer Plotter (HPGL)": 600}
MATS = {"Keine Matte": None, "12 × 12 Zoll (Cameo)": (304.8, 304.8), "12 × 24 Zoll (Cameo)": (304.8, 609.6),
        "8 × 12 Zoll (Portrait)": (203.2, 304.8), "8,5 × 12 Zoll (Portrait 4)": (215.9, 304.8),
        "15 × 15 Zoll (Plus)": (381, 381), "24 × 24 Zoll (Pro)": (609.6, 609.6)}
MEDIA = {"Wie Matte": None, "DIN A4": (210, 297), "DIN A3": (297, 420), "DIN A5": (148, 210),
         "DIN A6": (105, 148), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6),
         "Rolle 30 cm × 3 m": (300, 3000), "Benutzerdefiniert": None}


_uid = itertools.count(1)


class Item:
    """Ein Objekt. kind: path, text, image, group."""

    def __init__(self, kind="path", subs=None, **kw):
        self.kind = kind
        self.uid = next(_uid)
        self._subs = list(subs or [])
        self.name = kw.pop("name", {"path": "Form", "text": "Text", "image": "Bild", "group": "Gruppe"}[kind])
        self.layer = kw.pop("layer", 0)
        self.cut = kw.pop("cut", "cut")       # cut | edge | none
        self.locked = kw.pop("locked", False)
        self.role = kw.pop("role", "")        # z. B. stone, weed, puzzle
        self.data = kw.pop("data", {})        # Parameter von Text und Flexformen
        self.m = kw.pop("m", G.ID)
        self.png = kw.pop("png", None)
        self.size = kw.pop("size", (0, 0))
        self.children = kw.pop("children", [])
        for k, v in STYLE.items():
            setattr(self, k, kw.pop(k, v))
        if kw:
            raise TypeError(f"unbekannte Eigenschaft {kw}")

    # Geometrie
    def subs(self):
        if self.kind == "group":
            return [s for c in self.children for s in c.subs()]
        if self.kind == "image":
            w, h = self.size
            return [Sub.poly([(0, 0), (w, 0), (w, h), (0, h)], True).transform(self.m)]
        if self.kind == "text":
            from .text import text_subs
            key = json.dumps([self.data, self.m], sort_keys=True, default=str)
            if getattr(self, "_key", None) != key:
                self._cache = G.subs_transform(text_subs(self.data), self.m)
                self._key = key
            return self._cache
        return self._subs

    def set_subs(self, subs):
        self._subs = list(subs)

    def transform(self, m):
        if self.kind == "group":
            for c in self.children:
                c.transform(m)
        elif self.kind == "path":
            self._subs = G.subs_transform(self._subs, m)
            self.data.pop("flex", None) if abs(m[1]) + abs(m[2]) > 1e-9 else None
            if "flex" in self.data:
                x, y, w, h = self.data["box"]
                self.data = {**self.data, "box": (*G.apply(m, x, y), w * m[0], h * m[3])}
        else:
            self.m = G.mul(m, self.m)

    def bbox(self):
        return G.bbox(self.subs())

    def leaves(self):
        if self.kind == "group":
            for c in self.children:
                yield from c.leaves()
        else:
            yield self

    def clone(self):
        c = copy.copy(self)
        c._subs = list(self._subs)
        c.data = dict(self.data)
        c.children = [x.clone() for x in self.children]
        return c

    def fresh(self):
        """Kopie als neues Objekt."""
        c = self.clone()

        def renew(i):
            i.uid = next(_uid)
            for k in i.children:
                renew(k)
        renew(c)
        return c

    def style(self):
        return {k: getattr(self, k) for k in STYLE}

    def derive(self, subs, **kw):
        a = dict(self.style(), layer=self.layer, cut=self.cut, name=self.name)
        a.update(kw)
        return Item("path", subs, **a)

    def to_path(self):
        """Text und Bildrahmen in einen bearbeitbaren Pfad umwandeln."""
        if self.kind in ("path", "group"):
            return self
        return self.derive(self.subs())

    # Speichern
    def to_json(self):
        d = {k: getattr(self, k) for k in ("kind", "name", "layer", "cut", "locked", "role", "data", "m", *STYLE)}
        if self.kind == "path":
            d["subs"] = [s.to_list() for s in self._subs]
        if self.kind == "image":
            d["png"], d["size"] = base64.b64encode(self.png).decode(), self.size
        if self.kind == "group":
            d["children"] = [c.to_json() for c in self.children]
        return d

    @classmethod
    def from_json(cls, d):
        d = dict(d)
        subs = [Sub(s["n"], s["c"]) for s in d.pop("subs", [])]
        ch = [cls.from_json(c) for c in d.pop("children", [])]
        if d.get("png"):
            d["png"] = base64.b64decode(d["png"])
        d["m"] = tuple(d["m"])
        return cls(d.pop("kind"), subs, children=ch, **d)


def group(items, **kw):
    return Item("group", children=list(items), **kw)


PAGE = dict(machine="Cameo 4", mat="12 × 12 Zoll (Cameo)", media="Wie Matte", w=304.8, h=304.8, landscape=False,
            color="#ffffff", regmarks=0, reg_inset=15.0, reg_len=20.0, reg_thick=0.5, margin=0.0)


class Doc:
    def __init__(self):
        self.items = []
        self.page = dict(PAGE)
        self.layers = [dict(name="Ebene 1", visible=True, locked=False, color="#d62828")]
        self.layer = 0
        self.guides = []            # ("h"|"v", mm)
        self.job = {}
        self.glyphs = {}            # Schriftentwurf: Zeichen -> Liste von Teilpfaden
        self.path = None
        self._undo, self._redo = [], []
        self._saved = None
        self.dirty = False

    def size(self):
        p = self.page
        return (p["h"], p["w"]) if p["landscape"] else (p["w"], p["h"])

    # Rückgängig
    def _state(self):
        return ([i.clone() for i in self.items], dict(self.page), copy.deepcopy(self.layers), list(self.guides), dict(self.glyphs))

    def _set(self, s):
        self.items, self.page, self.layers, self.guides, self.glyphs = (
            [i.clone() for i in s[0]], dict(s[1]), copy.deepcopy(s[2]), list(s[3]), dict(s[4]))
        self.layer = min(self.layer, len(self.layers) - 1)

    def checkpoint(self, label=""):
        self._undo.append((label, self._state()))
        self._redo.clear()
        self.dirty = True

    def drop_checkpoint(self):
        if self._undo:
            self._undo.pop()

    def undo(self):
        if self._undo:
            label, s = self._undo.pop()
            self._redo.append((label, self._state()))
            self._set(s)
            return label

    def redo(self):
        if self._redo:
            label, s = self._redo.pop()
            self._undo.append((label, self._state()))
            self._set(s)
            return label

    def visible(self, it):
        return self.layers[it.layer]["visible"] if it.layer < len(self.layers) else True

    def locked(self, it):
        return it.locked or (it.layer < len(self.layers) and self.layers[it.layer]["locked"])

    # Datei
    def to_json(self):
        return dict(format="plottinator", version=1, page=self.page, layers=self.layers, guides=self.guides, job=self.job,
                    items=[i.to_json() for i in self.items],
                    glyphs={k: [s.to_list() for s in v] for k, v in self.glyphs.items()})

    def dumps(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("dokument.json", json.dumps(self.to_json(), ensure_ascii=False))
        return b.getvalue()

    def save(self, path):
        import os
        data = self.dumps()
        with open(path + ".neu", "wb") as f:
            f.write(data)
        os.replace(path + ".neu", path)     # nie eine halbe Datei hinterlassen
        self.path, self.dirty = path, False

    @classmethod
    def load(cls, path):
        with zipfile.ZipFile(path) as z:
            j = json.loads(z.read("dokument.json"))
        if j.get("format") not in ("plottinator", "cutout", "plotterling"):     # frühere Namen
            raise ValueError("Keine Plottinator-Datei")
        d = cls()
        d.page.update(j["page"])
        d.layers, d.job = j["layers"], j.get("job", {})
        d.guides = [tuple(g) for g in j.get("guides", [])]
        d.items = [Item.from_json(i) for i in j["items"]]
        d.glyphs = {k: [Sub(s["n"], s["c"]) for s in v] for k, v in j.get("glyphs", {}).items()}
        d.path = path
        return d
