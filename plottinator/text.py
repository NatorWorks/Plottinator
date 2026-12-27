"""Text in Pfade: Systemschriften, Einlinien-Schriften für Stifte, Text auf Pfad."""
import numpy as np
from PyQt6.QtGui import QFont, QFontMetricsF, QPainterPath

from . import geom as G
from .geom import Sub

LINE_FONTS = {"Strich: Einfach": "futural", "Strich: Kräftig": "futuram", "Strich: Roman": "rowmans",
              "Strich: Antiqua": "timesr", "Strich: Antiqua kursiv": "timesi", "Strich: Handschrift": "scripts",
              "Strich: Handschrift kräftig": "scriptc", "Strich: Kursiv": "cursive", "Strich: Gotisch": "gothicger"}
DEFAULT = dict(text="Text", family="DejaVu Sans", size=72.0, bold=False, italic=False, align="l", spacing=0.0,
               line=100.0, path=None, shift=0.0, gap=0.0, flip=False)
_hershey = {}


def from_qpath(p):
    """QPainterPath -> Teilpfade."""
    out, cur, i = [], [], 0
    E = QPainterPath.ElementType

    def end():
        if len(cur) > 1:
            n = np.array(cur)
            closed = np.allclose(n[0, :2], n[-1, :2], atol=1e-6)
            if closed:
                n[0, 2:4] = n[-1, 2:4]
                n = n[:-1]
            if len(n) > 1:
                out.append(Sub(n, closed))
        cur.clear()

    while i < p.elementCount():
        e = p.elementAt(i)
        if e.type == E.MoveToElement:
            end()
            cur.append([e.x, e.y] * 3)
        elif e.type == E.LineToElement:
            cur.append([e.x, e.y] * 3)
        elif e.type == E.CurveToElement:
            b, c = p.elementAt(i + 1), p.elementAt(i + 2)
            cur[-1][4:6] = [e.x, e.y]
            cur.append([c.x, c.y, b.x, b.y, c.x, c.y])
            i += 2
        i += 1
    end()
    return out


def to_qpath(subs):
    p = QPainterPath()
    for s in subs:
        if len(s.n) < 1:
            continue
        p.moveTo(*s.n[0, :2])
        for a, b, c, d in s.segments():
            if (a == b).all() and (c == d).all():
                p.lineTo(*d)
            else:
                p.cubicTo(*b, *c, *d)
        if s.closed:
            p.closeSubpath()
    return p


def _hfont(name):
    if name not in _hershey:
        from HersheyFonts import HersheyFonts
        f = HersheyFonts()
        f.load_default_font(name)
        _hershey[name] = f
    return _hershey[name]


def _hershey_char(f, ch):
    """Striche und Breite eines Zeichens; Umlaute und ß werden zusammengesetzt."""
    if ch == "ß":
        pts = [(3, 9), (3, -8), (4, -11), (7, -12), (10, -11), (11, -8), (10, -5), (7, -3), (10, -2), (12, 1), (12, 5), (10, 8), (7, 9)]
        return [pts], 15
    base = {"ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U", "é": "e", "è": "e", "–": "-", "’": "'", "„": '"', "“": '"'}.get(ch, ch)
    try:
        g = next(iter(f.glyphs_by_name(base)), None) if hasattr(f, "glyphs_by_name") else None
    except Exception:
        g = None
    st = [list(map(tuple, s)) for s in f.strokes_for_text(base)] if base != " " else []
    if g is not None:
        w = g.char_width
    else:
        w = (max(x for s in st for x, _ in s) + 3) if st else 10
    if ch in "äöüÄÖÜ" and st:
        xs = [x for s in st for x, _ in s]
        top = min(y for s in st for _, y in s) - 4
        c = (min(xs) + max(xs)) / 2
        for d in (-3, 3):
            st.append([(c + d, top), (c + d, top - 1.2)])
    return st, w


def glyph_run(d, line):
    """Liste (Teilpfade, Vorschub) in mm, Grundlinie bei y = 0."""
    mm = d["size"] * 25.4 / 72
    out = []
    if d["family"] in LINE_FONTS:
        f = _hfont(LINE_FONTS[d["family"]])
        k = mm / 30
        for ch in line:
            st, w = _hershey_char(f, ch)
            subs = [Sub.poly([(x * k, (y - 9) * k) for x, y in s]) for s in st if len(s) > 1]
            if d["italic"]:
                subs = G.subs_transform(subs, G.shear(-12, 0))
            out.append((subs, w * k))
        return out
    q = QFont(d["family"])
    q.setPixelSize(1000)
    q.setBold(d["bold"])
    q.setItalic(d["italic"])
    q.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    fm = QFontMetricsF(q)
    k = mm / 1000
    prev = 0.0
    for i, ch in enumerate(line):
        adv = fm.horizontalAdvance(line[:i + 1])       # enthält die Unterschneidung
        p = QPainterPath()
        p.addText(0, 0, q, ch)
        out.append((G.subs_transform(from_qpath(p), (k, 0, 0, k, 0, 0)), (adv - prev) * k))
        prev = adv
    return out


def text_subs(d):
    d = {**DEFAULT, **d}
    mm = d["size"] * 25.4 / 72
    lines = d["text"].split("\n")
    runs = [glyph_run(d, ln) for ln in lines]
    widths = [sum(a for _, a in r) + d["spacing"] * max(0, len(r) - 1) for r in runs]
    out = []
    if d["path"]:
        s = Sub(d["path"]["n"], d["path"]["c"])
        if d["flip"]:
            s = s.reversed()
        f = s.flat()
        total = s.length()
        x = d["shift"] + {"l": 0, "c": (total - widths[0]) / 2, "r": total - widths[0]}[d["align"]]
        for subs, adv in runs[0]:
            mid = x + adv / 2
            if s.closed:
                mid %= total
            if 0 <= mid <= total:
                p, ang = G.point_at(f, mid)
                m = G.mul(G.translate(*p), G.mul(G.rotate(ang), G.translate(-adv / 2, -d["gap"])))
                out += G.subs_transform(subs, m)
            x += adv + d["spacing"]
        return out
    wmax = max(widths) if widths else 0
    for i, r in enumerate(runs):
        x = {"l": 0, "c": (wmax - widths[i]) / 2, "r": wmax - widths[i]}[d["align"]]
        y = i * mm * 1.2 * d["line"] / 100
        for subs, adv in r:
            out += G.subs_transform(subs, G.translate(x, y))
            x += adv + d["spacing"]
    return out


def export_font(glyphs, path, name="Meine Schrift", ref_height=20.0):
    """Schrift aus gezeichneten Zeichen: TTF mit Einheit 1000/em, ref_height mm = Versalhöhe 700."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    k = 700 / ref_height
    fb = FontBuilder(1000, isTTF=True)
    order, cmap, gl, met = [".notdef", "space"], {32: "space"}, {}, {".notdef": (500, 0), "space": (300, 0)}
    for n in order:
        gl[n] = TTGlyphPen(None).glyph()
    for ch, subs in glyphs.items():
        n = f"uni{ord(ch):04X}"
        pen = TTGlyphPen(None)
        cp = Cu2QuPen(pen, 1.0, reverse_direction=True)
        x0, _, x1, _ = G.bbox(subs)
        for s in subs:
            q = (s.n.reshape(-1, 2) - (x0, 0)) * (k, -k) + (50, 0)
            q = q.reshape(-1, 6)
            cp.moveTo(tuple(q[0, :2]))
            for i in range(len(q)):
                j = (i + 1) % len(q)
                cp.curveTo(tuple(q[i, 4:6]), tuple(q[j, 2:4]), tuple(q[j, :2]))
            cp.closePath()
        gl[n] = pen.glyph()
        order.append(n)
        cmap[ord(ch)] = n
        met[n] = (int((x1 - x0) * k + 100), 50)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(gl)
    fb.setupHorizontalMetrics(met)
    fb.setupHorizontalHeader(ascent=900, descent=-250)
    ps = "".join(c for c in name if c.isascii() and c.isalnum()) or "Schrift"
    fb.setupNameTable(dict(familyName=name, styleName="Regular", uniqueFontIdentifier=ps, fullName=name, psName=ps + "-Regular", version="Version 1.0"))
    fb.setupOS2(sTypoAscender=900, sTypoDescender=-250, usWinAscent=1000, usWinDescent=300)
    fb.setupPost()
    fb.save(path)
