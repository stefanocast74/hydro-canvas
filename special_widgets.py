# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
Tabelle a 2 colonne per leggi inserite a mano dall'utente.

Contiene:
  - _TwoColumnLawTable : base class condivisa — QWidget con titolo +
                         QTableWidget a 2 colonne + pulsanti add/remove
                         riga. Gestisce solo parsing generico delle
                         celle (numeri, righe vuote ignorate); la
                         validazione di dominio (monotonia, segno, ecc.)
                         è demandata alle sottoclassi tramite _validate().
  - StrokeLawTable     : legge y(t) — usata per la wicket gate stroking
                         law della Turbina e per la stroking law della
                         Valve (vedi handoff). Comportamento invariato
                         rispetto alla versione precedente: t deve
                         partire da 0 e crescere strettamente, y non ha
                         vincoli di segno (una valvola/paratoia può
                         chiudersi del tutto, y=0).
  - AreaLawTable       : legge A(z) — sezione trasversale variabile di
                         un SurgeTank, attivata quando "A_tank (m²)" è
                         impostato a 0 in NodeDialog. z è una quota:
                         può essere negativa e non deve partire da 0,
                         ma deve comunque crescere strettamente riga su
                         riga (richiesto per un'interpolazione univoca
                         con np.interp). A(z) invece, a differenza di
                         y(t), non può mai essere 0 o negativa: è l'area
                         di una sezione fisica reale.

Nessuna delle due sottoclassi eredita da QTableWidget direttamente: la
base class è un QWidget contenitore con un QVBoxLayout che impila
titolo + tabella + barra pulsanti, perché serve testo extra sopra la
tabella e i pulsanti +/- riga sotto — cosa che un QTableWidget puro non
offre senza subclassare comunque un widget esterno per ospitarli.

Si integrano nella NodeDialog di hydraulic_canvas_10.py: round-trip con
il .json del progetto è banale, riga i della tabella ↔ (x[i], y[i]) di
"y_t_law" (Turbina/Valve) o "z_A_law" (SurgeTank).
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QPushButton, QHeaderView, QSizePolicy,
    QAbstractItemView
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QGuiApplication
from resources import _svg_icon, _ICON_ADD_ROW, _ICON_REMOVE_ROW
from palette import PALETTE as P


class _TwoColumnLawTable(QWidget):
    """
    Base class — NON istanziare direttamente, usare StrokeLawTable o
    AreaLawTable (o una nuova sottoclasse per un'altra coppia di
    colonne, se in futuro ne servisse un'altra).

    Le sottoclassi passano al costruttore le etichette di colonna, il
    testo di hint e i simboli brevi usati nei messaggi di errore, e
    implementano _validate(raw_rows) per i controlli di dominio.
    """

    COL_X, COL_Y = 0, 1

    def __init__(self, title: str, x_header: str, y_header: str,
                 x_symbol: str, y_symbol: str, hint_text: str,
                 n_initial_rows: int = 5, parent=None):
        super().__init__(parent)

        self._x_symbol = x_symbol
        self._y_symbol = y_symbol

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        screen = QGuiApplication.primaryScreen()
        self.screen_height=screen.size().height()
        self.screen_width=screen.size().width()
        self.sf = min(self.screen_width / 2880, self.screen_height / 1800) # int(self.sf*)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        # ── titolo "chip" — stessa palette dei QGroupBox del resto
        #    dell'app (border #85C1E9, fill #d0e6cc, testo #1A5276) ──
        self._title = QLabel(title, objectName="stroke_law_title")
        self._title.setAlignment(Qt.AlignCenter)
        outer.addWidget(self._title)

        # ── tabella ────────────────────────────────────────────────
        self.table = QTableWidget(n_initial_rows, 2)
        self.table.setHorizontalHeaderLabels([x_header, y_header])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # colonne che si adattano alla larghezza del contenitore
        # (resize della dialog → resize delle colonne, automatico)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        #header.setFixedHeight(int(self.sf*32))

        # header bold — via QFont, non dipende da _apply_style/stylesheet
        # (che ora è disattivata: resta valido anche così)
        header_font = header.font()
        header_font.setBold(True)
        header.setFont(header_font)

        # righe più basse — va impostato qui (non solo via stylesheet:
        # il padding di QTableWidget::item da solo viene ignorato se la
        # default section size del vertical header resta quella standard)
        self.table.verticalHeader().setDefaultSectionSize(int(self.sf*35))

        outer.addWidget(self.table)

        # ── hint discreto sotto la tabella ────────────────────────
        hint = QLabel(hint_text)
        hint.setObjectName("stroke_law_hint")
        hint.setAlignment(Qt.AlignCenter)
        #outer.addWidget(hint)

        # ── barra pulsanti add/remove riga ────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(int(self.sf*8))
        btn_row.addStretch()

        lbl_rows = QLabel("Rows (+/-)")
        btn_row.addWidget(lbl_rows)

        self.btn_add = QPushButton(_svg_icon(_ICON_ADD_ROW), "")
        self.btn_add.setObjectName("add_row_btn")
        self.btn_add.setToolTip("Add row")
        self.btn_add.setFlat(True)
        self.btn_add.setCursor(Qt.PointingHandCursor)
        self.btn_add.setIconSize(QSize(int(self.sf*26), int(self.sf*26)))
        self.btn_add.setStyleSheet(
            "QPushButton { border: none; background: transparent; padding: 2px; min-width: 0px; }"
            f"QPushButton:hover {{ background-color: {P['info_bg']}; border-radius: 14px; }}")
        self.btn_add.clicked.connect(self._add_row)

        self.btn_remove = QPushButton(_svg_icon(_ICON_REMOVE_ROW), "")
        self.btn_remove.setObjectName("remove_row_btn")
        self.btn_remove.setToolTip("Remove row")
        self.btn_remove.setFlat(True)
        self.btn_remove.setCursor(Qt.PointingHandCursor)
        self.btn_remove.setIconSize(QSize(int(self.sf*26), int(self.sf*26)))
        self.btn_remove.setStyleSheet(
            "QPushButton { border: none; background: transparent; padding: 2px; min-width: 0px; }"
            f"QPushButton:hover {{ background-color: {P['info_bg']}; border-radius: 14px; }}")
        self.btn_remove.clicked.connect(self._remove_row)

        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_remove)
        btn_row.addStretch()
        outer.addLayout(btn_row)

        # spaziatore verticale — solo per distanziare visivamente questa
        # riga +/- dai bottoni OK/Close della dialog che ospita il widget
        # (che vengono aggiunti sotto, fuori da questo layout)
        outer.addSpacing(int(self.sf * 18))

        # _apply_style() disattivata su richiesta (lo stile "chip" blu
        # non piaceva) — il metodo resta intatto sotto, potrebbe
        # servire ancora in futuro. Header bold e icone dei bottoni
        # sono impostati sopra, indipendentemente da questa chiamata.
        # self._apply_style()

    # ──────────────────────────────────────────────────────────────
    #  stile — scoped a questo widget (non sale ai genitori)
    # ──────────────────────────────────────────────────────────────
    def _apply_style(self):
        self.setStyleSheet("""
            QLabel#stroke_law_title {
                background-color: #2980b9;
                border: 1px solid #85C1E9;
                border-radius: 12px;
                color: white;               
                padding: 5px 10px;
            }
        
            QLabel#stroke_law_hint {
                color: #888888;
                font-style: italic;
                font-size: 12px;
            }
        
            QTableWidget {
                background-color: white;
                alternate-background-color: #F2F8FC;
                border: 1px solid #D3D1C7;
                border-radius: 8px;
                gridline-color: #E8E6DD;
                selection-background-color: #AED6F1;
                selection-color: #1A5276;
            }
        
            QTableWidget::item {
                padding: 1px 3px;
            }
        
            QHeaderView::section {
                background-color: #85C1E9;
                color: black;
                padding: 2px;
                border: none;
            }
        
            QPushButton#add_row_btn {
                background-color: #2980B9;
                border: 1px solid #2471A3;
                border-radius: 8px;
                padding: 3px 12px;
                font-weight: bold;
                color: white;
            }
        
            QPushButton#add_row_btn:hover {
                background-color: #3498DB;
                border: 1px solid #2980B9;
            }
        
            QPushButton#add_row_btn:pressed {
                background-color: #21618C;
                border: 1px solid #1B4F72;
            }
        
            QPushButton#remove_row_btn {
                background-color: white;
                border: 1px solid #2980B9;
                border-radius: 8px;
                padding: 3px 12px;
                font-weight: bold;
                color: #2980B9;
            }
        
            QPushButton#remove_row_btn:hover {
                background-color: #EBF5FB;
                border: 1px solid #3498DB;
                color: #2471A3;
            }
        
            QPushButton#remove_row_btn:pressed {
                background-color: #D6EAF8;
                border: 1px solid #21618C;
                color: #1B4F72;
            }
        """)

    # ──────────────────────────────────────────────────────────────
    #  gestione righe
    # ──────────────────────────────────────────────────────────────
    def _add_row(self):
        self.table.insertRow(self.table.rowCount())

    def _remove_row(self):
        if self.table.rowCount() > 0:
            self.table.removeRow(self.table.rowCount() - 1)

    # ──────────────────────────────────────────────────────────────
    #  parsing generico delle celle — nessuna validazione di dominio
    # ──────────────────────────────────────────────────────────────
    def _read_raw_rows(self):
        """
        Legge la tabella riga per riga e restituisce una lista di
        tuple (x, y) come float, con questi soli controlli generici
        (identici per qualunque sottoclasse):

          - riga con entrambe le celle vuote → ignorata (slot di
            riserva per punti futuri);
          - riga con una sola cella compilata → ValueError;
          - cella non convertibile a float (accetta sia '.' che ','
            come separatore decimale) → ValueError.

        I controlli di monotonia/segno/punto-di-partenza sono
        demandati a _validate(), specifico per ogni sottoclasse.
        """
        raw_rows = []
        xs, ys = self._x_symbol, self._y_symbol
        for row in range(self.table.rowCount()):
            x_item = self.table.item(row, self.COL_X)
            y_item = self.table.item(row, self.COL_Y)
            x_text = x_item.text().strip() if x_item else ""
            y_text = y_item.text().strip() if y_item else ""

            if x_text == "" and y_text == "":
                continue  # riga vuota, slot di riserva: ignorata

            if x_text == "" or y_text == "":
                raise ValueError(
                    f"Row {row + 1}: missing value "
                    f"({xs}={x_text!r}, {ys}={y_text!r}). Fill in both "
                    f"cells or leave them both empty.")

            try:
                x_val = float(x_text.replace(",", "."))
                y_val = float(y_text.replace(",", "."))
            except ValueError:
                raise ValueError(
                    f"Row {row + 1}: non-numeric value "
                    f"({xs}={x_text!r}, {ys}={y_text!r}).")

            raw_rows.append((x_val, y_val))

        return raw_rows

    def _validate(self, raw_rows):
        """
        Hook da implementare nelle sottoclassi: riceve la lista di
        tuple (x, y) già parsate da _read_raw_rows() ed esegue i
        controlli di dominio (monotonia, segno, punto di partenza...).
        Deve restituire (x_list, y_list) o sollevare ValueError con un
        messaggio pronto per una QMessageBox.
        """
        raise NotImplementedError

    def read_law(self):
        """Legge + valida la tabella. Vedi _validate() nella sottoclasse."""
        raw_rows = self._read_raw_rows()
        return self._validate(raw_rows)

    def set_law(self, x_list, y_list):
        """
        Popola la tabella da due liste (es. al caricamento di un
        progetto esistente, round-trip inverso rispetto a
        read_law()). Non valida i dati in ingresso: si assume che
        provengano da un .json già scritto da questo stesso widget in
        una sessione precedente.
        """
        n = len(x_list)
        self.table.setRowCount(max(n, 1))
        for row, (x_val, y_val) in enumerate(zip(x_list, y_list)):
            self.table.setItem(row, self.COL_X, QTableWidgetItem(str(x_val)))
            self.table.setItem(row, self.COL_Y, QTableWidgetItem(str(y_val)))


class StrokeLawTable(_TwoColumnLawTable):
    """
    Tabella a 2 colonne [t][y(t)] con titolo e pulsanti add/remove riga.
    Usata per leggi di apertura/stroking (wicket gate della Turbina,
    stroking law della Valve).

    Regole di validazione (invariate rispetto alla versione precedente):
      - almeno 2 punti validi;
      - t[0] deve essere 0.0 (tolleranza 1e-9), nessun auto-shift: se
        serve un ritardo va inserito a mano dall'utente;
      - t deve essere strettamente crescente riga su riga;
      - y non ha vincoli di segno: y=0 è un valore legittimo (es.
        valvola/paratoia completamente chiusa).

    Uso tipico nella dialog Turbina/Valve:

        self.wg_law = StrokeLawTable(title="Wicket gate stroking law")
        layout.addWidget(self.wg_law)
        ...
        # all'accept():
        try:
            t_wg, y_wg = self.wg_law.read_stroke_law()
        except ValueError as e:
            QMessageBox.warning(self, "Wicket gate stroking law", str(e))
            return
        self.node.properties["y_t_law"] = {"t": t_wg, "y": y_wg}

    Per il caricamento all'apertura (round-trip dal .json):

        self.wg_law.set_stroke_law(existing_t, existing_y)
    """

    # alias storici — codice esistente (Turbina/Valve) legge/scrive
    # ancora via self.table indicizzata così
    COL_T, COL_Y = _TwoColumnLawTable.COL_X, _TwoColumnLawTable.COL_Y

    def __init__(self, title: str = "stroking law y(t)",
                 n_initial_rows: int = 5, parent=None):
        super().__init__(
            title=title,
            x_header="t  [s]", y_header="y(t)  [-]",
            x_symbol="t", y_symbol="y",
            hint_text="t must start at 0 and increase with each row "
                      "· empty rows ignored",
            n_initial_rows=n_initial_rows, parent=parent)

    def _validate(self, raw_rows):
        if len(raw_rows) < 2:
            raise ValueError(
                "At least 2 valid points are required to define the "
                f"y(t) law (found {len(raw_rows)}).")

        t_wg = [r[0] for r in raw_rows]
        y_wg = [r[1] for r in raw_rows]

        if abs(t_wg[0]) > 1e-9:
            raise ValueError(
                f"The first time point must be t = 0 "
                f"(found t = {t_wg[0]}).")

        for i in range(1, len(t_wg)):
            if t_wg[i] <= t_wg[i - 1]:
                raise ValueError(
                    f"Row {i + 1}: t must be strictly "
                    f"increasing (t = {t_wg[i]} is not > previous t "
                    f"= {t_wg[i - 1]}).")

        return t_wg, y_wg

    # ── API pubblica storica (nome esplicito, usata da Turbina/Valve) ──
    def read_stroke_law(self):
        return self.read_law()

    def set_stroke_law(self, t_list, y_list):
        self.set_law(t_list, y_list)


class AreaLawTable(_TwoColumnLawTable):
    """
    Tabella a 2 colonne [z][A(z)] — sezione trasversale variabile di un
    SurgeTank. Attivata in NodeDialog quando "A_tank (m²)" è impostato
    a 0 (round-trip su node.properties["z_A_law"] = {"z": [...], "A": [...]}).

    Regole di validazione — diverse da StrokeLawTable perché il
    significato fisico delle due colonne è diverso:
      - almeno 2 punti validi;
      - z è una quota (m.s.l. o relativa): può essere negativa e NON
        deve partire da 0 — nessun vincolo sul primo valore;
      - z deve comunque essere strettamente crescente riga su riga
        (richiesto per un'interpolazione univoca con np.interp, la
        stessa usata per y(t) — vedi sim_worker._apply_surgetank_bc_moc);
      - A(z) deve essere strettamente positiva: a differenza di y(t),
        che può annullarsi (valvola chiusa), un'area di sezione
        trasversale nulla o negativa non ha senso fisico e romperebbe
        la divisione A_tank nel predictor esplicito sul livello.

    Uso tipico nella dialog SurgeTank:

        self.area_table = AreaLawTable()
        layout.addWidget(self.area_table)
        ...
        # all'accept(), solo se A_tank (m²) == 0:
        try:
            z_list, A_list = self.area_table.read_area_law()
        except ValueError as e:
            QMessageBox.warning(self, "Surge Tank A(z)", str(e))
            return
        self.node.properties["z_A_law"] = {"z": z_list, "A": A_list}

    Per il caricamento all'apertura (round-trip dal .json):

        self.area_table.set_area_law(existing_z, existing_A)
    """

    def __init__(self, title: str = "Surge Tank cross section A(z)",
                 n_initial_rows: int = 5, parent=None):
        super().__init__(
            title=title,
            x_header="z  [m]", y_header="A(z)  [m²]",
            x_symbol="z", y_symbol="A",
            hint_text="z can be negative, no need to start at 0 · must "
                      "increase with each row · A(z) must be > 0 · "
                      "empty rows ignored",
            n_initial_rows=n_initial_rows, parent=parent)

    def _validate(self, raw_rows):
        if len(raw_rows) < 2:
            raise ValueError(
                "At least 2 valid points are required to define the "
                f"A(z) law (found {len(raw_rows)}).")

        z_list = [r[0] for r in raw_rows]
        A_list = [r[1] for r in raw_rows]

        for i in range(1, len(z_list)):
            if z_list[i] <= z_list[i - 1]:
                raise ValueError(
                    f"Row {i + 1}: z must be strictly "
                    f"increasing (z = {z_list[i]} is not > previous z "
                    f"= {z_list[i - 1]}).")

        for i, A_val in enumerate(A_list):
            if A_val <= 0:
                raise ValueError(
                    f"Row {i + 1}: A(z) must be strictly positive "
                    f"(found A = {A_val}).")

        return z_list, A_list

    # ── API pubblica dedicata (evita di confondersi con la stroking
    #    law di Valve/Turbina, semanticamente diversa) ──
    def read_area_law(self):
        return self.read_law()

    def set_area_law(self, z_list, A_list):
        self.set_law(z_list, A_list)


# ════════════════════════════════════════════════════════════════
#  demo standalone — python special_widgets.py
# ════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QPushButton, QMessageBox

    app = QApplication(sys.argv)
    dlg = QDialog()
    dlg.setWindowTitle("StrokeLawTable / AreaLawTable demo")
    dlg.resize(420, 640)

    lay = QVBoxLayout(dlg)

    wg_law = StrokeLawTable()
    wg_law.set_stroke_law([0.0, 1.5, 3.0, 6.0], [1.0, 0.6, 0.2, 0.0])
    lay.addWidget(wg_law)

    btn1 = QPushButton("read_stroke_law()")
    def _test_stroke():
        try:
            t_wg, y_wg = wg_law.read_stroke_law()
            QMessageBox.information(dlg, "OK", f"t_wg={t_wg}\ny_wg={y_wg}")
        except ValueError as e:
            QMessageBox.warning(dlg, "Error", str(e))
    btn1.clicked.connect(_test_stroke)
    lay.addWidget(btn1)

    area_law = AreaLawTable()
    area_law.set_area_law([-5.0, 0.0, 4.0, 10.0], [3.0, 5.0, 5.0, 8.0])
    lay.addWidget(area_law)

    btn2 = QPushButton("read_area_law()")
    def _test_area():
        try:
            z_l, A_l = area_law.read_area_law()
            QMessageBox.information(dlg, "OK", f"z={z_l}\nA={A_l}")
        except ValueError as e:
            QMessageBox.warning(dlg, "Error", str(e))
    btn2.clicked.connect(_test_area)
    lay.addWidget(btn2)

    dlg.exec()
