"""Schneidauftrag und Ansteuerung.

Der Befehlssatz (GPGL-Dialekt der Silhouette- und Craft-Robo-Geräte) ist hier eigenständig
umgesetzt. Die Bedeutung der Befehle hat das Projekt inkscape-silhouette
(https://github.com/fablabnbg/inkscape-silhouette) erforscht und dokumentiert.
1 Geräteeinheit = 0,05 mm; das Gerät erwartet erst die Vorschub-, dann die Querachse.
"""
import math
import socket
import subprocess
import sys
import time

import numpy as np

from . import geom as G

# (Druck, Tempo, Tiefe, Durchgänge); Startwerte, vor dem Schneiden mit dem Testschnitt prüfen
MATERIALS = {
    "Vinylfolie, glänzend": (10, 5, 1, 1), "Vinylfolie, matt": (10, 5, 1, 1), "Vinylfolie, Glitzer": (20, 4, 3, 1),
    "Flexfolie (Textil)": (12, 5, 2, 1), "Flockfolie": (20, 5, 3, 1), "Flexfolie, Glitzer": (22, 4, 3, 1),
    "Kopierpapier 80 g": (7, 7, 2, 1), "Zeichenpapier 120 g": (14, 6, 3, 1), "Tonpapier 130 g": (17, 5, 3, 1),
    "Fotokarton 220 g": (27, 4, 5, 1), "Fotokarton 300 g": (33, 3, 7, 2), "Strukturkarton": (30, 4, 6, 2),
    "Transparentpapier": (10, 4, 2, 1), "Fotopapier": (22, 4, 4, 1), "Aufkleberpapier (Anschnitt)": (12, 5, 2, 1),
    "Aufkleberpapier (durchschneiden)": (28, 4, 6, 2), "Schablonenfolie": (30, 3, 6, 2), "Magnetfolie": (33, 2, 9, 3),
    "Moosgummi 2 mm": (33, 2, 10, 3), "Stoff, verstärkt": (20, 4, 5, 1), "Strass-Schablone": (33, 3, 7, 2),
    "Tattoofolie": (6, 5, 1, 1), "Kreidefolie": (20, 5, 3, 1),
    "Skizzenstift": (12, 8, 0, 1), "Prägewerkzeug": (30, 3, 0, 1), "Punktierwerkzeug": (25, 3, 0, 1)}
TOOLS = {"Ratschenmesser": .9, "Autoblade": .9, "Tiefschnittmesser": .9, "Kraft-Messer": 2.0, "Rotationsmesser": 0.0,
         "Stift": 0.0, "Prägewerkzeug": 0.0}
NO_BLADE = ("Rotationsmesser", "Stift", "Prägewerkzeug")

# USB-Kennungen: (Hersteller, Produkt): (Name, Breite mm, Reihe, Höchstdruck)
# Reihe 1: ältere Geräte, 3: Cameo 3, 4: ab Cameo 4 / Portrait 3
DEVICES = {
    (0x0b4d, 0x110a): ("Craft Robo CC200-20", 200, 1, 33), (0x0b4d, 0x111a): ("Craft Robo CC300-20", 300, 1, 33),
    (0x0b4d, 0x111c): ("SD", 200, 1, 33), (0x0b4d, 0x111d): ("SD", 200, 1, 33),
    (0x0b4d, 0x1121): ("Cameo", 304, 1, 33), (0x0b4d, 0x112b): ("Cameo 2", 304, 1, 33),
    (0x0b4d, 0x1123): ("Portrait", 206, 1, 33), (0x0b4d, 0x1132): ("Portrait 2", 203, 1, 33),
    (0x0b4d, 0x112f): ("Cameo 3", 304.8, 3, 33), (0x0b4d, 0x1137): ("Cameo 4", 304.8, 4, 33),
    (0x0b4d, 0x1138): ("Cameo 4 Plus", 372, 4, 33), (0x0b4d, 0x1139): ("Cameo 4 Pro", 600, 4, 33),
    (0x0b4d, 0x1140): ("Cameo 5", 330.2, 4, 33), (0x0b4d, 0x1141): ("Cameo 5 Plus", 372, 4, 33),
    (0x0b4d, 0x1146): ("Cameo Pro MK-II", 609, 4, 33), (0x3844, 0x0001): ("Cameo 5 Alpha", 330.2, 4, 40),
    (0x3844, 0x0002): ("Cameo 5 Alpha Plus", 372, 4, 40), (0x0b4d, 0x113a): ("Portrait 3", 203, 4, 33),
    (0x0b4d, 0x113f): ("Portrait 4", 216, 4, 33)}
MODELS = {v[0]: v for v in DEVICES.values()}
QUAD = ("Cameo 5 Alpha", "Cameo 5 Alpha Plus", "Cameo Pro MK-II")   # vier Passermarken möglich
ONE_TOOL = ("Portrait 3", "Portrait 4")
# ohne bekannte USB-Kennung; laufen als verwandte Reihe und sind nicht bestätigt
MODELS["Curio"] = ("Curio", 216, 1, 33)
MODELS["Curio 2"] = ("Curio 2", 304.8, 4, 33)
UNSURE = ("Curio", "Curio 2")
TOOL_CODES = {0: "leer", 1: "Ratschenmesser", 2: "Autoblade", 3: "Tiefschnittmesser", 4: "Kraft-Messer", 5: "Rotationsmesser", 7: "Stift", 255: "nicht erkannt"}


def _profile(n):
    _, w, gen, pmax = MODELS[n]
    slow = n in ("Portrait 3", "Portrait 4", "Curio 2")          # laut Datenblatt 100 mm/s
    return dict(width=w, gen=gen, pmax=pmax, vmax=10 if gen < 4 or slow else 30, holders=2 if gen >= 3 and n not in ONE_TOOL else 1,
                auto=gen >= 3 or n == "Portrait 2", quad=n in QUAD, reads_tools=gen == 4,
                length=18000 if n in ("Portrait 3", "Portrait 4", "Cameo Pro MK-II") else 1000 if n == "Craft Robo CC200-20" else 3000)


PROFILE = {n: _profile(n) for n in MODELS}


def check(model, steps, tools=None, page=None):
    """Hinweise, bevor geschnitten wird: Liste verständlicher Sätze."""
    p, out = PROFILE[model], []
    if model in UNSURE:
        out.append(f"{model}: Unterstützung ist nicht bestätigt. Bitte nur mit Testschnitt beginnen.")
    if page and page[0] > p["width"] + 5:
        out.append(f"Die Seite ist breiter als der Plotter ({page[0]:.0f} statt {p['width']:.0f} mm).")
    if page and page[1] > p["length"]:
        out.append(f"Die Seite ist länger, als der Plotter am Stück schneidet ({p['length'] / 1000:.0f} m).")
    for a, _ in steps:
        t, h = a["tool"], min(a["holder"], p["holders"])
        if a["holder"] > p["holders"]:
            out.append(f"{model} hat nur einen Werkzeughalter, {t} läuft in Halter 1.")
        if t == "Autoblade" and not p["auto"]:
            out.append(f"{model} stellt die Autoblade nicht selbst ein. Tiefe bitte von Hand wählen.")
        if t == "Autoblade" and h == 2:
            out.append("Die Autoblade gehört in Halter 1, sonst wird die Tiefe nicht eingestellt.")
        if t in ("Kraft-Messer", "Rotationsmesser") and p["gen"] == 4 and h == 1 and p["holders"] == 2:
            out.append(f"{t} gehört in Halter 2.")
        if t in ("Kraft-Messer", "Rotationsmesser") and p["holders"] == 1:
            out.append(f"{t} passt nicht in {model}.")
        if a["pressure"] > p["pmax"]:
            out.append(f"Druck {a['pressure']} wird auf {p['pmax']} begrenzt.")
        if a["speed"] > p["vmax"]:
            out.append(f"Tempo {a['speed']} wird auf {p['vmax']} begrenzt.")
        if tools and len(tools) >= h:
            have = tools[h - 1]
            if have == "leer":
                out.append(f"Halter {h} ist leer, gebraucht wird: {t}.")
            elif have not in (t, "nicht erkannt", "unbekannt") and t != "Prägewerkzeug":
                out.append(f"In Halter {h} steckt {have}, eingestellt ist {t}.")
    return list(dict.fromkeys(out))


MAT_CODE = {"Keine Matte": 0, "12 × 12 Zoll (Cameo)": 1, "12 × 24 Zoll (Cameo)": 2, "8 × 12 Zoll (Portrait)": 3,
            "15 × 15 Zoll (Plus)": 8, "24 × 24 Zoll (Pro)": 9, "8,5 × 12 Zoll (Portrait 4)": 11}


class CutError(Exception):
    pass


# ---------- Auftrag ----------
def default_action():
    p, s, d, n = MATERIALS["Vinylfolie, glänzend"]
    return dict(on=True, material="Vinylfolie, glänzend", tool="Ratschenmesser", holder=1, pressure=p, speed=s, depth=d, passes=n, overcut=0.0, split=False)


def item_paths(it, edge=False):
    """Zu schneidende Polylinien eines Objekts."""
    if it.cut == "none" or it.kind == "image":
        return []
    subs = it.subs()
    if edge or it.cut == "edge":
        subs = [s for s in G.from_region(G.outer(G.region(subs)), fit=False)] + [s for s in subs if not s.closed]
    if it.dash:                        # gestrichelte Linien werden auch gestrichelt geschnitten
        from .effects import dashes
        v = [float(x) for x in it.dash.replace(",", " ").split()]
        if len(v) >= 2 and v[0] > 0:
            subs = dashes(subs, v[0], v[1])
    return [s.flat() for s in subs if len(s.n) > 1 or s.closed]


def key_of(it, leaf, mode):
    if mode == "line":
        return leaf.stroke
    if mode == "fill":
        return leaf.fill["c"] if leaf.fill and leaf.fill.get("c") else "keine Füllung"
    if mode == "layer":
        return str(it.layer)
    return "alle"


def collect(doc, mode, items=None):
    """{Schlüssel: Polylinien} in Dokumentreihenfolge."""
    out = {}
    for it in items or doc.items:
        if not doc.visible(it) or it.cut == "none":
            continue
        for leaf in it.leaves():
            p = item_paths(leaf, it.cut == "edge")
            if p:
                out.setdefault(key_of(it, leaf, mode), []).extend(p)
    return out


def order_paths(paths, start=(0, 0), inner_first=True):
    """Innenliegendes zuerst, danach kurze Wege."""
    if not paths:
        return []
    bb = [(*p.min(0), *p.max(0)) for p in paths]
    lvl = [0] * len(paths)
    if inner_first and len(paths) < 3000:
        B = np.array(bb)
        for i, b in enumerate(B):
            lvl[i] = int(((B[:, 0] <= b[0]) & (B[:, 1] <= b[1]) & (B[:, 2] >= b[2]) & (B[:, 3] >= b[3]) & (np.abs(B - b).sum(1) > 1e-6)).sum())
    out, pos = [], np.array(start, float)
    for L in sorted(set(lvl), reverse=True):
        idx = [i for i in range(len(paths)) if lvl[i] == L]
        ends = np.array([[*paths[i][0], *paths[i][-1]] for i in idx])
        left = np.ones(len(idx), bool)
        for _ in idx:
            d0 = np.hypot(ends[:, 0] - pos[0], ends[:, 1] - pos[1])
            d1 = np.hypot(ends[:, 2] - pos[0], ends[:, 3] - pos[1])
            d = np.where(left, np.minimum(d0, d1), np.inf)
            k = int(d.argmin())
            left[k] = False
            p = paths[idx[k]]
            if d1[k] < d0[k]:
                p = p[::-1]
            out.append(p)
            pos = p[-1]
    return out


def overcut(p, mm):
    """Geschlossene Pfade etwas über den Startpunkt hinaus schneiden."""
    if mm <= 0 or len(p) < 3 or not np.allclose(p[0], p[-1], atol=1e-3):
        return p
    ext, left = [], mm
    for a, b in zip(p, p[1:]):
        d = np.hypot(*(b - a))
        if d >= left:
            ext.append(a + (b - a) * left / max(d, 1e-9))
            break
        ext.append(b)
        left -= d
    return np.vstack([p, ext]) if ext else p


def split_corners(p, deg=40):
    """An spitzen Ecken absetzen (Schneiden Strecke für Strecke)."""
    d = np.diff(p, axis=0)
    a = np.arctan2(d[:, 1], d[:, 0])
    t = np.abs((np.diff(a) + np.pi) % (2 * np.pi) - np.pi)
    idx = [0, *(np.nonzero(t > math.radians(deg))[0] + 1), len(p) - 1]
    return [p[i:j + 1] for i, j in zip(idx, idx[1:])]


def build(groups, actions, inner_first=True, mirror=None, copies=None):
    """Schritte: Liste (Aktion, Polylinien). actions: {Schlüssel: Aktion oder Liste}."""
    steps, pos = [], (0, 0)
    for key, paths in groups.items():
        acts = actions.get(key) or default_action()
        for act in acts if isinstance(acts, list) else [acts]:
            if not act["on"]:
                continue
            ps = [overcut(p, act["overcut"]) for p in order_paths(paths, pos, inner_first)]
            if act["split"]:
                ps = [q for p in ps for q in split_corners(p)]
            if mirror:
                ps = [p * (-1, 1) + (mirror, 0) for p in ps]
            ps = [p for p in ps for _ in range(max(1, int(act["passes"])))]
            if ps:
                steps.append((dict(act, key=key), ps))
                pos = ps[-1][-1]
    # Stift und Prägen vor dem Messer, sonst verrutscht gelöstes Material
    steps.sort(key=lambda s: s[0]["tool"] not in ("Stift", "Prägewerkzeug"))
    return steps


def stats(steps, vmax=30):
    cut = trav = sec = 0.0
    pos = np.zeros(2)
    for a, ps in steps:
        v = max(10.0, min(a["speed"], vmax) * 10.0)       # Stufe 1 entspricht rund 10 mm/s
        for p in ps:
            L = float(np.hypot(*np.diff(p, axis=0).T).sum())
            t = float(np.hypot(*(p[0] - pos)))
            cut, trav = cut + L, trav + t
            sec += L / v + t / 150 + .12 + len(p) * .002
            pos = p[-1]
    return cut, trav, sec


# ---------- Befehle ----------
def su(mm):
    return int(round(mm * 20))


def _path_cmds(paths, w, h, ox=0.0, oy=0.0):
    """Bewegungen; was außerhalb des Schneidbereichs liegt, wird übersprungen statt geklemmt."""
    cmds, lost = [], 0
    for p in paths:
        q = p + (ox, oy)
        ok = (q[:, 0] >= -.05) & (q[:, 0] <= w + .05) & (q[:, 1] >= -.05) & (q[:, 1] <= h + .05)
        last = None
        down = False
        for (x, y), i in zip(q, ok):
            if not i:
                lost += 1
                down = False
                continue
            c = (su(max(y, 0)), su(max(x, 0)))
            if c == last and down:
                continue
            cmds.append(("D%d,%d" if down else "M%d,%d") % c)
            last, down = c, True
    return cmds, lost


def gpgl(steps, model, mat="Keine Matte", width=None, length=None, reg=None, feed_out=False, track=False, sharpen=True, quad=False):
    """Befehlsblöcke für das Gerät. reg: (x, y, Breite, Höhe) der Passermarken oder None."""
    name, W, gen, pmax = MODELS[model]
    W = min(W, width) if width else W
    L = min(length or 3000, PROFILE[model]["length"])
    out = []
    if gen >= 3:
        out += [f"TG{MAT_CODE.get(mat, 0)}", "FN0", "TB50,0", "\\0,0", f"Z{su(L)},{su(W)}"]
    else:
        out += ["FW300", "FY0" if track else "FY1", "FN0", "TB50,0", "FE0,0"]
    if gen >= 3 and track:
        out.append("FY0")
    ox = oy = 0.0
    if reg:
        rx, ry, rw, rh = reg
        out += ["TB50,0", "TB99", "TB52,2", "TB51,400", "TB53,10", "TB55,1",
                f"TB{124 if quad and name in QUAD else 123},{su(rh)},{su(rw)},{su(max(ry - 10, 0))},{su(max(rx - 10, 0))}", ("wait", "reg")]
        ox, oy, W, L = -rx, -ry, rw, rh          # Nullpunkt ist jetzt die obere linke Marke
    if gen == 1:
        out += ["\\0,0", f"Z{su(L)},{su(W)}", "L0", "FE0,0", "FF0,0,0"]
    lost, ymax = 0, 0.0
    for a, paths in steps:
        blade = a["tool"] not in NO_BLADE
        off = su(TOOLS[a["tool"]])
        hold = min(PROFILE[model]["holders"], int(a["holder"]))
        p = int(min(max(a["pressure"], 1), pmax))
        if gen == 4:
            v = int(min(max(a["speed"], 1), PROFILE[model]["vmax"]))
            if PROFILE[model]["holders"] == 2:
                out.append(f"J{hold}")
            sh = 1 if blade and sharpen else 0
            out += [f"FX{p},{hold}", "TJ0", f"!{v},{hold}", f"FC0,1,{hold}", f"FE{sh},{hold}", f"FF{sh},0,{hold}", f"FF{sh},{sh},{hold}",
                    f"FX{p},{hold}", "TJ3", f"FC{off},1,{hold}"]
        elif gen == 3:
            v = int(min(max(a["speed"], 1), 10))
            sh = 1 if blade and sharpen else 0
            out += [f"J{hold}", f"!{v},{hold}", f"FX{p},{hold}", f"FC0,1,{hold}", f"FE{sh},{hold}", f"FF{sh},0,{hold}", f"FF{sh},{sh},{hold}", f"FC{off},1,{hold}"]
        else:
            v = int(min(max(a["speed"], 1), 10))
            out += [f"!{v}", f"FX{p}", f"FC{off}"]
        if a["tool"] == "Autoblade" and hold == 1 and PROFILE[model]["auto"]:
            if name == "Portrait 2":
                out.append("J1")
            out.append(f"TF{int(min(max(a['depth'], 0), 10))},1")
        c, l = _path_cmds(paths, W, L, ox, oy)
        out += c
        lost += l
        ymax = max(ymax, max(float(p[:, 1].max()) for p in paths) + oy)
    if feed_out:
        out += [f"M{su(ymax + 10)},0", "SO0"]
    elif gen >= 3:
        out += ["L0", "\\0,0", "M0,0", "J0", "FN0", "TB50,0"]
    else:
        out.append("H")
    return out, lost


def encode(cmds):
    return b"".join(c.encode() + b"\x03" for c in cmds)


def hpgl(steps, height):
    o = ["IN;PA;"]
    for i, (a, paths) in enumerate(steps):
        o.append(f"SP{a['holder']};VS{a['speed']};FS{a['pressure']};")
        for p in paths:
            q = np.rint(np.column_stack([p[:, 0], height - p[:, 1]]) * 40).astype(int)
            o.append(f"PU{q[0, 0]},{q[0, 1]};PD" + ",".join(f"{x},{y}" for x, y in q[1:]) + ";")
    o.append("PU0,0;SP0;\n")
    return "\n".join(o)


# ---------- Verbindungen ----------
class Usb:
    def __init__(self, dev):
        import usb.core
        self.dev, self.err = dev, usb.core.USBError
        if sys.platform == "win32":
            import usb.util
            try:
                dev.set_configuration()
                usb.util.claim_interface(dev, 0)
            except (usb.core.USBError, NotImplementedError):
                raise CutError("Windows hat für diesen Plotter keinen passenden Treiber geladen. Bitte den Plotter aus- und wieder einstecken und Silhouette Studio schließen.")
            return
        try:
            if dev.is_kernel_driver_active(0):
                dev.detach_kernel_driver(0)
            try:
                dev.set_configuration()
            except usb.core.USBError:
                pass
        except usb.core.USBError as e:
            if e.errno == 13:
                from . import appimage
                if appimage.ACTIVE and appimage.rule_missing():
                    raise CutError("Der USB-Zugriff ist noch nicht freigeschaltet. Bitte einmal „Hilfe → AppImage einrichten“ wählen und den Plotter danach neu einstecken.")
                raise CutError("Keine Zugriffsrechte auf den Plotter. Bitte das Gerät einmal aus- und wieder einstecken. "
                               "Hilft das nicht, die mitgelieferte udev-Regel prüfen (siehe Hilfe).")
            if e.errno == 16:
                raise CutError("Ein anderes Programm benutzt den Plotter gerade.")
            raise CutError(f"USB-Fehler: {e}")

    def write(self, b, ms=30000):
        return self.dev.write(0x01, b, timeout=ms)

    def read(self, ms=1000):
        return bytes(self.dev.read(0x82, 64, timeout=ms))

    def close(self):
        import usb.util
        usb.util.dispose_resources(self.dev)


def rfcomm(addr, channel=1, timeout=12):
    """Serielle Bluetooth-Verbindung direkt über den Linux-Kernel.

    Viele Python-Ausgaben (auch die im Komplettpaket) kennen AF_BLUETOOTH nicht, der Kernel schon."""
    if sys.platform == "win32":
        from .windows import rfcomm as win_rfcomm
        return win_rfcomm(addr, channel, timeout)
    import ctypes
    import os
    import select
    import struct
    AF, STREAM, RFCOMM = 31, 1, 3
    c = ctypes.CDLL(None, use_errno=True)
    fd = c.socket(AF, STREAM | os.O_CLOEXEC | os.O_NONBLOCK, RFCOMM)
    if fd < 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))
    try:
        sa = rfcomm_addr(addr, channel)
        if c.connect(fd, sa, len(sa)) != 0:
            e = ctypes.get_errno()
            if e != 115:                                  # EINPROGRESS
                raise OSError(e, os.strerror(e))
            po = select.poll()
            po.register(fd, select.POLLOUT)
            if not po.poll(int(timeout * 1000)):
                raise OSError(110, "Zeitüberschreitung")
            buf, n = ctypes.create_string_buffer(4), ctypes.c_uint32(4)
            c.getsockopt(fd, socket.SOL_SOCKET, socket.SO_ERROR, buf, ctypes.byref(n))
            e = struct.unpack("i", buf.raw)[0]
            if e:
                raise OSError(e, os.strerror(e))
        return socket.socket(AF, STREAM, RFCOMM, fileno=fd)
    except BaseException:
        os.close(fd)
        raise


def rfcomm_addr(addr, channel):
    """sockaddr_rc: Familie, Adresse rückwärts, Kanal, Füllbyte."""
    import struct
    return struct.pack("<H6sBx", 31, bytes.fromhex(addr.replace(":", ""))[::-1], channel)


class Bluetooth:
    """Klassisches Bluetooth (serielle Verbindung), Gerät muss gekoppelt sein."""

    def __init__(self, addr):
        self.err = OSError
        try:
            self.s = rfcomm(addr)
        except (OSError, AttributeError) as e:
            n = getattr(e, "winerror", None) or getattr(e, "errno", None)
            if isinstance(e, AttributeError):
                n = 97
            elif isinstance(e, TimeoutError):
                n = 110
            raise CutError({10047: "Bluetooth ist auf diesem Rechner nicht verfügbar.", 10050: "Bluetooth ist auf diesem Rechner nicht verfügbar.", 10041: "Bluetooth ist auf diesem Rechner nicht verfügbar.", 10043: "Bluetooth ist auf diesem Rechner nicht verfügbar.",
                            10060: "Der Plotter antwortet nicht.", 10061: "Der Plotter lehnt die Verbindung ab.", 10064: "Der Plotter ist nicht erreichbar.", 10065: "Der Plotter ist nicht erreichbar.", 10051: "Der Plotter ist nicht erreichbar.",
                            10013: "Der Plotter ist noch nicht gekoppelt.", 10048: "Der Plotter ist schon mit einem anderen Programm oder Gerät verbunden.", 97: "Bluetooth ist auf diesem Rechner nicht verfügbar.", 93: "Bluetooth ist auf diesem Rechner nicht verfügbar.",
                            112: "Der Plotter ist nicht erreichbar.", 113: "Der Plotter ist nicht erreichbar.", 110: "Der Plotter antwortet nicht.",
                            111: "Der Plotter lehnt die Verbindung ab.", 13: "Der Plotter ist noch nicht gekoppelt.", 52: "Der Plotter ist noch nicht gekoppelt.",
                            16: "Der Plotter ist schon mit einem anderen Programm oder Gerät verbunden."}.get(n, str(e)))

    def write(self, b, ms=30000):
        self.s.settimeout(ms / 1000)
        return self.s.send(b)

    def read(self, ms=1000):
        self.s.settimeout(ms / 1000)
        r = self.s.recv(64)
        if not r:
            raise OSError("Verbindung getrennt")
        return r

    def close(self):
        self.s.close()


class BluetoothLE:
    """Bluetooth Low Energy über bleak; Dienst und Merkmale laut inkscape-silhouette und cameo-cut."""
    SERVICE = "e2088282-4fde-42f9-bb22-6ec3c7ed8f91"
    TX = "6d92661d-f429-4d67-929b-28e7a9780912"
    RX = "8dcf199a-30e7-4bd4-beb6-beb57dca866c"
    CTRL = "61490654-b5b4-458c-a867-9e15bc1471e0"

    def __init__(self, addr):
        import asyncio
        import queue
        import threading
        self.err, self.q, self.gone = OSError, queue.Queue(), False
        self.aio, self.loop = asyncio, asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        try:
            self._do(self._open(addr), 75)
        except CutError:
            self.close()
            raise
        except Exception as e:
            self.close()
            raise CutError(f"Bluetooth-LE-Verbindung nicht möglich: {e or type(e).__name__}")

    def _do(self, co, sec):
        f = self.aio.run_coroutine_threadsafe(co, self.loop)
        try:
            return f.result(sec)
        except TimeoutError:
            f.cancel()
            raise OSError("Zeitüberschreitung")

    async def _open(self, addr):
        import glob
        import os
        from bleak import BleakClient, BleakScanner
        from bleak.backends.device import BLEDevice

        def lost(_):
            self.gone = True
        known = [BLEDevice(addr, None, {"path": f"/org/bluez/{os.path.basename(h)}/dev_" + addr.upper().replace(":", "_"), "props": {}})
                 for h in sorted(glob.glob("/sys/class/bluetooth/hci*")) if ":" not in os.path.basename(h)] if bt_info(addr) else []
        if sys.platform == "win32":           # Windows findet bekannte Geräte auch ohne Kennung
            known = [BLEDevice(addr, None, None)]
        # Ein schon verbundenes Gerät sendet keine Kennung mehr und wäre bei der Suche unsichtbar
        first = "Connected: yes" in bt_info(addr)
        found = None if first else await BleakScanner.find_device_by_address(addr, timeout=10)
        last = None
        for dev in ([found] if found else []) + known:
            self.gone = False
            self.c = BleakClient(dev, timeout=20, disconnected_callback=lost)
            try:
                await self.c.connect()
                break
            except Exception as e:
                last = e
        else:
            raise CutError("Der Plotter ist über Bluetooth LE nicht erreichbar" + (f" ({last or type(last).__name__})." if last else ". Ist er eingeschaltet und mit keinem anderen Gerät verbunden?"))
        if self.c.services.get_service(self.SERVICE) is None:
            raise CutError("Dieses Bluetooth-Gerät bietet den Schneide-Dienst nicht an.")
        try:
            await self._hello()
        except Exception as e:
            if not any(w in str(e).lower() for w in ("auth", "encrypt", "permit", "0x05", "0x0f")):
                raise
            await self.c.pair()               # manche Geräte verlangen erst eine Kopplung
            await self._hello()
        await self.aio.sleep(1)
        while not self.q.empty():
            self.q.get_nowait()

    async def _hello(self):
        """Antworten abonnieren und das Gerät auf allen drei Merkmalen anmelden."""
        for u, fn in ((self.CTRL, lambda *_: None), (self.RX, lambda _, d: self.q.put(bytes(d)))):     # CTRL: Zustandsmeldungen, nicht mit Antworten mischen
            try:
                await self.c.start_notify(u, fn)
            except ValueError:                # schon abonniert
                pass
        for u in (self.CTRL, self.RX, self.TX):
            await self.c.write_gatt_char(u, b"\x1b\x04", response=True)

    async def _put(self, b):
        for k in range(4):
            try:
                return await self.c.write_gatt_char(self.TX, b, response=True)
            except Exception as e:
                if k == 3 or not any(w in str(e).lower() for w in ("0x0e", "unlikely error")):
                    raise OSError(str(e))
                await self.aio.sleep(.1 * 2 ** k)

    def write(self, b, ms=30000):
        if self.gone:
            raise OSError("Verbindung getrennt")
        n = min(20, len(b))
        self._do(self._put(b[:n]), ms / 1000)
        return n

    def read(self, ms=1000):
        import queue
        try:
            return self.q.get(timeout=ms / 1000)
        except queue.Empty:
            raise OSError("Verbindung getrennt" if self.gone else "timed out")

    def close(self):
        try:
            self._do(self.c.disconnect(), 5)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)


def bt_info(addr):
    """Was das System über ein Bluetooth-Gerät weiß, leer wenn unbekannt."""
    if sys.platform == "win32":
        from .windows import bt_devices
        d = bt_devices().get(addr.upper())
        return "" if d is None else f"Device {addr.upper()} " + {0: "(public)", 1: "(random)"}.get(d[1], "") + f"\n\tName: {d[0]}" + (f"\n\tUUID: {BluetoothLE.SERVICE}" if d[1] is not None else "")
    try:
        t = subprocess.run(["bluetoothctl", "info", addr], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return ""
    return t if t.lstrip().startswith("Device") and "not available" not in t else ""


def bt_routes(addr, info=None):
    """Reihenfolge der Verbindungsarten: Liste (Klasse, Adresse)."""
    info = bt_info(addr) if info is None else info
    first = int(addr[:2], 16)
    head = info.splitlines()[0] if info else ""
    random = "(random)" in head or ("(public)" not in head and first >= 0xC0)
    if random:
        r = [(BluetoothLE, addr)]
        if addr.upper()[2:8] == ":1B:41":       # LE-Adresse aus der festen Herstelleradresse abgeleitet
            r.append((Bluetooth, "00" + addr[2:]))
        return r
    le = BluetoothLE.SERVICE in info.lower() and "00001101" not in info
    return [(BluetoothLE, addr), (Bluetooth, addr)] if le else [(Bluetooth, addr), (BluetoothLE, addr)]


def connect_bluetooth(addr, note=None):
    """Passenden Weg selbst finden: klassisch oder Low Energy."""
    errs = []
    for cls, a in bt_routes(addr):
        le = cls is BluetoothLE
        if note:
            note("Verbinde über Bluetooth" + (" LE ..." if le else " ..."))
        try:
            return cls(a)
        except CutError as e:
            errs.append(("Bluetooth LE: " if le else "Klassisches Bluetooth: ") + str(e))
    raise CutError("Keine Bluetooth-Verbindung zum Plotter.\n\n" + "\n".join(errs) + "\n\nBitte prüfen: Plotter eingeschaltet, Bluetooth-Taste am Plotter an, "
                   "kein Handy oder anderes Programm verbunden. Danach noch einmal versuchen.")


VENDORS = (0x0b4d, 0x3844)


def find_usb():
    """Angeschlossene Geräte: Liste (Modell oder None, Kennung, Gerät)."""
    first = []
    if sys.platform == "win32":        # Normalfall unter Windows: eingebauter Treiber
        try:
            from .windows import usb_printers
            first = [(DEVICES[(v, p)][0] if (v, p) in DEVICES else None, f"USB {v:04x}:{p:04x}", h) for v, p, h in usb_printers() if v in VENDORS]
        except Exception:
            first = []
    seen = {a for _, a, _ in first}
    return first + [d for d in find_libusb() if d[1] not in seen]


def open_usb(d):
    """Gerät aus find_usb öffnen."""
    if isinstance(d, str):
        from .windows import UsbPrint
        return UsbPrint(d)
    return Usb(d)


def find_libusb():
    try:
        import usb.core
        from usb.backend import libusb1
        be = libusb1.get_backend()
        if be is None:                 # mitgelieferte Bibliothek des Komplettpakets
            import libusb_package
            be = libusb_package.get_libusb1_backend()
        if be is None:
            return []
        out = []
        for d in usb.core.find(find_all=True, backend=be):
            if d.idVendor not in VENDORS:
                continue
            k = (d.idVendor, d.idProduct)
            name = DEVICES[k][0] if k in DEVICES else None
            if name is None:
                try:
                    name = model_from_name(d.product or "")
                except Exception:
                    pass
            out.append((name, f"USB {k[0]:04x}:{k[1]:04x}", d))
        return out
    except Exception:
        return []


def find_bluetooth():
    """Gekoppelte Plotter: Liste (Modell oder None, Adresse)."""
    if sys.platform == "win32":
        from .windows import bt_devices
        return [(model_from_name(n), a) for a, (n, _) in bt_devices().items() if any(w in n.upper() for w in ("CAMEO", "PORTRAIT", "CURIO"))]
    out = {}
    for arg in (["devices"], ["paired-devices"]):
        try:
            t = subprocess.run(["bluetoothctl", *arg], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            continue
        for ln in t.splitlines():
            p = ln.split(" ", 2)
            if len(p) == 3 and p[0] == "Device" and any(w in p[2].upper() for w in ("CAMEO", "PORTRAIT", "CURIO")):
                out[p[1]] = model_from_name(p[2])
    return [(m, a) for a, m in out.items()]


def find_ble(sec=6):
    """Plotter in Reichweite über Bluetooth LE: Liste (Modell oder None, Adresse)."""
    import asyncio
    try:
        from bleak import BleakScanner

        async def go():
            return await BleakScanner.discover(timeout=sec, return_adv=True)
        found = asyncio.run(go())
    except Exception:
        return []
    out = []
    for d, adv in found.values():
        n = adv.local_name or d.name or ""
        if BluetoothLE.SERVICE in [u.lower() for u in adv.service_uuids] or any(w in n.upper() for w in ("CAMEO", "PORTRAIT", "CURIO")):
            out.append((model_from_name(n), d.address))
    return out


def _norm(s):
    return "".join(c for c in s.upper().replace("Α", "ALPHA").replace("SILHOUETTE", "") if c.isalnum())


ALIAS = {**{_norm(n): n for n in MODELS}, "CAMEOPROMARK2": "Cameo Pro MK-II", "CAMEOPROMARKII": "Cameo Pro MK-II", "CAMEOPROMK2": "Cameo Pro MK-II",
         "CAMEO5ALPHA": "Cameo 5 Alpha", "CAMEO5ALPHAPLUS": "Cameo 5 Alpha Plus"}


def model_from_name(s):
    """Modell aus Gerätename oder Firmwaretext, None wenn unklar."""
    for t in (_norm(s.split("-")[0]), _norm(s)):
        if t in ALIAS:
            return ALIAS[t]
    t = _norm(s)
    for a in sorted(ALIAS, key=len, reverse=True):
        if t.startswith(a) and not t[len(a):len(a) + 1].isdigit():
            return ALIAS[a]
    return None


class Session:
    """Ein laufender Schneidauftrag. link braucht write(), read(), close() und err."""

    def __init__(self, link):
        self.link = link
        self.cancel = self.pause = False
        self.buf, self.stale = b"", True      # stale: es könnte noch eine alte Antwort unterwegs sein

    # Antworten enden mit ETX; ein Paket kann mehrere oder nur Teile enthalten
    def recv(self, ms):
        end = time.time() + ms / 1000
        while b"\x03" not in self.buf:
            left = end - time.time()
            if left <= 0:
                return None
            try:
                self.buf += self.link.read(int(max(20, min(left * 1000, 500 if ms > 500 else ms))))
            except self.link.err as e:
                t = str(e).lower()
                if not ("timed out" in t or "timeout" in t or getattr(e, "errno", None) in (110, 60)):
                    raise CutError(f"Verbindung verloren: {e}")
                if self.cancel:
                    raise CutError("Abgebrochen")
        r, _, self.buf = self.buf.partition(b"\x03")
        return r

    def drain(self):
        """Alte, nicht abgeholte Antworten verwerfen."""
        for _ in range(8):
            if self.recv(20) is None:
                break
        self.buf = b""

    def ask(self, q, ms=1500):
        if self.stale:
            self.drain()
        self._send(q)
        r = self.recv(ms)
        self.stale = r is None
        return None if r is None else r.decode("ascii", "replace").strip()

    def status(self):
        r = self.ask(b"\x1b\x05", 5000)
        return "keine Antwort" if r is None else {"0": "bereit", "1": "bewegt", "2": "kein Material"}.get(r, "unbekannt")

    def _send(self, data):
        i = 0
        while i < len(data):
            try:
                n = self.link.write(data[i:i + 1024], 30000)
            except self.link.err as e:
                # Wie viel angekommen ist, weiß niemand. Nochmals senden würde doppelt schneiden.
                raise CutError(f"Übertragung unterbrochen: {e}\nDer Auftrag wurde angehalten, damit nichts doppelt geschnitten wird.")
            if not n:
                raise CutError("Der Plotter nimmt keine Daten an.")
            i += n

    def wait_ready(self, timeout=60, note=None, poll=1.0):
        t = time.time()
        dead = 0
        while True:
            if self.cancel:
                raise CutError("Abgebrochen")
            s = self.status()
            if s == "bereit":
                return
            dead = dead + 1 if s == "keine Antwort" else 0
            if dead >= 4:
                raise CutError("Der Plotter antwortet nicht mehr. Kabel oder Bluetooth prüfen, Gerät aus- und einschalten.")
            if note and s in ("kein Material", "unbekannt"):
                note("Bitte Material laden ..." if s == "kein Material" else "Plotter ist beschäftigt ...")
            if time.time() - t > timeout:
                raise CutError("Der Plotter meldet sich nicht bereit (" + s + ").")
            time.sleep(poll)

    def identify(self, model=None):
        """Firmware und, ab Cameo 4, die eingesetzten Werkzeuge lesen."""
        self._send(b"\x1b\x04")
        time.sleep(.05)
        fw = self.ask(b"FG\x03", 5000)
        if fw is None:
            raise CutError("Das Gerät antwortet nicht. Bitte aus- und wieder einschalten.")
        m = model or model_from_name(fw)
        tools = None
        if m and PROFILE[m]["gen"] == 4:
            r = self.ask(b"\x1b\x15")
            try:
                tools = [TOOL_CODES.get(int(x), "unbekannt") for x in r.split(",")]
            except (ValueError, AttributeError):
                pass
        return dict(fw=fw, model=m, tools=tools)

    def run(self, cmds, progress=None, note=None):
        """Senden in kleinen Blöcken; der nächste folgt erst, wenn der Plotter bereit ist."""
        note = note or (lambda t: None)
        try:
            self._send(b"\x1b\x04")
            fw = self.ask(b"FG\x03", 5000)
            if fw:
                note("Verbunden: " + fw)
            self.wait_ready(180, note)
            buf, size, n = [], 0, len(cmds)

            def flush(i):
                nonlocal buf, size
                if buf:
                    self._send(encode(buf))
                    buf, size = [], 0
                    self.wait_ready(900, note, .05)
                while self.pause and not self.cancel:
                    time.sleep(.1)
                if self.cancel:
                    raise CutError("Abgebrochen")
                if progress:
                    progress(i, n)
            for i, c in enumerate(cmds):
                if isinstance(c, tuple):            # letzter Befehl davor löst die Markensuche aus
                    self.drain()
                    self._send(encode(buf))
                    buf, size = [], 0
                    note("Passermarken werden gesucht ...")
                    r = self.recv(60000)
                    if r is None or r.strip() != b"0":
                        raise CutError("Passermarken nicht gefunden. Liegt das Blatt richtig, und sind die Marken gut sichtbar?")
                    self.wait_ready(120, note, .2)
                    note("Passermarken gefunden, es wird geschnitten ...")
                    continue
                if size + len(c) + 1 > 1000:
                    flush(i)
                buf.append(c)
                size += len(c) + 1
            flush(n)
            note("Fertig.")
        except CutError:
            if self.cancel:
                self.cancel = False
                try:
                    self._send(b"\x1b\x04")      # Gerät zurücksetzen, Kopf hebt ab
                except Exception:
                    pass
                raise CutError("Abgebrochen")
            raise
        finally:
            self.link.close()


def regmarks(page_w, page_h, inset, length, thick, quad=False):
    """Passermarken als Flächen: Quadrat oben links, Winkel oben rechts und unten links."""
    from shapely.geometry import box
    i, l, t = inset, length, thick
    X, Y = page_w - i, page_h - i
    out = [box(i, i, i + 5, i + 5), box(X - l, i, X, i + t).union(box(X - t, i, X, i + l)),
           box(i, Y - t, i + l, Y).union(box(i, Y - l, i + t, Y))]
    if quad:
        out.append(box(X - l, Y - t, X, Y).union(box(X - t, Y - l, X, Y)))
    return out
