# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Stefano Castagnoli

"""
splash_screen.py — Splash animato per Hydro-Canvas (PySide6).

Lo sfondo arriva da splashscreen.svg (renderizzato una volta sola, alla
risoluzione reale dello schermo). Sopra, in drawContents(), vengono
disegnati a ogni frame:
  - il riempimento della barra di avanzamento (animato);
  - il messaggio di stato ("Loading modules…", ecc.).

Uso tipico:

    splash = AnimatedSplash.create("splashscreen.svg")
    if splash:
        splash.show()
        splash.set_progress(0.15, "Loading modules…", animate=False)
        app.processEvents()
    win = MainWindow()
    if splash:
        splash.run_to_completion(min_total_ms=3500, t0=t0)
        splash.fade_out_and_finish(win)

NB: mentre il thread principale è bloccato (es. dentro MainWindow())
nessuna animazione può avanzare. Per avere una barra "vera" durante il
caricamento, chiamare splash.set_progress(x, "…", animate=False) seguito
da QApplication.processEvents() nei punti salienti dell'inizializzazione.
"""

from __future__ import annotations

import os
import time

from PySide6.QtCore import (
    Qt, QSize, QRectF, QPointF, QEventLoop, QTimer,
    QVariantAnimation, QPropertyAnimation, QEasingCurve,
)
from PySide6.QtGui import (
    QPixmap, QPainter, QColor, QFont, QLinearGradient, QGuiApplication,
)
from PySide6.QtWidgets import QSplashScreen
from PySide6.QtSvg import QSvgRenderer


class AnimatedSplash(QSplashScreen):
    # Geometria della barra e del messaggio in coordinate SVG (viewBox 800×480)
    BAR_X, BAR_Y, BAR_W, BAR_H = 56.0, 424.0, 688.0, 3.0
    MSG_X, MSG_BASELINE, MSG_PX = 56.0, 414.0, 12.0

    BAR_COLOR_START = QColor("#0F8B8D")
    BAR_COLOR_END = QColor("#5EE6D6")
    MSG_COLOR = QColor("#8FB0B8")

    # ── costruzione ────────────────────────────────────────────────────
    @classmethod
    def create(cls, filename: str = "splashscreen.svg",
               max_size: QSize = QSize(640, 400),
               search_dirs: list[str] | None = None) -> "AnimatedSplash | None":
        """
        Cerca l'SVG (accanto a questo modulo, in assets/, nella cwd, più
        eventuali search_dirs). Restituisce None se manca o non è valido:
        lo splash va saltato, non è un errore bloccante.
        """
        base = os.path.dirname(os.path.abspath(__file__))
        dirs = list(search_dirs or []) + [base, os.path.join(base, "assets"),
                                          os.getcwd(), os.path.join(os.getcwd(), "assets")]
        path = next((os.path.join(d, filename) for d in dirs
                     if os.path.isfile(os.path.join(d, filename))), None)
        if path is None:
            return None
        renderer = QSvgRenderer(path)
        if not renderer.isValid():
            return None
        return cls(renderer, max_size)

    def __init__(self, renderer: QSvgRenderer, max_size: QSize):
        vb = renderer.viewBoxF()
        native = renderer.defaultSize()
        if native.width() <= 0 or native.height() <= 0:
            native = QSize(800, 480)
        if vb.width() <= 0:
            vb = QRectF(0, 0, native.width(), native.height())

        # Dimensione logica (proporzioni preservate dentro max_size)
        logical = native.scaled(max_size, Qt.KeepAspectRatio)

        # Render alla risoluzione fisica: nitido anche al 125/150/200 %
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen else 1.0
        pix = QPixmap(QSize(round(logical.width() * dpr), round(logical.height() * dpr)))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        renderer.render(p, QRectF(0, 0, logical.width(), logical.height()))
        p.end()

        super().__init__(pix, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        # Angoli arrotondati trasparenti (altrimenti compaiono neri)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._k = logical.width() / vb.width()     # fattore SVG → pixel logici
        self._progress = 0.0
        self._msg = ""

        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

        self._fade: QPropertyAnimation | None = None

    # ── API pubblica ───────────────────────────────────────────────────
    def set_progress(self, value: float, message: str | None = None,
                     animate: bool = True, duration_ms: int = 450) -> None:
        """value in [0, 1]. Con animate=False aggiorna subito (utile
        tra due blocchi di caricamento, seguito da processEvents())."""
        value = max(0.0, min(1.0, float(value)))
        if message is not None:
            self._msg = message
        self._anim.stop()
        if animate and duration_ms > 0:
            self._anim.setStartValue(self._progress)
            self._anim.setEndValue(value)
            self._anim.setDuration(int(duration_ms))
            self._anim.start()
        else:
            self._progress = value
            self.repaint()

    def run_to_completion(self, min_total_ms: int = 3500, t0: float | None = None,
                          message: str = "Preparing workspace…",
                          done_message: str = "Ready", min_fill_ms: int = 500) -> None:
        """
        Porta la barra al 100 % nel tempo che resta per arrivare a
        min_total_ms (contato da t0 = time.time() all'avvio), con un
        minimo di min_fill_ms perché il riempimento sia visibile.
        Fa girare un event loop locale finché l'animazione non finisce.
        """
        elapsed = int((time.time() - t0) * 1000) if t0 else 0
        fill_ms = max(min_total_ms - elapsed, min_fill_ms)
        self.set_progress(1.0, message, animate=True, duration_ms=fill_ms)

        loop = QEventLoop()
        self._anim.finished.connect(loop.quit)
        loop.exec()
        self._anim.finished.disconnect(loop.quit)

        self._msg = done_message
        self.repaint()
        loop2 = QEventLoop()
        QTimer.singleShot(180, loop2.quit)     # breve pausa su "Ready"
        loop2.exec()

    def fade_out_and_finish(self, main_window, duration_ms: int = 280) -> None:
        """Dissolvenza e chiusura. Non blocca: procede quando gira
        l'event loop dell'applicazione (app.exec())."""
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(duration_ms)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.setEasingCurve(QEasingCurve.OutQuad)
        self._fade.finished.connect(lambda: self.finish(main_window))
        self._fade.start()

    # ── disegno ────────────────────────────────────────────────────────
    def _on_anim_value(self, v) -> None:
        self._progress = float(v)
        self.repaint()

    def showMessage(self, message: str, alignment=None, color=None) -> None:  # noqa: N802
        """Compatibile con QSplashScreen.showMessage: il testo viene però
        disegnato nello stile dello splash, sopra la barra."""
        self._msg = message
        self.repaint()

    def drawContents(self, painter: QPainter) -> None:  # noqa: N802
        k = self._k
        painter.setRenderHint(QPainter.Antialiasing)

        # riempimento barra
        x, y, w, h = self.BAR_X * k, self.BAR_Y * k, self.BAR_W * k, self.BAR_H * k
        fw = w * self._progress
        if fw > 0.5:
            grad = QLinearGradient(QPointF(x, y), QPointF(x + w, y))
            grad.setColorAt(0.0, self.BAR_COLOR_START)
            grad.setColorAt(1.0, self.BAR_COLOR_END)
            painter.setPen(Qt.NoPen)
            painter.setBrush(grad)
            painter.drawRoundedRect(QRectF(x, y, fw, h), h / 2, h / 2)

            # piccolo bagliore sulla punta mentre avanza
            if self._progress < 1.0:
                glow = QColor(self.BAR_COLOR_END)
                glow.setAlphaF(0.35)
                painter.setBrush(glow)
                painter.drawEllipse(QPointF(x + fw, y + h / 2), h * 1.6, h * 1.6)

        # messaggio di stato
        if self._msg:
            f = QFont(self.font())
            f.setPixelSize(max(9, round(self.MSG_PX * k)))
            painter.setFont(f)
            painter.setPen(self.MSG_COLOR)
            painter.drawText(QPointF(self.MSG_X * k, self.MSG_BASELINE * k), self._msg)
