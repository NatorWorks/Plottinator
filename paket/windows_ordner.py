"""Stellt den Programmordner für Windows zusammen. Aufruf: windows_ordner.py Bausteine Zielordner"""
import glob
import os
import re
import shutil
import subprocess
import sys
import zipfile

S, O = map(os.path.abspath, sys.argv[1:3])
assert not os.path.exists(O), "Zielordner muss neu sein"
PY = glob.glob(S + "/py/cpython-3.12.*-windows-x86_64-none")[0]
NOLIB = {"test", "tkinter", "idlelib", "lib2to3", "ensurepip", "turtledemo", "venv", "site-packages", "__pycache__"}


def skip(d, names):
    r = os.path.relpath(d, PY)
    if r == ".":
        return [n for n in names if n in ("BUILD", "Scripts", "include", "libs", "tcl", "python", "python.exe", "pythonw.exe")]
    if r == "Lib":
        return [n for n in names if n in NOLIB]
    if r == "DLLs":
        return [n for n in names if re.match(r"_tkinter|_test|_ctypes_test|_msi|tcl|tk", n)]
    return [n for n in names if n == "__pycache__"]


shutil.copytree(PY, O, ignore=skip)
os.makedirs(O + "/lizenzen")
os.makedirs(O + "/bin")
os.rename(O + "/LICENSE.txt", O + "/lizenzen/Python.txt")
SP = O + "/Lib/site-packages"
QTMOD = ("QtCore.", "QtGui.", "QtWidgets.", "QtSvg.", "QtPrintSupport.", "QtTest.", "sip.")
QTPLUG = ("iconengines", "imageformats", "platforms", "styles", "printsupport")


def want(n):
    p = n.split("/")
    if n.endswith((".pyi", "/")) or "tests" in p or ".data" in p[0] or n.startswith(("pymupdf/mupdf-devel", "numpy/f2py", "numpy/_core/include", "numpy/_core/lib")):
        return False
    if p[0] == "PyQt6":
        if len(p) == 2:
            return not n.endswith(".pyd") or p[1].startswith(QTMOD)
        if p[1] != "Qt6":
            return False
        if p[2] == "translations":
            return p[3] == "qtbase_de.qm"
        if p[2] == "plugins":
            return p[3] in QTPLUG and p[-1] not in ("qpdf.dll", "qdirect2d.dll", "qminimal.dll")
        return p[2] == "bin"
    return True


for w in glob.glob(S + "/whl/*.whl"):
    with zipfile.ZipFile(w) as z:
        for n in z.namelist():
            if want(n):
                z.extract(n, SP)


def need(f):
    return re.findall(r"DLL Name: (\S+)", subprocess.run(["x86_64-w64-mingw32-objdump", "-p", f], capture_output=True, text=True).stdout)


Q = SP + "/PyQt6/Qt6"
todo, keep = glob.glob(SP + "/PyQt6/*.pyd") + glob.glob(Q + "/plugins/*/*.dll"), set()
while todo:
    for d in need(todo.pop()):
        if d not in keep and os.path.exists(f"{Q}/bin/{d}"):
            keep.add(d)
            todo.append(f"{Q}/bin/{d}")
for n in os.listdir(Q + "/bin"):
    if n not in keep:
        os.remove(f"{Q}/bin/{n}")
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.copy(S + "/gs/bin/gswin64c.exe", O + "/bin/gs.exe")
for a in ("/gs/bin/gsdll64.dll", "/potrace.exe"):
    shutil.copy(S + a, O + "/bin/")
for n in ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll"):        # Microsoft-Laufzeit, fehlt auf frischen Systemen
    shutil.copy(f"{S}/laufzeit/{n}", O)
shutil.copytree(P + "/plottinator", SP + "/plottinator", ignore=shutil.ignore_patterns("__pycache__"))
os.makedirs(SP + "/plottinator/schriften")
for n in ("Sans", "Sans-Bold", "Serif", "Serif-Bold"):
    shutil.copy(f"/usr/share/fonts/truetype/dejavu/DejaVu{n}.ttf", SP + "/plottinator/schriften/")
L = O + "/lizenzen/"
for a, b in [(P + "/LICENSE", "LICENSE.txt"), (P + "/paket/QUELLEN.txt", "QUELLEN.txt"), (S + "/gs/doc/COPYING", "AGPL-3.txt"), ("/usr/share/common-licenses/LGPL-3", "LGPL-3.txt"),
             ("/usr/share/common-licenses/LGPL-2.1", "LGPL-2.1.txt"), ("/usr/share/doc/fonts-dejavu-core/copyright", "DejaVu.txt")] + [(f, os.path.basename(f)) for f in glob.glob(P + "/lizenzen/*.txt")]:
    shutil.copy(a, L + b)
