# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

import math
import pandas as pd
import numpy as np
import openpyxl


"""
PRV – Pressure Relief Valve
Modello numerico: macchina a stati + calcolo Kv con slew rate
 
Stati:
    "closed"  – valvola chiusa,  Kv = 0
    "opening" – valvola in apertura
    "open"    – valvola a piena apertura, Kv = kv_max
    "closing" – valvola in chiusura
 
Flusso per ogni timestep (chiamante):
    1. update_state(...)  → nuovo state
    2. kv_relief(...)     → kv_new già filtrato da slew rate
    3. Q = kv_new * sqrt(max(dp, 0))
"""
 
# ── epsilon per confronti su Kv ───────────────────────────────────────────────

 
 
# ══════════════════════════════════════════════════════════════════════════════
#  update_state  –  transizioni della macchina a stati
#  Da chiamare PRIMA di kv_relief() ad ogni timestep
# ══════════════════════════════════════════════════════════════════════════════
def update_state(state, dp, kv_current, p_set, p_reseat, kv_max): #, non_reclosing):
    _EPS = 1e-9
    """
    Calcola il nuovo stato della valvola in base alle condizioni istantanee.

    Argomenti:
        state         – stato corrente ("closed"|"opening"|"open"|"closing")
        dp            – differenza di pressione istantanea [bar]
        kv_current    – Kv al timestep corrente (già aggiornato da slew rate)
        p_set         – pressione di apertura [bar]
        p_reseat      – pressione di richiusura [bar]
        kv_max        – Kv a piena apertura
        non_reclosing – bool: se True la valvola non richiude una volta aperta

    Restituisce:
        new_state (str)
    """

    if state == "closed":
        if dp > p_set:
            return "opening"
        return "closed"

    elif state == "opening":
        if kv_current >= kv_max - _EPS:
            return "open"
        if dp <= p_reseat: # and not non_reclosing:
            return "closing"
        if dp <= p_set: # and not non_reclosing:
            return "closing"
        return "opening"

    elif state == "open":
        if dp <= p_reseat: # and not non_reclosing:
            return "closing"
        return "open"

    elif state == "closing":
        if kv_current <= _EPS:
            return "closed"
        if dp > p_set:
            return "opening"
        return "closing"

    # fallback (non dovrebbe mai accadere)
    return "closed"
 
 
# ══════════════════════════════════════════════════════════════════════════════
#  _kv_target  –  Kv stazionario dalla curva con isteresi (no slew rate)
# ══════════════════════════════════════════════════════════════════════════════
def _kv_target(dp, state, p_set, p_reseat, kv_max, ramp_w):
    """
    Kv "istantaneo" dalla curva caratteristica, dato lo stato corrente.
    Non tiene conto dello slew rate (quello viene applicato in kv_relief()).
 
    Il ramo attivo dipende dallo stato:
        "closed"  / "opening" → ramo apertura  (soglia p_set)
        "open"    / "closing" → ramo chiusura  (soglia p_reseat)
    """
 
    if state in ("closed", "opening"):
        p_start = p_set
    else:
        p_start = p_reseat
 
    if dp < p_start:
        return 0.0
 
    if ramp_w <= 0:
        return kv_max
 
    if dp < p_start + ramp_w:
        return kv_max * (dp - p_start) / ramp_w
 
    return kv_max
 
 
# ══════════════════════════════════════════════════════════════════════════════
#  kv_relief  –  Kv filtrato da slew rate
#  Funzione principale da chiamare ogni timestep DOPO update_state()
# ══════════════════════════════════════════════════════════════════════════════
def kv_relief(dp, state, kv_current, dt,
              p_set, p_reseat, kv_max, ramp_w,
              tau_open, tau_close,
              slew_active=True):
    """
    Calcola il nuovo Kv per il timestep corrente, già filtrato dallo slew rate.
 
    Argomenti dinamici (cambiano ogni timestep):
        dp         – differenza di pressione istantanea [bar]
        state      – stato corrente (aggiornato da update_state)
        kv_current – Kv al timestep precedente
        dt         – passo temporale [s]
 
    Parametri valvola (costanti):
        p_set      – pressione di apertura [bar]
        p_reseat   – pressione di richiusura [bar]
        kv_max     – Kv a piena apertura
        ramp_w     – ampiezza rampa [bar]
        tau_open   – costante di tempo slew rate in apertura [s]
        tau_close  – costante di tempo slew rate in chiusura [s]
 
    Flag:
        slew_active – False → Kv segue istantaneamente il target
 
    Restituisce:
        kv_new (float) – Kv aggiornato, clampato in [0, kv_max]
    """
 
    # valvola chiusa: Kv forzato a 0 senza slew rate
    if state == "closed":
        return 0.0
 
    # valvola completamente aperta: Kv forzato a kv_max senza slew rate
    if state == "open":
        return kv_max
 
    # Kv target dalla curva caratteristica
    target = _kv_target(dp, state, p_set, p_reseat, kv_max, ramp_w)
 
    # slew rate disattivo: salto istantaneo al target
    if not slew_active:
        return float(np.clip(target, 0.0, kv_max))
 
    # slew rate attivo: filtro del primo ordine esatto  Kv(t) = target + (Kv0 - target)*e^(-dt/tau)
    if target > kv_current:
        tau = tau_open  if tau_open  > 0 else 1e-9
    else:
        tau = tau_close if tau_close > 0 else 1e-9
 
    kv_new = target + (kv_current - target) * np.exp(-dt / tau)
    
    return float(np.clip(kv_new, 0.0, kv_max))


"""
Check Valve combinata con PumpSimp
Modello: automa binario con isteresi (schema classico "check valve combinata con la pompa"
della letteratura sui transitori)

Stati:
    "open"   – check aperta, trasparente (Kv=0), la BC pompa risolve normalmente
    "closed" – check chiusa, Q=0 imposto al nodo

Flusso per ogni timestep (chiamante, in sim_worker):
    1. se state == "open":
           risolvi la BC PumpSimp normalmente → ottieni Q
           v = Q / area_pipe   (area della pipe di mandata)
           new_state = update_checkvalve_state("open", v=v, dH=0.0,
                                                v_close=..., dh_reopen=...)
       se state == "closed":
           imponi Q = 0 alle estremità pipe (niente BC pompa)
           calcola H_man, H_asp dalle sole caratteristiche (Q=0)
           dH = H_man - H_asp
           new_state = update_checkvalve_state("closed", v=0.0, dH=dH,
                                                v_close=..., dh_reopen=...)
    2. node._checkvalve_state = new_state  (persistito allo step successivo)

Nessuna dipendenza da NodeItem/pipe: la funzione riceve solo gli scalari
già calcolati dal chiamante — stesso principio di update_state() per la PRV.
"""
# ══════════════════════════════════════════════════════════════════════════════
#  update_checkvalve_state – transizioni della macchina a stati (check valve)
# ══════════════════════════════════════════════════════════════════════════════
def update_checkvalve_state(state, v, dH, v_close, dh_reopen):
    """
    Calcola il nuovo stato della check valve in base alle condizioni istantanee.

    Argomenti:
        state     – stato corrente ("open"|"closed")
        v         – velocità istantanea nel verso normale di pompaggio [m/s]
                    (Q/area_pipe). Letta solo se state=="open"; se state=="closed"
                    il valore passato non viene usato (può essere 0.0).
        dH        – H_mandata - H_aspirazione istantaneo [m], calcolato dalle
                    sole caratteristiche con Q=0 imposto. Letto solo se
                    state=="closed"; se state=="open" il valore passato non
                    viene usato (può essere 0.0).
        v_close   – soglia di velocità in avanti sotto la quale la check chiude
                    [m/s]. Tipicamente positiva piccola (la valvola comincia a
                    chiudere mentre il flusso decelera ancora in avanti).
        dh_reopen – ΔH minimo per la riapertura [m] — isteresi, evita il
                    flutter numerico (apri/chiudi ad ogni timestep).

    Restituisce:
        new_state (str)
    """
    if state == "open":
        if v < v_close:
            return "closed"
        return "open"

    elif state == "closed":
        if dH > dh_reopen:
            return "open"
        return "closed"

    # fallback (non dovrebbe mai accadere) — valvola normalmente aperta
    return "open"


# ══════════════════════════════════════════════════════════════════════════════
#  CheckValve STANDALONE — automa dinamico (Thorley)
#  ------------------------------------------------------------------------------
#  Modello DIVERSO e SEPARATO da update_checkvalve_state() qui sopra, che serve
#  alla check integrata nella PumpSimp (criterio a soglia di velocità assoluta
#  v_close + isteresi dh_reopen). Quella NON si tocca; questa è per il nodo
#  CheckValve indipendente.
#
#  Modello (vedi handoff teoria Ur/uo):
#    - automa BINARIO: "open" | "closed"
#    - transizione MONOTONA: una volta "closed" resta "closed" per tutto il
#      transitorio. Il reopen NON è modellato (decisione di progetto).
#    - la chiusura avviene SOLO in flusso invertito (v < 0): finché il flusso è
#      in avanti, anche calante, la spinta idrodinamica tiene il disco aperto.
#    - soglia di chiusura DINAMICA da curva Thorley Y = a·X^b, con
#          X = (dv/dt)·D / u_o²        (decelerazione adimensionale)
#          Y = v_reverse,close / u_o   (vel. inversione adim. alla chiusura)
#      ricalcolata ad ogni step in funzione della decelerazione corrente dv/dt.
#      Ur_soglia = Y · u_o  è la velocità di inversione (in modulo) oltre la
#      quale il disco si considera chiuso a questo ritmo di decelerazione.
#
#  Semplificazioni note (stessa direzione del warning u_o in stabilization: il
#  modello è ottimistico, mai il contrario):
#    - disco trattato come tutto-aperto (Kv_open) fino al trigger, poi chiusura
#      istantanea: la fase di chiusura parziale prima dell'inversione non esiste.
#
#  NOTA sul clip (scelta di progetto): la curva NON viene estrapolata su X oltre
#  il range dei dati misurati. Un clip su Y=1.0 era stato considerato ma è
#  arbitrario; un no-clip totale rende la soglia Ur fisicamente irraggiungibile
#  alle alte decelerazioni (per famiglie ripide il disco di fatto non chiude mai
#  sul reverse). La soluzione: clippare X a x_max = massimo X coperto dai dati
#  misurati della famiglia (resources.CHECK_VALVE_X_MAX; per Custom un cap
#  globale CHECK_VALVE_X_MAX_CUSTOM). Oltre quel confine la soglia si congela al
#  suo ultimo valore attendibile invece di estrapolare un fit senza dati sotto.
#  Il chiamante risolve famiglia → x_max e lo passa; x_max=None ⇒ nessun clip.
# ══════════════════════════════════════════════════════════════════════════════
def checkvalve_thorley_threshold(dv_dt, D, u_o, a, b, x_max=None):
    """
    Velocità di inversione-soglia Ur [m/s] prevista dalla curva Thorley
    Y = a·X^b per la decelerazione corrente.

    Stessa identica matematica del preview grafico (_plot_checkvalve_curve),
    così la curva che l'utente vede e quella che governa la chiusura coincidono.

    Argomenti:
        dv_dt – decelerazione del fluido nella valvola [m/s²]. Convenzione: in
                decelerazione dv/dt < 0. Qui si usa la sua ENTITÀ (modulo): la
                curva è definita per X ≥ 0. Un dv_dt ≥ 0 (fluido che accelera o
                fermo) dà X = 0 → Y = 0 → soglia 0 (nessuna severità prevista).
        D     – diametro della valvola [m].
        u_o   – velocità stazionaria di piena apertura (= vo del paper) [m/s],
                fattore di normalizzazione di ENTRAMBI gli assi X e Y.
        a, b  – coefficienti del fit power-law Y = a·X^b.
        x_max – X massimo oltre cui NON estrapolare (clip): se X supera x_max,
                si valuta la curva in x_max (soglia congelata). None ⇒ nessun
                clip (estrapolazione libera). Il chiamante lo risolve dalla
                famiglia (resources.CHECK_VALVE_X_MAX / _CUSTOM).

    Restituisce:
        Ur (float ≥ 0) – velocità di inversione-soglia [m/s]. È già in modulo:
        il chiamante la confronta con |v| quando v < 0.

    Casi degeneri (u_o ≤ 0 o D ≤ 0): dati non validi per normalizzare la curva
    → restituisce 0.0 (soglia nulla, il disco chiuderà appena il flusso si
    inverte). Coerente col fatto che senza un u_o valido la curva dinamica non
    è definita.
    """
    if u_o is None or D is None or u_o <= 0.0 or D <= 0.0:
        return 0.0
    decel = abs(dv_dt)          # X definita per decelerazione ≥ 0
    if decel <= 0.0:
        return 0.0
    X = decel * D / (u_o * u_o)
    if x_max is not None and X > x_max:
        X = x_max               # clip: non estrapolo oltre i dati misurati
    Y = a * (X ** b)
    if Y < 0.0:                 # a>0 e X≥0 ⇒ non dovrebbe accadere; guardia
        Y = 0.0
    return Y * u_o


def update_checkvalve_state_dyn(state, v, dv_dt, D, u_o, a, b, x_max=None):
    """
    Automa dinamico della CheckValve standalone (vedi blocco commento sopra).

    Da chiamare ad ogni timestep del transitorio, PRIMA di risolvere la BC con
    lo stato risultante (il nuovo stato vale dallo step corrente in poi).

    Argomenti:
        state – stato corrente ("open" | "closed").
        v     – velocità istantanea nella valvola [m/s] = Q_check / A_valve,
                stessa base di u_o. Positiva nel verso normale di flusso,
                negativa in flusso invertito.
        dv_dt – decelerazione del fluido nella valvola [m/s²] (< 0 in
                decelerazione). Vedi checkvalve_thorley_threshold.
        D, u_o, a, b – parametri della curva Thorley.
        x_max – clip su X (vedi checkvalve_thorley_threshold); None ⇒ nessun clip.

    Restituisce:
        (new_state, event) dove:
          new_state – "open" | "closed"
          event     – None se nessuna transizione a questo step, altrimenti un
                      dict diagnostico con i numeri del trigger:
                        {"v", "dv_dt", "X", "Y", "Ur"}
                      (da loggare / accodare a _checkvalve_events dal chiamante).
                      Nota: X e Y qui sono i valori CLIPPATI (post cap), coerenti
                      con la soglia Ur effettivamente usata.

    Nota: transizione monotona. Se state == "closed" resta "closed" e non fa
    alcun calcolo (il disco non si riapre in questo modello).
    """
    if state == "closed":
        return "closed", None

    # state == "open": chiusura possibile SOLO in flusso invertito
    if v >= 0.0:
        return "open", None

    Ur = checkvalve_thorley_threshold(dv_dt, D, u_o, a, b, x_max)
    if abs(v) >= Ur:
        # ricostruisco X e Y (CLIPPATI) solo per la diagnostica dell'evento
        if u_o and u_o > 0.0 and D and D > 0.0:
            X = abs(dv_dt) * D / (u_o * u_o)
            if x_max is not None and X > x_max:
                X = x_max
            Y = Ur / u_o
        else:
            X = 0.0
            Y = 0.0
        event = {"v": v, "dv_dt": dv_dt, "X": X, "Y": Y, "Ur": Ur}
        return "closed", event

    return "open", None


def turbine_xlsx_quick_check(path: str) -> bool:
    """
    Controllo economico: il file ha i due worksheet richiesti
    (N11_Q11, N11_T11)? NON valida il contenuto — usato per filtrare
    la lista di file .xlsx candidati nella combobox 'hillchart' della
    dialog Turbina. Il controllo approfondito sul singolo file
    selezionato è in validate_turbine_curve_file (separato, più costoso,
    chiamato solo su un file alla volta).
    """
    try:
        wb = openpyxl.load_workbook(path, read_only=True)
        ok = {"N11_Q11", "N11_T11"}.issubset(set(wb.sheetnames))
        wb.close()
        return ok
    except Exception:
        return False


def validate_turbine_curve_file(path: str) -> list[str]:
    """
    Controllo approfondito sul singolo file selezionato dall'utente.
    Ritorna la lista di TUTTI gli errori trovati (vuota = file valido),
    stesso criterio già usato per StrokeLawTable.read_stroke_law():
    niente fallback silenziosi, l'utente vede subito tutto quello
    che non va in un colpo solo.
    """
    errors = []
    REQUIRED_SHEETS = {"N11_Q11", "N11_T11"}

    try:
        wb = openpyxl.load_workbook(path, read_only=True)
        sheetnames = set(wb.sheetnames)
        wb.close()
    except Exception as e:
        return [f"Cannot open the Excel file: {e}"]

    missing = REQUIRED_SHEETS - sheetnames
    if missing:
        errors.append(f"Missing worksheets: {', '.join(sorted(missing))}")
        return errors  # senza i fogli giusti non ha senso continuare

    axes = {}  # sheet_name -> (y_axis, N11_axis)
    for sheet in REQUIRED_SHEETS:
        try:
            df = pd.read_excel(path, sheet_name=sheet, index_col=0)
        except Exception as e:
            errors.append(f"Sheet '{sheet}': read error ({e})")
            continue

        if df.shape[0] < 2 or df.shape[1] < 2:
            errors.append(
                f"Sheet '{sheet}': matrix too small "
                f"(minimum 2×2, found {df.shape[0]}×{df.shape[1]})")
            continue

        try:
            y_axis   = df.index.values.astype(float)
            N11_axis = df.columns.values.astype(float)
        except (TypeError, ValueError):
            errors.append(
                f"Sheet '{sheet}': non-numeric row or column axis")
            continue

        if df.isnull().values.any():
            errors.append(
                f"Sheet '{sheet}': empty or non-numeric cells "
                f"inside the matrix")
            continue

        if not np.all(np.diff(y_axis) > 0):
            errors.append(
                f"Sheet '{sheet}': y axis (rows) not strictly "
                f"increasing")
        if not np.all(np.diff(N11_axis) > 0):
            errors.append(
                f"Sheet '{sheet}': N11 axis (columns) not strictly "
                f"increasing")

        axes[sheet] = (y_axis, N11_axis)

    if len(axes) == 2:
        y_Q, N_Q = axes["N11_Q11"]
        y_T, N_T = axes["N11_T11"]
        if y_Q.shape != y_T.shape or not np.allclose(y_Q, y_T):
            errors.append(
                "Different y axis (rows) in sheets N11_Q11 and N11_T11 — "
                "the two matrices must share the same grid")
        if N_Q.shape != N_T.shape or not np.allclose(N_Q, N_T):
            errors.append(
                "Different N11 axis (columns) in sheets N11_Q11 and N11_T11")

    return errors

def valve_opening(time, T_start, T_stroke, y0, y1,
                  law="linear", M=None):
    """
    Apertura valvola (scalare)

    time: float
    law: "stroking law: linear" | "stroking law: power" | "stroking law: sigmoid"
    M:
      - power   -> esponente (default = 1)
      - sigmoid -> ripidità (default = 10)
    """

    t1 = T_start + T_stroke

    # prima
    if time <= T_start:
        return max(y0, 1e-6)

    # dopo
    if time >= t1:
        return max(y1, 1e-6)

    # normalizzato
    tau = (time - T_start) / T_stroke

    # --- leggi ---
    if law == "stroking law: linear":
        s = tau

    elif law == "stroking law: power":
        if M is None:
            M = 1.0
        s = tau ** M

    elif law == "stroking law: sigmoid":
        if M is None:
            M = 10.0

        s_raw = 1 / (1 + np.exp(-M * (tau - 0.5)))

        # normalizzazione 0→1
        s0 = 1 / (1 + np.exp(-M * (0 - 0.5)))
        s1 = 1 / (1 + np.exp(-M * (1 - 0.5)))

        s = (s_raw - s0) / (s1 - s0)

    else:
        pass
        #raise ValueError("stroking law: must be: linear, power, sigmoid")

    # mapping finale
    y = y0 + (y1 - y0) * s
    
    y = max(y, 1e-6)

    return y
    
    
def _load_suter_tables(file_path="pumpcurves.xlsx"):
    """
    Restituisce (WH_df, WB_df) come DataFrame con colonne = Ns (float), secondo
    la strategia di fallback a tre livelli concordata:

      - pumpcurves.xlsx PRESENTE e VALIDO  -> si usa l'Excel (ha la precedenza,
        così resta ampliabile con nuovi Ns senza toccare il codice);
      - pumpcurves.xlsx ASSENTE            -> si usano i dati hardcoded
        (pump_curves_data.py), SILENZIOSAMENTE — il software resta auto-contenuto;
      - pumpcurves.xlsx PRESENTE ma ILLEGGIBILE/corrotto -> si usano i dati
        hardcoded, ma con un warning (un file rotto è un'anomalia da segnalare).

    I dati hardcoded NON validano l'Excel: se l'Excel c'è ed è leggibile con la
    struttura attesa, vince sempre, anche se è stato ampliato e quindi differisce
    dai dati integrati.
    """
    import os
    import warnings

    def _from_hardcoded():
        # import locale per non forzare la dipendenza se non serve
        from pump_curves_data import PUMP_WH, PUMP_WB
        WH_df = pd.DataFrame(PUMP_WH)
        WB_df = pd.DataFrame(PUMP_WB)
        # le chiavi dict sono già float (Ns); pandas le usa come nomi colonna
        return WH_df, WB_df

    # 1) file assente -> hardcoded, silenzioso
    if not os.path.isfile(file_path):
        return _from_hardcoded()

    # 2) file presente -> provo a leggerlo; se rotto/incoerente -> hardcoded + warning
    try:
        WH_df = pd.read_excel(file_path, sheet_name="WH", engine="openpyxl")
        WB_df = pd.read_excel(file_path, sheet_name="WB", engine="openpyxl")
        # coerenza minima: colonne numeriche (Ns) e non vuote
        _ = np.array(WH_df.columns, dtype=float)
        _ = np.array(WB_df.columns, dtype=float)
        if WH_df.shape[0] == 0 or WH_df.shape[1] == 0:
            raise ValueError("sheet WH is empty")
        return WH_df, WB_df
    except Exception as exc:                       # noqa: BLE001 (vogliamo il catch-all)
        warnings.warn(
            f"pumpcurves.xlsx found but not usable ({exc}). "
            "Using the built-in Suter curves instead.",
            RuntimeWarning,
        )
        return _from_hardcoded()


def suter_curves(Ns, file_path="pumpcurves.xlsx"):
    # --- 1. Ottengo i fogli (Excel se valido, altrimenti fallback hardcoded) ---
    WH_df, WB_df = _load_suter_tables(file_path)

    # colonne Ns disponibili
    WH_cols = np.array(WH_df.columns, dtype=float)
    #WB_cols = np.array(WB_df.columns, dtype=float)

    # --- 2. Trovo Ns1 e Ns2 ---
    Ns_sorted = np.sort(WH_cols)

    # caso fuori range -> fallback al nearest
    if Ns <= Ns_sorted[0]:
        Ns1 = Ns2 = Ns_sorted[0]
    elif Ns >= Ns_sorted[-1]:
        Ns1 = Ns2 = Ns_sorted[-1]
    else:
        Ns1 = Ns_sorted[Ns_sorted <= Ns].max()
        Ns2 = Ns_sorted[Ns_sorted >= Ns].min()

    # --- 3. Estraggo colonne ---
    WH_1 = WH_df[Ns1].values
    WH_2 = WH_df[Ns2].values

    WB_1 = WB_df[Ns1].values
    WB_2 = WB_df[Ns2].values

    # --- 4. Interpolazione ---
    if Ns1 == Ns2:
        WH_theta = WH_1
        WB_theta = WB_1
    else:
        alpha = (Ns - Ns1) / (Ns2 - Ns1)
        WH_theta = WH_1 + alpha * (WH_2 - WH_1)
        WB_theta = WB_1 + alpha * (WB_2 - WB_1)

    return WH_theta.tolist(), WB_theta.tolist()
