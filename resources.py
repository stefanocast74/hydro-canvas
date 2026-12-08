# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

import base64
from PySide6.QtGui import QIcon, QPixmap, QFont
from PySide6.QtCore import QByteArray
from palette import PALETTE as _P

def _svg_icon(svg: str) -> QIcon:
    """Converte una stringa SVG in QIcon utilizzabile da PyQt6."""
    data = QByteArray(svg.strip().encode("utf-8"))
    px = QPixmap()
    px.loadFromData(data, "SVG")
    return QIcon(px)

_ICON_ANNOTATION = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#1f6feb" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="2" y="3" width="14" height="11" rx="2"/>
  <line x1="5.5" y1="7" x2="12.5" y2="7"/>
  <line x1="5.5" y1="10.5" x2="10" y2="10.5"/>
  <polyline points="13 15 18.5 20"/>
  <circle cx="20" cy="21" r="1.6" fill="#1f6feb"/>
</svg>"""

_ICON_COPY = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#1f6feb" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="8" y="8" width="12" height="13" rx="2"/>
  <path d="M4 16V5a2 2 0 0 1 2-2h9"/>
</svg>"""

_ICON_DUPLICATE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#1f6feb" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="3" y="3" width="11" height="11" rx="2"/>
  <rect x="10" y="10" width="11" height="11" rx="2"/>
  <line x1="15.5" y1="12.5" x2="15.5" y2="18.5"/>
  <line x1="12.5" y1="15.5" x2="18.5" y2="15.5"/>
</svg>"""

_ICON_PASTE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#1f6feb" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <path d="M8 4H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2v-2"/>
  <rect x="9" y="2" width="6" height="4" rx="1"/>
  <rect x="12" y="10" width="9" height="9" rx="2"/>
</svg>"""

_ICON_AIRTANK = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <rect x="9" y="3"  width="14" height="14" fill="white"   stroke="none"/>
  <rect x="9" y="17" width="14" height="10" fill="#AED6F1" stroke="none"/>
  <rect x="9" y="3" width="14" height="24" rx="7" fill="none" stroke="#000000"/>
  <line x1="9" y1="17" x2="23" y2="17" stroke="#000000"/>
  <circle cx="16" cy="10" r="2.5" fill="none" stroke="#000000" stroke-width="1.2"/>
  <line x1="16" y1="27" x2="16" y2="30" stroke="#000000"/>
</svg>"""

_ICON_PRV = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="none" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="14,14 7,26 21,26" fill="#f5b07e"/>
  <line x1="7"  y1="26" x2="21" y2="26"/>
  <polygon points="14,14 26,7 26,21" fill="#f5b07e"/>
  <line x1="26" y1="7"  x2="26" y2="21"/>
  <polyline points="14,14 11,10 17,7 11,4 14,2"/>
  <line x1="14" y1="26" x2="14" y2="30"/>
</svg>"""

_ICON_EXPORT = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
  <polyline points="7 10 12 15 17 10"/>
  <line x1="12" y1="15" x2="12" y2="3"/>
</svg>"""

_ICON_PAUSE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#f0c040" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="6" y="4" width="4" height="16" rx="1"/>
  <rect x="14" y="4" width="4" height="16" rx="1"/>
</svg>"""

_ICON_RESUME = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#4caf50" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="5 3 19 12 5 21 5 3"/>
</svg>"""

_ICON_STOP = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#e74c3c" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="4" y="4" width="16" height="16" rx="2"/>
</svg>"""

_ICON_ACCEPT = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#daf5db" stroke="#1A7A3C" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <polyline points="7 12 10.5 15.5 17 9"/>
</svg>"""

_ICON_CLOSE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffe4e3" stroke="#A93226" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="8" y1="8" x2="16" y2="16"/>
  <line x1="16" y1="8" x2="8" y2="16"/>
</svg>"""

_ICON_TANK = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <rect x="6" y="6"  width="20" height="10" fill="white"   stroke="none"/>
  <rect x="6" y="16" width="20" height="10" fill="#AED6F1" stroke="none"/>
  <rect x="6" y="6"  width="20" height="20" rx="1" fill="none" stroke="#000000"/>
  <line x1="6" y1="16" x2="26" y2="16" stroke="#000000"/>
</svg>"""

_ICON_VALVE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="#31ff2e" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="6,8 16,16 6,24" />
  <polygon points="26,8 16,16 26,24" />
  <line x1="6"  y1="8"  x2="6"  y2="24"/>
  <line x1="26" y1="8"  x2="26" y2="24"/>
</svg>"""

_ICON_CHECKVALVE_2 = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="none" stroke="#000000" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
  <rect x="0" y="0" width="32" height="32" fill="#ffffff" stroke="none"/>
  <line x1="7" y1="8" x2="7" y2="22"/>
  <line x1="25" y1="8" x2="25" y2="22"/>
  <line x1="7" y1="8" x2="17.62" y2="18.66"/>
  <polygon points="21.00,23.00 14.05,20.17 19.97,15.57" fill="#000000" stroke="none"/>
</svg>"""


_ICON_CHECKVALVE = """<svg xmlns="http://www.w3.org/2000/svg"
    width="32" height="32" viewBox="0 0 32 32"
    fill="none"
    stroke="#000000"
    stroke-width="2.4"
    stroke-linecap="square"
    stroke-linejoin="miter">

    <rect width="32" height="32" fill="#ffffff" stroke="none"/>

    <g transform="translate(4 4) scale(0.75)">

        <line x1="4"  y1="4" x2="4"  y2="28"/>
        <line x1="28" y1="4" x2="28" y2="28"/>

        <line x1="6" y1="6" x2="22.2" y2="22.2"/>

        <polygon points="
            25.5,20.5
            25.5,25.5
            20.5,25.5"
            fill="#000000"
            stroke="none"/>

    </g>

</svg>"""


_ICON_TURBINE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  stroke="#000000" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="16" cy="16" r="11" fill="white" stroke="#000000"/>
  <g fill="#AED6F1" stroke="#000000" stroke-width="1">
    <path d="M16,16 C13,11 15,6 19,7 C18,11 17,14 16,16 Z" transform="rotate(0   16 16)"/>
    <path d="M16,16 C13,11 15,6 19,7 C18,11 17,14 16,16 Z" transform="rotate(72  16 16)"/>
    <path d="M16,16 C13,11 15,6 19,7 C18,11 17,14 16,16 Z" transform="rotate(144 16 16)"/>
    <path d="M16,16 C13,11 15,6 19,7 C18,11 17,14 16,16 Z" transform="rotate(216 16 16)"/>
    <path d="M16,16 C13,11 15,6 19,7 C18,11 17,14 16,16 Z" transform="rotate(288 16 16)"/>
  </g>
  <circle cx="16" cy="16" r="3" fill="#5d6d7e" stroke="#000000" stroke-width="1"/>
</svg>"""

_ICON_JUNCTION = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="white" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="16" cy="16" r="6"/>
</svg>"""

_ICON_PUMP = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="#fcff2e" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="16" cy="16" r="10"/>
  <polygon points="12,11 12,21 23,16" stroke="none" fill="#000000"/>
</svg>"""

_ICON_PUMPSIMP = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="#2effe3" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="16" cy="16" r="10"/>
  <polygon points="12,11 12,21 23,16" stroke="none" fill="#000000"/>
</svg>"""

_ICON_SURTANK = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <rect x="11" y="4"  width="10" height="9"  fill="white"   stroke="none"/>
  <rect x="11" y="13" width="10" height="13" fill="#AED6F1" stroke="none"/>
  <rect x="11" y="4"  width="10" height="22" rx="1" fill="none" stroke="#000000"/>
  <line x1="11" y1="13" x2="21" y2="13" stroke="#000000"/>
  <line x1="16" y1="26" x2="16" y2="30" stroke="#000000"/>
</svg>"""

_ICON_NEW_FILE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#cdf7f7" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
  <polyline points="14 2 14 8 20 8"/>
  <line x1="12" y1="11" x2="12" y2="17"/>
  <line x1="9" y1="14" x2="15" y2="14"/>
</svg>"""

_ICON_SAVE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>
  <polyline points="17 21 17 13 7 13 7 21"/>
  <polyline points="7 3 7 8 15 8"/>
</svg>"""

_ICON_SAVE_AS = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"
  fill="none" stroke="#5F5E5A" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <path d="M18 28H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h11l5 5v9"/>
  <polyline points="19 28 19 20 10 20 10 28"/>
  <polyline points="10 4 10 10 16 10"/>
  <line x1="28" y1="18" x2="28" y2="28"/>
  <polyline points="22 25 28 30 32 25"/>
</svg>"""

_ICON_OPEN_FOLDER_OLD = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#edd68c" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
  <line x1="12" y1="11" x2="12" y2="17"/>
  <line x1="9" y1="14" x2="15" y2="14"/>
</svg>"""

_ICON_OPEN_FOLDER = """<?xml version="1.0" encoding="UTF-8"?>
<svg width="32" height="32" fill="#edd68c" stroke="#000000" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" version="1.1" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
 <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
 <path d="m13.712 2.6054h5.7223l2.6227 2.173v10.174h-8.345z" fill="#d7eef4" stroke-width="1.8"/>
 <path d="m19.502 2.7593v2.2h2.2" fill="none"/>
 <path d="M2 12h20v7a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z"/>
</svg>"""

_ICON_APP = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24"
  fill="#a1c6c9" stroke="#0f83d6" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 2 C12 2 5 10 5 15 a7 7 0 0 0 14 0 C19 10 12 2 12 2z"/>
</svg>"""

_ICON_OK = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#daf5db" stroke="#1A7A3C" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <polyline points="7 12 10.5 15.5 17 9"/>
</svg>"""

_ICON_CLOSE = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffe4e3" stroke="#A93226" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="8" y1="8" x2="16" y2="16"/>
  <line x1="16" y1="8" x2="8" y2="16"/>
</svg>"""

_ICON_JOIN_NODES = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="5" cy="5" r="2.5"/>
  <circle cx="19" cy="5" r="2.5"/>
  <circle cx="12" cy="19" r="2.5"/>
  <line x1="7" y1="6.5" x2="12" y2="16.5"/>
  <line x1="17" y1="6.5" x2="12" y2="16.5"/>
  <line x1="7.2" y1="5" x2="16.8" y2="5"/>
</svg>"""

_ICON_INFO = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="white" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="12" y1="8" x2="12" y2="8.5"/>
  <line x1="12" y1="11" x2="12" y2="17"/>
</svg>"""

_ICON_PLAY = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="red" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="5 3 19 12 5 21 5 3"/>
</svg>"""

_ICON_MANUAL = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 5.5 C10.2 4.2 7.5 3.6 4.5 4 V17.5 C7.5 17.1 10.2 17.7 12 19" fill="#ffffff"/>
  <path d="M12 5.5 C13.8 4.2 16.5 3.6 19.5 4 V17.5 C16.5 17.1 13.8 17.7 12 19" fill="#ffffff"/>
  <line x1="12" y1="5.5" x2="12" y2="19"/>
  <line x1="6.3" y1="7.4" x2="10" y2="7" stroke-width="0.9"/>
  <line x1="6.3" y1="10" x2="10" y2="9.7" stroke-width="0.9"/>
  <line x1="6.3" y1="12.6" x2="9.4" y2="12.3" stroke-width="0.9"/>
  <line x1="14" y1="7" x2="17.7" y2="7.4" stroke-width="0.9"/>
  <line x1="14" y1="9.7" x2="17.7" y2="10" stroke-width="0.9"/>
  <line x1="14.6" y1="12.3" x2="17.7" y2="12.6" stroke-width="0.9"/>
</svg>"""

_ICON_INIT = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="white" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="5 3 19 12 5 21 5 3"/>
</svg>"""

# ── SVG Icons (16×16, stroke-based, colore neutro) ──────────────────
_ICON_CLOCK = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#160c7d" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="9"/>
  <polyline points="12 7 12 12 15.5 14"/>
  <polyline points="16.5 3.5 18.5 5.5"/>
</svg>"""

_ICON_MESH = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <rect x="3" y="3" width="18" height="18" rx="2"/>
  <line x1="3"  y1="9"  x2="21" y2="9"/>
  <line x1="3"  y1="15" x2="21" y2="15"/>
  <line x1="9"  y1="3"  x2="9"  y2="21"/>
  <line x1="15" y1="3"  x2="15" y2="21"/>
</svg>"""

_ICON_DROP = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"
  fill="#b1e6e4" stroke="#0f83d6" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 2 C12 2 5 10 5 15 a7 7 0 0 0 14 0 C19 10 12 2 12 2z"/>
</svg>"""

_ICON_CHART = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"
  fill="none" stroke="#20b809" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="3 17 9 11 13 15 21 7"/>
  <polyline points="14 7 21 7 21 14"/>
</svg>"""

_ICON_CURVE = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"
  fill="none" stroke="#5dade2" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="3 20 21 20" stroke="#888888" stroke-width="1.4"/>
  <polyline points="3 20 3 3" stroke="#888888" stroke-width="1.4"/>
  <path d="M4 6 C 8 6, 10 20, 20 8"/>
</svg>"""

_ICON_RESULTS_HGL = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="white" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="2" y="4" width="20" height="14" rx="2"/>
  <line x1="2" y1="8" x2="22" y2="8"/>
  <line x1="8" y1="21" x2="16" y2="21"/>
  <line x1="12" y1="18" x2="12" y2="21"/>
  <rect x="5"  y="13" width="2.6" height="4" fill="#2980B9" stroke="none"/>
  <rect x="9"  y="10" width="2.6" height="7" fill="#2980B9" stroke="none"/>
  <rect x="13" y="12" width="2.6" height="5" fill="#2980B9" stroke="none"/>
  <rect x="17" y="9"  width="2.6" height="8" fill="#2980B9" stroke="none"/>
</svg>"""


_ICON_TERMINAL = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"
  fill="none" stroke="#d60f1c" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="4 17 10 11 4 5"/>
  <line x1="12" y1="19" x2="20" y2="19"/>
</svg>"""

_ICON_PLOT_PIPE = """<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" viewBox="0 0 24 24"
  fill="#afe3b1" stroke="currentColor" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="3" y="12" width="4" height="8"/><rect x="10" y="8" width="4" height="12"/>
  <rect x="17" y="4" width="4" height="16"/>
</svg>"""

_ICON_PLOT_NODE = """<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" viewBox="0 0 24 24"
  fill="#afe3b1" stroke="currentColor" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="5" cy="18" r="2"/><circle cx="10" cy="11" r="2"/>
  <circle cx="17" cy="6" r="2"/><circle cx="21" cy="14" r="2"/>
  <polyline points="5 16 10 13 17 8 21 14"/>
</svg>"""

_ICON_CLEAR = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#A93226" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <path d="M3 6h18"/>
  <path d="M8 6V4h8v2"/>
  <path d="M19 6l-1 14H6L5 6"/>
  <line x1="10" y1="11" x2="10" y2="17"/>
  <line x1="14" y1="11" x2="14" y2="17"/>
</svg>"""

_ICON_RESULTS = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="white" stroke="#000000" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round">
  <rect x="2" y="4" width="20" height="14" rx="2"/>
  <line x1="2" y1="8" x2="22" y2="8"/>
  <line x1="8" y1="21" x2="16" y2="21"/>
  <line x1="12" y1="18" x2="12" y2="21"/>
  <polyline points="6 15 9 12 13 14 18 10" stroke="red" stroke-width="2.0"/>
</svg>"""

# ── Nuove icone per ResultsWindowHGL (Reset / Up / Down / Remove) ────
# Play/Pause/Clear riusano rispettivamente _ICON_RESUME, _ICON_PAUSE,
# _ICON_CLEAR già definite sopra — nessun duplicato necessario per quelle.
 
_ICON_RESET = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#5d6d7e" stroke="#000000" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
  <line x1="6" y1="4" x2="6" y2="20"/>
  <polygon points="20 5 9 12 20 19 20 5"/>
</svg>"""
 
_ICON_UP = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="6 15 12 9 18 15"/>
</svg>"""
 
_ICON_DOWN = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="none" stroke="#000000" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="6 9 12 15 18 9"/>
</svg>"""
 
_ICON_REMOVE_ITEM = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffe4e3" stroke="#A93226" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="7" y1="12" x2="17" y2="12"/>
</svg>"""

_ICON_ADD_ROW = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="12" y1="7" x2="12" y2="17"/>
  <line x1="7" y1="12" x2="17" y2="12"/>
</svg>"""

_ICON_REMOVE_ROW = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"
  fill="#ffffff" stroke="#000000" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="7" y1="12" x2="17" y2="12"/>
</svg>"""

# Chevron sottili per spin box e combo box (stile River Slate).
# Usati dal QSS globale di theme.py: il QSS vuole un file, quindi
# theme.py li scrive in una cartella temporanea all'avvio.
_ICON_CHEVRON_UP = """<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><polyline points="2,7 5,4 8,7" fill="none" stroke="#647784" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
_ICON_CHEVRON_DOWN = """<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><polyline points="2,3 5,6 8,3" fill="none" stroke="#647784" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>"""

# ─────────────────────────────────────────────────────────────────
#  Check valve — curve caratteristiche dinamiche (Thorley/Provoost/Koetzier)
# ─────────────────────────────────────────────────────────────────
#  Fonti (citate per l'utente in help/content/checkvalve.md e
#  help/content/manual/references.md):
#    - A. R. D. Thorley, Fluid Transients in Pipeline Systems, 2nd ed.,
#      Professional Engineering Publishing, 2004 (metodo e assi adimensionali);
#    - S. Lang, J. Schreuder, D. Witte, M. Dudley, "A Review of Check Valves
#      in Unsteady Flow: Behavior, Analysis, and Design", ASME PVP2024-122657
#      (solo teoria; nessuna curva o dato ripreso dal paper).
#  I coefficienti a, b sono fit propri su punti digitalizzati (vedi
#  CHECK_VALVE_RAW_POINTS), digitalizzati da Thorley (2004), Fig. 3.91.
#  "(weak)"/"(strong)" = stessa valvola con molla di chiusura debole/forte.
#
#  Assi adimensionali (Thorley, eq. 3.90-3.91):
#     X = (dv/dt) * D / vo^2      — decelerazione adimensionale
#     Y = vR,close / vo           — velocità di inversione adim. alla chiusura
#  Fit forzato per l'origine:  Y = a * X^b
#  (vedi discussione — fit scelto perché batte sempre il lineare per-origine
#  sulle famiglie disponibili; b<1 = concava, b>1 = convessa)
#
#  NOTA: nessun clip su Y. Un tempo esisteva CHECK_VALVE_Y_MAX (=1.0) come rete
#  di sicurezza numerica; è stato rimosso perché scegliere il valore di clip è
#  poco intuitivo e ne condiziona pesantemente il risultato. La curva Y = a*X^b
#  viene usata nuda, estrapolando liberamente, sia nel preview grafico sia
#  nell'automa di chiusura (common_methods.checkvalve_thorley_threshold).

CHECK_VALVE_FAMILIES = [
    "Swing", "Ball", "Split Disc (weak)", "Split Disc (strong)", "Nozzle (weak)", "Nozzle (strong)",
]

# Coefficienti del fit power-law per famiglia (Y = a * X^b, forzato per l'origine)
CHECK_VALVE_DYN_CHAR = {
    "Swing":         {"a": 3.2239, "b": 0.7585},
    "Ball":          {"a": 1.3892, "b": 0.7246},
    "Split Disc (weak)":  {"a": 1.1359, "b": 0.9122},
    "Split Disc (strong)":  {"a": 0.7730, "b": 1.2306},
    "Nozzle (weak)":      {"a": 0.3153, "b": 1.4750},
    "Nozzle (strong)":      {"a": 0.0969, "b": 1.3539},
}

# Punti digitalizzati grezzi (outlier di Split Disc (weak) già rimosso) — tenuti
# per un futuro pulsante "Plot" che sovrapponga dati + fit, non usati dalla BC.
CHECK_VALVE_RAW_POINTS = {
    "Swing": [
        (0.0066, 0.05117), (0.02649, 0.3218), (0.08025, 0.56568),
        (0.12442, 0.69547), (0.18949, 0.82062), (0.25989, 0.92375),
    ],
    "Ball": [
        (0.01595, 0.04081), (0.02687, 0.12121), (0.04304, 0.17519),
        (0.06938, 0.26566), (0.12037, 0.34852), (0.18481, 0.43707),
        (0.26254, 0.52255), (0.35161, 0.60203), (0.40767, 0.64676),
        (0.50235, 0.72032),
    ],
    "Split Disc (weak)": [
        (0.01568, 0.02471), (0.0529, 0.08284), (0.10161, 0.14376),
        (0.1522, 0.2032), (0.19486, 0.24516),
    ],
    "Split Disc (strong)": [
        (0.02112, 0.00854), (0.05939, 0.01687), (0.11713, 0.04841),
        (0.1597, 0.08451), (0.20595, 0.11325), (0.24655, 0.14645),
        (0.29694, 0.19418),
    ],
    "Nozzle (weak)": [
        (0.23705, 0.03675), (0.33848, 0.05899), (0.46705, 0.10727),
        (0.56494, 0.14565), (0.68586, 0.19255), (0.81062, 0.24087),
        (0.94493, 0.29054), (1.07347, 0.33735), (1.17892, 0.37126),
    ],
    "Nozzle (strong)": [
        (0.21382, 0.01653), (0.36837, 0.0235), (0.5001, 0.03367),
        (0.6089, 0.04118), (0.70063, 0.05329), (0.80381, 0.06672),
        (0.93364, 0.07691), (1.09812, 0.1072), (1.23966, 0.13336),
        (1.36777, 0.15528), (1.50163, 0.1786), (1.64909, 0.21641),
        (1.75817, 0.24002),
    ],
}

# X massimo coperto dai dati misurati, per famiglia (derivato dai raw points:
# unica sorgente). Il fit power-law Y = a·X^b è attendibile solo ENTRO questo
# range; oltre, l'automa di chiusura e il preview NON estrapolano X, ma lo
# clippano a questo valore (la soglia Ur si congela al suo ultimo valore
# attendibile invece di crescere illimitatamente in estrapolazione). Vedi
# discussione: senza clip, per famiglie ripide Ur diventa fisicamente
# irraggiungibile e il disco di fatto non chiude mai sul reverse.
CHECK_VALVE_X_MAX = {
    fam: max(p[0] for p in pts)
    for fam, pts in CHECK_VALVE_RAW_POINTS.items()
}

# Famiglia "Custom" (curva definita dall'utente, senza dati misurati): non
# esiste un X_max derivabile, si usa questo cap globale fisso. Scelto ~ al più
# ampio range misurato tra le famiglie reali (Nozzle (strong), X≈1.76): oltre non
# abbiamo mai osservato dati di check valve su cui basare un fit power-law.
CHECK_VALVE_X_MAX_CUSTOM = 1.8


# ── Stili QSS di menu e tab — colori dalla palette River Slate ─────────
# Paddings, margini e raggi sono quelli originali: cambiano solo i colori
# (e, per i tab, il disegno: piatti con sottolineatura invece che a pillola).
Qmenu_style = f"""
QMenu {{
    background-color: {_P['surface']};
    border: 1px solid {_P['line']};
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 30px 6px 24px;
    border: 1px solid transparent;
    color: {_P['ink']};
}}

QMenu::item:selected {{
    background-color: {_P['info_bg']};
    color: {_P['accent']};
}}

QMenu::item:disabled {{
    color: {_P['muted']};
}}

QMenu::separator {{
    height: 1px;
    background: {_P['line']};
    margin: 4px 8px;
}}
"""

TAB_STYLE = f"""
    QTabWidget::pane {{
        border: 2px solid {_P['line']};
        border-radius: 4px;
        background: {_P['surface']};
        top: -1px;
    }}
    QTabBar::tab {{
        background: transparent;
        border: 2px solid transparent;
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 6px 18px;
        margin-right: 2px;
        color: {_P['muted']};
        min-width: 90px;
    }}
    QTabBar::tab:selected {{
        color: {_P['accent']};
        border-bottom: 2px solid {_P['accent']};
    }}
    QTabBar::tab:hover:!selected {{
        color: {_P['ink']};
    }}
"""

# Tab piatti: solo testo, il selezionato in accento con sottolineatura di
# 2 px. Altezza identica al vecchio stile a pillola: 6 px sopra + 4 px
# sotto + 2 px di sottolineatura = 6 + 6 di prima.
TAB_STYLE_2 = f"""
    QTabWidget::pane {{
        border: 1px solid {_P['line']};
        border-radius: 6px;
        background: {_P['surface']};
        margin-top: 4px;
    }}

    QTabBar {{
        alignment: left;
    }}

     QTabWidget::tab-bar {{
        left: 25px;
    }}

    QTabBar::tab {{
        background: transparent;
        border: none;
        border-bottom: 2px solid transparent;
        padding: 6px 18px 4px 18px;
        margin-right: 6px;
        color: {_P['muted']};
    }}

    QTabBar::tab:selected {{
        color: {_P['accent']};
        border-bottom: 2px solid {_P['accent']};
    }}

    QTabBar::tab:hover:!selected {{
        color: {_P['ink']};
    }}

    /* pagine dei tab bianche come il pane (card) */
    QTabWidget QScrollArea,
    QTabWidget QScrollArea > QWidget > QWidget {{
        background: {_P['surface']};
    }}
    """

MENU_STYLE = f"""
    QMenu {{
        background-color: {_P['surface']};
        border: 1px solid {_P['line']};
        border-radius: 6px;
        padding: 4px;
    }}
    QMenu::item {{
        color: {_P['ink']};
        padding: 6px 24px 6px 8px;
        border-radius: 4px;
        font-size: 9pt;
    }}
    QMenu::item:selected {{
        background-color: {_P['info_bg']};
        color: {_P['accent']};
    }}
    QMenu::item:disabled {{
        color: {_P['muted']};
    }}
    QMenu::separator {{
        height: 1px;
        background-color: {_P['line']};
        margin: 4px 8px;
    }}
    QMenu::icon {{
        padding-left: 6px;
    }}
"""
