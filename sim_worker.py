# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

from dataclasses import dataclass
from common_methods import valve_opening, update_state, kv_relief, update_checkvalve_state
# ── CheckValve standalone (automa dinamico Thorley) — DISTINTO da
#    update_checkvalve_state (check integrata nella PumpSimp, che NON tocchiamo) ──
from common_methods import checkvalve_thorley_threshold, update_checkvalve_state_dyn
import sys
import os
import math

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsScene, QGraphicsView,
    QGraphicsItem, QGraphicsPixmapItem, QGraphicsLineItem,
    QGraphicsTextItem, QMenu, QDialog, QFormLayout,
    QLineEdit, QDialogButtonBox, QVBoxLayout, QSplitter,
    QSpinBox, QMessageBox, QToolBar, QLabel, QWidget,
    QPushButton, QHBoxLayout, QComboBox, QTableWidget,
    QTableWidgetItem, QRadioButton, QCheckBox, QFileDialog,
    QProgressBar, QGroupBox, QTextBrowser, QSizePolicy, QTextEdit)

from PySide6.QtCore import Qt, QPointF, QLineF, QRectF, Signal, QTimer, QSize, QByteArray, QThread, QObject

from PySide6.QtGui import (
    QPen, QBrush, QColor, QFont, QPainter, QFontMetrics,
    QPixmap, QIcon, QGuiApplication,
    # Qt6: QAction e' migrata da QtWidgets a QtGui.
    QAction)

from resources import _ICON_CLOSE, _ICON_RESUME, _ICON_PAUSE, _ICON_ACCEPT
from resources import _svg_icon, _ICON_STOP
import theme
from palette import PALETTE as P
# ── clip su X per l'automa CheckValve standalone (per-famiglia + cap Custom) ──
from resources import CHECK_VALVE_X_MAX, CHECK_VALVE_X_MAX_CUSTOM
from PySide6.QtSvg import QSvgRenderer

# PySide6: fissa esplicitamente il binding di pyqtgraph. Senza questo
# pyqtgraph fa auto-detect e potrebbe agganciarsi a un altro binding se
# presente nell'ambiente. Va impostato PRIMA dell'import di pyqtgraph.
import os as _os_pgcfg
_os_pgcfg.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
import pyqtgraph as pg
import time
import numpy as np

# ═══════════════════════════════════════════════════════════════
#  SimulationParams  — dataclass per i parametri di simulazione
# ═══════════════════════════════════════════════════════════════
from dataclasses import dataclass
from enum import Enum, auto

class SimMode(Enum):
    STABILIZATION = auto()   # pre-simulazione steady state
    TRANSIENT     = auto()   # simulazione transitorio

@dataclass
class SimulationParams:
    sim_time:       float   # durata simulazione [s]
    dt:             float   # timestep [s]
    sol_resolution: int     # salva ogni N steps
    density:        float   # densità fluido [kg/m³]
    gravity:        float   # accelerazione gravità [m/s²]
    p_amb:          float   # ambient pressure in bar. serve per casse di aria

# ═══════════════════════════════════════════════════════════════
#  Plot Key for Livegraph
# ═══════════════════════════════════════════════════════════════
NODE_PLOT_KEY = {
    "WaterTank": "H",
    "Junction":  "H",
    "SurgeTank": "H",
    "AirTank":   "H",
    "Valve":     "ΔHv",   # o "Q" — scegli tu
    "Pump":      "H",
    "Turbine":   "H",
    "PRV":       "H",
    "CheckValve": "Q",   # la CheckValve non ha "H"; Q è la traccia fisica del livegraph
    # NB: "PumpSimp" manca ancora qui (fallback su "H") — non è nel perimetro
    #     del nodo CheckValve standalone, lasciato com'era.
}

# ═══════════════════════════════════════════════════════════════
#  SimulationWorker  — gira su QThread separato
# ═══════════════════════════════════════════════════════════════
class SimulationWorker(QObject):

    progress      = Signal(int, int)    # (step_corrente, n_steps_totali)
    timestep_done = Signal(int, float)  # (step, t_corrente)
    log_message   = Signal(str)         # riga di log
    finished      = Signal()
    error         = Signal(str)
    # Non piu' usato: l'accettazione dello steady state passa da
    # SimulationDialog.steady_state_accepted (emesso nel thread GUI).
    # Lasciato dichiarato per non rompere eventuali connessioni esterne.
    stabilization_converged = Signal()
    stabilization_index = Signal(int, float)   # (step, eps_Q) — solo stabilization

    def __init__(self, pipes: list, nodes: list, params: SimulationParams, mode: SimMode):
        super().__init__()
        self.pipes  = pipes
        self.nodes  = nodes
        self.params = params
        self.mode = mode
        self._running = True
        self._paused  = False

    def run(self):
        if self.mode == SimMode.STABILIZATION:
            self._run_stabilization()
        elif self.mode == SimMode.TRANSIENT:
            self._run_transient()    
            
    # algoritmo MOC transitorio       
    def _run_transient(self):
        try:
            p = self.params

            # ── timing: _solve_pipe_moc fa internamente 2 mezzi-step ──
            # (nodi dispari a t+dt, poi nodi pari interni a t+2dt
            # appoggiandosi sui dispari appena calcolati). Quindi ogni
            # macro-step del loop fa avanzare il tempo fisico di 2*dt,
            # non di dt.
            n_steps = int(p.sim_time / p.dt)
            if n_steps % 2 != 0:
                n_steps -= 1          # forza pari: niente mezzo-step orfano
            n_macro_steps = n_steps // 2

            # sol_resolution è espresso in unità di dt (vincolato pari
            # dalla GUI):
            #   sol_resolution = 2  →  salva ogni macro-step (2*dt)
            #   sol_resolution = 4  →  salva ogni 2 macro-step
            save_every = max(1, p.sol_resolution // 2)
            n_saved    = math.ceil(n_macro_steps / save_every)

            self.log_message.emit(
                f"▶ Transient started  |  T={p.sim_time}s  "
                f"dt={p.dt}s  macro_steps={n_macro_steps}  "
                f"(physical step 2*dt={2*p.dt}s)  save_every={save_every}  "
                f"n_saved={n_saved}")

            # ── inizializzazione da steady state ──────────────────────
            # I pipes partono da H_steady e Q_steady (snapshot_steady_state già fatto)
            for pipe in self.pipes:
                pipe.H[:] = pipe.H_steady
                pipe.Q[:] = pipe.Q_steady
                pipe.H0[:] = pipe.H
                pipe.Q0[:] = pipe.Q
                pipe.init_envelope()

            for macro_step in range(n_macro_steps):

                # ── pausa / stop ──────────────────────────────────────
                while self._paused and self._running:
                    QThread.msleep(100)
                if not self._running:
                    self.log_message.emit("⏹ Transient stopped.")
                    break

                # ── 1. MOC sui nodi interni di ogni pipe ──────────────
                # Una sola chiamata per macro-step: internamente calcola
                # prima i nodi dispari (a t+dt), poi i nodi pari interni
                # (a t+2dt) appoggiandosi sui dispari appena calcolati.
                for pipe in self.pipes:
                     self._solve_pipe_moc(pipe, p.dt)
             
                t = (macro_step + 1) * 2 * p.dt

                # ── 2. BC dai Tank (MOC) ──────────────────────────────
                self._apply_tank_bc_moc(debug_step=macro_step)

                # ── 3. BC dalle Junction (MOC) ────────────────────────
                self._apply_junction_bc(debug_step=macro_step)
                
                # ── 3b. BC dai Surge Tank (MOC) ───────────────────────
                self._apply_surgetank_bc_moc(debug_step=macro_step)
                
                # ── 3c. BC dai air Tank (MOC) ───────────────────────
                self._apply_airtank_bc_moc(debug_step=macro_step)                

                # ── 4. BC dalle Valve (MOC) ───────────────────────────
                self._apply_valve_bc(t=t, debug_step=macro_step)

                # ── 5. BC dalle Pump (MOC) ────────────────────────────
                self._apply_pump_bc_moc(t=t, debug_step=macro_step)
                #
                # Come _apply_pump_bc() ma con alpha = n(t)/nn variabile.
                # Il passo di integrazione del rotore è 2*dt (il Δt del
                # macro-step), NON dt:
                #     J * dω/dt = T_idraulica(t) - T_resistente(t)
                #     ω(t+2dt) = ω(t) + (2*dt)/J * (T_idraulica - T_resistente)
                #     n(t+2dt) = ω(t+2dt) * 60 / (2π)
                # T_idraulica da WB, T_resistente da legge di shutdown/startup.

                # ── 5b. BC dalle PumpSimp (MOC) ───────────────────────
                self._apply_pumpsimp_bc_moc(t=t, debug_step=macro_step)
                
                # ── 6. BC dalle Turbine (MOC) ────────────────────
                self._apply_turbine_bc_moc(t=t, debug_step=macro_step)

                # ── 7. BC dalle Relief_Valves (MOC) ────────────────────
                self._apply_prv_bc(t=t, debug_step=macro_step)

                # ── 7c. BC dalle CheckValve standalone (MOC + automa) ──
                # Coerente con l'ordine delle altre BC. Il passo fisico è
                # 2*dt (macro-step): la secante campiona a 2*dt, l'inversione
                # è risolta a granularità 2*dt (overshoot discreto atteso).
                self._apply_checkvalve_bc_moc(t=t, debug_step=macro_step)

                # ── 7b. aggiorna inviluppo spaziale H_env_max/H_env_min ──
                # una volta per macro-step, qui: a questo punto pipe.H
                # contiene già sia i nodi dispari (veri a t+dt, scritti da
                # _solve_pipe_moc e mai più toccati in questo macro-step)
                # sia i nodi pari+estremi (veri a t+2dt, appena scritti
                # dalle BC sopra) — un solo update cattura entrambi.
                for pipe in self.pipes:
                    pipe.update_envelope()
                
                # ── 8. transfer H→H0, Q→Q0 ───────────────────────────
                #eps_Q = 0.0                
                for pipe in self.pipes:
                    #eps_Q += abs(pipe.Q[0] - pipe.Q0[0])   # ← valore assoluto, vedi nota sotto
                    pipe.H0[:] = pipe.H
                    pipe.Q0[:] = pipe.Q

                # ── 9. salva history ogni save_every macro-step ────────
                if macro_step % save_every == 0:
                    idx = macro_step // save_every
                    
                    if idx < n_saved:
                        for pipe in self.pipes:
                            pipe.Q_history[idx, 0] = pipe.Q[0]
                            pipe.Q_history[idx, 1] = pipe.Q[pipe.N - 1]
                            pipe.H_history[idx, 0] = pipe.H[0]
                            pipe.H_history[idx, 1] = pipe.H[pipe.N - 1]
                            pipe.H_snapshots[idx, :] = pipe.H.copy()   # .copy() obbligatorio
                            
                        for node in self.nodes:
                            if node.node_type == "Pump":
                                node.state["Q"][idx]      = node._Q_current
                                node.state["H"][idx]      = node._Hp_current
                                node.state["Torque"][idx] = node._torque_current
                                node.state["N_rpm"][idx]  = node._Nrpm_current

                            elif node.node_type == "PumpSimp":
                                node.state["Q"][idx]      = node._Q_current
                                node.state["H"][idx]      = node._Hp_current
                                node.state["Torque"][idx] = node._torque_current
                                node.state["N_rpm"][idx]  = node._Nrpm_current
                                
                            elif node.node_type == "Valve":
                                node.state["Q"][idx]      = node._Q_current
                                node.state["ΔHv"][idx]    = node._dH_current
                                node.state["k"][idx]      = node._k_current
                                node.state["y(t)"][idx]   = node._yt_current
                                
                            elif node.node_type == "SurgeTank":
                                node.state["H"][idx]  = node._H_current
                                node.state["Z"][idx]  = node._Z_current
                                node.state["Qp"][idx] = node._Qp_current
                                
                            elif node.node_type == "AirTank":
                                node.state["H"][idx]  = node._H_current
                                node.state["Z"][idx]  = node._Z_current
                                node.state["Qp"][idx] = node._Qp_current
                                node.state["V"][idx]  = node._V_current
                                node.state["p"][idx]  = node._p_current
                                
                            elif node.node_type == "Turbine":
                                node.state["Q"][idx]      = node._Q_current
                                node.state["H"][idx]      = node._Ht_current
                                node.state["Torque"][idx] = node._torque_current
                                node.state["N_rpm"][idx]  = node._Nrpm_current 
                                node.state["y(t)"][idx]   = node._y_current
                            
                            elif node.node_type == "PRV":
                                node.state["Q"][idx]   = node._Q_current
                                node.state["H"][idx]   = node._H_current
                                node.state["Kv"][idx]  = node._Kv_current
                                node.state["p"][idx]   = node._p_current

                            elif node.node_type == "CheckValve":
                                # "state" e "clipped" sono ORTOGONALI (handoff
                                # §2.8 NB): stato binario aperta/chiusa da una
                                # parte, dentro/oltre-clip dall'altra. Tenuti
                                # separati e ricomposti al plot in 1/0/−1 se
                                # serve (−1 = oltre clip), senza sovrascrivere
                                # l'informazione di apertura.
                                node.state["Q"][idx]     = node._Q_current
                                node.state["ΔH"][idx]    = node._dH_current
                                node.state["state"][idx] = (
                                    1.0 if getattr(node, "_checkvalve_state", "open") == "open"
                                    else 0.0)
                                node.state["clipped"][idx] = (
                                    1.0 if getattr(node, "_cv_clipped", False) else 0.0)

                        self.log_message.emit(
                            f"  macro_step {macro_step:>6} / {n_macro_steps}   t = {t:.4f} s")
                        self.progress.emit(macro_step + 1, n_macro_steps)
                        self.timestep_done.emit(idx, t)
                        time.sleep(0)
                # NOTA: qui c'era un secondo emit incondizionato di
                # timestep_done(macro_step, t) — BUG: _on_timestep_done_node/
                # _on_timestep_done_pipe interpretano il primo argomento come
                # indice nell'array salvato (idx = macro_step // save_every,
                # lunghezza n_saved), non come contatore di macro-step. Con
                # save_every > 1, macro_step cresce più in fretta di idx e
                # per gran parte della simulazione l'indice passato era o
                # fuori range (nessun effetto) o puntava a celle di
                # node.state[...]/H_history non ancora scritte (restavano a
                # 0 dall'init) → il livegraph mostrava H≈0 quasi ovunque.
                # Il progress bar invece va bene aggiornato ogni macro_step
                # (non ha semantica di indice salvato), quindi resta qui.
                self.progress.emit(macro_step + 1, n_macro_steps)
                time.sleep(0)
            else:
                self.log_message.emit("✅ Transient complete.")

        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()
            
            
    # algoritmo colonna rigida
    def _run_stabilization(self):
        """
        Orchestratore: fino a 2 pass di _run_stabilization_pass().

        Pass 1: ogni CheckValve è forzata "open" (vedi NodeItem.__init__),
        risolta come una valvola a Kv_open fisso. Se a fine pass una o più
        CheckValve risultano con Q < 0 (flusso a regime che sarebbe
        invertito se lasciate aperte — fisicamente impossibile per una
        check reale), quella soluzione è scartata: si forza
        _checkvalve_state = "closed" sui nodi coinvolti e si rifà un
        secondo pass intero.

        Pass 2 (solo se serve): le CheckValve forzate "closed" impongono
        Q=0 — a quel punto la rete si stabilizza sempre in modo
        autoconsistente (nessuna ulteriore transizione possibile), quindi
        bastano al massimo 2 pass, non serve un loop illimitato.

        error/finished vengono emessi una sola volta qui, non dentro
        ai singoli pass — altrimenti la GUI vedrebbe "finished" a metà
        se scatta il secondo pass.
        """
        try:
            checkvalve_nodes = [n for n in self.nodes if n.node_type == "CheckValve"]
            max_passes = 2 if checkvalve_nodes else 1

            for pass_idx in range(max_passes):
                if pass_idx > 0:
                    self.log_message.emit(
                        "↺ Re-running stabilization: at least one check valve "
                        "converged with reverse flow while assumed open — "
                        "forcing it closed and restarting the pass.")

                ok = self._run_stabilization_pass()
                if not ok or not self._running:
                    return   # errore già emesso, o interruzione utente

                need_second_pass = False
                for node in checkvalve_nodes:
                    Q_final = getattr(node, "_Q_current", None)
                    if node._checkvalve_state == "open" and Q_final is not None and Q_final < 0.0:
                        node._checkvalve_state = "closed"
                        need_second_pass = True
                        self.log_message.emit(
                            f"  [INFO] CheckValve #{node.node_id}: steady flow would be "
                            f"reversed ({Q_final:.5f} m³/s) if left open — "
                            "forcing closed for a second stabilization pass.")

                if not need_second_pass:
                    break

            # ── diagnostica: check "open" a fine stabilization ma sotto u_o? ──
            # Non cambia _checkvalve_state (l'automa resta binario, nessuno
            # stato "parzialmente aperta"): è solo un avviso che Kv_open e,
            # più avanti, la curva Thorley scalata su u_o partono dall'
            # assunzione di disco tutto aperto — sotto u_o è ottimistica.
            for node in checkvalve_nodes:
                if node._checkvalve_state != "open":
                    continue
                Q_final = getattr(node, "_Q_current", None)
                if Q_final is None:
                    continue
                try:
                    D_cv = float(node.properties.get("D [m]", "0.5"))
                    u_o  = float(node.properties.get("u_o [m/s]", "1.0"))
                except ValueError:
                    continue
                if D_cv <= 0:
                    continue
                A_cv = math.pi * D_cv ** 2 / 4.0
                v_steady = Q_final / A_cv
                if 0.0 <= v_steady < u_o:
                    self.log_message.emit(
                        f"  [WARN] CheckValve #{node.node_id}: steady velocity "
                        f"{v_steady:.4f} m/s is below u_o={u_o:.4f} m/s — the disc "
                        "may not be fully open at steady state. Kv_open and the "
                        "u_o-based dynamic curve scaling assume a fully-open disc; ")
                        #"results may be optimistic.")
        finally:
            self.finished.emit()

    def _run_stabilization_pass(self) -> bool:
        """
        Singolo pass di stabilization (colonna rigida). Non gestisce più
        error/finished direttamente — quello lo fa l'orchestratore
        _run_stabilization(), che può richiamare questo metodo una seconda
        volta se una CheckValve richiede un secondo pass a stato chiuso
        (vedi _run_stabilization).

        Ritorna True se il pass è arrivato in fondo senza eccezioni,
        False se un'eccezione è stata catturata (già emessa via self.error).
        """
        try:
            p      = self.params
            n_steps = int(p.sim_time / p.dt)
            self.log_message.emit(
                f"▶ Simulation started  |  T={p.sim_time}s  "
                f"dt={p.dt}s  steps={n_steps}")
            #for node in self.nodes:
            #    if node.node_type == "Valve":
            #        print(f"  Elevation (m)   : {node.properties.get('Elevation (m)',   '5.0')}")
            #        print(f"  stroke_law      : {node.properties.get('stroke_law',      'linear')}")
            for step in range(n_steps):
                # ── pausa ──────────────────────────────────────
                while self._paused and self._running:
                    QThread.msleep(100)

                if not self._running:
                    self.log_message.emit("⏹ Simulation interrupted.")
                    break

                t = step * p.dt

                # ── 1. colonna rigida ─────────────────────────────
                for pipe in self.pipes:
                    self._solve_pipe_rigid_column(pipe, p.dt)

                # ── 2. BC dai Tank ────────────────────────────────
                self._apply_tank_bc()
                
                # ── 3. BC dalle Junction ──────────────────────────
                self._apply_junction_bc(debug_step=step)
                
                # ── 3b. BC dai Surge Tank ──────────────────────────
                self._apply_surgetank_bc_stab(debug_step=step)

                # ── 3c. BC dai Air Tank ──────────────────────────
                self._apply_airtank_bc_stab(debug_step=step)

                # ── 4. BC dalle Valve ─────────────────────────────
                self._apply_valve_bc(debug_step=step)

                # ── 4b. BC dalle CheckValve (dedicata, non riusa _apply_valve_bc) ──
                self._apply_checkvalve_bc_stab(debug_step=step)                

                # ── 5. BC dalle Valve ─────────────────────────────
                self._apply_pump_bc(debug_step=step)   

                # ── 5b. BC dalle PumpSimp ─────────────────────────
                self._apply_pumpsimp_bc(debug_step=step)
                
                # ── 6. BC dalle Turbine ──────────────────────────
                self._apply_turbine_bc(debug_step=step)
                
                # ── 7. BC dalle prv ──────────────────────────────
                self._apply_prv_bc(t=0.0, debug_step=step)
            
                # ── 8. transfer H→H0, Q→Q0 ────────────────────────
                eps_Q = 0.0
                for pipe in self.pipes:
                    eps_Q += abs(pipe.Q[0] - pipe.Q0[0])   # ← valore assoluto, vedi nota sotto
                    pipe.H0[:] = pipe.H
                    pipe.Q0[:] = pipe.Q  
                eps_Q = max(eps_Q, 1e-300)                           
                #time.sleep(0.0005)

                # salva soluzione ogni sol_resolution steps
                
                if step % p.sol_resolution == 0:
                    idx = step // p.sol_resolution
                    for pipe in self.pipes:                    
                        pipe.Q_history[idx, 0] = pipe.Q[0]
                        pipe.Q_history[idx, 1] = pipe.Q[pipe.N - 1]
                        pipe.H_history[idx, 0] = pipe.H[0]
                        pipe.H_history[idx, 1] = pipe.H[pipe.N - 1]
                    self.stabilization_index.emit(step, eps_Q)    
                    for node in self.nodes:
                        if node.node_type == "Pump":
                            node.state["Q"][idx]      = node._Q_current
                            node.state["H"][idx]      = node._Hp_current
                            node.state["Torque"][idx] = node._torque_current
                            node.state["N_rpm"][idx]  = node._Nrpm_current

                        elif node.node_type == "PumpSimp":
                            node.state["Q"][idx]      = node._Q_current
                            node.state["H"][idx]      = node._Hp_current
                            node.state["Torque"][idx] = node._torque_current
                            node.state["N_rpm"][idx]  = node._Nrpm_current
                            
                        elif node.node_type == "Valve":
                            node.state["Q"][idx]      = node._Q_current
                            node.state["ΔHv"][idx]    = node._dH_current
                            node.state["k"][idx]      = node._k_current
                            node.state["y(t)"][idx]   = node._yt_current
                            
                        elif node.node_type == "SurgeTank":
                            node.state["H"][idx]      = node._H_current
                            node.state["Z"][idx]      = node._Z_current
                            node.state["Qp"][idx]     = node._Qp_current

                        elif node.node_type == "AirTank":
                            node.state["H"][idx]  = node._H_current
                            node.state["Z"][idx]  = node._Z_current
                            node.state["Qp"][idx] = node._Qp_current
                            node.state["V"][idx]  = node._V_current
                            node.state["p"][idx]  = node._p_current
                            
                        elif node.node_type == "Turbine":
                            node.state["Q"][idx]      = node._Q_current
                            node.state["H"][idx]      = node._Ht_current
                            node.state["Torque"][idx] = node._torque_current
                            node.state["N_rpm"][idx]  = node._Nrpm_current 
                            node.state["y(t)"][idx]   = node._y_current

                        elif node.node_type == "PRV":
                            node.state["Q"][idx]   = node._Q_current
                            node.state["H"][idx]   = node._H_current
                            node.state["Kv"][idx]  = node._Kv_current
                            node.state["p"][idx]   = node._p_current

                        elif node.node_type == "CheckValve":
                            node.state["Q"][idx]     = node._Q_current
                            node.state["ΔH"][idx]    = node._dH_current
                            node.state["state"][idx] = (1.0 if node._checkvalve_state == "open" else 0.0)
                            
                    self.log_message.emit(
                        f"  step {step:>6} / {n_steps}   t = {t:.4f} s")

                self.progress.emit(step + 1, n_steps)
                self.timestep_done.emit(step, t)
                time.sleep(0)

            else:
                self.log_message.emit("✅ Stabilization complete.")

        except Exception as e:
            self.error.emit(str(e))
            return False
        return True


    # ── DISPATCHERS PER CAPIRE QUALE ALGORITMO DI PRV ────────────────────
    def _apply_prv_bc(self, t=0.0, debug_step=-1):
        for node in self.nodes:
            if node.node_type != "PRV":
                continue
            is_terminal = node.properties.get("Terminal valve", False)
            if is_terminal:
                self._apply_prv_bc_terminal(node, t, debug_step)
            else:
                self._apply_prv_bc_shunt(node, t, debug_step)

    
    # ── DISPATCHERS PER CAPIRE QUALE ALGORITMO DI TURBINA ────────────────────
    def _apply_turbine_bc(self, debug_step: int = -1):
        """
        Dispatcher Turbina per stabilization: N = costante sempre,
        nessun ramo alternativo — chiama direttamente _apply_turbine_bc_const.
        """
        for node in self.nodes:
            if node.node_type != "Turbine":
                continue
            self._apply_turbine_bc_const(node, t=0.0, debug_step=debug_step)


    def _apply_airtank_bc_stab(self, debug_step: int = -1):
        """
        AirTank in stabilization.
    
        A regime Qp = 0 → il nodo è algebricamente una Junction (stessa logica
        del SurgeTank stab): H_n dalle caratteristiche C+/C- dei pipe adiacenti.
        Da H_n si deriva lo stato di riferimento del gas (assoluto, in metri
        equivalenti), fissato per tutto il transitorio:
            Hacc  = H_n + Hb - Zo        (Zo fisso, property utente, mai aggiornato)
            CONST = Hacc * Vo**n_poly    (costante politropica di riferimento)
        """
        for node in self.nodes:
            if node.node_type != "AirTank":
                continue
    
            sum_inv_C = 0.0
            sum_HC    = 0.0
            HCP_list  = []
            HCM_list  = []
    
            for pipe in node.pipes_in:
                Q_prev = pipe.Q0[pipe.N - 2]
                H_prev = pipe.H0[pipe.N - 2]
                R_dx   = pipe.R * pipe.dx
                HCP = H_prev + pipe.C * Q_prev - R_dx * Q_prev * abs(Q_prev)
                HCP_list.append((pipe, HCP))
                sum_HC    += HCP / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
            for pipe in node.pipes_out:
                Q_prev = pipe.Q0[1]
                H_prev = pipe.H0[1]
                R_dx   = pipe.R * pipe.dx
                HCM = H_prev - pipe.C * Q_prev + R_dx * Q_prev * abs(Q_prev)
                HCM_list.append((pipe, HCM))
                sum_HC    += HCM / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
            if sum_inv_C <= 0:
                continue
    
            H_n = sum_HC / sum_inv_C   # Qp=0 → nessun termine esterno
    
            # ── aggiorna estremità pipe (Qp=0: stessa portata dentro/fuori) ──
            for pipe, HCP in HCP_list:
                pipe.Q[pipe.N - 1] = (HCP - H_n) / pipe.C
                pipe.H[pipe.N - 1] = H_n
            for pipe, HCM in HCM_list:
                pipe.Q[0] = (H_n - HCM) / pipe.C
                pipe.H[0] = H_n
    
            # ── properties utente ──────────────────────────────────────
            try:
                Zo     = float(node.properties.get("Initial Zo (m.asl)", "0.0"))
                Elev   = float(node.properties.get("Elevation (m)",      "0.0"))
                Vo     = float(node.properties.get("V_tank (m³)",        "1.0"))
                n_poly = float(node.properties.get("n_poly (-)",         "1.4"))
            except ValueError:
                raise ValueError(f"AirTank #{node.node_id}: non-numeric properties")
    
            if Zo < Elev:
                raise ValueError(
                    f"AirTank #{node.node_id}: Zo ({Zo}) < Elevation ({Elev}) — "
                    f"negative residual water column above the orifice.")
    
            # ── stato di riferimento del gas (assoluto, metri equivalenti) ──
            alpha = node.rho * node.g / 1e5     # bar/m, dinamico (era 0.0981 fisso)
            Hb    = node.po / alpha             # barometrica: bar → m
    
            Hacc = H_n + Hb - Zo
    
            if Hacc <= 0:
                raise ValueError(
                    f"AirTank #{node.node_id}: absolute gas pressure is not "
                    f"positive (Hacc={Hacc:.4f} m) — physically impossible condition.")
    
            CONST = Hacc * Vo ** n_poly
    
            # ── stato del nodo ──────────────────────────────────────────
            node._H_current   = H_n
            node._Z_current   = Zo            # a regime Z = Zo, per definizione
            node._Qp_current  = 0.0
            node._V_current   = Vo
            node._p_current   = Hacc * alpha  # bar — questo va nel plot
            node._Qup_current = HCP_list[0][0].Q[HCP_list[0][0].N - 1]  # guess fsolve, transitorio
    
            node._CONST = CONST   # costante politropica — persiste per tutto il transitorio
            node._Hb    = Hb      # barometrica in metri — riusata nel transitorio, non ricalcolata
    
            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] AirTank #{node.node_id}  H_n={H_n:.4f}  Zo={Zo:.4f}  "
                    f"Hb={Hb:.4f}  Hacc={Hacc:.4f}  Vo={Vo:.4f}  "
                    f"CONST={CONST:.6f}  p={node._p_current:.4f} bar")
 
                
    def _apply_airtank_bc_moc(self, debug_step: int = -1):
        """
        AirTank in transient (MoC), passo macro = 2*dt.
    
        Schema a 3 incognite accoppiate (Qp, H, z), risolte simultaneamente
        via fsolve — non predictor esplicito + corrector 1D come nel SurgeTank.
        z evolve liberamente dal valore iniziale Zo (fissato in stabilization
        dentro node._Z_current), mai ri-ancorato: Zo entra nel sistema solo
        come condizione iniziale al primo macro-step del transitorio.
    
        Equazioni (Qp = portata netta orifizio, H = carico al nodo,
        z = livello acqua nel vessel):
          f1) Qp - [(HCP - H)/AA - (H - HCM)/AB] = 0
                                                    caratteristiche C+/C-
          f2) (H + Hb - z - R_orif*Qp*|Qp|) * (V_old - Qp*dt2)**n_poly - CONST = 0
                                                    politropica + perdita orifizio
          f3) z - z_old - Qp*dt2/A_tank = 0
                                                    continuità livello
    
        R_orif = R_in se Qp_old > 0 altrimenti R_out (lag di un passo — evita
        di introdurre una non-linearità di segno sull'incognita stessa).
    
        CONST e Hb sono costanti fissate in _apply_airtank_bc_stab e non
        vengono mai ricalcolate qui.
        """
        from scipy.optimize import fsolve, fmin
    
        p   = self.params
        dt2 = 2.0 * p.dt
    
        for node in self.nodes:
            if node.node_type != "AirTank":
                continue
    
            pipe_up   = node.pipes_in[0]
            pipe_down = node.pipes_out[0]
    
            try:
                A_tank = float(node.properties.get("A_tank (m²)", "1.0"))
                n_poly = float(node.properties.get("n_poly (-)",  "1.4"))
            except ValueError:
                raise ValueError(f"AirTank #{node.node_id}: non-numeric properties")
    
            # ── 1. Qp_old ai nodi di confine (stato vecchio) ──────────────
            Q_up_old   = pipe_up.Q0[pipe_up.N - 1]
            Q_down_old = pipe_down.Q0[0]
            Qp_old     = Q_up_old - Q_down_old
    
            # ── 2. R in base al segno di Qp_old (lag di un passo) ─────────
            R_orif = node.R_in if Qp_old > 0 else node.R_out
    
            # ── 3. caratteristiche dai nodi interni (penultimo/secondo) ───
            Q_prev_up = pipe_up.Q0[pipe_up.N - 2]
            H_prev_up = pipe_up.H0[pipe_up.N - 2]
            R_dx_up   = pipe_up.R * pipe_up.dx
            HCP = H_prev_up + pipe_up.C * Q_prev_up - R_dx_up * Q_prev_up * abs(Q_prev_up)
            AA  = pipe_up.C
    
            Q_prev_down = pipe_down.Q0[1]
            H_prev_down = pipe_down.H0[1]
            R_dx_down   = pipe_down.R * pipe_down.dx
            HCM = H_prev_down - pipe_down.C * Q_prev_down + R_dx_down * Q_prev_down * abs(Q_prev_down)
            AB  = pipe_down.C
    
            # ── 4. stato precedente gas/livello, costanti da stabilization ─
            V_old = node._V_current
            z_old = node._Z_current
            CONST = node._CONST
            Hb    = node._Hb
    
            # ── 5. sistema accoppiato (Qp, H, z) ───────────────────────────
            def _equations(x, HCP=HCP, HCM=HCM, AA=AA, AB=AB, R=R_orif,
                           V_old=V_old, z_old=z_old, CONST=CONST, Hb=Hb,
                           n=n_poly, A_tank=A_tank, dt2=dt2):
                Qp, H, z = x
                f1 = Qp - ((HCP - H) / AA - (H - HCM) / AB)
                f2 = (H + Hb - z - R * Qp * abs(Qp)) * (V_old - Qp * dt2) ** n - CONST
                f3 = z - z_old - Qp * dt2 / A_tank
                return (f1, f2, f3)
    
            def _cost(x):
                f1, f2, f3 = _equations(x)
                return f1**2 + f2**2 + f3**2
    
            x0 = (Qp_old, node._H_current, z_old)
            x_warm            = fmin(_cost, x0, disp=False)
            x_sol, info, ier, msg = fsolve(_equations, x_warm, full_output=True)
    
            if ier != 1:
                self.log_message.emit(
                    f"⚠️  AirTank #{node.node_id}: fsolve did not converge "
                    f"(step={debug_step}) — {msg}")
    
            Qp_new, H_new, z_new = x_sol
    
            # ── 6. portate agli estremi pipe dalle caratteristiche ─────────
            Q_up_new   = (HCP - H_new) / AA
            Q_down_new = (H_new - HCM) / AB
    
            # ── 7. aggiorna volume gas ──────────────────────────────────────
            V_new = V_old - Qp_new * dt2
            if V_new <= 1e-6:
                self.log_message.emit(
                    f"⚠️  AirTank #{node.node_id}: gas volume nearly zero "
                    f"(V={V_new:.6f} m³) — vessel close to collapse.")
                V_new = max(V_new, 1e-6)
    
            # ── scrittura sui pipe ────────────────────────────────────────
            pipe_up.Q[pipe_up.N - 1]   = Q_up_new
            pipe_up.H[pipe_up.N - 1]   = H_new
            pipe_down.Q[0]             = Q_down_new
            pipe_down.H[0]             = H_new
    
            # ── stato del nodo ────────────────────────────────────────────
            alpha = node.rho * node.g / 1e5     # bar/m, dinamico
            node._Qp_current  = Qp_new
            node._H_current   = H_new
            node._Z_current   = z_new
            node._V_current   = V_new
            node._p_current   = (CONST / V_new**n_poly) * alpha   # bar, per il plot
            node._Qup_current = Q_up_new
    
            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] AirTank #{node.node_id}  Qp_old={Qp_old:.4f}  "
                    f"R={R_orif:.4f}  Qp_new={Qp_new:.4f}  H_new={H_new:.4f}  "
                    f"z_new={z_new:.4f}  V_new={V_new:.4f}  p={node._p_current:.4f} bar")

    # ── METODI PRV     ───────────────────────────────────────────────────────
    def _apply_prv_bc_shunt(self, node, t, debug_step=-1):
        """
        BC per PRV in configurazione shunt (pipe_in + pipe_out).
 
        Topologia: la linea principale attraversa il nodo PRV.
            pipe_in ──→ [PRV node] ──→ pipe_out    (portata principale)
                              ↓ Q_rv               (scarico PRV → atmosfera)
 
        Schema implicito analitico:
            H_P e Q_rv risolti simultaneamente dalla quadratica in
            u = sqrt(dp) = sqrt(α*(H_P - H_ref)):
 
                bilancio di massa:
                    (HCP - H_P)/AA - (H_P - HCM)/AB = Kv * u
                con:
                    H_P = H_ref + u²/α
                →  (S/α)·u² + Kv·u − (F − S·H_ref) = 0
 
            dove S = 1/AA + 1/AB,  F = HCP/AA + HCM/AB,
                 α = ρg/1e5 [bar/m],  H_ref = z_prv + po/α.
 
            Kv usato nella quadratica = kv_current (passo precedente,
            già filtrato da slew rate). Stato e kv_eff aggiornati dopo,
            salvati per il passo successivo.
        """
        # ── guard: topologia ──────────────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] PRV #{node.node_id}: invalid shunt topology "
                f"(pipes_in={len(node.pipes_in)}, "
                f"pipes_out={len(node.pipes_out)}), skip.")
            return
 
        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]
 
        # ── parametri valvola ─────────────────────────────────────
        try:
            p_set     = float(node.properties["p_set [bar]"])
            blowdown  = float(node.properties["blowdown [%]"])
            kv_max    = float(node.properties["Kv_max [m³·s⁻¹·bar⁻½]"])
            ramp_w    = float(node.properties["ramp width [bar]"])
            po        = float(node.properties["po [bar]"])
            z_prv     = float(node.properties.get("Elevation (m)", "0.0"))
            tau_open  = float(node.properties.get("τ rate open  [s]",  "0.0"))
            tau_close = float(node.properties.get("τ rate close  [s]", "0.0"))
            slew_active = bool(node.properties.get("Slew rate active", False))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] PRV #{node.node_id}: missing parameter ({e}), skip.")
            return
 
        p_reseat = p_set * (1.0 - blowdown / 100.0)
        rho      = self.params.density
        g        = self.params.gravity
 
        # dt effettivo per lo slew rate
        if self.mode == SimMode.STABILIZATION:
            dt_eff = self.params.dt
        else:
            dt_eff = 2.0 * self.params.dt
 
        # ── C+ da pipe_in (nodo interno N-2) ─────────────────────
        Q_prev_in = pipe_in.Q0[pipe_in.N - 2]
        H_prev_in = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_prev_in
               + pipe_in.C * Q_prev_in
               - R_dx_in   * Q_prev_in * abs(Q_prev_in))
        AA = pipe_in.C
 
        # ── C- da pipe_out (nodo interno 1) ──────────────────────
        Q_prev_out = pipe_out.Q0[1]
        H_prev_out = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_prev_out
               - pipe_out.C * Q_prev_out
               + R_dx_out   * Q_prev_out * abs(Q_prev_out))
        AB = pipe_out.C
 
        # ── Kv e stato dal passo precedente ──────────────────────
        kv_current = getattr(node, "_Kv_current", 0.0) or 0.0
        state      = node._prv_state
 
        # ── risoluzione implicita H_P / Q_rv ─────────────────────
        # costanti
        S      = 1.0 / AA + 1.0 / AB
        F      = HCP / AA + HCM / AB
        alpha  = rho * g / 1e5              # [bar/m]
        H_ref  = z_prv + po / alpha         # H_P dove dp = 0
 
        H_P_closed = F / S                  # H_P se PRV chiusa (Q_rv = 0)
 
        if kv_current <= 0.0 or H_P_closed <= H_ref:
            # valvola chiusa o pressione al nodo insufficiente ad aprirla
            H_P  = H_P_closed
            Q_rv = 0.0
        else:
            # quadratica in u = sqrt(α*(H_P - H_ref)) ≥ 0:
            #   (S/α)·u² + Kv·u − (F − S·H_ref) = 0
            a    = S / alpha
            b    = kv_current
            c    = -(F - S * H_ref)         # < 0 quando H_P_closed > H_ref
            disc = b * b - 4.0 * a * c
            u    = (-b + math.sqrt(max(disc, 0.0))) / (2.0 * a)
            u    = max(u, 0.0)
            H_P  = H_ref + u * u / alpha
            Q_rv = kv_current * u           # = Kv · sqrt(dp)
 
        # ── pressione al nodo e differenziale [bar] ───────────────
        p_bar = rho * g * (H_P - z_prv) / 1e5
        dp    = p_bar - po
 
        # ── aggiorna stato e Kv per il passo successivo ───────────
        state  = update_state(state, dp, kv_current, p_set, p_reseat, kv_max)
        kv_eff = kv_relief(dp, state, kv_current, dt_eff,
                           p_set, p_reseat, kv_max, ramp_w,
                           tau_open, tau_close,
                           slew_active=slew_active)
 
        # ── BC su pipe_in e pipe_out ──────────────────────────────
        Q_in  = (HCP - H_P) / AA
        Q_out = (H_P - HCM) / AB
 
        pipe_in.Q[pipe_in.N - 1] = Q_in
        pipe_in.H[pipe_in.N - 1] = H_P
        pipe_out.Q[0]             = Q_out
        pipe_out.H[0]             = H_P
 
        # ── aggiorna stato nodo ───────────────────────────────────
        node._prv_state  = state
        node._Q_current  = Q_rv       # portata di scarico PRV a questo step
        node._H_current  = H_P
        node._Kv_current = kv_eff     # Kv aggiornato, usato come kv_current al prossimo step
        node._p_current  = p_bar
 
        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] PRV #{node.node_id} (shunt)  t={t:.4f}  "
                f"state={state}  p={p_bar:.4f} bar  dp={dp:.4f} bar  "
                f"Kv={kv_eff:.6f}  Q_rv={Q_rv:.6f} m³/s  "
                f"H_P={H_P:.4f} m  Q_in={Q_in:.6f}  Q_out={Q_out:.6f}")


    def _apply_prv_bc_terminal(self, node, t, debug_step=-1):
        """
        BC per PRV in configurazione terminale (solo pipe_in, nessun pipe_out).
 
        Topologia: la PRV scarica direttamente in atmosfera (po).
            pipe_in ──→ [PRV node] ↓ Q_rv → atmosfera
 
        Tutta la portata al nodo è portata di scarico PRV:
            Q[N-1] = Q_rv
            H[N-1] = HCP − AA · Q_rv
 
        Schema implicito analitico:
            Dalla C+ e da Q_rv = Kv · sqrt(dp):
                H_P = HCP − AA · Kv · u   con u = sqrt(α·(H_P − H_ref))
            →  (1/α)·u² + AA·Kv·u − (HCP − H_ref) = 0
 
            Soluzione radice positiva:
                u = [−AA·Kv + sqrt((AA·Kv)² + 4·(HCP − H_ref)/α)] / (2/α)
 
            Caso PRV chiusa (Kv = 0 o HCP ≤ H_ref):
                Q_rv = 0,  H_P = HCP  (estremità chiusa, onda riflessa)
        """
        # ── guard: topologia ──────────────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 0:
            self.log_message.emit(
                f"  [WARN] PRV #{node.node_id}: invalid terminal topology "
                f"(pipes_in={len(node.pipes_in)}, "
                f"pipes_out={len(node.pipes_out)}), skip.")
            return
 
        pipe_in = node.pipes_in[0]
 
        # ── parametri valvola ─────────────────────────────────────
        try:
            p_set     = float(node.properties["p_set [bar]"])
            blowdown  = float(node.properties["blowdown [%]"])
            kv_max    = float(node.properties["Kv_max [m³·s⁻¹·bar⁻½]"])
            ramp_w    = float(node.properties["ramp width [bar]"])
            po        = float(node.properties["po [bar]"])
            z_prv     = float(node.properties.get("Elevation (m)", "0.0"))
            tau_open  = float(node.properties.get("τ rate open  [s]",  "0.0"))
            tau_close = float(node.properties.get("τ rate close  [s]", "0.0"))
            slew_active = bool(node.properties.get("Slew rate active", False))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] PRV #{node.node_id}: missing parameter ({e}), skip.")
            return
 
        p_reseat = p_set * (1.0 - blowdown / 100.0)
        rho      = self.params.density
        g        = self.params.gravity
 
        # dt effettivo per lo slew rate
        if self.mode == SimMode.STABILIZATION:
            dt_eff = self.params.dt
        else:
            dt_eff = 2.0 * self.params.dt
 
        # ── C+ da pipe_in (nodo interno N-2) ─────────────────────
        Q_prev_in = pipe_in.Q0[pipe_in.N - 2]
        H_prev_in = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_prev_in
               + pipe_in.C * Q_prev_in
               - R_dx_in   * Q_prev_in * abs(Q_prev_in))
        AA = pipe_in.C
 
        # ── Kv e stato dal passo precedente ──────────────────────
        kv_current = getattr(node, "_Kv_current", 0.0) or 0.0
        state      = node._prv_state
 
        # ── risoluzione implicita H_P / Q_rv ─────────────────────
        # costanti
        alpha = rho * g / 1e5              # [bar/m]
        H_ref = z_prv + po / alpha         # H_P dove dp = 0
 
        if kv_current <= 0.0 or HCP <= H_ref:
            # valvola chiusa: estremità cieca, onda riflessa
            H_P  = HCP
            Q_rv = 0.0
        else:
            # quadratica in u = sqrt(α·(H_P − H_ref)) ≥ 0:
            #   (1/α)·u² + AA·Kv·u − (HCP − H_ref) = 0
            a    = 1.0 / alpha
            b    = AA * kv_current
            c    = -(HCP - H_ref)          # < 0 quando HCP > H_ref
            disc = b * b - 4.0 * a * c
            u    = (-b + math.sqrt(max(disc, 0.0))) / (2.0 * a)
            u    = max(u, 0.0)
            H_P  = H_ref + u * u / alpha
            Q_rv = kv_current * u          # = Kv · sqrt(dp)
 
        # ── pressione al nodo e differenziale [bar] ───────────────
        p_bar = rho * g * (H_P - z_prv) / 1e5
        dp    = p_bar - po
 
        # ── aggiorna stato e Kv per il passo successivo ───────────
        state  = update_state(state, dp, kv_current, p_set, p_reseat, kv_max)
        kv_eff = kv_relief(dp, state, kv_current, dt_eff,
                           p_set, p_reseat, kv_max, ramp_w,
                           tau_open, tau_close,
                           slew_active=slew_active)
 
        # ── BC su pipe_in ─────────────────────────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_rv
        pipe_in.H[pipe_in.N - 1] = H_P
 
        # ── aggiorna stato nodo ───────────────────────────────────
        node._prv_state  = state
        node._Q_current  = Q_rv
        node._H_current  = H_P
        node._Kv_current = kv_eff
        node._p_current  = p_bar
 
        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] PRV #{node.node_id} (terminal)  t={t:.4f}  "
                f"state={state}  p={p_bar:.4f} bar  dp={dp:.4f} bar  "
                f"Kv={kv_eff:.6f}  Q_rv={Q_rv:.6f} m³/s  "
                f"H_P={H_P:.4f} m")

    # ── METODI TURBINA ───────────────────────────────────────────────────────

    def _apply_turbine_bc_moc(self, t, debug_step: int = -1):
        """
        Dispatcher Turbina per transient. t <= t_start → stesso ramo
        N=cost della stabilization (_apply_turbine_bc_const, riusata
        senza duplicazione). t > t_start → ramo dipendente da
        Transient Type, ancora da scrivere:
            "1" full load rejection — stroking law imposta dalle property
            "2" governor          — y incognita, risolta col sistema
        """
        for node in self.nodes:
            if node.node_type != "Turbine":
                continue
    
            t_start = float(node.properties.get("t start (s)", "0.0"))
            transient_type = node.properties.get("Transient Type", "")
    
            if t <= t_start:
                self._apply_turbine_bc_const(node, t, debug_step)
            elif transient_type.startswith("1"):
                self._apply_turbine_bc_shutdown(node, t, debug_step)
            elif transient_type.startswith("2"):
                self._apply_turbine_bc_governor(node, t, debug_step)

    #──────────────────────────────────────────────────────────────────────────

    def _apply_turbine_bc_governor(self, node, t: float, debug_step: int = -1):
        """
        Governor (t > t_start, Transient Type = "2 - Act_Governor"):
        y(t) è incognita, governata dall'equazione differenziale del
        governor. N(t) è calcolata esplicitamente dall'equazione delle
        masse rotanti con T_gen(t) come forzante esterna (rampa nota).
    
        Equazione differenziale del governor (in forma adimensionale):
            ÿ + [(Tg + (δ+σ)·Tr)/(Tg·Tr)]·ẏ + [σ/(Tg·Tr)]·y
                + [1/Tg]·ṅ + [1/(Tg·Tr)]·n = 0
    
        dove:
            y = (Y - Y0)/Y0    deviazione relativa apertura
            n = (N - N0)/N0    deviazione relativa velocità
            σ = bp             statismo permanente (property "bp")
            δ = Td             statismo temporaneo (property "Td")
            Tg                 tempo servo (property "Tg")
            Tr                 tempo reset dashpot (property "Tr")
    
        Derivate approssimate con differenze finite backward:
            ẏ  = (y(tn) - y(tn-1)) / Δt
            ÿ  = (y(tn) - 2·y(tn-1) + y(tn-2)) / Δt²
            ṅ  = (n(tn) - n(tn-1)) / Δt
            n̈  = (n(tn) - 2·n(tn-1) + n(tn-2)) / Δt²  [coefficiente 0
                  in questo governor, mantenuto per generalità futura]
    
        Ordine operazioni ad ogni macro-step:
            1. Q(tn)       — idraulica con y(tn-1), N(tn-1) [esplicito]
            2. T_idraul(tn)— da T11_interp post-convergenza
            3. T_gen(tn)   — rampa nota: T0 + ΔT·min((t-t_start)/t_ramp,1)
            4. N(tn)       — masse rotanti: ω_new = ω_old + (T_idr-T_gen)·dt2/J
            5. n(tn)       — adimensionalizza: (N(tn)-N0)/N0
            6. y(tn)       — risoluzione algebrica dell'equazione governor
            7. Y(tn)       — riconversione: Y0·(1+y(tn)), clamp
                             [y_min_hillchart, y_max_hillchart] (dominio
                             reale della tabella caricata, non [1e-6, 1.0])
            8. Scorrimento storico y/n a 2 passi
    
        Inizializzazione (primo step, flag node._governor_initialized):
            N0, Y0, T0 fotografati dallo stato corrente
            storico a 2 passi: y(tn-1)=y(tn-2)=0, n(tn-1)=n(tn-2)=0
            (sistema era stazionario → derivate iniziali nulle)
        """
    
        # ── guard: topologia ──────────────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: invalid topology, skip.")
            return
    
        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]
    
        # ── parametri fisici ──────────────────────────────────────
        try:
            D    = float(node.properties["Ref. Diameter (m)"])
            J    = float(node.properties["Inertia J [kg m²]"])
            Tg   = float(node.properties["Tg"])
            Tr   = float(node.properties["Tr"])
            delta = float(node.properties["Td"])   # statismo temporaneo δ
            sigma = float(node.properties["bp"])   # statismo permanente σ
            t_start = float(node.properties.get("t start (s)", "0.0"))
            t_ramp  = float(node.properties.get("t ramp (s)",  "0.1"))
            dP_pct  = float(node.properties.get("± dP %",      "0.0"))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: missing governor "
                f"parameter ({e}), skip.")
            return
    
        if D <= 0 or J <= 0 or Tg <= 0 or Tr <= 0:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: invalid governor "
                f"parameters (D/J/Tg/Tr must be > 0), skip.")
            return
    
        Tn = node.Tn   # coppia nominale [Nm], da property Pn/Tn già estese
        if Tn is None:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: Tn cannot be computed "
                f"(Rated Flow/Head/Efficiency missing?), skip.")
            return
    
        dt2 = 2.0 * self.params.dt   # passo fisico macro-step [s]
    
        # ── inizializzazione al primo step del governor ───────────
        if not getattr(node, "_governor_initialized", False):
            node._N0_gov  = node._Nrpm_current          # N0 fotografata
            node._Y0_gov  = node._y_current             # Y0 fotografata
            node._T0_gov  = node._torque_current        # T0 = T_gen iniziale
            # storico a 2 passi: sistema stazionario → deviazioni nulle
            node._y_adim_nm1 = 0.0   # y(tn-1)
            node._y_adim_nm2 = 0.0   # y(tn-2)
            node._n_adim_nm1 = 0.0   # n(tn-1)
            node._n_adim_nm2 = 0.0   # n(tn-2)
            node._governor_initialized = True
            self.log_message.emit(
                f"  [GOV] Turbine #{node.node_id}: governor initialized  "
                f"N0={node._N0_gov:.2f} rpm  Y0={node._Y0_gov:.4f}  "
                f"T0={node._T0_gov:.2e} Nm")
    
        N0 = node._N0_gov
        Y0 = node._Y0_gov
        T0 = node._T0_gov
    
        y_nm1 = node._y_adim_nm1
        y_nm2 = node._y_adim_nm2
        n_nm1 = node._n_adim_nm1
        n_nm2 = node._n_adim_nm2
    
        # ── interpolatori precalcolati ────────────────────────────
        Q11_interp = node._Q11_interp
        T11_interp = node._T11_interp
    
        # ── C- (pipe entrante, lato monte) ───────────────────────
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        AA        = pipe_in.C
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + AA * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))
    
        # ── C+ (pipe uscente, lato valle) ────────────────────────
        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        AB         = pipe_out.C
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - AB * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))
    
        # ── 1. Q(tn): idraulica con y(tn-1), N(tn-1) [esplicito] ─
        # usa apertura e velocità dello step precedente come già
        # stabilito — schema esplicito, meno implicito da risolvere
        Y_prev = node._y_current        # Y dimensionale allo step precedente
        N_prev = node._Nrpm_current     # N [rpm] allo step precedente
    
        Q_tent = getattr(node, "_Q_current", None)
        if Q_tent is None:
            try:
                Qn = float(node.properties["Rated Flow (m³/s)"])
            except (KeyError, ValueError) as e:
                self.log_message.emit(
                    f"  [WARN] Turbine #{node.node_id}: Rated Flow "
                    f"missing ({e}), skip.")
                return
            Q_tent = Y_prev * Qn
    
        def residuo_Q(Q):
            Q = float(Q)
            Ht = (HCP - HCM) - (AA + AB) * Q
            N11 = N_prev * D / math.sqrt(abs(Ht))
            Q11_atteso = Q / (D**2 * math.sqrt(abs(Ht)))
            Q11_curva  = float(Q11_interp([[Y_prev, N11]]))
            return Q11_atteso - Q11_curva
    
        from scipy.optimize import fsolve
        Q_sol = float(fsolve(residuo_Q, Q_tent)[0])
    
        # ── 2. T_idraulica(tn) ────────────────────────────────────
        Ht_sol  = (HCP - HCM) - (AA + AB) * Q_sol
        N11_sol = N_prev * D / math.sqrt(abs(Ht_sol))
        T11_sol = float(T11_interp([[Y_prev, N11_sol]]))
        T_idraul = T11_sol * D**3 * Ht_sol
    
        H_up = HCP - AA * Q_sol
        H_dn = HCM + AB * Q_sol
    
        # ── 3. T_gen(tn): rampa nota ──────────────────────────────
        delta_T  = (dP_pct / 100.0) * Tn   # ΔT in Nm (segno incluso in dP_pct)
        ramp_fac = min((t - t_start) / t_ramp, 1.0) if t_ramp > 0 else 1.0
        T_gen    = T0 + delta_T * ramp_fac
    
        # ── 4. N(tn): equazione masse rotanti ─────────────────────
        omega_prev = 2.0 * math.pi * N_prev / 60.0
        omega_new  = omega_prev + (T_idraul - T_gen) * dt2 / J
        N_new      = omega_new * 60.0 / (2.0 * math.pi)
    
        # ── 5. n(tn): adimensionalizza ────────────────────────────
        n_tn = (N_new - N0) / N0
    
        # ── 6. y(tn): risoluzione algebrica equazione governor ────
        # Sostituendo le differenze finite nell'equazione differenziale:
        #
        #   ÿ + A1·ẏ + A2·y + A3·ṅ + A4·n = 0
        #
        # con:
        #   A1 = (Tg + (δ+σ)·Tr) / (Tg·Tr)
        #   A2 = σ / (Tg·Tr)
        #   A3 = 1 / Tg
        #   A4 = 1 / (Tg·Tr)
        #
        # ÿ  = (y_tn - 2·y_nm1 + y_nm2) / dt²
        # ẏ  = (y_tn - y_nm1) / dt
        # ṅ  = (n_tn - n_nm1) / dt        ← termini noti (n_tn già calcolato)
        # n̈  = (n_tn - 2·n_nm1 + n_nm2) / dt²  [coeff=0 qui, per generalità]
        #
        # Raccogliendo y_tn (unica incognita):
        #   y_tn · (1/dt² + A1/dt + A2) = 
        #       (2·y_nm1 - y_nm2)/dt² + A1·y_nm1/dt
        #       - A3·(n_tn - n_nm1)/dt - A4·n_tn
    
        dt  = dt2   # Δt per le differenze finite = passo fisico macro-step
        dt2_sq = dt**2
    
        A1 = (Tg + (delta + sigma) * Tr) / (Tg * Tr)
        A2 = sigma / (Tg * Tr)
        A3 = 1.0 / Tg
        A4 = 1.0 / (Tg * Tr)
    
        # coefficiente di y_tn (lhs)
        lhs_coeff = 1.0/dt2_sq + A1/dt + A2
    
        # termini noti (rhs)
        rhs = (
            (2.0 * y_nm1 - y_nm2) / dt2_sq    # da ÿ
            + A1 * y_nm1 / dt                  # da ẏ
            - A3 * (n_tn - n_nm1) / dt         # da ṅ
            - A4 * n_tn                        # da n
        )
    
        if abs(lhs_coeff) < 1e-30:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: y(tn) coefficient "
                f"near zero (Tg/Tr too small?), skip.")
            return
    
        y_tn = rhs / lhs_coeff
    
        # ── 7. Y(tn): riconversione dimensionale ──────────────────
        Y_new = Y0 * (1.0 + y_tn)
        # Clamp al dominio REALE della tabella hillchart caricata
        # dall'utente (y_min/y_max_hillchart, letti dalla colonna y
        # del file Excel), non a un range fisso [1e-6, 1.0]: il limite
        # superiore dell'apertura NON è per definizione 1.0, è quello
        # che l'utente ha messo come riga massima nel suo file. Un
        # clamp fisso avrebbe potuto far interrogare l'interpolatore
        # (RegularGridInterpolator, bounds_error=True di default)
        # fuori dal dominio valido, con conseguente eccezione a runtime.
        y_min_gov = getattr(node, "_y_min_hillchart", 1e-6)
        y_max_gov = getattr(node, "_y_max_hillchart", 1.0)
        Y_new = max(min(Y_new, y_max_gov), y_min_gov)
    
        # ── aggiorna estremità pipes ──────────────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_sol
        pipe_in.H[pipe_in.N - 1] = H_up
        pipe_out.Q[0]             = Q_sol
        pipe_out.H[0]             = H_dn
    
        # ── aggiorna stato nodo ───────────────────────────────────
        node._Q_current      = Q_sol
        node._Ht_current     = Ht_sol
        node._torque_current = T_idraul   # coppia IDRAULICA, non T_gen
        node._Nrpm_current   = N_new
        node._y_current      = Y_new
    
        # ── 8. scorrimento storico ────────────────────────────────
        node._y_adim_nm2 = y_nm1
        node._y_adim_nm1 = y_tn
        node._n_adim_nm2 = n_nm1
        node._n_adim_nm1 = n_tn
    
        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Turbine #{node.node_id} (GOVERNOR)  t={t:.4f}  "
                f"Y={Y_new:.4f}  N={N_new:.2f} rpm  "
                f"T_idr={T_idraul:.2e}  T_gen={T_gen:.2e} Nm  "
                f"Q={Q_sol:.4f}  Ht={Ht_sol:.4f}")

    def _apply_turbine_bc_shutdown(self, node, t: float, debug_step: int = -1):
        """
        Full load rejection (t > t_start, Transient Type = "1"):
        N(t) è incognita, governata dall'equazione delle masse rotanti.
        La coppia resistente dell'alternatore sparisce all'istante di
        load rejection (si suppone Tgen = Tturb fino a quel momento, poi
        Tgen = 0): J*dω/dt = T_idraulica, nessun termine resistente.
    
        Schema esplicito:
          1. y(t) dalla wicket gate stroking law (property y_t_law)
          2. Risolve Q al tempo attuale usando N_old = node._Nrpm_current
             (NON Rated Speed — qui N è la velocità effettiva, ereditata
             dall'ultimo step), stessa equazione/interpolatori Q11 di
             _apply_turbine_bc_const
          3. H_up, H_dn, Ht dal Q risolto
          4. Torque dal punto (y, N11_sol) appena trovato, via T11_interp
          5. Integra N: ω_new = ω_old + Torq*dt2/J  (dt2 = 2*dt, passo
             fisico del macro-step transient — mai dt da solo)
             N_new = ω_new * 60/(2π), salvato per il prossimo step
        """
        from scipy.optimize import fsolve
    
        # ── guard: topologia ──────────────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return
    
        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]
    
        # ── parametri nominali ──────────────────────────────────────
        try:
            D = float(node.properties["Ref. Diameter (m)"])
            J = float(node.properties["Inertia J [kg m²]"])
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: missing parameter ({e}), skip.")
            return
    
        if D <= 0 or J <= 0:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: Ref. Diameter/Inertia not valid, skip.")
            return
    
        N_old = node._Nrpm_current   # velocità effettiva, ereditata dallo step precedente
    
        # ── apertura: stroking law al tempo corrente ────────────────
        y_t_law = node.properties.get("y_t_law")
        if not y_t_law:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: wicket gate stroking law "
                f"missing, skip.")
            return
        y = float(np.interp(t, y_t_law["t"], y_t_law["y"]))
        y = max(y, 1e-6)
    
        # ── interpolatori precalcolati in _launch() ─────────────────
        Q11_interp = node._Q11_interp
        T11_interp = node._T11_interp
    
        # ── C- (pipe entrante, lato monte, nodo N-1) ────────────────
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        AA        = pipe_in.C
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + AA * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))
    
        # ── C+ (pipe uscente, lato valle, nodo 0) ───────────────────
        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        AB         = pipe_out.C
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - AB * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))
    
        # ── portata tentativo: step precedente, stesso fallback ─────
        Q_tent = getattr(node, "_Q_current", None)
        if Q_tent is None:
            try:
                Qn = float(node.properties["Rated Flow (m³/s)"])
            except (KeyError, ValueError) as e:
                self.log_message.emit(
                    f"  [WARN] Turbine #{node.node_id}: no previous solution "
                    f"and Rated Flow missing ({e}), skip.")
                return
            Q_tent = y * Qn
    
        # ── equazione scalare in Q, con N = N_old (non Rated) ───────
        def residuo(Q):
            Q = float(Q)
            Ht = (HCP - HCM) - (AA + AB) * Q
            N11 = N_old * D / math.sqrt(abs(Ht))
            Q11_atteso = Q / (D**2 * math.sqrt(abs(Ht)))
            Q11_curva  = float(Q11_interp([[y, N11]]))
            return Q11_atteso - Q11_curva
    
        Q_sol = float(fsolve(residuo, Q_tent)[0])
    
        # ── salto e torque (al N_old, prima dell'integrazione) ──────
        Ht_sol  = (HCP - HCM) - (AA + AB) * Q_sol
        N11_sol = N_old * D / math.sqrt(abs(Ht_sol))
        T11_sol = float(T11_interp([[y, N11_sol]]))
        T_sol   = T11_sol * D**3 * Ht_sol
    
        H_up = HCP - AA * Q_sol
        H_dn = HCM + AB * Q_sol
    
        # ── integrazione masse rotanti: T_resistente = 0 (load rejection) ──
        dt2 = 2.0 * self.params.dt
        omega_old = 2.0 * math.pi * N_old / 60.0
        omega_new = omega_old + T_sol * dt2 / J
        N_new = omega_new * 60.0 / (2.0 * math.pi)
    
        # ── aggiorna estremità pipes ─────────────────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_sol
        pipe_in.H[pipe_in.N - 1] = H_up
        pipe_out.Q[0]            = Q_sol
        pipe_out.H[0]            = H_dn
    
        # ── aggiorna stato nodo ────────────────────────────────────
        node._Q_current      = Q_sol
        node._Ht_current     = Ht_sol
        node._torque_current = T_sol
        node._Nrpm_current   = N_new   # ← per il prossimo step
        node._y_current       = y
    
        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Turbine #{node.node_id} (LOAD REJECTION)  t={t:.4f}  "
                f"y={y:.4f}  N_old={N_old:.2f}→N_new={N_new:.2f} rpm  "
                f"Q={Q_sol:.4f} m³/s  Ht={Ht_sol:.4f}  T={T_sol:.2e} Nm")

    def _apply_turbine_bc_const(self, node, t: float = 0.0, debug_step: int = -1):
        """
        BC per la Turbina con N = costante (N = Rated Speed, sempre — la
        turbina parte sempre a velocità nominale, sia in stabilization
        sia in transient con t <= t_start). Usata da entrambi i regimi,
        nessuna duplicazione (a differenza della Pump/Suter).
    
        Topologia fissa: 1 pipe entrante (pipes_in[0], lato monte)
                          1 pipe uscente  (pipes_out[0], lato valle)
    
        Metodo: interpolatori 2D Q11(y,N11)/T11(y,N11) precalcolati in
        cache (node._Q11_interp/_T11_interp), N11 = N*D/sqrt(H) [no g],
        Q11 = Q/(D^2*sqrt(H)), T11 = T/(D^3*H).
    
        Sistema (incognita scalare Q):
            C- (pipe entrante, nodo N-1):
                HCP   = H0[N-2] + AA*Q0[N-2] - R_dx_in *Q0[N-2]*|Q0[N-2]|
                H_up  = HCP - AA*Q
            C+ (pipe uscente, nodo 0):
                HCM   = H0[1]   - AB*Q0[1]   + R_dx_out*Q0[1]*|Q0[1]|
                H_dn  = HCM + AB*Q
            Salto turbina:
                Ht(Q) = H_up - H_dn = (HCP - HCM) - (AA + AB)*Q
    
            Residuo (risolto con fsolve):
                Q/(D²·√|Ht(Q)|) - Q11_interp([[y, N·D/√|Ht(Q)|]]) = 0
                (abs() dentro la radice: guard numerico durante le
                iterazioni di fsolve, prima della convergenza Ht(Q) può
                transitoriamente uscire dal range fisico positivo)
    
        Coppia (post-convergenza, stesso punto (y, N11) già trovato,
        nessun secondo fsolve):
                T = T11_interp([[y, N11_sol]]) * D³ * Ht(Q_sol)
        """
        from scipy.optimize import fsolve
    
        # ── guard: topologia ──────────────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return
    
        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]
    
        # ── parametri nominali ──────────────────────────────────────
        try:
            N = float(node.properties["Rated Speed (rpm)"])
            D = float(node.properties["Ref. Diameter (m)"])
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: missing parameter ({e}), skip.")
            return
    
        if D <= 0:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: Ref. Diameter not valid, skip.")
            return
    
        # ── apertura: stroking law al tempo corrente ────────────────
        # (passo 1: y(t) dalla tabella, clamp a 1e-6 — la turbina non
        # può mai partire da y=0 se è già a piena velocità)
        y_t_law = node.properties.get("y_t_law")
        if not y_t_law:
            self.log_message.emit(
                f"  [WARN] Turbine #{node.node_id}: wicket gate stroking law "
                f"missing, skip.")
            return
        y = float(np.interp(t, y_t_law["t"], y_t_law["y"]))
        y = max(y, 1e-6)
    
        # ── interpolatori precalcolati in _launch() ─────────────────
        Q11_interp = node._Q11_interp
        T11_interp = node._T11_interp
    
        # ── C- (pipe entrante, lato monte, nodo N-1) ────────────────
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        AA        = pipe_in.C
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + AA * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))
    
        # ── C+ (pipe uscente, lato valle, nodo 0) ───────────────────
        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        AB         = pipe_out.C
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - AB * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))
    
        # ── portata tentativo (passo 2) ─────────────────────────────
        # riusa la soluzione dello step precedente se disponibile (più
        # vicina alla radice → fsolve converge prima/meglio); altrimenti
        # (primo step in assoluto, nessuno stato pregresso) ripiega su
        # y*Qnom come stima grezza
        Q_tent = getattr(node, "_Q_current", None)
        if Q_tent is None:
            try:
                Qn = float(node.properties["Rated Flow (m³/s)"])
            except (KeyError, ValueError) as e:
                self.log_message.emit(
                    f"  [WARN] Turbine #{node.node_id}: no previous solution "
                    f"and Rated Flow missing ({e}), skip.")
                return
            Q_tent = y * Qn
    
        # ── equazione scalare in Q (passo 3) ────────────────────────
        def residuo(Q):
            Q = float(Q)
            Ht = (HCP - HCM) - (AA + AB) * Q
            N11 = N * D / math.sqrt(abs(Ht))
            Q11_atteso = Q / (D**2 * math.sqrt(abs(Ht)))
            Q11_curva  = float(Q11_interp([[y, N11]]))
            return Q11_atteso - Q11_curva
    
        Q_sol = float(fsolve(residuo, Q_tent)[0])
    
        # ── salto e torque post-convergenza ─────────────────────────
        Ht_sol  = (HCP - HCM) - (AA + AB) * Q_sol
        N11_sol = N * D / math.sqrt(abs(Ht_sol))
        T11_sol = float(T11_interp([[y, N11_sol]]))
        T_sol   = T11_sol * D**3 * Ht_sol
    
        H_up = HCP - AA * Q_sol
        H_dn = HCM + AB * Q_sol
    
        # ── aggiorna estremità pipes ─────────────────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_sol
        pipe_in.H[pipe_in.N - 1] = H_up
        pipe_out.Q[0]            = Q_sol
        pipe_out.H[0]            = H_dn
    
        # ── aggiorna stato nodo ────────────────────────────────────
        node._Q_current      = Q_sol
        node._Ht_current     = Ht_sol
        node._torque_current = T_sol
        node._Nrpm_current   = N
        node._y_current       = y
    
        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Turbine #{node.node_id} (const, N=Nrated)  t={t:.4f}  "
                f"y={y:.4f}  N11={N11_sol:.4f}  Q={Q_sol:.4f} m³/s  "
                f"Ht={Ht_sol:.4f}  T={T_sol:.2e} Nm")

    def _solve_pipe_rigid_column(self, pipe, dt, debug_step: int = -1):
        """
        Colonna rigida — replica logica Hydro-Canvas:
        - Q_old = media tra nodo 0 e nodo N-1 (primo e ultimo)
        - Q_new assegnata SOLO ai nodi interni (1..N-2)
        - H aggiornato SOLO sui nodi interni (1..N-2) per perdite di carico
        - H[0] e H[N-1] NON toccati (gestiti da Tank e Junction)
        - Q[0] e Q[N-1] NON toccati (gestiti da Tank e Junction)
        """
        # Q_old = media tra nodo 0 e nodo N-1
        Q_old = 0.5 * (pipe.Q0[0] + pipe.Q0[pipe.N - 1])
        # Q_old = pipe.Q0[pipe.N // 2]    # alternativa: nodo centrale
        # Q_old = np.mean(pipe.Q0)        # alternativa: media tutti i nodi
    
        H_up   = pipe.H[0]
        H_down = pipe.H[pipe.N - 1]
    
        if pipe.B <= 0:
            return
    
        dH = H_up - H_down
        RL = pipe.R * pipe.length_m
        k  = dt / pipe.B
    
        # ── schema esplicito puro ──────────────────────────────────
        Q_new = Q_old + k * (dH - RL * Q_old * abs(Q_old))

    
        if debug_step == 0 and pipe.pipe_id == 1:
            self.log_message.emit(
                f"  [DBG pipe#1]  Q_old={Q_old:.4f}  Q_new={Q_new:.4f}  "
                f"H_up={H_up:.4f}  H_down={H_down:.4f}  "
                f"node_out={pipe.node_out.node_type}  "
                f"node_in={pipe.node_in.node_type}")
    
        # ── aggiorna SOLO nodi interni ─────────────────────────────
        #pipe.Q[1:pipe.N - 1] = Q_new
        pipe.Q[:] = Q_new
    
        # ── aggiorna H sui nodi interni per perdite di carico ──────
        # parte da H[0] (imposto dal nodo) e propaga verso destra
        # si ferma a N-2: NON aggiorna H[N-1]
        R_dx = pipe.R * pipe.dx
        for i in range(1, pipe.N - 1):
            pipe.H[i] = pipe.H[i - 1] - R_dx * Q_new * abs(Q_new)
            
    def _solve_pipe_moc(self, pipe, dt):
        N = pipe.N
        if N < 3:
            return
        C = pipe.C
        if C == 0.0:
            return
        R_dx = pipe.R * pipe.dx
    
        def characteristic_H_Q(H_a, Q_a, H_b, Q_b):
            HCP = H_a + C * Q_a - R_dx * Q_a * abs(Q_a)
            HCM = H_b - C * Q_b + R_dx * Q_b * abs(Q_b)
            H_i = 0.5 * (HCP + HCM)
            Q_i = (HCP - HCM) / (2.0 * C)
            return H_i, Q_i
    
        # Step 1 (t -> t+dt): nodi dispari, da H0/Q0
        for i in range(1, N - 1, 2):
            H_i, Q_i = characteristic_H_Q(
                pipe.H0[i - 1], pipe.Q0[i - 1],
                pipe.H0[i + 1], pipe.Q0[i + 1],
            )
            pipe.H[i] = H_i
            pipe.Q[i] = Q_i
    
        # Step 2 (t+dt -> t+2dt): nodi pari interni, da H/Q appena scritti
        for i in range(2, N - 1, 2):
            H_i, Q_i = characteristic_H_Q(
                pipe.H[i - 1], pipe.Q[i - 1],
                pipe.H[i + 1], pipe.Q[i + 1],
            )
            pipe.H[i] = H_i
            pipe.Q[i] = Q_i

    def _apply_tank_bc_moc(self, debug_step: int = -1):
        for node in self.nodes:
            if node.node_type != "WaterTank":
                continue
            H_tank = float(node.properties.get("Water Level (m.asl)", "10.0"))
    
            # pipe entranti: C+, scrive nodo N-1
            for pipe in node.pipes_in:
                C = pipe.C
                if C == 0.0:
                    continue
                N = pipe.N
                R_dx = pipe.R * pipe.dx
                Q0_in = pipe.Q0[N - 2]
                HCP = pipe.H0[N - 2] + C * Q0_in - R_dx * Q0_in * abs(Q0_in)
                Q_p = (HCP - H_tank) / C
                pipe.H[N - 1] = H_tank
                pipe.Q[N - 1] = Q_p
                if debug_step >= 0:
                    pass
                    #self.log_message.emit(...)
    
            # pipe uscenti: C-, scrive nodo 0
            for pipe in node.pipes_out:
                C = pipe.C
                if C == 0.0:
                    continue
                R_dx = pipe.R * pipe.dx
                Q0_out = pipe.Q0[1]
                HCM = pipe.H0[1] - C * Q0_out + R_dx * Q0_out * abs(Q0_out)
                Q_p = (H_tank - HCM) / C
                pipe.H[0] = H_tank
                pipe.Q[0] = Q_p
                if debug_step >= 0:
                    pass
                    #self.log_message.emit(...)

    def _apply_tank_bc(self):
        """
        Impone il carico piezometrico H alle estremità dei pipes
        collegati a nodi WaterTank.
        Chiamato ad ogni step PRIMA del calcolo della colonna rigida.
        """
        for node in self.nodes:
            if node.node_type != "WaterTank":
                continue
            
            H_tank = float(node.properties.get("Water Level (m.asl)", "10.0"))
            
            for pipe in node.pipes_out:   # Tank → Pipe: imponi H[0]
                pipe.H[0] = H_tank
            
            for pipe in node.pipes_in:    # Pipe → Tank: imponi H[N-1]
                pipe.H[pipe.N-1] = H_tank

    def _apply_surgetank_bc_stab(self, debug_step: int = -1):
        """
        SurgeTank in stabilization.
    
        A regime dZ/dt = 0  →  Qp = 0 (continuità A_tank*dZ/dt = Qp).
        Con Qp=0 il nodo è algebricamente equivalente a una Junction a 2 rami
        senza portata esterna: si risolve con le caratteristiche C+/C- dei
        due pipe adiacenti (Wylie & Streeter, Fig 3-2), poi si deriva Z da
        H_P (Bernoulli orifizio/pelo libero a Qp=0: nessuna perdita di
        carico, nessun termine cinetico → Z = H_P).
        """
        for node in self.nodes:
            if node.node_type != "SurgeTank":
                continue
    
            sum_inv_C = 0.0
            sum_HC    = 0.0
    
            HCP_list = []   # (pipe, HCP)  — pipe entrante, C+
            HCM_list = []   # (pipe, HCM)  — pipe uscente,  C-
    
            # ── pipe entrante: C+ ──────────────────────────────────
            for pipe in node.pipes_in:
                Q_prev = pipe.Q0[pipe.N - 2]
                H_prev = pipe.H0[pipe.N - 2]
                R_dx   = pipe.R * pipe.dx
                HCP = H_prev + pipe.C * Q_prev - R_dx * Q_prev * abs(Q_prev)
                HCP_list.append((pipe, HCP))
                sum_HC    += HCP / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] SurgeTank pipe_in #{pipe.pipe_id}  "
                        f"Q0[N-2]={Q_prev:.4f}  H0[N-2]={H_prev:.4f}  "
                        f"C={pipe.C:.4f}  R_dx={R_dx:.6f}  HCP={HCP:.4f}")
    
            # ── pipe uscente: C- ───────────────────────────────────
            for pipe in node.pipes_out:
                Q_prev = pipe.Q0[1]
                H_prev = pipe.H0[1]
                R_dx   = pipe.R * pipe.dx
                HCM = H_prev - pipe.C * Q_prev + R_dx * Q_prev * abs(Q_prev)
                HCM_list.append((pipe, HCM))
                sum_HC    += HCM / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] SurgeTank pipe_out #{pipe.pipe_id}  "
                        f"Q0[1]={Q_prev:.4f}  H0[1]={H_prev:.4f}  "
                        f"C={pipe.C:.4f}  R_dx={R_dx:.6f}  HCM={HCM:.4f}")
    
            if sum_inv_C <= 0:
                continue
    
            # Qp_node = 0 a regime: il termine esterno è nullo per definizione
            H_P = sum_HC / sum_inv_C
    
            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] SurgeTank #{node.node_id}  "
                    f"sum_HC={sum_HC:.4f}  sum_inv_C={sum_inv_C:.4f}  H_P={H_P:.4f}")
    
            # ── aggiorna estremità pipe ──────────────────────────────
            for pipe, HCP in HCP_list:
                pipe.Q[pipe.N - 1] = (HCP - H_P) / pipe.C
                pipe.H[pipe.N - 1] = H_P
    
            for pipe, HCM in HCM_list:
                pipe.Q[0] = (H_P - HCM) / pipe.C
                pipe.H[0] = H_P
    
            # ── stato del tank ────────────────────────────────────────
            node._H_current  = H_P
            node._Z_current  = H_P     # Z = H_P a Qp=0 (vedi commento sopra)
            node._Qp_current = 0.0
            node._Qup_current = HCP_list[0][0].Q[HCP_list[0][0].N - 1]  # guess fsolve nel transitorio


    def _apply_surgetank_bc_moc(self, debug_step: int = -1):
        """
        SurgeTank in transient (MoC), passo macro = 2*dt.
    
        Schema predictor-corrector:
          1) Qp_old = Q_up_old - Q_down_old, letti ai nodi di CONFINE
             (non ai penultimo/secondo usati per HCP/HCM).
          2) R = R_in se Qp_old > 0 altrimenti R_out (lag di un passo,
             si autocorregge al passo successivo).
          3) predictor — Eulero esplicito sul livello:
                 Z_pred = Z_old + Qp_old * (2*dt) / A_tank
          4) HCP/HCM dai nodi interni (come sempre).
          5) corrector — fsolve su x = Q_up_new, imponendo che la relazione
             orifizio chiuda con Z_pred:
                 Qp(x) = x - (HCP - HCM - AA*x)/AB
                 H(x)  = HCP - AA*x
                 residuo(x) = H(x) - R*Qp(x)*|Qp(x)| - Z_pred
          6) da x: H_new, Q_down_new = (H_new-HCM)/AB, Qp_new = x - Q_down_new.
    
        wc_inertia=True: termine inerziale colonna d'acqua — non ancora
        implementato, da definire in una sessione dedicata.
        """
        from scipy.optimize import fsolve
    
        p   = self.params
        dt2 = 2.0 * p.dt
    
        for node in self.nodes:
            if node.node_type != "SurgeTank":
                continue
    
            pipe_up   = node.pipes_in[0]
            pipe_down = node.pipes_out[0]
    
            try:
                A_tank = float(node.properties.get("A_tank (m²)", "1.0"))
            except ValueError:
                A_tank = 1.0
    
            wc_inertia = bool(node.properties.get("wc_inertia", False))
    
            # ── 1. Qp_old ai nodi di confine (stato vecchio) ──────────────
            Q_up_old   = pipe_up.Q0[pipe_up.N - 1]
            Q_down_old = pipe_down.Q0[0]
            Qp_old     = Q_up_old - Q_down_old
    
            if not wc_inertia:
                # ── 2. R in base al segno di Qp_old ────────────────────────
                R_orif = node.R_in if Qp_old > 0 else node.R_out
    
                # ── 3. predictor: Eulero esplicito sul livello ─────────────
                # A_tank == 0  →  sezione variabile A(z), interpolata dalla
                # tabella z_A_law alla quota corrente Z_old (coerente con lo
                # schema esplicito: nessuna iterazione su A entro il macro-step).
                Z_old = node._Z_current
                if A_tank == 0.0:
                    z_A_law = node.properties.get("z_A_law")
                    if z_A_law:
                        A_eff = float(np.interp(Z_old, z_A_law["z"], z_A_law["A"]))
                        A_eff = max(A_eff, 1e-6)
                    else:
                        self.log_message.emit(
                            f"  [WARN] SurgeTank #{node.node_id}: A_tank=0 ma "
                            f"z_A_law mancante, fallback A=1.0.")
                        A_eff = 1.0
                else:
                    A_eff = A_tank
                Z_pred = Z_old + Qp_old * dt2 / A_eff
    
                # ── 4. caratteristiche dai nodi interni ────────────────────
                Q_prev_up = pipe_up.Q0[pipe_up.N - 2]
                H_prev_up = pipe_up.H0[pipe_up.N - 2]
                R_dx_up   = pipe_up.R * pipe_up.dx
                HCP = H_prev_up + pipe_up.C * Q_prev_up - R_dx_up * Q_prev_up * abs(Q_prev_up)
                AA  = pipe_up.C
    
                Q_prev_down = pipe_down.Q0[1]
                H_prev_down = pipe_down.H0[1]
                R_dx_down   = pipe_down.R * pipe_down.dx
                HCM = H_prev_down - pipe_down.C * Q_prev_down + R_dx_down * Q_prev_down * abs(Q_prev_down)
                AB  = pipe_down.C
    
                # ── 5. corrector: fsolve su x = Q_up_new ───────────────────
                def _residual(x, HCP=HCP, HCM=HCM, AA=AA, AB=AB, R=R_orif, Zo=Z_pred):
                    Qp_x = x - (HCP - HCM - AA * x) / AB
                    H_x  = HCP - AA * x
                    return H_x - R * Qp_x * abs(Qp_x) - Zo
    
                x0    = node._Qup_current
                x_sol = float(fsolve(_residual, x0)[0])
    
                # ── 6. H, Q_down, Qp dalla soluzione ───────────────────────
                H_new      = HCP - AA * x_sol
                Q_down_new = (H_new - HCM) / AB
                Qp_new     = x_sol - Q_down_new
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] SurgeTank #{node.node_id}  Qp_old={Qp_old:.4f}  "
                        f"R={R_orif:.4f}  Z_pred={Z_pred:.4f}  x0={x0:.4f}  "
                        f"x_sol={x_sol:.4f}  H_new={H_new:.4f}  Qp_new={Qp_new:.4f}")
    
                # ── scrittura sui pipe ──────────────────────────────────────
                pipe_up.Q[pipe_up.N - 1]   = x_sol
                pipe_up.H[pipe_up.N - 1]   = H_new
                pipe_down.Q[0]             = Q_down_new
                pipe_down.H[0]             = H_new
    
                # ── stato del nodo ────────────────────────────────────────
                node._Z_current   = Z_pred
                node._H_current   = H_new
                node._Qp_current  = Qp_new
                node._Qup_current = x_sol
    
            else:
                raise NotImplementedError(
                    "SurgeTank: wc_inertia=True not yet implemented")

    def _apply_junction_bc(self, debug_step: int = -1):
        """
        Calcola H e Q alle estremità dei pipes collegati a Junction.
        Usa le equazioni caratteristiche MOC + conservazione della massa.
        Riferimento: Wylie & Streeter, Fig 3-2.
        
        C+ (pipe entrante, nodo confine = N-1, nodo interno = N-2):
            HCP = H0[N-2] + C * Q0[N-2] - R*dx * Q0[N-2]*|Q0[N-2]|
            Q[N-1] = (HCP - H_P) / C
    
        C- (pipe uscente, nodo confine = 0, nodo interno = 1):
            HCM = H0[1] - C * Q0[1] + R*dx * Q0[1]*|Q0[1]|
            Q[0] = (H_P - HCM) / C  (non è -HCM/C, attenzione al segno)
    
        H_P = (Σ HCP_j/C_j + Σ HCM_j/C_j + Q_node) / Σ(1/C_j)
        """
        for node in self.nodes:
            if node.node_type != "Junction":
                continue
    
            try:
                Q_node = float(node.properties.get("Q_node (m³/s)", "0.0"))
            except ValueError:
                Q_node = 0.0
    
            sum_inv_C = 0.0
            sum_HC    = 0.0   # Σ HCP/C + Σ HCM/C
    
            HCP_list = []   # (pipe, HCP)
            HCM_list = []   # (pipe, HCM)
    
            # ── pipes entranti: C+ ───────────────────────────────
            for pipe in node.pipes_in:
                Q_prev = pipe.Q0[pipe.N - 2]
                H_prev = pipe.H0[pipe.N - 2]
                R_dx   = pipe.R * pipe.dx
                HCP = H_prev + pipe.C * Q_prev - R_dx * Q_prev * abs(Q_prev)
                HCP_list.append((pipe, HCP))
                sum_HC    += HCP / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] pipe_in #{pipe.pipe_id}  "
                        f"Q0[N-2]={Q_prev:.4f}  H0[N-2]={H_prev:.4f}  "
                        f"C={pipe.C:.4f}  R_dx={R_dx:.6f}  HCP={HCP:.4f}")
    
            # ── pipes uscenti: C− ────────────────────────────────
            for pipe in node.pipes_out:
                Q_prev = pipe.Q0[1]
                H_prev = pipe.H0[1]
                R_dx   = pipe.R * pipe.dx
                HCM = H_prev - pipe.C * Q_prev + R_dx * Q_prev * abs(Q_prev)
                HCM_list.append((pipe, HCM))
                sum_HC    += HCM / pipe.C
                sum_inv_C += 1.0 / pipe.C
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] pipe_out #{pipe.pipe_id}  "
                        f"Q0[1]={Q_prev:.4f}  H0[1]={H_prev:.4f}  "
                        f"C={pipe.C:.4f}  R_dx={R_dx:.6f}  HCM={HCM:.4f}")
    
            # ── H_junction ───────────────────────────────────────
            if sum_inv_C <= 0:
                continue
    
            H_P = (sum_HC + Q_node) / sum_inv_C
    
            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] Junction #{node.node_id}  "
                    f"sum_HC={sum_HC:.4f}  sum_inv_C={sum_inv_C:.4f}  "
                    f"H_P={H_P:.4f}  Q_node={Q_node:.4f}")
    
            # ── aggiorna estremità pipes ──────────────────────────
            for pipe, HCP in HCP_list:
                pipe.Q[pipe.N - 1] = (HCP - H_P) / pipe.C
                pipe.H[pipe.N - 1] = H_P
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] → pipe_in #{pipe.pipe_id}  "
                        f"Q[N-1]={pipe.Q[pipe.N-1]:.4f}  H[N-1]={H_P:.4f}")
    
            for pipe, HCM in HCM_list:
                pipe.Q[0] = (H_P - HCM) / pipe.C
                pipe.H[0] = H_P
    
                if debug_step == 0:
                    self.log_message.emit(
                        f"  [DBG] → pipe_out #{pipe.pipe_id}  "
                        f"Q[0]={pipe.Q[0]:.4f}  H[0]={H_P:.4f}")

    def _apply_valve_bc(self, t: float = 0.0, debug_step: int = -1):
        """
        Calcola H e Q alle estremità dei pipes collegati a una Valve.
        Topologia fissa: 1 pipe entrante (pipes_in[0]) + 1 pipe uscente (pipes_out[0]).

        Parametro t (tempo corrente):
            - stabilization: passa t=0.0  → valve_opening restituisce y(to) perché t <= T_start
            - transient:     passa t reale → valve_opening calcola y(t) con la stroking law

        Equazioni caratteristiche MOC:
            C+ (pipe entrante, nodo confine = N-1, nodo interno = N-2):
                HCP = H0[N-2] + C_in * Q0[N-2] - R_in*dx_in * Q0[N-2]*|Q0[N-2]|
                H_up = HCP - C_in * Q_v

            C- (pipe uscente, nodo confine = 0, nodo interno = 1):
                HCM = H0[1]  - C_out * Q0[1]   + R_out*dx_out * Q0[1]*|Q0[1]|
                H_dn = HCM + C_out * Q_v

        Caratteristica valvola:
            ΔH = H_up - H_dn = Rv_eff * Q_v * |Q_v|
            dove K(y) = Kv / y^N  →  Rv_eff = Rv_base / y^N

        Sostituendo H_up e H_dn (Q_v > 0):
            Rv_eff * Q_v² + (C_in + C_out) * Q_v - (HCP - HCM) = 0
            → radice positiva della quadratica

        Con Q_v < 0 (backflow):
            Rv_eff * Q_v² - (C_in + C_out) * Q_v + (HCP - HCM) = 0
            → radice negativa
        """
        for node in self.nodes:
            if node.node_type != "Valve":
                continue

            # ── guard: topologia ──────────────────────────────
            if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
                self.log_message.emit(
                    f"  [WARN] Valve #{node.node_id}: invalid topology "
                    f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
                continue

            pipe_in  = node.pipes_in[0]
            pipe_out = node.pipes_out[0]

            # ── Rv_base (valvola completamente aperta, y=1) ───
            Rv_base = node.Rv
            if Rv_base is None:
                self.log_message.emit(
                    f"  [WARN] Valve #{node.node_id}: Rv cannot be computed (D<=0?), skip.")
                continue

            # ── leggi parametri stroking ──────────────────────
            try:
                y0      = float(node.properties.get("y(to) [-]",      "1.0"))
                y1      = float(node.properties.get("y(t1) [-]",      "1.0"))
                T_start = float(node.properties.get("T_start [s]",    "0.0"))
                T_stroke= float(node.properties.get("T_stroke [s]",   "8.0"))
                N_exp   = float(node.properties.get("Exponent N [-]", "2.0"))
                M_exp   = float(node.properties.get("Exponent M [-]", "1.0"))
            except ValueError:
                y0, y1, T_start, T_stroke, N_exp, M_exp = 1.0, 1.0, 0.0, 8.0, 2.0, 1.0

            law = node.properties.get("stroke_law", "stroking law: linear")

            # ── apertura corrente ──────────────────────────────
            # stabilization: t=0.0 → deve restituire y0
            # transient:     t reale → calcola y(t) con la stroking law
            if law == "stroking law: table":
                y_t_law = node.properties.get("y_t_law")
                if y_t_law:
                    y = float(np.interp(t, y_t_law["t"], y_t_law["y"]))
                    y = max(y, 1e-6)
                else:
                    self.log_message.emit(
                        f"  [WARN] Valve #{node.node_id}: 'stroking law: table' "
                        f"selected but y_t_law missing, fallback to y(to).")
                    y = max(y0, 1e-6)
            else:
                y = valve_opening(t, T_start, T_stroke, y0, y1, law=law, M=M_exp)
                # (valve_opening già clampa a 1e-6 internamente)

            # ── Rv_eff: modalità Cv_poly oppure Kv ───────────
            cv_str = node.properties.get("Cv_poly", "").strip()
            if cv_str:
                # modalità Cv: Cv(y) = a1*y + a2*y² + ...
                # Kv_eff = 1 / (2g * A0² * Cv(y)²)
                # Rv_eff = Kv_eff / (2g * A_pipe²)
                try:
                    D_valve = float(node.properties.get("D [m]", "0.5"))
                    if D_valve <= 0:
                        raise ValueError("D [m] <= 0")
                    A0     = math.pi * D_valve ** 2 / 4.0
                    A_pipe = pipe_in.area   # area pipe entrante come riferimento

                    coeffs    = [float(c) for c in cv_str.split(",")]
                    coeffs_np = list(reversed(coeffs)) + [0.0]  # grado decrescente + termine noto=0
                    Cv_y = float(np.polyval(coeffs_np, y))
                    Cv_y = max(Cv_y, 1e-8)  # clamp: Cv→0 ⟹ Rv→∞ ⟹ Q→0 (valvola chiusa)

                    g_sim  = self.params.gravity
                    # Rv = 1/(2g·A0²·Cv²) — una sola divisione per 2g,
                    # coerente con il percorso Kv dove Rv = Kv/(2g·A0²)
                    Rv_eff = 1.0 / (2.0 * g_sim * A0 ** 2 * Cv_y ** 2)
                    K_y    = 1.0 / Cv_y ** 2   # Kv_eff = 1/Cv² — solo per diagnostica
                except Exception as exc:
                    self.log_message.emit(
                        f"  [WARN] Valve #{node.node_id}: Cv_poly error ({exc}), fallback to Kv.")
                    Rv_eff  = Rv_base / (y ** N_exp)
                    Kv_base = float(node.properties.get("Kv", "1.0"))
                    K_y     = Kv_base / y ** N_exp
            else:
                # modalità Kv classica: K(y) = Kv / y^N
                Rv_eff  = Rv_base / (y ** N_exp)
                Kv_base = float(node.properties.get("Kv", "1.0"))
                K_y     = Kv_base / y ** N_exp

            # ── C+ (pipe entrante) ───────────────────────────
            Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
            H_in_prev = pipe_in.H0[pipe_in.N - 2]
            R_dx_in   = pipe_in.R * pipe_in.dx
            HCP = H_in_prev + pipe_in.C * Q_in_prev - R_dx_in * Q_in_prev * abs(Q_in_prev)

            # ── C- (pipe uscente) ────────────────────────────
            Q_out_prev = pipe_out.Q0[1]
            H_out_prev = pipe_out.H0[1]
            R_dx_out   = pipe_out.R * pipe_out.dx
            HCM = H_out_prev - pipe_out.C * Q_out_prev + R_dx_out * Q_out_prev * abs(Q_out_prev)

            # ── equazione quadratica per Q_v ─────────────────
            # Rv_eff * Q_v² + (C_in + C_out)*Q_v - (HCP - HCM) = 0  (Q_v > 0)
            # -Rv_eff * Q_v² + (C_in + C_out)*Q_v - (HCP - HCM) = 0  (Q_v < 0)
            C_sum  = pipe_in.C + pipe_out.C
            dHC    = HCP - HCM   # > 0 se flusso normale in → out

            if dHC >= 0:
                # caso normale: Q_v > 0
                # Rv_eff*Q² + C_sum*Q - dHC = 0
                a = Rv_eff
                b = C_sum
                c = -dHC
                discriminant = b * b - 4 * a * c   # = C_sum² + 4*Rv_eff*dHC ≥ 0
                Q_v = (-b + math.sqrt(max(discriminant, 0.0))) / (2 * a)
            else:
                # backflow: Q_v < 0
                # -Rv_eff*Q² + C_sum*Q - dHC = 0  →  Rv_eff*Q² - C_sum*Q + dHC = 0
                a = Rv_eff
                b = -C_sum
                c = dHC   # dHC < 0, quindi c < 0
                discriminant = b * b - 4 * a * c
                Q_v = (-b - math.sqrt(max(discriminant, 0.0))) / (2 * a)  # radice negativa

            # ── H_up e H_dn dalla valvola ────────────────────
            H_up = HCP - pipe_in.C  * Q_v
            H_dn = HCM + pipe_out.C * Q_v

            # ── aggiorna estremità pipes ──────────────────────
            pipe_in.Q[pipe_in.N - 1]  = Q_v
            pipe_in.H[pipe_in.N - 1]  = H_up
            pipe_out.Q[0]              = Q_v
            pipe_out.H[0]              = H_dn
            
            # ── proprietà in output ────────────────────────────
            node._Q_current  = Q_v
            node._dH_current = H_up - H_dn
            node._yt_current = y
            node._k_current  = K_y   # oppure il K(y) prima della divisione per 2gA² — da chiarire

            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] Valve #{node.node_id}  t={t:.4f}  y(t)={y:.4f}  "
                    f"Rv_eff={Rv_eff:.4f}  "
                    f"HCP={HCP:.4f}  HCM={HCM:.4f}  dHC={dHC:.4f}")
                self.log_message.emit(
                    f"  [DBG] Valve #{node.node_id}  Q_v={Q_v:.4f}  "
                    f"H_up={H_up:.4f}  H_dn={H_dn:.4f}  "
                    f"DH_valve={H_up - H_dn:.4f}  "
                    f"Rv*Q|Q|={Rv_eff * Q_v * abs(Q_v):.4f}")

    def _apply_checkvalve_bc_stab(self, debug_step: int = -1):
        """
        BC per il nodo standalone CheckValve, SOLO stabilization.
        Dedicata — non riusa _apply_valve_bc (voluto: la check ha un
        proprio ramo degenere Kv_open=0 da gestire, e la logica open/closed
        qui non dipende da t/stroking law come una Valve).

        node._checkvalve_state decide il ramo, ma qui viene solo LETTO:
        il flip open→closed a fronte di un Q<0 a fine pass è deciso da
        _run_stabilization() DOPO il pass completo, non step-per-step —
        per evitare chattering numerico nella colonna rigida (discusso
        in chat). Qui dentro lo stato è quindi costante per l'intero pass.

            "open"   → stessa forma quadratica di una Valve a Kv_open
                       fisso (y=1 implicito, nessuna stroking law).
                       Ramo degenere Rv_open→0 risolto come equazione
                       lineare: la quadratica di _apply_valve_bc andrebbe
                       in divisione per zero col default Kv_open=0
                       ("trasparente") — vedi discussione in chat.
            "closed" → Q=0 imposto su entrambi i lati: i due pipe si
                       disaccoppiano, riflessione totale (H_up=HCP,
                       H_dn=HCM). Stesse equazioni del dead-end MOC.
        """
        g_sim = self.params.gravity

        for node in self.nodes:
            if node.node_type != "CheckValve":
                continue

            # ── guard: topologia ──────────────────────────────
            if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
                self.log_message.emit(
                    f"  [WARN] CheckValve #{node.node_id}: invalid topology "
                    f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
                continue

            pipe_in  = node.pipes_in[0]
            pipe_out = node.pipes_out[0]

            # ── C+ (pipe entrante) / C- (pipe uscente) — identico a Valve ──
            Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
            H_in_prev = pipe_in.H0[pipe_in.N - 2]
            R_dx_in   = pipe_in.R * pipe_in.dx
            HCP = H_in_prev + pipe_in.C * Q_in_prev - R_dx_in * Q_in_prev * abs(Q_in_prev)

            Q_out_prev = pipe_out.Q0[1]
            H_out_prev = pipe_out.H0[1]
            R_dx_out   = pipe_out.R * pipe_out.dx
            HCM = H_out_prev - pipe_out.C * Q_out_prev + R_dx_out * Q_out_prev * abs(Q_out_prev)

            state = getattr(node, "_checkvalve_state", "open")

            if state == "closed":
                # ── riflessione totale: i due pipe si disaccoppiano ──
                Q_v  = 0.0
                H_up = HCP
                H_dn = HCM
            else:
                # ── stato OPEN: quadratica a Kv_open fisso ──
                try:
                    D_cv    = float(node.properties.get("D [m]", "0.5"))
                    Kv_open = float(node.properties.get("Kv_open [-]", "0.0"))
                except ValueError:
                    D_cv, Kv_open = 0.5, 0.0

                if D_cv <= 0:
                    self.log_message.emit(
                        f"  [WARN] CheckValve #{node.node_id}: D [m] <= 0, skip.")
                    continue

                A_cv    = math.pi * D_cv ** 2 / 4.0
                Rv_open = Kv_open / (2.0 * g_sim * A_cv ** 2)

                C_sum = pipe_in.C + pipe_out.C
                dHC   = HCP - HCM

                if abs(Rv_open) < 1e-12:
                    # ── Kv_open=0 ("trasparente", default): la quadratica
                    # collassa a lineare — qui NON dividiamo per 2*Rv_open=0
                    # (è esattamente il bug che avrebbe colpito riusando
                    # _apply_valve_bc tale e quale con questo default) ──
                    Q_v = (dHC / C_sum) if C_sum != 0.0 else 0.0
                elif dHC >= 0:
                    a, b, c = Rv_open, C_sum, -dHC
                    discriminant = b * b - 4 * a * c
                    Q_v = (-b + math.sqrt(max(discriminant, 0.0))) / (2 * a)
                else:
                    a, b, c = Rv_open, -C_sum, dHC
                    discriminant = b * b - 4 * a * c
                    Q_v = (-b - math.sqrt(max(discriminant, 0.0))) / (2 * a)

                H_up = HCP - pipe_in.C  * Q_v
                H_dn = HCM + pipe_out.C * Q_v

            # ── aggiorna estremità pipes ──────────────────────
            pipe_in.Q[pipe_in.N - 1] = Q_v
            pipe_in.H[pipe_in.N - 1] = H_up
            pipe_out.Q[0]             = Q_v
            pipe_out.H[0]             = H_dn

            # ── proprietà in output ────────────────────────────
            node._Q_current  = Q_v
            node._dH_current = H_up - H_dn

            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] CheckValve #{node.node_id}  state={state}  "
                    f"HCP={HCP:.4f}  HCM={HCM:.4f}  Q_v={Q_v:.5f}  "
                    f"H_up={H_up:.4f}  H_dn={H_dn:.4f}")

    # ═══════════════════════════════════════════════════════════════
    #  CheckValve standalone — BC TRANSIENT (automa dinamico Thorley)
    # ═══════════════════════════════════════════════════════════════
    @staticmethod
    def _cv_sample_at(t_buf, v_buf, v_steady, t_target):
        """
        Recupera v al tempo t_target dal buffer secante (t_buf, v_buf), per
        interpolazione lineare fra i due campioni che lo racchiudono.

        Il buffer è campionato a passo 2*dt (macro-step), quindi t_target
        (= t_reverse − decel_window) quasi mai coincide con un campione:
        interpoliamo. Se t_target precede il primo campione bufferizzato, il
        flusso era ancora allo stazionario → si ritorna v_steady (la velocità
        di piena apertura d'inizio transient). Se lo segue (non dovrebbe, è
        sempre ≤ t_reverse) → ultimo campione.
        """
        n = len(t_buf)
        if n == 0:
            return v_steady
        if t_target <= t_buf[0]:
            # prima della finestra bufferizzata: condizioni stazionarie
            return v_steady
        if t_target >= t_buf[-1]:
            return v_buf[-1]
        # ricerca lineare dal fondo (t_target è vicino alla coda: pochi passi)
        for i in range(n - 1, 0, -1):
            if t_buf[i - 1] <= t_target <= t_buf[i]:
                t0, t1 = t_buf[i - 1], t_buf[i]
                v0, v1 = v_buf[i - 1], v_buf[i]
                if t1 == t0:
                    return v1
                w = (t_target - t0) / (t1 - t0)
                return v0 + w * (v1 - v0)
        return v_buf[0]

    def _apply_checkvalve_bc_moc(self, t, debug_step: int = -1):
        """
        BC per il nodo standalone CheckValve nel TRANSITORIO.

        Struttura in due blocchi:
          (1) BLOCCO DINAMICO (nuovo): decide attivamente node._checkvalve_state
              via automa Thorley — buffer secante, rilevamento inversione,
              dv/dt secante ancorata all'inversione, chiamata a
              update_checkvalve_state_dyn(). Transizione monotona: una volta
              "closed" resta "closed" (no reopen). Chiusura solo in reverse.
          (2) BLOCCO IDRAULICO (riuso di _apply_checkvalve_bc_stab): HCP/HCM,
              rami open/closed, aggiornamento estremità pipe. Identico alla
              stabilization; l'unica differenza è che qui lo stato è DECISO
              sopra, non letto passivamente.

        NB — questo è il nodo CheckValve *standalone*. La check integrata nella
        PumpSimp è un altro meccanismo (update_checkvalve_state, soglia v_close
        + isteresi) e NON viene toccata qui.
        """
        g_sim = self.params.gravity
        dt    = self.params.dt

        for node in self.nodes:
            if node.node_type != "CheckValve":
                continue

            # ── guard: topologia (come in stab) ───────────────────
            if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
                self.log_message.emit(
                    f"  [WARN] CheckValve #{node.node_id}: invalid topology "
                    f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
                continue

            pipe_in  = node.pipes_in[0]
            pipe_out = node.pipes_out[0]

            # ── parametri (flat string come per _bc_stab) ─────────
            try:
                D_cv         = float(node.properties.get("D [m]", "0.5"))
                Kv_open      = float(node.properties.get("Kv_open [-]", "0.0"))
                u_o          = float(node.properties.get("u_o [m/s]", "1.0"))
                cv_a         = float(node.properties.get("cv_a", "3.2239"))
                cv_b         = float(node.properties.get("cv_b", "0.7585"))
                decel_window = float(node.properties.get("decel_window [s]", "0.0"))
            except ValueError:
                D_cv, Kv_open, u_o        = 0.5, 0.0, 1.0
                cv_a, cv_b, decel_window  = 3.2239, 0.7585, 0.0

            if D_cv <= 0:
                self.log_message.emit(
                    f"  [WARN] CheckValve #{node.node_id}: D [m] <= 0, skip.")
                continue

            A_cv = math.pi * D_cv ** 2 / 4.0

            # x_max dalla famiglia; Custom (o famiglia ignota) → cap globale
            fam   = node.properties.get("valve_family", "Custom")
            x_max = CHECK_VALVE_X_MAX.get(fam, CHECK_VALVE_X_MAX_CUSTOM)

            # ── init pigro dei campi runtime del buffer secante ───
            # (il reset "ufficiale" è in _launch §3.5; qui solo difesa se
            #  qualche attributo manca — es. nodo creato a runtime)
            if getattr(node, "_cv_t_buf", None) is None:
                node._cv_t_buf = []
                node._cv_v_buf = []
                node._cv_prev_v   = None
                node._cv_reversed = False
                node._cv_dvdt     = 0.0
                node._cv_v_steady = None
                node._cv_clipped  = False
                node._checkvalve_events = getattr(node, "_checkvalve_events", [])

            # ══ (1) BLOCCO DINAMICO — decide lo stato ══════════════
            state = getattr(node, "_checkvalve_state", "open")

            # clipped è un flag PER-STEP (handoff §2.8): vale True solo quando
            # in QUESTO step si sta valutando la soglia Thorley oltre il clip
            # su X. Va riazzerato a ogni step: in forward non si valuta, e
            # dopo la chiusura la valvola è ferma (Q=0, nessun dv/dt) → non
            # c'è alcun clipping in corso. Senza questo reset il flag resterebbe
            # inchiodato all'ultimo valore (quello della chiusura), che è
            # tipicamente True → clipped=1 "eterno" post-chiusura (bug).
            node._cv_clipped = False

            if state == "open":
                # velocità entrante nello step = Q solved al macro-step
                # precedente (node._Q_current), riferita alla valvola.
                # All'inizio transient _Q_current = _Q_current_steady (da
                # _launch) ⇒ base V_steady.
                v_now = (getattr(node, "_Q_current", 0.0) or 0.0) / A_cv

                if node._cv_v_steady is None:
                    node._cv_v_steady = v_now   # V_steady = primo campione

                # aggiorna buffer (t, v) e tienilo corto (basta ~decel_window)
                node._cv_t_buf.append(t)
                node._cv_v_buf.append(v_now)
                t_min_keep = t - decel_window - 2.0 * (2.0 * dt)
                while len(node._cv_t_buf) > 2 and node._cv_t_buf[1] < t_min_keep:
                    node._cv_t_buf.pop(0)
                    node._cv_v_buf.pop(0)

                prev_v = node._cv_prev_v

                # ── rilevamento inversione: prev ≥ 0 e cur < 0 ────
                if (not node._cv_reversed) and prev_v is not None \
                        and prev_v >= 0.0 and v_now < 0.0:
                    node._cv_reversed  = True
                    node._cv_t_reverse = t
                    node._cv_v_reverse = v_now

                    if decel_window <= 0.0:
                        # decel_window = 0 → chiusura DOLCE all'inversione
                        # (Ur = 0, si bypassa la secante). Niente /0.
                        node._cv_dvdt = 0.0
                    else:
                        # secante ancorata all'inversione, su
                        # [t_reverse − decel_window, t_reverse].
                        # ── SCELTA MODELLO (secante): campione a t_initial dal
                        #    buffer (interpolato). Vedi handoff §4 + tooltip
                        #    "rolling window length". Per la lettura letterale
                        #    del §2.5 (V_steady fisso al numeratore), sostituire
                        #    la riga v_init con:  v_init = node._cv_v_steady
                        v_init = self._cv_sample_at(
                            node._cv_t_buf, node._cv_v_buf,
                            node._cv_v_steady, t - decel_window)
                        node._cv_dvdt = (v_now - v_init) / decel_window  # < 0

                node._cv_prev_v = v_now

                # ── una volta invertito: valuta l'automa ogni step con
                #    la dv/dt secante congelata, finché |v| ≥ Ur ──
                if node._cv_reversed:
                    dvdt = node._cv_dvdt
                    new_state, event = update_checkvalve_state_dyn(
                        state, v_now, dvdt, D_cv, u_o, cv_a, cv_b, x_max)

                    # flag clipped (asse ORTOGONALE allo stato): siamo oltre
                    # il confine dei dati misurati su X?
                    if u_o > 0.0 and D_cv > 0.0:
                        X_raw = abs(dvdt) * D_cv / (u_o * u_o)
                        node._cv_clipped = (X_raw > x_max)
                    else:
                        node._cv_clipped = False

                    if event is not None:
                        node._checkvalve_state = new_state
                        state = new_state
                        node._checkvalve_events.append({"t": t, **event})
                        self.log_message.emit(
                            f"  [CV] CheckValve #{node.node_id} CLOSED @ t={t:.4f}s  "
                            f"v={event['v']:.4f}  dv/dt={event['dv_dt']:.4f}  "
                            f"X={event['X']:.4f}  Y={event['Y']:.4f}  Ur={event['Ur']:.4f}"
                            + ("  [CLIPPED]" if node._cv_clipped else ""))

            # ══ (2) BLOCCO IDRAULICO — riuso della matematica di _bc_stab ══
            Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
            H_in_prev = pipe_in.H0[pipe_in.N - 2]
            R_dx_in   = pipe_in.R * pipe_in.dx
            HCP = H_in_prev + pipe_in.C * Q_in_prev - R_dx_in * Q_in_prev * abs(Q_in_prev)

            Q_out_prev = pipe_out.Q0[1]
            H_out_prev = pipe_out.H0[1]
            R_dx_out   = pipe_out.R * pipe_out.dx
            HCM = H_out_prev - pipe_out.C * Q_out_prev + R_dx_out * Q_out_prev * abs(Q_out_prev)

            if state == "closed":
                # riflessione totale: i due pipe si disaccoppiano (dead-end MOC)
                Q_v  = 0.0
                H_up = HCP
                H_dn = HCM
            else:
                # stato OPEN: quadratica a Kv_open fisso (Kv_open=0 → lineare)
                Rv_open = Kv_open / (2.0 * g_sim * A_cv ** 2)
                C_sum   = pipe_in.C + pipe_out.C
                dHC     = HCP - HCM

                if abs(Rv_open) < 1e-12:
                    Q_v = (dHC / C_sum) if C_sum != 0.0 else 0.0
                elif dHC >= 0:
                    aa, bb, cc = Rv_open, C_sum, -dHC
                    discriminant = bb * bb - 4 * aa * cc
                    Q_v = (-bb + math.sqrt(max(discriminant, 0.0))) / (2 * aa)
                else:
                    aa, bb, cc = Rv_open, -C_sum, dHC
                    discriminant = bb * bb - 4 * aa * cc
                    Q_v = (-bb - math.sqrt(max(discriminant, 0.0))) / (2 * aa)

                H_up = HCP - pipe_in.C  * Q_v
                H_dn = HCM + pipe_out.C * Q_v

            # ── aggiorna estremità pipes ──────────────────────────
            pipe_in.Q[pipe_in.N - 1] = Q_v
            pipe_in.H[pipe_in.N - 1] = H_up
            pipe_out.Q[0]             = Q_v
            pipe_out.H[0]             = H_dn

            # ── proprietà in output (base V per lo step successivo) ─
            node._Q_current  = Q_v
            node._dH_current = H_up - H_dn

            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] CheckValve #{node.node_id}  state={state}  "
                    f"HCP={HCP:.4f}  HCM={HCM:.4f}  Q_v={Q_v:.5f}  "
                    f"H_up={H_up:.4f}  H_dn={H_dn:.4f}  reversed={node._cv_reversed}")

    # ── Funzione smistatrice per la pompa in run_simulation
    # ── Se t < tstart chiama _apply_pump_bc_const
    # ── se t > tstart chiama _apply_pump_bc_shutdown oppure _apply_pump_bc_startup
    def _apply_pump_bc_moc(self, t, debug_step=-1):
        for node in self.nodes:
            if node.node_type != "Pump":
                continue
    
            t_start = float(node.properties.get("t start (s)", "0.0"))
            transient_type = node.properties.get("Transient Type", "")
    
            if t <= t_start:
                self._apply_pump_bc_const(node, t, debug_step)   # alpha=1, come stabilization
            elif transient_type.startswith("1"):
                self._apply_pump_bc_shutdown(node, t, debug_step)
            elif transient_type.startswith("2"):
                self._apply_pump_bc_startup(node, t, debug_step)  


    def _apply_pump_bc_const(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Variante per singolo nodo di _apply_pump_bc (stessa logica:
        curve di Suter + fsolve, alpha = n0/nn costante). Usata dalla
        smistatrice _apply_pump_bc_moc quando t <= t_start.
        """
        from scipy.interpolate import interp1d
        from scipy.optimize    import fsolve

        # ── guard: topologia ──────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        # ── parametri nominali ────────────────────────────
        try:
            Qn = float(node.properties["Rated Flow (m³/s)"])
            Hn = float(node.properties["Rated Head (m)"])
            nn = float(node.properties["Rated Speed (rpm)"])
            n0 = float(node.properties["Init. Speed (rpm)"])
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or Hn <= 0 or nn <= 0:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: Qn/Hn/nn not valid, skip.")
            return

        # ── α = velocità adimensionale (costante, t <= t_start) ──
        alpha = n0 / nn

        # ── curve Suter pre-calcolate in _launch() ────────
        theta_arr = node.theta       # np.linspace(0, 2π, 89)
        WH_arr    = node._wh_cached  # (89,)
        WB_arr    = node._wb_cached  # (89,)

        wh_interp = interp1d(theta_arr, WH_arr, kind="linear",
                             fill_value="extrapolate")

        # ── C- (pipe entrante, lato aspirazione, nodo N-1) ──
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        # ── C+ (pipe uscente, lato mandata, nodo 0) ───────
        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        # ── equazione scalare in v = Q/Qn ─────────────────
        C_in  = pipe_in.C
        C_out = pipe_out.C

        def residuo(v):
            v        = float(v)
            theta    = math.pi + math.atan2(v, alpha)
            Hp_suter = Hn * float(wh_interp(theta)) * (alpha**2 + v**2)
            Hp_char  = (HCM - HCP) + (C_in + C_out) * Qn * v
            return Hp_char - Hp_suter

        # stima iniziale: media portate adimensionali al timestep precedente
        v_tent = 0.5 * (Q_in_prev + Q_out_prev) / Qn

        v_sol = float(fsolve(residuo, v_tent)[0])

        # ── portata e carichi ─────────────────────────────
        Q_p   = v_sol * Qn
        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p
        Hp    = H_man - H_asp

        # ── coppia con WB (post-convergenza) ──────────────
        Tn = node.Tn
        if Tn is not None:
            wb_interp = interp1d(theta_arr, WB_arr, kind="linear",
                                 fill_value="extrapolate")
            theta_sol = math.pi + math.atan2(v_sol, alpha)
            torque    = Tn * float(wb_interp(theta_sol)) * (alpha**2 + v_sol**2)
        else:
            torque = None

        # ── aggiorna estremità pipes ──────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        # ── aggiorna stato nodo ────────────────────────────
        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque if torque is not None else 0.0
        node._Nrpm_current   = n0

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Pump #{node.node_id} (const, t<=t_start)  t={t:.4f}  "
                f"α={alpha:.4f}  v={v_sol:.4f}  Q_p={Q_p:.6f} m³/s")

    def _apply_pump_bc_startup(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Pompa in startup (t > t_start, Transient Type = "2"):
        N(t) è imposta da una rampa lineare nota, da Init. Speed a
        Rated Speed con pendenza Speed ramp (rpm/s) — clampata a
        Rated Speed una volta raggiunta. Nessuna integrazione di masse
        rotanti: alpha(t) è un dato, non un'incognita.
        """
        from scipy.interpolate import interp1d
        from scipy.optimize    import fsolve

        # ── guard: topologia ──────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        # ── parametri nominali ────────────────────────────
        try:
            Qn      = float(node.properties["Rated Flow (m³/s)"])
            Hn      = float(node.properties["Rated Head (m)"])
            nn      = float(node.properties["Rated Speed (rpm)"])
            n0      = float(node.properties["Init. Speed (rpm)"])
            ramp    = float(node.properties["Speed ramp (rpm/s)"])
            t_start = float(node.properties.get("t start (s)", "0.0"))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or Hn <= 0 or nn <= 0:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: Qn/Hn/nn not valid, skip.")
            return

        # ── N(t): rampa lineare, clampata a Rated Speed ────
        N_t = min(n0 + ramp * (t - t_start), nn)
        alpha = N_t / nn

        # ── curve Suter pre-calcolate in _launch() ────────
        theta_arr = node.theta       # np.linspace(0, 2π, 89)
        WH_arr    = node._wh_cached  # (89,)
        WB_arr    = node._wb_cached  # (89,)

        wh_interp = interp1d(theta_arr, WH_arr, kind="linear",
                             fill_value="extrapolate")

        # ── C- (pipe entrante, lato aspirazione, nodo N-1) ──
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        # ── C+ (pipe uscente, lato mandata, nodo 0) ───────
        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        C_in  = pipe_in.C
        C_out = pipe_out.C

        def residuo(v):
            v        = float(v)
            theta    = math.pi + math.atan2(v, alpha)
            Hp_suter = Hn * float(wh_interp(theta)) * (alpha**2 + v**2)
            Hp_char  = (HCM - HCP) + (C_in + C_out) * Qn * v
            return Hp_char - Hp_suter

        v_tent = 0.5 * (Q_in_prev + Q_out_prev) / Qn
        v_sol  = float(fsolve(residuo, v_tent)[0])

        Q_p   = v_sol * Qn
        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p
        Hp    = H_man - H_asp

        # ── coppia con WB (post-convergenza) ──────────────
        Tn = node.Tn
        if Tn is not None:
            wb_interp = interp1d(theta_arr, WB_arr, kind="linear",
                                 fill_value="extrapolate")
            theta_sol = math.pi + math.atan2(v_sol, alpha)
            torque    = Tn * float(wb_interp(theta_sol)) * (alpha**2 + v_sol**2)
        else:
            torque = None

        # ── aggiorna estremità pipes ──────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        # ── aggiorna stato nodo ────────────────────────────
        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque if torque is not None else 0.0
        node._Nrpm_current   = N_t

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Pump #{node.node_id} (STARTUP)  t={t:.4f}  "
                f"N(t)={N_t:.2f} rpm  alpha={alpha:.4f}  "
                f"v={v_sol:.4f}  Q_p={Q_p:.6f} m³/s")
            

    # ── Per Simulation - Shutdown ────────────────────────────
    def _apply_pump_bc_shutdown(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Pompa in shutdown (t > t_start, Transient Type = "1"):
        N(t) è incognita, governata dall'equazione delle masse rotanti.

        Schema esplicito (no iterazione tra alpha e v):
          1. v_tent = media delle portate adimensionali al passo precedente
             (stessa stima di partenza usata in _apply_pump_bc_const)
          2. Aggiorna alpha con Eulero esplicito, usando alpha_o e v_o
             (valori "vecchi", al passo precedente) dentro WB(theta_o):
                 alpha = alpha_o - (60*Tn*dt2)/(2*pi*Jp*nn) * (alpha_o²+v_o²) * WB(theta_o)
             dove dt2 = 2*p.dt è il passo fisico del macro-step MoC.
          3. node.speed aggiornato: N_new = alpha * nn
          4. Risolve Q (quindi v) al tempo attuale con caratteristiche + Suter,
             usando il NUOVO alpha appena calcolato (fsolve, come in _apply_pump_bc_const).
          5. Ricalcola il torque con il nuovo v: Torque_new = Tn * WB(theta_new) * (v_new²+alpha²)
        """
        from scipy.interpolate import interp1d
        from scipy.optimize    import fsolve

        # ── guard: topologia ──────────────────────────────
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        # ── parametri nominali ────────────────────────────
        try:
            Qn = float(node.properties["Rated Flow (m³/s)"])
            Hn = float(node.properties["Rated Head (m)"])
            nn = float(node.properties["Rated Speed (rpm)"])
            Jp = float(node.properties["Inertia J [kg·m²]"])
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or Hn <= 0 or nn <= 0 or Jp <= 0:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: Qn/Hn/nn/Jp not valid, skip.")
            return

        Tn = node.Tn
        if Tn is None:
            self.log_message.emit(
                f"  [WARN] Pump #{node.node_id}: Tn cannot be computed, skip.")
            return

        # ── curve Suter pre-calcolate in _launch() ────────
        theta_arr = node.theta       # np.linspace(0, 2π, 89)
        WH_arr    = node._wh_cached  # (89,)
        WB_arr    = node._wb_cached  # (89,)

        wh_interp = interp1d(theta_arr, WH_arr, kind="linear",
                             fill_value="extrapolate")
        wb_interp = interp1d(theta_arr, WB_arr, kind="linear",
                             fill_value="extrapolate")

        # ── stato al passo precedente ──────────────────────
        Q_in_prev  = pipe_in.Q0[pipe_in.N - 2]
        Q_out_prev = pipe_out.Q0[1]
        v_o     = 0.5 * (Q_in_prev + Q_out_prev) / Qn
        alpha_o = node._Nrpm_current / nn

        # ── 1-3. aggiorna alpha (Eulero esplicito, masse rotanti) ──
        dt2 = 2.0 * self.params.dt
        theta_o = math.pi + math.atan2(v_o, alpha_o)
        WB_o    = float(wb_interp(theta_o))

        alpha = alpha_o - (60.0 * Tn * dt2) / (2.0 * math.pi * Jp * nn) * \
                (alpha_o**2 + v_o**2) * WB_o

        N_new = alpha * nn

        # ── 4. risolve v al tempo attuale con caratteristiche + Suter ──
        # ── C- (pipe entrante, lato aspirazione, nodo N-1) ──
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev
               + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        # ── C+ (pipe uscente, lato mandata, nodo 0) ───────
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev
               - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        C_in  = pipe_in.C
        C_out = pipe_out.C

        def residuo(v):
            v        = float(v)
            theta    = math.pi + math.atan2(v, alpha)
            Hp_suter = Hn * float(wh_interp(theta)) * (alpha**2 + v**2)
            Hp_char  = (HCM - HCP) + (C_in + C_out) * Qn * v
            return Hp_char - Hp_suter

        v_sol = float(fsolve(residuo, v_o)[0])

        Q_p   = v_sol * Qn
        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p
        Hp    = H_man - H_asp

        # ── 5. ricalcola torque col nuovo v ────────────────
        theta_sol = math.pi + math.atan2(v_sol, alpha)
        torque    = Tn * float(wb_interp(theta_sol)) * (alpha**2 + v_sol**2)

        # ── aggiorna estremità pipes ──────────────────────
        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        # ── aggiorna stato nodo ────────────────────────────
        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque
        node._Nrpm_current   = N_new

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] Pump #{node.node_id} (SHUTDOWN)  t={t:.4f}  "
                f"alpha_o={alpha_o:.4f}  alpha={alpha:.4f}  N={N_new:.2f} rpm  "
                f"v={v_sol:.4f}  Q_p={Q_p:.6f} m³/s  torque={torque:.2f} Nm")
                
    # ── Questa per Stabilization ──────────────────────       
    def _apply_pump_bc(self, t: float = 0.0, debug_step: int = -1):
        """
        Calcola H e Q alle estremità dei pipes collegati a una Pump.
        Topologia fissa: 1 pipe entrante (pipes_in[0], lato aspirazione)
                         1 pipe uscente  (pipes_out[0], lato mandata)

        Metodo: curve di Suter (Wylie & Streeter, convenzione +π)
            θ = π + atan2(v, α)      v = Q/Qn,  α = n/nn  (costante in stabilization)
            WH(θ) = h / (α² + v²)   con h = Hp/Hn
            → Hp_suter = Hn · WH(θ) · (α² + v²)

        Sistema di 3 equazioni, incognita scalare v = Q/Qn:
            C- (pipe entrante, nodo N-1):
                HCP   = H0[N-2] + C_in  * Q0[N-2] - R_dx_in  * Q0[N-2]*|Q0[N-2]|
                H_asp = HCP - C_in * Q

            C+ (pipe uscente, nodo 0):
                HCM   = H0[1]   - C_out * Q0[1]   + R_dx_out * Q0[1]*|Q0[1]|
                H_man = HCM + C_out * Q

            Prevalenza dalle caratteristiche:
                Hp_char = H_man - H_asp = (HCM - HCP) + (C_in + C_out) * Qn * v

            Equazione scalare (residuo = 0):
                Hp_char - Hp_suter = 0
                → (HCM - HCP) + (C_in + C_out)*Qn*v - Hn*WH(π+atan2(v,α))*(α²+v²) = 0
            → risolta con fsolve

        Coppia (post-convergenza, non nell'equazione):
            torque = Tn · WB(π + atan2(v,α)) · (α² + v²)   [Nm]
        """
        from scipy.interpolate import interp1d
        from scipy.optimize    import fsolve

        for node in self.nodes:
            if node.node_type != "Pump":
                continue

            # ── guard: topologia ──────────────────────────────
            if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
                self.log_message.emit(
                    f"  [WARN] Pump #{node.node_id}: invalid topology "
                    f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
                continue

            pipe_in  = node.pipes_in[0]
            pipe_out = node.pipes_out[0]

            # ── parametri nominali ────────────────────────────
            try:
                Qn = float(node.properties["Rated Flow (m³/s)"])
                Hn = float(node.properties["Rated Head (m)"])
                nn = float(node.properties["Rated Speed (rpm)"])
                n0 = float(node.properties["Init. Speed (rpm)"])
            except (KeyError, ValueError) as e:
                self.log_message.emit(
                    f"  [WARN] Pump #{node.node_id}: missing parameter ({e}), skip.")
                continue

            if Qn <= 0 or Hn <= 0 or nn <= 0:
                self.log_message.emit(
                    f"  [WARN] Pump #{node.node_id}: Qn/Hn/nn not valid, skip.")
                continue

            # ── α = velocità adimensionale (costante in stabilization) ──
            alpha = n0 / nn

            # ── curve Suter pre-calcolate in _launch() ────────
            theta_arr = node.theta       # np.linspace(0, 2π, 89)
            WH_arr    = node._wh_cached  # (89,)
            WB_arr    = node._wb_cached  # (89,)

            wh_interp = interp1d(theta_arr, WH_arr, kind="linear",
                                 fill_value="extrapolate")

            # ── C- (pipe entrante, lato aspirazione, nodo N-1) ──
            Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
            H_in_prev = pipe_in.H0[pipe_in.N - 2]
            R_dx_in   = pipe_in.R * pipe_in.dx
            HCP = (H_in_prev
                   + pipe_in.C * Q_in_prev
                   - R_dx_in * Q_in_prev * abs(Q_in_prev))

            # ── C+ (pipe uscente, lato mandata, nodo 0) ───────
            Q_out_prev = pipe_out.Q0[1]
            H_out_prev = pipe_out.H0[1]
            R_dx_out   = pipe_out.R * pipe_out.dx
            HCM = (H_out_prev
                   - pipe_out.C * Q_out_prev
                   + R_dx_out * Q_out_prev * abs(Q_out_prev))

            # ── equazione scalare in v = Q/Qn ─────────────────
            C_in  = pipe_in.C
            C_out = pipe_out.C

            def residuo(v):
                v       = float(v)
                theta   = math.pi + math.atan2(v, alpha)
                Hp_suter = Hn * float(wh_interp(theta)) * (alpha**2 + v**2)
                Hp_char  = (HCM - HCP) + (C_in + C_out) * Qn * v
                return Hp_char - Hp_suter

            # stima iniziale: media portate adimensionali al timestep precedente
            v_tent = 0.5 * (Q_in_prev + Q_out_prev) / Qn

            v_sol = float(fsolve(residuo, v_tent)[0])

            # ── portata e carichi ─────────────────────────────
            Q_p   = v_sol * Qn
            H_asp = HCP - C_in  * Q_p
            H_man = HCM + C_out * Q_p
            Hp    = H_man - H_asp

            # ── coppia con WB (post-convergenza) ──────────────
            Tn = node.Tn
            if Tn is not None:
                wb_interp = interp1d(theta_arr, WB_arr, kind="linear",
                                     fill_value="extrapolate")
                theta_sol = math.pi + math.atan2(v_sol, alpha)
                torque    = Tn * float(wb_interp(theta_sol)) * (alpha**2 + v_sol**2)
            else:
                torque = None

            # ── aggiorna estremità pipes ──────────────────────
            pipe_in.Q[pipe_in.N - 1] = Q_p
            pipe_in.H[pipe_in.N - 1] = H_asp
            pipe_out.Q[0]             = Q_p
            pipe_out.H[0]             = H_man
            
            # ── aggiorna estremità pipes ──────────────────────
            node._Q_current      = Q_p
            node._Hp_current     = Hp
            node._torque_current = torque if torque is not None else 0.0
            node._Nrpm_current   = n0
            
            if debug_step == 0:
                self.log_message.emit(
                    f"  [DBG] Pump #{node.node_id}  t={t:.4f}  α={alpha:.4f}  "
                    f"v={v_sol:.4f}  Q_p={Q_p:.6f} m³/s")
                self.log_message.emit(
                    f"  [DBG] Pump #{node.node_id}  "
                    f"HCP={HCP:.4f}  HCM={HCM:.4f}  "
                    f"H_asp={H_asp:.4f}  H_man={H_man:.4f}  Hp={Hp:.4f} m")
                if torque is not None:
                    self.log_message.emit(
                        f"  [DBG] Pump #{node.node_id}  torque={torque:.2f} Nm")

    def _apply_pumpsimp_bc(self, t: float = 0.0, debug_step: int = -1):
        """
        Variante stabilization (α = n0/nn costante per tutti i nodi PumpSimp):
        semplice loop che delega a _apply_pumpsimp_bc_const() per ogni nodo —
        stesso pattern usato da _apply_pump_bc / _apply_pump_bc_const per la Pump.
        """
        for node in self.nodes:
            if node.node_type != "PumpSimp":
                continue
            self._apply_pumpsimp_bc_const(node, t, debug_step)

    # ══════════════════════════════════════════════════════════════
    #  Helper puri, riusati da const / trip / start
    # ══════════════════════════════════════════════════════════════
    @staticmethod
    def _pumpsimp_solve_quadratic(a0, a1, a2, alpha, HCP, HCM, C_in, C_out, Q_prev_est):
        """
        Risolve Q dalla parabola omologa H(Q,α), forma chiusa (no fsolve).
        Q≥0: a2·Q² + (a1·α - C_sum)·Q + (a0·α² - HCM + HCP) = 0
             radice non-negativa più vicina a Q_prev_est
        Q<0: ramo tangente lineare (a0·α² + a1·α·Q), se nessuna radice ≥0
        Restituisce (Q_p, branch) — branch è "quad" o "lin", solo per debug.
        """
        C_sum = C_in + C_out
        a_q = a2
        b_q = a1 * alpha - C_sum
        c_q = a0 * alpha ** 2 - HCM + HCP

        Q_p    = None
        branch = "quad"
        if abs(a_q) > 1e-12:
            disc = b_q * b_q - 4.0 * a_q * c_q
            if disc >= 0.0:
                sq = math.sqrt(disc)
                roots = [(-b_q + sq) / (2.0 * a_q), (-b_q - sq) / (2.0 * a_q)]
                candidates = [r for r in roots if r >= 0.0]
                if candidates:
                    Q_p = min(candidates, key=lambda r: abs(r - Q_prev_est))
        else:
            if abs(b_q) > 1e-12:
                r = -c_q / b_q
                if r >= 0.0:
                    Q_p = r

        if Q_p is None:
            branch = "lin"
            b_l = C_sum - a1 * alpha
            c_l = a0 * alpha ** 2 - HCM + HCP
            Q_p = (c_l / b_l) if abs(b_l) > 1e-12 else 0.0
            Q_p = min(Q_p, 0.0)   # il ramo tangente è definito solo per Q<0

        return Q_p, branch

    def _pumpsimp_eff_torque(self, node, Q_p, Hp, alpha, nn, Qn, eta_bep):
        """
        eff(Q,α) — parabola inventata (solo BEP noto, vedi discussione con
        l'utente), centrata su Q/α=Qn per coerenza con l'omologia usata in
        H(Q,α). Clip a [eff_floor, eta_bep]. Torque = P_ass/ω, diagnostico.

        ⚠️ Windage: a Q_p=0 (check valve chiusa) P_idr=0 ⟹ il torque
        idraulico da solo si annulla — ma un rotore che gira a vuoto in
        acqua ferma decelera comunque per attrito disco/windage, che
        dipende dalla velocità di rotazione, non dal flusso. Senza questo
        termine il rotore resterebbe congelato per sempre al regime che
        aveva al momento della chiusura, il che non è fisico (discusso con
        l'utente). Aggiungo quindi un termine resistente sempre attivo:
            T_windage = k_windage · Tn · α · |α|
        quadratico in α (tipico attrito viscoso/turbolento su disco
        rotante) — trascurabile a regime nominale se k_windage è piccolo,
        ma è l'UNICO termine rimasto quando la check valve è chiusa e fa
        davvero decelerare il rotore verso lo zero, in modo asintotico
        (nessun overshoot verso velocità negative). Il segno è sempre
        opposto ad α: frena, non accelera mai.
        ⚠️ k_windage NON è più una costante hardcoded nel codice — è il
        campo "Windage Coeff (-)" del dialog (tab Mechanics), impostato
        dall'utente. Il codice non decide più il valore: solo la forma
        (quadratica in α) resta un'assunzione di modello, il coefficiente
        è responsabilità dell'utente (discusso esplicitamente: non è
        corretto che il codice inventi un numero costruttivo). Default
        dialog 0.02, ma è un default di comodo, non un valore "giusto".
        k_windage = 0 disabilita completamente il termine.

        ⚠️ Clamp fisico: per α→0 l'omologia degenera (handoff §6.2) — Q_p/α
        esplode, eff(Q,α) collassa a eff_floor, e la doppia amplificazione
        (1/eff piccolo × 1/ω piccolo) produce torque non fisici che, iniettati
        nell'ODE esplicita del rotore, generano un loop di retroazione
        instabile (α oscilla, torque oscilla ancora di più). Clampo il
        torque (idraulico + windage) a ±TORQUE_CLAMP_FRAC·Tn (coppia
        nominale, formula classica, indipendente da questa eff(Q,α)
        inventata) — margine per transitori veri, blocca le esplosioni
        numeriche fuori dal dominio di validità.
        """
        TORQUE_CLAMP_FRAC = 3.0
        EFF_FLOOR_FRAC = 0.05
        eff_floor = EFF_FLOOR_FRAC * eta_bep
        if alpha > 1e-6:
            eff = eta_bep * (1.0 - ((Q_p / alpha - Qn) / Qn) ** 2)
        else:
            eff = eff_floor
        eff = max(min(eff, eta_bep), eff_floor)

        omega = 2.0 * math.pi * (alpha * nn) / 60.0
        if omega > 1e-6:
            P_idr  = self.params.density * self.params.gravity * Q_p * Hp
            P_ass  = P_idr / eff
            torque = P_ass / omega
        else:
            torque = 0.0

        try:
            k_windage = float(node.properties.get("Windage Coeff (-)", "0.02"))
        except ValueError:
            k_windage = 0.0

        Tn = node.Tn
        if Tn is not None and Tn > 0:
            torque += k_windage * Tn * alpha * abs(alpha)

            t_max = TORQUE_CLAMP_FRAC * Tn
            torque = max(min(torque, t_max), -t_max)

        return eff, torque

    def _pumpsimp_checkvalve_update(self, node, Q_p, H_asp, H_man, HCP, HCM, area_fwd, a0, alpha,
                                     allow_close=True):
        """
        Applica l'eventuale check valve combinata (automa a stati in
        common_methods.update_checkvalve_state — vedi handoff §7.2).

        Se non abilitata: no-op, restituisce (Q_p, H_asp, H_man) invariati.
        Se abilitata:
            state persistito == "closed" → Q FORZATO a 0 per l'intero step
                (indipendentemente dall'esito della valutazione di riapertura,
                che vale solo dal prossimo step — vedi handoff §7.2/§7.3)
            state persistito == "open"   → Q_p lasciato come già risolto
                dalla BC pompa; si valuta solo la transizione per il prossimo step

        ⚠️ Criterio di riapertura (discusso con l'utente): la check apre se
        H a MONTE della check (lato pompa) > H a VALLE della check (lato
        pipe di mandata) — non H_man - H_asp come nella prima stesura, che
        era sbagliato: in un impianto di sollevamento H_man > H_asp è la
        norma anche a regime, quindi quella condizione si sarebbe soddisfatta
        quasi subito e avrebbe fatto sbattere la valvola (chattering — è
        probabilmente quello che si è visto nel primo test).

        La check sta fisicamente tra la pompa e il pipe di mandata:
            - "monte" = H che la pompa produrrebbe a Q=0 con l'α corrente,
              cioè la testa di chiusura H_asp + a0·α² (curva pompa,
              ramo Q=0 — vedi _pumpsimp_solve_quadratic)
            - "valle" = H del pipe di mandata stesso, cioè HCM (la sola
              caratteristica del pipe, indipendente dalla pompa — è
              esattamente il valore già usato per H_man quando chiusa)
        Nessuna perdita di carico nella check (Kv=0 da aperta, handoff §7.3):
        quando riapre, monte e valle tornano a coincidere nello stesso step
        in cui si risolve di nuovo la BC pompa normalmente.

        ⚠️ allow_close (discusso con l'utente, riferimento Wylie & Streeter
        §11 sul pump start-up, dove la check ha semplicemente una perdita
        di carico costante e non viene mai fatta chiudere durante l'avvio):
        durante uno Start il ramo di chiusura (open→closed, criterio v<v_close)
        va disattivato. Il criterio v<v_close è pensato per rilevare una
        DECELERAZIONE verso l'inversione (firma di un Trip) — ma all'inizio
        di uno Start, Q parte da (quasi) zero e SALE: v basso è normale e
        NON è un reflusso in arrivo. Senza questo interruttore, uno Start che
        parte da stato "open" (caso tipico, mai stata chiusa) scatterebbe
        closed al primissimo step per un falso trigger.
        Il ramo di riapertura (closed→open) resta SEMPRE attivo, anche con
        allow_close=False: copre il caso reale "riavvio dopo un Trip, la
        check era rimasta chiusa, deve riaprire quando la pompa costruisce
        abbastanza testa" — stesso criterio dH, nessuna eccezione.

        node._checkvalve_state viene aggiornato per la chiamata successiva.
        """
        enabled = bool(node.properties.get("check_valve", False))
        if not enabled:
            return Q_p, H_asp, H_man

        try:
            v_close   = float(node.properties.get("Fwd vel to close (m/s)", "0.0"))
            dh_reopen = float(node.properties.get("ΔH to reopen (m)",       "0.0"))
        except ValueError:
            v_close, dh_reopen = 0.0, 0.0

        state = getattr(node, "_checkvalve_state", "open")

        if state == "closed":
            Q_p   = 0.0
            H_asp = HCP
            H_man = HCM
            H_monte_check = H_asp + a0 * alpha ** 2   # testa di chiusura pompa a Q=0
            H_valle_check = H_man                     # H del pipe di mandata, indipendente dalla pompa
            dH = H_monte_check - H_valle_check
            node._checkvalve_state = update_checkvalve_state(
                "closed", v=0.0, dH=dH, v_close=v_close, dh_reopen=dh_reopen)
        elif allow_close:
            v = (Q_p / area_fwd) if area_fwd > 0 else 0.0
            node._checkvalve_state = update_checkvalve_state(
                "open", v=v, dH=0.0, v_close=v_close, dh_reopen=dh_reopen)
        # else: state=="open" e allow_close=False → resta "open", nessuna valutazione

        return Q_p, H_asp, H_man

    # ══════════════════════════════════════════════════════════════
    #  Variante per singolo nodo — t <= t_start, α = n0/nn costante
    #  (usata sia da _apply_pumpsimp_bc che dal dispatcher _moc)
    # ══════════════════════════════════════════════════════════════
    def _apply_pumpsimp_bc_const(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Calcola H e Q alle estremità dei pipes collegati a una PumpSimp.
        Topologia fissa: 1 pipe entrante (pipes_in[0], lato aspirazione)
                         1 pipe uscente  (pipes_out[0], lato mandata)

        Metodo: parabola omologa H(Q,α) = a0·α² + a1·α·Q + a2·Q² (Q≥0),
        ramo tangente lineare per Q<0 (handoff §6.4). α = n0/nn, costante
        (t <= t_start). Nessun fsolve: quadratica in forma chiusa.
        """
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        coeffs = node.pumpsimp_coeffs
        if coeffs is None:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid H(Q) coefficients "
                f"(check Hmax/Qmax/Rated Flow/Rated Head), skip.")
            return
        a0, a1, a2 = coeffs
        if a1 > 0.0 and debug_step == 0:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: H(Q) fit not monotonic "
                f"(a1={a1:.3f}>0, hump near Q=0) — check Hmax/Qmax "
                f"against the rated point.")

        try:
            Qn      = float(node.properties["Rated Flow (m³/s)"])
            nn      = float(node.properties["Rated Speed (rpm)"])
            n0      = float(node.properties["Init. Speed (rpm)"])
            eta_bep = float(node.properties.get("Best Efficiency", "0.7"))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or nn <= 0 or eta_bep <= 0:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: Qn/nn/eta not valid, skip.")
            return

        alpha = n0 / nn

        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        C_in, C_out = pipe_in.C, pipe_out.C
        Q_prev_est  = 0.5 * (Q_in_prev + Q_out_prev)

        Q_p, branch = self._pumpsimp_solve_quadratic(
            a0, a1, a2, alpha, HCP, HCM, C_in, C_out, Q_prev_est)

        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p

        Q_p, H_asp, H_man = self._pumpsimp_checkvalve_update(
            node, Q_p, H_asp, H_man, HCP, HCM, area_fwd=pipe_out.area, a0=a0, alpha=alpha)

        Hp = H_man - H_asp
        eff, torque = self._pumpsimp_eff_torque(node, Q_p, Hp, alpha, nn, Qn, eta_bep)

        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque
        node._Nrpm_current   = n0

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] PumpSimp #{node.node_id} (const, t<=t_start)  t={t:.4f}  "
                f"α={alpha:.4f}  branch={branch}  Q_p={Q_p:.6f} m³/s  "
                f"eff={eff:.4f}  torque={torque:.2f} Nm")

    # ══════════════════════════════════════════════════════════════
    #  Trip — t > t_start, Transient Type = "1"
    #  α incognita, governata dall'equazione delle masse rotanti.
    # ══════════════════════════════════════════════════════════════
    def _apply_pumpsimp_bc_trip(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Pompa in trip (t > t_start, Transient Type = "1"): nessun motore,
        il rotore decelera per sola reazione idraulica.

            J·dω/dt = -T_idraulica
            → α_new = α_o - dt2·T_o / (Jp·ω_n)      (Eulero esplicito)

        dove T_o è il torque diagnostico del passo precedente (già calcolato
        da _pumpsimp_eff_torque, nessuna curva Suter/WB richiesta) e
        dt2 = 2·dt è il passo fisico del macro-step MoC (stessa convenzione
        di _apply_pump_bc_shutdown). Con la check valve chiusa, T_o≈0 per
        costruzione (Q=0 ⟹ P_idr=0) ⟹ α resta congelato automaticamente,
        nessun caso speciale.

        Poi si risolve Q al tempo attuale con la quadratica chiusa usando
        il NUOVO α appena calcolato (stesso ordine logico di
        _apply_pump_bc_shutdown: prima α, poi Q).
        """
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        coeffs = node.pumpsimp_coeffs
        if coeffs is None:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid H(Q) coefficients, skip.")
            return
        a0, a1, a2 = coeffs

        try:
            Qn      = float(node.properties["Rated Flow (m³/s)"])
            nn      = float(node.properties["Rated Speed (rpm)"])
            Jp      = float(node.properties["Inertia J [kg·m²]"])
            eta_bep = float(node.properties.get("Best Efficiency", "0.7"))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or nn <= 0 or Jp <= 0 or eta_bep <= 0:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: Qn/nn/Jp/eta not valid, skip.")
            return

        # ── 1. aggiorna α (Eulero esplicito, masse rotanti) ───────
        omega_n = 2.0 * math.pi * nn / 60.0
        alpha_o = node._Nrpm_current / nn
        T_o     = node._torque_current
        dt2     = 2.0 * self.params.dt

        alpha = alpha_o - (dt2 * T_o) / (Jp * omega_n)
        N_new = alpha * nn

        # ── 2. risolve Q al tempo attuale col nuovo α ─────────────
        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        C_in, C_out = pipe_in.C, pipe_out.C
        Q_prev_est  = 0.5 * (Q_in_prev + Q_out_prev)

        Q_p, branch = self._pumpsimp_solve_quadratic(
            a0, a1, a2, alpha, HCP, HCM, C_in, C_out, Q_prev_est)

        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p

        Q_p, H_asp, H_man = self._pumpsimp_checkvalve_update(
            node, Q_p, H_asp, H_man, HCP, HCM, area_fwd=pipe_out.area, a0=a0, alpha=alpha)

        Hp = H_man - H_asp
        eff, torque = self._pumpsimp_eff_torque(node, Q_p, Hp, alpha, nn, Qn, eta_bep)

        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque
        node._Nrpm_current   = N_new

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] PumpSimp #{node.node_id} (TRIP)  t={t:.4f}  "
                f"α_o={alpha_o:.4f}  α={alpha:.4f}  N={N_new:.2f} rpm  "
                f"branch={branch}  Q_p={Q_p:.6f} m³/s  torque={torque:.2f} Nm  "
                f"checkvalve={getattr(node, '_checkvalve_state', 'n/a')}")

    # ══════════════════════════════════════════════════════════════
    #  Start — t > t_start, Transient Type = "2"
    #  α(t) imposta da rampa nota, nessuna integrazione di masse rotanti.
    # ══════════════════════════════════════════════════════════════
    def _apply_pumpsimp_bc_start(self, node, t: float = 0.0, debug_step: int = -1):
        """
        Pompa in avviamento (t > t_start, Transient Type = "2"): N(t) è
        imposta da una rampa lineare nota, clampata a Rated Speed una volta
        raggiunta — stesso schema di _apply_pump_bc_startup, ma senza
        curve Suter: α(t) è un dato, la Q si risolve con la quadratica chiusa.
        """
        if len(node.pipes_in) != 1 or len(node.pipes_out) != 1:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid topology "
                f"(pipes_in={len(node.pipes_in)}, pipes_out={len(node.pipes_out)}), skip.")
            return

        pipe_in  = node.pipes_in[0]
        pipe_out = node.pipes_out[0]

        coeffs = node.pumpsimp_coeffs
        if coeffs is None:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: invalid H(Q) coefficients, skip.")
            return
        a0, a1, a2 = coeffs

        try:
            Qn      = float(node.properties["Rated Flow (m³/s)"])
            nn      = float(node.properties["Rated Speed (rpm)"])
            n0      = float(node.properties["Init. Speed (rpm)"])
            ramp    = float(node.properties["Speed ramp (rpm/s)"])
            t_start = float(node.properties.get("t start (s)", "0.0"))
            eta_bep = float(node.properties.get("Best Efficiency", "0.7"))
        except (KeyError, ValueError) as e:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: missing parameter ({e}), skip.")
            return

        if Qn <= 0 or nn <= 0 or eta_bep <= 0:
            self.log_message.emit(
                f"  [WARN] PumpSimp #{node.node_id}: Qn/nn/eta not valid, skip.")
            return

        N_t   = min(n0 + ramp * (t - t_start), nn)
        alpha = N_t / nn

        Q_in_prev = pipe_in.Q0[pipe_in.N - 2]
        H_in_prev = pipe_in.H0[pipe_in.N - 2]
        R_dx_in   = pipe_in.R * pipe_in.dx
        HCP = (H_in_prev + pipe_in.C * Q_in_prev
               - R_dx_in * Q_in_prev * abs(Q_in_prev))

        Q_out_prev = pipe_out.Q0[1]
        H_out_prev = pipe_out.H0[1]
        R_dx_out   = pipe_out.R * pipe_out.dx
        HCM = (H_out_prev - pipe_out.C * Q_out_prev
               + R_dx_out * Q_out_prev * abs(Q_out_prev))

        C_in, C_out = pipe_in.C, pipe_out.C
        Q_prev_est  = 0.5 * (Q_in_prev + Q_out_prev)

        Q_p, branch = self._pumpsimp_solve_quadratic(
            a0, a1, a2, alpha, HCP, HCM, C_in, C_out, Q_prev_est)

        H_asp = HCP - C_in  * Q_p
        H_man = HCM + C_out * Q_p

        Q_p, H_asp, H_man = self._pumpsimp_checkvalve_update(
            node, Q_p, H_asp, H_man, HCP, HCM, area_fwd=pipe_out.area, a0=a0, alpha=alpha,
            allow_close=False)   # Start: mai chiudere per v basso in salita, solo riaprire se già chiusa

        Hp = H_man - H_asp
        eff, torque = self._pumpsimp_eff_torque(node, Q_p, Hp, alpha, nn, Qn, eta_bep)

        pipe_in.Q[pipe_in.N - 1] = Q_p
        pipe_in.H[pipe_in.N - 1] = H_asp
        pipe_out.Q[0]             = Q_p
        pipe_out.H[0]             = H_man

        node._Q_current      = Q_p
        node._Hp_current     = Hp
        node._torque_current = torque
        node._Nrpm_current   = N_t

        if debug_step == 0:
            self.log_message.emit(
                f"  [DBG] PumpSimp #{node.node_id} (START)  t={t:.4f}  "
                f"N(t)={N_t:.2f} rpm  α={alpha:.4f}  branch={branch}  "
                f"Q_p={Q_p:.6f} m³/s")

    # ══════════════════════════════════════════════════════════════
    #  Dispatcher — sceglie const / trip / start in base a t e
    #  Transient Type, da chiamare nel loop transient (quando esisterà)
    # ══════════════════════════════════════════════════════════════
    def _apply_pumpsimp_bc_moc(self, t, debug_step=-1):
        for node in self.nodes:
            if node.node_type != "PumpSimp":
                continue

            t_start = float(node.properties.get("t start (s)", "0.0"))
            transient_type = node.properties.get("Transient Type", "")

            if t <= t_start:
                self._apply_pumpsimp_bc_const(node, t, debug_step)
            elif transient_type.startswith("1"):
                self._apply_pumpsimp_bc_trip(node, t, debug_step)
            elif transient_type.startswith("2"):
                self._apply_pumpsimp_bc_start(node, t, debug_step)

    def pause(self):
        self._paused = True
        self.log_message.emit("⏸ Pause.")

    def resume(self):
        self._paused = False
        self.log_message.emit("▶ Restart.")

    def stop(self):
        self._paused = False
        self._running = False

# ═══════════════════════════════════════════════════════════════
#  SimulationDialog
# ═══════════════════════════════════════════════════════════════
class SimulationDialog(QDialog):
    """
    Dialog di monitoraggio simulazione.
    Layout:
      ┌─ params panel (fisso, non scrolla) ──────────────────┐
      │  T_sim  dt  resolution  density  gravity             │
      ├─ pyqtgraph placeholder ──────────────────────────────┤
      │  (grafico live)                                      │
      ├─ progress bar ───────────────────────────────────────┤
      │  ████████░░░░  step 450 / 1000                       │
      ├─ log QTextEdit ──────────────────────────────────────┤
      │  scrollabile                                         │
      ├─ bottoni ────────────────────────────────────────────┤
      │  [⏸ Pause]  [▶ Resume]  [⏹ Stop]  [✖ Close]      │
      └──────────────────────────────────────────────────────┘
    """

    # Segnale della DIALOG, non del worker: viene emesso da
    # _accept_steady_state(), che gira nel thread GUI. Emettere qui un
    # segnale del worker (che vive nel thread di simulazione) faceva si'
    # che PySide6 accodasse la chiamata a un event loop gia' chiuso, e lo
    # slot non veniva mai eseguito.
    steady_state_accepted = Signal()

    def __init__(self, worker: SimulationWorker,
                 params: SimulationParams, mode: SimMode,
                 parent=None, plot_node=None, plot_pipe=None):
        super().__init__(parent)
        
        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)
        
        self.worker = worker
        self.mode = mode
        self.plot_node = plot_node   # NodeItem o None
        self.plot_pipe = plot_pipe   # PipeItem o None
        self.setWindowTitle("Simulation Monitor")
        
        MODE_LABELS = {
            SimMode.STABILIZATION: ("Stabilization — Steady State",   P["accent"]),
            SimMode.TRANSIENT:     ("Transient Simulation — MoC",     P["accent"]),
        }
        title_text, title_color = MODE_LABELS[mode]
        self.setWindowTitle(title_text.replace("️  ", " — ").split("—")[1].strip())
        
        mode_label = QLabel(title_text)
        # Banner River Slate: fondo tenue, testo in accento.
        # Stesso padding/raggio/corpo di prima → stessa altezza.
        mode_label.setStyleSheet(
            f"color: {title_color}; background-color: {P['info_bg']}; "
            f"font-size: 9pt; font-weight: bold; "
            f"padding: 6px; border-radius: 4px;")
        mode_label.setAlignment(Qt.AlignCenter)
        
        #self.setMinimumSize(700, 750)
        self.resize(int(self.sf*980), int(self.sf*1080))

        main_layout = QVBoxLayout(self)
        main_layout.insertWidget(0, mode_label)   # in cima a tutto    
        main_layout.setSpacing(int(self.sf*10))

        # ── 1. params panel (fisso) ───────────────────────────
        params_group = QGroupBox("Simulation Parameters")
        params_layout = QHBoxLayout(params_group)
        params_layout.setSpacing(int(self.sf*26))

        def _param_label(label, value, unit):
            w = QWidget()
            vb = QVBoxLayout(w)
            vb.setContentsMargins(0, 0, 0, 0)
            vb.setSpacing(int(self.sf*2))
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setAlignment(Qt.AlignCenter)
            val = QLabel(f"{value} {unit}")
            val.setAlignment(Qt.AlignCenter)
            val.setStyleSheet(f"color: {P['accent']}; font-size: 8pt;")
            vb.addWidget(lbl)
            vb.addWidget(val)
            return w

        params_layout.addWidget(
            _param_label("T sim",      params.sim_time,       "[s]"))
        params_layout.addWidget(
            _param_label("dt",         params.dt,             "[s]"))
        params_layout.addWidget(
            _param_label("Save every", params.sol_resolution, "steps"))
        params_layout.addWidget(
            _param_label("Density",    params.density,        "[kg/m³]"))
        params_layout.addWidget(
            _param_label("Gravity",    params.gravity,        "[m/s²]"))
        main_layout.addWidget(params_group)

        # ── 2. pyqtgraph widget ────────────────────────────────
        self.graph_widget = pg.PlotWidget()
        self.graph_widget.setMaximumHeight(int(self.sf*400))
        theme.style_plot(self.graph_widget)   # sfondo chiaro, assi River Slate
        self.graph_widget.showGrid(x=True, y=True, alpha=0.3)
        self.graph_widget.setLabel("bottom", "step")

        if mode == SimMode.STABILIZATION:
            self.graph_widget.setLabel("left", "εQ", units="m³/s")
            self.graph_widget.setLogMode(y=True)

        elif mode == SimMode.TRANSIENT:
            self.graph_widget.setLogMode(y=False)
            self.graph_widget.setLabel("left", "H", units="m")
        
            if plot_node is not None:
                plot_key = NODE_PLOT_KEY.get(plot_node.node_type, "H")
                desc = f"{plot_key} — {plot_node.name}"
            elif plot_pipe is not None:
                desc = f"H upstream — {plot_pipe.node_out.name} → {plot_pipe.node_in.name}"
            else:
                desc = "no selection"
        
            self._desc_text = pg.TextItem(
                text=desc,
                color=P["muted"],
                anchor=(0, 0))
            self._desc_text.setFont(QFont("Monospace", 10))
            self._desc_text.setParentItem(
                self.graph_widget.getPlotItem().getViewBox())
            self._desc_text.setPos(int(self.sf*10), int(self.sf*10))

        main_layout.addWidget(self.graph_widget)
        
        # TEMPORARY --------------------------------------------
        self._steps_hist = []
        self._t_hist     = []   # stabilization — resta invariato
        if mode == SimMode.TRANSIENT and (plot_node is not None or plot_pipe is not None):
            n_steps    = int(params.sim_time / params.dt)
            n_macro    = n_steps // 2
            save_every = max(1, params.sol_resolution // 2)
            n_saved    = math.ceil(n_macro / save_every)
            self._plot_x = np.arange(n_saved, dtype=float)
            self._plot_y = np.full(n_saved, np.nan)
            self.curve = self.graph_widget.plot(
                [], [], pen=pg.mkPen("#3498db", width=2),
                connect="finite")
        else:
            # stabilization — comportamento invariato
            self._plot_x = None
            self._plot_y = None
            self.curve = self.graph_widget.plot(
                [], [], pen=pg.mkPen("#3498db", width=2))
                #main_layout.addWidget(self.graph_widget)

        # ── 3. progress bar ───────────────────────────────────
        pb_layout = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("step %v / %m")
        self.step_label = QLabel("step 0 / 0")
        self.step_label.setMinimumWidth(int(self.sf*120))
        self.step_label.setVisible(False)
        pb_layout.addWidget(self.progress_bar)
        pb_layout.addWidget(self.step_label)
        main_layout.addLayout(pb_layout)

        # ── 4. log ────────────────────────────────────────────
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(int(self.sf*120))
        self.log.setStyleSheet(
            "background-color: #1e1e1e; color: #d4d4d4; "
            "font-family: Consolas, monospace; font-size: 9pt;")
        main_layout.addWidget(self.log)

        # ── 5. bottoni ────────────────────────────────────────
        btn_layout = QHBoxLayout()
        self.btn_pause  = QPushButton(_svg_icon(_ICON_PAUSE),  "Pause")
        self.btn_resume = QPushButton(_svg_icon(_ICON_RESUME), "Resume")
        self.btn_stop   = QPushButton(_svg_icon(_ICON_STOP),   "Stop")
        self.btn_accept = QPushButton(_svg_icon(_ICON_ACCEPT), "Accept")
        self.btn_close  = QPushButton(_svg_icon(_ICON_CLOSE),  "Close")
        
        for btn in (self.btn_pause, self.btn_resume, self.btn_stop,
            self.btn_accept, self.btn_close):
            btn.setIconSize(QSize(int(self.sf*28), int(self.sf*28)))

        self.btn_resume.setEnabled(False)   # disabilitato finché non si mette in pausa
        self.btn_close.setEnabled(False)    # abilitato solo a fine simulazione
        self.btn_accept.setEnabled(False)   # abilitato solo a fine calcolo

        # Pulsanti neutri River Slate; Accept è l'azione principale
        # (accento pieno), Stop resta neutro ma va in rosso in hover.
        # Nessun padding, come prima: la taglia la decide setMinimumHeight.
        for btn, kind in [
            (self.btn_pause,  "neutral"),
            (self.btn_resume, "neutral"),
            (self.btn_stop,   "danger"),
            (self.btn_accept, "primary"),
            (self.btn_close,  "neutral"),
        ]:
            btn.setMinimumHeight(int(self.sf*48))   # era sf*34: pulsanti più alti
            btn.setStyleSheet(theme.button_qss(None, kind=kind, radius=4))
            btn_layout.addWidget(btn)

        main_layout.addLayout(btn_layout)

        # ── 6. connetti signal worker → dialog ────────────────
        worker.progress.connect(self._on_progress)
        worker.log_message.connect(self._on_log)
        worker.finished.connect(self._on_finished)
        worker.error.connect(self._on_error)
        worker.stabilization_index.connect(self._on_stabilization_index)
        
        if mode == SimMode.TRANSIENT:
            if plot_node is not None:
                worker.timestep_done.connect(self._on_timestep_done_node)
            elif plot_pipe is not None:
                worker.timestep_done.connect(self._on_timestep_done_pipe)
                
        # ── 7. connetti bottoni ───────────────────────────────
        self.btn_pause.clicked.connect(self._pause)
        self.btn_resume.clicked.connect(self._resume)
        self.btn_stop.clicked.connect(self._stop)
        self.btn_close.clicked.connect(self.accept)
        self.btn_accept.clicked.connect(self._accept_steady_state)

    def _on_timestep_done_pipe(self, step: int, t: float):
        if self.plot_pipe is None:
            return
        idx = step
        if idx < len(self._plot_y):
            self._plot_y[idx] = float(self.plot_pipe.H_history[idx, 0])  # 0=upstream
            self.curve.setData(self._plot_x[:idx+1], self._plot_y[:idx+1])

    def _on_timestep_done_node(self, step: int, t: float):
        if self.plot_node is None:
            return
        plot_key = NODE_PLOT_KEY.get(self.plot_node.node_type, "H")
        h_array  = self.plot_node.state.get(plot_key, None)
        if h_array is None or len(h_array) == 0:
            return
        idx = step
        if idx < len(self._plot_y):
            self._plot_y[idx] = float(h_array[idx])
            # plotta solo i punti già calcolati (fino a idx)
            self.curve.setData(self._plot_x[:idx+1], self._plot_y[:idx+1])

    # ── slot ──────────────────────────────────────────────────
    def _on_stabilization_index(self, step: int, eps_q: float):
        self._steps_hist.append(step)
        self._t_hist.append(eps_q)      # stesso buffer, contenuto diverso — o rinominalo se preferisci chiarezza
        self.curve.setData(self._steps_hist, self._t_hist)   

    def accept(self):
        if self.mode == SimMode.STABILIZATION and self.btn_accept.isEnabled():
            reply = QMessageBox.question(
                self, "Steady state not accepted",
                "You have not clicked 'Accept'. The result will not be saved.\n"
                "Close anyway?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.No:
                return
        super().accept()   # chiama l'accept() originale di QDialog, che chiude la finestra

    def _on_progress(self, step: int, total: int):
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(step)
        self.step_label.setText(f"step {step} / {total}")

    def _accept_steady_state(self):
        if self.mode == SimMode.TRANSIENT:
            reply = QMessageBox.question(
                self, "Set new initial state",
                "You are about to overwrite the steady state with the "
                "end-of-simulation state.\n"
                "The next transient will start from this state.\n\n"
                "Continue?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.No:
                return
        for pipe in self.worker.pipes:
            pipe.snapshot_steady_state()
            if self.mode == SimMode.STABILIZATION:
                # nuovo regime stabilito da zero → l'inviluppo del
                # transitorio precedente non è più riferito a questo
                # H_steady: invalidalo, non lasciarlo come dato orfano
                pipe.H_env_max = None
                pipe.H_env_min = None
                pipe.H_snapshots = None
        for node in self.worker.nodes:
            node.snapshot_steady_state()
        # era: self.worker.stabilization_converged.emit() — vedi commento
        # sulla dichiarazione di steady_state_accepted.
        self.steady_state_accepted.emit()
        self.btn_accept.setEnabled(False)

    def _on_log(self, msg: str):
        self.log.append(msg)
        # autoscroll
        self.log.verticalScrollBar().setValue(
            self.log.verticalScrollBar().maximum())

    def _on_finished(self):
        self.btn_pause.setEnabled(False)
        self.btn_resume.setEnabled(False)
        self.btn_stop.setEnabled(False)
        self.btn_close.setEnabled(True)
        self.btn_accept.setEnabled(True)
        if self.mode == SimMode.STABILIZATION:
            self.btn_accept.setText("Accept")
        else:
            self.btn_accept.setText("Accept")
        #self.scene.steady_state_valid = True

    def _on_error(self, msg: str):
        self.log.append(f"<span style='color:#e74c3c'>❌ ERROR: {msg}</span>")
        self._on_finished()

    def _pause(self):
        self.worker.pause()
        self.btn_pause.setEnabled(False)
        self.btn_resume.setEnabled(True)

    def _resume(self):
        self.worker.resume()
        self.btn_pause.setEnabled(True)
        self.btn_resume.setEnabled(False)

    def _stop(self):
        self.worker.stop()

    def closeEvent(self, event):
        if self.btn_close.isEnabled():
            event.accept()
        else:
            QMessageBox.information(self, "Simulation in progress",
                "Wait for the simulation to finish, or press Stop.")
            event.ignore()
