"""Geometrie: Bézier-Pfade, Flächenoperationen, Glätten, Vereinfachen.

Ein Teilpfad (Sub) ist ein n×6-Feld [x, y, hinein-x, hinein-y, heraus-x, heraus-y] in mm.
Felder werden nie an Ort und Stelle verändert, dadurch sind Kopien billig.
"""
import math
import numpy as np
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.ops import linemerge, polygonize, unary_union

ID = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)  # a b c d e f: x' = a x + c y + e


def mul(m, n):
    """Erst n, dann m anwenden."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + c * B, b * A + d * B, a * C + c * D, b * C + d * D,
            a * E + c * F + e, b * E + d * F + f)


def inv(m):
    a, b, c, d, e, f = m
    q = a * d - b * c
    if abs(q) < 1e-12:
        return ID
    return (d / q, -b / q, -c / q, a / q, (c * f - d * e) / q, (b * e - a * f) / q)


def translate(x, y):
    return (1, 0, 0, 1, x, y)


def about(m, cx, cy):
    return mul(translate(cx, cy), mul(m, translate(-cx, -cy)))


def rotate(deg, cx=0, cy=0):
    r = math.radians(deg)
    return about((math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0), cx, cy)


def scale(sx, sy, cx=0, cy=0):
    return about((sx, 0, 0, sy, 0, 0), cx, cy)


def shear(ax, ay, cx=0, cy=0):
    return about((1, math.tan(math.radians(ay)), math.tan(math.radians(ax)), 1, 0, 0), cx, cy)


def apply(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


class Sub:
    __slots__ = ("n", "closed", "_flat")

    def __init__(self, n, closed=False):
        self.n = np.asarray(n, float).reshape(-1, 6)
        self.closed = bool(closed)
        self._flat = None

    @classmethod
    def poly(cls, pts, closed=False):
        p = np.asarray(pts, float)[:, :2]
        if closed and len(p) > 2 and np.allclose(p[0], p[-1], atol=1e-6):
            p = p[:-1]
        return cls(np.hstack([p, p, p]), closed)

    def transform(self, m):
        M = np.array([[m[0], m[1]], [m[2], m[3]]])
        return Sub((self.n.reshape(-1, 2) @ M + (m[4], m[5])).reshape(-1, 6), self.closed)

    def segments(self):
        n = self.n
        last = len(n) if self.closed else len(n) - 1
        for i in range(last):
            b = n[(i + 1) % len(n)]
            yield n[i][0:2], n[i][4:6], b[2:4], b[0:2]

    def flat(self, tol=0.03):
        """Polylinie; bei geschlossenen Pfaden ist der letzte Punkt gleich dem ersten."""
        if self._flat is not None and tol >= 0.03:
            return self._flat
        if len(self.n) == 0:
            return np.zeros((0, 2))
        out = [self.n[0:1, :2]]
        for p0, p1, p2, p3 in self.segments():
            dev = max(np.abs(p0 - 2 * p1 + p2).max(), np.abs(p1 - 2 * p2 + p3).max())
            straight = np.allclose(p0, p1, atol=1e-9) and np.allclose(p2, p3, atol=1e-9)
            if straight or dev < 1e-9:
                out.append(p3[None])
                continue
            k = min(200, max(2, int(math.ceil(math.sqrt(dev * 0.75 / tol)))))
            t = np.linspace(0, 1, k + 1)[1:, None]
            s = 1 - t
            out.append(s**3 * p0 + 3 * s * s * t * p1 + 3 * s * t * t * p2 + t**3 * p3)
        r = np.vstack(out)
        if tol >= 0.03:
            self._flat = r
        return r

    def length(self):
        f = self.flat()
        return float(np.hypot(*np.diff(f, axis=0).T).sum()) if len(f) > 1 else 0.0

    def reversed(self):
        return Sub(self.n[::-1][:, [0, 1, 4, 5, 2, 3]], self.closed)

    def split_segment(self, i, t):
        """Fügt in Segment i bei t einen Punkt ein, ohne die Form zu ändern."""
        n = self.n.copy()
        j = (i + 1) % len(n)
        p0, p1, p2, p3 = n[i, :2], n[i, 4:6], n[j, 2:4], n[j, :2]
        a, b, c = p0 + (p1 - p0) * t, p1 + (p2 - p1) * t, p2 + (p3 - p2) * t
        d, e = a + (b - a) * t, b + (c - b) * t
        q = d + (e - d) * t
        n[i, 4:6], n[j, 2:4] = a, c
        return Sub(np.insert(n, i + 1, np.concatenate([q, d, e]), axis=0), self.closed)

    def to_list(self):
        return {"c": self.closed, "n": np.round(self.n, 5).tolist()}


def bbox(subs):
    fs = [s.flat() for s in subs if len(s.n)]
    if not fs:
        return None
    a = np.vstack(fs)
    return (*a.min(0), *a.max(0))


def subs_transform(subs, m):
    return [s.transform(m) for s in subs]


# ---------- Flächen ----------
def polys_of(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for h in getattr(g, "geoms", []) for p in polys_of(h)]


def lines_of(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type in ("LineString", "LinearRing"):
        return [g]
    if g.geom_type == "Polygon":
        return [g.exterior, *g.interiors]
    return [p for h in getattr(g, "geoms", []) for p in lines_of(h)]


def region(subs):
    """Geschlossene Teilpfade nach Gerade-Ungerade-Regel zu einer Fläche."""
    rings = []
    for s in subs:
        if not s.closed or len(s.n) < 2:
            continue
        f = s.flat()
        if len(f) < 4:
            continue
        p = Polygon(f)
        if not p.is_valid:
            p = unary_union(list(polygonize(unary_union(LineString(f)))))
        if p.area > 1e-6:
            rings.append(p)
    rings.sort(key=lambda p: -p.area)
    out = Polygon()
    for p in rings:
        out = out.symmetric_difference(p) if not out.is_empty else p
    return out if out.is_valid else out.buffer(0)


def outer(g):
    """Wie region(), aber ohne Löcher."""
    return unary_union([Polygon(p.exterior) for p in polys_of(g)])


def from_region(g, fit=True, tol=0.05):
    out = []
    for p in polys_of(g):
        if p.area < 1e-4:
            continue
        for ring in [p.exterior, *p.interiors]:
            c = np.array(ring.coords)
            out.append(fit_curve(c, tol, True) if fit else Sub.poly(c, True))
    return out


def from_lines(g, fit=False, tol=0.05):
    out = []
    for line in lines_of(g):
        c = np.array(line.coords)
        if len(c) < 2:
            continue
        closed = len(c) > 3 and np.allclose(c[0], c[-1])
        out.append(fit_curve(c, tol, closed) if fit else Sub.poly(c, closed))
    return out


def lines_geom(subs):
    ls = [LineString(s.flat()) for s in subs if len(s.flat()) > 1]
    return MultiLineString(ls) if ls else MultiLineString()


def merge_lines(g):
    ls = lines_of(g)
    if len(ls) < 2:
        return g
    return linemerge(ls)


def boolean(op, a, b):
    A, B = region(a), region(b)
    r = {"weld": A.union, "subtract": A.difference, "intersect": A.intersection,
         "xor": A.symmetric_difference}[op](B)
    return from_region(r)


def offset(subs, d, corner="rund", keep_holes=True):
    js = 1 if corner == "rund" else 2
    g = region(subs)
    parts = [g.buffer(d, join_style=js, mitre_limit=4)] if not g.is_empty else []
    opened = [s for s in subs if not s.closed]
    if opened and d > 0:
        parts.append(lines_geom(opened).buffer(d, join_style=js, cap_style=1 if js == 1 else 2))
    r = unary_union(parts) if parts else Polygon()
    if not keep_holes:
        r = outer(r)
    return from_region(r)


# ---------- Kurvenanpassung (Verfahren nach P. J. Schneider) ----------
def _unit(v):
    n = math.hypot(v[0], v[1])
    return v / n if n > 1e-12 else np.zeros(2)


def _fit(p, t1, t2, err, out, depth=0):
    if len(p) == 2:
        d = np.hypot(*(p[1] - p[0])) / 3
        out.append((p[0], p[0] + t1 * d, p[1] + t2 * d, p[1]))
        return
    u = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    if u[-1] < 1e-12:
        return
    u /= u[-1]
    split = len(p) // 2
    for _ in range(4):
        s = 1 - u
        b0, b1, b2, b3 = s**3, 3 * u * s * s, 3 * u * u * s, u**3
        A1, A2 = b1[:, None] * t1, b2[:, None] * t2
        c00, c01, c11 = (A1 * A1).sum(), (A1 * A2).sum(), (A2 * A2).sum()
        rest = p - (b0 + b1)[:, None] * p[0] - (b2 + b3)[:, None] * p[-1]
        x0, x1 = (A1 * rest).sum(), (A2 * rest).sum()
        det = c00 * c11 - c01 * c01
        seg = np.hypot(*(p[-1] - p[0]))
        if abs(det) > 1e-12:
            al, ar = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
        else:
            al = ar = 0
        if al < 1e-6 * seg or ar < 1e-6 * seg or max(al, ar) > 4 * u.size * max(seg, 1e-3):
            al = ar = seg / 3
        q1, q2 = p[0] + t1 * al, p[-1] + t2 * ar
        c = b0[:, None] * p[0] + b1[:, None] * q1 + b2[:, None] * q2 + b3[:, None] * p[-1]
        dist = ((c - p) ** 2).sum(1)
        split = int(dist.argmax())
        if dist[split] < err * err:
            out.append((p[0], q1, q2, p[-1]))
            return
        if dist[split] > (err * 6) ** 2:
            break
        d1 = 3 * (s * s)[:, None] * (q1 - p[0]) + 6 * (s * u)[:, None] * (q2 - q1) + 3 * (u * u)[:, None] * (p[-1] - q2)
        d2 = 6 * s[:, None] * (q2 - 2 * q1 + p[0]) + 6 * u[:, None] * (p[-1] - 2 * q2 + q1)
        num, den = ((c - p) * d1).sum(1), (d1 * d1).sum(1) + ((c - p) * d2).sum(1)
        u = np.clip(np.where(np.abs(den) > 1e-12, u - num / np.where(den == 0, 1, den), u), 0, 1)
        if (np.diff(u) < 0).any():
            break
    split = min(max(split, 1), len(p) - 2)
    t = _unit(p[split - 1] - p[split + 1])
    if not t.any():
        t = _unit(p[split - 1] - p[split])
    _fit(p[:split + 1], t1, t, err, out, depth + 1)
    _fit(p[split:], -t, t2, err, out, depth + 1)


def fit_curve(pts, err=0.05, closed=False, corner=35):
    """Polylinie in wenige Bézier-Bögen umwandeln; Ecken und gerade Kanten bleiben erhalten."""
    p = np.asarray(pts, float)[:, :2]
    keep = np.concatenate([[True], np.hypot(*np.diff(p, axis=0).T) > 1e-5])
    p = p[keep]
    if closed and len(p) > 2 and np.hypot(*(p[0] - p[-1])) > 1e-5:
        p = np.vstack([p, p[:1]])
    if len(p) < (4 if closed else 3):
        return Sub.poly(p, closed)
    ln = np.hypot(*np.diff(p, axis=0).T)
    ang = np.arctan2(*np.diff(p, axis=0).T[::-1])
    turn = np.abs((np.diff(ang) + np.pi) % (2 * np.pi) - np.pi)
    lim = math.radians(corner)
    med = max(np.median(ln) * 6, min(1.0, 0.05 * np.ptp(p, axis=0).max()))
    # Ecke: starker Knick, oder Knick an einer deutlich langen geraden Kante
    is_c = (turn > lim) | ((turn > 0.02) & ((ln[:-1] > med) | (ln[1:] > med)))
    corners = [i + 1 for i in np.nonzero(is_c)[0]]
    if closed:
        t0 = abs((ang[0] - ang[-1] + np.pi) % (2 * np.pi) - np.pi)
        start_corner = t0 > lim or (t0 > 0.02 and (ln[0] > med or ln[-1] > med))
        if corners and not start_corner:
            k = corners[0]
            p = np.vstack([p[k:-1], p[:k + 1]])
            corners = [c - k for c in corners[1:]]
    idx = [0, *corners, len(p) - 1]
    segs = []
    smooth = closed and not corners and not (closed and start_corner)
    for a, b in zip(idx, idx[1:]):
        q = p[a:b + 1]
        if len(q) == 2:
            segs.append((q[0], q[0], q[1], q[1]))
            continue
        t1, t2 = _unit(q[1] - q[0]), _unit(q[-2] - q[-1])
        if smooth:
            t1 = _unit(q[1] - q[-2])
            t2 = -t1
        _fit(q, t1, t2, err, segs)
    if not segs:
        return Sub.poly(p, closed)
    n = [[*s[0], *s[0], *s[1]] for s in segs]
    for i, s in enumerate(segs):
        if i + 1 < len(n):
            n[i + 1][2:4] = s[2]
    if closed:
        n[0][2:4] = segs[-1][2]
    else:
        n.append([*segs[-1][3], *segs[-1][2], *segs[-1][3]])
    return Sub(n, closed)


def simplify(subs, tol):
    out = []
    for s in subs:
        f = s.flat()
        if len(f) < 3:
            out.append(s)
            continue
        out.append(fit_curve(f, tol, s.closed))
    return out


def smooth(subs, strength=3):
    out = []
    for s in subs:
        f = resample(s.flat(), max(0.3, s.length() / 400))
        if len(f) < 5:
            out.append(s)
            continue
        for _ in range(int(strength)):
            if s.closed:
                g = f[:-1]
                g = (np.roll(g, 1, 0) + 2 * g + np.roll(g, -1, 0)) / 4
                f = np.vstack([g, g[:1]])
            else:
                g = f.copy()
                g[1:-1] = (f[:-2] + 2 * f[1:-1] + f[2:]) / 4
                f = g
        out.append(fit_curve(f, 0.05, s.closed, 60))
    return out


def round_corners(subs, r):
    g = region(subs)
    if g.is_empty:
        return subs
    g = g.buffer(-r).buffer(2 * r).buffer(-r)
    return from_region(g) + [s for s in subs if not s.closed]


def resample(f, step):
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(f, axis=0).T))])
    if d[-1] < 1e-9:
        return f[:1]
    k = max(2, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], k)
    return np.column_stack([np.interp(t, d, f[:, 0]), np.interp(t, d, f[:, 1])])


def densify(sub, step=1.0):
    """Punkte so verdichten, dass eine nichtlineare Verzerrung glatt aussieht."""
    f = sub.flat()
    out = [f[:1]]
    for a, b in zip(f, f[1:]):
        k = max(1, int(math.ceil(np.hypot(*(b - a)) / step)))
        out.append(a + (b - a) * np.linspace(0, 1, k + 1)[1:, None])
    return np.vstack(out)


def warp(subs, fn, step=1.0):
    return [fit_curve(fn(densify(s, step)), 0.04, s.closed) for s in subs]


def point_at(f, d):
    """Punkt und Richtung auf der Polylinie f bei Bogenlänge d."""
    seg = np.hypot(*np.diff(f, axis=0).T)
    c = np.concatenate([[0], np.cumsum(seg)])
    i = int(np.clip(np.searchsorted(c, d, "right") - 1, 0, len(seg) - 1))
    t = (d - c[i]) / (seg[i] or 1)
    v = f[i + 1] - f[i]
    return f[i] + v * t, math.degrees(math.atan2(v[1], v[0]))


def nearest_on(subs, x, y):
    """(Abstand, Teilpfad, Segment, t) des nächstgelegenen Punkts."""
    best = (1e9, 0, 0, 0.0)
    t = np.linspace(0, 1, 25)[:, None]
    for si, s in enumerate(subs):
        for k, (a, b, c, d) in enumerate(s.segments()):
            q = (1 - t)**3 * a + 3 * (1 - t)**2 * t * b + 3 * (1 - t) * t * t * c + t**3 * d
            # Projektion auf die Teilstrecken
            u = np.diff(q, axis=0)
            w = np.clip((((x, y) - q[:-1]) * u).sum(1) / np.maximum((u * u).sum(1), 1e-12), 0, 1)
            e = q[:-1] + u * w[:, None]
            ds = np.hypot(e[:, 0] - x, e[:, 1] - y)
            i = int(ds.argmin())
            if ds[i] < best[0]:
                best = (float(ds[i]), si, k, float(min(0.999, max(0.001, (i + w[i]) / 24))))
    return best


def inside(subs, x, y):
    g = region(subs)
    return not g.is_empty and g.contains(Point(x, y))
