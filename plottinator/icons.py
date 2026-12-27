"""Eigene zweifarbige Symbole im Raster 24×24.

Platzhalter: "S" Linienfarbe, "X" Akzentfarbe, "T" Akzent als zarte Fläche, "W" Papierfläche.
"""
import weakref

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

BLUE, VIO, ORA, TEAL, PINK, GRN, RED, GOLD = "#2f7de1", "#8257e5", "#ee7621", "#0d9488", "#dc3f86", "#1f9d61", "#dd3b40", "#d99a06"
_doc = '<path d="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" fill="W"/><path d="M14 3v4h4"/>'
_two = '<circle cx="9" cy="12" r="6"%s/><circle cx="15" cy="12" r="6"%s/>'
_lens = '<path d="M12 6.800a6 6 0 0 1 0 10.400 6 6 0 0 1 0-10.400z"%s/>'

I = {
    # Werkzeuge
    "select": (BLUE, '<path d="M6 3l13 9.500-5.600 1L16.600 20l-2.900 1.300-3.100-6.500L6 18.500z" fill="T" stroke="X"/>'),
    "nodes": (BLUE, '<path d="M5 18C6 10 11 6 19 5.500"/><path d="M4.500 8.500L16 14" stroke="X" stroke-width="1.200"/><circle cx="4.500" cy="8.500" r="1.700" fill="X" stroke="X"/><circle cx="16.500" cy="14.200" r="1.700" fill="X" stroke="X"/><rect x="8" y="9" width="4.500" height="4.500" rx=".8" fill="W"/><rect x="3" y="16" width="4" height="4" rx=".8" fill="W"/><rect x="17" y="3.500" width="4" height="4" rx=".8" fill="W"/>'),
    "lasso": (BLUE, '<path d="M12 4c5 0 8.500 2.200 8.500 5.200S17 14.500 12 14.500 3.500 12.200 3.500 9.200 7 4 12 4z" fill="T" stroke="X" stroke-dasharray="3 2.200"/><path d="M7.500 13.800c-2 1.500-.5 3.300.3 4.200s0 2.200-1.800 2.500"/>'),
    "line": (ORA, '<path d="M6 18L18 6" stroke="X" stroke-width="2.200"/><circle cx="5" cy="19" r="2.200" fill="W"/><circle cx="19" cy="5" r="2.200" fill="W"/>'),
    "pen": (ORA, '<path d="M12 2.500l5.500 9.500-3 6h-5l-3-6z" fill="T"/><path d="M12 3v7"/><circle cx="12" cy="12" r="1.700" fill="W"/><path d="M8.500 21h7" stroke="X" stroke-width="2.200"/>'),
    "free": (ORA, '<path d="M4 20l1.200-4.500L16 4.700a1.800 1.800 0 0 1 2.600 0l.7.700a1.800 1.800 0 0 1 0 2.600L8.500 18.800z" fill="T"/><path d="M14 6.700l3.300 3.300"/><path d="M12 20.500c2-2.500 3.500 1.500 5-.5s2.500-.8 3.500 0" stroke="X"/>'),
    "smooth": (ORA, '<path d="M3 11l2.500-4 2 5.500 2.500-6 2 5" stroke-width="1.200" stroke-dasharray="2 1.600"/><path d="M3 18c4-9 7-6 9-2.500s6 3.500 9-7" stroke="X" stroke-width="2.300"/>'),
    "rect": (VIO, '<rect x="3.500" y="5.500" width="17" height="13" rx="1.500" fill="T" stroke="X" stroke-width="1.900"/>'),
    "ellipse": (VIO, '<ellipse cx="12" cy="12" rx="9" ry="7" fill="T" stroke="X" stroke-width="1.900"/>'),
    "flex": (VIO, '<path d="M12 3l2.700 5.700 6.300.8-4.600 4.300 1.200 6.200L12 17l-5.600 3 1.200-6.200L3 9.500l6.300-.8z" fill="T" stroke="X" stroke-width="1.900"/>'),
    "text": (VIO, '<path d="M5 7V4.500h14V7M12 4.500v15M9 19.500h6" stroke="X" stroke-width="2.300"/>'),
    "eraser": (PINK, '<path d="M8.500 19.500l-4.800-4.800a1.500 1.500 0 0 1 0-2.100l8.500-8.500a1.500 1.500 0 0 1 2.100 0l5.300 5.300a1.500 1.500 0 0 1 0 2.100l-8 8z" fill="W"/><path d="M8 8.300l7.700 7.500 4-4a1.500 1.500 0 0 0 0-2.200l-5.400-5.400a1.500 1.500 0 0 0-2.100 0z" fill="T" stroke="X"/><path d="M8.500 19.800H20"/>'),
    "knife": (RED, '<path d="M3 21L21 3" stroke="X" stroke-dasharray="2.500 2.200"/><path d="M9 10l6.500-6.500 3 1L12 13z" fill="T"/><path d="M9 10l3 3-4.500 4.700c-.9.900-2.200.9-3 0s-.8-2.100 0-3z" fill="W"/>'),
    "knife_free": (RED, '<path d="M3 20c3.500-5 5 2 9-1.500s5-1 8.500-3" stroke="X" stroke-dasharray="2.500 2.200"/><path d="M10.500 9l6.500-6 3 1-6.500 8z" fill="T"/><path d="M10.500 9l3 3-3.800 4c-.8.800-2 .9-2.800.1s-.8-2 0-2.800z" fill="W"/>'),
    "magnet": (RED, '<path d="M5 4v8.500a7 7 0 0 0 14 0V4h-4.500v8.500a2.500 2.500 0 0 1-5 0V4z" fill="T" stroke="X"/><path d="M5 8.300h4.500M14.500 8.300H19"/>'),
    "stone": (TEAL, '<path d="M7 4.500h10L21 10l-9 10L3 10z" fill="T" stroke="X"/><path d="M3 10h18M8.500 10L12 20l3.500-10L12 4.500z"/>'),
    "pipette": (TEAL, '<path d="M4 20.500l1-4 8-8 3 3-8 8z" fill="T" stroke="X"/><path d="M11.500 7l5.500 5.500M13.500 8.800l3.300-4.300a2.100 2.100 0 0 1 3.200 3.200l-4.300 3.300z" fill="W"/>'),
    "grid": (PINK, '<path d="M4 6c5-3 11 3 16 0v12c-5 3-11-3-16 0z" fill="T" stroke="X"/><path d="M4 12c5-3 11 3 16 0M9.300 5.500v12.300M14.700 6.500v12.200"/>'),
    "measure": (GRN, '<path d="M2.800 15.500L15.500 2.800l5.700 5.700L8.500 21.200z" fill="T" stroke="X"/><path d="M6.500 12l2 2M9.500 9l3 3M12.500 6l2 2"/>'),
    "hand": (GRN, '<path d="M7.500 12.500V6.700a1.400 1.400 0 0 1 2.800 0V4.900a1.400 1.400 0 0 1 2.800 0v1a1.400 1.400 0 0 1 2.800 0v2a1.400 1.400 0 0 1 2.800 0v6.300c0 4.300-2.400 7-6 7s-5.300-2-9-7.500c-.8-1.300 1-2.700 2.300-1.700z" fill="T" stroke="X"/><path d="M10.300 7v4M13.100 6v5M15.900 8v3.500"/>'),
    # Datei und Bearbeiten
    "new": (GRN, _doc + '<path d="M11.500 10.500v6M8.500 13.500h6" stroke="X" stroke-width="2.200"/>'),
    "open": (GOLD, '<path d="M3 19V5.500a1 1 0 0 1 1-1h5l2 2.500h8a1 1 0 0 1 1 1V10" fill="W"/><path d="M3 19.500L6 10h16l-3 9.500z" fill="T" stroke="X"/>'),
    "save": (BLUE, '<path d="M4 5a1 1 0 0 1 1-1h11.500L20 7.500V19a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z" fill="T" stroke="X"/><path d="M8 4v5h7V4M7.500 20v-7h9v7" fill="W"/>'),
    "import": (GRN, '<path d="M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/><path d="M12 3.500V15M7.500 10.800L12 15.300l4.500-4.500" stroke="X" stroke-width="2.200"/>'),
    "export": (ORA, '<path d="M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/><path d="M12 15.500V4M7.500 8.200L12 3.700l4.500 4.500" stroke="X" stroke-width="2.200"/>'),
    "print": (BLUE, '<path d="M7 8.500V3.500h10v5" fill="W"/><rect x="3" y="8.500" width="18" height="8.500" rx="2" fill="T" stroke="X"/><path d="M7 14h10v6.500H7z" fill="W"/><path d="M9.500 17h5"/>'),
    "undo": (BLUE, '<path d="M8.500 4.500L4 9l4.500 4.500" stroke="X" stroke-width="2.200"/><path d="M4.500 9H14a5.500 5.500 0 0 1 0 11h-4" stroke="X" stroke-width="2.200"/>'),
    "redo": (BLUE, '<path d="M15.500 4.500L20 9l-4.500 4.500" stroke="X" stroke-width="2.200"/><path d="M19.500 9H10a5.500 5.500 0 0 0 0 11h4" stroke="X" stroke-width="2.200"/>'),
    "copy": (TEAL, '<rect x="4" y="4" width="11" height="13" rx="1.500" fill="W"/><rect x="9" y="8" width="11" height="13" rx="1.500" fill="W" stroke="X"/><path d="M12 12.500h5M12 16h5" stroke="X"/>'),
    "paste": (TEAL, '<rect x="4.500" y="4.500" width="15" height="16.500" rx="2" fill="T"/><rect x="9" y="2.800" width="6" height="3.700" rx="1" fill="W"/><path d="M12 9.500v7M9 13.700l3 3 3-3" stroke="X" stroke-width="2"/>'),
    "duplicate": (TEAL, '<rect x="3.500" y="3.500" width="11" height="11" rx="1.500" fill="W"/><rect x="9" y="9" width="11.500" height="11.500" rx="1.500" fill="W" stroke="X"/><path d="M14.700 12v5.500M12 14.700h5.500" stroke="X" stroke-width="2"/>'),
    "delete": (RED, '<path d="M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13z" fill="T" stroke="X"/><path d="M4 7h16M9 7V4h6v3M10 11v6M14 11v6" stroke="X"/>'),
    "fit": (BLUE, '<path d="M4 8.500V4h4.500M15.500 4H20v4.500M20 15.500V20h-4.500M8.500 20H4v-4.500" stroke="X" stroke-width="2.200"/><rect x="8" y="8" width="8" height="8" rx="1" fill="W"/>'),
    "cut": (ORA, '<circle cx="6.500" cy="6.500" r="3" fill="T" stroke="X"/><circle cx="6.500" cy="17.500" r="3" fill="T" stroke="X"/><path d="M9 8.300L20.500 18M9 15.700L20.500 6"/>'),
    # Bereiche
    "page": (BLUE, '<rect x="3" y="3" width="18" height="18" rx="2.500" fill="T" stroke="X"/><path d="M7 7h10v10H7z" fill="W"/><path d="M10.300 7v10M13.700 7v10M7 10.300h10M7 13.700h10" stroke-width=".8"/>'),
    "style": (PINK, '<path d="M12 3a9 9 0 1 0 0 18c1.500 0 2-1 1.600-2.200-.5-1.500.3-2.800 2-2.800H18a3 3 0 0 0 3-3c0-5.500-4-10-9-10z" fill="W"/><circle cx="7.500" cy="11" r="1.500" fill="#dd3b40" stroke="none"/><circle cx="10.500" cy="7" r="1.500" fill="#d99a06" stroke="none"/><circle cx="15" cy="7.200" r="1.500" fill="#1f9d61" stroke="none"/><circle cx="17.600" cy="11" r="1.500" fill="#2f7de1" stroke="none"/>'),
    "arrange": (TEAL, '<path d="M4 3v18" stroke-width="2"/><rect x="7" y="5" width="13" height="5" rx="1" fill="T" stroke="X"/><rect x="7" y="14" width="8" height="5" rx="1" fill="T" stroke="X"/>'),
    "modify": (VIO, '<rect x="3.500" y="3.500" width="11" height="11" rx="1.500" fill="W"/><circle cx="15" cy="15" r="6" fill="T" stroke="X"/>'),
    "effects": (GOLD, '<path d="M4 20L14.500 9.500" stroke-width="2.600"/><path d="M17 3.500l1 2.500 2.500 1-2.500 1-1 2.500-1-2.500-2.500-1 2.500-1z" fill="T" stroke="X"/><path d="M8 3.500v3M6.500 5h3M19.500 13.500v3M18 15h3" stroke="X"/>'),
    "trace": (GRN, '<rect x="3" y="4.500" width="18" height="15" rx="2" fill="W"/><path d="M4 18l5.500-6.500 4 4.300 2.500-2.500 4 4.700z" fill="T" stroke="X"/><circle cx="15.500" cy="9" r="1.700" fill="#d99a06" stroke="none"/>'),
    "layers": (ORA, '<path d="M4 16.500l8 4 8-4M4 12.500l8 4 8-4"/><path d="M12 3l9 5-9 5-9-5z" fill="T" stroke="X"/>'),
    "library": (VIO, '<rect x="3.500" y="4" width="4.500" height="16" rx="1" fill="W"/><rect x="8" y="4" width="4.500" height="16" rx="1" fill="T" stroke="X"/><path d="M14 5.200l4-1 3.400 14.900-4 1z" fill="W"/><path d="M5 8h1.500M9.500 8H11" stroke-width="1.200"/>'),
    # Verrechnen und Umwandeln
    "weld": (VIO, '<path d="M12 6.800a6 6 0 1 1 0 10.400 6 6 0 1 1 0-10.400z" fill="T" stroke="X" stroke-width="1.900"/>'),
    "intersect": (VIO, _two % (' stroke-dasharray="2 1.800"', ' stroke-dasharray="2 1.800"') + _lens % ' fill="X" fill-opacity=".45" stroke="X"'),
    "subtract": (VIO, '<circle cx="15" cy="12" r="6" stroke-dasharray="2 1.800"/><path d="M12 6.800a6 6 0 1 0 0 10.400 6 6 0 0 1 0-10.400z" fill="T" stroke="X" stroke-width="1.900"/>'),
    "subtract_all": (VIO, '<path d="M10.500 6.200a6 6 0 1 0 0 11.600 6 6 0 0 1 0-11.600z" fill="T" stroke="X"/><circle cx="16" cy="12" r="5.500" fill="T" stroke="X"/>'),
    "crop": (VIO, '<path d="M7 2.500V17h14.500M2.500 7H17v14.500" stroke-width="1.900"/><rect x="7" y="7" width="10" height="10" fill="T" stroke="X"/>'),
    "divide": (VIO, '<path d="M8.500 6.500a6 6 0 1 0 0 11 8 8 0 0 1 0-11z" fill="T" stroke="X"/><path d="M15.500 6.500a6 6 0 1 1 0 11 8 8 0 0 0 0-11z" fill="T" stroke="X"/><path d="M12 7.500a7 7 0 0 1 0 9 7 7 0 0 1 0-9z" fill="W"/>'),
    "topath": (ORA, '<path d="M4 18L9 5l5 13M6 13.500h6"/><path d="M15 19c0-5 2-7 6-7" stroke="X"/><rect x="13.300" y="17.300" width="3.400" height="3.400" fill="W" stroke="X"/><rect x="19" y="10.300" width="3.400" height="3.400" fill="W" stroke="X"/>'),
    "split": (ORA, '<path d="M3 4h7v7H3zM14 13h7v7h-7z" fill="T" stroke="X"/><path d="M13.500 10.500L18 6M18 9.500V6h-3.500M10.500 13.500L6 18M6 14.500V18h3.500"/>'),
    "stroke2path": (ORA, '<path d="M4 7c6-5 8 7 16 1" /><path d="M4 14.500c6-5 8 7 16 1v4c-8 6-10-6-16-1z" fill="T" stroke="X"/>'),
    "join": (ORA, '<path d="M3 17l6-6M21 7l-6 6"/><path d="M9 11c2-2 4 4 6 2" stroke="X" stroke-dasharray="2 1.500"/><circle cx="9" cy="11" r="1.900" fill="X" stroke="X"/><circle cx="15" cy="13" r="1.900" fill="X" stroke="X"/>'),
    "cropimage": (ORA, '<rect x="3" y="3.500" width="18" height="17" rx="1.500" stroke-dasharray="2 2"/><circle cx="12" cy="12" r="6" fill="T" stroke="X"/><path d="M7.500 15l3-3.500 2.500 2.500 1.500-1.300 2.300 2.300" />'),
    # Punkte
    "n_corner": (BLUE, '<path d="M4 19L12 6l8 13"/><rect x="9.700" y="3.700" width="4.600" height="4.600" fill="T" stroke="X"/>'),
    "n_smooth": (BLUE, '<path d="M4 19c1-16 15-16 16 0"/><path d="M5 7h14" stroke="X" stroke-width="1.200"/><circle cx="12" cy="7" r="2.500" fill="W" stroke="X"/>'),
    "n_straight": (BLUE, '<path d="M5 18C5 8 9 6 19 6" stroke-dasharray="2 2" stroke-width="1.200"/><path d="M5 18L19 6" stroke="X" stroke-width="2"/><rect x="3" y="16" width="4" height="4" fill="W"/><rect x="17" y="4" width="4" height="4" fill="W"/>'),
    "n_add": (GRN, '<path d="M3 17C7 8 13 8 21 14"/><circle cx="12" cy="10.500" r="2.300" fill="W"/><path d="M18 3v6M15 6h6" stroke="X" stroke-width="2.200"/>'),
    "n_delete": (RED, '<path d="M3 17C7 8 13 8 21 14"/><circle cx="12" cy="10.500" r="2.300" fill="W"/><path d="M15 6h6" stroke="X" stroke-width="2.200"/>'),
    "n_break": (RED, '<path d="M3 17l6-5M21 7l-6 5"/><rect x="7.500" y="10.500" width="3.500" height="3.500" fill="W"/><rect x="13" y="10" width="3.500" height="3.500" fill="W"/><path d="M12 4v3M12 17v3" stroke="X" stroke-width="2"/>'),
    "n_close": (BLUE, '<path d="M8 18.500H5V6h14v12.500h-3"/><path d="M8.500 18.500h7" stroke="X" stroke-width="2" stroke-dasharray="2 2"/><circle cx="8" cy="18.500" r="1.900" fill="X" stroke="X"/><circle cx="16" cy="18.500" r="1.900" fill="X" stroke="X"/>'),
    # Ausrichten
    "al_l": (TEAL, '<path d="M4 3v18" stroke-width="2"/><rect x="6.500" y="5" width="14" height="5" rx="1" fill="T" stroke="X"/><rect x="6.500" y="14" width="8.500" height="5" rx="1" fill="T" stroke="X"/>'),
    "al_c": (TEAL, '<path d="M12 3v18" stroke-width="2"/><rect x="4" y="5" width="16" height="5" rx="1" fill="T" stroke="X"/><rect x="7.500" y="14" width="9" height="5" rx="1" fill="T" stroke="X"/>'),
    "al_r": (TEAL, '<path d="M20 3v18" stroke-width="2"/><rect x="3.500" y="5" width="14" height="5" rx="1" fill="T" stroke="X"/><rect x="9" y="14" width="8.500" height="5" rx="1" fill="T" stroke="X"/>'),
    "al_t": (TEAL, '<path d="M3 4h18" stroke-width="2"/><rect x="5" y="6.500" width="5" height="14" rx="1" fill="T" stroke="X"/><rect x="14" y="6.500" width="5" height="8.500" rx="1" fill="T" stroke="X"/>'),
    "al_m": (TEAL, '<path d="M3 12h18" stroke-width="2"/><rect x="5" y="4" width="5" height="16" rx="1" fill="T" stroke="X"/><rect x="14" y="7.500" width="5" height="9" rx="1" fill="T" stroke="X"/>'),
    "al_b": (TEAL, '<path d="M3 20h18" stroke-width="2"/><rect x="5" y="3.500" width="5" height="14" rx="1" fill="T" stroke="X"/><rect x="14" y="9" width="5" height="8.500" rx="1" fill="T" stroke="X"/>'),
    "al_page": (TEAL, '<rect x="3" y="3" width="18" height="18" rx="1.500" fill="W"/><path d="M12 3v4M12 17v4M3 12h4M17 12h4"/><rect x="8.500" y="8.500" width="7" height="7" rx="1" fill="T" stroke="X"/>'),
    "al_dh": (TEAL, '<path d="M3 4v16M21 4v16"/><rect x="5.500" y="7" width="3.500" height="10" rx=".8" fill="T" stroke="X"/><rect x="10.300" y="7" width="3.500" height="10" rx=".8" fill="T" stroke="X"/><rect x="15" y="7" width="3.500" height="10" rx=".8" fill="T" stroke="X"/>'),
    "al_dv": (TEAL, '<path d="M4 3h16M4 21h16"/><rect x="7" y="5.500" width="10" height="3.500" rx=".8" fill="T" stroke="X"/><rect x="7" y="10.300" width="10" height="3.500" rx=".8" fill="T" stroke="X"/><rect x="7" y="15" width="10" height="3.500" rx=".8" fill="T" stroke="X"/>'),
    "fliph": (BLUE, '<path d="M12 3v18" stroke-dasharray="2.500 2"/><path d="M9.500 6v12H3z" fill="W"/><path d="M14.500 6v12H21z" fill="T" stroke="X"/>'),
    "flipv": (BLUE, '<path d="M3 12h18" stroke-dasharray="2.500 2"/><path d="M6 9.500h12V3z" fill="W"/><path d="M6 14.500h12V21z" fill="T" stroke="X"/>'),
    "front": (ORA, '<rect x="3.500" y="3.500" width="11" height="11" rx="1.500" fill="W"/><rect x="9" y="9" width="11.500" height="11.500" rx="1.500" fill="X" fill-opacity=".55" stroke="X"/>'),
    "back": (ORA, '<rect x="3.500" y="3.500" width="11" height="11" rx="1.500" fill="X" fill-opacity=".55" stroke="X"/><rect x="9" y="9" width="11.500" height="11.500" rx="1.500" fill="P"/>'),
    "group": (BLUE, '<rect x="3" y="3" width="18" height="18" rx="2" stroke="X" stroke-dasharray="3 2"/><rect x="6" y="6.500" width="6.500" height="6.500" rx="1" fill="T"/><circle cx="14.800" cy="14.800" r="3.400" fill="T"/>'),
    "ungroup": (BLUE, '<rect x="2.500" y="3" width="9" height="9" rx="1.500" stroke="X" stroke-dasharray="2.500 1.800"/><rect x="4.800" y="5.300" width="4.500" height="4.500" rx=".8" fill="T"/><rect x="12.500" y="12" width="9" height="9" rx="1.500" stroke="X" stroke-dasharray="2.500 1.800"/><circle cx="17" cy="16.500" r="2.400" fill="T"/>'),
    "compound": (VIO, '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8z" fill="T" fill-rule="evenodd" stroke="X"/>'),
    "release": (VIO, '<circle cx="9" cy="10" r="6.500" fill="T" stroke="X"/><circle cx="17" cy="17" r="3.500" fill="W"/>'),
    "nest": (GRN, '<rect x="3" y="3" width="18" height="18" rx="1.500" fill="W"/><path d="M5 5h7v4H9v5H5zM14 5h5v6h-3zM5 16h6v3H5zM11.500 11.500h3v2.500H19v5h-5.500v-3h-2z" fill="T" stroke="X" stroke-width="1.300"/>'),
    # Sonstige Schaltflächen
    "lang": (TEAL, '<circle cx="12" cy="12" r="9" fill="T" stroke="X"/><path d="M3 12h18M12 3c-6 5.500-6 12.500 0 18M12 3c6 5.500 6 12.500 0 18" stroke="X"/>'),
    "search": (BLUE, '<circle cx="10.500" cy="10.500" r="6.500" fill="T" stroke="X"/><path d="M15.500 15.500L21 21" stroke-width="2.200"/>'),
    "bt": (BLUE, '<path d="M7 7.500l10 9L12 21V3l5 4.500-10 9" stroke="X" stroke-width="1.900"/>'),
    "test": (GRN, '<rect x="3.500" y="3.500" width="17" height="17" rx="1.500" stroke-dasharray="3 2"/><path d="M12 7.500l5 8.500H7z" fill="T" stroke="X"/>'),
    "play": (BLUE, '<circle cx="12" cy="12" r="9" fill="T" stroke="X"/><path d="M10 8l6 4-6 4z" fill="W"/>'),
    "plus": (GRN, '<circle cx="12" cy="12" r="9" fill="T" stroke="X"/><path d="M12 8v8M8 12h8" stroke="X" stroke-width="2"/>'),
    "lock": (ORA, '<rect x="5" y="11" width="14" height="9.500" rx="1.800" fill="T" stroke="X"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
    "unlock": (GRN, '<rect x="5" y="11" width="14" height="9.500" rx="1.800" fill="T" stroke="X"/><path d="M8 11V7.500a4 4 0 0 1 7.700-1.300"/>'),
    "up": (BLUE, '<path d="M12 20V5M6 10.500l6-6 6 6" stroke="X" stroke-width="2.200"/>'),
    "down": (BLUE, '<path d="M12 4v15M6 13.500l6 6 6-6" stroke="X" stroke-width="2.200"/>'),
    "camera": (GRN, '<path d="M3 8.500a1.500 1.500 0 0 1 1.500-1.500H8l1.500-2.500h5L16 7h3.500A1.500 1.500 0 0 1 21 8.500V18a1.500 1.500 0 0 1-1.500 1.500h-15A1.500 1.500 0 0 1 3 18z" fill="W"/><circle cx="12" cy="13" r="3.800" fill="T" stroke="X"/>'),
    "table": (VIO, '<rect x="3" y="4" width="18" height="16" rx="1.500" fill="W"/><path d="M3 9.300h18M3 14.700h18M9 4v16M15 4v16" stroke-width="1.100"/><path d="M9 9.300h6v5.400H9z" fill="T" stroke="X"/>'),
    "font": (VIO, _doc + '<path d="M8.500 18l3-8 3 8M9.600 15.300h3.800" stroke="X"/>'),
    "textpath": (VIO, '<path d="M3 19c3-9 15-9 18 0" stroke="X"/><path d="M9 11l3-8 3 8M10 8.500h4"/>'),
    "folder": (GOLD, '<path d="M3 18.500V6a1 1 0 0 1 1-1h5l2 2.500h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" fill="T" stroke="X"/>'),
    "same": (PINK, '<circle cx="7" cy="8" r="3.500" fill="X" stroke="X"/><circle cx="17" cy="8" r="3.500" fill="W"/><circle cx="12" cy="17" r="3.500" fill="X" stroke="X"/>'),
    "star": (GOLD, '<path d="M12 3l2.700 5.700 6.300.8-4.600 4.300 1.200 6.200L12 17l-5.600 3 1.200-6.200L3 9.500l6.300-.8z" fill="T" stroke="X"/>'),
    # Effekte
    "Versatz": (VIO, '<path d="M12 7l1.600 3.300 3.600.5-2.600 2.500.6 3.600-3.200-1.700-3.200 1.700.6-3.600-2.600-2.500 3.600-.5z" fill="W"/><path d="M12 2.500c1.500 0 1.700.8 3.200 4 3.500.6 6.300.7 6.600 2.200s-1.600 2.700-3.600 4.800c.5 3.600.9 6-.4 6.800s-2.800-.3-5.800-1.800c-3 1.500-4.500 2.600-5.800 1.800s-.9-3.200-.4-6.800c-2-2.100-3.900-3.300-3.600-4.800S5.300 7.100 8.800 6.500c1.500-3.200 1.700-4 3.200-4z" stroke="X"/>'),
    "Schatten": (VIO, '<path d="M4 4h11l5 5v11H9l-5-5z" fill="X" fill-opacity=".5" stroke="X"/><rect x="4" y="4" width="11" height="11" fill="P"/>'),
    "Entgitterlinien": (BLUE, '<rect x="3" y="3" width="18" height="18" stroke="X" stroke-dasharray="3 1.800"/><path d="M3 9h3M18 9h3M3 15h3M18 15h3" stroke="X"/><path d="M8 17l4-10 4 10M9.500 13.500h5" stroke-width="2.200"/>'),
    "Perforation": (RED, '<path d="M4 17C6 5 18 5 20 17" stroke="X" stroke-width="2.200" stroke-dasharray="4 2.600"/><path d="M4 21h16" stroke-width="1.200"/>'),
    "Zierkante": (PINK, '<path d="M4 4q2.700-2 5.300 0t5.300 0 5.400 0q2 2.700 0 5.300t0 5.300 0 5.400q-2.700 2-5.300 0t-5.300 0-5.400 0q-2-2.700 0-5.300t0-5.300 0-5.400z" fill="T" stroke="X"/>'),
    "Ecken runden": (BLUE, '<path d="M4 20V4h16" stroke-dasharray="2 2"/><path d="M4 20v-6A10 10 0 0 1 14 4h6v16z" fill="T" stroke="X"/>'),
    "Vereinfachen": (BLUE, '<path d="M3 9l2-3 2 2 2-3 2 2 2-2 2 3 2-2 4 3" stroke-width="1.200"/><path d="M4 18C9 11 15 12 20 18" stroke="X" stroke-width="2"/><circle cx="4" cy="18" r="1.900" fill="W" stroke="X"/><circle cx="20" cy="18" r="1.900" fill="W" stroke="X"/>'),
    "Glätten": (BLUE, '<path d="M3 8l3-4 3 5 3-5 3 5 3-5 3 4" stroke-width="1.200"/><path d="M3 17c3-5 6-5 9 0s6 5 9 0" stroke="X" stroke-width="2.300"/>'),
    "Warp": (PINK, '<path d="M3 13a14 14 0 0 1 18 0l-2.500 6a9.500 9.500 0 0 0-13 0z" fill="T" stroke="X"/><path d="M9 10.200l1 5.800M15 10.200L14 16M4.300 16a12 12 0 0 1 15.400 0" stroke-width="1.100"/>'),
    "Perspektive": (PINK, '<path d="M7.500 5h9L21 19H3z" fill="T" stroke="X"/><path d="M12 5v14M5.700 11h12.600" stroke-width="1.100"/>'),
    "Skizze": (ORA, '<circle cx="12" cy="12" r="8.500"/><path d="M5.500 14.500l9-9M5.500 18l12.500-12.500M8.500 19.500l11-11M12.500 20l7-7" stroke="X" stroke-width="1.400"/>'),
    "Strass": (TEAL, '<circle cx="12" cy="4.500" r="2" fill="T" stroke="X"/><circle cx="18" cy="8" r="2" fill="T" stroke="X"/><circle cx="18" cy="15" r="2" fill="T" stroke="X"/><circle cx="12" cy="19" r="2" fill="T" stroke="X"/><circle cx="6" cy="15" r="2" fill="T" stroke="X"/><circle cx="6" cy="8" r="2" fill="T" stroke="X"/><path d="M12 9l2.500 2.800L12 15l-2.500-3.200z" fill="W"/>'),
    "Puzzle": (GRN, '<path d="M4 8h4.500a2.200 2.200 0 1 1 4 0H17v4.500a2.200 2.200 0 1 1 0 4V21H4v-4.500a2.200 2.200 0 1 0 0-4z" fill="T" stroke="X" stroke-width="1.700"/>'),
    "Klappkarte": (GRN, '<path d="M3 5l9 3v13l-9-3z" fill="W"/><path d="M21 5l-9 3v13l9-3z" fill="W"/><path d="M12 9.500c-2-2.500-5-.5-3.500 2C9.500 13 12 15 12 15s2.500-2 3.500-3.500c1.500-2.500-1.500-4.500-3.500-2z" fill="X" stroke="X"/>'),
    "Matrixkopie": (TEAL, '<rect x="3.500" y="3.500" width="4.600" height="4.600" rx="1" fill="X" stroke="X"/>' + "".join(f'<rect x="{x}" y="{y}" width="4.600" height="4.600" rx="1" fill="T" stroke="X"/>' for x in (3.5, 9.7, 15.9) for y in (3.5, 9.7, 15.9) if (x, y) != (3.5, 3.5))),
    "Kreiskopie": (TEAL, '<circle cx="12" cy="12" r="7.500" stroke-dasharray="2 2" stroke-width="1.100"/><circle cx="12" cy="4.500" r="2.300" fill="X" stroke="X"/><circle cx="19" cy="10" r="2.300" fill="T" stroke="X"/><circle cx="16.500" cy="18.200" r="2.300" fill="T" stroke="X"/><circle cx="7.500" cy="18.200" r="2.300" fill="T" stroke="X"/><circle cx="5" cy="10" r="2.300" fill="T" stroke="X"/>'),
    "Kopien auf Pfad": (TEAL, '<path d="M3 17C8 3 15 22 21 7" stroke-width="1.200"/><circle cx="4" cy="15" r="2.200" fill="T" stroke="X"/><circle cx="9" cy="10.300" r="2.200" fill="T" stroke="X"/><circle cx="14.500" cy="14" r="2.200" fill="T" stroke="X"/><circle cx="20" cy="9" r="2.200" fill="T" stroke="X"/>'),
    "Spiegelkopie": (TEAL, '<path d="M12 3v18" stroke-dasharray="2.500 2"/><path d="M9.500 5v14H5a2 2 0 0 1-2-2 6 6 0 0 1 3-5 6 6 0 0 1 3.500-7z" fill="W"/><path d="M14.500 5v14H19a2 2 0 0 0 2-2 6 6 0 0 0-3-5 6 6 0 0 0-3.500-7z" fill="T" stroke="X"/>'),
    "Kacheln": (GRN, '<path d="M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z" fill="W" stroke-width="1.200"/><circle cx="12" cy="12" r="6" fill="T" stroke="X"/>'),
    "Serientext": (VIO, '<rect x="3" y="3.500" width="13" height="6" rx="1.200" fill="T" stroke="X"/><rect x="5.500" y="9" width="13" height="6" rx="1.200" fill="P"/><rect x="8" y="14.500" width="13" height="6" rx="1.200" fill="P"/><path d="M12 19v-3l-1.200.9M15.500 17.500h3" stroke="X"/>'),
}
_buttons = []          # (schwacher Verweis, Symbolname) zum Umfärben beim Wechsel hell/dunkel
_dark = False


def svg(name, stroke, accent, paper, size, op=".2"):
    s = I[name][1]
    for a, b in (('"S"', f'"{stroke}"'), ('"T"', f'"{accent}" fill-opacity="{op}"'), ('"X"', f'"{accent}"'), ('"W"', f'"{paper}" fill-opacity="{1 if paper != "#ffffff" or accent != "#ffffff" else .12}"'), ('"P"', f'"{paper}"')):
        s = s.replace(a, b)
    r = QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">{s}</svg>'.encode()))
    p = QPixmap(size, size)
    p.fill(Qt.GlobalColor.transparent)
    q = QPainter(p)
    r.render(q)
    q.end()
    return p


def icon(name, dark=None):
    dark = _dark if dark is None else dark
    a = I[name][0]
    i = QIcon()
    for z in (24, 32, 48, 72, 96):
        i.addPixmap(svg(name, "#dbe3ea" if dark else "#3b4754", _light(a) if dark else a, "#2b323a" if dark else "#ffffff", z))
        i.addPixmap(svg(name, "#6b7681" if dark else "#b3bcc5", "#6b7681" if dark else "#b3bcc5", "#262c33" if dark else "#fafbfc", z, ".1"), QIcon.Mode.Disabled)
    return i


def _light(c):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(v + (255 - v) * .32) for v in (r, g, b))


def bind(b, name):
    """Symbol setzen und beim Wechsel des Aussehens mitfärben."""
    b.setIcon(icon(name))
    b._icon = name
    _buttons.append((weakref.ref(b), name))


def retheme(dark):
    global _dark
    _dark = dark
    alive = []
    for r, n in _buttons:
        b = r()
        if b is not None:
            try:
                b.setIcon(icon(n))
                alive.append((r, n))
            except RuntimeError:       # Qt hat das Element schon gelöscht
                pass
    _buttons[:] = alive


def shape_icon(kind, dark=None):
    """Symbol einer Flexform aus ihrer echten Geometrie."""
    from PyQt6.QtGui import QColor, QPen
    from .effects import flex_subs
    from .text import to_qpath
    dark = _dark if dark is None else dark
    p = QPixmap(72, 72)
    p.fill(Qt.GlobalColor.transparent)
    q = QPainter(p)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(_light(VIO) if dark else VIO)
    q.setPen(QPen(c, 4))
    f = QColor(c)
    f.setAlpha(46)
    if kind != "Spirale":
        q.setBrush(f)
    flat = {"Pfeil": .62, "Banner": .5, "Anhänger": .55, "Wolke": .68, "Sprechblase": .85, "Rechteck": .72, "Ellipse": .75}.get(kind, 1)
    q.drawPath(to_qpath(flex_subs(kind, {}, (8, 8 + 28 * (1 - flat), 56, 56 * flat))))
    q.end()
    return QIcon(p)
