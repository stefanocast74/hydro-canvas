# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
curve_preview.py

Anteprima delle curve caratteristiche dei nodi (pulsante "Plot" nel footer
di NodeDialog). Modulo separato da hydraulic_canvas_14.py: codice di
output/diagnostica, non di editing del modello — stessa ragione per cui
results_window.py è già un file a sé.

⚠️ Non importare mai da hydraulic_canvas_14.py qui dentro (import
circolare: hydraulic_canvas_14.py importa da questo file, non viceversa).
Tutto quello che serve arriva da resources.py o da librerie esterne.
Per tipizzare dialog: NodeDialog, se necessario, usare TYPE_CHECKING.
"""

from typing import TYPE_CHECKING

import math
import os
import numpy as np
import pandas as pd
# PySide6: fissa esplicitamente il binding di pyqtgraph. Senza questo
# pyqtgraph fa auto-detect e potrebbe agganciarsi a un altro binding se
# presente nell'ambiente. Va impostato PRIMA dell'import di pyqtgraph.
import os as _os_pgcfg
_os_pgcfg.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
import pyqtgraph as pg
from PySide6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QMessageBox, QGraphicsEllipseItem
from PySide6.QtGui import QFont, QColor, QPen, QBrush
from PySide6.QtCore import QSize, Qt

from resources import (_svg_icon, _ICON_CLOSE, _ICON_APP,
                        CHECK_VALVE_DYN_CHAR, CHECK_VALVE_RAW_POINTS,
                        CHECK_VALVE_X_MAX, CHECK_VALVE_X_MAX_CUSTOM)
from common_methods import _kv_target, valve_opening, suter_curves, validate_turbine_curve_file

if TYPE_CHECKING:
    # Solo per type hints statici — mai importato a runtime.
    from hydraulic_canvas_15 import NodeDialog


# ── Stile condiviso: sfondo chiaro per tutti i plot pyqtgraph aperti da
# NodeDialog (deciso in sessione: non più sfondo scuro come nella prima
# versione di PumpSimp). Un'unica coppia di helper qui, riusata da ogni
# _plot_<tipo>_curve, così un futuro cambio di palette si fa in un posto solo.
# Colori dalla palette River Slate (palette.py, unica sorgente)
from palette import PALETTE as _P
_BG_LIGHT   = _P["surface"]
_FG_DARK    = _P["ink"]       # testo legenda / note
_AXIS       = _P["axis"]      # linea degli assi (anche colore della griglia)
_TICK       = _P["muted"]     # tick ed etichette degli assi
_GRID_ALPHA = 0.25


def _style_plot(plot, x_label=None, x_units=None, y_label=None, y_units=None):
    """Sfondo bianco, griglia leggera, assi/testo in grigio scuro (non nero
    puro, meno duro). Da chiamare su ogni pg.PlotWidget appena creato.

    Disattiva anche l'auto-SI-prefix di pyqtgraph (il "k"/"m"/"µ" che
    pyqtgraph antepone da solo all'unità, con relativo fattore di scala
    nascosto sull'asse): su un tool ingegneristico dove il valore assoluto
    conta, cambia scala da un refresh all'altro ed è più fonte di errore
    che aiuto — meglio i numeri "grezzi" con l'unità dichiarata esplicita."""
    plot.setBackground(_BG_LIGHT)
    plot.showGrid(x=True, y=True, alpha=_GRID_ALPHA)
    for axis_name in ("left", "bottom", "right", "top"):
        axis = plot.getAxis(axis_name)
        axis.setPen(pg.mkPen(_AXIS))
        axis.setTextPen(pg.mkPen(_TICK))
        axis.enableAutoSIPrefix(False)
    if x_label is not None:
        plot.setLabel("bottom", x_label, units=x_units)
    if y_label is not None:
        plot.setLabel("left", y_label, units=y_units)
    return plot


def _add_legend(plot, corner="bottom-left"):
    """Legenda con testo leggibile su sfondo chiaro (il default pyqtgraph
    è pensato per sfondo scuro: testo bianco, invisibile su bianco)."""
    legend = plot.addLegend()
    try:
        legend.setLabelTextColor(_FG_DARK)
    except AttributeError:
        pass  # versioni pyqtgraph molto vecchie: legenda resta col default
    if corner == "bottom-left":
        legend.anchor(itemPos=(0, 1), parentPos=(0, 1), offset=(10, -10))
    else:
        legend.anchor(itemPos=(0, 0), parentPos=(0, 0), offset=(10, 10))
    return legend


def show_node_curve(dialog: "NodeDialog") -> None:
    """
    Entry point chiamato dal pulsante "Plot" di NodeDialog
    (self.btn_plot.clicked.connect(lambda: show_node_curve(self))).

    `dialog` è l'istanza di NodeDialog: serve per leggere dialog.node,
    dialog.extra (dict label -> QLineEdit, valori CORRENTI non ancora
    salvati) e dialog.sf (fattore di scala schermo).
    """
    node_type = dialog.node.node_type
    if node_type == "PumpSimp":
        _plot_pumpsimp_curve(dialog)
    elif node_type == "Valve":
        _plot_valve_curve(dialog)          # TODO
    elif node_type == "Pump":
        _plot_pump_suter_curve(dialog)     # TODO
    elif node_type == "Turbine":
        _plot_turbine_curve(dialog)        # TODO
    elif node_type == "PRV":
        _plot_prv_curve(dialog)            # TODO
    elif node_type == "CheckValve":
        _plot_checkvalve_curve(dialog)
    elif node_type in ("SurgeTank", "AirTank"):
        _plot_tank_area_curve(dialog)      # TODO
    else:
        QMessageBox.information(dialog, "Plot",
            f"Characteristic curve preview for {node_type}: not implemented yet.")


def _plot_checkvalve_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima della curva caratteristica dinamica (Thorley/Provoost/Koetzier)
    per la famiglia selezionata nel combobox: punti digitalizzati + fit
    power-law forzato per l'origine (Y = a*X^b) — tratto continuo entro il
    range misurato, tratteggiato oltre. Curva NUDA, nessun clip su Y (stessa
    scelta dell'automa in common_methods: si estrapola liberamente).

    Assi in forma non-dimensionale (X, Y), stessa convenzione dei dati
    sorgente (Thorley 1989, eq. 3.90-3.91) — non serve leggere D/u_o dai
    campi per questo preview, la curva è definita a monte in resources.py.
    """
    family = dialog.checkvalve_family.currentText()

    # Sorgente dei coefficienti (a, b):
    #   - sorgente primaria = i widget LIVE dialog.extra["cv_a"]/["cv_b"], cioè i
    #     valori correnti digitati nella dialog ancora aperta. Questo è il punto
    #     chiave: il Plot parte dalla dialog aperta, PRIMA dell'accept, quindi
    #     node.properties non è ancora aggiornato — vanno letti i widget, come
    #     fanno tutte le altre _plot_*_curve di questo file (vedi commento in
    #     testa a show_node_curve). Vale sia per i preset (autofill) sia per
    #     "Custom" (valori scritti dall'utente): nessun caso speciale.
    #   - fallback = CHECK_VALVE_DYN_CHAR[family], solo se i widget non fossero
    #     leggibili per qualche motivo (robustezza).
    a = b = None
    try:
        a = float(dialog.extra["cv_a"].text())
        b = float(dialog.extra["cv_b"].text())
    except (KeyError, TypeError, ValueError):
        a = b = None
    if a is None or b is None:
        coeffs = CHECK_VALVE_DYN_CHAR.get(family)
        if coeffs is None:
            QMessageBox.warning(dialog, "Plot dynamic characteristic",
                f"No coefficients available for valve family '{family}'. "
                "Set numeric a and b in the Dynamic closure tab first.")
            return
        a, b = coeffs["a"], coeffs["b"]
    if a <= 0.0:
        QMessageBox.warning(dialog, "Plot dynamic characteristic",
            "Coefficient a must be > 0 to plot Y = a·X^b.")
        return

    # I punti digitalizzati esistono solo per le famiglie preset; per "Custom"
    # (o qualunque famiglia senza dati) lo scatter viene semplicemente omesso.
    raw_pts = CHECK_VALVE_RAW_POINTS.get(family, [])
    has_meas = bool(raw_pts)

    if has_meas:
        x_raw = np.array([p[0] for p in raw_pts])
        y_raw = np.array([p[1] for p in raw_pts])
    else:
        x_raw = y_raw = np.array([])

    # X di clip: oltre questo valore la curva NON estrapola, si congela (linea
    # piatta). Deve coincidere con quello usato dall'automa in common_methods,
    # così la curva vista dall'utente e quella che governa la chiusura sono la
    # stessa. Preset → CHECK_VALVE_X_MAX[family]; Custom → cap globale.
    if family == "Custom":
        x_clip = CHECK_VALVE_X_MAX_CUSTOM
    else:
        x_clip = CHECK_VALVE_X_MAX.get(family, 1.0)

    y_at_clip = a * x_clip ** b

    # tratto "fittato/attendibile": da 0 a x_clip (solido)
    x_in = np.linspace(1e-4, x_clip, 200)
    y_in = a * x_in ** b
    # tratto "clippato": oltre x_clip la soglia è costante = y_at_clip
    # (mostrato per far vedere che l'automa NON estrapola oltre i dati)
    VIEW_FACTOR = 1.8            # fin dove estendere la vista oltre x_clip
    x_clp = np.linspace(x_clip, x_clip * VIEW_FACTOR, 60)
    y_clp = np.full_like(x_clp, y_at_clip)

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"CheckValve #{dialog.node.node_id} — dynamic characteristic ({family})")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 600))
    lay = QVBoxLayout(dlg)

    plot = pg.PlotWidget()
    _style_plot(plot, "X", "(dv/dt)*D/vo^2", "Y", "vR,close/vo")
    legend = _add_legend(plot, "bottom-right")

    if x_raw.size:
        plot.plot(x_raw, y_raw, pen=None, symbol="o", symbolSize=8,
                  symbolBrush="#2c3e50", symbolPen="#ffffff", name="digitized data")
    plot.plot(x_in, y_in, pen=pg.mkPen("#c0392b", width=2),
              name=f"fit: Y = {a:.3f}·X^{b:.3f}")
    plot.plot(x_clp, y_clp, pen=pg.mkPen("#c0392b", width=1.5, style=Qt.DashLine),
              name="clipped (X capped at data range)")
    # marcatore verticale del confine di clip
    x_clip_line = pg.InfiniteLine(pos=x_clip, angle=90,
                                   pen=pg.mkPen("#888888", width=1, style=Qt.DotLine))
    plot.addItem(x_clip_line)

    # Range Y automatico sui dati effettivamente tracciati.
    y_all = [y_in, y_clp]
    if y_raw.size:
        y_all.append(y_raw)
    y_concat = np.concatenate(y_all)
    y_hi = float(np.max(y_concat)) if y_concat.size else 1.0
    plot.setYRange(0.0, y_hi * 1.1 if y_hi > 0 else 1.0, padding=0)

    lay.addWidget(plot)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_pumpsimp_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima H(Q) + eff(Q) per PumpSimp: legge i valori CORRENTI dei
    campi (non ancora salvati in node.properties), ricalcola a0,a1,a2
    dal fit a 3 punti e apre due pyqtgraph impilati (stesso asse X,
    collegati per zoom/pan). Mostra la curva anche se non monotona:
    è proprio lo scopo del pulsante, far vedere l'eventuale gobba
    prima di salvare.

    eff(Q) è tracciata a α=1 (velocità nominale) — stessa condizione
    con cui è tracciata H(Q) qui (a0,a1,a2 sono i coefficienti "a
    velocità nominale", senza scalatura omologa). È la stessa parabola
    inventata usata in simulazione (_pumpsimp_eff_torque), solo per
    comunicare all'utente la forma assunta — non una curva di
    rendimento reale.
    """
    try:
        Qn      = float(dialog.extra["Rated Flow (m³/s)"].text())
        Hn      = float(dialog.extra["Rated Head (m)"].text())
        Hmax    = float(dialog.extra["Shutoff Head Hmax (m)"].text())
        Qmax    = float(dialog.extra["Runout Flow Qmax (m³/s)"].text())
        eta_bep = float(dialog.extra["Best Efficiency"].text())
    except (ValueError, KeyError):
        QMessageBox.warning(dialog, "Plot H(Q)",
            "Invalid numeric values in the Hydraulics tab fields.")
        return
    if not (Qn > 0 and Hn > 0 and Hmax > 0 and Qmax > 0 and eta_bep > 0):
        QMessageBox.warning(dialog, "Plot H(Q)", "All values must be positive.")
        return

    a0 = Hmax
    A = np.array([[Qn, Qn ** 2], [Qmax, Qmax ** 2]])
    b = np.array([Hn - Hmax, -Hmax])
    try:
        a1, a2 = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        QMessageBox.warning(dialog, "Plot H(Q)",
            "Qn and Qmax are too close: ill-conditioned system.")
        return

    # ── dominio: un po' oltre Qmax per vedere dove va a finire ──
    Q_max_plot = max(Qmax, Qn) * 1.15
    Q_arr = np.linspace(0.0, Q_max_plot, 300)
    H_arr = a0 + a1 * Q_arr + a2 * Q_arr ** 2

    # ── eff(Q) a α=1, stessa formula/clip di _pumpsimp_eff_torque ──
    EFF_FLOOR_FRAC = 0.05
    eff_floor = EFF_FLOOR_FRAC * eta_bep
    eff_arr = eta_bep * (1.0 - ((Q_arr - Qn) / Qn) ** 2)
    eff_arr = np.clip(eff_arr, eff_floor, eta_bep)

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"PumpSimp #{dialog.node.node_id} — H(Q) / eff(Q) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 1000))
    lay = QVBoxLayout(dlg)

    # ── plot H(Q) ────────────────────────────────────────────
    plot_h = pg.PlotWidget()
    _style_plot(plot_h, "Q", "m³/s", "H", "m")
    legend_h = _add_legend(plot_h, "bottom-left")

    plot_h.plot(Q_arr, H_arr, pen=pg.mkPen("#2980b9", width=2), name="H(Q)")

    # ── i 3 punti che definiscono il fit ────────────────────
    plot_h.plot([0.0, Qn, Qmax], [Hmax, Hn, 0.0],
              pen=None, symbol="o", symbolSize=10,
              symbolBrush="#e74c3c", symbolPen="#ffffff",
              name="fit points")

    # ── vertice (se cade nel range visibile e a2 ≠ 0) ───────
    if abs(a2) > 1e-12:
        Qstar = -a1 / (2 * a2)
        if 0.0 <= Qstar <= Q_max_plot:
            Hstar = a0 + a1 * Qstar + a2 * Qstar ** 2
            plot_h.plot([Qstar], [Hstar],
                      pen=None, symbol="x", symbolSize=14,
                      symbolBrush="#e67e22", symbolPen="#e67e22",
                      name=f"vertex Q*={Qstar:.4f} m³/s")

    # ── Y-range con margine esplicito in alto: spazio garantito per
    # il warning, che non deve mai sovrapporsi alla curva ───────
    H_min = float(np.min(H_arr))
    H_max = float(np.max(H_arr))
    H_span = max(H_max - H_min, 1e-6)
    y_top    = H_max + 0.30 * H_span
    y_bottom = H_min - 0.08 * H_span
    plot_h.setYRange(y_bottom, y_top, padding=0)

    if a1 > 0:
        warn = pg.TextItem(
            text="⚠ a1>0: hump near Q=0 (unstable low-flow region)",
            color="#c0392b", anchor=(0, 0.5))
        warn.setFont(QFont("Monospace", 9))
        # posizione in coordinate DATI (Q, H), dentro il margine libero
        # appena creato sopra il picco della curva — mai sovrapposto
        warn.setPos(0.03 * Q_max_plot, H_max + 0.15 * H_span)
        plot_h.addItem(warn)

    lay.addWidget(plot_h, stretch=3)

    # ── plot eff(Q) ──────────────────────────────────────────
    plot_eff = pg.PlotWidget()
    _style_plot(plot_eff, "Q", "m³/s", "eff", "-")
    plot_eff.setXLink(plot_h)   # zoom/pan sincronizzati sull'asse Q
    legend_eff = _add_legend(plot_eff, "top-left")

    plot_eff.plot(Q_arr, eff_arr, pen=pg.mkPen("#27AE60", width=2), name="eff(Q)")
    plot_eff.plot([Qn], [eta_bep],
              pen=None, symbol="o", symbolSize=10,
              symbolBrush="#e74c3c", symbolPen="#ffffff",
              name="BEP")

    # margine in alto anche qui, per staccare la legenda dal picco
    eff_span = max(eta_bep - eff_floor, 1e-6)
    plot_eff.setYRange(eff_floor - 0.05 * eff_span, eta_bep + 0.30 * eff_span, padding=0)

    lay.addWidget(plot_eff, stretch=2)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_valve_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima Valve: due pyqtgraph impilati MA con domini x diversi (non
    linkati) — non è lo schema H(Q)/eff(Q) di PumpSimp, dove le due curve
    condividono la stessa variabile indipendente.

    y(t): apertura nel tempo. Riusa valve_opening() da common_methods.py
    per le stroking law "linear"/"power"/"sigmoid" (stesso codice della
    simulazione), oppure interpola dalla StrokeLawTable live
    (dialog.stroke.read_stroke_law()) se stroke_law == "stroking law:
    table" — stesso np.interp() usato in sim_worker.py._apply_valve_bc
    (con lo stesso clamp agli estremi).

    Kv(y) / Cv(y): la caratteristica della valvola, funzione della sola
    apertura y — NON del tempo (y(t) è solo il "percorso" che la valvola
    segue sopra questa curva). Quale delle due dipende dal campo
    "Cv_poly" (tab Hydraulics): se non vuoto → modalità Cv, altrimenti Kv
    classica — stessa logica di sim_worker.py._apply_valve_bc, che legge
    node.properties.get("Cv_poly", "").strip(). Qui lo leggiamo da
    dialog.extra["Cv_poly"] (valore live, non ancora salvato), coerente
    con tutti gli altri campi di questa funzione.

        Kv(y) = Kv / y^N                       (modalità Kv, default)
        Cv(y) = a1·y + a2·y² + a3·y³ + ...      (modalità Cv, se
                                                  Cv_poly non vuoto)

    La formula di Cv(y) è riprodotta qui identica a quella di
    sim_worker.py._apply_valve_bc (coefficienti in ordine crescente di
    grado, nessun termine costante — Cv(0)=0, valvola chiusa). Non è
    importata da lì perché sim_worker.py è un modulo pesante (QThread,
    QMainWindow, ecc.): riprodurla qui è più leggero, ma se la formula
    cambia in sim_worker.py va aggiornata anche qui.
    """
    try:
        y0       = float(dialog.extra["y(to) [-]"].text())
        y1       = float(dialog.extra["y(t1) [-]"].text())
        T_start  = float(dialog.extra["T_start [s]"].text())
        T_stroke = float(dialog.extra["T_stroke [s]"].text())
        N_exp    = float(dialog.extra["Exponent N [-]"].text())
        M_exp    = float(dialog.extra["Exponent M [-]"].text())
        Kv_base  = float(dialog.extra["Kv"].text())
    except (ValueError, KeyError):
        QMessageBox.warning(dialog, "Plot y(t) / Kv(y)",
            "Invalid numeric values in the Hydraulics / Stroking Law tab fields.")
        return

    law = dialog.stroke_law.currentText()

    # ── dominio temporale e y(t) ──────────────────────────────
    if law == "stroking law: table":
        try:
            t_wg, y_wg = dialog.stroke.read_stroke_law()
        except ValueError as e:
            QMessageBox.warning(dialog, "Plot y(t) / Kv(y)", str(e))
            return
        if not t_wg or not y_wg:
            QMessageBox.warning(dialog, "Plot y(t) / Kv(y)",
                "The stroking law table is empty.")
            return
        t_wg = np.array(t_wg, dtype=float)
        span = max(float(t_wg.max() - t_wg.min()), 1e-6)
        t_lo = float(t_wg.min()) - 0.15 * span
        t_hi = float(t_wg.max()) + 0.15 * span
        t_arr = np.linspace(t_lo, t_hi, 400)
        y_of_t = np.interp(t_arr, t_wg, y_wg)   # stesso clamp di sim_worker.py
        y_of_t = np.clip(y_of_t, 1e-6, None)
    else:
        if T_stroke <= 0:
            QMessageBox.warning(dialog, "Plot y(t) / Kv(y)",
                "T_stroke must be positive.")
            return
        t_lo = min(0.0, T_start - 0.15 * T_stroke)
        t_hi = T_start + T_stroke * 1.15
        t_arr = np.linspace(t_lo, t_hi, 400)
        y_of_t = np.array([valve_opening(t, T_start, T_stroke, y0, y1, law=law, M=M_exp)
                            for t in t_arr])

    # ── dominio proprio di y per la caratteristica Kv(y)/Cv(y): copre
    # l'intera corsa valvola [0,1], esteso se y0/y1 escono da quel range ──
    y_hi = max(1.0, y0, y1) * 1.05
    y_lo = 0.01
    y_dom = np.linspace(y_lo, y_hi, 300)

    # ── Kv(y) oppure Cv(y), stessa logica di sim_worker._apply_valve_bc ──
    cv_str = dialog.extra["Cv_poly"].text().strip() if "Cv_poly" in dialog.extra else ""
    if cv_str:
        try:
            coeffs    = [float(c) for c in cv_str.split(",")]
            coeffs_np = list(reversed(coeffs)) + [0.0]
            char_arr  = np.polyval(coeffs_np, y_dom)
        except ValueError:
            QMessageBox.warning(dialog, "Plot y(t) / Kv(y)",
                "Invalid Cv_poly coefficients (expected comma-separated numbers).")
            return
        mode_label, y_axis_label, y_axis_units = "Cv", "Cv", "-"
    else:
        if N_exp == 0:
            QMessageBox.warning(dialog, "Plot y(t) / Kv(y)", "Exponent N must not be 0.")
            return
        char_arr = Kv_base / y_dom ** N_exp
        mode_label, y_axis_label, y_axis_units = "Kv", "Kv", "-"

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"Valve #{dialog.node.node_id} — y(t) / {mode_label}(y) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 1000))
    lay = QVBoxLayout(dlg)

    # ── plot y(t) ────────────────────────────────────────────
    plot_y = pg.PlotWidget()
    _style_plot(plot_y, "t", "s", "y", "-")
    legend_y = _add_legend(plot_y, "bottom-left")
    plot_y.plot(t_arr, y_of_t, pen=pg.mkPen("#2980b9", width=2), name="y(t)")

    y_min, y_max = float(np.min(y_of_t)), float(np.max(y_of_t))
    y_span = max(y_max - y_min, 1e-6)
    plot_y.setYRange(y_min - 0.15 * y_span, y_max + 0.15 * y_span, padding=0)

    lay.addWidget(plot_y, stretch=1)

    # ── plot Kv(y)/Cv(y) — dominio y, indipendente dal tempo ──────
    plot_c = pg.PlotWidget()
    _style_plot(plot_c, "y", "-", y_axis_label, y_axis_units)
    legend_c = _add_legend(plot_c, "top-left")
    plot_c.plot(y_dom, char_arr, pen=pg.mkPen("#c0392b", width=2), name=f"{mode_label}(y)")

    # ── Y-range robusto: il ramo Kv/Cv può esplodere per y→0, non
    # lasciamo che pochi punti vicino alla chiusura schiaccino la
    # curva utile — range basato sul 95° percentile, non sul max ──
    finite = char_arr[np.isfinite(char_arr)]
    if finite.size:
        c_top = float(np.percentile(finite, 95)) * 1.3
        c_bottom = min(0.0, float(np.min(finite)))
        if c_top <= c_bottom:
            c_top = c_bottom + 1.0
        plot_c.setYRange(c_bottom, c_top, padding=0)

    lay.addWidget(plot_c, stretch=1)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_pump_suter_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima Pump (Suter): due plot impilati, domini diversi (non linkati).

    Nota nomenclatura: nel manuale utente queste curve si chiamano FH/FT,
    non WH/WB — qui sotto la UI (titolo finestra, assi, legenda) mostra
    "FH"/"FT". I nomi WH/WB restano solo internamente (variabili, i fogli
    "WH"/"WB" richiesti dentro pumpcurves.xlsx, la funzione suter_curves()
    in common_methods.py) perché sono l'API reale della simulazione — non
    vanno rinominati lì, solo in ciò che l'utente legge.

    Plot 1 — WH(θ) e WB(θ) sullo stesso grafico, θ ∈ [0°, 360°]. Stessa
    fonte dati della simulazione: suter_curves(Ns, file_path=
    "pumpcurves.xlsx") in common_methods.py — stessa chiamata di
    NodeItem.suter_curves_data in hydraulic_canvas_14.py (stesso
    file_path relativo, non risolto rispetto alla project folder: se
    "pumpcurves.xlsx" non è nella working directory, fallisce anche in
    simulazione, non solo qui). Il dominio θ riusa NodeItem.theta
    (np.linspace(0, 6.2832, 89)) — la stessa griglia su cui sim_worker.py
    costruisce gli interp1d di WH/WB, per restare coerenti con eventuali
    modifiche a quella proprietà.

    Convenzione Suter (Wylie & Streeter, offset +π — vedi
    sim_worker.py._apply_pump_bc):
        θ = π + atan2(v, α)     v = Q/Qn,  α = n/nn
        WH(θ) = h / (α² + v²)   h = Hp/Hn
    Con α>0 (rotazione diretta) e v>0 (portata diretta) — il pompaggio
    puro — atan2(v,α) ∈ (0, π/2)  →  θ ∈ (π, 3π/2) = (180°, 270°).
    Evidenziata come fascia sul plot 1.

    Plot 2 — H(Q) ricostruita SOLO in quella fascia, a velocità nominale
    (α=1, cioè n=nn): con α=1, v = tan(θ-π), quindi
        Q(θ) = v·Qn = tan(θ-π)·Qn
        H(θ) = Hn·WH(θ)·(1+v²)
    per θ da 180° (v=0, Q=0 → prevalenza a valvola chiusa) fino al primo
    tra: H(θ)=0 (portata di fuga naturale della curva) oppure un tetto
    cautelativo Q = 3·Qn (v=3 → θ=π+atan(3)≈251.6°, resta comunque
    dentro la fascia, mai vicino all'asintoto θ→270°). Stessa identica
    forma della curva H(Q) che la simulazione userebbe a piena velocità.
    """
    try:
        Ns = float(dialog.extra["Specific speed Ns"].text())
        Qn = float(dialog.extra["Rated Flow (m³/s)"].text())
        Hn = float(dialog.extra["Rated Head (m)"].text())
    except (ValueError, KeyError):
        QMessageBox.warning(dialog, "Plot FH/FT",
            "Invalid numeric values in the Hydraulics tab fields.")
        return
    if not (Qn > 0 and Hn > 0):
        QMessageBox.warning(dialog, "Plot FH/FT",
            "Rated Flow and Rated Head must be positive.")
        return

    try:
        WH_list, WB_list = suter_curves(Ns, file_path="pumpcurves.xlsx")
    except Exception as exc:
        QMessageBox.warning(dialog, "Plot FH/FT",
            f"Could not load the Suter curves ({exc}).\n"
            "Check that pumpcurves.xlsx exists (working directory) with "
            "sheets literally named \"WH\" and \"WB\" (shown as FH/FT in "
            "the user manual).")
        return

    theta_arr = np.array(dialog.node.theta, dtype=float)
    WH_arr = np.array(WH_list, dtype=float)
    WB_arr = np.array(WB_list, dtype=float)
    if theta_arr.size != WH_arr.size or theta_arr.size != WB_arr.size:
        QMessageBox.warning(dialog, "Plot FH/FT",
            "FH/FT curve size does not match the θ grid — check pumpcurves.xlsx.")
        return

    theta_deg = np.degrees(theta_arr)

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"Pump #{dialog.node.node_id} — FH/FT(θ) / H(Q) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 1000))
    lay = QVBoxLayout(dlg)

    # ── plot 1: WH(θ) e WB(θ) sullo stesso grafico ──────────
    plot_top = pg.PlotWidget()
    _style_plot(plot_top, "θ", "deg", "FH , FT", "-")
    legend_top = _add_legend(plot_top, "bottom-left")

    # fascia di pompaggio puro: θ ∈ [180°, 270°]
    band = pg.LinearRegionItem(values=(180.0, 270.0), movable=False,
                                brush=pg.mkBrush(46, 204, 113, 40),
                                pen=pg.mkPen(46, 204, 113, 120))
    band.setZValue(-10)
    plot_top.addItem(band)

    plot_top.plot(theta_deg, WH_arr, pen=pg.mkPen("#2980b9", width=2), name="FH(θ)")
    plot_top.plot(theta_deg, WB_arr, pen=pg.mkPen("#c0392b", width=2), name="FT(θ)")

    all_vals = np.concatenate([WH_arr, WB_arr])
    v_min, v_max = float(np.min(all_vals)), float(np.max(all_vals))
    v_span = max(v_max - v_min, 1e-6)
    plot_top.setYRange(v_min - 0.15 * v_span, v_max + 0.15 * v_span, padding=0)

    lay.addWidget(plot_top, stretch=1)

    # ── H(Q) nella sola fascia di pompaggio puro, α=1 ───────
    Q_cap = 3.0 * Qn   # tetto cautelativo, ben lontano dall'asintoto a 270°
    theta_lo = math.pi
    theta_hi = math.pi + math.atan2(Q_cap / Qn, 1.0)
    theta_fine = np.linspace(theta_lo, theta_hi, 300)
    WH_fine = np.interp(theta_fine, theta_arr, WH_arr)
    v_fine = np.tan(theta_fine - math.pi)
    H_fine = Hn * WH_fine * (1.0 + v_fine ** 2)
    Q_fine = v_fine * Qn

    if H_fine[0] <= 0.0:
        QMessageBox.warning(dialog, "Plot H(Q)",
            "Shutoff head (θ=180°, Q=0) is ≤ 0 for this Ns — "
            "cannot reconstruct a pumping-zone H(Q) curve.")
        return

    # tronca al primo H(θ) ≤ 0 (portata di fuga), con crossing interpolato
    below = np.where(H_fine <= 0.0)[0]
    if below.size:
        i = below[0]
        H0, H1 = H_fine[i - 1], H_fine[i]
        frac = H0 / (H0 - H1)
        Q_zero = Q_fine[i - 1] + frac * (Q_fine[i] - Q_fine[i - 1])
        Q_fine = np.append(Q_fine[:i], Q_zero)
        H_fine = np.append(H_fine[:i], 0.0)

    plot_bot = pg.PlotWidget()
    _style_plot(plot_bot, "Q", "m³/s", "H", "m")
    legend_bot = _add_legend(plot_bot, "bottom-left")
    plot_bot.plot(Q_fine, H_fine, pen=pg.mkPen("#27AE60", width=2),
                  name="H(Q) — pumping zone (θ∈[180°,270°], α=1)")
    plot_bot.plot([Qn], [Hn], pen=None, symbol="o", symbolSize=10,
                  symbolBrush="#e74c3c", symbolPen="#ffffff", name="rated point")

    H_bot = min(0.0, float(np.min(H_fine)))
    H_top = float(np.max(H_fine))
    H_span = max(H_top - H_bot, 1e-6)
    plot_bot.setYRange(H_bot - 0.05 * H_span, H_top + 0.20 * H_span, padding=0)

    lay.addWidget(plot_bot, stretch=1)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_turbine_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima Turbine: tre pyqtgraph impilati, domini diversi (non
    linkati) — stesso principio del Valve (y(t) vs Kv(y)) e della Pump
    (θ vs Q).

    Plot 1/2: fascio di curve Q11(N11) e T11(N11), una curva per ogni
    apertura y presente nel file hillchart — righe = y (indice), colonne
    = N11, celle = Q11/T11. Stessa lettura di NodeItem.turbine_curves_data
    in hydraulic_canvas_14.py (pd.read_excel su N11_Q11/N11_T11,
    index_col=0), ma qui prendiamo le tabelle grezze invece degli
    interpolatori 2D, perché vogliamo le curve riga per riga, non un
    valore puntuale.

    File e validazione: stesso combobox live dialog.hillchart (tab
    "General") e stessa validate_turbine_curve_file() usata in accept()
    — nessuna duplicazione della logica di controllo, solo del percorso
    di lettura.

    Plot 3: y(t) del wicket gate, dalla StrokeLawTable live
    (dialog.stroke, tab "Transient") — la Turbine non ha stroking law a
    formula come il Valve, solo tabella; i punti letti sono già la
    legge, li connetto con rette (l'interpolazione usata a runtime dal
    governor è anch'essa lineare a tratti — np.interp — quindi la
    spezzata disegnata è esattamente quella).

    Tante curve nel fascio → niente legenda per-curva oltre una soglia
    (affollerebbe il grafico): il colore va dal più chiaro (y minima)
    al più scuro (y massima), con un'annotazione testuale al posto della
    legenda.
    """
    if (not dialog.hillchart.isEnabled()
            or not dialog.hillchart.currentText()
            or dialog.hillchart.currentText() == "— no .xlsx file found —"):
        QMessageBox.warning(dialog, "Plot Q11/T11",
            "No Q11/T11 curve file selected.\n"
            "Add an .xlsx file with N11_Q11/N11_T11 sheets to the project folder.")
        return

    folder = dialog._project_folder()
    if not folder:
        QMessageBox.warning(dialog, "Plot Q11/T11",
            "Project has not been saved yet — no project folder to look up "
            "the hillchart file.")
        return

    curve_file = dialog.hillchart.currentText()
    full_path = os.path.join(folder, curve_file)

    errors = validate_turbine_curve_file(full_path)
    if errors:
        QMessageBox.warning(dialog, "Hillchart file",
            "The selected file is not valid:\n\n" + "\n".join(f"• {e}" for e in errors))
        return

    try:
        df_Q11 = pd.read_excel(full_path, sheet_name="N11_Q11", index_col=0)
        df_T11 = pd.read_excel(full_path, sheet_name="N11_T11", index_col=0)
    except Exception as exc:
        QMessageBox.warning(dialog, "Plot Q11/T11",
            f"Could not read the hillchart file ({exc}).")
        return

    y_axis   = df_Q11.index.values.astype(float)
    N11_axis = df_Q11.columns.values.astype(float)
    y_min, y_max = float(y_axis.min()), float(y_axis.max())
    y_span = max(y_max - y_min, 1e-9)
    show_legend = len(y_axis) <= 10   # oltre, il fascio diventa illeggibile con legenda

    def _gradient_rgb(low, high, t):
        return tuple(int(low[k] + (high[k] - low[k]) * t) for k in range(3))

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"Turbine #{dialog.node.node_id} — Q11/T11(N11) / y(t) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 1400))
    lay = QVBoxLayout(dlg)

    # ── plot 1: fascio Q11(N11), un colore per y (chiaro→scuro) ──
    plot_q = pg.PlotWidget()
    _style_plot(plot_q, "N11", "-", "Q11", "-")
    legend_q = _add_legend(plot_q, "bottom-left") if show_legend else None

    RGB_LOW, RGB_HIGH = (169, 204, 227), (21, 67, 96)   # blu chiaro → blu scuro
    Q_all_min, Q_all_max = float(df_Q11.values.min()), float(df_Q11.values.max())
    for i, y in enumerate(y_axis):
        t = (y - y_min) / y_span
        color = _gradient_rgb(RGB_LOW, RGB_HIGH, t)
        kwargs = {"name": f"y={y:g}"} if show_legend else {}
        plot_q.plot(N11_axis, df_Q11.iloc[i].values, pen=pg.mkPen(color, width=2), **kwargs)

    Q_span = max(Q_all_max - Q_all_min, 1e-9)
    plot_q.setYRange(Q_all_min - 0.08 * Q_span, Q_all_max + 0.25 * Q_span, padding=0)
    if not show_legend:
        note_q = pg.TextItem(text=f"y: {y_min:g} (light) → {y_max:g} (dark)",
                              color=_FG_DARK, anchor=(0, 0.5))
        note_q.setFont(QFont("Monospace", 9))
        note_q.setPos(float(N11_axis.min()), Q_all_max + 0.15 * Q_span)
        plot_q.addItem(note_q)

    lay.addWidget(plot_q, stretch=1)

    # ── plot 2: fascio T11(N11), stesso schema, gradiente rosso/arancio ──
    plot_t = pg.PlotWidget()
    _style_plot(plot_t, "N11", "-", "T11", "-")
    legend_t = _add_legend(plot_t, "bottom-left") if show_legend else None

    RGB_LOW_T, RGB_HIGH_T = (245, 203, 167), (146, 43, 33)   # arancio chiaro → rosso scuro
    T_all_min, T_all_max = float(df_T11.values.min()), float(df_T11.values.max())
    for i, y in enumerate(y_axis):
        t = (y - y_min) / y_span
        color = _gradient_rgb(RGB_LOW_T, RGB_HIGH_T, t)
        kwargs = {"name": f"y={y:g}"} if show_legend else {}
        plot_t.plot(N11_axis, df_T11.iloc[i].values, pen=pg.mkPen(color, width=2), **kwargs)

    T_span = max(T_all_max - T_all_min, 1e-9)
    plot_t.setYRange(T_all_min - 0.08 * T_span, T_all_max + 0.25 * T_span, padding=0)
    if not show_legend:
        note_t = pg.TextItem(text=f"y: {y_min:g} (light) → {y_max:g} (dark)",
                              color=_FG_DARK, anchor=(0, 0.5))
        note_t.setFont(QFont("Monospace", 9))
        note_t.setPos(float(N11_axis.min()), T_all_max + 0.15 * T_span)
        plot_t.addItem(note_t)

    lay.addWidget(plot_t, stretch=1)

    # ── plot 3: y(t) wicket gate, dalla StrokeLawTable live ─────
    try:
        t_wg, y_wg = dialog.stroke.read_stroke_law()
    except ValueError as e:
        QMessageBox.warning(dialog, "Plot y(t)", str(e))
        return
    if not t_wg or not y_wg:
        QMessageBox.warning(dialog, "Plot y(t)",
            "The wicket-gate stroking law table is empty.")
        return

    plot_y = pg.PlotWidget()
    _style_plot(plot_y, "t", "s", "y", "-")
    legend_y = _add_legend(plot_y, "bottom-left")
    plot_y.plot(t_wg, y_wg, pen=pg.mkPen("#27AE60", width=2),
                symbol="o", symbolSize=6, symbolBrush="#27AE60", symbolPen="#ffffff",
                name="y(t) — wicket gate")

    y_wg_arr = np.array(y_wg, dtype=float)
    yw_min, yw_max = float(y_wg_arr.min()), float(y_wg_arr.max())
    yw_span = max(yw_max - yw_min, 1e-6)
    plot_y.setYRange(yw_min - 0.15 * yw_span, yw_max + 0.15 * yw_span, padding=0)

    lay.addWidget(plot_y, stretch=1)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_prv_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima Kv(Δp) per PRV: i due rami "target" (senza slew rate) usati
    da _kv_target() in common_methods.py — stessa funzione richiamata da
    kv_relief() in sim_worker.py, riusata qui tale e quale (single source
    of truth: se la curva cambia in common_methods.py, la preview la
    segue senza bisogno di toccare questo file).

    Δp = p - po (vedi sim_worker._apply_prv_bc_shunt/_terminal: `dp = p_bar
    - po`) — l'asse x è quindi la pressione al netto di po, non p assoluta.

    Entrambi i rami rampano IN SALITA dalla propria soglia:
        ramo apertura: 0 sotto p_set,   rampa fino a kv_max su [p_set, p_set+ramp_w]
        ramo chiusura: 0 sotto p_reseat, rampa fino a kv_max su [p_reseat, p_reseat+ramp_w]
    (non un rientro simmetrico attorno a p_reseat — la valvola, chiudendosi,
    riparte da 0 esattamente come in apertura, solo con soglia più bassa).

    Nota: questa è la curva statica "a regime" per ciascun ramo — non
    include lo slew rate (tau_open/tau_close), che è un comportamento nel
    tempo, non rappresentabile in un plot Kv(Δp). Anche lo stato realmente
    attraversato durante una simulazione dipende dalla storia (vedi
    update_state()), non solo dal Δp istantaneo: qui si mostrano i due rami
    "come se" la valvola fosse in apertura o in chiusura per ogni punto.
    """
    try:
        p_set    = float(dialog.extra["p_set [bar]"].text())
        blowdown = float(dialog.extra["blowdown [%]"].text())
        Kv_max   = float(dialog.extra["Kv_max [m³·s⁻¹·bar⁻½]"].text())
        ramp     = float(dialog.extra["ramp width [bar]"].text())
    except (ValueError, KeyError):
        QMessageBox.warning(dialog, "Plot Kv(Δp)",
            "Invalid numeric values in the Kv model tab fields.")
        return
    if not (p_set > 0 and Kv_max > 0):
        QMessageBox.warning(dialog, "Plot Kv(Δp)",
            "p_set and Kv_max must be positive.")
        return
    if ramp < 0:
        QMessageBox.warning(dialog, "Plot Kv(Δp)", "ramp width cannot be negative.")
        return
    if not (0.0 <= blowdown < 100.0):
        QMessageBox.warning(dialog, "Plot Kv(Δp)",
            "blowdown must be in [0, 100) %.")
        return

    p_reseat = p_set * (1.0 - blowdown / 100.0)

    # ── dominio: copre entrambe le rampe con un margine ──
    pad = max(ramp, 0.05 * p_set, 1e-3)
    dp_lo = p_reseat - pad
    dp_hi = p_set + ramp + pad
    dp_arr = np.linspace(dp_lo, dp_hi, 400)

    Kv_open  = np.array([_kv_target(dp, "opening", p_set, p_reseat, Kv_max, ramp)
                          for dp in dp_arr])
    Kv_close = np.array([_kv_target(dp, "closing", p_set, p_reseat, Kv_max, ramp)
                          for dp in dp_arr])

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"PRV #{dialog.node.node_id} — Kv(Δp) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 800), int(dialog.sf * 600))
    lay = QVBoxLayout(dlg)

    plot = pg.PlotWidget()
    _style_plot(plot, "Δp", "bar", "Kv", "m³·s⁻¹·bar⁻½")
    legend = _add_legend(plot, "bottom-left")

    plot.plot(dp_arr, Kv_open, pen=pg.mkPen("#2980b9", width=2),
              name=f"opening branch (p_set = {p_set:g} bar)")
    plot.plot(dp_arr, Kv_close, pen=pg.mkPen("#c0392b", width=2, style=Qt.DashLine),
              name=f"closing branch (p_reseat = {p_reseat:g} bar)")

    # marker sui due punti di soglia (inizio rampa, Kv=0)
    plot.plot([p_set], [0.0], pen=None, symbol="o", symbolSize=10,
              symbolBrush="#2980b9", symbolPen="#ffffff")
    plot.plot([p_reseat], [0.0], pen=None, symbol="o", symbolSize=10,
              symbolBrush="#c0392b", symbolPen="#ffffff")

    # ── Y-range con margine esplicito in alto, stesso pattern di PumpSimp ──
    y_top = Kv_max * 1.30
    y_bottom = -0.08 * Kv_max
    plot.setYRange(y_bottom, y_top, padding=0)

    if blowdown == 0.0:
        warn = pg.TextItem(
            text="⚠ blowdown = 0: opening and closing branch coincide (no hysteresis)",
            color="#c0392b", anchor=(0, 0.5))
        warn.setFont(QFont("Monospace", 9))
        warn.setPos(dp_lo + 0.03 * (dp_hi - dp_lo), Kv_max * 1.15)
        plot.addItem(warn)

    lay.addWidget(plot)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()


def _plot_tank_area_curve(dialog: "NodeDialog") -> None:
    """
    Anteprima A(z) per SurgeTank/AirTank.

    AirTank non ha mai la tabella A(z) (solo A_tank costante, vedi
    _defaults["AirTank"] in hydraulic_canvas_14.py — nessuna tab "A(z)").
    SurgeTank usa la tabella solo se A_tank (m²) == 0 nella tab "General"
    (altrimenti sezione costante). In entrambi i casi "a sezione costante"
    mostriamo solo un messaggio informativo — non serve un plot per una
    retta costante.

    In modalità tabella: invece della classica curva A vs z, disegna uno
    "stack" di ellissi orizzontali lungo z — una per riga della tabella.
    Diametro maggiore dell'ellisse = diametro equivalente della sezione
    circolare, D(z) = sqrt(4·A(z)/π); l'asse minore è D(z)·ASPECT (rapporto
    verticale/orizzontale costante, effetto prospettico "vista dall'alto").
    Ellissi molto trasparenti, colore in gradiente lungo z, più il profilo
    esterno del tank (inviluppo ±D(z)/2) sovrapposto come riferimento.

    Nota: le ellissi sono una resa stilizzata (non dati reali aggiuntivi:
    la sagoma vera del tank è già tutta nell'inviluppo ±D(z)/2, le ellissi
    servono solo a comunicare "sezione circolare vista di lato" invece di
    linee piatte).
    """
    node_type = dialog.node.node_type

    # ── AirTank: sempre sezione costante, nessuna tabella A(z) ──
    if node_type == "AirTank":
        try:
            A_tank = float(dialog.extra["A_tank (m²)"].text())
        except (ValueError, KeyError):
            QMessageBox.warning(dialog, "Plot A(z)",
                "Invalid numeric value for A_tank (m²).")
            return
        D_eq = math.sqrt(4.0 * A_tank / math.pi) if A_tank > 0 else 0.0
        QMessageBox.information(dialog, "Plot A(z)",
            f"AirTank: constant cross-section, A_tank = {A_tank:g} m² "
            f"(equivalent D = {D_eq:.3f} m). No A(z) table for this node type.")
        return

    # ── SurgeTank: costante se A_tank != 0, tabella se A_tank == 0 ──
    try:
        A_tank = float(dialog.extra["A_tank (m²)"].text())
    except (ValueError, KeyError):
        QMessageBox.warning(dialog, "Plot A(z)",
            "Invalid numeric value for A_tank (m²).")
        return

    if A_tank != 0.0:
        D_eq = math.sqrt(4.0 * A_tank / math.pi) if A_tank > 0 else 0.0
        QMessageBox.information(dialog, "Plot A(z)",
            f"SurgeTank: constant cross-section, A_tank = {A_tank:g} m² "
            f"(equivalent D = {D_eq:.3f} m). Set A_tank to 0 to use the "
            "A(z) table instead.")
        return

    # ── modalità tabella ──────────────────────────────────────
    try:
        z_list, A_list = dialog.area_table.read_area_law()
    except Exception:
        QMessageBox.warning(dialog, "Plot A(z)",
            "Could not read the A(z) table — check the entries in the A(z) tab.")
        return

    if not z_list or not A_list or len(z_list) != len(A_list):
        QMessageBox.warning(dialog, "Plot A(z)",
            "The A(z) table is empty or malformed. Add at least one (z, A) row.")
        return

    z_arr = np.array(z_list, dtype=float)
    A_arr = np.array(A_list, dtype=float)
    if np.any(A_arr < 0.0):
        QMessageBox.warning(dialog, "Plot A(z)", "A(z) values must be ≥ 0.")
        return

    order = np.argsort(z_arr)
    z_arr = z_arr[order]
    A_arr = A_arr[order]

    ASPECT = 0.4   # asse verticale / asse orizzontale, costante per ogni ellisse
    D_arr  = np.sqrt(4.0 * A_arr / math.pi)
    rx_arr = D_arr / 2.0
    ry_arr = rx_arr * ASPECT

    # ── finestra di anteprima ──────────────────────────────
    dlg = QDialog(dialog)
    dlg.setWindowTitle(f"{node_type} #{dialog.node.node_id} — A(z) preview")
    dlg.setWindowIcon(_svg_icon(_ICON_APP))
    dlg.resize(int(dialog.sf * 700), int(dialog.sf * 900))
    lay = QVBoxLayout(dlg)

    plot = pg.PlotWidget()
    _style_plot(plot, "D", "m", "z", "m")
    plot.setAspectLocked(False)

    # ── inviluppo esterno del tank: bordo destro e sinistro, ±D(z)/2 ──
    if len(z_arr) >= 2:
        plot.plot(rx_arr, z_arr, pen=pg.mkPen("#2c3e50", width=2))
        plot.plot(-rx_arr, z_arr, pen=pg.mkPen("#2c3e50", width=2))

    # ── gradiente colore lungo z: azzurro chiaro (basso) → blu scuro (alto) ──
    RGB_LOW  = (169, 204, 227)   # "#a9cce3"
    RGB_HIGH = (21, 67, 96)      # "#154360"
    z_min, z_max = float(z_arr.min()), float(z_arr.max())
    z_span = max(z_max - z_min, 1e-9)

    for zi, rx, ry in zip(z_arr, rx_arr, ry_arr):
        t = (zi - z_min) / z_span
        r = int(RGB_LOW[0] + (RGB_HIGH[0] - RGB_LOW[0]) * t)
        g = int(RGB_LOW[1] + (RGB_HIGH[1] - RGB_LOW[1]) * t)
        b = int(RGB_LOW[2] + (RGB_HIGH[2] - RGB_LOW[2]) * t)

        ellipse = QGraphicsEllipseItem(-rx, zi - ry, 2.0 * rx, 2.0 * ry)
        ellipse.setPen(QPen(Qt.NoPen))   # niente bordo per-ellisse: lo delimita
                                          # già l'inviluppo ±D(z)/2 sopra — un
                                          # QPen con width>0 qui verrebbe scalato
                                          # dalla trasformazione dati→pixel della
                                          # ViewBox (non è cosmetic), diventando
                                          # enorme e anisotropo sulle ellissi
                                          # piccole: è quello che si vedeva come
                                          # "doppia ellisse" a z=0.
        ellipse.setBrush(QBrush(QColor(r, g, b, 60)))   # alta trasparenza
        plot.addItem(ellipse)

    # ── range assi con margine, coerente col pattern degli altri plot ──
    x_max = float(np.max(rx_arr)) if len(rx_arr) else 1.0
    plot.setXRange(-x_max * 1.3, x_max * 1.3, padding=0)
    y_pad = max(z_span * 0.08, float(np.max(ry_arr)) * 1.3 if len(ry_arr) else 0.1)
    plot.setYRange(z_min - y_pad, z_max + y_pad, padding=0)

    lay.addWidget(plot)

    btn_close = QPushButton(" Close")
    btn_close.setFlat(True)
    btn_close.setIcon(_svg_icon(_ICON_CLOSE))
    btn_close.setIconSize(QSize(int(dialog.sf*32), int(dialog.sf*32)))
    btn_close.clicked.connect(dlg.accept)
    lay.addWidget(btn_close)

    dlg.exec()
