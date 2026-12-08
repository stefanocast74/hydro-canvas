# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

# Finestra di visualizzazione della Hydraulic Grade Line (HGL).
# Profilo altimetrico condotta + piezometrica di regime + inviluppo
# max/min del transitorio, e riproduzione animata di H(x,t).
#
# Dipende da: PySide6, pyqtgraph, numpy

import numpy as np
# PySide6: fissa esplicitamente il binding di pyqtgraph. Senza questo
# pyqtgraph fa auto-detect e potrebbe agganciarsi a un altro binding se
# presente nell'ambiente. Va impostato PRIMA dell'import di pyqtgraph.
import os as _os_pgcfg
_os_pgcfg.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
import pyqtgraph as pg

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QListWidget, QListWidgetItem,
    QLabel, QPushButton, QWidget,
    QMessageBox, QSplitter, QGroupBox,
    QRadioButton, QButtonGroup,
)
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication

# Riuso gli helper di stile già definiti in results_window.py invece
# di duplicarli.
from results_window import _section_label, _separator

import theme
from palette import PALETTE as P
from resources import (
    _svg_icon, _ICON_RESUME, _ICON_PAUSE, _ICON_CLEAR,
    _ICON_RESET, _ICON_UP, _ICON_DOWN, _ICON_REMOVE_ITEM,
)

# ── Palette colori dedicata all'HGL ─────────────────────────────────────────
# (nero/rosso/blu/verde già confermati; viola nuovo, solo per la curva
#  animata H(x,t) — non ancora discusso esplicitamente, facile da cambiare
#  qui in un unico punto se non piace)
_COLOR_PIPELINE  = "#000000"   # tracciato pipeline — nero, spesso
_COLOR_ENV_MAX   = "#E74C3C"   # H_env_max — rosso, sottile
_COLOR_ENV_MIN   = "#2980B9"   # H_env_min — blu, sottile
_COLOR_STEADY    = "#27AE60"   # H_steady — verde, sottile
_COLOR_LIVE      = "#49eb34"   # H(x,t) animato — viola, spesso

# Stile dei due riquadri della colonna sinistra (AVAILABLE / SEQUENCE):
# card bianche arrotondate come nel resto dell'app — qui servono anche a
# creare una separazione visiva netta tra le due sezioni e i rispettivi
# bottoni.
# Card River Slate, titolo dentro la card. Ingombro identico al vecchio
# stile: margin-top 10 + padding-top 10 = 20 px sopra il contenuto.
_GROUPBOX_STYLE = theme.card_groupbox_qss(
    top_space=20, title_top=4, title_left=8, title_size="8pt")

# Soglia (frazione della lunghezza totale del profilo) sotto la quale due
# nodi consecutivi sono considerati "vicini": i loro label vengono
# sfalsati alternativamente sopra/sotto il nodo per ridurre le
# sovrapposizioni già al primo disegno.
_LABEL_STAGGER_FRAC = 0.03


# ══════════════════════════════════════════════════════════════════════════
class DraggableTextItem(pg.TextItem):
    """
    TextItem trascinabile col tasto sinistro del mouse.

    In pyqtgraph un evento di drag viene consegnato al primo item sotto il
    cursore che lo accetta: il TextItem standard non lo accetta, quindi
    finisce al ViewBox che fa il pan. Qui il drag sinistro viene
    "prenotato" già in hover e accettato in mouseDragEvent, così si sposta
    solo il label. Il drag su un'area vuota continua a fare pan.

    on_moved(item) viene chiamato a fine trascinamento (e dopo il reset
    da doppio click), per permettere al chiamante di memorizzare la
    posizione.
    """

    def __init__(self, *args, on_moved=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._on_moved = on_moved
        self._drag_offset = None
        self.default_pos = None
        self.setCursor(Qt.OpenHandCursor)
        self.setZValue(100)          # sopra le curve, così riceve il mouse

    def hoverEvent(self, ev):
        # Prenota il drag sinistro: il ViewBox non lo riceverà
        if not ev.isExit():
            ev.acceptDrags(Qt.LeftButton)

    def mouseDragEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            ev.ignore()
            return
        ev.accept()
        vb = self.getViewBox()
        if vb is None:
            return
        mouse = vb.mapSceneToView(ev.scenePos())   # coordinate dati
        if ev.isStart():
            # offset tra punto di presa e posizione del label: evita che
            # il label "salti" sotto il cursore all'inizio del drag
            self._drag_offset = self.pos() - mouse
            self.setCursor(Qt.ClosedHandCursor)
        if self._drag_offset is not None:
            self.setPos(mouse + self._drag_offset)
        if ev.isFinish():
            self._drag_offset = None
            self.setCursor(Qt.OpenHandCursor)
            if self._on_moved is not None:
                self._on_moved(self)

    def mouseDoubleClickEvent(self, ev):
        # Doppio click = torna alla posizione di default (sul nodo)
        if ev.button() == Qt.LeftButton and self.default_pos is not None:
            self.setPos(self.default_pos)
            if self._on_moved is not None:
                self._on_moved(self)
            ev.accept()
        else:
            ev.ignore()


# ══════════════════════════════════════════════════════════════════════════
class ResultsWindowHGL(QDialog):
    """
    Finestra di visualizzazione della Hydraulic Grade Line (HGL).

    Riceve:
        pipes  — lista di PipeItem disponibili (tipicamente scene.pipes)
        parent — MainWindow (opzionale)

    L'utente sceglie a mano l'ordine dei pipe che compongono il percorso
    da plottare — nessun path-finding automatico, nessuna validazione di
    connettività/verso: la sequenza è responsabilità dell'utente.

    I label dei nodi sono trascinabili (drag sinistro); doppio click li
    riporta sul nodo. Anche la legenda è trascinabile (comportamento
    nativo di pg.LegendItem).

    Layout:
        ┌───────────────┬───────────────┬─────────────────────────────┐
        │ AVAILABLE     │ SEQUENCE      │ [Static][Animated] ▶ ⏸ ⏮    │
        │  P_1: A→B     │ 1. P_3: C→D   │ frame — / —                 │
        │  P_2: B→C     │ 2. P_1: A→B   │ ─────────────────────────── │
        │  P_3: C→D     │               │                             │
        │  [Add to seq ▶]│ [↑][↓][✕][Clear]│      pg.PlotWidget       │
        │               │               │                             │
        │               │ [Build HGL]   │  x = —     H = —            │
        └───────────────┴───────────────┴─────────────────────────────┘
    """

    def __init__(self, pipes: list, parent=None):
        super().__init__(parent)

        screen = QGuiApplication.primaryScreen()
        self.screen_height = screen.size().height()
        self.screen_width  = screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800)

        self.all_pipes: list = pipes
        self.pipe_sequence: list = []      # PipeItem in ordine, scelto dall'utente

        self._profile   = None             # dict prodotto da _build_profile()
        self._n_frames  = 0
        self._frame_idx = 0
        self._legend      = None
        self._extra_items: list = []       # ScatterPlotItem/TextItem da ripulire
        self._live_curve   = None

        # Posizioni dei label dei nodi spostate dall'utente:
        # indice nodo nel profilo -> (x, y) in coordinate dati.
        # Sopravvivono ai ridisegni (cambio Static/Animated), vengono
        # azzerate a ogni Build/Clear.
        self._label_pos: dict = {}

        self._timer = QTimer(self)
        self._timer.setInterval(40)        # ~25 fps di riproduzione UI
        self._timer.timeout.connect(self._advance_frame)

        self.setWindowTitle("Hydraulic Grade Line")
        self.resize(int(self.sf * 1600), int(self.sf * 950))
        # Non modale: l'utente può continuare a usare MainWindow
        self.setWindowFlags(self.windowFlags() | Qt.Window)

        self._build_ui()
        self._populate_available_list()
        self._connect_signals()
        # Larghezza iniziale della colonna sinistra calcolata sul testo
        # reale (dopo aver popolato la lista), non su self.sf
        self._fit_left_panel_width()

    # ── Costruzione UI ───────────────────────────────────────────────────

    def _build_ui(self):
        main_layout = QHBoxLayout(self)
        m = int(self.sf * 8)
        main_layout.setContentsMargins(m, m, m, m)

        splitter = theme.hover_splitter(Qt.Horizontal)
        self._splitter = splitter
        self._left_panel = self._build_left_panel()
        splitter.addWidget(self._left_panel)
        splitter.addWidget(self._build_right_panel())
        splitter.setStretchFactor(0, 0)   # colonna sinistra: non si allarga da sola
        splitter.setStretchFactor(1, 1)   # plot: assorbe lo spazio extra al resize
        # Nessun pannello può essere schiacciato a zero (o sotto il suo
        # minimo) trascinando la maniglia: è il caso tipico in cui i
        # titoli e i bottoni a sinistra risultano tagliati.
        splitter.setChildrenCollapsible(False)
        # Maniglia abbastanza larga da essere afferrata comodamente
        # anche su schermi ad alta densità.
        splitter.setHandleWidth(max(6, int(self.sf * 10)))
        # Valori provvisori: quelli definitivi li imposta
        # _fit_left_panel_width() a lista popolata.
        splitter.setSizes([int(self.sf * 500), int(self.sf * 1100)])
        main_layout.addWidget(splitter)

    def _fit_left_panel_width(self):
        """
        Dimensiona la colonna sinistra in base al testo che deve
        contenere (etichette dei pipe e titoli dei riquadri), misurato
        con le QFontMetrics reali.

        Il vecchio dimensionamento via self.sf scalava i pixel con la
        risoluzione dello schermo, ma i font NON scalano allo stesso
        modo (dipendono da DPI e scaling di sistema): su schermi piccoli
        la colonna veniva troppo stretta e le parole tagliate.
        """
        fm = self.list_available.fontMetrics()
        texts = [self.list_available.item(i).text()
                 for i in range(self.list_available.count())]
        # la lista SEQUENCE ha in più il prefisso "N.  "
        texts = texts + ["99.  " + t for t in texts]
        w_text = max((fm.horizontalAdvance(t) for t in texts), default=0)

        # titoli dei riquadri (8pt bold, vedi _GROUPBOX_STYLE)
        title_font = QFont(self.list_available.font())
        title_font.setPointSize(8)
        title_font.setBold(True)
        fm_t = QFontMetrics(title_font)
        w_title = max(fm_t.horizontalAdvance("AVAILABLE PIPES"),
                      fm_t.horizontalAdvance("SELECTED SEQUENCE"))

        # margini: card + cornice lista + scrollbar verticale + respiro
        scrollbar_w = self.list_available.verticalScrollBar().sizeHint().width()
        extra = scrollbar_w + fm.horizontalAdvance("M") * 5
        w_needed = max(w_text + extra, w_title + extra)

        # minimo "duro": titoli e bottoni non devono mai tagliarsi
        w_min = max(self._left_panel.minimumSizeHint().width(),
                    w_title + extra)
        self._left_panel.setMinimumWidth(w_min)

        # larghezza iniziale: quanto serve, ma mai oltre il 40% della
        # finestra (nomi di nodo lunghissimi → scrollbar orizzontale
        # nella lista, non grafico schiacciato)
        total = max(self.width(), w_needed + 400)
        w_left = max(w_min, min(w_needed, int(total * 0.40)))
        self._splitter.setSizes([w_left, total - w_left])

    # ── Pannello sinistro: selezione sequenza pipe ────────────────────────

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        # niente larghezza fissa: dentro lo splitter deve poter essere
        # trascinata/ridimensionata dall'utente. Il minimo definitivo,
        # calcolato sul testo reale, lo imposta _fit_left_panel_width().
        panel.setMinimumWidth(int(self.sf * 260))
        # fondo trasparente: le due card bianche stanno sul bg della finestra

        layout = QVBoxLayout(panel)
        m = int(self.sf * 6)
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(int(self.sf * 8))

        layout.addWidget(self._build_available_group(), stretch=1)
        layout.addSpacing(int(self.sf * 14))
        layout.addWidget(_separator())
        layout.addSpacing(int(self.sf * 14))
        layout.addWidget(self._build_sequence_group(), stretch=1)

        return panel

    def _build_available_group(self) -> QGroupBox:
        """
        AVAILABLE PIPES + 'Add to sequence' raggruppati in un unico
        riquadro bordato: il bottone resta visivamente ancorato alla
        lista a cui appartiene (da cui si "prende"), invece di sembrare
        parte della sezione SEQUENCE sottostante (in cui si "deposita").
        """
        box = QGroupBox("AVAILABLE PIPES")
        box.setStyleSheet(_GROUPBOX_STYLE)
        layout = QVBoxLayout(box)
        layout.setSpacing(int(self.sf * 6))

        self.list_available = QListWidget()
        self.list_available.setAlternatingRowColors(True)
        self.list_available.setStyleSheet(theme.flat_list_qss())
        layout.addWidget(self.list_available, stretch=1)

        self.btn_add = QPushButton("Add to sequence")
        self.btn_add.setStyleSheet(_button_style(bold=True, kind="highlight"))
        layout.addWidget(self.btn_add)

        return box

    def _build_sequence_group(self) -> QGroupBox:
        """SEQUENCE (ordinata) + bottoni di riordino — stesso trattamento
        di raggruppamento bordato del box AVAILABLE PIPES."""
        box = QGroupBox("SELECTED SEQUENCE")
        box.setStyleSheet(_GROUPBOX_STYLE)
        layout = QVBoxLayout(box)
        layout.setSpacing(int(self.sf * 6))

        self.list_sequence = QListWidget()
        self.list_sequence.setAlternatingRowColors(True)
        self.list_sequence.setStyleSheet(theme.flat_list_qss())
        layout.addWidget(self.list_sequence, stretch=1)

        row = QHBoxLayout()
        row.setSpacing(int(self.sf * 4))
        self.btn_up     = QPushButton(_svg_icon(_ICON_UP), "")
        self.btn_down   = QPushButton(_svg_icon(_ICON_DOWN), "")
        self.btn_remove = QPushButton(_svg_icon(_ICON_REMOVE_ITEM), "")
        self.btn_clear  = QPushButton(_svg_icon(_ICON_CLEAR), "")
        self.btn_up.setToolTip("Move up")
        self.btn_down.setToolTip("Move down")
        self.btn_remove.setToolTip("Remove from sequence")
        self.btn_clear.setToolTip("Clear sequence")
        # niente larghezza fissa scalata per sf: il bottone si dimensiona
        # da solo sul contenuto reale (icona + padding), che è l'unico
        # modo robusto indipendentemente dalla risoluzione dello schermo
        # (vedi bug precedente sui bottoni tagliati)
        icon_size = QSize(int(self.sf * 25), int(self.sf * 25))
        for b in (self.btn_up, self.btn_down, self.btn_remove, self.btn_clear):
            b.setIconSize(icon_size)
            b.setStyleSheet(_icon_button_style())
            row.addWidget(b)
        row.addStretch()
        layout.addLayout(row)

        return box

    # ── Pannello destro: toolbar + plot + cursor bar ──────────────────────

    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(int(self.sf * 6))

        layout.addWidget(self._build_toolbar())
        layout.addWidget(self._build_mode_row())
        layout.addWidget(_separator())
        layout.addWidget(self._build_plot_widget(), stretch=1)
        layout.addWidget(self._build_cursor_bar())

        return panel

    def _build_toolbar(self) -> QWidget:
        toolbar = QWidget()
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(0, int(self.sf * 2), 0, int(self.sf * 2))
        layout.setSpacing(int(self.sf * 8))

        # "Build HGL" per primo: è un'azione di natura diversa (compila
        # il profilo dalla sequenza scelta a sinistra) rispetto ai
        # controlli di visualizzazione che seguono — stile ambra apposta
        # per marcare la distinzione da Static/Animated (blu) e
        # Play/Pause/Reset (verde).
        self.btn_build = QPushButton("Build HGL")
        self.btn_build.setStyleSheet(_button_style(bold=True, kind="primary"))
        layout.addWidget(self.btn_build)

        layout.addSpacing(int(self.sf * 16))

        self.btn_play  = QPushButton(_svg_icon(_ICON_RESUME), "Play")
        self.btn_pause = QPushButton(_svg_icon(_ICON_PAUSE), "Pause")
        self.btn_reset = QPushButton(_svg_icon(_ICON_RESET), "Reset")
        icon_size = QSize(int(self.sf * 18), int(self.sf * 18))
        for b in (self.btn_play, self.btn_pause, self.btn_reset):
            b.setEnabled(False)
            b.setIconSize(icon_size)
            b.setStyleSheet(_button_style())

        self.lbl_frame = QLabel("frame  —  /  —")
        self.lbl_frame.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.lbl_frame.setStyleSheet(f"color: {P['muted']};")

        layout.addWidget(self.btn_play)
        layout.addWidget(self.btn_pause)
        layout.addWidget(self.btn_reset)
        layout.addStretch()
        layout.addWidget(self.lbl_frame)

        return toolbar

    def _build_mode_row(self) -> QWidget:
        """
        Riga sotto la toolbar con la scelta Static/Animated come
        radiobutton autoesclusivi (QButtonGroup) invece di due bottoni
        toggle indipendenti.
        """
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(int(self.sf * 4), 0, int(self.sf * 4), int(self.sf * 4))
        layout.setSpacing(int(self.sf * 16))

        lbl = QLabel("View mode:")
        lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
        lbl.setStyleSheet(f"color: {P['muted']};")

        self.btn_static   = QRadioButton("Static")
        self.btn_animated = QRadioButton("Animated")
        self.btn_static.setChecked(True)

        radio_style = f"""
            QRadioButton {{ color: {P['ink']}; padding: 2px 4px; }}
            QRadioButton:checked {{ color: {P['accent']}; font-weight: bold; }}
        """
        self.btn_static.setStyleSheet(radio_style)
        self.btn_animated.setStyleSheet(radio_style)

        # QButtonGroup esplicito: mutua esclusività garantita, non affidata
        # implicitamente alla condivisione dello stesso parent widget.
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self.btn_static)
        self._mode_group.addButton(self.btn_animated)

        layout.addWidget(lbl)
        layout.addWidget(self.btn_static)
        layout.addWidget(self.btn_animated)
        layout.addStretch()

        return row

    def _build_plot_widget(self) -> pg.PlotWidget:
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("w")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.2)
        theme.style_plot(self.plot_widget)   # assi e testo River Slate
        self.plot_widget.getAxis("left").enableAutoSIPrefix(False)
        self.plot_widget.getAxis("bottom").enableAutoSIPrefix(False)
        self.plot_widget.setLabel("bottom", "Distance", units="m")
        self.plot_widget.setLabel("left", "H", units="m")
        self.plot_widget.setTitle("Hydraulic Grade Line", size="9pt", color=P["ink"])

        self._vline = pg.InfiniteLine(angle=90, movable=False,
                                       pen=pg.mkPen("#888888", width=1,
                                                    style=Qt.DashLine))
        self._hline = pg.InfiniteLine(angle=0, movable=False,
                                       pen=pg.mkPen("#888888", width=1,
                                                    style=Qt.DashLine))
        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self.plot_widget.addItem(self._vline, ignoreBounds=True)
        self.plot_widget.addItem(self._hline, ignoreBounds=True)

        self._mouse_proxy = None

        return self.plot_widget

    def _build_cursor_bar(self) -> QWidget:
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(int(self.sf * 4), 0, int(self.sf * 4), 0)

        self.lbl_cursor = QLabel("x = —     H = —")
        self.lbl_cursor.setStyleSheet(
            f"color: {P['muted']}; font-size: 8pt; font-family: Consolas, monospace;"
        )
        self.lbl_cursor.setAlignment(Qt.AlignRight)
        layout.addStretch()
        layout.addWidget(self.lbl_cursor)

        return bar

    # ── Popolazione lista disponibili ─────────────────────────────────────

    def _populate_available_list(self):
        self.list_available.clear()
        for pipe in self.all_pipes:
            label = f"P_{pipe.pipe_id}:  {pipe.node_out.name} → {pipe.node_in.name}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, pipe.pipe_id)
            self.list_available.addItem(item)

    # ── Segnali ────────────────────────────────────────────────────────────

    def _connect_signals(self):
        self.btn_add.clicked.connect(self._on_add_clicked)
        self.list_available.itemDoubleClicked.connect(lambda _: self._on_add_clicked())

        self.btn_up.clicked.connect(lambda: self._move_selected(-1))
        self.btn_down.clicked.connect(lambda: self._move_selected(+1))
        self.btn_remove.clicked.connect(self._on_remove_clicked)
        self.btn_clear.clicked.connect(self._on_clear_clicked)

        self.btn_build.clicked.connect(self._on_build_clicked)

        self.btn_static.clicked.connect(lambda: self._set_mode("static"))
        self.btn_animated.clicked.connect(lambda: self._set_mode("animated"))

        self.btn_play.clicked.connect(self._on_play)
        self.btn_pause.clicked.connect(self._on_pause)
        self.btn_reset.clicked.connect(self._on_reset)

    # ── Gestione sequenza ────────────────────────────────────────────────

    def _on_add_clicked(self):
        item = self.list_available.currentItem()
        if item is None:
            return
        pipe_id = item.data(Qt.UserRole)
        pipe = next((p for p in self.all_pipes if p.pipe_id == pipe_id), None)
        if pipe is None:
            return
        self.pipe_sequence.append(pipe)
        self._refresh_sequence_list()

    def _refresh_sequence_list(self):
        self.list_sequence.clear()
        for i, pipe in enumerate(self.pipe_sequence, start=1):
            label = f"{i}.  P_{pipe.pipe_id}:  {pipe.node_out.name} → {pipe.node_in.name}"
            self.list_sequence.addItem(QListWidgetItem(label))

    def _move_selected(self, delta: int):
        row = self.list_sequence.currentRow()
        if row < 0:
            return
        new_row = row + delta
        if not (0 <= new_row < len(self.pipe_sequence)):
            return
        self.pipe_sequence[row], self.pipe_sequence[new_row] = \
            self.pipe_sequence[new_row], self.pipe_sequence[row]
        self._refresh_sequence_list()
        self.list_sequence.setCurrentRow(new_row)

    def _on_remove_clicked(self):
        row = self.list_sequence.currentRow()
        if row < 0:
            return
        del self.pipe_sequence[row]
        self._refresh_sequence_list()

    def _on_clear_clicked(self):
        self.pipe_sequence.clear()
        self._refresh_sequence_list()

        # Clear azzera anche il profilo costruito e il grafico — non solo
        # la lista — altrimenti il vecchio plot resterebbe visibile senza
        # più corrispondere a nessuna sequenza selezionata.
        self._timer.stop()
        self._profile   = None
        self._n_frames  = 0
        self._frame_idx = 0
        self._label_pos.clear()
        self.btn_play.setEnabled(False)
        self.btn_pause.setEnabled(False)
        self.btn_reset.setEnabled(False)
        self.btn_animated.setEnabled(True)
        self.btn_static.setChecked(True)
        self.btn_animated.setChecked(False)
        self._update_frame_label()
        self._clear_plot()

    # ── Costruzione profilo (statico + animato) ───────────────────────────

    def _on_build_clicked(self):
        if len(self.pipe_sequence) == 0:
            QMessageBox.warning(self, "Empty sequence",
                "Add at least one pipe to the sequence first.")
            return

        missing_env = [p for p in self.pipe_sequence if p.H_env_max is None]
        if missing_env:
            QMessageBox.warning(self, "No transient data",
                "Some selected pipes have no envelope data yet.\n"
                "Run a Transient simulation first.")
            return

        missing_hist = [p for p in self.pipe_sequence
                         if p.H_snapshots is None]
        if missing_hist:
            QMessageBox.warning(self, "No animation data",
                "Some selected pipes have no time-history data.\n"
                "The animated view will not be available.")

        self._timer.stop()
        self._profile   = self._build_profile(self.pipe_sequence)
        self._n_frames  = self._profile["n_frames"]
        self._frame_idx = 0
        # nuova sequenza → i label tornano alle posizioni di default
        self._label_pos.clear()

        can_animate = self._n_frames > 0
        self.btn_play.setEnabled(can_animate)
        self.btn_pause.setEnabled(False)
        self.btn_reset.setEnabled(can_animate)
        self.btn_animated.setEnabled(can_animate)
        self._update_frame_label()

        self.btn_static.setChecked(True)
        self.btn_animated.setChecked(False)
        self._draw_static()

    def _build_profile(self, sequence: list) -> dict:
        """
        Costruisce l'ascissa cumulata e concatena i dati statici e
        animati per la sequenza di pipe scelta dall'utente.

        Nessuna validazione di connettività o verso: l'ordine è
        responsabilità dell'utente. Un percorso topologicamente
        insensato produce semplicemente un grafico con discontinuità.
        """
        x_chunks, z_chunks = [], []
        H_steady_chunks, H_max_chunks, H_min_chunks = [], [], []
        node_labels = []          # (x_cumulato, nome_nodo)
        x_cursor = 0.0

        H_snapshots_per_pipe = []   # (n_saved, N) per pipe — profilo H(x) completo

        n_frames = None

        for pipe in sequence:
            n = pipe.N
            x_local = x_cursor + np.linspace(0.0, pipe.length_m, n)
            z_local = np.linspace(pipe.z_upstream, pipe.z_downstream, n)

            x_chunks.append(x_local)
            z_chunks.append(z_local)
            H_steady_chunks.append(pipe.H_steady)
            H_max_chunks.append(pipe.H_env_max)
            H_min_chunks.append(pipe.H_env_min)

            node_labels.append((x_cursor, pipe.node_out.name))

            if pipe.H_snapshots is not None:
                H_snapshots_per_pipe.append(pipe.H_snapshots)

                this_n = pipe.H_snapshots.shape[0]
                n_frames = this_n if n_frames is None else min(n_frames, this_n)
            else:
                n_frames = 0

            x_cursor += pipe.length_m

        node_labels.append((x_cursor, sequence[-1].node_in.name))

        return {
            "x":         np.concatenate(x_chunks),
            "z":         np.concatenate(z_chunks),
            "H_steady":  np.concatenate(H_steady_chunks),
            "H_env_max": np.concatenate(H_max_chunks),
            "H_env_min": np.concatenate(H_min_chunks),
            "node_labels": node_labels,

            "H_snapshots_per_pipe": H_snapshots_per_pipe,
            "n_frames": n_frames or 0,
        }

    # ── Disegno: modalità statica ──────────────────────────────────────────

    def _draw_static(self):
        self._clear_plot()
        p = self._profile

        self.plot_widget.plot(p["x"], p["z"],
                               pen=pg.mkPen(_COLOR_PIPELINE, width=3.0),
                               name="Pipeline")

        self._draw_node_markers(p)

        self.plot_widget.plot(p["x"], p["H_env_max"],
                               pen=pg.mkPen(_COLOR_ENV_MAX, width=2.0),
                               name="H_env_max")
        self.plot_widget.plot(p["x"], p["H_env_min"],
                               pen=pg.mkPen(_COLOR_ENV_MIN, width=2.0),
                               name="H_env_min")
        self.plot_widget.plot(p["x"], p["H_steady"],
                               pen=pg.mkPen(_COLOR_STEADY, width=2.0),
                               name="H_steady")

        self._activate_crosshair()

    # ── Disegno: modalità animata ───────────────────────────────────────────

    def _draw_animated_base(self):
        """
        Disegna gli elementi fissi (pipeline + inviluppo "ghost"
        tratteggiato) una sola volta; la curva viola H(x,t) viene
        aggiornata ad ogni frame senza ridisegnare il resto.
        """
        self._clear_plot()
        p = self._profile

        self.plot_widget.plot(p["x"], p["z"],
                               pen=pg.mkPen(_COLOR_PIPELINE, width=3.0),
                               name="Pipeline")

        self._draw_node_markers(p)

        self.plot_widget.plot(p["x"], p["H_env_max"],
                               pen=pg.mkPen(_COLOR_ENV_MAX, width=1.8,
                                            style=Qt.DashLine),
                               name="H_env_max")
        self.plot_widget.plot(p["x"], p["H_env_min"],
                               pen=pg.mkPen(_COLOR_ENV_MIN, width=1.8,
                                            style=Qt.DashLine),
                               name="H_env_min")

        x_live, H_live = self._frame_data(self._frame_idx)
        self._live_curve = self.plot_widget.plot(
            x_live, H_live,
            pen=pg.mkPen(_COLOR_LIVE, width=2.6),
            name="H(x,t)")

        self._activate_crosshair()

    def _draw_node_markers(self, p: dict):
        """Marker + etichetta ad ogni possibile cambio di pendenza
        (confine tra due pipe consecutive nella sequenza).

        Le etichette sono DraggableTextItem: l'utente può spostarle col
        drag sinistro (doppio click = ritorno sul nodo). Le posizioni
        spostate sono salvate in self._label_pos e riapplicate a ogni
        ridisegno. Al primo disegno, nodi molto vicini hanno i label
        sfalsati alternativamente sopra/sotto."""
        node_x = [xl for xl, _ in p["node_labels"]]
        node_z = list(np.interp(node_x, p["x"], p["z"]))

        scatter = pg.ScatterPlotItem(
            x=node_x, y=node_z, size=int(15*self.sf),
            brush=pg.mkBrush(_COLOR_PIPELINE),
            pen=pg.mkPen(None))
        self.plot_widget.addItem(scatter)
        self._extra_items.append(scatter)

        x_span = max(float(p["x"][-1] - p["x"][0]), 1e-9)
        prev_x, flip = None, False
        for i, ((xl, name), zl) in enumerate(zip(p["node_labels"], node_z)):
            # Sfalsamento automatico: se il nodo è molto vicino al
            # precedente, alterna l'etichetta sopra/sotto il marker
            if prev_x is not None and (xl - prev_x) < _LABEL_STAGGER_FRAC * x_span:
                flip = not flip
            else:
                flip = False
            prev_x = xl
            anchor = (0.5, -0.4) if flip else (0.5, 1.4)

            txt = DraggableTextItem(
                name, color=_COLOR_PIPELINE, anchor=anchor,
                on_moved=lambda it, k=i: self._store_label_pos(k, it))
            txt.setToolTip("Drag to move — double-click to reset")
            txt.default_pos = pg.Point(xl, zl)
            txt.setPos(*self._label_pos.get(i, (xl, zl)))
            self.plot_widget.addItem(txt)
            self._extra_items.append(txt)

    def _store_label_pos(self, idx: int, item: pg.TextItem):
        pos = item.pos()
        self._label_pos[idx] = (pos.x(), pos.y())

    def _frame_data(self, idx: int):
        """Profilo H(x) a piena risoluzione N-punti/pipe al frame idx,
        sulla stessa identica ascissa cumulata del profilo statico
        (p["x"]) — nessuna ascissa separata per l'animazione."""
        p = self._profile
        H_chunks = [snap[idx, :] for snap in p["H_snapshots_per_pipe"]]
        return p["x"], np.concatenate(H_chunks)

    def _update_frame_label(self):
        if self._n_frames > 0:
            self.lbl_frame.setText(f"frame  {self._frame_idx + 1}  /  {self._n_frames}")
        else:
            self.lbl_frame.setText("frame  —  /  —")

    # ── Riproduzione ─────────────────────────────────────────────────────

    def _advance_frame(self):
        if self._n_frames == 0:
            self._timer.stop()
            return
        self._frame_idx += 1
        if self._frame_idx >= self._n_frames:
            self._frame_idx = self._n_frames - 1
            self._timer.stop()
            self.btn_play.setEnabled(True)
            self.btn_pause.setEnabled(False)
            return
        x_live, H_live = self._frame_data(self._frame_idx)
        self._live_curve.setData(x_live, H_live)
        self._update_frame_label()

    def _set_mode(self, mode: str):
        if self._profile is None:
            # nessun profilo ancora costruito: riporta la spunta indietro
            self.btn_static.setChecked(mode == "static")
            self.btn_animated.setChecked(mode == "animated")
            return

        self._timer.stop()
        if mode == "static":
            self.btn_static.setChecked(True)
            self.btn_animated.setChecked(False)
            self.btn_play.setEnabled(self._n_frames > 0)
            self.btn_pause.setEnabled(False)
            self._draw_static()
        else:
            if self._n_frames == 0:
                QMessageBox.warning(self, "No animation data",
                    "No time-history data available for this sequence.")
                self.btn_static.setChecked(True)
                self.btn_animated.setChecked(False)
                return
            self.btn_static.setChecked(False)
            self.btn_animated.setChecked(True)
            self._draw_animated_base()

    def _on_play(self):
        if self._profile is None or self._n_frames == 0:
            return
        if not self.btn_animated.isChecked():
            self._set_mode("animated")
        if self._frame_idx >= self._n_frames - 1:
            self._frame_idx = 0
            x_live, H_live = self._frame_data(self._frame_idx)
            self._live_curve.setData(x_live, H_live)
            self._update_frame_label()
        self._timer.start()
        self.btn_play.setEnabled(False)
        self.btn_pause.setEnabled(True)

    def _on_pause(self):
        self._timer.stop()
        self.btn_play.setEnabled(True)
        self.btn_pause.setEnabled(False)

    def _on_reset(self):
        self._timer.stop()
        self._frame_idx = 0
        self.btn_play.setEnabled(self._n_frames > 0)
        self.btn_pause.setEnabled(False)
        self._update_frame_label()
        if self.btn_animated.isChecked():
            x_live, H_live = self._frame_data(self._frame_idx)
            if self._live_curve is not None:
                self._live_curve.setData(x_live, H_live)

    # ── Pulizia plot ───────────────────────────────────────────────────────

    def _clear_plot(self):
        for item in list(self.plot_widget.listDataItems()):
            self.plot_widget.removeItem(item)

        for item in self._extra_items:
            self.plot_widget.removeItem(item)
        self._extra_items.clear()
        self._live_curve = None

        if self._legend is None:
            # La legenda è creata una sola volta e poi solo svuotata:
            # pg.LegendItem è trascinabile col drag sinistro, e così la
            # posizione scelta dall'utente resta anche dopo i ridisegni.
            self._legend = self.plot_widget.addLegend(offset=(int(self.sf * 10), int(self.sf * 10)))
            self._legend.setLabelTextColor(P["ink"])   # leggibile su bianco
            self._legend.setZValue(200)                # sopra curve e label
        else:
            self._legend.clear()

        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self.lbl_cursor.setText("x = —     H = —")

    # ── Crosshair ────────────────────────────────────────────────────────

    def _activate_crosshair(self):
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
            self.lbl_cursor.setText(f"x = {mp.x():.2f} m     H = {mp.y():.3f} m")

    # ── Chiusura finestra ────────────────────────────────────────────────

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)


# ── Helper stile bottoni (locale al modulo, coerente con btn_export) ────────

def _button_style(bold: bool = False, kind: str = "neutral") -> str:
    """Pulsanti River Slate: stesso padding (4px 10px) e raggio (4px)
    del vecchio stile colorato, quindi stessa taglia."""
    return theme.button_qss("4px 10px", kind=kind, bold=bold, radius=4)


def _icon_button_style() -> str:
    """Stile per bottoni solo-icona (niente testo): padding simmetrico
    per una forma quasi quadrata, invece del padding orizzontale largo
    pensato per icona+testo affiancati."""
    return theme.icon_button_qss("5px", radius=4)
