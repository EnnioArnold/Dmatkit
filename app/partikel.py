"""
Partikel-Overlay für das Fenster: Funken, wenn ein Ergebnis oder eine
Zeichnung erscheint, und Staub, der sich zu einer Form (Pfeil →, Häkchen ✓, Σ)
sammelt. Datenquelle ist `grafik/particles.py`; hier wird nur gemalt.

Dezent und billig: höchstens MAX Partikel, der Timer läuft nur, solange
etwas lebt, neu gemalt wird nur das Rechteck um die Partikel. Abschaltbar
(Einstellungen) und still bei »Bewegung reduzieren«.
"""

from __future__ import annotations

import subprocess
import sys
import time

import numpy as np
from PySide6.QtCore import QElapsedTimer, QEvent, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from dmatkit import design as D
from dmatkit.grafik.particles import Partikel, entlang

MAX = 240            # mehr sieht man nicht, kostet aber Bildrate
SKALA = 22.0         # Pixel je Einheit des Partikelsystems
HALTEN = 1.4         # so lange bleibt die Form stehen (s) …
AUSBLENDEN = 0.6     # … dann blendet sie aus (s)

# Formen in Einheiten, Ursprung in der Mitte, y nach oben
FORMEN = {
    "pfeil": [[(-2.2, -0.8), (2.2, 0.8)], [(1.2, 0.95), (2.2, 0.8), (1.5, 0.0)]],
    "haken": [[(-1.3, 0.1), (-0.4, -1.0), (1.4, 1.3)]],
    "sigma": [[(0.9, 1.5), (-0.9, 1.5), (0.1, 0.0), (-0.9, -1.5), (0.9, -1.5)]],
}


def system_bewegung_reduzieren() -> bool:
    """macOS: Bedienungshilfen → »Bewegung reduzieren«; sonst False."""
    if sys.platform != "darwin":
        return False
    try:
        out = subprocess.run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"],
                             capture_output=True, text=True, timeout=1).stdout.strip()
        return out == "1"
    except Exception:
        return False


def form_punkte(name: str, n: int) -> np.ndarray:
    striche = FORMEN[name]
    laengen = [sum(np.linalg.norm(np.subtract(b, a)) for a, b in zip(s, s[1:])) for s in striche]
    gesamt = sum(laengen)
    return np.vstack([entlang(s, max(2, int(n * l / gesamt))) for s, l in zip(striche, laengen)])


class PartikelOverlay(QWidget):
    """Liegt über dem ganzen Fenster, fängt keine Maus, malt nur Partikel."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.p = Partikel(seed=7)
        self.an = True
        self.ruhig = system_bewegung_reduzieren()
        self.staub_seit: float | None = None
        self.staub_deck = 1.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(16)              # ~60 fps
        self.timer.timeout.connect(self._tick)
        self.uhr = QElapsedTimer()
        self.alt = QRect()
        host.installEventFilter(self)
        self.setGeometry(host.rect())
        self.raise_()

    # -- Koordinaten: Einheiten um die Mitte, y nach oben --------------------

    def _welt(self, x: float, y: float) -> np.ndarray:
        return np.array([(x - self.width() / 2) / SKALA, (self.height() / 2 - y) / SKALA])

    def _pixel(self, pos: np.ndarray) -> np.ndarray:
        return np.column_stack([self.width() / 2 + pos[:, 0] * SKALA,
                                self.height() / 2 - pos[:, 1] * SKALA])

    def aktiv(self) -> bool:
        return self.an and not self.ruhig and self.isVisible()

    # -- Auslöser -------------------------------------------------------------

    def funken_bei(self, widget: QWidget, n: int = 14):
        """Funken an der rechten Kante von `widget`, sprühen nach links oben."""
        if not self.aktiv():
            return
        n = min(n, MAX - len(self.p))
        if n <= 0:
            return
        pt = widget.mapTo(self.parentWidget(), widget.rect().center())
        x = pt.x() + min(widget.width() / 2, 60)
        self.p.funken(self._welt(x, pt.y()), richtung=(1.0, -0.4), n=n, tempo=5.0)
        self._start()

    def staub(self, form: str, mitte: QPointF, groesse: float = 1.0, hell: bool = False, n: int = 120):
        """Staub sammelt sich bei `mitte` (Fensterkoordinaten) zur Form, bleibt kurz und blendet aus."""
        if not self.aktiv():
            return
        self._staub_weg()
        n = min(n, MAX - len(self.p))
        if n < 10:
            return
        ziele = form_punkte(form, n) * groesse + self._welt(mitte.x(), mitte.y())
        farben = (D.ON_DARK, D.HERO_PINK, D.SURFACE_BONE) if hell else (D.ASH, D.STONE, D.CHARCOAL)
        p = self.p
        vorher = len(p)
        p.staub(ziele, bereich=3.0, farben=farben, groesse=0.8)
        p.pos[vorher:] += self._welt(mitte.x(), mitte.y())     # Start um die Form, nicht um die Mitte
        self.staub_seit, self.staub_deck = time.monotonic(), 1.0
        self._start()

    def _staub_weg(self):
        frei = np.isnan(self.p.ziel[:, 0])
        for name in ("pos", "vel", "ziel", "alter", "leben", "rgb", "basis"):
            setattr(self.p, name, getattr(self.p, name)[frei])
        self.staub_seit = None

    # -- Lauf -------------------------------------------------------------------

    def _start(self):
        if not self.timer.isActive():
            self.uhr.start()
            self.timer.start()

    def _tick(self):
        dt = min(self.uhr.restart() / 1000.0, 0.05)
        self.p.schritt(dt, reibung=3.0, feder=10.0, daempfung=5.0)
        if self.staub_seit is not None:
            t = time.monotonic() - self.staub_seit
            self.staub_deck = 1.0 if t < HALTEN else max(0.0, 1 - (t - HALTEN) / AUSBLENDEN)
            if self.staub_deck <= 0:
                self._staub_weg()
        self._neu_malen()
        if not len(self.p):
            self.timer.stop()

    def _neu_malen(self):
        if len(self.p):
            xy = self._pixel(self.p.pos)
            r = QRect(int(xy[:, 0].min()) - 8, int(xy[:, 1].min()) - 8,
                      int(np.ptp(xy[:, 0])) + 16, int(np.ptp(xy[:, 1])) + 16)
        else:
            r = QRect()
        self.update(r.united(self.alt))
        self.alt = r

    def paintEvent(self, _event):
        if not len(self.p):
            return
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        xy = self._pixel(self.p.pos)
        farbe, gr = self.p.rgba(), self.p.groesse(2.6)
        gebunden = ~np.isnan(self.p.ziel[:, 0])
        farbe[gebunden, 3] *= 0.85 * self.staub_deck
        c = QColor()
        for (x, y), (r_, g_, b_, a_), s in zip(xy, farbe, gr):
            c.setRgbF(r_, g_, b_, float(a_))
            q.setBrush(c)
            q.drawEllipse(QPointF(x, y), s, s)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.setGeometry(obj.rect())
            self.raise_()
        return False
