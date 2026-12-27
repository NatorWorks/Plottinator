"""Nur unter Windows: USB über den eingebauten Druckertreiber usbprint.sys, gekoppelte Bluetooth-Geräte, Programmstart."""
import ctypes as ct
import os
import re
import sys
import time

GUID_USBPRINT = (0x28d78fad, 0x5a12, 0x11d1, (0xae, 0x5b, 0x00, 0x00, 0xf8, 0x03, 0xa8, 0xc2))
INVALID = ct.c_void_p(-1).value


class GUID(ct.Structure):
    _fields_ = [("a", ct.c_uint32), ("b", ct.c_uint16), ("c", ct.c_uint16), ("d", ct.c_ubyte * 8)]


class IFACE(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("guid", GUID), ("flags", ct.c_uint32), ("res", ct.c_size_t)]


class OVERLAPPED(ct.Structure):
    _fields_ = [("i", ct.c_size_t), ("ih", ct.c_size_t), ("off", ct.c_uint32), ("offh", ct.c_uint32), ("ev", ct.c_void_p)]


def _k32():
    k = ct.WinDLL("kernel32", use_last_error=True)
    P, D, V = ct.POINTER, ct.c_uint32, ct.c_void_p
    k.CreateFileW.restype = k.CreateEventW.restype = k.OpenProcess.restype = V
    k.CreateFileW.argtypes = [ct.c_wchar_p, D, D, V, D, D, V]
    k.CreateEventW.argtypes = [V, ct.c_int, ct.c_int, ct.c_wchar_p]
    k.ReadFile.argtypes = k.WriteFile.argtypes = [V, V, D, P(D), P(OVERLAPPED)]
    k.GetOverlappedResult.argtypes = [V, P(OVERLAPPED), P(D), ct.c_int]
    k.WaitForSingleObject.argtypes = [V, D]
    k.CancelIoEx.argtypes = [V, P(OVERLAPPED)]
    k.CloseHandle.argtypes = k.ResetEvent.argtypes = [V]
    k.OpenProcess.argtypes = [D, ct.c_int, D]
    k.GetExitCodeProcess.argtypes = [V, P(D)]
    return k


def usb_ids(path):
    """(Hersteller, Produkt) aus einem Gerätepfad wie \\\\?\\usb#vid_0b4d&pid_1138#..."""
    m = re.search(r"vid_([0-9a-f]{4})&pid_([0-9a-f]{4})", path.lower())
    return (int(m[1], 16), int(m[2], 16)) if m else None


def usb_printers():
    """Alle angeschlossenen USB-Druckergeräte: Liste (Hersteller, Produkt, Pfad)."""
    s = ct.WinDLL("setupapi", use_last_error=True)
    P, D, V = ct.POINTER, ct.c_uint32, ct.c_void_p
    s.SetupDiGetClassDevsW.restype = V
    s.SetupDiGetClassDevsW.argtypes = [P(GUID), ct.c_wchar_p, V, D]
    s.SetupDiEnumDeviceInterfaces.argtypes = [V, V, P(GUID), D, P(IFACE)]
    s.SetupDiGetDeviceInterfaceDetailW.argtypes = [V, P(IFACE), V, D, P(D), V]
    s.SetupDiDestroyDeviceInfoList.argtypes = [V]
    a, b, c, d = GUID_USBPRINT
    g = GUID(a, b, c, (ct.c_ubyte * 8)(*d))
    h = s.SetupDiGetClassDevsW(g, None, None, 0x12)            # vorhanden + Schnittstellen
    if h in (None, INVALID):
        return []
    out, i = [], 0
    try:
        while True:
            it = IFACE(size=ct.sizeof(IFACE))
            if not s.SetupDiEnumDeviceInterfaces(h, None, g, i, it):
                break
            i += 1
            n = D(0)
            s.SetupDiGetDeviceInterfaceDetailW(h, it, None, 0, n, None)
            if n.value < 6:
                continue
            buf = ct.create_string_buffer(n.value + 2)
            D.from_buffer(buf).value = 8 if ct.sizeof(V) == 8 else 6
            if s.SetupDiGetDeviceInterfaceDetailW(h, it, buf, n, None, None):
                p = ct.wstring_at(ct.addressof(buf) + 4)
                k = usb_ids(p)
                if k:
                    out.append((*k, p))
    finally:
        s.SetupDiDestroyDeviceInfoList(h)
    return out


class UsbPrint:
    """Lesen und Schreiben über usbprint.sys, mit Zeitgrenzen."""

    def __init__(self, path):
        from .cutter import CutError
        self.err, self.k = OSError, _k32()
        self.h = self.k.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
        if self.h in (None, INVALID):
            self.h, e = None, ct.get_last_error()
            if e in (5, 32, 170):
                raise CutError("Ein anderes Programm benutzt den Plotter gerade.")
            raise CutError(f"USB-Fehler: {ct.FormatError(e).strip()}")
        self.ev = self.k.CreateEventW(None, 1, 0, None)

    def _io(self, fn, buf, n, ms):
        """Übertragene Bytes, None bei Zeitüberschreitung ohne Daten."""
        if self.h is None:
            raise OSError("Verbindung getrennt")
        self.k.ResetEvent(self.ev)
        o, got = OVERLAPPED(ev=self.ev), ct.c_uint32(0)
        late = False
        if not fn(self.h, buf, n, None, o):
            e = ct.get_last_error()
            if e != 997:                                        # ERROR_IO_PENDING
                raise OSError(ct.FormatError(e).strip())
            if self.k.WaitForSingleObject(self.ev, max(1, int(ms))) != 0:
                late = True
                self.k.CancelIoEx(self.h, o)
        # Immer bis zum Abschluss warten, sonst schreibt Windows später in freigegebenen Speicher
        if not self.k.GetOverlappedResult(self.h, o, got, 1):
            e = ct.get_last_error()
            if e != 995 or not late:                            # ERROR_OPERATION_ABORTED
                raise OSError(ct.FormatError(e).strip())
        return None if late and not got.value else got.value

    def write(self, b, ms=30000):
        n = self._io(self.k.WriteFile, ct.create_string_buffer(bytes(b), len(b)), len(b), ms)
        if n is None:
            raise OSError("timed out")
        return n

    def read(self, ms=1000):
        end = time.monotonic() + ms / 1000
        buf = ct.create_string_buffer(512)
        while True:
            left = (end - time.monotonic()) * 1000
            if left <= 0:
                raise OSError("timed out")
            n = self._io(self.k.ReadFile, buf, 512, left)
            if n:
                return buf.raw[:n]
            time.sleep(.005)                                    # manche Geräte antworten leer statt gar nicht

    def close(self):
        if self.h is not None:
            self.k.CloseHandle(self.h)
            self.k.CloseHandle(self.ev)
            self.h = None


def bt_devices():
    """Bluetooth-Geräte, die Windows kennt: {Adresse: (Name, LE-Adressart oder None)}."""
    import winreg as R
    out = {}
    try:
        with R.OpenKey(R.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices") as k:
            for i in range(R.QueryInfoKey(k)[0]):
                n = R.EnumKey(k, i)
                if not re.fullmatch("[0-9a-fA-F]{12}", n):
                    continue
                with R.OpenKey(k, n) as d:
                    v = {}
                    for j in range(R.QueryInfoKey(d)[1]):
                        a, b, _ = R.EnumValue(d, j)
                        v[a] = b
                nm = v.get("LEName") or v.get("Name") or b""
                nm = nm.decode("utf-8", "replace").rstrip("\0") if isinstance(nm, bytes) else str(nm)
                out[":".join(n[x:x + 2] for x in range(0, 12, 2)).upper()] = (nm, v.get("LEAddressType"))
    except OSError:
        pass
    return out


def rfcomm(addr, channel=1, timeout=12):
    import socket
    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    try:
        s.settimeout(timeout)
        s.connect((addr, channel))
    except BaseException:
        s.close()
        raise
    return s


def alive(pid):
    k = _k32()
    h = k.OpenProcess(0x1000, 0, pid)
    if not h:
        return False
    c = ct.c_uint32(0)
    k.GetExitCodeProcess(h, c)
    k.CloseHandle(h)
    return c.value == 259


def paths():
    """Mitgelieferte Hilfsprogramme und ein vorhandenes Inkscape auffindbar machen."""
    add = [os.path.join(sys.prefix, "bin")] + [os.path.join(os.environ.get(v, ""), "Inkscape", "bin") for v in ("ProgramFiles", "ProgramFiles(x86)")]
    os.environ["PATH"] = os.pathsep.join([d for d in add if os.path.isdir(d)] + [os.environ.get("PATH", "")])


def start():
    """Beim Programmstart: eigene Gruppe in der Taskleiste, Meldungen in eine Protokolldatei (es gibt keine Konsole)."""
    try:
        ct.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Plottinator")
    except Exception:
        pass
    if sys.stderr is None or sys.stdout is None:
        try:
            d = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "plottinator")
            os.makedirs(d, exist_ok=True)
            f = open(os.path.join(d, "start.log"), "w", encoding="utf-8", errors="replace", buffering=1)
        except OSError:
            f = open(os.devnull, "w")
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f
