# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

# Finestra di visualizzazione risultati post-simulazione.
# Dipende da: PySide6, pyqtgraph, numpy, openpyxl
 
import math
import numpy as np
# PySide6: fissa esplicitamente il binding di pyqtgraph. Senza questo
# pyqtgraph fa auto-detect e potrebbe agganciarsi a un altro binding se
# presente nell'ambiente. Va impostato PRIMA dell'import di pyqtgraph.
import os as _os_pgcfg
_os_pgcfg.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
import pyqtgraph as pg
from resources import _ICON_EXPORT, _svg_icon
import theme
from palette import PALETTE as P
import os
import re
from pathlib import Path
from datetime import datetime

import pandas as pd
from openpyxl.styles import Font
 
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QListWidget, QListWidgetItem,
    QLabel, QComboBox, QPushButton,
    QWidget, QSplitter, QSizePolicy,
    QFrame, QFileDialog,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication
 
# ── Costanti UI ────────────────────────────────────────────────────────────────
 
_PLOTTABLE_TYPES = ("Pump", "PumpSimp", "Valve", "SurgeTank", "Turbine", "PRV", "AirTank", "CheckValve")
 
# Grandezze per pipe
_PIPE_QUANTITIES = [
    "H  [m]",
    "Q  [m³/s]",
    "V  [m/s]",
    "p_rel  [m]",
]
 
# Grandezze per tipo nodo
_NODE_QUANTITIES = {
    "Pump": [
        "Q  [m³/s]",
        "H  [m]",
        "N_rpm  [rpm]",
        "Torque  [N·m]",
        "Adimensional  (v, h, α, β)",
    ],
    "PumpSimp": [
        "Q  [m³/s]",
        "H  [m]",
        "N_rpm  [rpm]",
        "Torque  [N·m]",
        "Adimensional  (v, h, α, β)",
    ],
    "Turbine": [
        "Q  [m³/s]",
        "H  [m]",
        "N_rpm  [rpm]",
        "Torque  [N·m]",
        "y(t)  [-]",
        "Adimensional  (v, h, α, β)",
    ],
    "Valve": [
        "Q  [m³/s]",
        "V  [m/s]",
        "ΔHv  [m]",
        "y(t)  [-]",
    ],
    "PRV": [
        "Q  [m³/s]",
        "H  [m]",
        "Kv [-]",
        "p [bar]",
    ],
    "SurgeTank": [
        "H  [m]",
        "Z  [m]",
        "Qp  [m³/s]",
    ],
    "AirTank": [
        "H  [m]",
        "Z  [m]",
        "Qp  [m³/s]",
        "p [bar]",
        "V [m³]",
    ],
    "CheckValve": [
        "Q  [m³/s]",
        "V  [m/s]",
        "ΔH  [m]",
        "state & clip  [-]",   # due tracce ortogonali: state (1/0) + clipped (1/0)
    ],
}
 
 
# ── Helpers UI ─────────────────────────────────────────────────────────────────
 
def _section_label(text: str) -> QLabel:
    """Etichetta di sezione con font bold e separatore visivo."""
    lbl = QLabel(text)
    lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
    lbl.setStyleSheet(theme.section_label_qss())
    return lbl
 
 
def _separator() -> QFrame:
    """Linea orizzontale sottile come separatore."""
    line = QFrame()
    line.setFrameShape(QFrame.HLine)
    line.setFrameShadow(QFrame.Sunken)
    line.setStyleSheet(f"color: {P['line']};")
    return line
 
 
# ══════════════════════════════════════════════════════════════════════════════
class ResultsWindow(QDialog):
    """
    Finestra di visualizzazione risultati post-simulazione.
 
    Riceve:
        scene       — HydraulicScene con pipes e nodes già popolati di history
        last_params — SimulationParams dell'ultima simulazione eseguita
        parent      — MainWindow (opzionale)
 
    Layout:
        ┌─────────────┬────────────────────────────────────────┐
        │ PIPES       │  [Quantity ▼]          [Export XLSX]   │
        │  P_1: A→B   │ ────────────────────────────────────── │
        │  P_2: B→C   │                                        │
        │             │         pg.PlotWidget                  │
        │ NODES       │                                        │
        │  N_1: Pump  │                                        │
        │  N_2: Valve │  t = —   val = —                       │
        └─────────────┴────────────────────────────────────────┘
    """
 
    def __init__(self, scene, last_params, parent=None):
        super().__init__(parent)
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        self.scene       = scene
        self.last_params = last_params
 
        # Stato interno: quale elemento è selezionato
        self._selected_pipe     = None   # PipeItem | None
        self._selected_node     = None   # NodeItem | None
        # Dati dell'ultimo plot — usati da Export XLSX
        self._current_plot_data = None
        # Riferimento alla legenda (gestita manualmente per evitare duplicati)
        self._legend            = None
        # Items extra (InfiniteLine, ecc.) da rimuovere al prossimo clear
        self._extra_items: list = []
 
        self.setWindowTitle("Simulation Results")
        self.resize(int(self.sf*1600), int(self.sf*950))
        #self.setMinimumSize(800, 500)
        # Non modale: l'utente può continuare a usare MainWindow
        self.setWindowFlags(self.windowFlags() | Qt.Window)
 
        self._build_ui()
        self._populate_lists()
        self._connect_signals()
        # Larghezza iniziale della colonna sinistra calcolata sul testo
        # reale (dopo aver popolato le liste), non su self.sf
        self._fit_left_panel_width()
 
    # ── Costruzione UI ─────────────────────────────────────────────────────────
 
    def _build_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(int(self.sf*8), int(self.sf*8), int(self.sf*8), int(self.sf*8))
        main_layout.setSpacing(int(self.sf*8))
 
        # Splitter orizzontale: l'utente può allargare la colonna sinistra
        # se qualche etichetta non ci sta (prima era a larghezza fissa).
        splitter = theme.hover_splitter(Qt.Horizontal)
        self._splitter = splitter
        self._left_panel = self._build_left_panel()
        splitter.addWidget(self._left_panel)
        splitter.addWidget(self._build_right_panel())
        splitter.setStretchFactor(0, 0)   # colonna sinistra: non si allarga da sola
        splitter.setStretchFactor(1, 1)   # plot: assorbe lo spazio extra al resize
        # Nessun pannello può essere schiacciato sotto il suo minimo
        splitter.setChildrenCollapsible(False)
        # Maniglia abbastanza larga da essere afferrata comodamente
        splitter.setHandleWidth(max(6, int(self.sf * 10)))
        # Valori provvisori: quelli definitivi li imposta
        # _fit_left_panel_width() a liste popolate.
        splitter.setSizes([int(self.sf * 360), int(self.sf * 1240)])
        main_layout.addWidget(splitter)

    def _fit_left_panel_width(self):
        """
        Dimensiona la colonna sinistra in base al testo che deve
        contenere (etichette di pipe e nodi, titoli di sezione), misurato
        con le QFontMetrics reali.

        Il dimensionamento via self.sf scala i pixel con la risoluzione
        dello schermo, ma i font NON scalano allo stesso modo (dipendono
        da DPI e scaling di sistema): su schermi piccoli la colonna
        risultava troppo stretta e le parole tagliate.
        """
        fm = self.list_pipes.fontMetrics()
        texts = []
        for lst in (self.list_pipes, self.list_nodes):
            texts += [lst.item(i).text() for i in range(lst.count())]
        w_text = max((fm.horizontalAdvance(t) for t in texts), default=0)

        # titoli di sezione (Segoe UI 8pt bold, vedi _section_label)
        fm_t = QFontMetrics(QFont("Segoe UI", 8, QFont.Bold))
        w_title = max(fm_t.horizontalAdvance("PIPES"),
                      fm_t.horizontalAdvance("NODES"))

        # margini: card + cornice lista + scrollbar verticale + respiro
        scrollbar_w = self.list_pipes.verticalScrollBar().sizeHint().width()
        extra = scrollbar_w + fm.horizontalAdvance("M") * 5
        w_needed = max(w_text, w_title) + extra

        # minimo "duro": almeno i titoli e un pezzo leggibile di etichetta
        w_min = max(self._left_panel.minimumSizeHint().width(),
                    w_title + extra,
                    fm.horizontalAdvance("P_000:  XXXXXXXX") + extra)
        self._left_panel.setMinimumWidth(w_min)

        # larghezza iniziale: quanto serve, ma mai oltre il 40% della
        # finestra (nomi lunghissimi → scrollbar orizzontale nella lista,
        # non grafico schiacciato)
        total = max(self.width(), w_needed + 400)
        w_left = max(w_min, min(w_needed, int(total * 0.40)))
        self._splitter.setSizes([w_left, total - w_left])
 
    # ── Pannello sinistro ──────────────────────────────────────────────────────
 
    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        # niente larghezza fissa: dentro lo splitter deve poter essere
        # ridimensionata dall'utente. Il minimo definitivo, calcolato sul
        # testo reale, lo imposta _fit_left_panel_width().
        panel.setMinimumWidth(int(self.sf*260))
        # card bianca arrotondata (River Slate)
        panel.setObjectName("resultsPanel")
        panel.setAttribute(Qt.WA_StyledBackground, True)
        panel.setStyleSheet(theme.card_panel_qss("resultsPanel"))
 
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(int(self.sf*6), int(self.sf*6), 
                                  int(self.sf*6), int(self.sf*6))
        layout.setSpacing(int(self.sf*4))
 
        # ── sezione Pipes ──────────────────────────────────
        layout.addWidget(_section_label("PIPES"))
        layout.addWidget(_separator())
 
        self.list_pipes = QListWidget()
        self.list_pipes.setAlternatingRowColors(True)
        self.list_pipes.setStyleSheet(theme.flat_list_qss())
        layout.addWidget(self.list_pipes, stretch=1)
 
        layout.addSpacing(int(self.sf*8))
 
        # ── sezione Nodes ──────────────────────────────────
        layout.addWidget(_section_label("NODES"))
        layout.addWidget(_separator())
 
        self.list_nodes = QListWidget()
        self.list_nodes.setAlternatingRowColors(True)
        self.list_nodes.setStyleSheet(theme.flat_list_qss())
        layout.addWidget(self.list_nodes, stretch=1)
 
        return panel
 
    # ── Pannello destro ────────────────────────────────────────────────────────
 
    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(int(self.sf*6))
 
        layout.addWidget(self._build_toolbar())
        layout.addWidget(_separator())
        layout.addWidget(self._build_plot_widget(), stretch=1)
        layout.addWidget(self._build_cursor_bar())
 
        return panel
 
    def _build_toolbar(self) -> QWidget:
        toolbar = QWidget()
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(0, int(self.sf*2), 0, int(self.sf*2))
        layout.setSpacing(int(self.sf*8))
 
        lbl = QLabel("Quantity:")
        lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
 
        self.combo_qty = QComboBox()
        self.combo_qty.setMinimumWidth(int(self.sf*300))
        self.combo_qty.setEnabled(False)   # abilitato solo dopo selezione
        self.combo_qty.setPlaceholderText("— select pipe or node —")
 
        self.btn_export = QPushButton(_svg_icon(_ICON_EXPORT),  "Export .xlsx")
        self.btn_export.setEnabled(False)  # abilitato solo dopo plot
        # Larghezza calcolata sul testo reale (bold) + icona + padding,
        # non su self.sf: stesso motivo della colonna sinistra (i font non
        # scalano con la risoluzione). Mai più stretta del vecchio valore.
        _bf = QFont(self.btn_export.font())
        _bf.setBold(True)
        _w_txt  = QFontMetrics(_bf).horizontalAdvance(self.btn_export.text())
        _w_icon = self.btn_export.iconSize().width()
        btn_w = max(int(self.sf*230), _w_txt + _w_icon + 2 * 10 + 16)
        self.btn_export.setFixedWidth(btn_w)
        # larghezza ribadita nel QSS (vedi nota su min-width in theme.py)
        self.btn_export.setStyleSheet(theme.button_qss("4px 10px", kind="highlight", bold=True, radius=4)
                                      + theme.fixed_width_qss(btn_w, 10))
 
        layout.addWidget(lbl)
        layout.addWidget(self.combo_qty)
        layout.addStretch()
        layout.addWidget(self.btn_export)
 
        return toolbar
 
    def _build_plot_widget(self) -> pg.PlotWidget:
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("w")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.2)
        theme.style_plot(self.plot_widget)   # assi e testo River Slate
        self.plot_widget.getAxis("left").enableAutoSIPrefix(False)
        self.plot_widget.getAxis("bottom").enableAutoSIPrefix(False)
        self.plot_widget.setLabel("bottom", "Time", units="s")
        self.plot_widget.setLabel("left", "—")
        # Legenda: NON aggiunta qui — viene creata/pulita in _clear_plot()
        # per evitare duplicati ad ogni cambio di grandezza.
 
        # Crosshair (linee invisibili per ora, attivate dal mouse dopo il plot)
        self._vline = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen("#888888", width=1,
                                                   style=Qt.DashLine))
        self._hline = pg.InfiniteLine(angle=0,  movable=False,
                                      pen=pg.mkPen("#888888", width=1,
                                                   style=Qt.DashLine))
        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self.plot_widget.addItem(self._vline, ignoreBounds=True)
        self.plot_widget.addItem(self._hline, ignoreBounds=True)
 
        # Proxy per il mouse move (sarà collegato dopo il primo plot)
        self._mouse_proxy = None
 
        return self.plot_widget
 
    def _build_cursor_bar(self) -> QWidget:
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(int(self.sf*4), 0, int(self.sf*4), 0)
 
        self.lbl_cursor = QLabel("t = —     val = —")
        self.lbl_cursor.setStyleSheet(
            f"color: {P['muted']}; font-size: 8pt; font-family: Consolas, monospace;"
        )
        self.lbl_cursor.setAlignment(Qt.AlignRight)
        layout.addStretch()
        layout.addWidget(self.lbl_cursor)
 
        return bar
 
    # ── Popolazione liste ──────────────────────────────────────────────────────
 
    def _populate_lists(self):
        """Riempie le liste con i dati disponibili nella scene."""
        # Pipes
        for pipe in self.scene.pipes:
            has_data = pipe.H_history is not None
            label = f"P_{pipe.pipe_id}:  {pipe.node_out.name} → {pipe.node_in.name}"
            if not has_data:
                label += "  ⚠"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, pipe.pipe_id)
            if not has_data:
                item.setForeground(Qt.gray)
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            self.list_pipes.addItem(item)
 
        # Nodes (solo tipi plottabili con state disponibile)
        for node_id, node in self.scene.nodes.items():
            if node.node_type not in _PLOTTABLE_TYPES:
                continue
            state = getattr(node, "state", None)
            has_data = state is not None
            label = f"N_{node_id}:  {node.name}  [{node.node_type}]"
            if not has_data:
                label += "  ⚠"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, node_id)
            if not has_data:
                item.setForeground(Qt.gray)
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            self.list_nodes.addItem(item)
 
    # ── Segnali ────────────────────────────────────────────────────────────────
 
    def _connect_signals(self):
        self.list_pipes.currentItemChanged.connect(self._on_pipe_selected)
        self.list_nodes.currentItemChanged.connect(self._on_node_selected)
        self.combo_qty.currentIndexChanged.connect(self._on_qty_changed)
        self.btn_export.clicked.connect(self._export_xlsx)
 
    # ── Slot selezione ─────────────────────────────────────────────────────────
 
    def _on_pipe_selected(self, current, previous):
        if current is None:
            return
        # Deselezione mutua
        self.list_nodes.blockSignals(True)
        self.list_nodes.clearSelection()
        self.list_nodes.setCurrentItem(None)
        self.list_nodes.blockSignals(False)
 
        pipe_id = current.data(Qt.UserRole)
        self._selected_pipe = next(
            (p for p in self.scene.pipes if p.pipe_id == pipe_id), None
        )
        self._selected_node = None
 
        self._refresh_qty_combo()
 
    def _on_node_selected(self, current, previous):
        if current is None:
            return
        # Deselezione mutua
        self.list_pipes.blockSignals(True)
        self.list_pipes.clearSelection()
        self.list_pipes.setCurrentItem(None)
        self.list_pipes.blockSignals(False)
 
        node_id = current.data(Qt.UserRole)
        self._selected_node = self.scene.nodes.get(node_id)
        self._selected_pipe = None
 
        self._refresh_qty_combo()
 
    # ── Aggiornamento ComboBox ─────────────────────────────────────────────────
 
    def _refresh_qty_combo(self):
        """Ricarica la combobox in base all'elemento selezionato."""
        self.combo_qty.blockSignals(True)
        self.combo_qty.clear()
 
        if self._selected_pipe is not None:
            self.combo_qty.addItems(_PIPE_QUANTITIES)
            self.combo_qty.setEnabled(True)
 
        elif self._selected_node is not None:
            quantities = _NODE_QUANTITIES.get(self._selected_node.node_type, [])
            self.combo_qty.addItems(quantities)
            self.combo_qty.setEnabled(True)
 
        else:
            self.combo_qty.setEnabled(False)
 
        self.combo_qty.blockSignals(False)
        # Trigger manuale per plottare subito la prima voce
        self._on_qty_changed(0)
 
    # ── Slot quantità ──────────────────────────────────────────────────────────
 
    def _on_qty_changed(self, index):
        if index < 0:
            return
        self._do_plot()
 
    # ── Plot dispatcher ────────────────────────────────────────────────────────
 
    def _do_plot(self):
        """Entry point comune: pulisce e ridisegna in base alla selezione corrente."""
        self._clear_plot()
        self._current_plot_data = None
        self.btn_export.setEnabled(False)
 
        if self._selected_pipe is not None:
            self._plot_pipe()
        elif self._selected_node is not None:
            self._plot_node()
 
    # ── Plot node dispatcher ───────────────────────────────────────────────────
 
    def _plot_node(self):
        node = self._selected_node
        if node.node_type == "Pump":
            self._plot_pump_node()
        elif node.node_type == "PumpSimp":
            self._plot_pumpsimp_node()
        elif node.node_type == "Turbine":
            self._plot_turbine_node()
        elif node.node_type == "SurgeTank":
            self._plot_surgetank_node()
        elif node.node_type == "Valve":
            self._plot_valve_node()
        elif node.node_type == "PRV":
            self._plot_prv_node()
        elif node.node_type == "AirTank":
            self._plot_airtank_node()
        elif node.node_type == "CheckValve":
            self._plot_checkvalve_node()

    # ── Plot air tank ──────────────────────────────────────────────────────────
    
    def _plot_airtank_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
    
        n_saved = len(state["H"])
        t       = self._t_array(n_saved)
    
        if qty.startswith("H"):
            y, ylabel, label = state["H"],  "H  [m]",     f"H  ({node.name})"
        elif qty.startswith("Z"):
            y, ylabel, label = state["Z"],  "Z  [m]",     f"Z  ({node.name})"
        elif qty.startswith("Qp"):
            y, ylabel, label = state["Qp"], "Qp  [m³/s]", f"Qp  ({node.name})"
        elif qty.startswith("p"):
            y, ylabel, label = state["p"],  "p  [bar]",   f"p  ({node.name})"
        elif qty.startswith("V"):
            y, ylabel, label = state["V"],  "V  [m³]",    f"V  ({node.name})"
        else:
            return
    
        title = f"Air Tank  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
        self.plot_widget.plot(t, y, pen=pg.mkPen("#E67E22", width=2.2), name=label)
    
        self._current_plot_data = {
            "title": title, "ylabel": ylabel, "t": t, "curves": [(label, y)],
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)

   # ── Plot PRV ───────────────────────────────────────────────────────────────
 
    def _plot_prv_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
 
        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)
 
        if qty.startswith("Q"):
            y, ylabel, label = state["Q"],   "Q  [m³/s]", f"Q  ({node.name})"
        elif qty.startswith("H"):
            y, ylabel, label = state["H"],   "H  [m]",    f"H  ({node.name})"
        elif qty.startswith("Kv"):
            y, ylabel, label = state["Kv"],  "Kv  [-]",   f"Kv  ({node.name})"
        elif qty.startswith("p"):
            y, ylabel, label = state["p"],   "p  [bar]",  f"p  ({node.name})"
        else:
            return
 
        title = f"PRV  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
        self.plot_widget.plot(t, y, pen=pg.mkPen("#2980B9", width=2.2), name=label)
 
        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": [(label, y)],
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
  

    # ── Plot pump ──────────────────────────────────────────────────────────────
 
    def _plot_pump_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
 
        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)
 
        if qty.startswith("Adimensional"):
            self._plot_pump_adimensional(node, state, t)
            return
 
        # ── grandezze scalari ──────────────────────────────────
        if qty.startswith("Q"):
            y      = state["Q"]
            ylabel = "Q  [m³/s]"
            label  = f"Q  ({node.name})"
 
        elif qty.startswith("H"):
            y      = state["H"]
            ylabel = "H  [m]"
            label  = f"H  ({node.name})"
 
        elif qty.startswith("N_rpm"):
            y      = state["N_rpm"]
            ylabel = "N  [rpm]"
            label  = f"N  ({node.name})"
 
        elif qty.startswith("Torque"):
            y      = state["Torque"]
            ylabel = "Torque  [N·m]"
            label  = f"Torque  ({node.name})"
 
        else:
            return
 
        title = f"Pump  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
 
        self.plot_widget.plot(
            t, y,
            pen=pg.mkPen("#2980B9", width=1.8),
            name=label,
        )
 
        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": [(label, y)],
        }
 
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    def _plot_pump_adimensional(self, node, state, t):
        """
        Multi-curva adimensionale per pompa:
          v = Q/Qn,  h = H/Hn,  α = N/Nn,  β = T/Tn (se Tn disponibile)
        """
        try:
            Qn = float(node.properties["Rated Flow (m³/s)"])
            Hn = float(node.properties["Rated Head (m)"])
            nn = float(node.properties["Rated Speed (rpm)"])
        except (KeyError, ValueError):
            return
 
        Tn = getattr(node, "Tn", None)
 
        v     = state["Q"]     / Qn if Qn > 0 else state["Q"].copy()
        h     = state["H"]     / Hn if Hn > 0 else state["H"].copy()
        alpha = state["N_rpm"] / nn if nn > 0 else state["N_rpm"].copy()
 
        title  = f"Pump  ·  {node.name}  —  Adimensional"
        ylabel = "[-]"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
 
        curves = []
 
        self.plot_widget.plot(t, v,
            pen=pg.mkPen("#2980B9", width=2.2),
            name="v = Q/Qₙ")
        curves.append(("v = Q/Qn", v))
 
        self.plot_widget.plot(t, h,
            pen=pg.mkPen("#E74C3C", width=2.2), #, style=Qt.DashLine),
            name="h = H/Hₙ")
        curves.append(("h = H/Hn", h))
 
        self.plot_widget.plot(t, alpha,
            pen=pg.mkPen("#27AE60", width=2.2), #, style=Qt.DotLine),
            name="α = N/Nₙ")
        curves.append(("α = N/Nn", alpha))
 
        if Tn is not None and Tn > 0:
            beta = state["Torque"] / Tn
            self.plot_widget.plot(t, beta,
                pen=pg.mkPen("#8E44AD", width=2.2), #, style=Qt.DashDotLine),
                name="β = T/Tₙ")
            curves.append(("β = T/Tn", beta))
 
        # Linea di riferimento a y = 0
        zero = pg.InfiniteLine(
            angle=0, pos=0, movable=False,
            pen=pg.mkPen("#BBBBBB", width=0.8, style=Qt.DashLine),
        )
        self.plot_widget.addItem(zero)
        self._extra_items.append(zero)
 
        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": curves,
        }
 
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    # ── Plot PumpSimp ──────────────────────────────────────────────────────────

    def _plot_pumpsimp_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()

        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)

        if qty.startswith("Adimensional"):
            self._plot_pumpsimp_adimensional(node, state, t)
            return

        # ── grandezze scalari ──────────────────────────────────
        if qty.startswith("Q"):
            y      = state["Q"]
            ylabel = "Q  [m³/s]"
            label  = f"Q  ({node.name})"

        elif qty.startswith("H"):
            y      = state["H"]
            ylabel = "H  [m]"
            label  = f"H  ({node.name})"

        elif qty.startswith("N_rpm"):
            y      = state["N_rpm"]
            ylabel = "N  [rpm]"
            label  = f"N  ({node.name})"

        elif qty.startswith("Torque"):
            y      = state["Torque"]
            ylabel = "Torque  [N·m]"
            label  = f"Torque  ({node.name})"

        else:
            return

        title = f"PumpSimp  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)

        self.plot_widget.plot(
            t, y,
            pen=pg.mkPen("#2980B9", width=1.8),
            name=label,
        )

        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": [(label, y)],
        }

        self._activate_crosshair()
        self.btn_export.setEnabled(True)

    def _plot_pumpsimp_adimensional(self, node, state, t):
        """
        Multi-curva adimensionale per PumpSimp:
          v = Q/Qn,  h = H/Hn,  alpha = N/Nn,  beta = T/Tn (se Tn disponibile)
        Torque e' diagnostico (parabola eff(Q,alpha) inventata, solo BEP
        noto), non un dato di macchina reale.
        """
        try:
            Qn = float(node.properties["Rated Flow (m³/s)"])
            Hn = float(node.properties["Rated Head (m)"])
            nn = float(node.properties["Rated Speed (rpm)"])
        except (KeyError, ValueError):
            return

        Tn = getattr(node, "Tn", None)

        v     = state["Q"]     / Qn if Qn > 0 else state["Q"].copy()
        h     = state["H"]     / Hn if Hn > 0 else state["H"].copy()
        alpha = state["N_rpm"] / nn if nn > 0 else state["N_rpm"].copy()

        title  = f"PumpSimp  ·  {node.name}  —  Adimensional"
        ylabel = "[-]"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)

        curves = []

        self.plot_widget.plot(t, v,
            pen=pg.mkPen("#2980B9", width=2.2),
            name="v = Q/Qn")
        curves.append(("v = Q/Qn", v))

        self.plot_widget.plot(t, h,
            pen=pg.mkPen("#E74C3C", width=2.2),
            name="h = H/Hn")
        curves.append(("h = H/Hn", h))

        self.plot_widget.plot(t, alpha,
            pen=pg.mkPen("#27AE60", width=2.2),
            name="alpha = N/Nn")
        curves.append(("alpha = N/Nn", alpha))

        if Tn is not None and Tn > 0:
            beta = state["Torque"] / Tn
            self.plot_widget.plot(t, beta,
                pen=pg.mkPen("#8E44AD", width=2.2),
                name="beta = T/Tn")
            curves.append(("beta = T/Tn", beta))

        zero = pg.InfiniteLine(
            angle=0, pos=0, movable=False,
            pen=pg.mkPen("#BBBBBB", width=0.8, style=Qt.DashLine),
        )
        self.plot_widget.addItem(zero)
        self._extra_items.append(zero)

        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": curves,
        }

        self._activate_crosshair()
        self.btn_export.setEnabled(True)

    # ── Plot turbine ───────────────────────────────────────────────────────────
 
    def _plot_turbine_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
 
        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)
 
        if qty.startswith("Adimensional"):
            self._plot_turbine_adimensional(node, state, t)
            return
 
        if qty.startswith("Q"):
            y, ylabel, label = state["Q"],      "Q  [m³/s]",     f"Q  ({node.name})"
        elif qty.startswith("H"):
            y, ylabel, label = state["H"],      "H  [m]",        f"H  ({node.name})"
        elif qty.startswith("N_rpm"):
            y, ylabel, label = state["N_rpm"],  "N  [rpm]",      f"N  ({node.name})"
        elif qty.startswith("Torque"):
            y, ylabel, label = state["Torque"], "Torque  [N·m]", f"Torque  ({node.name})"
        elif qty.startswith("y(t)"):
            y, ylabel, label = state["y(t)"],   "y(t)  [-]",     f"y(t)  ({node.name})"
        else:
            return
 
        title = f"Turbine  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
        self.plot_widget.plot(t, y, pen=pg.mkPen("#2980B9", width=2.2), name=label)
 
        self._current_plot_data = {
            "title": title, "ylabel": ylabel, "t": t, "curves": [(label, y)],
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    def _plot_turbine_adimensional(self, node, state, t):
        """
        Multi-curva adimensionale per turbina:
          v = Q/Qn,  h = H/Hn,  α = N/Nn,  y(t) (già 0-1)
        """
        try:
            Qn = float(node.properties["Rated Flow (m³/s)"])
            Hn = float(node.properties["Rated Head (m)"])
            nn = float(node.properties["Rated Speed (rpm)"])
        except (KeyError, ValueError):
            return
 
        v     = state["Q"]     / Qn if Qn > 0 else state["Q"].copy()
        h     = state["H"]     / Hn if Hn > 0 else state["H"].copy()
        alpha = state["N_rpm"] / nn if nn > 0 else state["N_rpm"].copy()
        y_t   = state["y(t)"]
 
        title  = f"Turbine  ·  {node.name}  —  Adimensional"
        ylabel = "[-]"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
 
        curves = []
        self.plot_widget.plot(t, v,     pen=pg.mkPen("#2980B9", width=2.2), name="v = Q/Qₙ")
        curves.append(("v = Q/Qn", v))
        self.plot_widget.plot(t, h,     pen=pg.mkPen("#E74C3C", width=2.2), name="h = H/Hₙ")
        curves.append(("h = H/Hn", h))
        self.plot_widget.plot(t, alpha, pen=pg.mkPen("#27AE60", width=2.2), name="α = N/Nₙ")
        curves.append(("α = N/Nn", alpha))
        self.plot_widget.plot(t, y_t,   pen=pg.mkPen("#8E44AD", width=2.2), name="y(t)")
        curves.append(("y(t)", y_t))
 
        zero = pg.InfiniteLine(
            angle=0, pos=0, movable=False,
            pen=pg.mkPen("#BBBBBB", width=0.8, style=Qt.DashLine),
        )
        self.plot_widget.addItem(zero)
        self._extra_items.append(zero)
 
        self._current_plot_data = {
            "title": title, "ylabel": ylabel, "t": t, "curves": curves,
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    # ── Plot surge tank ────────────────────────────────────────────────────────
 
    def _plot_surgetank_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
 
        n_saved = len(state["H"])
        t       = self._t_array(n_saved)
 
        if qty.startswith("H"):
            y, ylabel, label = state["H"],  "H  [m]",     f"H  ({node.name})"
        elif qty.startswith("Z"):
            y, ylabel, label = state["Z"],  "Z  [m]",     f"Z  ({node.name})"
        elif qty.startswith("Qp"):
            y, ylabel, label = state["Qp"], "Qp  [m³/s]", f"Qp  ({node.name})"
        else:
            return
 
        title = f"Surge Tank  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
        self.plot_widget.plot(t, y, pen=pg.mkPen("#2980B9", width=2.2), name=label)
 
        self._current_plot_data = {
            "title": title, "ylabel": ylabel, "t": t, "curves": [(label, y)],
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    # ── Plot valve ─────────────────────────────────────────────────────────────
 
    def _plot_valve_node(self):
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()
 
        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)
 
        if qty.startswith("Q"):
            y, ylabel, label = state["Q"],    "Q  [m³/s]", f"Q  ({node.name})"
        elif qty.startswith("V"):
            try:
                D    = float(node.properties["D [m]"])
                area = math.pi * D**2 / 4
            except (KeyError, ValueError):
                return
            y      = state["Q"] / area
            ylabel = "V  [m/s]"
            label  = f"V  ({node.name})"
        elif qty.startswith("ΔHv"):
            y, ylabel, label = state["ΔHv"],  "ΔHv  [m]",  f"ΔHv  ({node.name})"
        elif qty.startswith("y(t)"):
            y, ylabel, label = state["y(t)"], "y(t)  [-]", f"y(t)  ({node.name})"
        else:
            return
 
        title = f"Valve  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
        self.plot_widget.plot(t, y, pen=pg.mkPen("#2980B9", width=2.2), name=label)
 
        self._current_plot_data = {
            "title": title, "ylabel": ylabel, "t": t, "curves": [(label, y)],
        }
        self._activate_crosshair()
        self.btn_export.setEnabled(True)

    # ── Plot CheckValve (standalone) ────────────────────────────────────────────

    def _plot_checkvalve_node(self):
        """
        CheckValve standalone. Grandezze:
          Q, V=Q/A_cv, ΔH  → traccia singola;
          "state & clip"   → due tracce ORTOGONALI (handoff §2.8):
                             state (1=open / 0=closed) e clipped (1=oltre il
                             clip su X / 0=in range), tenute separate invece di
                             collassarle in un unico 1/0/−1 (che perderebbe
                             l'informazione open/closed quando clipped=1).
        Su ogni grandezza si sovrappone un marker verticale all'istante di
        chiusura, letto da node._checkvalve_events (di norma uno solo: automa
        monotono, no reopen).
        """
        node  = self._selected_node
        state = node.state
        qty   = self.combo_qty.currentText()

        n_saved = len(state["Q"])
        t       = self._t_array(n_saved)

        title = f"CheckValve  ·  {node.name}"
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])

        if qty.startswith("state"):
            # ── multi-curva: state + clipped, stessa scala [-] ──
            ylabel = "[-]"
            self.plot_widget.setLabel("left", ylabel)
            curves = []

            y_state = state["state"]
            self.plot_widget.plot(
                t, y_state,
                pen=pg.mkPen("#2980B9", width=2.2),
                name="state  (1=open, 0=closed)")
            curves.append(("state (1=open,0=closed)", y_state))

            y_clip = state.get("clipped", None)
            if y_clip is not None:
                self.plot_widget.plot(
                    t, y_clip,
                    pen=pg.mkPen("#E67E22", width=1.6, style=Qt.DashLine),
                    name="clipped  (1=beyond X-clip)")
                curves.append(("clipped (1=beyond X-clip)", y_clip))

            self._current_plot_data = {
                "title": title, "ylabel": ylabel, "t": t, "curves": curves,
            }

        else:
            # ── grandezze scalari singole ──
            if qty.startswith("Q"):
                y, ylabel, label = state["Q"], "Q  [m³/s]", f"Q  ({node.name})"
            elif qty.startswith("V"):
                try:
                    D    = float(node.properties["D [m]"])
                    area = math.pi * D**2 / 4
                except (KeyError, ValueError):
                    return
                if area <= 0:
                    return
                y      = state["Q"] / area
                ylabel = "V  [m/s]"
                label  = f"V  ({node.name})"
            elif qty.startswith("ΔH"):
                y, ylabel, label = state["ΔH"], "ΔH  [m]", f"ΔH  ({node.name})"
            else:
                return

            self.plot_widget.setLabel("left", ylabel)
            self.plot_widget.plot(t, y, pen=pg.mkPen("#2980B9", width=2.2), name=label)
            self._current_plot_data = {
                "title": title, "ylabel": ylabel, "t": t, "curves": [(label, y)],
            }

        # ── marker verticale all'istante di chiusura (se avvenuta) ──
        events = getattr(node, "_checkvalve_events", None) or []
        for ev in events:
            t_ev = ev.get("t", None)
            if t_ev is None:
                continue
            vline = pg.InfiniteLine(
                angle=90, pos=float(t_ev), movable=False,
                pen=pg.mkPen("#C0392B", width=1.4, style=Qt.DashLine),
                label=f"close  Ur={ev.get('Ur', 0.0):.2f}",
                labelOpts={"position": 0.92, "color": "#C0392B",
                           "fill": (255, 255, 255, 180)})
            self.plot_widget.addItem(vline)
            self._extra_items.append(vline)

        self._activate_crosshair()
        self.btn_export.setEnabled(True)


    def _clear_plot(self):
        """
        Rimuove le curve dati mantenendo crosshair e legenda nell'albero della scene.
        Usa listDataItems() invece di clear() per non perdere vline/hline.
        """
        for item in list(self.plot_widget.listDataItems()):
            self.plot_widget.removeItem(item)
 
        # Rimuovi items extra (es. InfiniteLine di riferimento a y=0)
        for item in self._extra_items:
            self.plot_widget.removeItem(item)
        self._extra_items.clear()
 
        # Legenda: la prima volta la crea, le volte successive la svuota
        if self._legend is None:
            self._legend = self.plot_widget.addLegend(offset=(int(self.sf*10), int(self.sf*10)))
            self._legend.setLabelTextColor(P["ink"])   # leggibile su bianco
        else:
            self._legend.clear()
 
        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self.lbl_cursor.setText("t = —     val = —")
 
    # ── Plot pipe ──────────────────────────────────────────────────────────────
 
    def _plot_pipe(self):
        pipe = self._selected_pipe
        qty  = self.combo_qty.currentText()
        g    = self.last_params.gravity
 
        if pipe.H_history is None:
            return
 
        n_saved = pipe.H_history.shape[0]
        t       = self._t_array(n_saved)
 
        # ── calcola y_up / y_dn e metadati ────────────────────
        if qty.startswith("H"):
            y_up   = pipe.H_history[:, 0]
            y_dn   = pipe.H_history[:, 1]
            ylabel = "H  [m]"
            lu     = f"H up  ({pipe.node_out.name})"
            ld     = f"H dn  ({pipe.node_in.name})"
 
        elif qty.startswith("Q"):
            y_up   = pipe.Q_history[:, 0]
            y_dn   = pipe.Q_history[:, 1]
            ylabel = "Q  [m³/s]"
            lu     = f"Q up  ({pipe.node_out.name})"
            ld     = f"Q dn  ({pipe.node_in.name})"
 
        elif qty.startswith("V"):
            y_up   = pipe.Q_history[:, 0] / pipe.area
            y_dn   = pipe.Q_history[:, 1] / pipe.area
            ylabel = "V  [m/s]"
            lu     = f"V up  ({pipe.node_out.name})"
            ld     = f"V dn  ({pipe.node_in.name})"
 
        elif qty.startswith("p_rel"):
            V_up   = pipe.Q_history[:, 0] / pipe.area
            V_dn   = pipe.Q_history[:, 1] / pipe.area
            y_up   = pipe.H_history[:, 0] - pipe.z_upstream   - V_up**2 / (2 * g)
            y_dn   = pipe.H_history[:, 1] - pipe.z_downstream - V_dn**2 / (2 * g)
            ylabel = "p_rel  [m]"
            lu     = f"p_rel up  ({pipe.node_out.name})"
            ld     = f"p_rel dn  ({pipe.node_in.name})"
 
        else:
            return
 
        # ── titolo e asse Y ────────────────────────────────────
        title = (f"Pipe #{pipe.pipe_id}  ·  "
                 f"{pipe.node_out.name} → {pipe.node_in.name}")
        self.plot_widget.setTitle(title, size="9pt", color=P["ink"])
        self.plot_widget.setLabel("left", ylabel)
 
        # ── curve ─────────────────────────────────────────────
        self.plot_widget.plot(
            t, y_up,
            pen=pg.mkPen("#2980B9", width=2.2),
            name=lu,
        )
        self.plot_widget.plot(
            t, y_dn,
            pen=pg.mkPen("#E74C3C", width=2.2), #, style=Qt.DashLine),
            name=ld,
        )
 
        # ── salva dati per export ──────────────────────────────
        self._current_plot_data = {
            "title":  title,
            "ylabel": ylabel,
            "t":      t,
            "curves": [(lu, y_up), (ld, y_dn)],
        }
 
        self._activate_crosshair()
        self.btn_export.setEnabled(True)
 
    # ── Crosshair ──────────────────────────────────────────────────────────────
 
    def _activate_crosshair(self):
        """Rende visibile il crosshair e (ri)collega il proxy mouse."""
        self._vline.setVisible(True)
        self._hline.setVisible(True)
 
        if self._mouse_proxy is not None:
            self._mouse_proxy.disconnect()
 
        self._mouse_proxy = pg.SignalProxy(
            self.plot_widget.scene().sigMouseMoved,
            rateLimit=60,
            slot=self._on_mouse_moved,
        )
 
    def _on_mouse_moved(self, evt):
        pos = evt[0]
        if self.plot_widget.sceneBoundingRect().contains(pos):
            mp = self.plot_widget.getPlotItem().vb.mapSceneToView(pos)
            self._vline.setPos(mp.x())
            self._hline.setPos(mp.y())
            self.lbl_cursor.setText(
                f"t = {mp.x():.3f} s     val = {mp.y():.4f}"
            )
 
    # ── Export XLSX ────────────────────────────────────────────────────────────
 
    def _export_xlsx(self):
        if self._current_plot_data is None:
            return
        data = self._current_plot_data
    
        # cartella default = cartella progetto, altrimenti home
        project_path = getattr(self.scene, "project_path", None)
        print(project_path)
        default_dir  = (os.path.dirname(os.path.abspath(project_path))
                        if project_path else os.path.expanduser("~"))
        suggested = os.path.join(default_dir, self._build_export_filename())
    
        path, _ = QFileDialog.getSaveFileName(
            self, "Export XLSX", suggested, "Excel Files (*.xlsx)"
        )
        if not path:
            return
    
        # DataFrame: colonna t + una colonna per ogni curva
        df_data = {"t [s]": data["t"]}
        for label, y in data["curves"]:
            df_data[label] = y
        df = pd.DataFrame(df_data)
    
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Results")
            ws = writer.sheets["Results"]
    
            # header in grassetto
            for cell in ws[1]:
                cell.font = Font(bold=True)
    
            # larghezza colonne automatica
            for col in ws.columns:
                max_len = max(len(str(cell.value or "")) for cell in col)
                ws.column_dimensions[col[0].column_letter].width = max_len + 4
    
        self.lbl_cursor.setText(f"✓  Saved: {os.path.basename(path)}")        

    def _build_export_filename(self) -> str:
        # nome progetto
        project_path = getattr(self.scene, "project_path", None)
        proj = Path(project_path).stem if project_path else "untitled"
    
        # nome elemento
        if self._selected_pipe is not None:
            elem = f"pipe_{self._selected_pipe.pipe_id}"
        elif self._selected_node is not None:
            elem = self._selected_node.name
        else:
            elem = "unknown"
    
        # grandezza — sanitizzata (tolgo tutto ciò che non è alfanumerico o _)
        qty_raw  = self.combo_qty.currentText()
        qty_clean = re.sub(r"[^\w]", "_", qty_raw)
        qty_clean = re.sub(r"_+", "_", qty_clean).strip("_")
    
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    
        return f"{proj}_{elem}_{qty_clean}_{ts}.xlsx"
    
    # ── Utility ────────────────────────────────────────────────────────────────
 
    def _t_array(self, n_saved: int) -> np.ndarray:
        """Costruisce l'asse temporale in secondi dalla formula corretta."""
        dt_saved = self.last_params.dt * self.last_params.sol_resolution
        return np.arange(n_saved) * dt_saved