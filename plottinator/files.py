"""Import und Export."""
import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from . import geom as G
from .geom import Sub
from .model import Item, group

EMB = (".pes", ".dst", ".exp", ".jef", ".xxx", ".vp3", ".hus", ".pec", ".sew")
IMG = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")
OPEN_FILTER = ("Alle unterstützten Dateien (*.plott *.cutout *.svg *.svgz *.dxf *.pdf *.ai *.eps *.ps *.cdr *.plt *.hpgl "
               + " ".join("*" + e for e in EMB + IMG) + ");;Plottinator (*.plott *.cutout);;Vektor (*.svg *.svgz *.dxf *.pdf *.ai *.eps *.ps *.cdr *.plt *.hpgl);;"
               "Bilder (" + " ".join("*" + e for e in IMG) + ");;Stickdateien (" + " ".join("*" + e for e in EMB) + ")")
SAVE_FILTER = "SVG (*.svg);;PDF (*.pdf);;PNG (*.png);;JPEG (*.jpg);;DXF (*.dxf);;HPGL (*.plt)"


class ImportFehler(Exception):
    pass


def load(path, page=1):
    e = os.path.splitext(path)[1].lower()
    if e in (".svg", ".svgz"):
        return load_svg(path)
    if e == ".dxf":
        return load_dxf(path)
    if e in (".pdf", ".ai", ".eps", ".ps", ".cdr"):
        return load_via_svg(path, e, page)
    if e in EMB:
        return load_embroidery(path)
    if e in (".plt", ".hpgl"):
        return load_hpgl(path)
    if e in IMG:
        return [load_image(path)]
    if e in (".studio", ".studio3", ".gsd", ".gsp"):
        raise ImportFehler("Dieses Format ist nicht offengelegt und kann nicht gelesen werden.\n"
                           "Bitte das Motiv im Ursprungsprogramm als SVG oder PDF speichern.")
    raise ImportFehler("Unbekanntes Dateiformat: " + e)


def _fitz():
    """PyMuPDF, im Komplettpaket enthalten; sonst übernimmt poppler."""
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        return None


def pdf_pages(path):
    try:
        if _fitz():
            with _fitz().open(path) as d:
                return len(d)
        t = subprocess.run(["pdfinfo", path], capture_output=True, text=True, errors="replace", timeout=30, **NOWIN).stdout
        return int(re.search(r"Pages:\s+(\d+)", t).group(1))
    except Exception:
        return 1


# ---------- SVG ----------
def _hex(c):
    if c is None or c.value is None:
        return None
    return c.hexrgb


def _path_subs(p, k):
    import svgelements as S
    p = abs(p)
    p.approximate_arcs_with_cubics()
    out = []
    for sp in p.as_subpaths():
        cur, closed = [], False
        for s in sp:
            if isinstance(s, S.Move):
                if s.end is not None:
                    cur.append([s.end.x, s.end.y] * 3)
            elif isinstance(s, S.Close):
                closed = True
            elif isinstance(s, S.Line):
                cur.append([s.end.x, s.end.y] * 3)
            elif isinstance(s, (S.CubicBezier, S.QuadraticBezier)):
                a, e = s.start, s.end
                if isinstance(s, S.CubicBezier):
                    c1, c2 = (s.control1.x, s.control1.y), (s.control2.x, s.control2.y)
                else:
                    q = s.control
                    c1 = (a.x + (q.x - a.x) * 2 / 3, a.y + (q.y - a.y) * 2 / 3)
                    c2 = (e.x + (q.x - e.x) * 2 / 3, e.y + (q.y - e.y) * 2 / 3)
                if not cur:
                    cur.append([a.x, a.y] * 3)
                cur[-1][4:6] = c1
                cur.append([e.x, e.y, *c2, e.x, e.y])
        if len(cur) < 2:
            continue
        n = np.array(cur) * k
        if np.allclose(n[0, :2], n[-1, :2], atol=1e-4) and len(n) > 2:
            n[0, 2:4] = n[-1, 2:4]
            n, closed = n[:-1], True
        out.append(Sub(n, closed))
    return out


def load_svg(path):
    import svgelements as S
    if path.endswith("z"):
        import gzip
        src = io.BytesIO(gzip.open(path).read())
    else:
        src = path
    svg = S.SVG.parse(src, reify=True, ppi=96.0)
    k = 25.4 / 96
    out = []

    def walk(els):
        res = []
        for el in els:
            if isinstance(el, S.Group) and not isinstance(el, S.SVG):
                ch = walk(el)
                if len(ch) > 1:
                    res.append(group(ch, name=(el.id or "Gruppe")[:40]))
                else:
                    res += ch
                continue
            vals = getattr(el, "values", {}) or {}
            if vals.get("display") == "none" or vals.get("visibility") == "hidden":
                continue
            if isinstance(el, S.SVGText) and el.text:
                fs = float(el.font_size or 16)
                fam = (el.font_family or "DejaVu Sans").split(",")[0].strip("'\" ")
                m = el.transform
                an = {"middle": "c", "end": "r"}.get(el.anchor, "l")
                it = Item("text", data=dict(text=str(el.text), family=fam, size=fs * .75, bold=str(el.font_weight) in ("bold", "700"),
                                            italic=el.font_style == "italic", align="l"), name=str(el.text)[:30])
                it.m = (m.a, m.b, m.c, m.d, m.e * k, m.f * k)
                w = it.bbox()
                dx = -(w[2] - w[0]) * {"l": 0, "c": .5, "r": 1}[an] if w else 0
                it.m = G.mul(it.m, G.translate(el.x * k + dx, el.y * k))
                it.stroke, it.fill = _hex(el.fill) or "#000000", {"t": "solid", "c": _hex(el.fill) or "#000000"}
                res.append(it)
                continue
            if isinstance(el, S.SVGImage):
                try:
                    el.load(os.path.dirname(os.path.abspath(path)))
                    b = io.BytesIO()
                    el.image.convert("RGBA").save(b, "PNG")
                    w, h = el.image.size
                    m = el.transform
                    it = Item("image", png=b.getvalue(), size=(w, h), cut="none")
                    sx, sy = float(el.width or w) / w, float(el.height or h) / h
                    base = S.Matrix(f"translate({float(el.x or 0)},{float(el.y or 0)}) scale({sx},{sy})") * m
                    it.m = (base.a * k, base.b * k, base.c * k, base.d * k, base.e * k, base.f * k)
                    res.append(it)
                except Exception:
                    pass
                continue
            if isinstance(el, S.Shape):
                try:
                    subs = _path_subs(S.Path(el), k)
                except (ValueError, ZeroDivisionError, AttributeError):
                    continue
                if not subs:
                    continue
                f, st = _hex(el.fill), _hex(el.stroke)
                sw = float(el.stroke_width or 0) * k if st else 0.2
                res.append(Item("path", subs, stroke=st or f or "#d62828", sw=max(.05, min(sw, 20)),
                                fill={"t": "solid", "c": f} if f else None, name=(el.id or "Form")[:40]))
        return res
    out = walk(svg)
    if not out:
        raise ImportFehler("Die Datei enthält keine lesbaren Formen.")
    return out


NOWIN = {"creationflags": 0x08000000} if sys.platform == "win32" else {}      # kein aufblitzendes Konsolenfenster


def _run(cmd, timeout=120, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout, cwd=cwd, **NOWIN)
    if r.returncode:
        raise ImportFehler(f"{cmd[0]} konnte die Datei nicht umwandeln:\n{r.stderr[-400:]}")


def load_via_svg(path, e, page=1):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        svg = os.path.join(t, "a.svg")
        src = path
        if e == ".cdr":
            if not shutil.which("inkscape"):
                raise ImportFehler("Für CorelDRAW-Dateien wird Inkscape benötigt. Bitte das Paket „inkscape“ installieren.")
            _run(["inkscape", path, "--export-type=svg", "--export-filename=" + svg])
        else:
            head = open(path, "rb").read(1024)
            if b"%PDF" not in head:
                if not shutil.which("gs"):
                    raise ImportFehler("Für EPS- und PostScript-Dateien wird das Paket „ghostscript“ benötigt.")
                src, n = os.path.join(t, "a.pdf"), os.path.basename(t)      # kurze Namen ohne Umlaute, siehe trace.potrace
                shutil.copyfile(path, os.path.join(t, "a.eps"))
                _run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-dEPSCrop", "-sDEVICE=pdfwrite", f"-sOutputFile={n}/a.pdf", f"{n}/a.eps"], cwd=os.path.dirname(t))
            if _fitz():
                with _fitz().open(src) as d:
                    if not 1 <= page <= len(d):
                        raise ImportFehler("Diese Seite gibt es nicht.")
                    open(svg, "w", encoding="utf-8").write(d[page - 1].get_svg_image(text_as_path=True))
                return load_svg(svg)
            if not shutil.which("pdftocairo"):
                raise ImportFehler("Für PDF- und AI-Dateien wird das Paket „poppler-utils“ benötigt.")
            _run(["pdftocairo", "-svg", "-f", str(page), "-l", str(page), src, svg])
        return load_svg(svg)


# ---------- Bild ----------
def load_image(path_or_img, dpi=None):
    from PIL import Image, ImageOps
    im = Image.open(path_or_img) if isinstance(path_or_img, (str, io.BytesIO)) else path_or_img
    d = dpi or (im.info.get("dpi", (0, 0))[0])
    im = ImageOps.exif_transpose(im).convert("RGBA")
    if max(im.size) > 6000:
        im.thumbnail((6000, 6000))
    d = float(d) if d and float(d) > 30 else 300.0
    k = 25.4 / d
    if max(im.size) * k > 280:
        k = 280 / max(im.size)
    b = io.BytesIO()
    im.save(b, "PNG")
    return Item("image", png=b.getvalue(), size=im.size, m=(k, 0, 0, k, 0, 0), cut="none")


# ---------- DXF ----------
_ACI = {1: "#ff0000", 2: "#d4b000", 3: "#00a000", 4: "#00a0a0", 5: "#0000ff", 6: "#c000c0", 7: "#000000"}


def _bulge(a, b, bu):
    """Bogen zwischen a und b als Bézier-Kontrollpunkte."""
    ang = 4 * math.atan(bu)
    k = max(1, int(math.ceil(abs(ang) / (math.pi / 2))))
    c = np.hypot(*(b - a))
    if c < 1e-12:
        return []
    r = c / 2 / math.sin(ang / 2)
    mid, u = (a + b) / 2, (b - a) / c
    cen = mid + np.array([-u[1], u[0]]) * r * math.cos(ang / 2)
    a0 = math.atan2(*(a - cen)[::-1])
    return _arc_segs(cen, abs(r), abs(r), a0, ang, k)


def _arc_segs(cen, rx, ry, a0, sweep, k, rot=0.0):
    out, d = [], sweep / k
    h = 4 / 3 * math.tan(d / 4)
    cr, sr = math.cos(rot), math.sin(rot)

    def P(x, y):
        x, y = x * rx, y * ry
        return np.array([cen[0] + x * cr - y * sr, cen[1] + x * sr + y * cr])
    for i in range(k):
        s, e = a0 + i * d, a0 + (i + 1) * d
        out.append((P(math.cos(s), math.sin(s)), P(math.cos(s) - h * math.sin(s), math.sin(s) + h * math.cos(s)),
                    P(math.cos(e) + h * math.sin(e), math.sin(e) - h * math.cos(e)), P(math.cos(e), math.sin(e))))
    return out


def _segs_sub(segs, closed=False):
    n = [[*segs[0][0], *segs[0][0], *segs[0][1]]]
    for i, s in enumerate(segs):
        nxt = segs[i + 1][1] if i + 1 < len(segs) else s[3]
        n.append([*s[3], *s[2], *nxt])
    if closed and np.allclose(n[0][:2], n[-1][:2], atol=1e-6):
        n[0][2:4] = n[-1][2:4]
        n.pop()
    return Sub(n, closed)


def _spline(deg, knots, ctrl, w=None):
    k = np.array(knots, float)
    P = np.array(ctrl, float)
    W = np.array(w, float) if w and len(w) == len(P) else np.ones(len(P))
    H = np.column_stack([P * W[:, None], W])
    n = len(P)
    if len(k) != n + deg + 1:
        return P
    ts = np.linspace(k[deg], k[n], max(40, n * 12))
    out = []
    for t in ts:
        j = min(max(int(np.searchsorted(k, t, "right")) - 1, deg), n - 1)
        d = [H[i + j - deg].copy() for i in range(deg + 1)]
        for r in range(1, deg + 1):
            for i in range(deg, r - 1, -1):
                q = k[i + 1 + j - r] - k[i + j - deg]
                a = (t - k[i + j - deg]) / q if q else 0
                d[i] = (1 - a) * d[i - 1] + a * d[i]
        out.append(d[deg][:2] / d[deg][2])
    return np.array(out)


def load_dxf(path):
    raw = open(path, "rb").read()
    if raw.startswith(b"AutoCAD Binary DXF"):
        raise ImportFehler("Binäres DXF wird nicht unterstützt. Bitte als ASCII-DXF speichern.")
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("cp1252", "replace")
    L = txt.splitlines()
    tags = []
    for i in range(0, len(L) - 1, 2):
        try:
            tags.append((int(L[i].strip()), L[i + 1].strip()))
        except ValueError:
            raise ImportFehler("Beschädigte DXF-Datei (Zeile %d)." % (i + 1))
    unit = 1.0
    for i, t in enumerate(tags):
        if t == (9, "$INSUNITS") and i + 1 < len(tags):
            unit = {1: 25.4, 2: 304.8, 4: 1, 5: 10, 6: 1000, 0: 1, 13: .001, 14: 100}.get(int(tags[i + 1][1]), 1)
            break
    blocks, ents, sec, cur, blk = {}, [], None, None, None
    i = 0
    while i < len(tags):
        c, v = tags[i]
        if c == 0:
            cur = None
            if v == "SECTION" and i + 1 < len(tags):
                sec = tags[i + 1][1]
                i += 2
                continue
            if v == "ENDSEC":
                sec = None
            elif v == "BLOCK":
                blk = dict(n="", x=0.0, y=0.0, e=[])
                j = i + 1
                while tags[j][0] != 0:
                    if tags[j][0] == 2:
                        blk["n"] = tags[j][1]
                    elif tags[j][0] == 10:
                        blk["x"] = float(tags[j][1])
                    elif tags[j][0] == 20:
                        blk["y"] = float(tags[j][1])
                    j += 1
                blocks[blk["n"]] = blk
                i = j
                continue
            elif v == "ENDBLK":
                blk = None
            elif sec == "ENTITIES" or (sec == "BLOCKS" and blk is not None):
                cur = (v, [])
                (blk["e"] if sec == "BLOCKS" else ents).append(cur)
        elif cur is not None:
            cur[1].append((c, v))
        i += 1

    def g(t, code, d=0.0):
        for c, v in t:
            if c == code:
                return float(v)
        return d

    def allv(t, code):
        return [float(v) for c, v in t if c == code]

    out = []

    def run(es, m, depth=0):
        k = 0
        while k < len(es):
            typ, t = es[k]
            k += 1
            sub, closed = [], False
            if typ == "LINE":
                sub = [Sub.poly([(g(t, 10), g(t, 20)), (g(t, 11), g(t, 21))])]
            elif typ == "CIRCLE":
                sub = [_segs_sub(_arc_segs((g(t, 10), g(t, 20)), g(t, 40), g(t, 40), 0, 2 * math.pi, 4), True)]
            elif typ == "ARC":
                a, b = math.radians(g(t, 50)), math.radians(g(t, 51))
                sw = (b - a) % (2 * math.pi) or 2 * math.pi
                sub = [_segs_sub(_arc_segs((g(t, 10), g(t, 20)), g(t, 40), g(t, 40), a, sw, max(1, math.ceil(sw / 1.6))))]
            elif typ == "ELLIPSE":
                mx, my, q = g(t, 11), g(t, 21), g(t, 40, 1)
                a, b = g(t, 41, 0), g(t, 42, 2 * math.pi)
                sw = (b - a) % (2 * math.pi)
                full = sw < 1e-6
                sw = 2 * math.pi if full else sw
                r = math.hypot(mx, my)
                sub = [_segs_sub(_arc_segs((g(t, 10), g(t, 20)), r, r * q, a, sw, max(1, math.ceil(sw / 1.6)), math.atan2(my, mx)), full)]
            elif typ in ("LWPOLYLINE", "POLYLINE"):
                pts = []
                closed = bool(int(g(t, 70)) & 1)
                if typ == "LWPOLYLINE":
                    for c, v in t:
                        if c == 10:
                            pts.append([float(v), 0, 0])
                        elif c == 20 and pts:
                            pts[-1][1] = float(v)
                        elif c == 42 and pts:
                            pts[-1][2] = float(v)
                else:
                    while k < len(es) and es[k][0] == "VERTEX":
                        q = es[k][1]
                        pts.append([g(q, 10), g(q, 20), g(q, 42)])
                        k += 1
                if len(pts) < 2:
                    continue
                segs = []
                P = [np.array(p[:2]) for p in pts]
                for a in range(len(P) if closed else len(P) - 1):
                    b = (a + 1) % len(P)
                    segs += _bulge(P[a], P[b], pts[a][2]) if abs(pts[a][2]) > 1e-9 else [(P[a], P[a], P[b], P[b])]
                if segs:
                    sub = [_segs_sub(segs, closed)]
            elif typ == "SPLINE":
                cx, cy = allv(t, 10), allv(t, 20)
                if cx:
                    P = _spline(int(g(t, 71, 3)), allv(t, 40), list(zip(cx, cy)), allv(t, 41))
                else:
                    P = np.array(list(zip(allv(t, 11), allv(t, 21))))
                if len(P) > 1:
                    closed = bool(int(g(t, 70)) & 1) or np.allclose(P[0], P[-1], atol=1e-6)
                    sub = [G.fit_curve(P, .02 / unit, closed)]
            elif typ == "INSERT" and depth < 8:
                name = next((v for c, v in t if c == 2), "")
                b = blocks.get(name)
                if b:
                    for r in range(max(1, int(g(t, 71, 1)))):
                        for c in range(max(1, int(g(t, 70, 1)))):
                            M = G.mul(G.translate(g(t, 10), g(t, 20)), G.mul(G.rotate(g(t, 50)), G.mul(
                                G.translate(c * g(t, 44), r * g(t, 45)), G.mul(G.scale(g(t, 41, 1), g(t, 42, 1)), G.translate(-b["x"], -b["y"])))))
                            run(b["e"], G.mul(m, M), depth + 1)
                continue
            elif typ == "TEXT":
                h = g(t, 40, 5)
                s = next((v for c, v in t if c == 1), "")
                if s:
                    it = Item("text", data=dict(text=s, size=h * unit / .73 * 72 / 25.4), name=s[:30])
                    x, y = G.apply(m, g(t, 10), g(t, 20))
                    it.m = G.mul(G.translate(x, y), G.rotate(-g(t, 50)))
                    out.append(it)
                continue
            if sub:
                col = _ACI.get(int(g(t, 62, 7)), "#444444")
                out.append(Item("path", G.subs_transform(sub, m), stroke=col, name=typ.capitalize()))
    run(ents, (unit, 0, 0, -unit, 0, 0))
    if not out:
        raise ImportFehler("Die DXF-Datei enthält keine lesbaren Formen.")
    # aneinanderstoßende Linien derselben Farbe verbinden
    res = []
    for col in dict.fromkeys(i.stroke for i in out if i.kind == "path"):
        its = [i for i in out if i.kind == "path" and i.stroke == col]
        res += [Item("path", [s], stroke=col, name="Form") for s in join_subs([s for i in its for s in i.subs()])]
    return res + [i for i in out if i.kind == "text"]


def join_subs(subs, tol=0.02):
    """Offene Teilpfade mit gemeinsamen Endpunkten verketten."""
    out = [s for s in subs if s.closed]
    todo = [s for s in subs if not s.closed]
    while todo:
        cur = todo.pop(0)
        hit = True
        while hit:
            hit = False
            for i, s in enumerate(todo):
                for a, b in ((cur, s), (cur, s.reversed()), (s, cur), (s.reversed(), cur)):
                    if np.hypot(*(a.n[-1, :2] - b.n[0, :2])) < tol:
                        n = np.vstack([a.n[:-1], [[*a.n[-1, :4], *b.n[0, 4:6]]], b.n[1:]])
                        cur, hit = Sub(n), True
                        todo.pop(i)
                        break
                if hit:
                    break
        if len(cur.n) > 2 and np.hypot(*(cur.n[0, :2] - cur.n[-1, :2])) < tol:
            n = cur.n.copy()
            n[0, 2:4] = n[-1, 2:4]
            cur = Sub(n[:-1], True)
        out.append(cur)
    return out


# ---------- Stickdateien, HPGL ----------
def load_embroidery(path):
    import pyembroidery as E
    p = E.read(path)
    if p is None:
        raise ImportFehler("Stickdatei konnte nicht gelesen werden.")
    out = []
    by = {}
    for block, th in p.get_as_colorblocks():
        cur, subs = [], []
        for x, y, c in block:
            if c & 0xFF == E.STITCH:
                cur.append((x / 10, y / 10))
            else:
                if len(cur) > 1:
                    subs.append(Sub.poly(cur))
                cur = []
        if len(cur) > 1:
            subs.append(Sub.poly(cur))
        if subs:
            by.setdefault(th.hex_color() if th else "#333333", []).extend(subs)
    for i, (c, subs) in enumerate(by.items()):
        out.append(Item("path", subs, stroke=c[:7], name=f"Garn {i + 1}"))
    if not out:
        raise ImportFehler("Die Stickdatei enthält keine Stiche.")
    return out


def load_hpgl(path):
    t = open(path, "r", errors="replace").read().upper()
    k, pos, down, rel, pen, cur, out = 1 / 40, np.zeros(2), False, False, 1, [], {}
    for cmd, arg in re.findall(r"([A-Z]{2})([^A-Z;]*)", t):
        if cmd == "SP":
            pen = int(arg.strip() or 0)
        if cmd in ("PA", "PR"):
            rel = cmd == "PR"
        if cmd in ("PU", "SP") and len(cur) > 1:
            out.setdefault(pen, []).append(cur)
        if cmd == "PU":
            down, cur = False, []
        elif cmd == "PD":
            if not down:
                cur = [pos.copy()]
            down = True
        if cmd in ("PU", "PD", "PA", "PR"):
            v = [float(q) for q in re.findall(r"-?\d+\.?\d*", arg)]
            for x, y in zip(v[::2], v[1::2]):
                pos = pos + (x * k, -y * k) if rel else np.array([x * k, -y * k])
                if down:
                    cur.append(pos.copy())
    if len(cur) > 1:
        out.setdefault(pen, []).append(cur)
    cols = ["#d62828", "#1d4ed8", "#15803d", "#a16207", "#7e22ce", "#0e7490"]
    res = [Item("path", [Sub.poly(c, np.allclose(c[0], c[-1], atol=.03) and len(c) > 3) for c in v], stroke=cols[p % 6], name=f"Stift {p}") for p, v in out.items()]
    if not res:
        raise ImportFehler("Keine Linien gefunden.")
    return res


# ---------- Export ----------
def path_d(subs):
    f = lambda v: f"{v:.4f}".rstrip("0").rstrip(".")
    o = []
    for s in subs:
        o.append(f"M{f(s.n[0, 0])} {f(s.n[0, 1])}")
        for a, b, c, d in s.segments():
            if (a == b).all() and (c == d).all():
                o.append(f"L{f(d[0])} {f(d[1])}")
            else:
                o.append("C" + " ".join(f(v) for v in (*b, *c, *d)))
        if s.closed:
            o.append("Z")
    return "".join(o)


def save_svg(doc, path, items=None):
    import base64
    from xml.sax.saxutils import quoteattr
    W, H = doc.size()
    defs, body = [], []

    def one(it):
        if it.kind == "group":
            body.append(f"<g id={quoteattr(it.name)}>")
            for c in it.children:
                one(c)
            body.append("</g>")
            return
        if it.kind == "image":
            w, h = it.size
            body.append(f'<image width="{w}" height="{h}" preserveAspectRatio="none" transform="matrix({",".join(f"{v:.6f}" for v in it.m)})" '
                        f'xlink:href="data:image/png;base64,{base64.b64encode(it.png).decode()}"/>')
            return
        fill = "none"
        f = it.fill
        if f and f["t"] == "solid":
            fill = f["c"]
        elif f and f["t"] in ("lin", "rad"):
            n = f"v{len(defs)}"
            a = math.radians(f.get("a", 0))
            tag = "linearGradient" if f["t"] == "lin" else "radialGradient"
            at = (f' x1="{.5 - math.cos(a) / 2:.3f}" y1="{.5 - math.sin(a) / 2:.3f}" x2="{.5 + math.cos(a) / 2:.3f}" y2="{.5 + math.sin(a) / 2:.3f}"' if f["t"] == "lin" else "")
            defs.append(f'<{tag} id="{n}"{at}><stop offset="0" stop-color="{f["c"]}"/><stop offset="1" stop-color="{f["c2"]}"/></{tag}>')
            fill = f"url(#{n})"
        elif f and f["t"] == "pat":
            fill = f.get("c", "#cccccc")
        dash = f' stroke-dasharray="{it.dash}"' if it.dash else ""
        body.append(f'<path id={quoteattr(it.name)} d="{path_d(it.subs())}" fill="{fill}" fill-rule="evenodd" stroke="{it.stroke}" '
                    f'stroke-width="{it.sw:g}" opacity="{it.alpha:g}"{dash}/>')
    for it in items or doc.items:
        if doc.visible(it):
            one(it)
    open(path, "w", encoding="utf-8").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">\n<defs>{"".join(defs)}</defs>\n' + "\n".join(body) + "\n</svg>\n")


def save_dxf(doc, path, items=None):
    W, H = doc.size()
    o = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    for it in items or doc.items:
        for l in it.leaves():
            if l.kind == "image":
                continue
            for s in l.subs():
                f = s.flat()
                if s.closed:
                    f = f[:-1]
                o += ["0", "POLYLINE", "8", str(it.layer), "66", "1", "70", "1" if s.closed else "0"]
                for x, y in f:
                    o += ["0", "VERTEX", "8", str(it.layer), "10", f"{x:.4f}", "20", f"{H - y:.4f}"]
                o += ["0", "SEQEND"]
    o += ["0", "ENDSEC", "0", "EOF"]
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")


