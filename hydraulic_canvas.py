# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
hydraulic_canvas.py
-------------------
Prototipo grafico per network idraulico.

Nodi supportati:
  - WaterTank  : serbatoio (max_in=∞, max_out=∞)
  - Junction   : giunzione (max_in=∞, max_out=∞)
  - Valve      : valvola   (max_in=1,  max_out=1)
  - Pump       : pompa     (max_in=1,  max_out=1)
  - SurgeTank  : surgeTank (max_in=1,  max_out=1)
  - PRV Valve  : valvola   (max_in=1,  max_out=1)
  - AirTank    : airTank   (max_in=1,  max_out=1)

Le icone dei nodi sono SVG inline definiti in resources.py.
Ogni nodo traccia separatamente pipes_in e pipes_out.
Il pipe va da node_a (origine) a node_b (destinazione).

Come si usa:
  - Right-click su canvas vuoto  → context menu → aggiungi nodo
  - Drag nodo                    → il nodo si sposta, i pipes seguono
  - Double-click su nodo         → dialog proprietà
  - Right-click su nodo          → Collega a… / Elimina nodo
  - Right-click su pipe          → Elimina pipe
  - Toolbar "Collega per ID"     → inserisci ID nodo A e ID nodo B
  - Tasto destro in conn. mode   → annulla connessione
  - Double-click su pipe         → dialog proprietà pipe

Dipendenze: vedi requirements.txt
"""

from dataclasses import dataclass
from resources import _svg_icon
import theme
from palette import PALETTE as P
from resources import (_ICON_CLOCK, _ICON_DROP, _ICON_CHART, _ICON_PLOT_NODE, 
                       _ICON_PLOT_PIPE, _ICON_TERMINAL, _ICON_APP, _ICON_SURTANK,
                       _ICON_CLOSE, _ICON_OK, _ICON_NEW_FILE, _ICON_OPEN_FOLDER, 
                       _ICON_SAVE, _ICON_INFO, _ICON_JOIN_NODES, _ICON_PLAY,
                       _ICON_INIT, _ICON_SAVE_AS, _ICON_CLEAR, _ICON_MESH,
                       _ICON_JUNCTION, _ICON_PUMP, _ICON_PUMPSIMP, _ICON_TANK, _ICON_VALVE,
                       _ICON_CHECKVALVE, CHECK_VALVE_FAMILIES,
                       CHECK_VALVE_DYN_CHAR,
                       _ICON_TURBINE, Qmenu_style, TAB_STYLE, TAB_STYLE_2, 
                       _ICON_RESULTS, _ICON_PRV, MENU_STYLE, _ICON_AIRTANK,
                       _ICON_RESULTS_HGL, _ICON_ADD_ROW, _ICON_REMOVE_ROW,
                       _ICON_MANUAL, _ICON_CURVE, _ICON_ANNOTATION,
                       _ICON_COPY, _ICON_DUPLICATE, _ICON_PASTE
                       )
import sys
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsScene, QGraphicsView,
    QGraphicsItem, QGraphicsPixmapItem, QGraphicsLineItem,
    QGraphicsTextItem, QMenu, QDialog, QFormLayout,
    QLineEdit, QDialogButtonBox, QVBoxLayout, QSplitter,
    QSpinBox, QMessageBox, QToolBar, QLabel, QWidget,
    QPushButton, QHBoxLayout, QComboBox, QTableWidget,
    QTableWidgetItem, QRadioButton, QCheckBox, QFileDialog,
    QProgressBar, QGroupBox, QTextBrowser, QSizePolicy,
    QScrollArea, QFrame, QHBoxLayout, QTabWidget,
    QHeaderView, QButtonGroup, QSplashScreen,
    QListWidget, QListWidgetItem, QToolButton,
)
from PySide6.QtCore import Qt, QPointF, QLineF, QRectF, Signal, QTimer, QSize, QByteArray, QThread, QEventLoop, QSettings, QLocale, QUrl
from PySide6.QtGui import (
    QPen, QBrush, QColor, QFont, QPainter, QFontMetrics,
    QPixmap, QIcon, QDoubleValidator, QIntValidator,
    QGuiApplication, QTextCursor, QImage, QTextDocument,
    # Qt6: QAction e QShortcut sono migrate da QtWidgets a QtGui.
    QAction,
)
from PySide6.QtSvg import QSvgRenderer
from splash_screen import AnimatedSplash
import math, json, time, copy
#import matplotlib.pyplot as plt
import numpy as np
# PySide6: fissa esplicitamente il binding di pyqtgraph. Senza questo
# pyqtgraph fa auto-detect e potrebbe agganciarsi a un altro binding se
# presente nell'ambiente. Va impostato PRIMA dell'import di pyqtgraph.
import os as _os_pgcfg
_os_pgcfg.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
import pyqtgraph as pg
from math import log10, floor
from sim_worker import SimulationParams, SimulationWorker, SimulationDialog, SimMode
from common_methods import valve_opening, suter_curves, turbine_xlsx_quick_check, validate_turbine_curve_file
from special_widgets import StrokeLawTable, AreaLawTable
from results_window import ResultsWindow
from results_window_hgl import ResultsWindowHGL   # nuovo file separato
from curve_preview import show_node_curve
from valve_presets import (VALVE_CV_PRESETS, VALVE_PRESET_CUSTOM,
                           cv_poly_string, preset_description, match_preset)
import openpyxl
import pandas as pd
from scipy.interpolate import RegularGridInterpolator

# ─────────────────────────────────────────────
#  Percorso assets SVG
#  Cerca prima accanto allo script, poi nella cwd
# ─────────────────────────────────────────────
def _assets_dir() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(base, "assets")
    if os.path.isdir(candidate):
        return candidate
    return os.path.join(os.getcwd(), "assets")

def _app_dir() -> str:
    """
    Cartella in cui risiede l'applicazione. Usata come cartella iniziale
    dei dialog Open/Save al primo avvio (poi subentra l'ultima usata).
    - eseguita come script: cartella di questo file .py
    - congelata (PyInstaller & co.): cartella dell'eseguibile, perche'
      __file__ punterebbe alla cartella temporanea di estrazione
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _help_dir() -> str:
    """
    Percorso della cartella dei contenuti di help (Markdown), stesso
    criterio di ricerca di _assets_dir(): prima accanto allo script,
    poi nella cwd. Un file mancante non è un errore bloccante — chi
    chiama gestisce il caso "no help available" a valle.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(base, "help", "content")
    if os.path.isdir(candidate):
        return candidate
    return os.path.join(os.getcwd(), "help", "content")


def _load_splash_pixmap(filename: str = "splashscreen.svg",
                         max_size: QSize = QSize(640, 400)) -> QPixmap | None:
    """
    Cerca filename prima accanto allo script, poi in assets/, poi
    nella cwd (stesso criterio di _assets_dir()). Restituisce None se
    non lo trova o se il file non è un SVG valido — in quel caso lo
    splash va semplicemente saltato, non è un errore bloccante.

    max_size è un box di contenimento, non la dimensione finale: le
    proporzioni native dell'SVG vengono preservate (Qt.KeepAspectRatio)
    per evitare lo stiramento — il pixmap risultante può quindi essere
    più piccolo di max_size su un lato.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base, filename),
        os.path.join(_assets_dir(), filename),
        os.path.join(os.getcwd(), filename),
    ]
    path = next((c for c in candidates if os.path.isfile(c)), None)
    if path is None:
        return None

    renderer = QSvgRenderer(path)
    if not renderer.isValid():
        return None

    native = renderer.defaultSize()   # dimensioni intrinseche dell'SVG
    #print(f"[SPLASH] path={path}")
    #print(f"[SPLASH] renderer.defaultSize()={native.width()}x{native.height()}")
    #print(f"[SPLASH] renderer.viewBoxF()={renderer.viewBoxF()}")
    if native.width() > 0 and native.height() > 0:
        target_size = native.scaled(max_size, Qt.KeepAspectRatio)
    else:
        target_size = max_size   # SVG senza width/height/viewBox espliciti: fallback
    #print(f"[SPLASH] target_size={target_size.width()}x{target_size.height()}")

    pixmap = QPixmap(target_size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)   # nessun target rect: riempie tutto il pixmap, già in proporzione
    painter.end()
    return pixmap

def _set_groupbox_font(group: QGroupBox, size: int = 8):
    f = group.font()
    f.setPointSize(size)
    f.setBold(True)
    group.setFont(f)

def emoji_to_icon(emoji: str, size: int = 32) -> QIcon:
    pixmap = QPixmap(size+2, size+2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setFont(QFont("Segoe UI Emoji", int(size * 0.5)))
    #painter.setFont(QFont("Noto Color Emoji", int(size * 0.5)))    
    painter.drawText(pixmap.rect(), Qt.AlignCenter, emoji)
    painter.end()
    return QIcon(pixmap)


ASSETS = _assets_dir()

# ── dizionario SVG inline (sostituisce NODE_SVG con path) ────────────
NODE_SVG = {
    "WaterTank": _ICON_TANK,
    "Junction":  _ICON_JUNCTION,
    "Valve":     _ICON_VALVE,
    "CheckValve": _ICON_CHECKVALVE,
    "Pump":      _ICON_PUMP,
    "PumpSimp":  _ICON_PUMPSIMP,
    "SurgeTank": _ICON_SURTANK,
    "Turbine":   _ICON_TURBINE,
    "PRV":       _ICON_PRV,
    "AirTank":   _ICON_AIRTANK,
}

# Tipi di nodo con una curva caratteristica associata (pulsante "Plot" in NodeDialog).
# WaterTank e Junction non hanno curve → pulsante nascosto per loro.
NODE_HAS_CURVE = {"Valve", "CheckValve", "Pump", "PumpSimp", "Turbine", "PRV", "SurgeTank", "AirTank"}

# dimensione pixmap rasterizzato dal SVG (pixel)
SVG_SIZE = 45

# Limiti di connessione per tipo: (max_in, max_out)  None = illimitato
NODE_LIMITS = {
    "WaterTank": (None, None),
    "Junction":  (None, None),
    "Valve":     (1, 1),
    "CheckValve":(1, 1),
    "Pump":      (1, 1),
    "PumpSimp":  (1, 1),
    "SurgeTank": (1, 1),
    "Turbine":   (1, 1),
    "PRV":       (1, 1),
    "AirTank":   (1, 1),
}

# ── Identita' applicativa ─────────────────────────────────────────────
# Unico punto in cui vivono nome, versione e riferimenti del progetto.
# Da riusare anche in MainWindow (titoli finestra) e in
# app.setApplicationName(), cosi' il nome smette di avere quattro grafie.
APP_NAME    = "Hydro-Canvas"
APP_VERSION = "1.0.0"
APP_AUTHOR  = "Stefano Castagnoli"
APP_YEARS   = "2026"
APP_LICENSE = "MIT License"
REPO_URL    = "https://github.com/stefanocast74/hydro-canvas"
ISSUES_URL  = REPO_URL + "/issues"
CONTACT_EMAIL = None                  # None = nessuna riga Contact: si usano le Issues

# Componenti di terze parti distribuiti con l'applicazione.
# (nome, licenza SPDX, homepage)
THIRD_PARTY = [
    ("Qt for Python (PySide6)", "LGPL-3.0",     "https://www.qt.io/qt-for-python"),
    ("pyqtgraph",               "MIT",          "https://www.pyqtgraph.org"),
    ("NumPy",                   "BSD-3-Clause", "https://numpy.org"),
    ("SciPy",                   "BSD-3-Clause", "https://scipy.org"),
    ("pandas",                  "BSD-3-Clause", "https://pandas.pydata.org"),
    ("openpyxl",                "MIT",          "https://openpyxl.readthedocs.io"),
]

# ── Font dell'interfaccia ─────────────────────────────────────────────────────
# Fissato esplicitamente invece di ereditarlo dal tema della piattaforma.
# Perche': il tema Windows di Qt5 consegnava l'alias legacy "MS Shell Dlg 2"
# (che Windows risolve in Microsoft Sans Serif) a 7.8pt, mentre Qt6 legge il
# vero font di interfaccia di sistema via SystemParametersInfo -> Segoe UI 9pt.
# Non e' solo +15% di corpo: Segoe UI a parita' di punti e' anche piu' largo,
# quindi il testo cresce ~20-25% in larghezza. Le geometrie invece sono fissate
# a int(sf*N) e non si muovono -> il testo sborda dai contenitori.
#
# NOTA: i widget con font-size esplicito nello stylesheet (il log della
# SimulationDialog, i QTextBrowser dell'help, il body dell'About) NON sono
# toccati da questo pin: hanno gia' il loro corpo in pt e lo mantengono,
# esattamente come in PyQt5.
#
# Per tornare all'aspetto Qt6 nativo basta mettere UI_FONT_FAMILY = None.
# Immagini dell'help più larghe del pannello: True le riduce (nitide,
# nessuna barra orizzontale), False le lascia a dimensione naturale.
HELP_IMAGE_FIT_WIDTH = False

UI_FONT_FAMILY    = "MS Shell Dlg 2"
UI_FONT_POINTSIZE = 7.8

# Recent files: chiave QSettings e numero massimo di voci nel sottomenu.
_RECENT_KEY        = "recentFiles"
_MAX_RECENT_FILES  = 10

# Ultima cartella usata nei dialog Open/Save (QSettings). Se assente o non
# piu' esistente si riparte da _app_dir().
_LAST_DIR_KEY      = "lastDir"

# ─────────────────────────────────────────────
#  Utility: SVG → QPixmap  e  SVG → QIcon
# ─────────────────────────────────────────────
def svg_to_pixmap(svg: str, size: int) -> QPixmap:
    data = QByteArray(svg.strip().encode("utf-8"))
    px = QPixmap()
    px.loadFromData(data, "SVG")
    if size:
        px = px.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return px

def svg_to_icon(path: str, size: int = 24) -> QIcon:
    return QIcon(svg_to_pixmap(path, size))


def round_sig(x, sig=4):
    if x == 0:
        return 0.0
    return round(x, sig - floor(log10(abs(x))) - 1)


# ── Validatori numerici: SEMPRE in locale C ───────────────────────────────────
# Perche' questo helper esiste (regressione emersa migrando a PySide6):
# QDoubleValidator senza locale esplicito usa quello di SISTEMA. Su un sistema
# italiano il separatore decimale e' la virgola e il punto diventa separatore
# delle migliaia. In PyQt5 era innocuo, perche' QDoubleValidator.fixup() era un
# no-op. Dalla Qt 6.3 fixup() E' IMPLEMENTATO: quando il testo non e'
# "Acceptable", QLineEdit lo riscrive nel formato canonico del locale. Con
# locale it_IT il risultato e':
#     "100.0"    ->  "1,0000E+03"    (e il valore diventa 1000, non 100)
#     "10.0"     ->  "1,000E+02"
#     "0.001234" ->  "1,234000E+03"  (cioe' 1234)
# cioe' testo che float() non sa leggere -> "check the simulation parameters";
# e nei casi in cui riuscisse a leggerlo sarebbe numericamente SBAGLIATO,
# perche' il punto viene interpretato come separatore delle migliaia.
#
# Forzando il locale C il punto torna separatore decimale, ogni valore resta
# "Acceptable", fixup() non scatta mai e il comportamento e' identico a PyQt5.
#   - RejectGroupSeparator: impedisce che "1,000" venga letto come 1000.
#   - notazione lasciata a ScientificNotation (default Qt): cosi' l'utente puo'
#     ancora digitare "1e-3". Con StandardNotation quelle stringhe verrebbero
#     rifiutate e il fixup reintrodurrebbe il separatore delle migliaia.
def _num_validator(bottom=None, top=None, decimals=None):
    """QDoubleValidator ancorato al locale C. Senza argomenti: non limitato."""
    if bottom is None:
        v = QDoubleValidator()
    else:
        v = QDoubleValidator(bottom, top, decimals)
    loc = QLocale.c()
    loc.setNumberOptions(QLocale.RejectGroupSeparator)
    v.setLocale(loc)
    return v


# ─────────────────────────────────────────────
#  ANNOTAZIONI SUL CANVAS
#  Etichette con i dati principali di pipe e nodi, accese su richiesta dal
#  pulsante "Data" della toolbar.
#
#  Sono una VISTA, non un dato del modello: non finiscono nel JSON di progetto,
#  e non ci finisce nemmeno lo spostamento manuale dell'utente. L'offset
#  sopravvive ad accensioni/spegnimenti (l'item non viene mai distrutto, si usa
#  setVisible) ma muore con l'elemento a cui è agganciato.
# ─────────────────────────────────────────────

# Manning nelle annotazioni dei pipe: escluso per default. È un dato che si
# consulta di rado e ogni riga in più toglie leggibilità al canvas. La costante
# sta qui perché cambiare idea costi un carattere.
_ANNOT_PIPE_SHOW_MANNING = False

# Conferma prima di una cancellazione da tastiera che coinvolge piu' di
# un elemento. Il progetto non ha un QUndoStack: un Canc premuto per
# sbaglio su un nodo con tre pipe collegati distrugge anche lunghezze,
# diametri e celerita' di quei pipe, senza modo di tornare indietro.
# Il caso singolo (un pipe, o un nodo isolato) non chiede nulla, perche'
# li' la perdita e' piccola e visibile. False = non chiede mai.
_DELETE_ASK_CONFIRM = True

# Distanza (in unità di scena) oltre la quale compare la linea di richiamo fra
# elemento ed etichetta. Sotto la soglia la linea sarebbe più disturbo che
# aiuto: l'etichetta è ancora ovviamente attaccata al suo elemento.
_ANNOT_LEADER_MIN_DIST = 25.0

# Soglia di passaggio kW → MW. Con Q e H nominali di un impianto vero si sta
# nei MW, con quelli di default (0.1 m³/s, 20 m) nei kW: senza rescale una
# delle due situazioni risulta illeggibile.
_ANNOT_POWER_MW_THRESHOLD = 1000.0


def _annot_float(props: dict, key: str):
    """
    Legge una chiave di node.properties e la converte in float.

    Serve un helper dedicato perché quei valori sono il TESTO GREZZO di un
    QLineEdit: possono essere vuoti, non numerici, o scritti con la virgola
    decimale. In tutti questi casi si restituisce None e la riga corrispondente
    viene omessa dall'annotazione — una riga assente disturba meno di un
    placeholder tipo "—" ripetuto su mezzo canvas.
    """
    raw = props.get(key)
    if raw is None:
        return None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    txt = str(raw).strip().replace(",", ".")
    if not txt:
        return None
    try:
        return float(txt)
    except ValueError:
        return None


def _annot_num(value) -> str:
    """Formattazione numerica uniforme: 4 cifre significative via round_sig
    (la stessa funzione già usata altrove nel progetto) e ':g' per togliere
    gli zeri di coda, così 1000.0 resta '1000' e non diventa '1000.0000'."""
    return f"{round_sig(value, 4):g}"


def _annot_row(label: str, value, unit: str = ""):
    """Una riga 'label = valore unità', oppure None se il valore manca."""
    if value is None:
        return None
    return f"{label} = {_annot_num(value)} {unit}".rstrip()


def _annot_prop_row(props: dict, label: str, key: str, unit: str = ""):
    """Scorciatoia: legge la property e la formatta in una riga."""
    return _annot_row(label, _annot_float(props, key), unit)


def _annot_power_row(node, q_key: str, h_key: str, eta_key: str, absorbed: bool):
    """
    Riga di potenza. Non esiste alcun campo 'Power' in properties: la potenza
    va calcolata, e il verso conta.

      pompa   → potenza ASSORBITA all'albero  P = ρ·g·Q·H / η
      turbina → potenza RESA all'albero       P = ρ·g·Q·H · η

    ρ e g si prendono dal nodo (NodeItem li espone già come self.rho / self.g),
    non da costanti locali, così se un domani diventassero parametri di
    progetto l'annotazione segue senza modifiche.
    """
    Q = _annot_float(node.properties, q_key)
    H = _annot_float(node.properties, h_key)
    eta = _annot_float(node.properties, eta_key)
    if Q is None or H is None or eta is None:
        return None
    if absorbed and eta <= 0.0:
        return None          # divisione per zero: meglio niente che un infinito
    P_w = node.rho * node.g * Q * H
    P_w = P_w / eta if absorbed else P_w * eta
    P_kw = P_w / 1000.0
    if abs(P_kw) >= _ANNOT_POWER_MW_THRESHOLD:
        return f"P = {_annot_num(P_kw / 1000.0)} MW"
    return f"P = {_annot_num(P_kw)} kW"


def _annot_node_lines(node) -> list:
    """
    Righe dell'annotazione di un nodo, in funzione del tipo.

    Il criterio di selezione (deciso con l'utente) è: solo grandezze di
    progetto e di stazionario. Restano fuori tutte le leggi di manovra, gli
    istanti di stacco, i parametri di governor e la caratterizzazione dinamica
    delle check valve: sul canvas servono a dire "che macchina è questa", non
    "cosa fa durante il transitorio". Fuori anche la quota, per scelta esplicita.

    Le chiavi sono quelle di NodeDialog._defaults e vanno tenute allineate a
    quelle: sono le etichette della dialog, non nomi indipendenti.
    """
    p = node.properties
    t = node.node_type
    rows = []

    if t == "WaterTank":
        rows.append(_annot_prop_row(p, "Lvl", "Water Level (m.asl)", "m.asl"))

    elif t == "Junction":
        # Q = 0 è il caso della stragrande maggioranza delle giunzioni pure:
        # stamparlo riempirebbe il canvas di righe che non dicono nulla.
        Q = _annot_float(p, "Q_node (m³/s)")
        if Q is not None and Q != 0.0:
            rows.append(_annot_row("Q", Q, "m³/s"))

    elif t == "Valve":
        rows.append(_annot_prop_row(p, "D", "D [m]", "m"))
        # Cv_poly non vuoto significa che la valvola è descritta da una legge
        # Cv(y) e non da un singolo Kv: in quel caso il numero Kv non è il dato
        # che governa, e stamparlo sarebbe fuorviante.
        cv_poly = str(p.get("Cv_poly", "") or "").strip()
        if cv_poly:
            rows.append("Cv = f(y)")
        else:
            rows.append(_annot_prop_row(p, "Kv", "Kv"))

    elif t == "CheckValve":
        rows.append(_annot_prop_row(p, "D", "D [m]", "m"))
        kv = _annot_float(p, "Kv_open [-]")
        if kv is not None:
            # 0 = valvola idraulicamente trasparente da aperta: dirlo a parole
            # è più immediato di "Kv_open = 0".
            rows.append("Kv_open: transparent" if kv == 0.0
                        else _annot_row("Kv_open", kv))

    elif t == "Pump":
        rows.append(_annot_prop_row(p, "Hn", "Rated Head (m)", "m"))
        rows.append(_annot_prop_row(p, "Qn", "Rated Flow (m³/s)", "m³/s"))
        rows.append(_annot_prop_row(p, "Nn", "Rated Speed (rpm)", "rpm"))
        rows.append(_annot_power_row(node, "Rated Flow (m³/s)", "Rated Head (m)",
                                     "Best Efficiency", absorbed=True))
        # Ns non è un dato di transitorio: seleziona la famiglia di curve Suter,
        # quindi è identità della macchina.
        rows.append(_annot_prop_row(p, "Ns", "Specific speed Ns"))

    elif t == "PumpSimp":
        rows.append(_annot_prop_row(p, "Hn", "Rated Head (m)", "m"))
        rows.append(_annot_prop_row(p, "Qn", "Rated Flow (m³/s)", "m³/s"))
        rows.append(_annot_prop_row(p, "Nn", "Rated Speed (rpm)", "rpm"))
        rows.append(_annot_power_row(node, "Rated Flow (m³/s)", "Rated Head (m)",
                                     "Best Efficiency", absorbed=True))
        # Hmax e Qmax chiudono la parabola caratteristica: senza di loro la
        # pompa semplificata non è definita, quindi vanno mostrati.
        rows.append(_annot_prop_row(p, "Hmax", "Shutoff Head Hmax (m)", "m"))
        rows.append(_annot_prop_row(p, "Qmax", "Runout Flow Qmax (m³/s)", "m³/s"))

    elif t == "Turbine":
        rows.append(_annot_prop_row(p, "Hn", "Rated Head (m)", "m"))
        rows.append(_annot_prop_row(p, "Qn", "Rated Flow (m³/s)", "m³/s"))
        rows.append(_annot_prop_row(p, "Nn", "Rated Speed (rpm)", "rpm"))
        rows.append(_annot_power_row(node, "Rated Flow (m³/s)", "Rated Head (m)",
                                     "Efficiency", absorbed=False))
        rows.append(_annot_prop_row(p, "η", "Efficiency"))
        # È il file che distingue davvero due turbine altrimenti identiche.
        hc = str(p.get("hillchart", "") or "").strip()
        if hc:
            rows.append(f"HC: {hc}")

    elif t == "SurgeTank":
        # A_tank = 0 è la convenzione già usata dalla dialog per dire "usa la
        # tabella A(z)": in quel caso il numero non esiste e va detto a parole.
        At = _annot_float(p, "A_tank (m²)")
        if p.get("z_A_law") or (At is not None and At <= 0.0):
            rows.append("At = f(z)")
        else:
            rows.append(_annot_row("At", At, "m²"))
        rows.append(_annot_prop_row(p, "Ao", "A_orif (m²)", "m²"))
        rows.append(_annot_k_row(p))

    elif t == "AirTank":
        rows.append(_annot_prop_row(p, "At", "A_tank (m²)", "m²"))
        rows.append(_annot_prop_row(p, "Ao", "A_orif (m²)", "m²"))
        rows.append(_annot_k_row(p))
        rows.append(_annot_prop_row(p, "V_air", "V_tank (m³)", "m³"))
        rows.append(_annot_prop_row(p, "n", "n_poly (-)"))

    elif t == "PRV":
        rows.append(_annot_prop_row(p, "Kv_max", "Kv_max [m³·s⁻¹·bar⁻½]"))
        rows.append(_annot_prop_row(p, "p_set", "p_set [bar]", "bar"))
        rows.append(_annot_prop_row(p, "blowdown", "blowdown [%]", "%"))

    return [r for r in rows if r]


def _annot_k_row(props: dict):
    """K_in e K_out su una riga sola: sono due numeri piccoli e correlati,
    tenerli insieme costa una riga invece di due."""
    ki = _annot_float(props, "K_in (-)")
    ko = _annot_float(props, "K_out (-)")
    if ki is None and ko is None:
        return None
    if ki is not None and ko is not None:
        return f"Kin/Kout = {_annot_num(ki)} / {_annot_num(ko)}"
    return _annot_row("Kin", ki) if ki is not None else _annot_row("Kout", ko)


def _annot_pipe_lines(pipe) -> list:
    """
    Righe dell'annotazione di un pipe. Qui è tutto più semplice che sui nodi:
    sono attributi diretti dell'oggetto, già tipizzati float, quindi non serve
    la conversione difensiva delle properties.

    Si mostra wave_speed (quello EFFETTIVAMENTE usato dal solver, che il mesh
    può correggere) e non wave_speed_design: sul canvas interessa sapere con
    cosa si sta calcolando.
    """
    rows = [
        _annot_row("L", pipe.length_m, "m"),
        _annot_row("D", pipe.diameter_m, "m"),
        _annot_row("a", pipe.wave_speed, "m/s"),
    ]
    if _ANNOT_PIPE_SHOW_MANNING:
        rows.append(_annot_row("n", pipe.manning))
    return [r for r in rows if r]


class AnnotationItem(QGraphicsTextItem):
    """
    Etichetta dati agganciata a un NodeItem o a un PipeItem, trascinabile.

    Tre scelte non ovvie, annotate perché sono quelle che si tende a rifare male:

    1) ItemIgnoresTransformations. Senza il flag il testo scala con lo zoom
       della view, e a zoom out — cioè proprio quando si guarda l'insieme della
       rete — diventa illeggibile. Col flag resta della stessa dimensione a
       schermo a qualunque zoom.

    2) Drag gestito a mano invece di ItemIsMovable. L'implementazione di default
       di Qt per il movimento, combinata con ItemIgnoresTransformations, dà
       spostamenti che non seguono il cursore. Qui il delta si calcola nelle
       coordinate del PARENT via mapFromScene, quindi resta corretto a ogni
       livello di zoom.

    3) Il double-click viene inoltrato al parent. Un figlio che accetta il mouse
       consuma l'evento e non lo propaga: senza questo inoltro, doppio-cliccare
       sull'etichetta di un nodo non aprirebbe più la NodeDialog.
    """

    def __init__(self, parent):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        # stesso fattore di scala usato da NodeItem/HydraulicScene: ogni
        # dimensione in pixel passa da int(self.sf * N)
        self.sf = min(screen.size().width() / 2880, screen.size().height() / 1800)

        # Monospace come le due etichette ID già esistenti (P{id} sui pipe e
        # {id} sui nodi): oltre alla coerenza visiva, allinea in colonna i
        # numeri delle righe successive. Il corpo si scala con sf perché a
        # 4K un 7pt fisso sparisce.
        self.setFont(QFont("Monospace", max(6, int(round(7 * self.sf * 1.6))), QFont.Bold))
        self.setDefaultTextColor(QColor("#222"))
        self.document().setDocumentMargin(int(self.sf * 5))

        self.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
        # sopra le linee (ZValue -1) e sopra le etichette ID (ZValue 2)
        self.setZValue(3)
        self.setAcceptedMouseButtons(Qt.LeftButton)
        self.setCursor(Qt.OpenHandCursor)

        # spostamento manuale dell'utente, in coordinate del parent. È QUI che
        # vive la posizione personalizzata: l'item non viene mai distrutto
        # (accensione/spegnimento passano da setVisible), quindi l'offset
        # sopravvive ai toggle per tutta la vita dell'elemento.
        self.user_offset = QPointF(0.0, 0.0)
        self._drag_from = None

        # Linea di richiamo: figlia dello STESSO parent, non dell'etichetta,
        # perché deve vivere nelle coordinate dell'elemento e non essere
        # trascinata insieme al testo.
        self.leader = QGraphicsLineItem(parent)
        # pen di larghezza 0 = cosmetica: 1 pixel fisico a ogni zoom, come la
        # griglia. Una linea di richiamo che ingrassa zoomando è brutta.
        self.leader.setPen(QPen(QColor("#999"), 0, Qt.DashLine))
        self.leader.setZValue(2.5)
        self.leader.setVisible(False)
        self.leader.setAcceptedMouseButtons(Qt.NoButton)

    # ── aspetto ────────────────────────────────────────────
    def paint(self, painter, option, widget=None):
        """Sfondo semi-opaco sotto il testo: senza, le annotazioni sopra una
        linea di pipe o sopra la griglia sono difficili da leggere."""
        r = self.boundingRect().adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(QBrush(QColor(255, 255, 255, 228)))
        painter.setPen(QPen(QColor("#b0b0b0"), 1.0))
        painter.drawRoundedRect(r, 3.0, 3.0)
        super().paint(painter, option, widget)

    # ── drag manuale ───────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_from = self._parent_pos(event.scenePos())
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_from is None:
            super().mouseMoveEvent(event)
            return
        now = self._parent_pos(event.scenePos())
        self.user_offset += now - self._drag_from
        self._drag_from = now
        parent = self.parentItem()
        if parent is not None:
            parent.sync_annotation()
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag_from is not None:
            self._drag_from = None
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        # inoltro al parent: vedi punto 3) nella docstring della classe
        parent = self.parentItem()
        if parent is not None:
            parent.mouseDoubleClickEvent(event)
            return
        super().mouseDoubleClickEvent(event)

    def _parent_pos(self, scene_pos: QPointF) -> QPointF:
        """Punto di scena convertito nelle coordinate del parent. Passare per
        il parent (e non usare il delta di scena grezzo) rende il drag corretto
        a prescindere dalle trasformazioni applicate all'elemento."""
        parent = self.parentItem()
        return parent.mapFromScene(scene_pos) if parent is not None else scene_pos


class AnnotationMixin:
    """
    Comportamento condiviso da NodeItem e PipeItem per l'annotazione.

    È un mixin plain-Python (non eredita da QObject) e va messo PRIMA della
    classe Qt nella dichiarazione: `class NodeItem(AnnotationMixin, QGraphicsPixmapItem)`.

    Le due classi che lo usano devono fornire:
      _annotation_text()   → il testo, già formattato
      _annotation_home()   → posizione di riposo dell'etichetta, coord. locali
      _annotation_origin() → punto da cui parte la linea di richiamo, coord. locali
    """

    _annot = None   # creata pigramente alla prima accensione

    def set_annotation_visible(self, on: bool):
        """
        Accende o spegne l'annotazione. Alla prima accensione l'item viene
        creato; da lì in poi si usa solo setVisible e MAI removeItem, perché è
        quello che fa sopravvivere l'offset di trascinamento ai toggle.
        """
        if not on:
            if self._annot is not None:
                self._annot.setVisible(False)
                self._annot.leader.setVisible(False)
            return
        if self._annot is None:
            self._annot = AnnotationItem(self)
        self.refresh_annotation()
        self._annot.setVisible(True)

    def annotation_visible(self) -> bool:
        return self._annot is not None and self._annot.isVisible()

    def refresh_annotation(self):
        """Rigenera il testo e riposiziona. Va chiamata dopo ogni modifica dei
        dati dell'elemento: le dialog non emettono segnali di modifica, quindi
        l'aggancio è ai punti in cui le dialog vengono chiuse."""
        if self._annot is None:
            return
        text = self._annotation_text()
        self._annot.setPlainText(text)
        # niente da mostrare (tutti i campi vuoti) → l'etichetta sparisce
        # invece di lasciare un rettangolo bianco vuoto sul canvas
        if not text:
            self._annot.setVisible(False)
            self._annot.leader.setVisible(False)
            return
        self.sync_annotation()

    def sync_annotation(self):
        """Riallinea etichetta e linea di richiamo alla geometria corrente.
        Da chiamare anche quando l'elemento si muove."""
        if self._annot is None:
            return
        home = self._annotation_home()
        pos = home + self._annot.user_offset
        self._annot.setPos(pos)

        origin = self._annotation_origin()
        d = pos - origin
        far = (d.x() ** 2 + d.y() ** 2) ** 0.5 > _ANNOT_LEADER_MIN_DIST
        self._annot.leader.setLine(QLineF(origin, pos))
        self._annot.leader.setVisible(far and self._annot.isVisible())

    def reset_annotation_position(self):
        """Riporta l'etichetta alla posizione di riposo. Serve perché l'offset
        persiste per tutta la sessione: senza questo, un'etichetta trascinata
        fuori schermo non si recupera più."""
        if self._annot is None:
            return
        self._annot.user_offset = QPointF(0.0, 0.0)
        self.sync_annotation()

    def annotation_moved(self) -> bool:
        """True se l'utente ha trascinato l'etichetta (serve ad abilitare o
        disabilitare la voce di menu 'Reset label position')."""
        if self._annot is None:
            return False
        return not self._annot.user_offset.isNull()


# ─────────────────────────────────────────────
#  PipeItem  — arco grafico orientato A → B
# ─────────────────────────────────────────────
class PipeItem(AnnotationMixin, QGraphicsLineItem):
    """
    Linea orientata node_a (out) → node_b (in).
    Right-click → context menu con "Elimina pipe".
    Double-click → dialog proprietà (gestito dalla scena).
    """

    _pen_normal   = QPen(QColor("#444"), 3, Qt.SolidLine, Qt.RoundCap)
    _pen_selected = QPen(QColor("#e74c3c"), 3, Qt.SolidLine, Qt.RoundCap)
    

    def __init__(self, node_a: "NodeItem", node_b: "NodeItem", pipe_id: int):
        super().__init__()
        # PROPERTIES ----------------------------------------------------------
        self.node_a   = node_a
        self.node_b   = node_b
        self.pipe_id  = pipe_id
        self.diameter_m  = 0.0
        self.length_m    = 0.0
        self.manning     = 0.01
        self.wave_speed  = 1000.0        # valore EFFETTIVAMENTE usato dal solver (può essere corretto dal mesh)
        self.wave_speed_design = 1000.0  # valore FISICO voluto dall'utente — il mesh non lo tocca mai
        self.N           = 0
        self.ht0         = 0.0
        self.qt0         = 0.0
        self.rho = 1000.0   # kg/m³
        self.g   = 9.81     # m/s²
        self.setPen(self._pen_normal)
        self.setZValue(-1)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        # Storicamente qui c'era solo RightButton, per evitare che il
        # left-click sul pipe interferisse con finish_connection. Oggi la
        # modalita' connessione e' intercettata a monte, in
        # HydraulicView.mousePressEvent, che accetta l'evento e ritorna
        # prima che arrivi agli item: il conflitto non esiste piu'.
        # Serve il LeftButton perche' senza non si puo' SELEZIONARE un
        # pipe, e senza selezione il tasto Canc non ha su cosa agire.
        self.setAcceptedMouseButtons(Qt.LeftButton | Qt.RightButton)
        
        # in PipeItem.__init__ — array non ancora dimensionati
        self.H  = np.array([])   # shape (0,)
        self.Q  = np.array([])
        self.H0 = np.array([])
        self.Q0 = np.array([])
        
        # storia temporale (crescono durante la simulazione)
        self.H_history = None # ancora non conosco la mesh
        self.Q_history = None # ancora non conosco la mesh
        self.H_snapshots = None   # profilo H(x) completo per frame — allocato in init_history()
        
        # serve per mantenere un backup di steady state che non viene sovrascritto
        self.H_steady = None
        self.Q_steady = None

        # inviluppo spaziale (max/min) di H durante il transitorio
        self.H_env_max = None
        self.H_env_min = None

        # LABEL ---------------------------------------------------------------
        # prima crea la label
        self._lbl = QGraphicsTextItem(f"P{pipe_id}", self)
        self._lbl.setFont(QFont("Monospace", 7, QFont.Bold))
        self._lbl.setDefaultTextColor(QColor("#e74c3c"))
        self._lbl.setZValue(2)
        
        self.update_position()

    @property
    def node_out(self) -> "NodeItem":
        return self.node_a

    @property
    def node_in(self) -> "NodeItem":
        return self.node_b
    
    @property
    def z_upstream(self) -> float:
        return float(self.node_out.properties.get("Elevation (m)", "0.0"))

    @property
    def z_downstream(self) -> float:
        return float(self.node_in.properties.get("Elevation (m)", "0.0"))

    @property
    def area(self) -> float:
        """Sezione trasversale [m²]"""
        return math.pi * self.diameter_m ** 2 / 4
    
    @property
    def C(self) -> float:
        """Pipe constant a / g A """
        if self.area <= 0:
            return 0.0
        if self.wave_speed <= 0:
            return 0.0
        g = 9.81
        return self.wave_speed /(g * self.area)  
    
    @property
    def B(self) -> float:
        """Pipe constant B = L / (g * A)  [s²/m²]"""
        if self.area <= 0:
            return 0.0
        g = self.g
        return self.length_m / (g * self.area)

    @property
    def dx(self) -> float:
        """Pipe DX = L / (N-1)  [m]"""
        if self.N <= 1:
            return 0.0   # non ancora meshato
        return self.length_m / (self.N - 1)
    
    @property
    def R(self) -> float:
        """Resistance factor R = 10.3 * n² / D^5.333  [s²/m^5]"""
        if self.diameter_m <= 0:
            return 0.0
        return 10.3 * self.manning ** 2 / self.diameter_m ** 5.3333
    
    def init_arrays(self):
        """Alloca gli array di soluzione dopo che N è noto (post _mesh())."""
        self.H  = np.zeros(self.N)
        self.Q  = np.zeros(self.N)
        self.H0 = np.zeros(self.N)
        self.Q0 = np.zeros(self.N)
        # history ancora None — non conosci n_steps

    # inizializza Arrays f(t). Sono arrays N x 2. il due perché upstream e downstream
    def init_history(self, n_saved: int):
        self.H_history = np.zeros((n_saved, 2))  # 0=upstream, 1=downstream
        self.Q_history = np.zeros((n_saved, 2))  
        self.H_snapshots = np.zeros((n_saved, self.N))   # profilo H(x) completo, stessa cadenza save_every
        
    def snapshot_steady_state(self):
        """Salva una copia dello steady state calcolato dalla stabilization."""
        self.H_steady = self.H.copy()
        self.Q_steady = self.Q.copy()

    def init_envelope(self):
        """
        Inizializza l'inviluppo spaziale di H al valore di regime
        (il punto t=0 del transitorio è di per sé parte dell'inviluppo).
        Da chiamare a inizio Transient, dopo snapshot_steady_state().
        """
        self.H_env_max = self.H_steady.copy()
        self.H_env_min = self.H_steady.copy()

    def update_envelope(self):
        """
        Aggiorna l'inviluppo con lo stato corrente di H.
        Da chiamare una volta per macro-step, DOPO che tutte le BC del
        macro-step sono state applicate (endpoints inclusi).
        """
        np.maximum(self.H_env_max, self.H, out=self.H_env_max)
        np.minimum(self.H_env_min, self.H, out=self.H_env_min)
    
    def __repr__(self) -> str:
        return (f"Pipe#{self.pipe_id}  "
                f"{self.node_out.name}(id={self.node_out.node_id}) → "
                f"{self.node_in.name}(id={self.node_in.node_id})")

    def update_position(self):
        self.setLine(QLineF(self.node_a.center_scene(),
                            self.node_b.center_scene()))
        mid  = (self.node_a.center_scene() + self.node_b.center_scene()) / 2
        lpos = self.mapFromScene(mid)
        lw   = self._lbl.boundingRect().width()
        lh   = self._lbl.boundingRect().height()
        self._lbl.setPos(lpos.x() - lw / 2, lpos.y() - lh / 2 - 10)
        # l'annotazione e' figlia del pipe, ma la sua posizione dipende
        # dalla mezzeria: va ricalcolata a ogni spostamento dei nodi
        self.sync_annotation()


    # ── ANNOTAZIONE DATI ──────────────────────────────────────
    def _annotation_text(self) -> str:
        return "\n".join(_annot_pipe_lines(self))

    def _annotation_home(self) -> QPointF:
        """Posizione di riposo: appena sopra e a destra della mezzeria, per non
        finire sotto l'etichetta ID che sta gia' sopra il punto medio."""
        mid = self.mapFromScene(
            (self.node_a.center_scene() + self.node_b.center_scene()) / 2)
        return QPointF(mid.x() + 12, mid.y() + 6)

    def _annotation_origin(self) -> QPointF:
        return self.mapFromScene(
            (self.node_a.center_scene() + self.node_b.center_scene()) / 2)

    def itemChange(self, change, value):
        # _pen_selected esisteva gia' come costante di classe ma non era
        # mai usata: il pipe non cambiava aspetto quando selezionato.
        # Ora che il pipe si puo' selezionare col mouse serve davvero,
        # altrimenti si preme Canc senza sapere su cosa si sta agendo.
        if change == QGraphicsItem.ItemSelectedHasChanged:
            self.setPen(self._pen_selected if value else self._pen_normal)
        return super().itemChange(change, value)

    def contextMenuEvent(self, event):
        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)
        act_del = menu.addAction(_svg_icon(_ICON_CLEAR), "Delete Pipe")
        # La voce compare solo se c'e' qualcosa da resettare: l'offset
        # persiste per tutta la sessione, quindi serve una via d'uscita
        # se l'etichetta e' stata trascinata lontano.
        act_reset = None
        if self.annotation_moved():
            menu.addSeparator()
            act_reset = menu.addAction("Reset label position")
        chosen = menu.exec(event.screenPos())
        if chosen == act_del:
            self.scene().remove_pipe(self)
        elif act_reset is not None and chosen == act_reset:
            self.reset_annotation_position()

    def mouseDoubleClickEvent(self, event):
        PipeDialog(self).exec()
        # Le dialog non emettono segnali di modifica: l'annotazione va
        # rigenerata qui, alla chiusura, altrimenti resta sui vecchi valori.
        self.refresh_annotation()


# ─────────────────────────────────────────────
#  NodeItem  — nodo grafico con SVG, draggabile
# ─────────────────────────────────────────────
class NodeItem(AnnotationMixin, QGraphicsPixmapItem):

    def __init__(self, node_type: str, node_id: int, x: float, y: float, properties: dict = None):
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        svg_path = NODE_SVG.get(node_type, NODE_SVG["Junction"])
        SIZE = int(SVG_SIZE*self.sf)
        pixmap   = svg_to_pixmap(svg_path, SIZE)
        super().__init__(pixmap)
        self.node_type  = node_type
        self.node_id    = node_id
        self.name       = f"{node_type}_{node_id}"
        # se properties è None usa i default, altrimenti usa quelli passati
        if properties:
            self.properties = properties
        else:
            self.properties = {}

        #self.properties: dict = {}
        # NodeItem.__init__
        self.rho = 1000.0
        self.g   = 9.81
        # dimensione dell'icona: serve all'annotazione per posizionarsi
        # accanto al nodo senza ricalcolarla
        self._icon_size = SIZE
        # centra l'origine nel mezzo del pixmap
        self.setOffset(-SIZE / 2, -SIZE / 2)
        self.setPos(x, y)

        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setZValue(1)

        # etichetta ID sotto il pixmap
        self._lbl = QGraphicsTextItem(str(node_id), self)
        self._lbl.setFont(QFont("Monospace", 8, QFont.Bold))
        self._lbl.setDefaultTextColor(QColor("#222"))
        lw = self._lbl.boundingRect().width()
        self._lbl.setPos(-lw / 2, SIZE / 2 - int(self.sf*7))

        # tracking direzionale pipes
        self.pipes_in:  list[PipeItem] = []
        self.pipes_out: list[PipeItem] = []
        
        # in NodeItem.__init__, in fondo
        if node_type == "PRV":
            self._prv_state = "closed"
        if node_type == "CheckValve":
            # Memoria dell'automa (non un _current ricalcolato ogni step):
            # forzato OPEN in stabilization, poi vive di vita propria nel transient.
            # Stesso nome attributo già usato da PumpSimp per la check integrata
            # (vedi sim_worker._pumpsimp_checkvalve_update) — stesso concetto,
            # nodo diverso, naming coerente.
            self._checkvalve_state = "open"

    @property
    def pipes(self) -> list[PipeItem]:
        return self.pipes_in + self.pipes_out

    @property
    def max_in(self):
        return NODE_LIMITS.get(self.node_type, (None, None))[0]

    @property
    def max_out(self):
        return NODE_LIMITS.get(self.node_type, (None, None))[1]
    
    # ═══════════════════════════════════════════════════════
    #  SURGE TANK properties
    # ═══════════════════════════════════════════════════════

    @property
    def R_in(self) -> float | None:
        """
        Coefficiente di perdita di carico orifizio, ramo entrante
        nel surge tank (Qp > 0): R_in = K_in / (2*g*A_orif²)
        Unità: [s²/m⁵], coerente con H = R * Q * |Q|
        """
        if self.node_type not in ("SurgeTank", "AirTank"):
            return None
        try:
            K_in  = float(self.properties.get("K_in (-)",    "1.0"))
            A_or  = float(self.properties.get("A_orif (m²)", "1.0"))
        except ValueError:
            return None
        if A_or <= 0:
            return None
        #g = 9.81
        return K_in / (2.0 * self.g * A_or**2)

    @property
    def R_out(self) -> float | None:
        """
        Coefficiente di perdita di carico orifizio, ramo uscente
        dal surge tank (Qp < 0): R_out = K_out / (2*g*A_orif²)
        Unità: [s²/m⁵], coerente con H = R * Q * |Q|
        """
        if self.node_type not in ("SurgeTank", "AirTank"):
            return None
        try:
            K_out = float(self.properties.get("K_out (-)",   "1.0"))
            A_or  = float(self.properties.get("A_orif (m²)", "1.0"))
        except ValueError:
            return None
        if A_or <= 0:
            return None
        #g = 9.81
        return K_out / (2.0 * self.g * A_or**2)

    # ═══════════════════════════════════════════════════════
    #  VALVE properties
    # ═══════════════════════════════════════════════════════

    @property
    def Rv(self) -> float | None:
        """
        Resistenza valvola: DH = Rv * Q * |Q|
        Rv = k / (2 * g * A²)
        dove A = pi/4 * D²  (D letto da properties)
        """
        if self.node_type != "Valve":
            return None
        try:
            D = float(self.properties.get("D [m]", "0.5"))
            k = float(self.properties.get("Kv",    "50.0"))
        except ValueError:
            return None
        if D <= 0:
            return None
        #g = 9.81
        A = math.pi * D ** 2 / 4
        if A <= 0:
            return None
        return k / (2 * self.g * A ** 2)

    # ═══════════════════════════════════════════════════════
    #  Turbine properties
    # ═══════════════════════════════════════════════════════

    @property
    def turbine_curves_data(self) -> tuple | None:
        """
        Legge il file hillchart e costruisce gli interpolatori 2D
        Q11(y, N11) e T11(y, N11). UNA SOLA VOLTA, prima della
        simulazione — stesso pattern di suter_curves_data per la Pump.

        Restituisce anche (y_min, y_max): il dominio di apertura
        realmente coperto dalla tabella caricata dall'utente. Il
        limite superiore dell'apertura NON è 1.0 per definizione —
        è quello che l'utente ha messo come riga massima nel file
        Excel (può essere <1 o >1 a seconda della macchina). Chi usa
        questi interpolatori (es. il governor in sim_worker) deve
        vincolare y a [y_min, y_max], non a un valore fisso, o rischia
        di interrogare l'interpolatore fuori dal dominio valido
        (RegularGridInterpolator, bounds_error di default True, va
        in eccezione fuori range).
        """
        if self.node_type != "Turbine":
            return None
    
        hillchart = self.properties.get("hillchart")
        if not hillchart:
            return None
    
        scene = self.scene()
        if scene is None or not scene.project_path:
            return None
        folder = os.path.dirname(os.path.abspath(scene.project_path))
        full_path = os.path.join(folder, hillchart)
    
        errors = validate_turbine_curve_file(full_path)
        if errors:
            return None   # file non valido — controllo difensivo finale
    
        try:
            df_Q11 = pd.read_excel(full_path, sheet_name="N11_Q11", index_col=0)
            df_T11 = pd.read_excel(full_path, sheet_name="N11_T11", index_col=0)
        except Exception:
            return None
    
        y_axis   = df_Q11.index.values.astype(float)
        N11_axis = df_Q11.columns.values.astype(float)
    
        interp_Q11 = RegularGridInterpolator((y_axis, N11_axis), df_Q11.values)
        interp_T11 = RegularGridInterpolator((y_axis, N11_axis), df_T11.values)
        y_min, y_max = float(y_axis.min()), float(y_axis.max())
        return interp_Q11, interp_T11, y_min, y_max

    # ═══════════════════════════════════════════════════════
    #  PUMP/TURBINE properties
    # ═══════════════════════════════════════════════════════

    @property
    def Pn(self) -> float | None:
        """
        Potenza nominale [kW]. Comune a Pump, PumpSimp e Turbine.
        Pump/PumpSimp: Pn = rho*g*Qn*Hn / eta   (eta divide: potenza assorbita
                 è MAGGIORE della potenza idraulica utile)
        Turbine: Pn = rho*g*Qn*Hn * eta   (eta moltiplica: potenza
                 meccanica è MINORE della potenza idraulica disponibile)
        """
        if self.node_type not in ("Pump", "PumpSimp", "Turbine"):
            return None
        try:
            Qn = float(self.properties.get("Rated Flow (m³/s)", "0.1"))
            Hn = float(self.properties.get("Rated Head (m)",    "20.0"))
            if self.node_type in ("Pump", "PumpSimp"):
                eta = float(self.properties.get("Best Efficiency", "0.9"))
            else:
                eta = float(self.properties.get("Efficiency",      "0.9"))
            rho = self.rho   # densità acqua [kg/m³]
            g   = self.g
        except ValueError:
            return None
        if eta <= 0 or Qn <= 0 or Hn <= 0:
            return None

        if self.node_type in ("Pump", "PumpSimp"):
            return (rho * g * Qn * Hn / eta) / 1000.0   # W → kW
        else:
            return (rho * g * Qn * Hn * eta) / 1000.0   # W → kW

    @property
    def Tn(self) -> float | None:
        """
        Coppia nominale [Nm]. Comune a Pump, PumpSimp e Turbine.
        Tn = Pn [W] / omega [rad/s]
        omega = 2 * pi * n [rpm] / 60
        """
        if self.node_type not in ("Pump", "PumpSimp", "Turbine"):
            return None
        try:
            n_rpm = float(self.properties.get("Rated Speed (rpm)", "0.1"))
        except ValueError:
            return None
        if n_rpm <= 0:
            return None
        Pn_kw = self.Pn
        if Pn_kw is None:
            return None
        omega = 2 * math.pi * n_rpm / 60.0
        return (Pn_kw * 1000.0) / omega   # kW → W, poi /omega → Nm
        

    @property
    def theta(self) -> list[float] | None:
        return np.linspace(0, 6.2832, 89) 

    @property
    def suter_curves_data(self) -> tuple | None:
        """
        Calcola le curve di Suter UNA SOLA VOLTA e restituisce (wh, wb).
        Usata da _launch() per pre-calcolare node._wh_cached e node._wb_cached.
        """
        if self.node_type != "Pump":
            return None
        try:
            Ns = float(self.properties.get("Specific speed Ns", "26.0"))
        except ValueError:
            return None
        try:
            wh, wb = suter_curves(Ns, file_path="pumpcurves.xlsx")
            return wh, wb
        except Exception:
            return None
    
    @property
    def wh_theta(self) -> list[float] | None:
        """
        Curva caratteristica pompa: lista di valori theta
        per interpolazione WH (Suter curves).
        """
        if self.node_type != "Pump":
            return None
        try:
            Ns = float(self.properties.get("Specific speed Ns", "26.0"))
        except ValueError:
            return None
        wh, wb = suter_curves(Ns, file_path="pumpcurves.xlsx")
        return wh      
    
    @property
    def wb_theta(self) -> list[float] | None:
        """
        Curva caratteristica pompa: lista di valori theta
        per interpolazione WH (Suter curves).
        """
        if self.node_type != "Pump":
            return None
        try:
            Ns = float(self.properties.get("Specific speed Ns", "26.0"))
        except ValueError:
            return None
        wh, wb = suter_curves(Ns, file_path="pumpcurves.xlsx")
        return wb   # placeholder
    

    @property
    def pumpsimp_coeffs(self) -> tuple | None:
        """
        Coefficienti (a0, a1, a2) della parabola H(Q) = a0 + a1*Q + a2*Q²
        a velocità nominale (α=1), fittata sui 3 punti:
            (0, Hmax)   — shutoff
            (Qn, Hn)    — punto nominale
            (Qmax, 0)   — runout
        a0 è diretto (=Hmax); a1,a2 dal sistema lineare 2x2 sugli altri due punti.
        Nessuna assunzione di forma nascosta: i 3 punti definiscono la parabola.
        """
        if self.node_type != "PumpSimp":
            return None
        try:
            Qn   = float(self.properties.get("Rated Flow (m³/s)",       "0.1"))
            Hn   = float(self.properties.get("Rated Head (m)",          "20.0"))
            Hmax = float(self.properties.get("Shutoff Head Hmax (m)",   "26.0"))
            Qmax = float(self.properties.get("Runout Flow Qmax (m³/s)", "0.25"))
        except ValueError:
            return None
        if not (Hmax > Hn > 0 and Qmax > Qn > 0):
            return None

        a0 = Hmax
        # a1*Qn   + a2*Qn²   = Hn - Hmax
        # a1*Qmax + a2*Qmax² = -Hmax
        A = np.array([[Qn, Qn ** 2], [Qmax, Qmax ** 2]])
        b = np.array([Hn - Hmax, -Hmax])
        try:
            a1, a2 = np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            return None
        return float(a0), float(a1), float(a2)

    def can_accept_in(self) -> bool:
        return self.max_in is None or len(self.pipes_in) < self.max_in

    def can_accept_out(self) -> bool:
        return self.max_out is None or len(self.pipes_out) < self.max_out

    def center_scene(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for pipe in self.pipes:
                pipe.update_position()
        return super().itemChange(change, value)

    # ── ANNOTAZIONE DATI ──────────────────────────────────────
    def _annotation_text(self) -> str:
        return "\n".join(_annot_node_lines(self))

    def _annotation_home(self) -> QPointF:
        """Posizione di riposo: a destra dell'icona, allineata in alto.
        Non sotto, perche' li' c'e' gia' l'etichetta con l'ID."""
        return QPointF(self._icon_size / 2 + int(self.sf * 6),
                       -self._icon_size / 2)

    def _annotation_origin(self) -> QPointF:
        # l'origine del NodeItem e' gia' il centro dell'icona
        return QPointF(0.0, 0.0)

    def mouseDoubleClickEvent(self, event):
        NodeDialog(self).exec()
        # come per il pipe: la dialog non emette segnali, il refresh
        # dell'annotazione va fatto alla chiusura
        self.refresh_annotation()

    # inizializza la soluzione a 0
    def init_arrays(self, n_saved: int):
        if self.node_type == "WaterTank":
            self.state = {
                "H": np.zeros(n_saved),
                "Q": np.zeros(n_saved),
            }
        elif self.node_type == "Junction":
            self.state = {
                "H": np.zeros(n_saved),
                # Q sui pipes collegati — no ridondanza
            }
        elif self.node_type == "Valve":
            self.state = {
                "ΔHv":  np.zeros(n_saved),   # perdita di carico ΔHv
                "Q":    np.zeros(n_saved),   # portata
                "k":    np.zeros(n_saved),   # loss coefficient K(y) = Kv / y^N
                "y(t)": np.zeros(n_saved),   # apertura y(t)
            }
        elif self.node_type == "CheckValve":
            self.state = {
                "Q":       np.zeros(n_saved),   # portata
                "ΔH":      np.zeros(n_saved),   # H_up - H_dn
                "state":   np.zeros(n_saved),   # 1.0 = open, 0.0 = closed
                "clipped": np.zeros(n_saved),   # 1.0 = oltre clip su X, 0.0 = in range
                # NB: "state" e "clipped" sono assi ORTOGONALI (handoff §2.8):
                # aperta/chiusa vs dentro/oltre-clip. Ricomponibili al plot in
                # 1/0/−1 (−1 = oltre clip) senza perdere l'informazione di stato.
            }
        elif self.node_type == "Pump":
            self.state = {
                "H":      np.zeros(n_saved),
                "Q":      np.zeros(n_saved),
                "N_rpm":  np.zeros(n_saved),
                "Torque": np.zeros(n_saved),
            }
        elif self.node_type == "PumpSimp":
            self.state = {
                "H":      np.zeros(n_saved),
                "Q":      np.zeros(n_saved),
                "N_rpm":  np.zeros(n_saved),
                "Torque": np.zeros(n_saved),   # diagnostico, da parabola eff(Q,alpha) — non un modello reale di coppia
            }
        elif self.node_type == "Turbine":
            self.state = {
                "H":      np.zeros(n_saved),
                "Q":      np.zeros(n_saved),
                "N_rpm":  np.zeros(n_saved),
                "Torque": np.zeros(n_saved),
                "y(t)":   np.zeros(n_saved),
            }
        elif self.node_type == "PRV":
            self.state = {
                "H":      np.zeros(n_saved),  # valore di H nel nodo
                "Q":      np.zeros(n_saved),  # portata released in atmosfera (differenza tra Q_in - Q_out)
                "Kv":     np.zeros(n_saved),  # coefficiente di efflusso tale che Q = Cv*sqrt(p - po) con p e po in bar
                "p":      np.zeros(n_saved),  # pressione in bar nel nodo
            }
        elif self.node_type == "SurgeTank":
            self.state = {
                "H":     np.zeros(n_saved),
                "Z":     np.zeros(n_saved),
                "Qp": np.zeros(n_saved),
            }
        elif self.node_type == "AirTank":
            self.state = {
                "H":     np.zeros(n_saved),
                "Z":     np.zeros(n_saved),
                "Qp":    np.zeros(n_saved),
                "V":     np.zeros(n_saved),
                "p":     np.zeros(n_saved),  # pressione in bar nel volume
            }

    def snapshot_steady_state(self):
        """Salva snapshot steady state per nodi con stato persistente."""
        if self.node_type == "SurgeTank":
            self._Z_current_steady  = getattr(self, "_Z_current",  0.0) or 0.0
            self._H_current_steady  = getattr(self, "_H_current",  0.0) or 0.0
            self._Qp_current_steady = getattr(self, "_Qp_current", 0.0) or 0.0

        elif self.node_type == "AirTank":
            self._Z_current_steady  = getattr(self, "_Z_current",  0.0) or 0.0
            self._H_current_steady  = getattr(self, "_H_current",  0.0) or 0.0
            self._Qp_current_steady = getattr(self, "_Qp_current", 0.0) or 0.0
            self._p_current_steady  = getattr(self, "_p_current",  0.0) or 0.0
            self._V_current_steady  = getattr(self, "_V_current",  0.0) or 0.0
            self._CONST_steady      = getattr(self, "_CONST",      0.0) or 0.0
            self._Hb_steady         = getattr(self, "_Hb",         0.0) or 0.0
    
        elif self.node_type == "Pump":
            self._Q_current_steady      = getattr(self, "_Q_current",      None)
            self._Hp_current_steady     = getattr(self, "_Hp_current",     0.0)
            self._Nrpm_current_steady   = getattr(self, "_Nrpm_current",   0.0)
            self._torque_current_steady = getattr(self, "_torque_current", 0.0)

        elif self.node_type == "PumpSimp":
            self._Q_current_steady      = getattr(self, "_Q_current",      None)
            self._Hp_current_steady     = getattr(self, "_Hp_current",     0.0)
            self._Nrpm_current_steady   = getattr(self, "_Nrpm_current",   0.0)
            self._torque_current_steady = getattr(self, "_torque_current", 0.0)
    
        elif self.node_type == "Turbine":
            self._Q_current_steady      = getattr(self, "_Q_current",      None)
            self._Ht_current_steady     = getattr(self, "_Ht_current",     0.0)
            self._Nrpm_current_steady   = getattr(self, "_Nrpm_current",   0.0)
            self._torque_current_steady = getattr(self, "_torque_current", 0.0)
            self._y_current_steady      = getattr(self, "_y_current",      0.0)
    
        elif self.node_type == "PRV":
            self._prv_state_steady  = self._prv_state
            self._Kv_current_steady = getattr(self, "_Kv_current", 0.0) or 0.0
            self._Q_current_steady  = getattr(self, "_Q_current",  0.0) or 0.0
            self._H_current_steady  = getattr(self, "_H_current",  0.0) or 0.0
            self._p_current_steady  = getattr(self, "_p_current",  0.0) or 0.0

        elif self.node_type == "CheckValve":
            # Persistenza dell'automa a stati: stesso pattern del PRV,
            # l'altro nodo con uno stato binario discreto (vedi handoff
            # §7.2 punto 4). _checkvalve_state_steady e' il dato che conta
            # davvero; i _current sono salvati come punto di partenza per
            # un futuro criterio di chiusura su derivata (decel_window),
            # NON per ricostruire H/Q del transitorio (gia' coperto da
            # pipe.H_steady/Q_steady).
            self._checkvalve_state_steady = self._checkvalve_state
            self._Q_current_steady  = getattr(self, "_Q_current",  0.0) or 0.0
            self._dH_current_steady = getattr(self, "_dH_current", 0.0) or 0.0

    def contextMenuEvent(self, event):
        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)
        act_connect = menu.addAction(_svg_icon(_ICON_JOIN_NODES), "Join to…      ")
        menu.addSeparator()
        # Copy mette in memoria, Paste sta nel menu del canvas vuoto
        # (e' li' che si conosce il punto d'inserimento). Duplicate e'
        # la scorciatoia dei due gesti insieme, con offset fisso.
        act_copy = menu.addAction(_svg_icon(_ICON_COPY),      "Copy          ")
        act_dup  = menu.addAction(_svg_icon(_ICON_DUPLICATE), "Duplicate     ")
        menu.addSeparator()
        act_delete  = menu.addAction(_svg_icon(_ICON_CLEAR),      "Delete        ")
        # voce presente solo se l'etichetta e' stata trascinata
        act_reset = None
        if self.annotation_moved():
            menu.addSeparator()
            act_reset = menu.addAction("Reset label position")
        chosen = menu.exec(event.screenPos())
        scene: HydraulicScene = self.scene()
        if chosen == act_connect:
            scene.start_connection(self)
        elif chosen == act_copy:
            scene.copy_node(self)
        elif chosen == act_dup:
            scene.duplicate_node(self)
        elif chosen == act_delete:
            scene.remove_node(self)
        elif act_reset is not None and chosen == act_reset:
            self.reset_annotation_position()


# ─────────────────────────────────────────────
#  Dialog proprietà nodo
# ─────────────────────────────────────────────
class NodeDialog(QDialog):
    _defaults = {
        "WaterTank": {
            "General": {
                "Water Level (m.asl)": "0.0",
                "Elevation (m)": ("0.0", "pipe connection @ m.asl"),
            },
        },
        "Junction": {
            "General": {
                "Q_node (m³/s)": ("0.0", "Qin (+) / Qout (-)"),
                "Elevation (m)": "0.0",
            },
        },

        "AirTank": {
            "General": {
                "Initial Zo (m.asl)":   ("0.0", "Initial Level"),
                "Elevation (m)":        ("0.0", "Orifice Elevation"),
            },
            "Air-Cushion": {
                "A_tank (m²)":   ("1.0", "Air Tank Cross Section"), 
                "n_poly (-)":    ("1.4", "Polytropic index"),
                "V_tank (m³)":   ("1.0", "Initial Air Volume"),
            },                                            
            "Orifice / Throttle": {
                "A_orif (m²)":   ("1.0", "Orifice Cross Section"),
                "K_in (-)":      ("1.0", "Orifice Head loss - Qp(+)"),
                "K_out (-)":     ("1.0", "Orifice Head loss - Qp(-)"),
            },
        },

        "SurgeTank": {
            "General": {
                "A_tank (m²)":   ("1.0", "Surge Tank Cross Section — set to 0 to use A(z) table"),
                "A_orif (m²)":   ("1.0", "Orifice Cross Section"),
                "K_in (-)":      ("1.0", "Orifice Head loss - Qp(+)"),
                "K_out (-)":     ("1.0", "Orifice Head loss - Qp(-)"),
                "Elevation (m)": ("0.0", "Orifice Elevation"),
            },
            "A(z)": {},
        },
        "PRV": {
            "Kv model": {
                "p_set [bar]": "10.0",
                "blowdown [%]": "8.0",
                "Kv_max [m³·s⁻¹·bar⁻½]": "1.0",
                "ramp width [bar]": "1.0",
                "po [bar]": "0.0",
                "p reseat [bar]": "", # sarebbe un campo disabilitato ma visibile ed aggiornato in funzione di p_set e blowdown
                "Elevation (m)": "0.0",
            },
            "Options and Timing": {
                "τ rate open  [s]": "0.1",
                "τ rate close  [s]": "0.1",
            },
        },
        "Valve": {
            "Hydraulics": {
                "Kv": "1.0",
                "Cv_poly": "",
                "D [m]": "0.0",
                "Elevation (m)": "0.0",
            },
            "Stroking Law": {
                "Exponent N [-]": "2.0",
                "T_start [s]": "0.0",
                "T_stroke [s]": "0.0",
                "y(to) [-]": "0.0",
                "y(t1) [-]": "1.0",
                "Exponent M [-]": "1.0",
            },
            "y(t)": {},
        },
        "CheckValve": {
            "Hydraulics": {
                "D [m]": "0.5",
                "Kv_open [-]": ("0.0", "head loss when open (0 = transparent)"),
                "Elevation (m)": "0.0",
            },
            "Dynamic closure": {
                # u_o (= vo del paper) vive qui, non in Hydraulics: non è un
                # dato dello stazionario ma il fattore di normalizzazione degli
                # assi Thorley (sia X sia Y lo usano).
                "u_o [m/s]": ("1.0", "steady velocity to keep the valve fully open "
                                     "— required to scale the dynamic curve, not optional"),
                # cv_a / cv_b: coefficienti del fit Y = a·X^b. Sempre presenti e
                # sempre visibili; read-only per le famiglie preset (autofill da
                # CHECK_VALVE_DYN_CHAR), editabili solo con family = Custom.
                # I default qui sotto sono placeholder: vengono subito
                # sovrascritti dall'autofill all'apertura della dialog.
                "cv_a": ("3.2239", "Thorley fit  Y = a·X^b   "
                                    "X = (dv/dt)·D/u_o²   Y = v_reverse/u_o at closure"),
                "cv_b": ("0.7585", "Thorley fit  Y = a·X^b   "
                                    "b<1 concave, b>1 convex"),
                "decel_window [s]": ("0.0", "0 = instantaneous derivative; "
                                             ">0 = rolling window length"),
            },
        },
        "Pump": {
            "Hydraulics": {
                "Rated Flow (m³/s)": "0.1",
                "Rated Head (m)": "0.0",
                "Best Efficiency": "0.9",
                "Specific speed Ns": "26.0",
                "Elevation (m)": "0.0",
            },
            "Mechanics": {
                "Rated Speed (rpm)": "0.0",
                "Init. Speed (rpm)": "0.0",
                "Inertia J [kg·m²]": "0.0",
            },
            "Transient": {
                "Transient Type": ("", "1 - Shutdown; 2 - Start"),
                "t start (s)": ("0.0", "transient start time"),
                "Speed ramp (rpm/s)": "0.0",
            },
        },
        "PumpSimp": {
            "Hydraulics": {
                "Rated Flow (m³/s)": "0.1",
                "Rated Head (m)": "0.0",
                "Shutoff Head Hmax (m)":     ("26.0", "H(Q=0) - defines a0 of the parabola"),
                "Runout Flow Qmax (m³/s)":   ("0.25", "Q(H=0) - closes the parabola on the flow side"),
                "Best Efficiency": ("0.7", "BEP - also used for the internal eff(Q) parabola"),
                "Elevation (m)": "0.0",
            },
            "Mechanics": {
                "Rated Speed (rpm)": "0.0",
                "Init. Speed (rpm)": "0.0",
                "Inertia J [kg·m²]": ("1.0", "used only if Transient Type = Trip"),
                "Windage Coeff (-)": ("0.02", "fraction of Tn: T_windage = k * Tn * alpha * |alpha| (0 = disabled)"),
            },
            "Transient": {
                "Transient Type": ("", "1 - Trip (alpha from rotor ODE); 2 - Start (imposed ramp)"),
                "t start (s)": ("0.0", "transient start time"),
                "Speed ramp (rpm/s)": ("0.0", "used only if Transient Type = Start"),
            },
            "Check Valve": {
                "Fwd vel to close (m/s)": ("0.0", "Check valve - forward velocity to close"),
                "ΔH to reopen (m)":       ("0.0", "Check valve - delta head to reopen"),
            },
        },
        "Turbine": {
            "General": {
                "Rated Flow (m³/s)": "0.0",
                "Rated Head (m)": "0.0",
                "Efficiency": "0.9",
                "Elevation (m)": "0.0",
            },
            "Mechanics": {
                "Rated Speed (rpm)": "0.0",
                "Ref. Diameter (m)": "1.0",
                "Inertia J [kg m²]": "0.0",
            },
            "Transient": {
                "Transient Type": ("", "1 - Shutdown; 2 - Act_Governor"),
                "t start (s)": ("0.0", "transient start time"),
                "t ramp (s)": ("0.1",  "transient ramp time"),
                "± dP %": ("0.01", "Load Step % of Rated Output"),
            },
            "Governor": {
                "Tg": ("0.0", "Main Servo Time Constant"),
                "Tr": ("0.0", "Dashpot Time Constant"),
                "Td": ("0.0", "Transient Speed Droop"),
                "bp": ("0.0", "Permanent Speed Droop"),
            },
        },
    }
                        
    
    def __init__(self, node: NodeItem):
        super().__init__()
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        self.node = node
        self.setWindowTitle(f"Edit {node.node_type} #{node.node_id}")
        self.setWindowIcon(_svg_icon(_ICON_APP))
        self.resize(int(self.sf*520), int(self.sf*700))

        # ── layout principale verticale ───────────────────────
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # ── header fisso: ID_Node + Pipes in/out (sempre visibili) ──
        header = QWidget()
        header_layout = QFormLayout(header)
        header_layout.setContentsMargins(int(self.sf*12), int(self.sf*12), 
                                         int(self.sf*12), int(self.sf*8))
        header_layout.setSpacing(int(self.sf*6))

        self.ed_name = QLineEdit(node.name)
        self.ed_name.setReadOnly(True)
        self.ed_name.setStyleSheet(f"background-color: {P['bg']}; color: {P['muted']};")
        header_layout.addRow("ID_Node:", self.ed_name)

        lim_in  = str(node.max_in)  if node.max_in  is not None else "∞"
        lim_out = str(node.max_out) if node.max_out is not None else "∞"

        ed_in = QLineEdit(f"{len(node.pipes_in)} / {lim_in}")
        ed_in.setReadOnly(True)
        ed_in.setStyleSheet(f"background-color: {P['bg']}; color: {P['muted']};")

        ed_out = QLineEdit(f"{len(node.pipes_out)} / {lim_out}")
        ed_out.setReadOnly(True)
        ed_out.setStyleSheet(f"background-color: {P['bg']}; color: {P['muted']};")

        header_layout.addRow("Pipes in  (active/max):", ed_in)
        header_layout.addRow("Pipes out (active/max):", ed_out)
        header_layout.addRow(" ", QLabel())   # ← riga vuota spaziatrice

        outer_layout.addWidget(header)

        # ── corpo: tab dinamiche (o form singolo se 1 categoria) ──
        self.extra: dict[str, QLineEdit] = {}
        categories = self._defaults.get(node.node_type, {})

        if len(categories) <= 1:
            # una sola categoria → niente tab, form diretto in scroll
            tab_name, fields = next(iter(categories.items()), ("", {}))
            body = self._build_scroll_form(fields, tab_name)
            outer_layout.addWidget(body, stretch=1)
        else:
            # più categorie → QTabWidget, una tab per categoria
            tabs = QTabWidget()
            tabs.setStyleSheet(TAB_STYLE_2)
            for tab_name, fields in categories.items():
                page = self._build_scroll_form(fields, tab_name)
                tabs.addTab(page, tab_name)
            outer_layout.addWidget(tabs, stretch=1)

        self._apply_validators()

        # Valve: ora che TUTTE le tab esistono (Exponent N sta in "Stroking
        # Law", costruita dopo "Hydraulics") si allinea lo stato abilitato
        # di Kv ed Exponent N al contenuto di Cv_poly.
        if node.node_type == "Valve" and hasattr(self, "_sync_cv_dependents"):
            self._sync_cv_dependents(self.extra["Cv_poly"].text())
        # ── footer fisso: Help / OK / Close ───────────────────
        footer = QWidget()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(int(self.sf*12), int(self.sf*8), 
                                         int(self.sf*12), int(self.sf*12))

        btn_help = QPushButton(" Help")
        btn_help.setFlat(True)
        btn_help.setIcon(_svg_icon(_ICON_MANUAL))
        btn_help.setIconSize(QSize(int(self.sf*45), int(self.sf*45)))
        btn_help.clicked.connect(self._show_help)
        footer_layout.addWidget(btn_help)

        self.btn_plot = QPushButton(" Plot")
        self.btn_plot.setFlat(True)
        self.btn_plot.setIcon(_svg_icon(_ICON_CURVE))
        self.btn_plot.setIconSize(QSize(int(self.sf*45), int(self.sf*45)))
        self.btn_plot.setToolTip("Preview of the node's characteristic curve")
        self.btn_plot.clicked.connect(lambda: show_node_curve(self))
        self.btn_plot.setVisible(node.node_type in NODE_HAS_CURVE)
        footer_layout.addWidget(self.btn_plot)

        footer_layout.addStretch()

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(" Ok")
        bb.button(QDialogButtonBox.Ok).setIcon(_svg_icon(_ICON_OK))
        bb.button(QDialogButtonBox.Ok).setIconSize(QSize(int(self.sf*32), int(self.sf*32)))
        bb.button(QDialogButtonBox.Ok).setFlat(True)
        bb.button(QDialogButtonBox.Cancel).setText(" Close")
        bb.button(QDialogButtonBox.Cancel).setIcon(_svg_icon(_ICON_CLOSE))
        bb.button(QDialogButtonBox.Cancel).setIconSize(QSize(int(self.sf*32), int(self.sf*32)))
        bb.button(QDialogButtonBox.Cancel).setFlat(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        footer_layout.addWidget(bb)

        outer_layout.addWidget(footer)
        
    # ── applicazione validator per nodes ──
    def _apply_validators(self):
        POSITIVE_FIELDS = {
            "Kv", "D [m]", "T_stroke [s]", "Rated Flow (m³/s)",
            "Rated Head (m)", "Rated Speed (rpm)", "Inertia J [kg·m²]",
            "Specific speed Ns", "Best Efficiency", "p_set [bar]",
            "blowdown [%]", "Kv_max [m³·s⁻¹·bar⁻½]", "ramp width [bar]",
            "po [bar]", "τ rate open  [s]", "τ rate close  [s]",
            "n_poly (-)", "V_tank (m³)", "A_tank (m²)", "A_orif (m²)",
            "K_in (-)", "K_out (-)",
            "Shutoff Head Hmax (m)", "Runout Flow Qmax (m³/s)", "Windage Coeff (-)",
            "Kv_open [-]", "u_o [m/s]", "decel_window [s]",
            "cv_a",   # coefficiente a del fit Y = a·X^b, deve essere > 0
        }
        ANY_FLOAT_FIELDS = {
            "T_start [s]", "t start (s)", "Elevation (m)",
            "Q_node (m³/s)", "Water Level (m.asl)",
            "y(to) [-]", "y(t1) [-]", "Exponent N [-]", "Exponent M [-]",
            "Initial Zo (m.asl)",
            "Fwd vel to close (m/s)", "ΔH to reopen (m)",   # possono essere negativi/zero
            "cv_b",   # esponente b del fit: nei preset ~0.72–1.47, libero in Custom
        }
        for label, ed in self.extra.items():
            if label in POSITIVE_FIELDS:
                ed.setValidator(_num_validator(0.0, 1e12, 6))
            elif label in ANY_FLOAT_FIELDS:
                ed.setValidator(_num_validator())

    # ── helper: costruisce uno scroll+form a partire da un dict ──
    def _project_folder(self) -> str | None:
        """
        Cartella del progetto = cartella del file .json corrente.
        None se il progetto non è mai stato salvato — in quel caso
        non c'è una cartella di riferimento sensata per cercare gli xlsx.
        """
        project_path = self.node.scene().project_path
        if not project_path:
            return None
        folder = os.path.dirname(os.path.abspath(project_path))
        return folder if os.path.isdir(folder) else None
    
    def _build_scroll_form(self, fields: dict, tab_name: str = "") -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
    
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(int(self.sf*12), int(self.sf*10), 
                                int(self.sf*32), int(self.sf*10))
        form.setSpacing(int(self.sf*8))
    
        for label, default in fields.items():
            if isinstance(default, tuple):
                value, placeholder = default
            else:
                value, placeholder = default, ""
            ed = QLineEdit(str(self.node.properties.get(label, value)))
            if placeholder:
                ed.setPlaceholderText(placeholder)
            self.extra[label] = ed
            form.addRow(label + ":", ed)
    
        # ── widget extra specifiche per questa tab ────────────────
        if self.node.node_type == "Valve" and tab_name == "Hydraulics":
            self.resize(int(self.sf*520), int(self.sf*770))
            # Cv_poly: nessun validator float — è una lista di coefficienti separati da virgola
            ed_cv = self.extra.get("Cv_poly")
            if ed_cv is not None:
                ed_cv.setPlaceholderText(
                    "e.g. 2.5, 1.0  →  Cv = 2.5·y + 1.0·y²  (empty: use Kv)")

                # ── tipo valvola da database (valve_presets.py) ──────────
                # Stesso schema della "Valve family" della CheckValve:
                # preset → Cv_poly compilato in automatico e read-only;
                # Custom → Cv_poly editabile, valori lasciati com'erano
                # (si parte dal preset appena lasciato), oppure vuoto = Kv.
                self.valve_preset = QComboBox()
                self.valve_preset.addItems(list(VALVE_CV_PRESETS) + [VALVE_PRESET_CUSTOM])
                for i in range(self.valve_preset.count()):
                    self.valve_preset.setItemData(
                        i, preset_description(self.valve_preset.itemText(i)),
                        Qt.ToolTipRole)

                # il tipo valvola NON è salvato nelle properties: si
                # riconosce dai coefficienti di Cv_poly (unica fonte del
                # dato). Coefficienti non in database o vuoti → Custom.
                current = match_preset(ed_cv.text()) or VALVE_PRESET_CUSTOM
                self.valve_preset.setCurrentIndex(self.valve_preset.findText(current))

                # riga informativa (fonte, definizione di y, avvertenze)
                self.valve_preset_info = QLabel()
                self.valve_preset_info.setWordWrap(True)
                self.valve_preset_info.setStyleSheet(f"color: {P['muted']};")

                # prima riga del form, sopra Kv / Cv_poly
                form.insertRow(0, "Valve type:", self.valve_preset)
                form.insertRow(1, "", self.valve_preset_info)

                # Kv ed Exponent N (K(y) = Kv/y^N) governano solo se Cv_poly
                # e' vuoto: quando Cv_poly e' compilato si disabilitano (i
                # valori restano nel file, inattivi). Lo stato segue il TESTO
                # di Cv_poly, non la combobox: copre preset, Custom con
                # coefficienti scritti a mano e Custom vuoto con un'unica regola.
                # I campi si cercano in self.extra a ogni chiamata e non si
                # catturano qui: Exponent N sta nella tab "Stroking Law",
                # costruita DOPO questa, e ora non esiste ancora. La prima
                # sincronizzazione completa la fa __init__ a tab costruite.
                def _sync_kv_enabled(text):
                    cv_active = bool(text.strip())
                    for key in ("Kv", "Exponent N [-]"):
                        ed = self.extra.get(key)
                        if ed is None:
                            continue
                        ed.setEnabled(not cv_active)
                        ed.setToolTip(
                            "Inactive: the valve is defined by Cv_poly" if cv_active else "")

                self._sync_cv_dependents = _sync_kv_enabled

                def _apply_valve_preset(name, ed_cv=ed_cv, initial=False):
                    preset = VALVE_CV_PRESETS.get(name)
                    if preset is None:                     # Custom
                        ed_cv.setReadOnly(False)
                        # Scelta esplicita di Custom da parte dell'utente:
                        # si azzera Cv_poly e si torna al modello Kv. MAI
                        # all'apertura (initial=True): un file con
                        # coefficienti non di libreria si apre come Custom,
                        # e azzerarli li cancellerebbe senza avviso.
                        if not initial:
                            ed_cv.clear()
                    else:
                        ed_cv.setText(cv_poly_string(preset["coeffs"]))
                        ed_cv.setReadOnly(True)
                    self.valve_preset_info.setText(preset_description(name))
                    ro_style = f"QLineEdit:read-only {{ background:{P['bg']}; color:{P['muted']}; }}"
                    ed_cv.setStyleSheet(ro_style)

                ed_cv.textChanged.connect(_sync_kv_enabled)
                self.valve_preset.currentTextChanged.connect(_apply_valve_preset)
                _apply_valve_preset(self.valve_preset.currentText(), initial=True)   # stato iniziale
                _sync_kv_enabled(ed_cv.text())

        elif self.node.node_type == "Valve" and tab_name == "Stroking Law":
            self.stroke_law = QComboBox()
            self.stroke_law.addItems([
                'stroking law: linear',
                'stroking law: power',
                'stroking law: sigmoid',
                'stroking law: table',
            ])
            self.stroke_law.setCurrentText(
                self.node.properties.get("stroke_law", "stroking law: linear"))
            form.addRow("Stroking Law:", self.stroke_law)

        elif self.node.node_type == "Valve" and tab_name == "y(t)":
            self.stroke = StrokeLawTable()
            y_t_law = self.node.properties.get("y_t_law")
            if y_t_law:
                self.stroke.set_stroke_law(y_t_law["t"], y_t_law["y"])
            form.addRow(self.stroke)

        elif self.node.node_type == "CheckValve":
            self.resize(int(self.sf*600), int(self.sf*624))
            if tab_name == "Dynamic closure":
                # La combobox vive in questo tab (non in Hydraulics) perché deve
                # pilotare cv_a / cv_b, che il loop generico ha appena creato in
                # self.extra *in questa stessa chiamata*. Nel tab Hydraulics,
                # costruito prima, quei campi non esisterebbero ancora.
                self.checkvalve_family = QComboBox()
                # "Custom" in coda alle famiglie preset
                self.checkvalve_family.addItems(list(CHECK_VALVE_FAMILIES) + ["Custom"])
                current = self.node.properties.get("valve_family", CHECK_VALVE_FAMILIES[0])
                idx = self.checkvalve_family.findText(current)
                if idx >= 0:
                    self.checkvalve_family.setCurrentIndex(idx)
                # inserisco la combobox come PRIMA riga del form (sopra u_o/cv_a/...)
                form.insertRow(0, "Valve family:", self.checkvalve_family)

                ed_a = self.extra["cv_a"]
                ed_b = self.extra["cv_b"]

                def _apply_family(name, ed_a=ed_a, ed_b=ed_b):
                    """Preset → autofill (a,b) da CHECK_VALVE_DYN_CHAR + read-only.
                    Custom → campi editabili, valori correnti lasciati com'erano
                    (ereditati dal preset appena lasciato)."""
                    if name == "Custom":
                        ed_a.setReadOnly(False)
                        ed_b.setReadOnly(False)
                        # niente reset: i valori restano quelli mostrati, così
                        # l'utente parte dal preset precedente e lo ritocca
                    else:
                        coeff = CHECK_VALVE_DYN_CHAR.get(name)
                        if coeff is not None:
                            ed_a.setText(f"{coeff['a']}")
                            ed_b.setText(f"{coeff['b']}")
                        ed_a.setReadOnly(True)
                        ed_b.setReadOnly(True)
                    # feedback visivo dello stato read-only
                    ro_style = f"QLineEdit:read-only {{ background:{P['bg']}; color:{P['muted']}; }}"
                    ed_a.setStyleSheet(ro_style)
                    ed_b.setStyleSheet(ro_style)

                self.checkvalve_family.currentTextChanged.connect(_apply_family)
                # stato iniziale coerente all'apertura della dialog
                _apply_family(self.checkvalve_family.currentText())

        elif self.node.node_type == "WaterTank":
            self.resize(int(self.sf*540), int(self.sf*440))

        elif self.node.node_type == "AirTank":
            self.resize(int(self.sf*640), int(self.sf*640))
        
        elif self.node.node_type == "Junction":
            self.resize(int(self.sf*540), int(self.sf*440))
            
        elif self.node.node_type == "Turbine":
            self.resize(int(self.sf*740), int(self.sf*840))
            if tab_name == "General":
                self.hillchart = QComboBox()
                # ==== TEMPORARY PER FARE ELENCO EXCEL DEL COMBIBOX
                folder = self._project_folder()
                
                xlsx_files = []
                if folder:
                    xlsx_files = sorted(
                        f for f in os.listdir(folder)
                        if f.lower().endswith(".xlsx")                         
                        and not f.startswith("~$")  # esclude i lock-file di Excel
                        and turbine_xlsx_quick_check(os.path.join(folder, f))
                    )
                
                if xlsx_files:
                    self.hillchart.addItems(xlsx_files)
                else:
                    self.hillchart.addItem("— no .xlsx file found —")
                    self.hillchart.setEnabled(False)
                
                # round-trip: se il nodo ha già un curve_file salvato, riselezionalo
                current = self.node.properties.get("hillchart", "")
                idx = self.hillchart.findText(current)
                if idx >= 0:
                    self.hillchart.setCurrentIndex(idx)
                
                form.addRow("Hillchart file:", self.hillchart)

            elif tab_name == "Transient":
                self.stroke = StrokeLawTable()
                y_t_law = self.node.properties.get("y_t_law")
                if y_t_law:
                    self.stroke.set_stroke_law(y_t_law["t"], y_t_law["y"])
                form.addRow(self.stroke)

        elif self.node.node_type == "Pump": 
            self.resize(int(self.sf*640), int(self.sf*640))
            if tab_name == "Mechanics":
                self.cb_check_valve = QCheckBox("Check valve downstream")
                self.cb_check_valve.setChecked(
                    self.node.properties.get("check_valve", False))
                form.addRow(self.cb_check_valve)
                self.cb_check_valve.setVisible(False)

        elif self.node.node_type == "PumpSimp":
            self.resize(int(self.sf*800), int(self.sf*640))
            if tab_name == "Check Valve":
                # i 2 campi sono già stati creati sopra dal loop su `fields`
                # (self.extra["Fwd vel to close (m/s)"], self.extra["ΔH to reopen (m)"])
                ed_vel = self.extra["Fwd vel to close (m/s)"]
                ed_dh  = self.extra["ΔH to reopen (m)"]

                self.cb_check_valve = QCheckBox("Model combined check valve")
                self.cb_check_valve.setChecked(
                    self.node.properties.get("check_valve", False))
                #self.cb_check_valve.setVisible(False)
                form.addRow(self.cb_check_valve)

                def _toggle_checkvalve_fields(checked, form=form, ed_vel=ed_vel, ed_dh=ed_dh):
                    for ed in (ed_vel, ed_dh):
                        if hasattr(form, "setRowVisible"):   # PySide6 >= 5.15
                            form.setRowVisible(ed, checked)
                        else:
                            ed.setVisible(checked)
                            lbl = form.labelForField(ed)
                            if lbl is not None:
                                lbl.setVisible(checked)

                self.cb_check_valve.toggled.connect(_toggle_checkvalve_fields)
                _toggle_checkvalve_fields(self.cb_check_valve.isChecked())   # allinea stato iniziale

        elif self.node.node_type == "SurgeTank" and tab_name == "General":
            self.wc_inertia = QCheckBox("Compute Water Column Inertia")
            self.wc_inertia.setChecked(
                self.node.properties.get("wc_inertia", False))
            form.addRow(self.wc_inertia)

        elif self.node.node_type == "SurgeTank" and tab_name == "A(z)":
            self.area_table = AreaLawTable()
            z_A_law = self.node.properties.get("z_A_law")
            if z_A_law:
                self.area_table.set_area_law(z_A_law["z"], z_A_law["A"])
            form.addRow(self.area_table)
            
        elif self.node.node_type == "PRV":
            if tab_name == "Kv model":   
                ed_pset     = self.extra["p_set [bar]"]
                ed_blowdown = self.extra["blowdown [%]"]
                ed_preseat  = self.extra["p reseat [bar]"]
        
                ed_preseat.setReadOnly(True)
                ed_preseat.setStyleSheet(f"background: {P['bg']}; color: {P['muted']};")
        
                def _update_preseat():
                    try:
                        p_set    = float(ed_pset.text())
                        blowdown = float(ed_blowdown.text())
                        ed_preseat.setText(f"{p_set * (1.0 - blowdown / 100.0):.4f}")
                    except ValueError:
                        ed_preseat.setText("—")
        
                ed_pset.textChanged.connect(_update_preseat)
                ed_blowdown.textChanged.connect(_update_preseat)
                _update_preseat()   # popola subito all'apertura del dialog
            elif tab_name == "Options and Timing":
                self.slew_rate = QCheckBox("Slew rate active")
                self.slew_rate.setChecked(self.node.properties.get("Slew rate active", True))
                self.ter_valve = QCheckBox("Terminal valve")
                self.ter_valve.setChecked(self.node.properties.get("Terminal valve",   False))
                form.addRow(self.slew_rate)
                form.addRow(self.ter_valve)
   
        scroll.setWidget(page)
        return scroll
    
    def _show_help(self):
        md_path = os.path.join(_help_dir(), f"{self.node.node_type.lower()}.md")
        if os.path.isfile(md_path):
            HelpDialog(self.node.node_type, parent=self).exec()
            return

        help_text = {
            "WaterTank": "Constant or variable level reservoir. "
                        "Set the water level and the pipe connection elevation.",
            "Junction":  "Junction node: mass conservation. "
                        "Q_node positive = inflow, negative = outflow.",
            "Valve":     "Valve with configurable stroking law "
                        "(linear/power/sigmoid). Kv and D define the head loss.",
            "CheckValve": "Standalone non-return valve. Binary automaton (open/closed), "
                        "closure threshold from a dynamic characteristic curve "
                        "(Thorley/Provoost/Koetzier, power-law fit per valve family) "
                        "instead of a fixed velocity — no disc mass/inertia required.",
            "Pump":      "Centrifugal pump. Hydraulics tab defines the rated point, "
                        "Mechanics the inertia, Transient the maneuver.",
            "PumpSimp":  "Simplified pump: polynomial H(Q) curve (no Suter database), "
                        "closed-form quadratic BC. Optional check valve (binary, with "
                        "hysteresis) to block reverse flow.",
            "SurgeTank": "Constant cross-section surge tank with throttle orifice. "
                        "No Option to account for water column inertia (L/gA)dQp/dt.",
            "AirTank": "Constant cross-section surge tank with throttle orifice. "
                        "No Option to account for water column inertia (L/gA)dQp/dt.",
            "Turbine":  "Reaction Turbine Francis Type"
                        "Include Inertia and Governor.",
            "PRV":      "Pressure rlief Valve Model: Q = Kv * sqrt(p - po)"
                        "Includes hysteresis and slew rates during open/close.",
        }
        QMessageBox.information(self, f"Help — {self.node.node_type}",
            help_text.get(self.node.node_type, "No help available."))

    def accept(self):
        # ── snapshot PRIMA di qualsiasi modifica (screening livello-1) ──
        # Se, premendo OK, nulla è cambiato rispetto a com'era all'apertura,
        # lo steady_state NON va invalidato. Copia profonda perché alcune
        # properties sono dict annidati (z_A_law, y_t_law, ...).
        old_name       = self.node.name
        old_properties = copy.deepcopy(self.node.properties)

        self.node.name = self.ed_name.text()
        scene = self.node.scene()
        for label, ed in self.extra.items():
            self.node.properties[label] = ed.text()
        if self.node.node_type == "Pump":
            self.node.properties["check_valve"] = self.cb_check_valve.isChecked()

        elif self.node.node_type == "PumpSimp":
            self.node.properties["check_valve"] = self.cb_check_valve.isChecked()
            try:
                Qn   = float(self.extra["Rated Flow (m³/s)"].text())
                Hn   = float(self.extra["Rated Head (m)"].text())
                Hmax = float(self.extra["Shutoff Head Hmax (m)"].text())
                Qmax = float(self.extra["Runout Flow Qmax (m³/s)"].text())
            except ValueError:
                QMessageBox.warning(self, "PumpSimp curve", "Invalid numeric values.")
                return
            if not (Hmax > Hn > 0 and Qmax > Qn > 0):
                QMessageBox.warning(self, "PumpSimp curve",
                    "Hmax must be > Rated Head > 0 and Qmax > Rated Flow > 0\n"
                    "for a physically sensible, decreasing H(Q) parabola.")
                return

        elif self.node.node_type == "SurgeTank":
            self.node.properties["wc_inertia"] = self.wc_inertia.isChecked()
            try:
                A_tank_val = float(self.extra["A_tank (m²)"].text())
            except ValueError:
                A_tank_val = None
            if A_tank_val == 0.0:
                try:
                    z_list, A_list = self.area_table.read_area_law()
                except ValueError as e:
                    QMessageBox.warning(self, "Surge Tank A(z)", str(e))
                    return
                self.node.properties["z_A_law"] = {"z": z_list, "A": A_list}
            else:
                self.node.properties.pop("z_A_law", None)  # pulizia se A_tank torna > 0
            
        elif self.node.node_type == "PRV":
            self.node.properties['Slew rate active'] = self.slew_rate.isChecked()
            self.node.properties['Terminal valve']   = self.ter_valve.isChecked()
            
        elif self.node.node_type == "Valve":
            # NB: il tipo valvola scelto nella combobox NON viene salvato:
            # l'unico dato è Cv_poly, e la combobox si ricostruisce dai
            # coefficienti all'apertura (match_preset). Così un futuro
            # cambio dei coefficienti nel database non altera i progetti
            # salvati (riproducibilità) e rinominare un preset non rompe nulla.
            self.node.properties["stroke_law"] = self.stroke_law.currentText()
            if self.stroke_law.currentText() == "stroking law: table":
                try:
                    t_wg, y_wg = self.stroke.read_stroke_law()
                except ValueError as e:
                    QMessageBox.warning(self, "Valve stroking law", str(e))
                    return
                self.node.properties["y_t_law"] = {"t": t_wg, "y": y_wg}
            else:
                self.node.properties.pop("y_t_law", None)  # pulizia se cambia modalità

            # ── validazione Cv_poly ───────────────────────────────
            cv_str = self.node.properties.get("Cv_poly", "").strip()
            if cv_str:
                try:
                    coeffs = [float(c) for c in cv_str.split(",")]
                    if not coeffs:
                        raise ValueError("empty list")
                    # test su y=0.5 per intercettare errori di parsing
                    coeffs_np = list(reversed(coeffs)) + [0.0]
                    np.polyval(coeffs_np, 0.5)
                except Exception as e:
                    QMessageBox.warning(self, "Cv polynomial",
                        f"Invalid format: {e}\n\n"
                        "Enter comma-separated coefficients.\n"
                        "Example: 2.5, 1.0  →  Cv = 2.5·y + 1.0·y²")
                    return

        elif self.node.node_type == "Turbine":
            if not self.hillchart.isEnabled():
                QMessageBox.warning(self, "Hillchart file",
                    "No Q11/T11 curve file selected.\n"
                    "Add an .xlsx file with N11_Q11/N11_T11 sheets "
                    "to the project folder.")
                return
        
            curve_file = self.hillchart.currentText()
            folder = self._project_folder()
            full_path = os.path.join(folder, curve_file)
        
            errors = validate_turbine_curve_file(full_path)
            if errors:
                QMessageBox.warning(self, "Hillchart file",
                    "The selected file is not valid:\n\n" + "\n".join(f"• {e}" for e in errors))
                return
        
            self.node.properties["hillchart"] = curve_file
        
            try:
                t_wg, y_wg = self.stroke.read_stroke_law()
            except ValueError as e:
                QMessageBox.warning(self, "Wicket gate stroking law", str(e))
                return
            self.node.properties["y_t_law"] = {"t": t_wg, "y": y_wg}
            
        elif self.node.node_type == "CheckValve":
            # cv_a / cv_b sono già stati salvati dal loop generico su self.extra
            # (leggono il testo dei QLineEdit). Qui validiamo che siano numeri
            # usabili dalla curva Y = a·X^b: per i preset è garantito (autofill),
            # ma con family = Custom l'utente può aver scritto qualsiasi cosa.
            try:
                a_val = float(self.extra["cv_a"].text())
                b_val = float(self.extra["cv_b"].text())
            except (ValueError, KeyError):
                QMessageBox.warning(
                    self, "Check valve — dynamic curve",
                    "Coefficients a and b (Y = a·X^b) must be valid numbers.")
                return
            if a_val <= 0.0:
                QMessageBox.warning(
                    self, "Check valve — dynamic curve",
                    "Coefficient a must be > 0 (Y = a·X^b).")
                return
            self.node.properties["valve_family"] = self.checkvalve_family.currentText()

        elif self.node.node_type == "WaterTank":
            pass

        # ── screening livello-1: invalida steady solo se qualcosa è cambiato ──
        # A questo punto tutti i rami type-specific hanno già scritto le loro
        # properties, quindi il confronto è completo. Premere OK senza modifiche
        # lascia lo steady_state (e unsaved_changes) intatti.
        changed = (self.node.name != old_name or
                   self.node.properties != old_properties)
        if changed:
            scene.steady_state_valid = False
            scene.unsaved_changes    = True

        super().accept()


# ─────────────────────────────────────────────
#  Dialog proprietà pipe
# ─────────────────────────────────────────────
class PipeDialog(QDialog):
    def __init__(self, pipe: PipeItem):
        super().__init__()
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        self.pipe = pipe
        self.setWindowTitle(
            f"Pipe #{pipe.pipe_id}  "
            f"({pipe.node_out.name} → {pipe.node_in.name})")
        self.setMinimumWidth(int(self.sf*450))
        self.setWindowIcon(_svg_icon(_ICON_APP))
        layout = QFormLayout(self)
        self.ed_diam  = QLineEdit(str(pipe.diameter_m))
        self.ed_len   = QLineEdit(str(pipe.length_m))
        self.ed_rough = QLineEdit(str(pipe.manning))
        self.ed_wave  = QLineEdit(str(pipe.wave_speed_design))
        self.ed_ht0   = QLineEdit(str(pipe.ht0))
        self.ed_qt0   = QLineEdit(str(pipe.qt0))
        
        layout.addRow("Diameter (m):", self.ed_diam)
        layout.addRow("Length (m):", self.ed_len)
        layout.addRow("Manning (m):",  self.ed_rough)
        layout.addRow("Wave Speed (m/s):",  self.ed_wave)
        layout.addRow("H(to) (m):",  self.ed_ht0)
        layout.addRow("Q(to) (m³/s):",  self.ed_qt0)        
        layout.addRow("  ", QLabel())

        # ── footer fisso: Help / OK / Close (stesso pattern di NodeDialog) ──
        footer = QWidget()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(int(self.sf*12), int(self.sf*8),
                                         int(self.sf*12), int(self.sf*12))

        btn_help = QPushButton(" Help")
        btn_help.setFlat(True)
        btn_help.setIcon(_svg_icon(_ICON_MANUAL))
        btn_help.setIconSize(QSize(int(self.sf*45), int(self.sf*45)))
        btn_help.clicked.connect(self._show_help)
        footer_layout.addWidget(btn_help)

        footer_layout.addStretch()

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(" Ok")
        bb.button(QDialogButtonBox.Ok).setFlat(True)
        bb.button(QDialogButtonBox.Ok).setIcon(_svg_icon(_ICON_OK))
        bb.button(QDialogButtonBox.Ok).setIconSize(QSize(int(self.sf*32), int(self.sf*32)))
        
        bb.button(QDialogButtonBox.Cancel).setText(" Close")
        bb.button(QDialogButtonBox.Cancel).setFlat(True)
        bb.button(QDialogButtonBox.Cancel).setIcon(_svg_icon(_ICON_CLOSE))
        bb.button(QDialogButtonBox.Cancel).setIconSize(QSize(int(self.sf*32), int(self.sf*32)))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        footer_layout.addWidget(bb)

        layout.addRow(footer)
        self._apply_validators()

    def _show_help(self):
        HelpDialog("Pipe", parent=self).exec()


    def _apply_validators(self):
        v_pos = _num_validator(0.0, 1e12, 6)
        v_any = _num_validator()
        self.ed_diam.setValidator(v_pos)
        self.ed_len.setValidator(v_pos)
        self.ed_rough.setValidator(v_pos)
        self.ed_wave.setValidator(v_pos)
        self.ed_ht0.setValidator(v_any)
        self.ed_qt0.setValidator(v_any)

    def accept(self):
        scene = self.pipe.node_a.scene()
    
        # ── salva TUTTI i valori PRIMA di sovrascriverli ──────────
        old_diameter          = self.pipe.diameter_m
        old_length            = self.pipe.length_m
        old_manning           = self.pipe.manning
        old_wave_speed_design = self.pipe.wave_speed_design
        old_ht0               = self.pipe.ht0
        old_qt0               = self.pipe.qt0
    
        try:
            self.pipe.diameter_m         = float(self.ed_diam.text())
            self.pipe.length_m           = float(self.ed_len.text())
            self.pipe.manning            = float(self.ed_rough.text())
            self.pipe.wave_speed_design  = float(self.ed_wave.text())
            self.pipe.ht0                = float(self.ed_ht0.text())
            self.pipe.qt0                = float(self.ed_qt0.text())
        except ValueError:
            QMessageBox.warning(self, "Invalid input",
                "One or more fields contain non-numeric values.")
            return   # resta aperta, l'utente corregge
    
        # ── mesh: si invalida solo se cambiano i campi che la governano ──
        # NB: confrontiamo wave_speed_design (il target fisico), non
        # wave_speed (che è il valore corretto dal solver e cambia da
        # solo ad ogni mesh — non è quello che l'utente sta editando qui)
        mesh_sensitive_changed = (
            self.pipe.length_m          != old_length or
            self.pipe.wave_speed_design != old_wave_speed_design
        )
    
        # ── steady state: screening livello-1 — si invalida solo se un
        # QUALSIASI campo è realmente cambiato. Premere OK senza aver
        # modificato nulla NON deve invalidare lo steady (né la mesh).
        any_field_changed = (
            self.pipe.diameter_m         != old_diameter          or
            self.pipe.length_m           != old_length            or
            self.pipe.manning            != old_manning           or
            self.pipe.wave_speed_design  != old_wave_speed_design or
            self.pipe.ht0                != old_ht0                or
            self.pipe.qt0                != old_qt0
        )
    
        if any_field_changed:
            scene.unsaved_changes = True
        if mesh_sensitive_changed:
            scene.mesh_valid         = False
            scene.mesh_dt            = None   # la cache dt non è più valida
        if any_field_changed:
            scene.steady_state_valid = False
    
        super().accept()

# ─────────────────────────────────────────────
#  Dialog collega nodi per ID
# ─────────────────────────────────────────────
class ConnectByIdDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Join Nodes")
        layout = QFormLayout(self)
        self.sb_a = QSpinBox(); self.sb_a.setRange(1, 9999)
        self.sb_b = QSpinBox(); self.sb_b.setRange(1, 9999)
        layout.addRow("ID node origin (OUT):", self.sb_a)
        layout.addRow("ID node end    (IN):",  self.sb_b)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        layout.addRow(bb)


# ─────────────────────────────────────────────
#  HydraulicScene
# ─────────────────────────────────────────────
class HydraulicScene(QGraphicsScene):

    # emesso ogni volta che la lista pipes cambia (creazione o distruzione)
    pipes_changed = Signal(list)  # payload: lista corrente di PipeItem
    nodes_changed = Signal(list)  # payload: lista corrente di NodeItem

    def __init__(self):
        super().__init__()
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        self._node_counter = 1   # parte da 1: 0 = "assente" nella matrice
        self._pipe_counter = 1
        self.nodes: dict[int, NodeItem] = {}
        self.pipes: list[PipeItem] = []

        self._connecting_from: NodeItem | None = None
        self._temp_line: QGraphicsLineItem | None = None

        self.mesh_valid         = False   # True dopo _mesh()
        self.mesh_dt            = None    # dt globale dell'ultima mesh applicata
                                          # (None = nessuna mesh valida). Serve a
                                          # salvarlo nel json e a riscriverlo nel
                                          # lineEdit al reload di una mesh cache.
        self.steady_state_valid = False   # True dopo stabilization
        self.unsaved_changes = False

        # Annotazioni sul canvas: due flag indipendenti (pipe / nodi).
        # Stanno sulla scena e non sulla MainWindow perche' devono valere
        # anche per gli elementi creati DOPO l'accensione.
        self.annot_pipes = False
        self.annot_nodes = False

        # Memoria di copia di un nodo (non la clipboard di sistema).
        # Vive sulla SCENA e non sulla MainWindow perche' i due menu che
        # la usano stanno qui: NodeItem.contextMenuEvent la scrive,
        # HydraulicScene.contextMenuEvent la legge. Passare dalla
        # MainWindow costringerebbe gli item a risalire ai parent.
        # Viene svuotata su New / Open / Close: un nodo copiato da un
        # altro progetto porterebbe con se' un 'hillchart' che punta a un
        # .xlsx inesistente nella cartella di destinazione.
        self.node_clipboard: dict | None = None
        self.project_path: str | None = None   # cartella di riferimento per asset esterni (xlsx curve, ecc.)
        
        self.width  = int(self.sf*3600)
        self.height = int(self.sf*2400)
        self.square = int(self.sf*40)

        self.setSceneRect(0, 0, self.width, self.height)
        
        self._draw_grid()

    def apply_annotations(self):
        """
        Propaga lo stato dei due flag a tutti gli elementi.

        Idempotente e a basso costo: si puo' richiamare liberamente sui
        segnali nodes_changed / pipes_changed, cosi' un nodo aggiunto con
        le annotazioni gia' accese nasce con la sua etichetta.
        """
        for node in self.nodes.values():
            node.set_annotation_visible(self.annot_nodes)
        for pipe in self.pipes:
            pipe.set_annotation_visible(self.annot_pipes)

    def _draw_grid(self):
        pen = QPen(QColor("#dde"), 1, Qt.DotLine)
        for x in range(0, self.width + 1, self.square):
            self.addLine(x, 0, x, self.height, pen).setZValue(-2)
        for y in range(0, self.height+1, self.square):
            self.addLine(0, y, self.width, y, pen).setZValue(-2)

    # ── nodi ──────────────────────────────────
    def add_node(self, node_type: str, x: float, y: float) -> NodeItem:
        node = NodeItem(node_type, self._node_counter, x, y)
        self._node_counter += 1
        self.nodes[node.node_id] = node
        self.addItem(node)
        self.nodes_changed.emit(list(self.nodes.values()))
        return node

    def remove_node(self, node: NodeItem):
        for pipe in list(node.pipes):
            self._remove_pipe(pipe)
        self.removeItem(node)
        del self.nodes[node.node_id]
        self.nodes_changed.emit(list(self.nodes.values()))

    # ── pipes ─────────────────────────────────
    # ── cancellazione da tastiera ─────────────────
    def keyPressEvent(self, event):
        """
        Canc / Backspace elimina la selezione.

        Backspace oltre a Canc perche' sulle tastiere Apple il tasto grande e'
        Backspace e un Canc vero spesso non c'e'.
        """
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            # in modalita' connessione il tasto significa "annulla", non
            # "cancella": e' la stessa cosa che fa gia' il tasto destro
            if self._connecting_from is not None:
                self.cancel_connection()
                event.accept()
                return
            self.delete_selection()
            event.accept()
            return
        super().keyPressEvent(event)

    def delete_selection(self):
        """
        Elimina nodi e pipe selezionati.

        Due accortezze necessarie:

        1) I nodi si eliminano PRIMA dei pipe. remove_node() si porta dietro i
           pipe collegati, quindi un pipe selezionato insieme al suo nodo
           risulterebbe gia' rimosso quando arriva il suo turno, e
           _remove_pipe() fallirebbe sulla list.remove(). Il controllo di
           appartenenza a self.pipes evita la doppia rimozione.

        2) Il conteggio per la conferma include i pipe che verranno via per
           effetto domino, non solo quelli selezionati: e' quello che l'utente
           sta davvero per perdere.
        """
        selected = self.selectedItems()
        nodes = [i for i in selected if isinstance(i, NodeItem)]
        pipes = [i for i in selected if isinstance(i, PipeItem)]
        if not nodes and not pipes:
            return

        cascade = set(pipes)
        for node in nodes:
            cascade.update(node.pipes)

        if _DELETE_ASK_CONFIRM and (len(nodes) + len(cascade)) > 1:
            parent = self.views()[0] if self.views() else None
            bits = []
            if nodes:
                bits.append(f"{len(nodes)} node" + ("s" if len(nodes) > 1 else ""))
            if cascade:
                bits.append(f"{len(cascade)} pipe" + ("s" if len(cascade) > 1 else ""))
            reply = QMessageBox.question(
                parent, "Delete",
                "Delete " + " and ".join(bits) + "?\n"
                "Connected pipes are removed with their nodes. "
                "This cannot be undone.",
                QMessageBox.Yes | QMessageBox.No)
            if reply != QMessageBox.Yes:
                return

        for node in nodes:
            self.remove_node(node)
        for pipe in pipes:
            if pipe in self.pipes:      # non gia' sparito col suo nodo
                self._remove_pipe(pipe)

    # ── copia / incolla di un nodo ────────────────
    def _node_payload(self, node: NodeItem) -> dict:
        """
        Fotografia serializzabile di un nodo, cioe' esattamente quello che il
        salvataggio su JSON scrive per ogni nodo meno id, x e y.

        Il node_id NON entra: e' la chiave di self.nodes e l'identita' usata da
        mesh, solver e serializzazione. Il nodo incollato deve riceverne uno
        nuovo dal contatore, mai ereditare quello dell'originale.

        Non entrano nemmeno pipes_in / pipes_out (appartengono alla topologia,
        non al nodo) ne' gli attributi calcolati a runtime tipo _Q11_interp:
        si copia il modello, non lo stato.

        deepcopy perche' alcune properties sono dict annidati (z_A_law,
        y_t_law): una copia superficiale li condividerebbe fra originale e
        copia, e modificare la legge di uno cambierebbe anche l'altro.
        """
        return {
            "type": node.node_type,
            "name": node.name,
            # Se il nome e' ancora quello generato automaticamente, il nodo
            # incollato usera' il PROPRIO nome automatico invece di trascinarsi
            # dietro quello altrui: niente suffissi inutili. Il suffisso _copy
            # serve solo a preservare un nome scelto dall'utente.
            "name_is_default": node.name == f"{node.node_type}_{node.node_id}",
            "properties": copy.deepcopy(node.properties),
        }

    def copy_node(self, node: NodeItem):
        """Mette il nodo nella memoria di copia. Non tocca la scena."""
        self.node_clipboard = self._node_payload(node)

    def _unique_copy_name(self, base: str) -> str:
        """Nome libero a partire da base: base_copy, base_copy2, base_copy3...
        Il nome non e' una chiave (nel codice serve solo a display e messaggi),
        ma due nodi omonimi nelle liste laterali sono impossibili da distinguere.
        """
        taken = {n.name for n in self.nodes.values()}
        candidate = f"{base}_copy"
        i = 2
        while candidate in taken:
            candidate = f"{base}_copy{i}"
            i += 1
        return candidate

    def _paste_payload(self, data: dict, x: float, y: float) -> NodeItem:
        """
        Ricostruisce un nodo da un payload. E' lo stesso percorso del caricamento
        di un progetto (add_node + assegnazione delle properties), ristretto a un
        elemento solo: e' il motivo per cui la copia e' sicura senza codice di
        serializzazione dedicato.
        """
        node = self.add_node(data["type"], x, y)
        node.properties = copy.deepcopy(data["properties"])
        if not data["name_is_default"]:
            node.name = self._unique_copy_name(data["name"])

        # Linea prudente sui flag: il nodo nasce scollegato e in teoria la mesh
        # (che dipende dai pipe) resterebbe coerente, ma la rete e' cambiata e
        # rifare mesh e steady costa poco rispetto al rischio di lavorare su una
        # cache non piu' rappresentativa.
        self.mesh_valid         = False
        self.mesh_dt            = None
        self.steady_state_valid = False

        # add_node ha gia' emesso nodes_changed, ma lo ha fatto PRIMA che
        # properties e name fossero assegnati: chi ascolta (liste laterali,
        # annotazioni) avrebbe visto un nodo vuoto. Si riemette a nodo completo.
        self.nodes_changed.emit(list(self.nodes.values()))

        # selezione sul nodo appena creato: incollando lontano dal cursore o
        # sopra altri elementi, e' l'unico modo per capire al volo cos'e' comparso
        self.clearSelection()
        node.setSelected(True)
        return node

    def paste_node(self, x: float, y: float) -> NodeItem | None:
        """Incolla il contenuto della memoria di copia nel punto dato."""
        if self.node_clipboard is None:
            return None
        return self._paste_payload(self.node_clipboard, x, y)

    def duplicate_node(self, node: NodeItem) -> NodeItem:
        """
        Copia e incolla in un colpo solo, sfalsato rispetto all'originale.

        Non passa dalla memoria di copia di proposito: duplicare un nodo non
        deve buttare via quello che l'utente aveva copiato prima.
        """
        offset = int(self.sf * 40)
        return self._paste_payload(self._node_payload(node),
                                   node.pos().x() + offset,
                                   node.pos().y() + offset)

    def _remove_pipe(self, pipe: PipeItem):
        pipe.node_a.pipes_out.remove(pipe)
        pipe.node_b.pipes_in.remove(pipe)
        if pipe in self.pipes:
            self.pipes.remove(pipe)
        self.removeItem(pipe)
        # rimuovere un pipe cambia la topologia → il master della mesh, il dt
        # globale e la coppia (a,N) di TUTTI i pipe non sono più coerenti:
        # la mesh va rifatta. (Anche lo steady dipende dalla topologia.)
        self.mesh_valid         = False
        self.mesh_dt            = None
        self.steady_state_valid = False
        self.pipes_changed.emit(list(self.pipes))

    def remove_pipe(self, pipe: PipeItem):
        """Chiamato dal context menu del pipe."""
        self._remove_pipe(pipe)

    def connect_nodes(self, node_a: NodeItem, node_b: NodeItem
                      ) -> tuple["PipeItem | None", str]:
        if node_a is node_b:
            return None, "Source and destination are the same node."
        for p in node_a.pipes_out:
            if p.node_b is node_b:
                return None, "These nodes are already connected in this direction."
        if not node_a.can_accept_out():
            return None, (f"{node_a.name} has already reached the limit "
                          f"of {node_a.max_out} output(s).")
        if not node_b.can_accept_in():
            return None, (f"{node_b.name} has already reached the limit "
                          f"of {node_b.max_in} input(s).")

        pipe = PipeItem(node_a, node_b, self._pipe_counter)
        self._pipe_counter += 1
        node_a.pipes_out.append(pipe)
        node_b.pipes_in.append(pipe)
        self.pipes.append(pipe)
        self.addItem(pipe)
        # aggiungere un pipe cambia la topologia → mesh e steady da rifare.
        # NB durante il load questo scatta per ogni pipe, ma è innocuo: il
        # loader imposta mesh_valid=False all'inizio e la rimette a True solo
        # dopo la verifica della cache, che avviene DOPO tutti i connect_nodes.
        self.mesh_valid         = False
        self.mesh_dt            = None
        self.steady_state_valid = False
        self.pipes_changed.emit(list(self.pipes))
        return pipe, ""

    def connect_by_id(self, id_a: int, id_b: int):
        na = self.nodes.get(id_a)
        nb = self.nodes.get(id_b)
        if na is None or nb is None:
            QMessageBox.warning(None, "Error",
                                f"ID not found: {id_a if na is None else id_b}")
            return
        _, err = self.connect_nodes(na, nb)
        if err:
            QMessageBox.warning(None, "Connection not possible", err)

    # ── connessione interattiva ────────────────
    def start_connection(self, from_node: NodeItem):
        self._connecting_from = from_node
        c = from_node.center_scene()
        self._temp_line = QGraphicsLineItem(QLineF(c, c))
        self._temp_line.setPen(QPen(QColor("#e74c3c"), 2, Qt.DashLine))
        self._temp_line.setZValue(10)
        self._temp_line.setAcceptedMouseButtons(Qt.NoButton)
        self._temp_line.setFlag(QGraphicsItem.ItemIsSelectable, False)
        self.addItem(self._temp_line)
        if self.views():
            self.views()[0].enter_connection_mode()

    def cancel_connection(self):
        if self._temp_line:
            self.removeItem(self._temp_line)
            self._temp_line = None
        self._connecting_from = None
        if self.views():
            self.views()[0].exit_connection_mode()

    def finish_connection(self, scene_pos: QPointF):
        # items() in ordine di z decrescente; salta la temp_line
        item = None
        for candidate in self.items(scene_pos):
            if candidate is self._temp_line:
                continue
            item = candidate
            break
        while item and not isinstance(item, NodeItem):
            item = item.parentItem()
        if isinstance(item, NodeItem):
            _, err = self.connect_nodes(self._connecting_from, item)
            if err:
                QMessageBox.warning(None, "Connection not possible", err)
        self.cancel_connection()

    def update_temp_line(self, scene_pos: QPointF):
        if self._connecting_from and self._temp_line:
            self._temp_line.setLine(
                QLineF(self._connecting_from.center_scene(), scene_pos))

    # ── context menu canvas ───────────────────
    def contextMenuEvent(self, event):
        item = self.itemAt(event.scenePos(), self.views()[0].transform())
        if item:
            super().contextMenuEvent(event)
            return
        if self._connecting_from:
            self.cancel_connection()
            return

        pos  = event.scenePos()
        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)

        # Paste in cima: il punto d'inserimento e' il punto cliccato,
        # che e' proprio l'informazione che il menu del nodo non ha.
        # Disabilitata (non nascosta) a memoria vuota: nascondere la voce
        # farebbe pensare che la funzione non esista.
        act_paste = menu.addAction(_svg_icon(_ICON_PASTE), "  Paste node      ")
        act_paste.setEnabled(self.node_clipboard is not None)
        menu.addSeparator()

        # voci con icona SVG
        acts = {}
        for label, ntype, svg in [
            ("  Water Tank      ", "WaterTank", NODE_SVG["WaterTank"]),
            ("  Surge Tank      ", "SurgeTank", NODE_SVG["SurgeTank"]),
            ("  Air Tank        ", "AirTank",   NODE_SVG["AirTank"]),
            ("  Junction        ", "Junction",  NODE_SVG["Junction"]),
            ("  Valve           ", "Valve",     NODE_SVG["Valve"]),
            ("  Check Valve     ", "CheckValve", NODE_SVG["CheckValve"]),
            ("  Pump            ", "Pump",      NODE_SVG["Pump"]),
            ("  Pump (simp.)    ", "PumpSimp",  NODE_SVG["PumpSimp"]),
            ("  Turbine         ", "Turbine",   NODE_SVG["Turbine"]),
            ("  PRV             ", "PRV",       NODE_SVG["PRV"]),            
        ]:
            act = QAction(svg_to_icon(svg, int(self.sf*40)), label, menu)
            menu.addAction(act)
            menu.addSeparator()
            #menu.setIconSize(QSize(32, 32))
            acts[act] = ntype

        chosen = menu.exec(event.screenPos())
        if chosen == act_paste:
            self.paste_node(pos.x(), pos.y())
        elif chosen in acts:
            self.add_node(acts[chosen], pos.x(), pos.y())

    # ── double-click su pipe ──────────────────
    def mouseDoubleClickEvent(self, event):
        item = self.itemAt(event.scenePos(), self.views()[0].transform())
        while item and not isinstance(item, (NodeItem, PipeItem)):
            item = item.parentItem()
        if isinstance(item, PipeItem):
            PipeDialog(item).exec()
            item.refresh_annotation()
            return
        super().mouseDoubleClickEvent(event)


# ─────────────────────────────────────────────
#  HydraulicView
# ─────────────────────────────────────────────
class HydraulicView(QGraphicsView):

    def __init__(self, scene: HydraulicScene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        # senza focus la view non riceve gli eventi di tastiera e non li
        # inoltra alla scena: il Canc non arriverebbe mai
        self.setFocusPolicy(Qt.StrongFocus)
        self._connection_mode = False

    def enter_connection_mode(self):
        self._connection_mode = True
        self.setCursor(Qt.CrossCursor)

    def exit_connection_mode(self):
        self._connection_mode = False
        self.setCursor(Qt.ArrowCursor)

    def mouseMoveEvent(self, event):
        if self._connection_mode:
            # QMouseEvent.pos() e' deprecato in Qt6: position() torna un
            # QPointF, e mapToScene vuole un QPoint -> .toPoint()
            self.scene().update_temp_line(
                self.mapToScene(event.position().toPoint()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if self._connection_mode:
            if event.button() == Qt.LeftButton:
                self.scene().finish_connection(
                    self.mapToScene(event.position().toPoint()))
            elif event.button() == Qt.RightButton:
                self.scene().cancel_connection()
            event.accept()
            return
        super().mousePressEvent(event)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)


# ─────────────────────────────────────────────
#  AboutDialog — "About Hydro-Canvas"
# ─────────────────────────────────────────────
# Stile del riquadro coerente con le card del resto dell'app (theme.py).
# Card bianca arrotondata con il titolo centrato DENTRO la card.
# Ingombro identico al vecchio stile: margin-top 12 + padding-top 16 = 28.
_ABOUT_GROUPBOX_STYLE = theme.card_groupbox_qss(
    top_space=28, title_top=7, centered=True, title_size="9pt")

def _find_license_file() -> str | None:
    """
    Cerca il file di licenza accanto all'applicazione (cartella dello
    script, o dell'eseguibile se congelata: vedi _app_dir()) e poi nella
    cwd. Accetta i tre nomi riconosciuti da GitHub. None se non c'e':
    in quel caso il pulsante 'View License' viene disabilitato, non e'
    un errore bloccante.
    """
    names = ("LICENSE", "LICENSE.md", "LICENSE.txt")
    for folder in (_app_dir(), os.getcwd()):
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return path
    return None


class LicenseDialog(QDialog):
    """
    Mostra il testo integrale del file LICENSE.

    Testo semplice in monospace, NON passato dal renderer Markdown:
    il testo di una licenza va mostrato esattamente com'e', e il MIT
    ha a capo fissi che il Markdown rifonderebbe in paragrafi.
    """

    def __init__(self, path: str, parent=None):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.sf = min(screen.size().width() / 2880, screen.size().height() / 1800)

        self.setWindowTitle(f"{APP_NAME} — License")
        self.setWindowIcon(_svg_icon(_ICON_APP))
        self.resize(int(self.sf * 900), int(self.sf * 900))
        self.setModal(True)

        outer = QVBoxLayout(self)
        m = int(self.sf * 12)
        outer.setContentsMargins(m, m, m, m)
        outer.setSpacing(int(self.sf * 10))

        browser = QTextBrowser()
        browser.setStyleSheet(
            f"QTextBrowser {{ border: none; color: {P['ink']}; }}")
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSizeF(9)
        browser.setFont(mono)
        browser.setLineWrapMode(QTextBrowser.NoWrap)
        try:
            with open(path, "r", encoding="utf-8") as f:
                browser.setPlainText(f.read())
        except OSError as e:
            browser.setPlainText(f"Cannot read the license file:\n{path}\n\n{e}")
        outer.addWidget(browser, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton(_svg_icon(_ICON_CLOSE), " Close")
        btn_close.setIconSize(QSize(int(self.sf * 24), int(self.sf * 24)))
        btn_close.setStyleSheet(theme.button_qss("5px 13px", radius=4))
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        outer.addLayout(btn_row)


class AboutDialog(QDialog):
    """
    Finestra 'About' di Hydro-Canvas: identita' del programma, licenza
    (MIT), riferimenti al repository, avvertenza d'uso e componenti di
    terze parti.

    Il disclaimer legale NON e' riscritto qui: e' quello della licenza
    MIT, a cui il testo rimanda. Due testi legali diversi potrebbero
    contraddirsi. Resta solo un'avvertenza TECNICA (verifica dei
    risultati da parte di un tecnico qualificato), che non e' una
    clausola legale e non confligge con la licenza.

    Il manuale utente e' in ManualDialog: questa dialog resta l'About e
    non deve diventare un contenitore di documentazione.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.screen_height = screen.size().height()
        self.screen_width  = screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800)

        self.setWindowTitle(f"About {APP_NAME}")
        self.setWindowIcon(_svg_icon(_ICON_APP))
        self.resize(int(self.sf * 680), int(self.sf * 860))
        self.setModal(True)

        outer = QVBoxLayout(self)
        m = int(self.sf * 12)
        outer.setContentsMargins(m, m, m, m)
        outer.setSpacing(int(self.sf * 10))

        box = QGroupBox(APP_NAME)
        box.setAlignment(Qt.AlignHCenter)
        box.setStyleSheet(_ABOUT_GROUPBOX_STYLE)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(
            int(self.sf * 10), int(self.sf * 6),
            int(self.sf * 10), int(self.sf * 10))

        body = QLabel()
        body.setTextFormat(Qt.RichText)
        body.setWordWrap(True)
        body.setOpenExternalLinks(True)
        body.setStyleSheet(f"font-size: 8pt; color: {P['ink']};")
        body.setText(self._body_html())
        box_layout.addWidget(body)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(box)
        outer.addWidget(scroll, stretch=1)

        # ── pulsanti: View License a sinistra, Close a destra ─────
        btn_row = QHBoxLayout()

        self._license_path = _find_license_file()
        btn_license = QPushButton(_svg_icon(_ICON_MANUAL), " View License")
        btn_license.setIconSize(QSize(int(self.sf * 24), int(self.sf * 24)))
        btn_license.setStyleSheet(theme.button_qss("5px 13px", radius=4))
        btn_license.clicked.connect(self._show_license)
        if self._license_path is None:
            btn_license.setEnabled(False)
            btn_license.setToolTip("LICENSE file not found next to the application")
        btn_row.addWidget(btn_license)

        btn_row.addStretch()

        btn_close = QPushButton(_svg_icon(_ICON_CLOSE), " Close")
        btn_close.setIconSize(QSize(int(self.sf * 24), int(self.sf * 24)))
        btn_close.setStyleSheet(theme.button_qss("5px 13px", radius=4))
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        outer.addLayout(btn_row)

    @staticmethod
    def _body_html() -> str:
        """Testo della dialog, costruito dalle costanti APP_*.
        Le sezioni opzionali (contatto) spariscono se la costante e' None."""
        contact = ""
        if CONTACT_EMAIL:
            contact = (f"<p>Contact: "
                       f"<a href='mailto:{CONTACT_EMAIL}'>{CONTACT_EMAIL}</a></p>")

        third_party = "<br>".join(
            f"<a href='{url}'>{name}</a> &ndash; {lic}"
            for name, lic, url in THIRD_PARTY)

        return (
            f"<p><b>{APP_NAME}</b> &nbsp;version {APP_VERSION}<br>"
            "Numerical simulation of hydraulic transients "
            "(water hammer, mass oscillation) in pipe networks.</p>"

            f"<p>Copyright &copy; {APP_YEARS} {APP_AUTHOR}</p>"

            f"<p>{APP_NAME} is open-source software released under the "
            f"<b>{APP_LICENSE}</b>. You are free to use, copy, modify and "
            "redistribute it, provided the copyright notice and the "
            "license text are kept. Press <i>View License</i> for the "
            "full terms.</p>"

            "<p>Source code, documentation and updates:<br>"
            f"<a href='{REPO_URL}'>{REPO_URL}</a></p>"

            "<p>Bug reports and feature requests:<br>"
            f"<a href='{ISSUES_URL}'>{ISSUES_URL}</a></p>"

            f"{contact}"

            "<p><b>Disclaimer.</b> The software is provided \"as is\", "
            "without warranty of any kind, as stated in the license. "
            "Simulation results must be checked by a qualified engineer: "
            "they are not a substitute for professional judgement or for "
            "verification against applicable standards and codes.</p>"

            "<p><b>Third-party components</b><br>"
            f"{third_party}</p>"
        )

    def _show_license(self):
        if self._license_path:
            LicenseDialog(self._license_path, parent=self).exec()


class HelpDialog(QDialog):
    """
    Help contestuale per node_type — sostituisce progressivamente il
    QMessageBox.information() di NodeDialog._show_help(). Stessa
    palette di AboutDialog (_ABOUT_GROUPBOX_STYLE), ma QTextBrowser al
    posto di QLabel: il contenuto è per-node_type (non per singolo
    campo/tab, vedi handoff), può essere lungo e beneficia di
    scroll/selezione testo native del widget.

    Contenuto in Markdown puro, un file per node_type in
    help/content/<node_type_lower>.md (vedi _help_dir()). Se il file
    non esiste, mostra un messaggio placeholder invece di fallire —
    permette la migrazione incrementale tipo per tipo senza dover
    scrivere tutti i contenuti in una volta.
    """

    @staticmethod
    def _fix_heading_spacing(document):
        """
        QTextBrowser.setMarkdown() azzera top/bottomMargin sui blocchi
        heading (## / ###...) — verificato empiricamente: i paragrafi
        normali hanno margin 8/8, i titoli hanno 0/0. Risultato: il
        testo sembra "attaccato" attorno a ogni titolo di sezione, che
        nei nostri .md sono numerosi. Non è un problema del contenuto
        Markdown (le righe vuote tra paragrafi ci sono già) — è un
        limite del renderer di Qt, va corretto qui una volta sola,
        non nei singoli file .md.
        """
        block = document.firstBlock()
        while block.isValid():
            bf = block.blockFormat()
            if bf.headingLevel() > 0:
                cursor = QTextCursor(block)
                bf.setTopMargin(16)
                bf.setBottomMargin(8)
                cursor.setBlockFormat(bf)
            block = block.next()


    @staticmethod
    def _load_markdown(browser, text: str):
        """
        Carica markdown in un QTextBrowser passando per l'HTML.

        Perché non browser.setMarkdown(text) diretto: con Qt5 (PyQt5) quel
        percorso funzionava, con Qt6 (PySide6) su Windows capita che interi
        paragrafi non vengano disegnati, pur essendo presenti nel documento
        (verificato con toPlainText). Il motore rich-text HTML di Qt è molto
        più vecchio e collaudato di quello markdown introdotto in Qt 5.14,
        quindi si converte una volta in un documento di appoggio e si passa
        l'HTML risultante.

        La conversione è a perdita zero — stesso numero di blocchi, stesse
        immagini, stessa altezza del documento — e le immagini restano
        riferimenti relativi, quindi continuano a risolversi con i
        setSearchPaths già impostati sul browser.
        """
        tmp = QTextDocument()
        tmp.setMarkdown(text)
        browser.setHtml(tmp.toHtml())

    @staticmethod
    def _pin_image_sizes(document, max_width: int):
        """
        Fissa esplicitamente width/height di ogni immagine del documento.

        Perché serve: con Qt5 (PyQt5) le immagini del rich text si
        impaginavano correttamente da sole, con Qt6 (PySide6) no — una
        figura più larga dello spazio disponibile può far sparire il
        testo che la segue. Dando a Qt dimensioni esplicite non gli si
        lascia niente da dedurre. È lo stesso spirito di
        _fix_heading_spacing: un limite del renderer, corretto qui una
        volta sola e non nei singoli file .md.

        Le immagini più larghe del pannello vengono ridotte in proporzione,
        così stanno nella colonna senza barra di scorrimento orizzontale.
        La riduzione la facciamo NOI, con SmoothTransformation, e il pixmap
        ridotto viene registrato come risorsa del documento: se ci si limita
        a dichiarare width/height più piccoli, Qt ridimensiona al momento del
        disegno senza filtro e il risultato è visibilmente sgranato.
        Mettendo HELP_IMAGE_FIT_WIDTH = False si torna alla dimensione
        naturale, a costo della barra orizzontale.

        Due dettagli Qt6 da conoscere:
        - document.resource() qui restituisce un QPixmap, mentre in Qt5
          restituiva un QImage: si accettano entrambi;
        - i frammenti vanno raccolti PRIMA di modificarli, perché
          scrivere nel documento mentre lo si percorre invalida
          l'iterazione.
        """
        targets = []
        block = document.firstBlock()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and frag.charFormat().isImageFormat():
                    targets.append((frag.position(), frag.length(),
                                    frag.charFormat().toImageFormat()))
                it += 1
            block = block.next()

        for pos, length, fmt in targets:
            res = document.resource(QTextDocument.ImageResource, QUrl(fmt.name()))
            if not isinstance(res, (QPixmap, QImage)) or res.isNull():
                continue          # risorsa non risolta: non c'è niente da fissare
            w, h = res.width(), res.height()
            if HELP_IMAGE_FIT_WIDTH and w > max_width:
                pix = res if isinstance(res, QPixmap) else QPixmap.fromImage(res)
                pix = pix.scaledToWidth(max_width, Qt.SmoothTransformation)
                # la risorsa ridotta sostituisce l'originale sotto lo stesso
                # nome: da qui in poi Qt disegna 1:1 e non ricampiona più
                document.addResource(QTextDocument.ImageResource,
                                     QUrl(fmt.name()), pix)
                w, h = pix.width(), pix.height()
            fmt.setWidth(w)
            fmt.setHeight(h)
            cursor = QTextCursor(document)
            cursor.setPosition(pos)
            cursor.setPosition(pos + length, QTextCursor.KeepAnchor)
            cursor.setCharFormat(fmt)

    @staticmethod
    def _fit_images(browser):
        """
        Scorciatoia per i punti di caricamento: calcola la larghezza utile
        del browser e ci adatta le immagini.

        Il max(200, ...) serve al primo caricamento, quando il viewport non
        è ancora stato dimensionato dal layout e restituirebbe un numero
        troppo piccolo, schiacciando le figure.
        """
        usable = max(200, browser.viewport().width() - 24)
        HelpDialog._pin_image_sizes(browser.document(), usable)

    def __init__(self, node_type: str, parent=None):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.screen_height = screen.size().height()
        self.screen_width  = screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800)

        self.setWindowTitle(f"Help — {node_type}")
        self.setWindowIcon(_svg_icon(_ICON_MANUAL))
        self.setModal(True)   # va impostato PRIMA di qualsiasi show/showMaximized,
                               # altrimenti Qt ricrea la finestra nativa e perde
                               # lo stato "maximized" (hide/show interno silenzioso)

        outer = QVBoxLayout(self)
        m = int(self.sf * 12)
        outer.setContentsMargins(m, m, m, m)
        outer.setSpacing(int(self.sf * 10))

        box = QGroupBox(node_type)
        box.setAlignment(Qt.AlignHCenter)
        box.setStyleSheet(_ABOUT_GROUPBOX_STYLE)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(
            int(self.sf * 10), int(self.sf * 6),
            int(self.sf * 10), int(self.sf * 10))

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet(
            f"QTextBrowser {{ border: none; font-size: 9pt; color: {P['ink']}; }}")
        browser.setSearchPaths([_help_dir()])   # per eventuali immagini relative

        md_path = os.path.join(_help_dir(), f"{node_type.lower()}.md")
        if os.path.isfile(md_path):
            with open(md_path, "r", encoding="utf-8") as f:
                self._load_markdown(browser, f.read())
        else:
            self._load_markdown(
                browser,
                f"*No detailed help available yet for **{node_type}**.*")
        self._fix_heading_spacing(browser.document())
        self._fit_images(browser)
        box_layout.addWidget(browser)
        outer.addWidget(box, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton(_svg_icon(_ICON_CLOSE), " Close")
        btn_close.setIconSize(QSize(int(self.sf * 24), int(self.sf * 24)))
        btn_close.setStyleSheet(theme.button_qss("5px 13px", radius=4))   # +1px bordo = 6/14 di prima
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        outer.addLayout(btn_row)

        self.showMaximized()   # ultima riga: layout e modalità già a posto


# ─────────────────────────────────────────────
#  General manual — index dialog (distinct from HelpDialog)
# ─────────────────────────────────────────────

# Dedicated subfolder for the general-manual entries, separate from the
# flat help/content/<node_type>.md namespace used by HelpDialog (see
# handoff: naming convention not finalized yet for the actual content —
# this is only the skeleton, no .md files created at this stage).
_MANUAL_SUBDIR = "manual"

# "Case Studies" index group. Labels are "N) Title", where Title is
# the heading used at the top of each case's .md content (minus the
# "Case N — " prefix used there); slug -> help/content/case_studies/
# <slug>.md.
_CASE_STUDIES_SUBDIR = "case_studies"
_CASE_STUDIES = [
    ("1) Reservoir\u2013Pipe\u2013Valve Water Hammer Transient",  "case_1"),
    ("2) Mass Oscillation in a Surge Tank",                       "case_2"),
    ("3) Full Load Rejection: G. M. Shrum Generating Station",    "case_3"),
    ("4) Full Load Rejection of a Reaction Turbine",              "case_4"),
    ("5) Partial Load Rejection and Governor Tuning",             "case_5"),
    ("6) Pump Trip with Air Vessel Protection",                   "case_6"),
    ("7) Pump Trip with Check-Valve Closure",                     "case_7"),
]

# (label shown in the list, file slug -> help/content/manual/<slug>.md)
_MANUAL_SECTIONS = [
    ("Getting Started",           "getting_started"),
    ("I/O",                       "io"),
    ("Building a model",          "model"),
    ("Vibe-Modelling",            "vibe_modelling"),
    ("Workflow",                  "workflow"),
    ("Meshing",                   "meshing"),
    ("Stabilization",             "stabilization"),
    ("Simulation",                "simulation"),
    ("Plot results",              "plot_results"),
    ("Plot HGL",                  "plot_hgl"),
    ("References",                "references"),
]

# Custom role on QListWidgetItem to carry the absolute .md path without
# recomputing it on selection.
_ROLE_MD_PATH = Qt.UserRole


class ManualDialog(QDialog):
    """
    General app manual — index on the left, content on the right.
    Architecturally different from HelpDialog (which shows a single
    node_type per opening): here the user navigates between multiple
    entries while staying in the same dialog. Does not derive from
    HelpDialog (constructors are too different), but reuses via
    composition:
      - HelpDialog._fix_heading_spacing()  (same Qt bug, same fix)
      - _help_dir()                         (same search root)
      - _ABOUT_GROUPBOX_STYLE               (same palette)

    Index split into three lists:
      - "General Guide"   -> the entries above, files in
                              help/content/manual/<slug>.md
      - "Component Help"  -> the exact same content already used by
                              HelpDialog (help/content/<node_type
                              .lower()>.md), redundant access
                              explicitly requested: node_types come
                              from NODE_SVG (canonical source, includes
                              WaterTank) + "Pipe" added separately
                              since it isn't a node_type.
      - "Case Studies"    -> 7 entries, files in
                              help/content/case_studies/<slug>.md.
                              Labels are "N) Title".

    Selection is mutually exclusive across all three lists: picking an
    item in one clears the current selection in the other two, so at
    most one entry is active at any time.

Missing-file fallback: if the .md for an entry doesn't exist, the
    same placeholder as HelpDialog is shown, not an error — this is
    now just a safety net (e.g. for a future 8th case study added to
    the index before its .md is written), not the common case, since
    General Guide and all six current Case Studies entries have real
    content.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.screen_height = screen.size().height()
        self.screen_width  = screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800)

        self.setWindowTitle("Manual")
        self.setWindowIcon(_svg_icon(_ICON_MANUAL))
        self.setModal(True)   # BEFORE showMaximized(), see HelpDialog

        outer = QVBoxLayout(self)
        m = int(self.sf * 12)
        outer.setContentsMargins(m, m, m, m)
        outer.setSpacing(int(self.sf * 10))

        splitter = theme.hover_splitter(Qt.Horizontal)

        # ── left column: index ────────────────────────────────────
        index_col = QWidget()
        index_layout = QVBoxLayout(index_col)
        index_layout.setContentsMargins(0, 0, 0, 0)
        index_layout.setSpacing(int(self.sf * 6))

        lbl_general = QLabel("General Guide")
        lbl_general.setStyleSheet("font-weight: bold;")
        index_layout.addWidget(lbl_general)

        self.list_general = QListWidget()
        for label, slug in _MANUAL_SECTIONS:
            item = QListWidgetItem(label)
            item.setData(_ROLE_MD_PATH,
                         os.path.join(_help_dir(), _MANUAL_SUBDIR, f"{slug}.md"))
            self.list_general.addItem(item)
        index_layout.addWidget(self.list_general, stretch=1)

        lbl_nodes = QLabel("Component Help")
        lbl_nodes.setStyleSheet("font-weight: bold;")
        index_layout.addWidget(lbl_nodes)

        self.list_nodes = QListWidget()
        component_labels = list(NODE_SVG.keys()) + ["Pipe"]
        for node_type in component_labels:
            item = QListWidgetItem(node_type)
            item.setData(_ROLE_MD_PATH,
                         os.path.join(_help_dir(), f"{node_type.lower()}.md"))
            self.list_nodes.addItem(item)
        index_layout.addWidget(self.list_nodes, stretch=1)

        lbl_cases = QLabel("Case Studies")
        lbl_cases.setStyleSheet("font-weight: bold;")
        index_layout.addWidget(lbl_cases)

        self.list_cases = QListWidget()
        for label, slug in _CASE_STUDIES:
            item = QListWidgetItem(label)
            item.setData(_ROLE_MD_PATH,
                         os.path.join(_help_dir(), _CASE_STUDIES_SUBDIR, f"{slug}.md"))
            self.list_cases.addItem(item)
        index_layout.addWidget(self.list_cases, stretch=1)

        # Three list groups now share the left column: give it room to
        # breathe rather than leaving it to shrink with the splitter.
        scroll_index = QScrollArea()
        scroll_index.setWidget(index_col)
        scroll_index.setWidgetResizable(True)
        scroll_index.setFrameShape(QScrollArea.NoFrame)
        scroll_index.setMinimumWidth(int(self.sf * 260))

        splitter.addWidget(scroll_index)

        # ── right column: content ─────────────────────────────────
        box = QGroupBox("Manual")
        box.setAlignment(Qt.AlignHCenter)
        box.setStyleSheet(_ABOUT_GROUPBOX_STYLE)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(
            int(self.sf * 10), int(self.sf * 6),
            int(self.sf * 10), int(self.sf * 10))

        # Il browser viene RICREATO a ogni cambio di voce, non riusato:
        # vedi _new_browser() per il motivo. Qui si tiene solo il layout
        # in cui va inserito.
        self._content_layout = box_layout
        self.browser = None
        self._new_browser()

        splitter.addWidget(box)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([int(self.sf * 260), int(self.sf * 900)])

        outer.addWidget(splitter, stretch=1)

        # clicking one list deselects the other two and loads its content
        self._index_lists = [self.list_general, self.list_nodes, self.list_cases]
        for lst in self._index_lists:
            lst.currentItemChanged.connect(
                lambda cur, prev, src=lst: self._on_item_selected(cur, src))

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton(_svg_icon(_ICON_CLOSE), " Close")
        btn_close.setIconSize(QSize(int(self.sf * 24), int(self.sf * 24)))
        btn_close.setStyleSheet(theme.button_qss("5px 13px", radius=4))   # +1px bordo = 6/14 di prima
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        outer.addLayout(btn_row)

        # initial selection: first entry of the general manual
        if self.list_general.count() > 0:
            self.list_general.setCurrentRow(0)

        self.showMaximized()   # last line: layout and modality already set


    def _new_browser(self):
        """
        Butta via il QTextBrowser corrente e ne mette uno nuovo.

        Perche' non riusarlo: riscrivere il contenuto dello stesso browser con
        setMarkdown() funziona al primo caricamento e perde interi paragrafi
        dal secondo in poi — riprodotto isolando il caso, con Qt6/PySide6 su
        Windows. Con Qt5 (PyQt5) lo stesso codice andava, quindi e' una
        regressione del renderer, non un problema dei nostri file .md.

        Perche' proprio ricrearlo, e non semplicemente assegnargli un
        QTextDocument nuovo: quella strada e' stata provata e rompe le
        immagini. Un documento creato a mano non ha piu' il canale verso il
        widget per risolvere le risorse relative, e le figure collassano ad
        altezza zero (verificato: 1557 px contro i 2896 attesi). Un browser
        nuovo riproduce invece esattamente la condizione del primo
        caricamento, che e' l'unica che sappiamo funzionare.

        Il costo e' trascurabile: succede solo quando l'utente clicca una voce
        dell'indice.
        """
        old = self.browser
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet(
            f"QTextBrowser {{ border: none; font-size: 9pt; color: {P['ink']}; }}")
        browser.setSearchPaths([
            _help_dir(),
            os.path.join(_help_dir(), _MANUAL_SUBDIR),
            os.path.join(_help_dir(), _CASE_STUDIES_SUBDIR),
        ])
        self._content_layout.addWidget(browser)
        self.browser = browser
        if old is not None:
            self._content_layout.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
        return browser

    def _on_item_selected(self, item, source_list):
        """
        item: the QListWidgetItem just selected (can be None if the
        selection was cleared programmatically).
        source_list: the QListWidget the item was selected from; every
        other list in self._index_lists is deselected, to guarantee
        that at most one entry across all groups is active.
        """
        if item is None:
            return
        for lst in self._index_lists:
            if lst is source_list:
                continue
            lst.blockSignals(True)
            lst.clearSelection()
            lst.setCurrentItem(None)
            lst.blockSignals(False)

        self.setWindowTitle(f"Manual — {item.text()}")

        # browser nuovo a ogni voce: vedi _new_browser()
        self._new_browser()

        md_path = item.data(_ROLE_MD_PATH)
        if os.path.isfile(md_path):
            with open(md_path, "r", encoding="utf-8") as f:
                HelpDialog._load_markdown(self.browser, f.read())
        else:
            HelpDialog._load_markdown(
                self.browser,
                f"*No content available yet for **{item.text()}**.*")
        HelpDialog._fix_heading_spacing(self.browser.document())
        HelpDialog._fit_images(self.browser)


# ─────────────────────────────────────────────
#  Mesh — funzioni di calcolo pure (nessun side-effect sul modello)
# ─────────────────────────────────────────────
# Tutte leggono SEMPRE pipe.wave_speed_design (mai pipe.wave_speed) come
# target fisico. Nessuna scrive su pipe.N / pipe.wave_speed: quello
# succede solo in MeshDialog._apply_pipe(), su Apply esplicito
# dell'utente.

_MESH_TOL_DEFAULT = 0.10     # tolleranza Δa% usata dalla ricerca automatica
_MESH_MAX_N_WARN  = 5001     # soglia oltre la quale si avvisa (non si blocca)
                              # in mesh libera — protezione da input erronei


def _compute_auto_mesh(pipes: list, tol: float = _MESH_TOL_DEFAULT):
    """
    Ricerca automatica del master (L/a_design minimo) e del più piccolo
    N_master (dispari, da 3 in su) tale per cui tutti gli altri pipe
    rientrano nella tolleranza tol sulla correzione di wave_speed.

    Ritorna (master, N_master, dt, results, la_values) dove
    results: dict pipe -> (N, wave_speed_corretta).
    Ritorna None se non si riesce a soddisfare la tolleranza entro
    N_master = 999 (stesso limite di sicurezza del codice originale).
    """
    la_values = {pipe: pipe.length_m / pipe.wave_speed_design for pipe in pipes}
    master    = min(la_values, key=la_values.get)

    N_master = 1
    while True:
        N_master += 2
        dt, results = _compute_mesh_for_master_N(pipes, master, N_master)

        tol_ok = True
        for pipe, (N, a_corr) in results.items():
            if pipe is master:
                continue
            deviation = abs(a_corr - pipe.wave_speed_design) / pipe.wave_speed_design
            if deviation > tol:
                tol_ok = False
                break

        if tol_ok:
            return master, N_master, dt, results, la_values

        if N_master > 999:
            return None


def _compute_mesh_for_master_N(pipes: list, master: "PipeItem", N_master: int):
    """
    Dato un master e un N_master già fissato (dalla ricerca automatica
    o dal refine (+)/(-) dell'utente), ricalcola N e wave_speed
    corretta per tutti gli altri pipe. Nessun controllo di tolleranza
    bloccante qui — la CFL è comunque sempre soddisfatta con uguaglianza
    per costruzione (arrotondamento di N per eccesso al dispari); il
    chiamante decide se segnalare deviazioni eccessive di wave_speed.
    """
    dx_master = master.length_m / (N_master - 1)
    dt        = dx_master / master.wave_speed_design

    results = {master: (N_master, master.wave_speed_design)}
    for pipe in pipes:
        if pipe is master:
            continue

        N_real = pipe.length_m / (pipe.wave_speed_design * dt) + 1
        N_int = int(N_real)
        if N_int < N_real:
            N_int += 1          # arrotonda su
        if N_int < 3:
            N_int = 3           # minimo assoluto
        if N_int % 2 == 0:
            N_int += 1          # forza dispari

        a_corrected = pipe.length_m / ((N_int - 1) * dt)
        results[pipe] = (N_int, a_corrected)

    return dt, results


def _compute_free_mesh(pipes: list, N_by_pipe: dict):
    """
    Mesh libera: N scelto dall'utente per ogni pipe, wave_speed_design
    MAI corretta. dt_globale = minimo dei dt "naturali" di ogni pipe
    (dx_i / a_design_i) — questo garantisce automaticamente che la CFL
    (dt <= dx/a) sia rispettata per ogni pipe, per costruzione.

    Quello che NON è garantito è l'allineamento esatto di griglia per i
    pipe che non realizzano il minimo: la caratteristica non atterra
    esattamente sul nodo adiacente. Non è un'instabilità CFL — è un
    problema di precisione dello schema, segnalato (non corretto) col
    Δgrid%, sempre >= 0.

    Ritorna (dt_globale, grid_dev) dove grid_dev: dict pipe -> Δgrid%.
    """
    dt_natural = {}
    for pipe, N in N_by_pipe.items():
        dx = pipe.length_m / (N - 1)
        dt_natural[pipe] = dx / pipe.wave_speed_design

    dt_global = min(dt_natural.values())

    grid_dev = {}
    for pipe, N in N_by_pipe.items():
        dx = pipe.length_m / (N - 1)
        a_design = pipe.wave_speed_design
        grid_dev[pipe] = (dx - a_design * dt_global) / dx * 100.0

    return dt_global, grid_dev


def verify_mesh_cache(pipes: list, N_by_pipe: dict, dt_saved: float,
                      tol_rel: float = 1e-6):
    """
    Verifica se una mesh salvata (N + wave_speed corretta per pipe, + dt globale)
    è ancora coerente con la geometria attuale — cioè se nessun length_m è stato
    modificato dopo il salvataggio.

    RELAZIONE VERIFICATA (per ogni pipe):
            length_m / ((N - 1) * wave_speed)  ==  dt_saved     (± tol_rel)

    cioè dx = a·dt, la definizione stessa di griglia MOC coerente. Il punto
    CHIAVE è usare `wave_speed` — la celerità CORRETTA dal mesh, salvata nel
    file — e NON `wave_speed_design`:

      - il mesh (auto) aggiusta la celerità di ogni pipe (di norma la abbassa di
        poco) così che dx = a·dt torni esatto con un N intero e un dt comune;
      - quindi per la celerità CORRETTA la relazione è esatta su TUTTI i pipe,
        mentre con quella di DESIGN il pipe corretto (tipicamente il non-master)
        darebbe un dt leggermente diverso → falso "mesh non valida". Era esatta-
        mente il bug: un modello correttamente meshato e salvato veniva
        invalidato al reload perché confrontavo con wave_speed_design.

    Se l'utente modifica la geometria (length_m) dopo il salvataggio senza
    rifare la mesh, la relazione si rompe e la verifica fallisce → si rimesha.

    Nota sulla mesh LIBERA (N scelti a mano, celerità non corrette): lì solo il
    pipe "master" soddisfa esattamente questa relazione; gli altri hanno un
    disallineamento di griglia voluto (Δgrid%) e la verifica fallisce → si
    rimesha al reload. È un caso avanzato e raro; se in futuro serve la cache
    anche per la libera, va salvato un marcatore di modalità.

    Argomenti:
        pipes      – lista dei PipeItem attuali (con .wave_speed già caricato
                     dal file = celerità CORRETTA salvata).
        N_by_pipe  – dict {pipe: N} letto dal file.
        dt_saved   – dt globale letto dal file.
        tol_rel    – tolleranza relativa (default 1e-6).

    Ritorna:
        (True, dt_saved) se la mesh cache è coerente;
        (False, None)    altrimenti, o se mancano dati / N non validi.
    """
    if dt_saved is None or dt_saved <= 0:
        return False, None
    if not pipes:
        return False, None

    for pipe in pipes:
        N = N_by_pipe.get(pipe)
        if N is None or N < 2:
            return False, None
        a = pipe.wave_speed        # celerità CORRETTA salvata (non la design!)
        if a is None or a <= 0 or pipe.length_m <= 0:
            return False, None
        dt_i = pipe.length_m / ((N - 1) * a)
        if abs(dt_i - dt_saved) / dt_saved > tol_rel:
            return False, None

    return True, dt_saved


# ─────────────────────────────────────────────
#  MeshDialog — riepilogo mesh interattivo
# ─────────────────────────────────────────────
class MeshDialog(QDialog):
    """
    Sostituisce il vecchio dialog di riepilogo mesh, puramente
    informativo con un solo OK. Ora è interattivo:

    - Parte in modalità AUTO: mostra il risultato della ricerca
      automatica (master + N_master minimo che soddisfa la tolleranza),
      con bottoni (+)/(-) per affinare/diradare manualmente N_master —
      gli altri pipe si ricalcolano di conseguenza mantenendo la CFL
      esatta (wave_speed corretta).
    - Un bottone 'Switch to free editing' sblocca in modo permanente
      (nessun ritorno indietro in questa sessione di dialog) la
      modalità FREE: la colonna N diventa editabile per ogni pipe,
      wave_speed_design non viene mai corretta, dt_globale = minimo dei
      dt naturali, e le deviazioni di griglia (Δgrid%) sono solo
      segnalate.
    - Nessuna scrittura sul modello (pipe.N, pipe.wave_speed,
      init_arrays) finché l'utente non preme Apply. Cancel chiude senza
      toccare nulla.
    """

    _COL_AUTO = ["Pipe ID", "L [m]", "N nodes", "dx [m]",
                 "a corrected [m/s]", "Δa [%]"]
    _COL_FREE = ["Pipe ID", "L [m]", "N nodes", "dx [m]",
                 "a design [m/s]", "Δgrid [%]"]

    def __init__(self, parent, pipes: list, master: "PipeItem",
                 N_master: int, dt: float, results: dict, la_values: dict):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.screen_height = screen.size().height()
        self.screen_width  = screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800)

        self._pipes_sorted = sorted(pipes, key=lambda p: p.pipe_id)

        self.master     = master
        self.N_master    = N_master
        self.dt          = dt
        self.results     = results       # auto: pipe -> (N, a_corrected)
        self.la_values   = la_values
        self.mode        = "auto"        # "auto" | "free" — mai torna indietro
        self.N_by_pipe   = None          # popolato allo switch a free
        self.grid_dev    = None
        self.final_dt    = dt            # quello che verrà scritto nel campo dt della GUI
        self._free_dirty = False

        self.setWindowTitle("Mesh — Subdivision Summary")
        self.setWindowIcon(_svg_icon(_ICON_APP))
        heigh = int(self.sf * 200) + len(pipes) * int(self.sf * 40)
        heigh = min(heigh, int(self.screen_height * 0.85))   # non eccedere lo schermo — la tabella scrolla da sola
        self.resize(int(self.sf * 840 * 1.3), heigh)   # +30% di larghezza
        self.setModal(True)

        layout = QVBoxLayout(self)
        m = int(self.sf * 10)
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(int(self.sf * 8))

        self.lbl_dt = QLabel()
        layout.addWidget(self.lbl_dt)

        header_row = QHBoxLayout()
        self.lbl_master = QLabel()
        header_row.addWidget(self.lbl_master, stretch=1)
        self.btn_minus = QPushButton(_svg_icon(_ICON_REMOVE_ROW), "")
        self.btn_plus  = QPushButton(_svg_icon(_ICON_ADD_ROW),    "")
        for b in (self.btn_minus, self.btn_plus):
            b.setFlat(True)
            b.setFixedSize(int(self.sf * 40), int(self.sf * 40))
            # larghezza ribadita nel QSS (vedi nota su min-width in theme.py)
            b.setStyleSheet("QPushButton { padding: 0px; }"
                            + theme.fixed_width_qss(int(self.sf * 40)))
            #b.setStyleSheet(
            #    "QPushButton { font-weight: bold; font-size: 14pt; "
            #    "border: 1px solid #AED6F1; border-radius: 20px; "
            #    "background-color: #D6EAF8; color: #1A5276; }"
            #    "QPushButton:hover { background-color: #AED6F1; }"
            #    "QPushButton:pressed { background-color: #85C1E9; }"
            #    "QPushButton:disabled { background-color: #F0F0F0; "
            #    "color: #BBBBBB; border-color: #D0D0D0; }")            
        self.btn_minus.clicked.connect(self._on_minus)
        self.btn_plus.clicked.connect(self._on_plus)
        
        header_row.addWidget(self.btn_minus)
        header_row.addWidget(self.btn_plus)
        header_row.addWidget(QLabel("Mesh refine"))
        layout.addLayout(header_row)

        self.table = QTableWidget(len(pipes), 6, self)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.itemChanged.connect(self._on_cell_changed)
        layout.addWidget(self.table, stretch=1)

        self.btn_switch_free = QPushButton("Switch to free editing")
        self.btn_switch_free.setStyleSheet(_button_style_mesh(bold=True, kind="highlight"))
        self.btn_switch_free.clicked.connect(self._on_switch_free)
        layout.addWidget(self.btn_switch_free)

        self.btn_recalc = QPushButton("Recalculate")
        self.btn_recalc.setStyleSheet(_button_style_mesh(bold=True, kind="highlight"))
        self.btn_recalc.clicked.connect(self._on_recalculate)
        self.btn_recalc.setVisible(False)
        layout.addWidget(self.btn_recalc)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_cancel = QPushButton(_svg_icon(_ICON_CLOSE), " Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_cancel.setFlat(True)
        self.btn_cancel.setStyleSheet("QPushButton { padding: 3px 6px; }")   # altezza = Fusion con icona 16px
        self.btn_apply = QPushButton(_svg_icon(_ICON_OK), " Apply")
        #self.btn_apply.setStyleSheet(_button_style_mesh("#D5F5E3", "#82E0AA", "#1E8449", bold=True))
        self.btn_apply.clicked.connect(self._on_apply)
        self.btn_apply.setFlat(True)
        self.btn_apply.setStyleSheet("QPushButton { padding: 3px 6px; }")
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_apply)
        layout.addLayout(btn_row)

        self._refresh_auto_table()

    # ── helpers ──────────────────────────────────────────────────
    def _pipe_for_row(self, row: int):
        return self._pipes_sorted[row]

    @staticmethod
    def _cell(val, editable: bool = False):
        it = QTableWidgetItem(str(val))
        it.setTextAlignment(Qt.AlignCenter)
        if not editable:
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        return it

    def _mark_deviation(self, item: QTableWidgetItem, dev_pct: float):
        if abs(dev_pct) > _MESH_TOL_DEFAULT * 100.0:
            item.setBackground(QColor(P["error_bg"]))   # rosso tenue (palette)

    # ── modalità AUTO ────────────────────────────────────────────
    def _refresh_auto_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._pipes_sorted))
        self.table.setHorizontalHeaderLabels(self._COL_AUTO)

        for row, pipe in enumerate(self._pipes_sorted):
            N, a_corr = self.results[pipe]
            dx = pipe.length_m / (N - 1)
            dev_pct = (a_corr - pipe.wave_speed_design) / pipe.wave_speed_design * 100.0

            self.table.setItem(row, 0, self._cell(f"P{pipe.pipe_id}"))
            self.table.setItem(row, 1, self._cell(f"{pipe.length_m:.2f}"))
            self.table.setItem(row, 2, self._cell(str(N)))
            self.table.setItem(row, 3, self._cell(f"{dx:.4f}"))
            self.table.setItem(row, 4, self._cell(f"{a_corr:.2f}"))
            dev_item = self._cell(f"{dev_pct:+.2f}")
            self._mark_deviation(dev_item, dev_pct)
            self.table.setItem(row, 5, dev_item)

        self.table.blockSignals(False)

        self.lbl_dt.setText(f"<b>dt = {self.dt:.6f}  [s]</b>")
        self.lbl_master.setText(f"Master pipe: #{self.master.pipe_id}")
        self.btn_minus.setEnabled(self.N_master > 3)
        self.final_dt = self.dt

    def _on_plus(self):
        self.N_master += 2
        self._recompute_auto()

    def _on_minus(self):
        if self.N_master <= 3:
            return
        self.N_master -= 2
        self._recompute_auto()

    def _recompute_auto(self):
        dt, results = _compute_mesh_for_master_N(
            self._pipes_sorted, self.master, self.N_master)
        self.dt      = dt
        self.results = results
        self._refresh_auto_table()

    # ── switch a mesh libera (permanente) ───────────────────────
    def _on_switch_free(self):
        self.mode = "free"
        self.btn_switch_free.setEnabled(False)
        self.btn_switch_free.setText("Free editing (active — no way back in this dialog)")
        self.btn_minus.setEnabled(False)
        self.btn_plus.setEnabled(False)
        self.btn_recalc.setVisible(True)

        # continuità: si parte dall'ultimo N calcolato in modalità auto,
        # non da zero — l'utente affina ulteriormente da lì
        self.N_by_pipe = {pipe: self.results[pipe][0] for pipe in self._pipes_sorted}
        self._recompute_free()
        self._build_free_table()

    def _build_free_table(self):
        self.table.blockSignals(True)
        self.table.setHorizontalHeaderLabels(self._COL_FREE)
        self.table.setEditTriggers(
            QTableWidget.DoubleClicked | QTableWidget.EditKeyPressed)

        for row, pipe in enumerate(self._pipes_sorted):
            N = self.N_by_pipe[pipe]
            dx = pipe.length_m / (N - 1)
            dev_pct = self.grid_dev[pipe]

            self.table.setItem(row, 0, self._cell(f"P{pipe.pipe_id}"))
            self.table.setItem(row, 1, self._cell(f"{pipe.length_m:.2f}"))
            self.table.setItem(row, 2, self._cell(str(N), editable=True))
            self.table.setItem(row, 3, self._cell(f"{dx:.4f}"))
            self.table.setItem(row, 4, self._cell(f"{pipe.wave_speed_design:.2f}"))
            dev_item = self._cell(f"{dev_pct:+.2f}")
            self._mark_deviation(dev_item, dev_pct)
            self.table.setItem(row, 5, dev_item)

        self.table.blockSignals(False)

    def _on_cell_changed(self, item: QTableWidgetItem):
        if self.mode != "free" or item.column() != 2:
            return

        pipe = self._pipe_for_row(item.row())
        old_N = self.N_by_pipe[pipe]

        try:
            val = int(item.text())
            if val < 3 or val % 2 == 0:
                raise ValueError
        except ValueError:
            self.table.blockSignals(True)
            item.setText(str(old_N))
            self.table.blockSignals(False)
            QMessageBox.warning(self, "Invalid N",
                "N must be an odd integer >= 3.")
            return

        if val > _MESH_MAX_N_WARN:
            QMessageBox.warning(self, "Large N",
                f"N = {val} for Pipe #{pipe.pipe_id} is unusually large.\n"
                "Check the memory/performance impact before running a "
                "Transient — this is not blocked, just flagged.")

        self.N_by_pipe[pipe] = val
        self._free_dirty = True
        self.lbl_dt.setText(
            "<b>⚠ N changed — press Recalculate to update dt / Δgrid%</b>")

    def _on_recalculate(self):
        self._recompute_free()
        self._build_free_table()

    def _recompute_free(self):
        dt_global, grid_dev = _compute_free_mesh(self._pipes_sorted, self.N_by_pipe)
        self.final_dt    = dt_global
        self.grid_dev    = grid_dev
        self._free_dirty = False
        self.lbl_dt.setText(
            f"<b>dt = {dt_global:.6f}  [s]</b>  "
            "(free mesh — minimum over all pipes' natural dt)")
        self.lbl_master.setText(
            "Free editing mode — wave_speed_design is never corrected; "
            "grid misalignment (Δgrid%) is flagged, not fixed.")

    # ── Apply / Cancel ───────────────────────────────────────────
    def _on_apply(self):
        if self.mode == "auto":
            for pipe, (N, a_corr) in self.results.items():
                self._apply_pipe(pipe, N, a_corr)
            self.final_dt = self.dt
        else:
            if self._free_dirty:
                self._recompute_free()   # applica sempre dati coerenti, silenziosamente
            for pipe, N in self.N_by_pipe.items():
                self._apply_pipe(pipe, N, pipe.wave_speed_design)

        self.accept()

    def _apply_pipe(self, pipe: "PipeItem", N: int, wave_speed: float):
        pipe.N           = N
        pipe.wave_speed  = wave_speed
        pipe.init_arrays()

        # una mesh diversa invalida qualunque dato di una simulazione
        # precedente riferito alla vecchia shape N — altrimenti rischio
        # di shape-mismatch se qualcosa li rilegge prima di una nuova
        # stabilization (rischio introdotto proprio dal poter rifare
        # mesh dopo aver già simulato, che prima non poteva succedere)
        pipe.H_steady   = None
        pipe.Q_steady   = None
        pipe.H_env_max  = None
        pipe.H_env_min  = None
        pipe.H_history  = None
        pipe.Q_history  = None
        pipe.H_snapshots = None


def _button_style_mesh(bold: bool = False, kind: str = "neutral") -> str:
    """Stile bottoni locale a MeshDialog: neutro River Slate, stesso
    padding (5px 12px) e raggio (4px) del vecchio stile colorato."""
    return theme.button_qss("5px 12px", kind=kind, bold=bold, radius=4)


# ─────────────────────────────────────────────
#  MainWindow
# ─────────────────────────────────────────────
class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
       
        self._current_file: str | None = None   # None = file mai salvato
        self.setWindowIcon(_svg_icon(_ICON_APP))
        self.setAcceptDrops(True)   # drag&drop di un .json — vedi dragEnterEvent/dropEvent
        # la view è sempre attiva, ma i save/export sono disabilitati finché non c'è New o Open
        self.setWindowTitle(APP_NAME)
        #self.resize(1280, 800)
        self.scene = HydraulicScene()
        self.view  = HydraulicView(self.scene)

        splitter = theme.hover_splitter(Qt.Horizontal)
        splitter.addWidget(self.view)
        self.right_container = QWidget()
        splitter.addWidget(self.right_container)
        splitter.setSizes([int(self.sf*950), int(self.sf*250)])
        self.setCentralWidget(splitter)

        self._build_right_container()
        self._build_toolbar()
        self._build_menubar()
        self._connect_signals()
        self._apply_validators()
        self.statusBar().showMessage(
            "Right-click canvas → node  |  Right-click node → Join to…  |  "
            "Right-click pipe → Delete  |  Right-click = delete conn.  |  "
            "Double-click → properties  |  Scroll Wheel → zoom")
        self._set_file_actions_enabled(False)
        self.view.setEnabled(False)
        QTimer.singleShot(0, lambda: self.view.ensureVisible(0, 0, 1, 1))

    def _apply_validators(self):
        """Applica validatori numerici a tutti i QLineEdit della mainwindow."""
        v_pos = _num_validator(0.0, 1e12, 6)
        v_any = _num_validator()
    
        # campi che accettano solo positivi
        for ed in [self.simtime, self.dt, self.density, self.gravity]:
            ed.setValidator(v_pos)

    def _set_file_actions_enabled(self, enabled: bool):
        self.act_save.setEnabled(enabled)
        self.act_save_as.setEnabled(enabled)
        self.view.setEnabled(enabled)
        
        # altri bottoni che dipendono da un file aperto

    def _connect_signals(self):
        self.scene.pipes_changed.connect(self._update_pipe_list)
        self.scene.nodes_changed.connect(self._update_node_list)
        self.scene.pipes_changed.connect(lambda _: setattr(self.scene, 'unsaved_changes', True))
        self.scene.nodes_changed.connect(lambda _: setattr(self.scene, 'unsaved_changes', True))
        # elementi creati o caricati mentre le annotazioni sono accese
        # devono nascere gia' annotati
        self.scene.pipes_changed.connect(lambda _: self.scene.apply_annotations())
        self.scene.nodes_changed.connect(lambda _: self.scene.apply_annotations())
        #self.btn_open_results.clicked.connect(self._open_results_window)

    def _open_results_window(self):
        if not hasattr(self, '_last_params') or self._last_params is None:
            QMessageBox.warning(self, "No data", "Run a simulation first.")
            return
        win = ResultsWindow(self.scene, self._last_params, parent=self)
        win.showMaximized()
        
    def _open_results_window_hgl(self):
        if any(pipe.H_env_max is None for pipe in self.scene.pipes):
            QMessageBox.warning(self, "No transient data",
                "Run a Transient simulation first.\n"
                "The envelope (H_env_max / H_env_min) is not available yet.")
            return
        win = ResultsWindowHGL(self.scene.pipes, parent=self)
        win.showMaximized()        
        
    def _update_pipe_list(self, pipes: list):
        self.pipe_list.clear()
        if not pipes:
            self.pipe_list.addItem('(none)')
            return
        for p in pipes:
            self.pipe_list.addItem(
                f'P_{p.pipe_id}:  {p.node_out.name} → {p.node_in.name}')

    def _update_node_list(self, nodes: list):
        self.node_list.clear()
        if not nodes:
            self.node_list.addItem('(none)')
            return
        for p in nodes:
            self.node_list.addItem(f"N_{p.node_id}: {p.name}")
        

    def _build_right_container(self):
    
        # Card River Slate per i QGroupBox, titolo in grassetto DENTRO la card.
        # Ingombro identico al vecchio stile: margin-top 18 + padding-top 18
        # = 36 px sopra il contenuto, ora tutti dentro la card.
        self.right_container.setStyleSheet(
            theme.card_groupbox_qss(top_space=36, title_top=11, title_left=8))
        
        btn_style = theme.button_qss("3px 10px", radius=5)   # (non usato)

    
        layout = QVBoxLayout(self.right_container)
        layout.setContentsMargins(int(self.sf*10), int(self.sf*10), 
                                  int(self.sf*10), int(self.sf*10))
        layout.setSpacing(int(self.sf*54))                         # spaziatura tra i gruppi
    
        # ── Simulation Control ───────────────────────────────────────────
        sim_group = QGroupBox("Simulation control")
        sim_group.setToolTip("Numerical integration parameters")
        sim_layout = QFormLayout(sim_group)
        sim_layout.setSpacing(int(self.sf*8))
        sim_layout.setContentsMargins(int(self.sf*10), int(self.sf*10), 
                                      int(self.sf*10), int(self.sf*10))
    
    
        self.simtime = QLineEdit()
        self.simtime.setText("10.0")
        #self.simtime.setPlaceholderText("e.g. 3600")
        sim_layout.addRow("Simulation time (s):", self.simtime)
    
        self.dt = QLineEdit()
        #self.dt.setPlaceholderText("e.g. 0.01")
        sim_layout.addRow("Time step Δt (s):", self.dt)
    
        self.sol_resolution = QSpinBox()
        self.sol_resolution.setMinimum(0)
        self.sol_resolution.setSingleStep(2)
        self.sol_resolution.setValue(4)
        self.sol_resolution.valueChanged.connect(
            lambda v: self.sol_resolution.setValue(v if v % 2 == 0 else v + 1)
        )
        sim_layout.addRow("Output every N steps:", self.sol_resolution)
    
        layout.addWidget(sim_group)
    
        # ── Fluid Properties ─────────────────────────────────────────────
        fluid_group = QGroupBox("Fluid properties")
        fluid_layout = QFormLayout(fluid_group)
        fluid_layout.setSpacing(8)
        fluid_layout.setContentsMargins(int(self.sf*10), int(self.sf*10), 
                                        int(self.sf*10), int(self.sf*10))    
        self.gravity = QLineEdit()
        self.gravity.setText("9.81")
        self.gravity.setPlaceholderText("9.81")
        fluid_layout.addRow("Gravity (m/s²):", self.gravity)
    
        self.density = QLineEdit()
        self.density.setText("1000.0")
        self.density.setPlaceholderText("1000.0")
        fluid_layout.addRow("Density (kg/m³):", self.density)
        
        self.po_amb = QLineEdit()
        self.po_amb.setText("1.0")
        self.po_amb.setPlaceholderText("ambient pressure in bar")
        fluid_layout.addRow("ambient po (bar):", self.po_amb)
    
        layout.addWidget(fluid_group)
    
        # ── Output Plots ─────────────────────────────────────────────────
        plot_group = QGroupBox("Livegraphs while Sim is running")
        plot_layout = QFormLayout(plot_group)
        plot_layout.setSpacing(8)
        plot_layout.setContentsMargins(int(self.sf*10), int(self.sf*10), 
                                        int(self.sf*10), int(self.sf*10))
    
          # ── riga Pipe ─────────────────────────────────────────────
        pipe_row = QWidget()
        pipe_hl  = QHBoxLayout(pipe_row)
        pipe_hl.setContentsMargins(0, 0, 0, 0)
        pipe_hl.setSpacing(6)
        self.pipe_list = QComboBox()
        self.plot_pipe = QRadioButton("livegraph")
        pipe_hl.addWidget(self.pipe_list, stretch=1)
        pipe_hl.addWidget(self.plot_pipe)
        plot_layout.addRow("Pipe:", pipe_row)
    
          # ── riga Node ─────────────────────────────────────────────
        node_row = QWidget()
        node_hl  = QHBoxLayout(node_row)
        node_hl.setContentsMargins(0, 0, 0, 0)
        node_hl.setSpacing(6)
        self.node_list = QComboBox()
        self.plot_node = QRadioButton("livegraph")
        self.plot_node.setChecked(True)
        node_hl.addWidget(self.node_list, stretch=1)
        node_hl.addWidget(self.plot_node)
        plot_layout.addRow("Node:", node_row)
    
          # ── radiobutton autoesclusivi ─────────────────────────────
        self.plot_button_group = QButtonGroup(self)
        self.plot_button_group.addButton(self.plot_pipe)
        self.plot_button_group.addButton(self.plot_node)
    
        layout.addWidget(plot_group)
    
      # ── Messages ─────────────────────────────────────────────────────
        msg_group = QGroupBox(">_  Messages")   # ">_" al posto dell'icona terminale
        #_set_groupbox_font(msg_group)
        msg_layout = QVBoxLayout(msg_group)
        msg_layout.setContentsMargins(int(self.sf*3), int(self.sf*3), 
                                      int(self.sf*3), int(self.sf*3))
    
        # barra con bottone clear
        msg_toolbar = QWidget()
        msg_toolbar_layout = QHBoxLayout(msg_toolbar)
        msg_toolbar_layout.setContentsMargins(0, 0, 0, 0)
        msg_toolbar_layout.addStretch()
    
        self.btn_clear_msg = QPushButton()
        self.btn_clear_msg.setIcon(_svg_icon(_ICON_CLEAR))
        self.btn_clear_msg.setIconSize(QSize(int(self.sf*27), int(self.sf*27)))
        self.btn_clear_msg.setFixedSize(int(self.sf*27), int(self.sf*27))
        # larghezza ribadita nel QSS (vedi nota su min-width in theme.py)
        self.btn_clear_msg.setStyleSheet(
            "QPushButton { border: none; background: transparent; padding: 0px; }"
            f"QPushButton:hover {{ background-color: {P['error_bg']}; border-radius: 4px; }}"
            + theme.fixed_width_qss(int(self.sf*27), border=0))
        self.btn_clear_msg.setToolTip("Clear messages")
        #self.btn_clear_msg.setStyleSheet("""
        #    QPushButton { border: 1px solid #D3D1C7; border-radius: 4px; background: transparent; }
        #    QPushButton:hover { background-color: #FADBD8; border-color: #F1948A; }
        #    QPushButton:pressed { background-color: #F5B7B1; }
        #""")
        self.btn_clear_msg.clicked.connect(lambda: self.msgBox.clear())
        msg_toolbar_layout.addWidget(self.btn_clear_msg)
        
        msg_layout.addWidget(msg_toolbar)

        self.msgBox = QTextBrowser()
        self.msgBox.setReadOnly(True)
        self.msgBox.setStyleSheet("background-color: rgb(228, 242, 242);")
        self.msgBox.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        #self.msgBox.setMinimumHeight(110)
        msg_layout.addWidget(self.msgBox)
    
        layout.addWidget(msg_group, stretch=1)
        #layout.addStretch()
    
    
    def _build_toolbar(self):
        tb = QToolBar("Tools", self)
        self.addToolBar(tb)
        
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.setIconSize(QSize(int(self.sf*42), int(self.sf*42)))
        
        self.act_newfile = QAction(_svg_icon(_ICON_NEW_FILE), "New", self)
        self.act_newfile.triggered.connect(self._new_file)
        tb.addAction(self.act_newfile)       
        tb.addSeparator()

        self.act_save_as = QAction(_svg_icon(_ICON_SAVE_AS), "Save as", self)
        self.act_save_as.triggered.connect(self._save_as)
        tb.addAction(self.act_save_as)        
        tb.addSeparator()

        self.act_save = QAction(_svg_icon(_ICON_SAVE), "Save", self)
        self.act_save.triggered.connect(self._save_to_file)
        tb.addAction(self.act_save)        
        tb.addSeparator()
        
        self.act_open = QAction(_svg_icon(_ICON_OPEN_FOLDER), "Open", self)
        self.act_open.triggered.connect(self._open_file)
        tb.addAction(self.act_open)        
        tb.addSeparator()     
        
        self.act_close = QAction(_svg_icon(_ICON_CLOSE), "Close", self)
        self.act_close.triggered.connect(self._close_file)
        tb.addAction(self.act_close)        
        tb.addSeparator()     

        self.act_conn = QAction(_svg_icon(_ICON_JOIN_NODES), "Join by ID", self)
        self.act_conn.triggered.connect(self._connect_by_id_dialog)
        tb.addAction(self.act_conn)
        tb.addSeparator()

        self.act_mesh = QAction(_svg_icon(_ICON_MESH), "Mesh", self) 
        self.act_mesh.triggered.connect(self._mesh)
        tb.addAction(self.act_mesh)
        tb.addSeparator()
        
        self.act_init = QAction(_svg_icon(_ICON_INIT), "InitState", self) 
        self.act_init.triggered.connect(self._start_stabilization)
        tb.addAction(self.act_init)
        tb.addSeparator()
        
        self.act_run = QAction(_svg_icon(_ICON_PLAY), "RunSim", self) 
        self.act_run.triggered.connect(self._start_simulation)
        tb.addAction(self.act_run)
        tb.addSeparator()

        self.act_results = QAction(_svg_icon(_ICON_RESULTS), "Plot f(t)", self)
        self.act_results.triggered.connect(self._open_results_window)
        self.act_results.setEnabled(False)   # si abilita solo dopo simulazione
        tb.addAction(self.act_results)
        tb.addSeparator()

        self.act_results_hgl = QAction(_svg_icon(_ICON_RESULTS_HGL), "HGL (x)", self)
        self.act_results_hgl.triggered.connect(self._open_results_window_hgl)
        self.act_results_hgl.setEnabled(False)   # si abilita solo dopo un Transient
        tb.addAction(self.act_results_hgl)
        tb.addSeparator()
        
        # ── Annotazioni dati sul canvas ────────────────────────
        # QToolButton con MenuButtonPopup: il corpo accende/spegne
        # (ed e' checkable, quindi indica lo stato), la freccia apre il
        # menu con la scelta di COSA mostrare. Le due voci sono
        # indipendenti e possono essere entrambe attive.
        self.act_annot = QAction(_svg_icon(_ICON_ANNOTATION), "Data", self)
        self.act_annot.setCheckable(True)
        self.act_annot.toggled.connect(self._toggle_annotations)

        self.act_annot_pipes = QAction("Pipe data", self)
        self.act_annot_pipes.setCheckable(True)
        self.act_annot_pipes.toggled.connect(self._annot_selection_changed)

        self.act_annot_nodes = QAction("Node data", self)
        self.act_annot_nodes.setCheckable(True)
        self.act_annot_nodes.toggled.connect(self._annot_selection_changed)

        self.menu_annot = QMenu(self)
        self.menu_annot.setStyleSheet(MENU_STYLE)
        self.menu_annot.addAction(self.act_annot_pipes)
        self.menu_annot.addAction(self.act_annot_nodes)

        btn_annot = QToolButton(self)
        btn_annot.setDefaultAction(self.act_annot)
        btn_annot.setMenu(self.menu_annot)
        btn_annot.setPopupMode(QToolButton.MenuButtonPopup)
        btn_annot.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.addWidget(btn_annot)
        tb.addSeparator()

        self.act_about = QAction(_svg_icon(_ICON_INFO), "About", self) 
        self.act_about.triggered.connect(self._show_help)
        tb.addAction(self.act_about)
        tb.addSeparator()

        self.act_manual = QAction(_svg_icon(_ICON_MANUAL), "Manual", self)
        self.act_manual.triggered.connect(self._show_manual)
        tb.addAction(self.act_manual)
        tb.addSeparator()

        #act_stop_but = QAction("STOP", self)
        #act_stop_but.triggered.connect(self._stop_simulation)
        #tb.addAction(act_stop_but)

    # ── Annotazioni dati ──────────────────────────────────────
    def _toggle_annotations(self, checked: bool):
        """
        Click sul corpo del pulsante: accende o spegne l'ultimo set scelto.
        Se non e' mai stato scelto nulla (o l'utente ha tolto entrambe le
        spunte dal menu) la prima accensione propone ENTRAMBE le voci.
        """
        if checked and not (self.act_annot_pipes.isChecked()
                            or self.act_annot_nodes.isChecked()):
            # i toggled() innescati qui rientrano in _annot_selection_changed,
            # che e' idempotente: si limita a riapplicare lo stato
            self.act_annot_pipes.setChecked(True)
            self.act_annot_nodes.setChecked(True)
        self._apply_annotations()

    def _annot_selection_changed(self, _checked: bool):
        """
        Spunta cambiata nel menu. Due comportamenti voluti:
          - spuntare una voce a pulsante spento e' una richiesta esplicita
            di vedere quel set, quindi accende il pulsante;
          - togliere entrambe le spunte equivale a spegnere, e il pulsante
            si de-preme di conseguenza.
        """
        any_on = (self.act_annot_pipes.isChecked()
                  or self.act_annot_nodes.isChecked())
        if any_on != self.act_annot.isChecked():
            # setChecked rientra in _toggle_annotations, che riapplica
            self.act_annot.setChecked(any_on)
            return
        self._apply_annotations()

    def _apply_annotations(self):
        """Unico punto in cui lo stato dell'interfaccia viene tradotto nei
        flag della scena. Visibilita' effettiva = pulsante acceso AND voce
        spuntata."""
        on = self.act_annot.isChecked()
        self.scene.annot_pipes = on and self.act_annot_pipes.isChecked()
        self.scene.annot_nodes = on and self.act_annot_nodes.isChecked()
        self.scene.apply_annotations()

    def _build_menubar(self):
        """
        Menu bar che rispecchia la toolbar (stesse QAction, riusate: cliccare
        nel menu o sulla toolbar esegue la stessa azione e condivide lo stato
        enabled/disabled) e aggiunge l'unico comando che la toolbar non ha:
        "Open Recent". Va chiamato DOPO _build_toolbar(), che crea le self.act_*.
        """
        mb = self.menuBar()

        # ── File ────────────────────────────────────────────────
        m_file = mb.addMenu("&File")
        m_file.addAction(self.act_newfile)
        m_file.addAction(self.act_open)

        # sottomenu Open Recent (dinamico) — riempito da _update_recent_menu()
        self.menu_recent = m_file.addMenu("Open &Recent")
        # QAction pre-allocate: create una volta, riusate (mai distrutte/ricreate).
        # Le prime k vengono riempite coi path, le altre restano nascoste.
        self._recent_actions = []
        for _ in range(_MAX_RECENT_FILES):
            act = QAction(self)
            act.setVisible(False)
            act.triggered.connect(self._open_recent)
            self.menu_recent.addAction(act)
            self._recent_actions.append(act)
        self.menu_recent.addSeparator()
        self.act_clear_recent = QAction("Clear Recent", self)
        self.act_clear_recent.triggered.connect(self._clear_recent)
        self.menu_recent.addAction(self.act_clear_recent)

        m_file.addSeparator()
        m_file.addAction(self.act_save)
        m_file.addAction(self.act_save_as)
        m_file.addSeparator()
        m_file.addAction(self.act_close)

        # ── Model ───────────────────────────────────────────────
        m_model = mb.addMenu("&Model")
        m_model.addAction(self.act_conn)
        m_model.addAction(self.act_mesh)

        # ── Simulate ────────────────────────────────────────────
        m_sim = mb.addMenu("&Simulate")
        m_sim.addAction(self.act_init)
        m_sim.addAction(self.act_run)
        m_sim.addSeparator()
        m_sim.addAction(self.act_results)
        m_sim.addAction(self.act_results_hgl)

        # ── View ────────────────────────────────────────────────
        # stesse QAction della toolbar: stato condiviso, nessuna
        # duplicazione di logica
        m_view = mb.addMenu("&View")
        m_view.addAction(self.act_annot)
        m_view.addSeparator()
        m_view.addAction(self.act_annot_pipes)
        m_view.addAction(self.act_annot_nodes)

        # ── Help ────────────────────────────────────────────────
        m_help = mb.addMenu("&Help")
        m_help.addAction(self.act_manual)
        m_help.addAction(self.act_about)

        # popola il sottomenu recenti allo stato iniziale
        self._update_recent_menu()

    # ── Recent files (persistiti via QSettings) ─────────────────
    def _recent_paths(self) -> list:
        """Legge la lista dei recenti da QSettings (lista di path assoluti,
        dal più recente al più vecchio). Robusta a valori mancanti/corrotti."""
        s = QSettings()
        val = s.value(_RECENT_KEY, [])
        if val is None:
            return []
        if isinstance(val, str):
            # QSettings può restituire una str quando la lista ha 1 solo
            # elemento. In più PySide6 rilegge una lista VUOTA come stringa
            # vuota (PyQt5 dava None): senza il guard su `val`,
            # _clear_recent() lascerebbe un recente fantasma con path "".
            return [val] if val else []
        try:
            return [str(p) for p in val]
        except TypeError:
            return []

    def _write_recent_paths(self, paths: list):
        QSettings().setValue(_RECENT_KEY, paths)

    def _add_recent(self, path: str):
        """Registra un file come 'recente': lo mette in testa, deduplica, e
        applica il tetto massimo. Chiamato dopo un open o un save-as riusciti."""
        if not path:
            return
        path = os.path.abspath(path)
        self._remember_dir(path)
        paths = self._recent_paths()
        # dedup: rimuovi eventuale occorrenza precedente (case-insensitive su
        # Windows sarebbe più corretto, ma os.path.abspath basta per il caso comune)
        paths = [p for p in paths if os.path.normcase(p) != os.path.normcase(path)]
        paths.insert(0, path)           # in testa (più recente)
        del paths[_MAX_RECENT_FILES:]   # tetto massimo
        self._write_recent_paths(paths)
        self._update_recent_menu()

    def _update_recent_menu(self):
        """Riempie le QAction pre-allocate con i path correnti. Le voci oltre il
        numero di recenti restano nascoste. 'Clear Recent' si disabilita se vuoto."""
        paths = self._recent_paths()
        for i, act in enumerate(self._recent_actions):
            if i < len(paths):
                p = paths[i]
                # testo: "1  nomefile.json" con il path completo come tooltip
                act.setText(f"{i + 1}  {os.path.basename(p)}")
                act.setData(p)            # path completo nel dato dell'azione
                act.setToolTip(p)
                act.setVisible(True)
            else:
                act.setData(None)
                act.setVisible(False)
        self.act_clear_recent.setEnabled(bool(paths))

    def _open_recent(self):
        """Slot delle voci recenti. Ricava il path dal sender, applica lo stesso
        guard di _open_file, gestisce con grazia il file mancante."""
        act = self.sender()
        if act is None:
            return
        path = act.data()
        if not path:
            return
        if not os.path.isfile(path):
            QMessageBox.warning(self, "File not found",
                f"The file no longer exists:\n{path}\n\n"
                "It will be removed from the recent list.")
            # rimuovi la voce morta dalla lista e aggiorna il menu
            paths = [p for p in self._recent_paths()
                     if os.path.normcase(p) != os.path.normcase(path)]
            self._write_recent_paths(paths)
            self._update_recent_menu()
            return
        # stesso guard di _open_file: non aprire sopra un modello già presente
        if self.scene.nodes or self.scene.pipes:
            QMessageBox.warning(self, "Model already open",
                "A model is already open.\n"
                "Close it before opening a new one.\n\n"
                "(File → New to clear the canvas)")
            return
        self._load_project_from_path(path)

    # ── Cartella iniziale dei dialog Open/Save ──────────────────
    def _start_dir(self) -> str:
        """
        Cartella da cui partono i dialog di apertura/salvataggio:
        l'ultima usata (persistita in QSettings), oppure la cartella
        della app al primo avvio o se l'ultima non esiste piu'.
        """
        last = QSettings().value(_LAST_DIR_KEY, "")
        if isinstance(last, str) and last and os.path.isdir(last):
            return last
        return _app_dir()

    def _remember_dir(self, file_path: str):
        """Salva la cartella di file_path come ultima usata. Chiamata da
        _add_recent(), da cui passano Open, Save, Save as, Open Recent e
        drag&drop: un solo punto copre tutti i casi."""
        if file_path:
            QSettings().setValue(_LAST_DIR_KEY,
                                 os.path.dirname(os.path.abspath(file_path)))

    def _clear_recent(self):
        self._write_recent_paths([])
        self._update_recent_menu()

    def _start_stabilization(self):
        for node in self.scene.nodes.values():
            if node.node_type == "PRV":
                is_terminal = node.properties.get("Terminal valve", False)
                has_out     = len(node.pipes_out) > 0
                if is_terminal and has_out:
                    QMessageBox.warning(self, "PRV not properly configured",
                        f"{node.name}: 'Terminal valve' option is active but a pipe_out is connected.")
                    return
                if not is_terminal and not has_out:
                    QMessageBox.warning(self, "PRV not properly configured",
                        f"{node.name}: 'Terminal valve' option is off -> pipe_out must be added.")
                    return          # ← mancava
                                    # ← il return orfano era qui
        if not self.scene.mesh_valid:
            QMessageBox.warning(self, "Invalid mesh",
                "Parameters have changed. Run the mesh first.")
            return
        self._launch(SimMode.STABILIZATION)
    
    def _start_simulation(self):
        # ── check PRV topologia ───────────────────────────────────
        for node in self.scene.nodes.values():
            if node.node_type == "PRV":
                is_terminal = node.properties.get("Terminal valve", False)
                has_out     = len(node.pipes_out) > 0
                if is_terminal and has_out:
                    QMessageBox.warning(self, "PRV not properly configured",
                        f"{node.name}: 'Terminal valve' option is active but a pipe_out is connected.")
                    return
                if not is_terminal and not has_out:
                    QMessageBox.warning(self, "PRV not properly configured",
                        f"{node.name}: 'Terminal valve' option is off -> pipe_out must be added.")
                    return
    
        # ── check steady state snapshot ───────────────────────────
        if any(pipe.H_steady is None for pipe in self.scene.pipes):
            QMessageBox.warning(self, "Steady state missing",
                "Snapshot_steady_state not available.\n"
                "Execute stabilization process first.")
            return
    
        # ── mesh valida? ──────────────────────────────────────────
        if not self.scene.mesh_valid:
            QMessageBox.warning(self, "Invalid mesh",
                "Parameters changed since last mesh.\n"
                "Run the mesh first.")
            return
    
        # ── steady state valido? ──────────────────────────────────
        if not self.scene.steady_state_valid:
            QMessageBox.warning(self, "Steady state missing",
                "Run stabilization (Init) first\n"
                "before launching the transient.")
            return
    
        # ── check buffer (fallback) ───────────────────────────────
        if any(len(pipe.H) == 0 for pipe in self.scene.pipes):
            QMessageBox.warning(self, "Buffers not initialized",
                "Calculation buffers have not been allocated.\n"
                "Run Mesh and then Init first.")
            return
    
        self._launch(SimMode.TRANSIENT)

    def _launch(self, mode: SimMode):
        # ── 1. leggi parametri dalla GUI ─────────────────────────────
        try:
            params = SimulationParams(
                sim_time       = float(self.simtime.text()),
                dt             = float(self.dt.text()),
                sol_resolution = self.sol_resolution.value(),
                density        = float(self.density.text()),
                gravity        = float(self.gravity.text()),
                p_amb          = float(self.po_amb.text()),
            )
            self._last_params = params
            # ── 2b. propaga rho e g su tutti i nodi e pipes ───────────
            for pipe in self.scene.pipes:
                pipe.rho = params.density
                pipe.g   = params.gravity
                pipe.po  = params.p_amb
            
            for node in self.scene.nodes.values():
                node.rho = params.density
                node.g   = params.gravity
                node.po  = params.p_amb
                
        except ValueError:
            QMessageBox.warning(self, "Invalid parameters",
                                "Check the simulation parameters.")
            return

        # ── 2. alloca arrays storia temporale ─────────────────────
        n_steps = int(params.sim_time / params.dt)

        if mode == SimMode.STABILIZATION:
            # loop a passo dt: salva ogni sol_resolution step
            n_saved = math.ceil(n_steps / params.sol_resolution)
            for pipe in self.scene.pipes:
                pipe.init_arrays()          # azzera anche i buffer
                pipe.init_history(n_saved)
            for node in self.scene.nodes.values():
                node.init_arrays(n_saved)
            self._fill_Ho_Qo()

        elif mode == SimMode.TRANSIENT:
            # loop a macro-step = 2*dt (vedi _run_transient): n_steps va
            # forzato pari, poi save_every è in unità di macro-step.
            # Stessa identica formula usata dentro _run_transient —
            # se cambia una delle due, va cambiata anche l'altra.
            if n_steps % 2 != 0:
                n_steps -= 1
            n_macro_steps = n_steps // 2
            save_every    = max(1, params.sol_resolution // 2)
            n_saved       = math.ceil(n_macro_steps / save_every)
            for pipe in self.scene.pipes:
                # ── il transitorio parte da steady state ─────────────
                pipe.H  = pipe.H_steady.copy()
                pipe.Q  = pipe.Q_steady.copy()
                pipe.H0 = pipe.H_steady.copy()
                pipe.Q0 = pipe.Q_steady.copy()
                # ─────────────────────────────────────────────────────
                pipe.init_history(n_saved)  # solo history
            for node in self.scene.nodes.values():
                node.init_arrays(n_saved)   # solo history

        # ── 2b. pre-calcola curve + reset stato nodi ──────────────
        # Eseguito ad ogni _launch() indipendentemente da mode:
        # i reset vanno fatti sia prima di una nuova stabilization
        # sia prima di un nuovo transient, per evitare che stati
        # persistenti (Q_tent, snapshot N0/Y0/T0 del governor)
        # vengano ereditati da run precedenti.
        for node in self.scene.nodes.values():

            if node.node_type == "SurgeTank":
                if mode == SimMode.TRANSIENT:
                    node._Z_current  = getattr(node, "_Z_current_steady",  0.0)
                    node._H_current  = getattr(node, "_H_current_steady",  0.0)
                    node._Qp_current = getattr(node, "_Qp_current_steady", 0.0)

            if node.node_type == "AirTank":
                if mode == SimMode.TRANSIENT:
                    node._Z_current  = getattr(node, "_Z_current_steady",  0.0)
                    node._H_current  = getattr(node, "_H_current_steady",  0.0)
                    node._Qp_current = getattr(node, "_Qp_current_steady", 0.0)
                    node._V_current  = getattr(node, "_V_current_steady",  0.0)
                    node._p_current  = getattr(node, "_p_current_steady",  0.0)
                    node._CONST       = getattr(node, "_CONST_steady", 0.0)
                    node._Hb          = getattr(node, "_Hb_steady",    0.0)
                           
            elif node.node_type == "PRV":
                if mode == SimMode.STABILIZATION:
                    node._prv_state  = "closed"
                    node._Kv_current = 0.0
                    node._Q_current  = 0.0
                    node._H_current  = 0.0
                    node._p_current  = 0.0
                else:  # TRANSIENT
                    node._prv_state  = getattr(node, "_prv_state_steady",  "closed")
                    node._Kv_current = getattr(node, "_Kv_current_steady", 0.0)
                    node._Q_current  = getattr(node, "_Q_current_steady",  0.0)
                    node._H_current  = getattr(node, "_H_current_steady",  0.0)
                    node._p_current  = getattr(node, "_p_current_steady",  0.0)            
            
            elif node.node_type == "CheckValve":
                # Stesso pattern del PRV sopra. In STABILIZATION si riparte
                # sempre da "open" (assunzione richiesta dalla logica a 2
                # pass di _run_stabilization): senza questo reset, una
                # seconda stabilization di fila erediterebbe lo stato
                # "closed" lasciato dalla precedente, per puro accidente
                # (attributo Python mai azzerato), non per progetto.
                # In TRANSIENT si ripristina dallo snapshot accettato.
                #
                # NOTA: la persistenza dello stato attraverso
                # stabilization/transient/accept e' gestita qui; la logica di
                # transizione open<->closed step-per-step vive in
                # sim_worker._apply_checkvalve_bc_moc (automa Thorley).
                if mode == SimMode.STABILIZATION:
                    node._checkvalve_state = "open"
                    node._Q_current  = 0.0
                    node._dH_current = 0.0
                else:  # TRANSIENT
                    node._checkvalve_state = getattr(node, "_checkvalve_state_steady", "open")
                    node._Q_current  = getattr(node, "_Q_current_steady",  0.0)
                    node._dH_current = getattr(node, "_dH_current_steady", 0.0)

                # §3.5 — reset del buffer secante e degli eventi a OGNI run
                # transient (altrimenti una seconda run erediterebbe il buffer
                # della precedente). Attivo da inizio transient: traccia (t,v)
                # sempre, anche in forward.
                node._cv_t_buf   = []      # storico tempi   (t)  a passo 2*dt
                node._cv_v_buf   = []      # storico velocita (v)  = Q_v/A_cv
                node._cv_prev_v   = None   # v del macro-step precedente (sign flip)
                node._cv_reversed = False  # inversione gia' rilevata?
                node._cv_dvdt     = 0.0    # dv/dt secante, congelata all'inversione
                node._cv_v_steady = None   # V_steady (set al 1o campione del transient)
                node._cv_clipped  = False  # oltre clip su X? (asse ortogonale a state)
                node._checkvalve_events = []   # log diagnostico delle transizioni
            
            elif node.node_type == "Pump":
                result = node.suter_curves_data
                if result is None:
                    QMessageBox.critical(self, "Pump error",
                        f"Cannot compute Suter curves "
                        f"for {node.name}.")
                    return
                node._wh_cached, node._wb_cached = result
                if mode == SimMode.TRANSIENT:
                    node._Q_current    = getattr(node, "_Q_current_steady",    None)
                    node._Nrpm_current = getattr(node, "_Nrpm_current_steady", 0.0)                

            elif node.node_type == "Turbine":
                # _Q_current: reset SOLO per stabilization — il transient
                # deve ereditare il Q convergiuto dalla stabilization come
                # punto di partenza per fsolve (guess migliore di y*Qn)
                if mode == SimMode.STABILIZATION:
                    node._Q_current = None
                else:
                    node._Q_current    = getattr(node, "_Q_current_steady",    None)
                    node._Nrpm_current = getattr(node, "_Nrpm_current_steady", 0.0)
                    node._y_current    = getattr(node, "_y_current_steady",    0.0)                    
                # _governor_initialized: reset SEMPRE — ad ogni nuovo
                # transient la fotografia N0/Y0/T0 va rifatta sullo
                # stato stazionario corrente, non ereditata da run
                # precedenti (questo era il bug della vecchia versione)
                node._governor_initialized = False

                # interpola curve Q11/T11 dal file hillchart
                result = node.turbine_curves_data
                if result is None:
                    QMessageBox.critical(self, "Turbine error",
                        f"Cannot compute Q11/T11 curves "
                        f"for node #{node.node_id}.\n"
                        f"Check the hillchart file selected "
                        f"in the node properties.")
                    return
                node._Q11_interp, node._T11_interp, node._y_min_hillchart, node._y_max_hillchart = result

        # ── 3. crea worker e thread ──────────────────────────────────
        self._thread = QThread()
        self._worker = SimulationWorker(
            list(self.scene.pipes),
            list(self.scene.nodes.values()),
            params, mode)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(lambda: self.view.setEnabled(True))

        # ── connetti signal worker → MainWindow ───────────────────
        # NOTA MIGRAZIONE: qui c'era la connessione a
        # worker.stabilization_converged. Quel segnale appartiene al worker,
        # che vive nel thread di simulazione, ma veniva EMESSO dal thread GUI
        # (il click su Accept). Con connessione Auto e una lambda senza
        # context object, PyQt5 la eseguiva diretta mentre PySide6 la accoda
        # al thread del sender — che a quel punto e' gia' terminato
        # (finished -> thread.quit()), quindi lo slot non veniva mai chiamato
        # e steady_state_valid restava False: "Steady state missing" al
        # lancio del transitorio. Ora il segnale e' della dialog (thread GUI)
        # e la connessione e' fatta sotto, dopo che dlg esiste.

        # ── apri dialog e lancia ──────────────────────────────────
        self.view.setEnabled(False)
        # in _launch(), prima di creare SimulationDialog
        
        # ── leggi selezione plot ───────────────────────────────────
        plot_node_obj = None
        if self.plot_node.isChecked():
            current_text = self.node_list.currentText()
            try:
                node_id = int(current_text.split("_")[1].split(":")[0])
                plot_node_obj = self.scene.nodes.get(node_id)
            except (IndexError, ValueError):
                plot_node_obj = None

        plot_pipe_obj = None
        if self.plot_pipe.isChecked():
            current_text = self.pipe_list.currentText()
            try:
                pipe_id = int(current_text.split("_")[1].split(":")[0])
                plot_pipe_obj = next(
                    (p for p in self.scene.pipes if p.pipe_id == pipe_id), None)
            except (IndexError, ValueError):
                plot_pipe_obj = None                
                
        # ── apri dialog ────────────────────────────────────────────
        self.view.setEnabled(False)
        dlg = SimulationDialog(self._worker, params, mode, self,
                       plot_node=plot_node_obj,
                       plot_pipe=plot_pipe_obj)

        # Emesso da SimulationDialog._accept_steady_state(), cioe' dal thread
        # GUI: sender e receiver stanno entrambi qui, la connessione e'
        # diretta e lo slot gira prima che exec() ritorni. Identico su
        # PyQt5 e PySide6.
        dlg.steady_state_accepted.connect(
            lambda: setattr(self.scene, 'steady_state_valid', True))
        dlg.steady_state_accepted.connect(self._print_steady_state)
        #dlg = SimulationDialog(self._worker, params, mode, self,
                               #plot_node=plot_node_obj)
        self._thread.start()
        dlg.exec()   # modale: MainWindow aspetta qui
        self.act_results.setEnabled(True)
        self.act_results_hgl.setEnabled(True)

    def _stop_simulation(self):
        self.stop_requested = True
        
    def _fill_Ho_Qo(self):
        # ATTENZIONE: node_out è quello a monte. |Out| -----> |In|
        #             node_in è quello a valle.
        RHO = float(self.density.text())
        g = float(self.gravity.text())
        pipes = self.scene.pipes
        for pipe in pipes:
            qo = pipe.qt0
            ho = pipe.ht0
            R  = pipe.R
            DX = pipe.dx
            dH = R*qo*abs(qo)*DX
            N =  pipe.N
            for n in range(N):                
                pipe.Q[n]  = pipe.qt0
                pipe.Q0[n] = pipe.qt0
                pipe.H[n]  = ho - n*dH
                pipe.H0[n] = ho - n*dH
                

    def _connect_by_id_dialog(self):
        dlg = ConnectByIdDialog(self)
        if dlg.exec() == QDialog.Accepted:
            self.scene.connect_by_id(dlg.sb_a.value(), dlg.sb_b.value())

    def _show_help(self):
        dlg = AboutDialog(self)
        dlg.exec()

    def _show_manual(self):
        # General app manual: index dialog (ManualDialog), distinct from
        # the contextual node_type/pipe help (HelpDialog), which stays
        # unchanged and is also reachable from here as the "Component
        # Help" section (redundant access). No .md content written yet
        # for the general entries: ManualDialog shows the placeholder
        # until they're added.
        ManualDialog(parent=self).exec()

    def _print_steady_state(self):
        """
        Stampa nel msgBox le portate e carichi a fine stabilization per ogni pipe.
        """
        if not self.scene.pipes:
            self.msgBox.append("No pipes present.")
            return
    
        if self.scene.pipes[0].Q_history is None:
            self.msgBox.append("No data available. Run stabilization first.")
            return
        self.msgBox.append("\n")
        self.msgBox.append("<b>── Steady State Results ──</b>")
        for pipe in self.scene.pipes:
            Q_up   = pipe.Q_history[-1, 0]
            Q_down = pipe.Q_history[-1, 1]
            H_up   = pipe.H_history[-1, 0]
            H_down = pipe.H_history[-1, 1]
            
            self.msgBox.append(f"\nPipe#{pipe.pipe_id}  ({pipe.node_out.name} → {pipe.node_in.name}):  ")                         
            self.msgBox.append(f"Q_up={Q_up:.4f}  Q_down={Q_down:.4f}  [m³/s]")
            self.msgBox.append(f"H_up={H_up:.4f}  H_down={H_down:.4f}  [m]")


    def _new_file(self):
        # ── verifica modifiche non salvate, come in _close_file ──
        if self.scene.unsaved_changes:
            reply = QMessageBox.question(
                self, "Unsaved changes",
                "The current model has unsaved changes.\n"
                "Do you want to save before starting a new model?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
    
            if reply == QMessageBox.Cancel:
                return
            if reply == QMessageBox.Yes:
                self._save_to_file()
                if self.scene.unsaved_changes:   # save annullato
                    return
    
        # ── azzera la scena ───────────────────────────────────────
        self.scene.clear()
        self.scene._draw_grid()
        self.scene.nodes.clear()
        self.scene.pipes.clear()
        self.scene._node_counter = 1
        self.scene._pipe_counter = 1

        # ── aggiorna le combobox (i clear() sopra non emettono signal) ──
        self._update_pipe_list([])
        self._update_node_list([])

        # ── resetta stato ──────────────────────────────────────────
        self._current_file = None
        self.scene.project_path = None     # ← nuova riga
        # memoria di copia legata al progetto: vedi commento in
        # HydraulicScene.__init__ (hillchart relativo alla cartella)
        self.scene.node_clipboard = None
        self.scene.unsaved_changes = False
        self.setWindowTitle(f"{APP_NAME} — new model")
        self._set_file_actions_enabled(True)
        self.view.setEnabled(True)

    def _open_file(self):
        # ── 1. verifica se c'è già un modello attivo ──────────────
        if self.scene.nodes or self.scene.pipes:
            QMessageBox.warning(self, "Model already open",
                "A model is already open.\n"
                "Close it before opening a new one.\n\n"
                "(File → New to clear the canvas)")
            return
    
        # ── 2. apri filesystem ────────────────────────────────────
        path, _ = QFileDialog.getOpenFileName(
            self, "Open model", self._start_dir(), "JSON files (*.json)")
        if not path:
            return   # utente ha annullato
    
        self._load_project_from_path(path)

    def _load_project_from_path(self, path: str):
        """
        Legge, valida e carica in scena il modello JSON al path dato.
        Fattorizzata da _open_file() perché riusata anche dal
        drag&drop sulla view (vedi HydraulicView.dropEvent /
        MainWindow._on_json_dropped).

        NOTA: non ripete il controllo "modello già aperto" del punto 1
        di _open_file() — il chiamante deve averlo già fatto (per il
        drag&drop lo fa _on_json_dropped tramite lo stesso guard usato
        per abilitare/disabilitare il drop).
        """
        # ── 3. leggi e valida il JSON ─────────────────────────────
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            QMessageBox.critical(self, "File read error",
                f"The file is not valid JSON:\n{e}")
            return
        except OSError as e:
            QMessageBox.critical(self, "File open error",
                f"Cannot open the file:\n{e}")
            return
    
        # ── 4. controlla che le chiavi minime esistano ────────────
        if "nodes" not in data or "pipes" not in data:
            QMessageBox.critical(self, "Invalid file",
                "The JSON file does not contain the 'nodes' and 'pipes' keys.\n"
                "This is not a valid hydraulic model file.")
            return
    
        ## tipi nodo ammessi
        VALID_TYPES = {"WaterTank", "Junction", "Valve", "CheckValve", "Pump", "PumpSimp",
                       "SurgeTank", "Turbine", "PRV", "AirTank"}
    
        # apertura di un altro progetto: la memoria di copia del
        # precedente non e' piu' valida (path relativi degli asset)
        self.scene.node_clipboard = None

        # ── 5. ricostruisci i nodi ────────────────────────────────
        try:
            id_map: dict[int, NodeItem] = {}   # old_id → NodeItem creato
            saved_N: dict = {}                 # pipe → N letto dal file (cache mesh)
    
            for n in data["nodes"]:
                # campi obbligatori per ogni nodo
                if not all(k in n for k in ("id", "type", "x", "y")):
                    raise ValueError(f"Malformed node: {n}")
                if n["type"] not in VALID_TYPES:
                    raise ValueError(f"Unknown node type: {n['type']}")
    
                node = self.scene.add_node(n["type"], n["x"], n["y"])
                node.name       = n.get("name", node.name)
                node.properties = n.get("properties", {})
                id_map[n["id"]] = node
    
            # ── 6. ricostruisci i pipes ───────────────────────────
            for p in data["pipes"]:
                if not all(k in p for k in ("id", "node_out_id", "node_in_id")):
                    raise ValueError(f"Malformed pipe: {p}")
    
                na = id_map.get(p["node_out_id"])
                nb = id_map.get(p["node_in_id"])
                if na is None or nb is None:
                    raise ValueError(
                        f"Pipe {p['id']}: node not found "
                        f"(out={p['node_out_id']}, in={p['node_in_id']})")
    
                _, err = self.scene.connect_nodes(na, nb)
                if err:
                    raise ValueError(f"Pipe {p['id']}: {err}")
    
                # assegna proprietà idrauliche
                pipe = self.scene.pipes[-1]   # l'ultimo creato
                pipe.diameter_m = p.get("diameter_m", 0.5)
                pipe.length_m   = p.get("length_m",   10.0)
                pipe.manning    = p.get("manning",    0.01)
                pipe.wave_speed = p.get("wave_speed", 1000.0)
                # file vecchi non hanno wave_speed_design: fallback sul
                # wave_speed salvato (best-effort, potrebbe già essere
                # un valore corretto dal mesh di quella sessione, non il
                # target fisico originale — non recuperabile altrimenti)
                pipe.wave_speed_design = p.get("wave_speed_design", pipe.wave_speed)
                pipe.ht0        = p.get("H_to",       0.0)
                pipe.qt0        = p.get("Q_to",       0.0)

                # N è opzionale (cache mesh): presente solo se il file è stato
                # salvato con una mesh valida. File vecchi/senza cache non lo
                # hanno → saved_N resta senza voce per quel pipe → la verifica
                # fallirà e si rimesherà, esattamente come prima di questa feature.
                N_val = p.get("N")
                if isinstance(N_val, int) and N_val >= 2:
                    saved_N[pipe] = N_val

        except ValueError as e:
            # qualcosa di malformato — azzera quello che è stato creato parzialmente
            self.scene.clear()
            self.scene._draw_grid()
            self.scene.nodes.clear()
            self.scene.pipes.clear()
            QMessageBox.critical(self, "Model error",
                f"Error while reading the model:\n{e}")
            return
    
        # ── 6b. verifica e applicazione della mesh cache ──────────
        # Stato di partenza pulito: nessuna mesh valida finché la verifica non
        # passa. (connect_nodes ha già azzerato mesh_valid per ogni pipe durante
        # il caricamento; lo riaffermiamo qui per non dipendere da quell'ordine.)
        self.scene.mesh_valid = False
        self.scene.mesh_dt    = None

        mesh_dt_saved = None
        if isinstance(data.get("metadata"), dict):
            mesh_dt_saved = data["metadata"].get("mesh_dt")

        cache_ok = False
        if mesh_dt_saved is not None and len(saved_N) == len(self.scene.pipes):
            # tutti i pipe hanno un N salvato e c'è un dt: candidabile a cache
            ok, dt_ok = verify_mesh_cache(self.scene.pipes, saved_N, mesh_dt_saved)
            if ok:
                # coerente → applico N e wave_speed salvati, ripristino lo stato
                # meshato senza chiedere all'utente di rimeshare
                for pipe in self.scene.pipes:
                    pipe.N = saved_N[pipe]
                    pipe.init_arrays()
                self.scene.mesh_valid = True
                self.scene.mesh_dt    = dt_ok
                # il dt va battezzato nel suo lineEdit, altrimenti mesh_valid è
                # True ma la simulazione non ha il passo temporale
                if hasattr(self, "dt") and self.dt is not None:
                    self.dt.setText(f"{round_sig(dt_ok, 4)}")
                cache_ok = True

        if not cache_ok:
            # nessuna cache valida (file vecchio, geometria modificata, o dati
            # incoerenti): comportamento storico — l'utente rimesha quando vuole
            self.scene.mesh_valid = False
            self.scene.mesh_dt    = None

        # ── 7. aggiorna stato finestra ────────────────────────────
        self._current_file = path
        self.scene.project_path = path     # ← nuova riga
        self.setWindowTitle(f"{APP_NAME} — {os.path.basename(path)}")
        self.statusBar().showMessage(f"Opened: {path}")
        self._set_file_actions_enabled(True)   # ← aggiunta
        self._add_recent(path)                 # registra tra i file recenti
        print(f"Model loaded: {len(self.scene.nodes)} nodes, "
              f"{len(self.scene.pipes)} pipes")
        self.scene.unsaved_changes = False

        # centra/adatta la view sul modello appena caricato — senza
        # questo le scrollbar restano dove capitano (residuo del
        # progetto precedente, o (0,0) di default all'avvio), spesso
        # fuori da dove il modello è effettivamente disegnato
        QTimer.singleShot(0, self._center_view_on_model)

    def _model_bounding_rect(self) -> QRectF:
        """
        Bounding box del modello effettivo (nodi + pipe), NON di tutta
        la scena: la griglia di sfondo (_draw_grid) è fatta di
        QGraphicsLineItem veri e propri aggiunti alla scena, quindi
        scene.itemsBoundingRect() includerebbe sempre l'intero canvas
        fisso (self.scene.width x self.scene.height), non il modello.
        """
        rect = QRectF()
        for node in self.scene.nodes.values():
            rect = rect.united(node.sceneBoundingRect())
        for pipe in self.scene.pipes:
            rect = rect.united(pipe.sceneBoundingRect())
        return rect

    def _center_view_on_model(self):
        """
        Sposta lo SCROLL della view in modo che il centro del bounding
        box del modello (nodi + pipe) coincida col centro della
        viewport — senza toccare il livello di zoom, che resta quello
        attuale. Chiamata a fine caricamento file: prima non c'era
        nessun reset, le scrollbar restavano dove capitava (residuo
        della sessione precedente, o (0,0) se era il primo file aperto
        dopo l'avvio) — spesso fuori da dove il modello è disegnato.
        """
        rect = self._model_bounding_rect()
        if rect.isEmpty() or rect.isNull():
            return
        self.view.centerOn(rect.center())

    def _dragged_json_path(self, event) -> str | None:
        """
        Restituisce il path se il drag trasporta esattamente un
        singolo file .json e non c'è già un progetto aperto (stesso
        stato che governa self.view.isEnabled()), altrimenti None.
        """
        if self.view.isEnabled():
            return None
        if not event.mimeData().hasUrls():
            return None
        urls = event.mimeData().urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        path = urls[0].toLocalFile()
        if not path.lower().endswith(".json"):
            return None
        return path

    def dragEnterEvent(self, event):
        if self._dragged_json_path(event) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self._dragged_json_path(event) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        path = self._dragged_json_path(event)
        if path is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self._on_json_dropped(path)

    def _on_json_dropped(self, path: str):
        """
        Chiamata da dropEvent quando un .json viene rilasciato sulla
        finestra. Stesso guard "modello già aperto" di _open_file(),
        poi delega a _load_project_from_path().
        """
        if self.scene.nodes or self.scene.pipes:
            QMessageBox.warning(self, "Model already open",
                "A model is already open.\n"
                "Close it before dropping a new one.\n\n"
                "(File → New to clear the canvas)")
            return
        self._load_project_from_path(path)


    def _close_file(self):
        # ── 1. verifica modifiche non salvate ─────────────────────
        if self.scene.unsaved_changes:
            reply = QMessageBox.question(
                self, "Unsaved changes",
                "There are unsaved changes.\n"
                "Do you want to save before closing?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
    
            if reply == QMessageBox.Cancel:
                return                      # l'utente ha ripensato
            if reply == QMessageBox.Yes:
                self._save_to_file()        # salva, poi prosegui
                if self.scene.unsaved_changes:   # il save è stato annullato (no path scelto)
                    return
    
        # ── 2. azzera la scena ────────────────────────────────────
        self.scene.clear()
        self.scene._draw_grid()
        self.scene.nodes.clear()
        self.scene.pipes.clear()
        self.scene._node_counter = 1
        self.scene._pipe_counter = 1
    
        # ── 3. resetta stato ──────────────────────────────────────
        self._current_file = None
        self.scene.project_path = None
        self.scene.node_clipboard = None
        self.scene.unsaved_changes = False
        self.setWindowTitle(APP_NAME)
        self.statusBar().showMessage(
            "Model closed. Press New to start or Open to load a file.")
        self._set_file_actions_enabled(False)
        self.view.setEnabled(False)
    
        # ── 4. aggiorna le combobox ───────────────────────────────
        self._update_pipe_list([])
        self._update_node_list([])


    def _save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save model", self._start_dir(), "JSON files (*.json)")
        if not path:
            return
        self._current_file = path
        self.setWindowTitle(f"{APP_NAME} — {os.path.basename(path)}")
        self._write_json(path)
        self.statusBar().showMessage(f"Saved: {path}")
        self._add_recent(path)                 # registra tra i file recenti


    def _save_to_file(self):
        if self._current_file is None:
            path, _ = QFileDialog.getSaveFileName(
                self, "Save model", self._start_dir(), "JSON files (*.json)")
            if not path:
                return
            self._current_file = path
            self.setWindowTitle(f"{APP_NAME} — {os.path.basename(path)}")
        self._write_json(self._current_file)
        self.statusBar().showMessage(f"Saved: {self._current_file}")
        self._add_recent(self._current_file)   # registra tra i file recenti


    def _write_json(self, path: str):       # ← solo path, niente str come argomento
        nodes_data = []
        for node in sorted(self.scene.nodes.values(), key=lambda n: n.node_id):
            nodes_data.append({
                "id":         node.node_id,
                "type":       node.node_type,
                "name":       node.name,
                "x":          node.pos().x(),
                "y":          node.pos().y(),
                "properties": node.properties,
            })
    
        data = {
            "metadata": {
                "version": "1.0",
                "description": "Hydraulic network model",
                # dt globale dell'ultima mesh applicata (cache verificabile al
                # reload). None se non c'è una mesh valida: in quel caso i pipe
                # non avranno "N" e il reload rimesherà come di consueto.
                "mesh_dt": self.scene.mesh_dt,
            },
            "nodes": nodes_data,
            "pipes": [],
        }
    
        pipes_data = []
        for pipe in sorted(self.scene.pipes, key=lambda p: p.pipe_id):
            entry = {
                "id":          pipe.pipe_id,
                "node_out_id": pipe.node_out.node_id,
                "node_in_id":  pipe.node_in.node_id,
                "diameter_m":  pipe.diameter_m,
                "length_m":    pipe.length_m,
                "manning":     pipe.manning,
                "wave_speed":         pipe.wave_speed,
                "wave_speed_design":  pipe.wave_speed_design,
                "H_to":        pipe.ht0,
                "Q_to":        pipe.qt0,
            }
            # N salvato SOLO se la mesh è valida: un N presente nel file è una
            # promessa di coerenza che verify_mesh_cache() controllerà al reload.
            # Se la mesh non è valida non scriviamo N, così il file resta
            # indistinguibile da uno "senza cache" e forza il remesh.
            if self.scene.mesh_valid and pipe.N and pipe.N >= 2:
                entry["N"] = pipe.N
            pipes_data.append(entry)
        data["pipes"] = pipes_data
    
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.scene.unsaved_changes = False
        print(f"Model saved to: {path}")


    def _mesh(self):
        """
        Valida i pipe, calcola la mesh automatica iniziale (master a
        L/a_design minimo + ricerca del più piccolo N_master dispari
        che soddisfa la tolleranza) e apre MeshDialog per il refine
        interattivo (+)/(-) o lo switch alla mesh libera.

        Nessuna scrittura sul modello qui: succede solo dentro
        MeshDialog, su Apply esplicito dell'utente — Cancel non tocca
        nulla.
        """
        pipes = list(self.scene.pipes)
        if len(pipes) == 0:
            self.msgBox.append('>_ There are no pipes to mesh')
            return

        # ── validazione ────────────────────────────────────────────
        for pipe in pipes:
            if pipe.length_m == 0:
                QMessageBox.critical(self, "Mesh Error",
                    f"Pipe #{pipe.pipe_id} has length_m = 0. Operation cancelled.")
                return
            if pipe.wave_speed_design == 0:
                QMessageBox.critical(self, "Mesh Error",
                    f"Pipe #{pipe.pipe_id} has wave_speed = 0. Operation cancelled.")
                return

        # ── ricerca automatica iniziale ───────────────────────────
        result = _compute_auto_mesh(pipes)
        if result is None:
            QMessageBox.warning(self, "Mesh Warning",
                "Cannot satisfy tolerance within N_master = 999.\n"
                "Check the wave_speed values or increase the tolerance.")
            return
        master, N_master, dt, results, la_values = result

        # ── dialog interattiva: scrive sul modello solo su Apply ──
        dlg = MeshDialog(self, pipes, master, N_master, dt, results, la_values)
        if dlg.exec() == QDialog.Accepted:
            self.scene.mesh_valid = True
            self.scene.mesh_dt    = dlg.final_dt   # dt globale, persistito per save/reload
            self.scene.steady_state_valid = False
            dtrounded = round_sig(dlg.final_dt, 4)
            self.dt.setText(f"{dtrounded}")


if __name__ == "__main__":
    # ── High-DPI: perche' questa riga e non piu' AA_EnableHighDpiScaling ──
    # In Qt6 lo High-DPI scaling e' SEMPRE attivo e AA_EnableHighDpiScaling
    # e' un no-op deprecato: toglierlo non cambia nulla, lasciarlo nemmeno.
    # Cio' che cambia davvero e' la ROUNDING POLICY del devicePixelRatio:
    #   Qt5 (con AA_EnableHighDpiScaling) -> dpr arrotondato all'intero
    #   Qt6 (default)                     -> dpr frazionario (PassThrough)
    # Su uno schermo al 125%/150% i due danno screen.size() diversi, e da
    # li' passa TUTTO il layout: ogni self.sf = min(w/2880, h/1800) cambia
    # valore e le finestre risultano scalate male. Forzando Round si
    # riottengono gli stessi identici numeri di PyQt5.
    # NB: va chiamata PRIMA di costruire la QApplication.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.Round)
    app = QApplication(sys.argv)
    # Tema River Slate: Fusion + palette + QSS globale (vedi theme.py).
    # Non tocca il font: il pin qui sotto resta quello di sempre.
    theme.apply(app)

    # Pin del font applicativo (vedi UI_FONT_FAMILY in cima al file).
    # Va fatto PRIMA di costruire qualsiasi widget, altrimenti quelli gia'
    # creati conservano il font del tema.
    if UI_FONT_FAMILY:
        _f = QFont(UI_FONT_FAMILY)
        _f.setPointSizeF(UI_FONT_POINTSIZE)
        app.setFont(_f)

    # Identità applicativa per QSettings (recent files & future preferenze):
    # senza questi, QSettings non sa dove/come persistere in modo stabile.
    app.setOrganizationName(APP_NAME)
    app.setApplicationName(APP_NAME)

    MIN_SPLASH_MS = 6500   # durata minima a schermo, indipendente dai tempi di caricamento

    # Splash animato (vedi splash_screen.py): sfondo da splashscreen.svg,
    # barra di avanzamento e messaggio di stato disegnati dal codice.
    splash = AnimatedSplash.create("splashscreen.svg")
    t0 = time.time()
    if splash is not None:
        splash.show()
        splash.set_progress(0.15, "Loading modules…", animate=False)
        app.processEvents()   # forza il repaint prima del caricamento pesante

    win = MainWindow()

    if splash is not None:
        # riempie la barra fino al 100 % nel tempo che manca a MIN_SPLASH_MS
        splash.run_to_completion(min_total_ms=MIN_SPLASH_MS, t0=t0)
        splash.fade_out_and_finish(win)   # dissolvenza, poi chiude lo splash
    win.showMaximized()
    sys.exit(app.exec())
