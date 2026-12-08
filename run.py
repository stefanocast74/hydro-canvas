# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
Avvio di Hydro-Canvas da IDLE (F5) o PyCharm.

Aggiunge la cartella di questo file a sys.path (così palette.py,
theme.py, resources.py ecc. si trovano da qualunque working directory)
e controlla che PySide6 sia installato prima di lanciare il programma.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    import PySide6  # noqa: F401
except ImportError:
    sys.exit("PySide6 is not installed for this Python interpreter.\n"
             "Install it with:  pip install PySide6\n"
             f"(interpreter in use: {sys.executable})")

runpy.run_path(os.path.join(HERE, "hydraulic_canvas.py"), run_name="__main__")
