#!/usr/bin/env python3
"""
Manim-Szene zur Prädikatenlogik (SW 3):

  quantoren  Ein Zeiger läuft über das Universum und prüft p(x) Element für
             Element: ∀ bricht beim ersten Gegenbeispiel ab, ∃ beim ersten
             Zeugen. Wie die Schleife `for x in U` im Algorithmus der
             Vorlesung. Auftrag: job_from_quantoren.
"""

from __future__ import annotations

import importlib

from ..rechnen import praedikate as pr
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_ELEMENTE = 14


def job_from_quantoren(kind: str, universe, expr: str, name: str = "p", *,
                       theme: Theme | None = None, quality: str = "low",
                       title: str = "") -> AnimationJob:
    """
    Auftrag 'quantoren'. kind 'forall' oder 'exists'; universe eine Liste, `range`
    oder ein `Universe` (höchstens 14 Elemente); expr der Ausdruck von p(x), z. B. "x < 10".
    """
    kind = {"forall": "forall", "alle": "forall", "exists": "exists", "mindestens": "exists"}.get(
        str(kind).lower())
    if kind is None:
        raise ValueError("kind ist 'forall' oder 'exists'.")
    u = universe if isinstance(universe, pr.Universe) else pr.Universe(universe, name="U")
    if not 1 <= len(u) <= MAX_ELEMENTE:
        raise ValueError(f"Das Universum darf 1 bis {MAX_ELEMENTE} Elemente haben (nicht {len(u)}).")
    p = pr.Predicate.from_expr(name, expr)
    werte = [bool(p(x)) for x in u.items]
    daten = {"kind": kind, "name": name, "universum": u.label() if u.name else "U",
             "elemente": [pr._vs(x) for x in u.items], "werte": werte,
             "ausdruck": pr._pretty(expr)}
    return auftrag("quantoren", daten, title or "Quantoren als Schleife", theme, quality)


def build_scenes():
    """Szenenklasse erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Transform, Triangle, Indicate, LaggedStart, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in "VGroup FadeIn FadeOut Transform Triangle Indicate LaggedStart "
                                 "DOWN UP LEFT RIGHT".split())
    from .anim_kern import bauen
    Basis = bauen()

    class QuantorenScene(Basis):
        """Zeiger, Kacheln und Ergebnisreihe; Abbruch beim ersten entscheidenden Element."""

        def construct(self):
            th, d = self.th, self.d
            alle = d["kind"] == "forall"
            sym, op = ("∀", "∧") if alle else ("∃", "∨")
            el, w = d["elemente"], d["werte"]
            n = len(el)
            name, uni = d["name"], d["universum"]
            self.kopf(f"{sym}x ∈ {uni}: {name}(x)", f"{name}(x):  {d['ausdruck']}")

            # Kacheln mit den Elementen
            br = min(1.4, 12.4 / n)
            kachel = VGroup(*[VGroup(self.karte(br * 0.86, br * 0.86),
                                     self.txt(e, 40 if len(e) < 4 else 28)) for e in el])
            for k in kachel:
                k[1].move_to(k[0])
            kachel.arrange(RIGHT, buff=br * 0.14).move_to([0, 0.5, 0])
            self.erklaere(f"Das Universum {uni}: " + ("alle Elemente müssen p erfüllen." if alle
                                                      else "ein Element mit p genügt."))
            self.play(LaggedStart(*[FadeIn(k, shift=DOWN * 0.25) for k in kachel], lag_ratio=0.1),
                      run_time=0.8 + 0.1 * n)

            pfeil = Triangle(fill_color=th.accent, fill_opacity=1, stroke_width=0).scale(0.2).rotate(
                3.14159265)
            pfeil.next_to(kachel[0], UP, buff=0.3)
            status = self.pille(("Konjunktion: bisher wahr" if alle else "Disjunktion: bisher falsch"), 24)
            status.move_to([0, -2.25, 0])
            self.play(FadeIn(pfeil), FadeIn(status), run_time=0.6)
            self.erklaere(f"Schleife: x läuft durch {uni}, p(x) wird jedes Mal ausgewertet.")

            ergebnis = []
            gefunden = None
            for i, (k, ok) in enumerate(zip(kachel, w)):
                if i:
                    self.play(pfeil.animate.next_to(k, UP, buff=0.3), run_time=0.45)
                fertig = (not ok) if alle else ok
                farbe = th.accent if fertig else th.text
                r = self.txt("1" if ok else "0", 34, farbe).next_to(k, DOWN, buff=0.35)
                haken = self.txt(f"{name}({el[i]})", 20, th.muted).next_to(r, DOWN, buff=0.12)
                self.play(k.animate.shift(UP * 0.18), FadeIn(r, shift=DOWN * 0.15), FadeIn(haken),
                          run_time=0.45)
                ergebnis.append((r, haken))
                if fertig:
                    gefunden = i
                    self.play(k[0].animate.set_stroke(th.accent, 5), k[1].animate.set_color(th.accent),
                              Indicate(k, color=th.accent, scale_factor=1.12), run_time=0.7)
                    break
                self.play(k.animate.shift(DOWN * 0.18), run_time=0.2)

            if alle:
                neu_status = (f"Gegenbeispiel x = {el[gefunden]}: Konjunktion falsch" if gefunden is not None
                              else "Kein Gegenbeispiel: Konjunktion wahr")
            else:
                neu_status = (f"Zeuge x = {el[gefunden]}: Disjunktion wahr" if gefunden is not None
                              else "Kein Zeuge: Disjunktion falsch")
            neu = self.pille(neu_status, 24, fuell=th.accent if gefunden is not None else None,
                             rand=None if gefunden is not None else th.text).move_to(status)
            self.play(Transform(status, neu), run_time=0.7)
            if gefunden is not None and gefunden < n - 1:
                rest = [kachel[j] for j in range(gefunden + 1, n)]
                self.erklaere("Abbruch: der Rest des Universums muss nicht mehr geprüft werden.")
                self.play(*[k.animate.set_opacity(0.3) for k in rest], run_time=0.8)
            elif alle and gefunden is None:
                self.erklaere("Alle n Elemente erfüllen p, kein Gegenbeispiel: ∀x p(x) ist wahr.")
            elif not alle and gefunden is None:
                self.erklaere("Kein Element erfüllt p: ∃x p(x) ist falsch.")
            if gefunden is not None:
                wahr = (not alle)
                self.erklaere(f"{sym}x p(x) ist {'wahr' if wahr else 'falsch'}: "
                              + ("ein einziger Zeuge genügt." if wahr else "ein einziges Gegenbeispiel genügt."))
            self.ende()

    return {"quantoren": QuantorenScene}
