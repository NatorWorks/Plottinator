"""Bilder nachzeichnen (mit potrace), Farbzerlegung, Magnetspur, Foto entzerren."""
import io
import math
import shutil
import subprocess
import tempfile
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import geom as G


def open_png(b):
    return Image.open(io.BytesIO(b)).convert("RGBA")


def to_png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _gray(im):
    bg = Image.new("RGBA", im.size, "white")
    bg.alpha_composite(im)
    return bg


def mask_threshold(im, threshold=128, highpass=0, lowpass=0, invert=False, alpha=False):
    """Schwarz-Weiß-Maske; highpass > 0 gleicht ungleichmäßige Beleuchtung aus."""
    if alpha:
        a = np.asarray(im)[..., 3] > 127
        return ~a if invert else a
    g = _gray(im).convert("L")
    if lowpass:
        g = g.filter(ImageFilter.GaussianBlur(lowpass))
    v = np.asarray(g, float)
    if highpass:
        v = np.clip(v - np.asarray(g.filter(ImageFilter.GaussianBlur(highpass)), float) + 160, 0, 255)
    m = v < threshold
    return ~m if invert else m


def potrace(mask, turd=4, smooth=1.0, opt=0.2):
    """Maske -> Teilpfade in Bildpunkten."""
    if not shutil.which("potrace"):
        raise RuntimeError("Zum Nachzeichnen wird das Paket „potrace“ benötigt.")
    from . import files
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        a, b = os.path.join(t, "a.pbm"), os.path.join(t, "a.svg")
        h, w = mask.shape
        with open(a, "wb") as f:
            f.write(b"P4\n%d %d\n" % (w, h) + np.packbits(mask.astype(np.uint8), axis=1).tobytes())
        n = os.path.basename(t)             # kurze Namen: Umlaute im Benutzernamen stören sonst unter Windows
        subprocess.run(["potrace", "-s", "--flat", "-t", str(int(turd)), "-a", str(smooth), "-O", str(opt), "-r", "72", "-o", n + "/a.svg", n + "/a.pbm"], check=True, capture_output=True, cwd=os.path.dirname(t), **files.NOWIN)
        # potrace gibt Punkte (1/72 Zoll) aus; svgelements rechnet in mm um
        try:
            its = files.load_svg(b)
        except files.ImportFehler:
            return []
    k = 72 / 25.4
    return [s.transform((k, 0, 0, k, 0, 0)) for it in its for s in it.subs()]


def outer_only(subs):
    return G.from_region(G.outer(G.region(subs)), tol=.4)


def quantize(im, n):
    """Bild auf n Farben reduzieren: (Farbliste, Indexbild, sichtbare Pixel)."""
    rgb = _gray(im).convert("RGB")
    q = rgb.quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE)
    pal = q.getpalette()[:n * 3]
    vis = np.asarray(im)[..., 3] > 127
    idx = np.asarray(q)
    cols = ["#%02x%02x%02x" % tuple(pal[i * 3:i * 3 + 3]) for i in range(len(pal) // 3)]
    return cols, idx, vis


def color_layers(im, n=6, turd=10, smooth=1.0, skip_background=True, stacked=False):
    """Je Farbe eine Fläche: Liste (Farbe, Teilpfade). stacked: Flächen liegen lückenlos übereinander."""
    im = im.copy()
    cols, idx, vis = quantize(im, n)
    border = np.concatenate([idx[0], idx[-1], idx[:, 0], idx[:, -1]])
    bg = int(np.bincount(border).argmax()) if skip_background else -1
    order = sorted((i for i in range(len(cols)) if i != bg), key=lambda i: -int(((idx == i) & vis).sum()))
    out = []
    for k, i in enumerate(order):
        m = np.isin(idx, order[k:]) if stacked else idx == i
        m = m & vis
        if m.sum() > turd:
            s = potrace(m, turd, smooth)
            if s:
                out.append((cols[i], s))
    return out


def color_mask(im, rgb, tol=40):
    a = np.asarray(im).astype(int)
    return (np.sqrt(((a[..., :3] - np.array(rgb)) ** 2).sum(-1)) <= tol) & (a[..., 3] > 127)


def magnet(im, pts, radius=8):
    """Gezeichnete Punkte (Bildkoordinaten) auf die stärkste Kante in der Nähe ziehen."""
    g = _gray(im).convert("L").filter(ImageFilter.GaussianBlur(1.5))
    v = np.asarray(g, float)
    gy, gx = np.gradient(v)
    e = np.hypot(gx, gy)
    h, w = e.shape
    p = G.resample(np.asarray(pts, float), 3)
    d = np.gradient(p, axis=0)
    nrm = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    ts = np.arange(-radius, radius + 1)
    # dynamische Programmierung: starke Kanten bei möglichst ruhigem Verlauf
    cost = np.zeros((len(p), len(ts)))
    for i, t in enumerate(ts):
        q = np.rint(p + nrm * t).astype(int)
        cost[:, i] = -e[np.clip(q[:, 1], 0, h - 1), np.clip(q[:, 0], 0, w - 1)] + abs(t) * .3
    acc, back = cost.copy(), np.zeros(cost.shape, int)
    for k in range(1, len(p)):
        c = np.stack([np.roll(acc[k - 1], s) + abs(s) * 3 for s in (-2, -1, 0, 1, 2)])
        c[0, -2:] = c[1, -1:] = 1e9
        c[3, 0] = c[4, :2] = 1e9
        b = c.argmin(0)
        back[k] = np.arange(len(ts)) - np.array([-2, -1, 0, 1, 2])[b]
        acc[k] += c.min(0)
    j = int(acc[-1].argmin())
    out = []
    for k in range(len(p) - 1, -1, -1):
        out.append(p[k] + nrm[k] * ts[j])
        j = int(np.clip(back[k][j], 0, len(ts) - 1))
    return np.array(out[::-1])


def rectify(im, corners, w_mm, h_mm, dpi=150):
    """Foto einer Schneidematte über vier Eckpunkte entzerren (Pixscan-Ersatz)."""
    from .effects import homography
    W, H = int(w_mm / 25.4 * dpi), int(h_mm / 25.4 * dpi)
    M = homography([(0, 0), (W, 0), (W, H), (0, H)], corners)
    c = (M / M[2, 2]).ravel()[:8]
    return im.convert("RGBA").transform((W, H), Image.Transform.PERSPECTIVE, tuple(c), Image.Resampling.BICUBIC)


def crop(im, subs):
    """Bild mit Pfad (Bildkoordinaten) freistellen."""
    m = Image.new("L", (im.width, im.height), 0)
    d = ImageDraw.Draw(m)
    for p in sorted(G.polys_of(G.region(subs)), key=lambda p: -p.area):
        d.polygon(list(p.exterior.coords), fill=255)
        for r in p.interiors:
            d.polygon(list(r.coords), fill=0)
    im = im.copy()
    im.putalpha(Image.fromarray(np.minimum(np.asarray(m), np.asarray(im)[..., 3])))
    return im


def adjust(im, brightness=1.0, contrast=1.0, saturation=1.0, effect=""):
    from PIL import ImageEnhance, ImageOps
    a = im.getchannel("A")
    r = im.convert("RGB")
    for E, v in ((ImageEnhance.Brightness, brightness), (ImageEnhance.Contrast, contrast), (ImageEnhance.Color, saturation)):
        if v != 1:
            r = E(r).enhance(v)
    if effect == "Graustufen":
        r = ImageOps.grayscale(r).convert("RGB")
    elif effect == "Sepia":
        r = ImageOps.colorize(ImageOps.grayscale(r), "#2b1a0c", "#fff1d8")
    elif effect == "Negativ":
        r = ImageOps.invert(r)
    elif effect == "Poster":
        r = ImageOps.posterize(r, 3)
    elif effect == "Schärfen":
        r = r.filter(ImageFilter.UnsharpMask(3, 120, 2))
    elif effect == "Weichzeichnen":
        r = r.filter(ImageFilter.GaussianBlur(3))
    r = r.convert("RGBA")
    r.putalpha(a)
    return r
