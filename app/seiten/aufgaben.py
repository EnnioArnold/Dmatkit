"""
Aufgaben aus den Übungsserien (aufgaben/exercises.py): links die Liste je Woche, rechts Aufgabe und
Lösung. Ein Knopf zeigt die Lösung und blendet sie wieder aus.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QVBoxLayout, QWidget

import dmatkit_qt as Q
from dmatkit.aufgaben import exercises as E
from dmatkit.rechnen.render import Result, Step


def aufgabe_als_result(ex) -> Result:
    """Die Aufgabe selbst (Text, Quelle, Hinweis) im Format des Rechenwegs, ohne Lösung."""
    out = Result()
    out.title, out.summary = f"{ex.id} — {ex.title}", ex.task
    if ex.source:
        out.steps.append(Step("Quelle", detail=ex.source))
    if ex.hint:
        out.warnings.append(f"Hinweis: {ex.hint}")
    return out


class AufgabenSeite(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.win = window
        self.decimal = Q.einstellung("dezimal", False, bool)
        self.keys: list[str] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 32)
        outer.setSpacing(0)
        outer.addWidget(Q.label("SW 1 – SW 12", 12, "ter", weight=QFont.DemiBold))
        outer.addSpacing(4)
        outer.addWidget(Q.label("Aufgaben", 40, weight=QFont.Bold, display=True))
        outer.addSpacing(8)
        outer.addWidget(Q.label("Die Aufgaben der Übungsserien mit Rechenweg — erst selbst rechnen, dann "
                                "vergleichen. Soll-Werte nur aus den Serien und Musterlösungen.",
                                16, "sec", wrap=True))
        outer.addSpacing(24)
        cols = QHBoxLayout()
        cols.setSpacing(24)
        outer.addLayout(cols, 1)

        self.card_list = Q.Card()
        cols.addWidget(self.card_list, 2)
        lay = self.card_list.lay
        top = QHBoxLayout()
        top.addWidget(Q.label("Woche", 16, weight=QFont.DemiBold))
        top.addStretch(1)
        self.drop = Q.Dropdown(["Alle"] + [f"SW{n}" for n in range(1, 13)], value="Alle")
        self.drop.setFixedWidth(120)
        self.drop.picked.connect(self.filter)
        top.addWidget(self.drop)
        lay.addLayout(top)
        lay.addSpacing(12)
        self.liste = QListWidget()
        self.liste.setFont(Q.FONTS.f(14))
        self.liste.setMinimumHeight(480)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setTextElideMode(Qt.ElideRight)
        self.liste.currentRowChanged.connect(self.zeigen)
        lay.addWidget(self.liste, 1)

        self.card_out = Q.Card()
        self.card_out.setMinimumHeight(560)
        cols.addWidget(self.card_out, 3)
        olay = self.card_out.lay
        row = QHBoxLayout()
        row.setSpacing(8)
        self.gezeigt = False
        self.btn = Q.pill("Lösung zeigen", "primary", self.umschalten)
        row.addWidget(self.btn)
        self.seg_fmt = Q.Segmented(["Exakt", "Dezimal"], int(self.decimal))
        self.seg_fmt.changed.connect(self._format)
        row.addWidget(self.seg_fmt)
        row.addStretch(1)
        olay.addLayout(row)
        olay.addSpacing(16)
        self.view = Q.ResultView()
        olay.addWidget(self.view, 1)
        self.filter("Alle")

    def set_decimal(self, on: bool):
        self.decimal = on
        self.seg_fmt.set_value(int(on))

    def filter(self, woche: str):
        keys = E.liste(None if woche == "Alle" else woche)
        self.keys = list(keys)
        self.liste.blockSignals(True)
        self.liste.clear()
        for k in self.keys:
            self.liste.addItem(f"{k}   {E.EXERCISES[k].title}")
        self.liste.blockSignals(False)
        if self.keys:
            self.liste.setCurrentRow(0)
        self.zeigen()

    def key(self) -> str:
        return self.keys[max(0, self.liste.currentRow())]

    def _knopf(self):
        self.btn.setText("Lösung verbergen" if self.gezeigt else "Lösung zeigen")

    def umschalten(self):
        """Ein Knopf: erst Lösung zeigen, danach wieder verbergen."""
        self.zeigen() if self.gezeigt else self.loesen()

    def zeigen(self, _row=None):
        """Nur die Aufgabe, ohne Lösung."""
        self.gezeigt = False
        self._knopf()
        if not self.keys:
            return
        self.view.show_result(aufgabe_als_result(E.aufgabe(self.key())), self.decimal)

    def _format(self, i: int):
        self.decimal = bool(i)
        self.loesen() if self.gezeigt else self.zeigen()

    def loesen(self):
        ex = E.aufgabe(self.key())
        try:
            res = E.loesen(ex.id)
        except Exception as exc:                      # die Seite darf nie abstürzen
            self.view.show_error(f"{ex.hint}\n\n{exc}" if ex.hint else str(exc))
        else:
            res.decimal = self.decimal
            self.view.show_result(res, self.decimal)
        self.gezeigt = True
        self._knopf()
        Q.funken_bei(self.btn)

    def restyle(self):
        self.loesen() if self.gezeigt else self.zeigen()
