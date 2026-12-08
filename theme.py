# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
Tema "River Slate" per Hydro-Canvas.

Applica stile Fusion + palette + QSS globale, e offre gli helper usati
dalle singole finestre (card per i QGroupBox, pulsanti, liste, grafici
pyqtgraph, splitter sottile).

REGOLA DI QUESTO MODULO: cambia solo l'ASPETTO (colori, bordi, raggi).
Non tocca né il font dell'applicazione (UI_FONT_FAMILY / UI_FONT_POINTSIZE
restano quelli di hydraulic_canvas_16.py) né le taglie: i padding del QSS
sono calibrati perché l'altezza di campi, combo, spin box, pulsanti e
header resti identica a quella del Fusion nudo, e gli helper delle card
conservano lo spazio verticale (margin-top + padding-top) dei vecchi
QGroupBox. Così tutti i fattori di scala int(self.sf*N) continuano a
produrre esattamente le stesse geometrie.

Uso: theme.apply(app) subito dopo aver creato la QApplication, prima di
costruire qualsiasi finestra.
"""
from __future__ import annotations

import os
import tempfile

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QSplitter, QSplitterHandle

from palette import PALETTE as P
from resources import _ICON_CHEVRON_DOWN, _ICON_CHEVRON_UP


# ─────────────────────────────────────────────────────────────────
#  Icone del QSS (chevron)
# ─────────────────────────────────────────────────────────────────
# Il QSS accetta solo url() a file. Le chevron sono SVG inline in
# resources.py (come tutte le altre icone): qui vengono scritte una
# volta in una cartella temporanea e referenziate con percorso ASSOLUTO,
# così funzionano da qualunque working directory e anche dall'eseguibile
# PyInstaller.
def _icon_dir() -> str:
    d = os.path.join(tempfile.gettempdir(), "hyq_theme_icons")
    os.makedirs(d, exist_ok=True)
    for name, svg in (("chevron_up.svg", _ICON_CHEVRON_UP),
                      ("chevron_down.svg", _ICON_CHEVRON_DOWN)):
        path = os.path.join(d, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                if f.read() == svg:
                    continue
        except OSError:
            pass
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
    return d.replace("\\", "/")


# ─────────────────────────────────────────────────────────────────
#  QSS globale
# ─────────────────────────────────────────────────────────────────
# NB sui padding: valori calibrati contro il Fusion nudo (stessa
# altezza di sizeHint). Non cambiarli senza rimisurare.
#
# NB su min-width dei QPushButton (66 px di contenuto = gli 80 px minimi
# che Fusion dà ai pulsanti con testo): il QSS la applica a ogni polish
# come setMinimumWidth, quindi SOVRASCRIVE un setFixedWidth / setFixedSize
# fatto nel codice (anche se chiamato dopo: Qt ripete il polish quando il
# widget entra nel layout). Per un pulsante con larghezza fissata da
# codice, aggiungere al suo QSS locale fixed_width_qss(...) con la stessa
# larghezza: vedi results_window (Export) e MeshDialog (+/-).
def _build_qss(icons: str) -> str:
    return f"""
QMainWindow, QDialog {{ background: {P['bg']}; }}
QToolTip {{
    background: {P['ink']}; color: white; border: none; padding: 4px 6px;
}}

/* ---- Barra menu, toolbar, status bar ---- */
QMenuBar {{ background: {P['bg']}; color: {P['ink']}; }}
/* bordo di 2 px = cornice del Fusion (stessa geometria); invisibile tranne
   una linea di 1 px in basso, ottenuta col gradiente */
QToolBar {{
    background: {P['bg']}; border: 2px solid {P['bg']};
    border-bottom-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {P['bg']}, stop:0.49 {P['bg']}, stop:0.5 {P['line']}, stop:1 {P['line']});
}}
QToolBar::separator {{ background: {P['line']}; width: 1px; margin: 8px 2px 8px 3px; }}
QStatusBar {{ background: {P['bg']}; color: {P['muted']}; }}
QStatusBar::item {{ border: none; }}

/* ---- Card (QGroupBox senza stile proprio) ---- */
QGroupBox {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 10px;
    margin-top: 0px; padding: 18px 2px 1px 2px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 10px; top: 4px; color: {P['ink']};
}}

/* ---- Campi ---- */
QLineEdit {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    padding: 2px 0px; selection-background-color: {P['accent']};
}}
QComboBox {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    padding: 2px 1px; selection-background-color: {P['accent']};
}}
QAbstractSpinBox {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    padding: 1px 0px; selection-background-color: {P['accent']};
}}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus {{ border: 1px solid {P['accent']}; }}
QLineEdit:read-only {{ background: {P['bg']}; color: {P['muted']}; }}
QLineEdit:read-only:focus {{ border: 1px solid {P['line']}; }}
QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled {{
    background: {P['bg']}; color: {P['muted']};
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border; width: 16px; border: none; background: transparent;
}}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
    background: {P['bg']};
}}
QAbstractSpinBox::up-arrow {{ image: url({icons}/chevron_up.svg); width: 9px; height: 9px; }}
QAbstractSpinBox::down-arrow {{ image: url({icons}/chevron_down.svg); width: 9px; height: 9px; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url({icons}/chevron_down.svg); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{
    background: {P['surface']}; border: 1px solid {P['line']};
    selection-background-color: {P['info_bg']}; selection-color: {P['ink']};
}}

/* ---- Pulsanti ---- */
QPushButton {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    padding: 3px 6px; min-width: 66px; color: {P['ink']};
}}
QPushButton:hover {{ border-color: {P['accent']}; color: {P['accent']}; }}
QPushButton:pressed {{ background: {P['info_bg']}; }}
QPushButton:disabled {{ color: {P['muted']}; border-color: {P['line']}; background: {P['bg']}; }}
QPushButton[flat="true"] {{
    background: transparent; border: 1px solid transparent; padding: 2px 6px;
}}
QPushButton[flat="true"]:hover {{ background: {P['info_bg']}; border-color: {P['info_bg']}; }}
QPushButton[flat="true"]:pressed {{ background: {P['accent_soft']}; }}
QPushButton[flat="true"]:disabled {{ background: transparent; border-color: transparent; }}
QPushButton#primary {{ background: {P['accent']}; border-color: {P['accent']}; color: white; }}
QPushButton#primary:hover {{ background: {P['accent_dark']}; color: white; }}
QPushButton#primary:disabled {{ background: {P['bg']}; border-color: {P['line']}; color: {P['muted']}; }}

/* ---- Liste, tabelle, testo ---- */
QListWidget, QListView {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    alternate-background-color: {P['alt_row']};
    selection-background-color: {P['info_bg']}; selection-color: {P['ink']};
}}
QTableWidget, QTableView {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
    gridline-color: {P['line']}; alternate-background-color: {P['alt_row']};
    selection-background-color: {P['info_bg']}; selection-color: {P['ink']};
}}
QTableCornerButton::section {{ background: {P['bg']}; border: none; }}
QHeaderView::section {{
    background: {P['bg']}; color: {P['muted']}; border: none;
    padding: 0px 2px; font-weight: 600;
}}
QTextEdit, QTextBrowser, QPlainTextEdit {{
    background: {P['surface']}; border: 1px solid {P['line']}; border-radius: 6px;
}}

/* ---- Scrollbar sottili ---- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {P['line']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {P['accent_soft']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {P['line']}; border-radius: 3px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {P['accent_soft']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0px; width: 0px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def apply(app: QApplication) -> None:
    """Stile Fusion + palette + QSS globale. Il font NON viene toccato."""
    app.setStyle("Fusion")
    pal = app.palette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "surface"),
                      (QPalette.AlternateBase, "alt_row"), (QPalette.Text, "ink"),
                      (QPalette.WindowText, "ink"), (QPalette.ButtonText, "ink"),
                      (QPalette.Button, "surface"), (QPalette.Highlight, "accent"),
                      (QPalette.Mid, "line"), (QPalette.PlaceholderText, "muted"),
                      (QPalette.ToolTipBase, "ink"), (QPalette.Link, "accent")):
        pal.setColor(role, QColor(P[key]))
    pal.setColor(QPalette.HighlightedText, QColor("white"))
    pal.setColor(QPalette.ToolTipText, QColor("white"))
    for grp in (QPalette.Disabled,):
        pal.setColor(grp, QPalette.Text, QColor(P["muted"]))
        pal.setColor(grp, QPalette.WindowText, QColor(P["muted"]))
        pal.setColor(grp, QPalette.ButtonText, QColor(P["muted"]))
        pal.setColor(grp, QPalette.Base, QColor(P["bg"]))
    app.setPalette(pal)
    app.setStyleSheet(_build_qss(_icon_dir()))


# ─────────────────────────────────────────────────────────────────
#  Card per i QGroupBox
# ─────────────────────────────────────────────────────────────────
def card_groupbox_qss(top_space: int, title_top: int, title_left: int = 12,
                      centered: bool = False, title_size: str | None = None,
                      title_color: str | None = None) -> str:
    """
    QGroupBox come card bianca arrotondata con il titolo DENTRO la card.

    top_space = margin-top + padding-top del vecchio stile: viene
    conservato tutto come padding-top, quindi l'ingombro del box e la
    posizione del contenuto restano identici al pixel. Cambia solo il
    disegno: lo spazio che prima stava sopra il bordo ora sta dentro.
    """
    pos = "top center" if centered else "top left"
    left = "" if centered else f"left: {title_left}px;"
    size = f"font-size: {title_size};" if title_size else ""
    color = title_color or P["ink"]
    return f"""
        QGroupBox {{
            font-weight: bold; {size}
            background: {P['surface']};
            border: 1px solid {P['line']};
            border-radius: 10px;
            margin-top: 0px;
            padding: {top_space}px 0px 0px 0px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: {pos};
            {left}
            top: {title_top}px;
            padding: 0px;
            color: {color};
        }}
    """


# ─────────────────────────────────────────────────────────────────
#  Pulsanti
# ─────────────────────────────────────────────────────────────────
def button_qss(padding: str | None = "5px 12px", kind: str = "neutral",
               bold: bool = False, radius: int = 6,
               min_width: str | None = None) -> str:
    """
    Stile locale di un QPushButton, a padding invariato rispetto al
    vecchio stile colorato (così la taglia non cambia).

    kind: "neutral" (bianco, hover in accento), "primary" (accento pieno,
    al massimo uno per vista), "danger" (neutro, hover in rosso: Stop),
    "highlight" (azzurro con testo scuro: azioni che devono risaltare).
    padding=None: non dichiarato, come nei vecchi stili che non lo
    avevano (box model QSS di default = 0).
    """
    pad = f"padding: {padding};" if padding is not None else "padding: 0px;"
    weight = "font-weight: bold;" if bold else ""
    mw = f"min-width: {min_width};" if min_width is not None else "min-width: 0px;"
    if kind == "highlight":
        base = (f"background-color: {P['highlight']}; border: 1px solid {P['highlight_border']};"
                f" color: {P['ink']};")
        hover = f"background-color: {P['highlight_hover']}; border-color: {P['accent']}; color: {P['ink']};"
        pressed = f"background-color: {P['accent_soft']};"
    elif kind == "primary":
        base = f"background-color: {P['accent']}; border: 1px solid {P['accent']}; color: white;"
        hover = f"background-color: {P['accent_dark']}; border-color: {P['accent_dark']}; color: white;"
        pressed = f"background-color: {P['accent_dark']};"
    else:
        base = f"background-color: {P['surface']}; border: 1px solid {P['line']}; color: {P['ink']};"
        hcol = P["error"] if kind == "danger" else P["accent"]
        hbg = P["error_bg"] if kind == "danger" else P["surface"]
        hover = f"background-color: {hbg}; border-color: {hcol}; color: {hcol};"
        pressed = f"background-color: {P['error_bg'] if kind == 'danger' else P['info_bg']};"
    return f"""
        QPushButton {{
            {base} border-radius: {radius}px; {pad} {mw} {weight}
        }}
        QPushButton:hover {{ {hover} }}
        QPushButton:pressed {{ {pressed} }}
        QPushButton:disabled {{
            background-color: {P['bg']}; color: {P['muted']}; border-color: {P['line']};
        }}
    """


def fixed_width_qss(total_width: int, padding_lr: int = 0, border: int = 1) -> str:
    """Blocca nel QSS la larghezza totale `total_width` (quella passata a
    setFixedWidth/setFixedSize). min/max-width nel QSS si riferiscono al
    contenuto, quindi si tolgono padding e bordo dei due lati."""
    c = max(total_width - 2 * padding_lr - 2 * border, 0)
    return f"QPushButton {{ min-width: {c}px; max-width: {c}px; }}"


def icon_button_qss(padding: str = "4px 6px", radius: int = 4) -> str:
    """Pulsante con sola icona (riordino sequenza HGL ecc.)."""
    return f"""
        QPushButton {{
            background-color: {P['surface']}; border: 1px solid {P['line']};
            border-radius: {radius}px; padding: {padding}; min-width: 0px;
        }}
        QPushButton:hover {{ background-color: {P['info_bg']}; border-color: {P['accent']}; }}
        QPushButton:pressed {{ background-color: {P['accent_soft']}; }}
        QPushButton:disabled {{ background-color: {P['bg']}; border-color: {P['line']}; }}
    """


# ─────────────────────────────────────────────────────────────────
#  Liste "piatte" dentro le card (finestre risultati)
# ─────────────────────────────────────────────────────────────────
def flat_list_qss(font_size: str = "8pt") -> str:
    return f"""
        QListWidget {{ border: none; font-size: {font_size}; background: transparent;
                       alternate-background-color: {P['alt_row']}; }}
        QListWidget::item:selected {{ background-color: {P['accent_soft']}; color: {P['ink']}; }}
        QListWidget::item:hover {{ background-color: {P['info_bg']}; }}
    """


def card_panel_qss(object_name: str) -> str:
    """Pannello QWidget come card bianca (serve WA_StyledBackground)."""
    return f"""
        QWidget#{object_name} {{
            background-color: {P['surface']};
            border: 1px solid {P['line']};
            border-radius: 10px;
        }}
    """


def section_label_qss() -> str:
    return f"color: {P['ink']}; padding: 2px 0px 1px 2px;"


# ─────────────────────────────────────────────────────────────────
#  Grafici pyqtgraph
# ─────────────────────────────────────────────────────────────────
def style_plot(plot, grid_alpha: float | None = None) -> None:
    """Sfondo bianco, assi in `axis`, etichette e tick in `muted`.
    La griglia pyqtgraph usa il colore della linea d'asse (ridotto da
    alpha): per questo l'asse è `axis` e non il più chiaro `line`.
    I colori delle curve NON vengono toccati."""
    import pyqtgraph as pg
    plot.setBackground(P["surface"])
    for name in ("left", "bottom", "right", "top"):
        ax = plot.getAxis(name)
        ax.setPen(pg.mkPen(P["axis"]))
        ax.setTextPen(pg.mkPen(P["muted"]))
    if grid_alpha is not None:
        plot.showGrid(x=True, y=True, alpha=grid_alpha)


# ─────────────────────────────────────────────────────────────────
#  Splitter sottile
# ─────────────────────────────────────────────────────────────────
class ThinSplitterHandle(QSplitterHandle):
    """Maniglia invisibile di 7 px; linea di 3 px in hover (accent_soft)
    e durante il trascinamento (accent)."""
    GRAB, LINE, INSET = 7, 3, 14

    def __init__(self, orientation, parent):
        super().__init__(orientation, parent)
        self.setAttribute(Qt.WA_Hover, True)
        self._hover = self._pressed = False

    def sizeHint(self) -> QSize:
        return QSize(self.GRAB, self.GRAB)

    def event(self, ev):
        t = ev.type()
        if t in (QEvent.HoverEnter, QEvent.Enter):
            self._hover = True; self.update()
        elif t in (QEvent.HoverLeave, QEvent.Leave):
            self._hover = False; self.update()
        elif t == QEvent.MouseButtonPress:
            self._pressed = True; self.update()
        elif t == QEvent.MouseButtonRelease:
            self._pressed = False; self.update()
        return super().event(ev)

    def paintEvent(self, _ev) -> None:
        if not (self._hover or self._pressed):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(P["accent" if self._pressed else "accent_soft"]))
        w, h, t, m = self.width(), self.height(), self.LINE, self.INSET
        if self.orientation() == Qt.Horizontal:
            r = QRectF((w - t) / 2, m, t, max(h - 2 * m, 0))
        else:
            r = QRectF(m, (h - t) / 2, max(w - 2 * m, 0), t)
        p.drawRoundedRect(r, t / 2, t / 2)
        p.end()


class ThinSplitter(QSplitter):
    def createHandle(self) -> QSplitterHandle:
        return ThinSplitterHandle(self.orientation(), self)


def hover_splitter(orientation=Qt.Horizontal) -> QSplitter:
    """Sostituto di QSplitter(orientation). Il comportamento (pannelli
    collassabili o no) resta quello di default di QSplitter, come prima."""
    sp = ThinSplitter(orientation)
    sp.setHandleWidth(ThinSplitterHandle.GRAB)
    return sp
