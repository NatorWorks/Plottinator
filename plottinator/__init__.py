"""Plottinator – freies Gestaltungs- und Schneideprogramm für Schneideplotter."""
import os
import sys

__version__ = "1.0.1"
APP = "Plottinator"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "vendor"))

import sys

if sys.platform == "win32":
    from . import windows
    windows.paths()
