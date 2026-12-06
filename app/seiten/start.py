"""
Startseite: Hero-Band (Orange mit Glow und Pink-Verlauf) und die Semesterwochen SW1–SW12 als
Kacheln; ein Klick öffnet die passende Seite.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import dmatkit_qt as Q
from dmatkit import design as D

# (Woche, Titel, Inhalt, Ziel in der Navigation)
WOCHEN = [
    ("SW 1", "Elementare Datentypen", "Boolesche Ausdrücke, Zahlsysteme, IEEE 754, Zweierkomplement, Mengen",
     "Datentypen"),
    ("SW 2", "Aussagenlogik", "Wahrheitstabellen, Äquivalenz, Vereinfachen, Normalformen", "Aussagenlogik"),
    ("SW 3", "Prädikatenlogik", "Quantoren ∀ und ∃, Duplikate, Negation", "Prädikatenlogik"),
    ("SW 4", "Beweiskalkül", "Folgerung ⊨, Resolution, KNF, Ableitung", "Beweiskalkül"),
    ("SW 5", "Analyse von Algorithmen", "Schritte zählen, Worst Case, Wachstum, Landau-Symbole", "Algorithmen"),
    ("SW 6", "Rekursion", "Rekursionsbaum, Hanoi, Master-Satz, lineare Rekursionen", "Rekursion"),
    ("SW 7", "Mathematische Induktion", "Summenformeln, Schleifen, Parkettierung, quickSort", "Induktion"),
    ("SW 8", "Zähltechniken", "Zählregeln, Permutation, Variation, Kombination, Gitterwege", "Zählen"),
    ("SW 9", "Komplexere Zähltechniken", "Inklusion und Exklusion, Rekursion, erzeugende Funktionen",
     "Zählen II"),
    ("SW 10", "Relationen", "Eigenschaften, Hüllen, Äquivalenzklassen, Hasse-Diagramm", "Relationen"),
    ("SW 11", "Graphen als Datenstruktur", "Grad, Adjazenz, Inzidenz, Isomorphie", "Graphen"),
    ("SW 12", "Spezielle Graphen", "Matching, bipartit, planar, Bäume", "Spezielle Graphen"),
]


class HeroBand(QFrame):
    """Orange Fläche mit warmem Glow oben rechts und Pink-Verlauf unten links (nur Atmosphäre)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, D.RADIUS["lg"], D.RADIUS["lg"])
        p.setClipPath(path)
        p.fillRect(r, QColor(D.PRIMARY))
        for fx, fy, rad, farbe, a in ((0.85, 0.1, 0.65, D.HERO_GLOW, 0.95),
                                      (0.1, 1.05, 0.55, D.HERO_PINK, 0.75),
                                      (0.55, 1.2, 0.4, D.HERO_GLOW, 0.5)):
            c = QColor(farbe)
            g = QRadialGradient(QPointF(fx * r.width(), fy * r.height()), rad * r.width())
            c.setAlphaF(a)
            g.setColorAt(0, c)
            c.setAlphaF(0)
            g.setColorAt(1, c)
            p.fillRect(r, g)


class Kachel(QFrame):
    """Eine Semesterwoche; flach, Hairline, beim Überfahren Tinten-Rand. Ein QFrame, damit die Höhe dem Text folgt."""
    clicked = Signal()

    def __init__(self, woche, titel, text, parent=None):
        super().__init__(parent)
        self.setObjectName("tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(f"{woche}: {titel}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(6)
        lay.addWidget(Q.label(woche, 12, "blue", weight=QFont.DemiBold))
        lay.addWidget(Q.label(titel, 18, weight=QFont.DemiBold, wrap=True))
        lay.addWidget(Q.label(text, 13, "sec", wrap=True))
        lay.addStretch(1)
        for lb in self.findChildren(QLabel):
            lb.setAttribute(Qt.WA_TransparentForMouseEvents)
            lb.setTextInteractionFlags(Qt.NoTextInteraction)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)


class StartSeite(QWidget):
    gehe = Signal(str)          # Name des Navigationseintrags

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 32, 32, 48)
        outer.setSpacing(0)

        self.hero = HeroBand()
        hl = QVBoxLayout(self.hero)
        hl.setContentsMargins(48, 44, 48, 44)
        hl.setSpacing(0)
        hl.addWidget(self._weiss(Q.label("DMATH-ALGO · HSLU · Diskrete Mathematik", 14, weight=QFont.DemiBold)))
        hl.addSpacing(16)
        hl.addWidget(self._weiss(Q.label("Diskrete Mathematik,\nSchritt für Schritt.", 56,
                                         weight=QFont.Bold, display=True, wrap=True)))
        hl.addSpacing(16)
        hl.addWidget(self._weiss(Q.label(
            "Jede Rechnung mit Eingabe, Rechenweg mit Regelnamen, Zeichnung und Animation — "
            "Schreibweise wie in den Folien.", 18, wrap=True)))
        hl.addSpacing(28)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.btn_los = Q.pill("Mit SW 1 beginnen", "hero", lambda: self.gehe.emit("Datentypen"))
        self.btn_aufg = Q.pill("Aufgaben öffnen", "heroghost", lambda: self.gehe.emit("Aufgaben"))
        row.addWidget(self.btn_los)
        row.addWidget(self.btn_aufg)
        row.addStretch(1)
        hl.addLayout(row)
        hl.addStretch(1)
        outer.addWidget(self.hero)

        outer.addSpacing(48)
        outer.addWidget(Q.label("Semesterwochen", 32, weight=QFont.Bold, display=True))
        outer.addSpacing(8)
        outer.addWidget(Q.label("Wähle eine Woche — die Seite öffnet mit der passenden Rechnung.",
                                16, "sec", wrap=True))
        outer.addSpacing(24)
        grid = QGridLayout()
        grid.setSpacing(16)
        self.kacheln = []
        for i, (woche, titel, text, ziel) in enumerate(WOCHEN):
            k = Kachel(woche, titel, text)
            k.clicked.connect(lambda _=False, z=ziel: self.gehe.emit(z))
            grid.addWidget(k, i // 3, i % 3)
            self.kacheln.append(k)
        outer.addLayout(grid)
        outer.addStretch(1)

    @staticmethod
    def _weiss(lb):
        lb.setProperty("colorKey", None)
        lb.setStyleSheet(f"color: {D.ON_DARK}; background: transparent;")
        return lb

    def form_mitte(self) -> QPointF:
        """Wo der Staub auf dem Hero-Band seine Form bildet (Fensterkoordinaten)."""
        r = self.hero.rect()
        pt = self.hero.mapTo(self.window(), r.topRight())
        return QPointF(pt.x() - 150, pt.y() + r.height() / 2)

    def restyle(self):
        pass
