# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
Palette "River Slate" — UNICA sorgente dei colori dell'interfaccia.

Tutti i moduli GUI (theme.py, resources.py per gli stili dei menu/tab,
results_window*, sim_worker, curve_preview, special_widgets) leggono i
colori da qui: un cambio di palette si fa in questo file e basta.

Regola dello stile: un solo colore d'accento (blu petrolio), usato per
focus, tab selezionato, pulsante principale e serie principale dei
grafici. Il resto è neutro, a parte gli avvisi (warning/info/error).
"""

PALETTE = {
    "bg":          "#EDF1F3",   # sfondo finestre, grigio-azzurro
    "surface":     "#FFFFFF",   # card, campi, sfondo grafici
    "ink":         "#17303F",   # testo principale, ardesia scura
    "muted":       "#647784",   # testo secondario, unità, note
    "line":        "#D5DEE4",   # bordi, griglie
    "accent":      "#1E6B8C",   # accento principale
    "accent_dark": "#185A76",   # accento in hover/pressed
    "accent_soft": "#BBD5E1",
    "alt_row":     "#EAF3F8",   # righe alternate di liste e tabelle (azzurrino)
    "axis":        "#8A9BA6",   # assi dei grafici: la griglia pyqtgraph ne usa il colore
    "highlight":   "#8FC9EA",   # pulsanti in evidenza (azzurro, testo ink: contrasto 7.6:1)
    "highlight_hover": "#74BCE4",
    "highlight_border": "#6FB6DF",
    "warning": "#B7791F", "warning_bg": "#FBF3E4",
    "info":    "#2F6F8F", "info_bg":    "#E8F1F5",
    "error":   "#B42318", "error_bg":   "#FDECEA",
}

# Colori opzionali per i grafici (seconda serie, serie neutre, bande)
CHART = {
    "second":  "#7A4E8C",
    "neutral": "#8A9BA6",
    "band":    "#DCE4E9",
}
