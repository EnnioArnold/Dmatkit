#!/usr/bin/env python3
"""
Manim-Szenen zur vollständigen Induktion (SW 7):

  domino             Dominoeffekt: ein Rahmen läuft über alle Paare (P(k) ⇒ P(k+1)
                     gilt für jedes k), das erste Domino wird geprüft
                     (Induktionsanfang), dann fällt die ganze Reihe. Auftrag:
                     job_from_domino.
  induktion_quadrate Beweis von 1 + 3 + … + (2n − 1) = n² mit wachsenden
                     L-Schichten: n² + (2n + 1) = (n + 1)². Auftrag:
                     job_from_induktion_quadrate.
"""

from __future__ import annotations

import importlib
import math

from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_DOMINOS = 10


def job_from_domino(aussage: str = "", n0: int = 1, anzahl: int = 8, name: str = "P", *,
                    theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'domino': Aussage P(n) (Text, z. B. "1 + 3 + … + (2n − 1) = n²") für n0, n0+1, … (anzahl Dominos)."""
    if not 3 <= anzahl <= MAX_DOMINOS or n0 < 0:
        raise ValueError(f"anzahl zwischen 3 und {MAX_DOMINOS}, n0 ≥ 0.")
    daten = {"aussage": aussage, "n0": n0, "anzahl": anzahl, "name": name}
    return auftrag("domino", daten, title or "Der Dominoeffekt der Induktion", theme, quality)


def job_from_induktion_quadrate(n_max: int = 5, *, theme: Theme | None = None, quality: str = "low",
                                title: str = "") -> AnimationJob:
    """Auftrag 'induktion_quadrate': Summe der ersten n ungeraden Zahlen als Quadrat (n_max zwischen 3 und 8)."""
    if not 3 <= n_max <= 8:
        raise ValueError("n_max zwischen 3 und 8.")
    return auftrag("induktion_quadrate", {"n_max": n_max}, title or "Ungerade Zahlen und Quadrate", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Rectangle, RoundedRectangle, Rotate, AnimationGroup, Indicate,
     LaggedStart, Transform, Line, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in ("VGroup FadeIn FadeOut Create Rectangle RoundedRectangle Rotate AnimationGroup "
                                  "Indicate LaggedStart Transform Line DOWN UP LEFT RIGHT").split())
    import numpy as np

    from .anim_kern import bauen
    Basis = bauen()

    class DominoScene(Basis):
        """Rahmen über die Paare, Test des ersten Dominos, Kettenreaktion."""

        def construct(self):
            th, d = self.th, self.d
            n0, N, P = d["n0"], d["anzahl"], d["name"]
            self.kopf("Vollständige Induktion", d["aussage"] or f"{P}(n) für alle n ≥ {n0}")
            sp = min(1.25, 11.0 / N)
            breit, hoch = 0.4, 1.6
            y_unten = -0.5
            xs = [(i - (N - 1) / 2) * sp - 0.3 for i in range(N)]
            steine = [RoundedRectangle(corner_radius=0.07, width=breit, height=hoch, stroke_color=th.text,
                                       stroke_width=3, fill_color=th.background, fill_opacity=1)
                      .move_to([x, y_unten + hoch / 2, 0]) for x in xs]
            namen = [self.txt(f"{P}({n0 + i})", 26, th.muted).move_to([x, y_unten - 0.45, 0])
                     for i, x in enumerate(xs)]
            punkte = self.txt("…", 40, th.muted).move_to([xs[-1] + sp * 0.9, y_unten + 0.2, 0])
            boden = Line([xs[0] - 1, y_unten, 0], [xs[-1] + sp * 1.5, y_unten, 0], color=th.soft, stroke_width=3)
            self.erklaere(f"Jedes Domino ist eine Aussage {P}(n). Fällt es um, ist die Aussage bewiesen.")
            self.play(Create(boden), LaggedStart(*[FadeIn(s, shift=UP * 0.3) for s in steine], lag_ratio=0.12),
                      LaggedStart(*[FadeIn(t) for t in namen], lag_ratio=0.12), FadeIn(punkte), run_time=2.0)
            self.warte(0.4)

            # Induktionsschritt: der Rahmen läuft über alle Paare
            self.erklaere(f"Induktionsschritt: für jedes k gilt: fällt {P}(k), dann fällt auch {P}(k+1).")
            rahmen = RoundedRectangle(corner_radius=0.2, width=sp + breit + 0.5, height=hoch + 0.5,
                                      stroke_color=th.accent, stroke_width=4)
            rahmen.move_to([(xs[0] + xs[1]) / 2, y_unten + hoch / 2, 0])
            regel = self.txt(f"{P}(k) ⇒ {P}(k+1)", 28, th.accent).next_to(rahmen, UP, buff=0.25)
            lauf = VGroup(rahmen, regel)
            self.play(FadeIn(lauf), run_time=0.6)
            for i in range(1, N - 1):
                self.play(lauf.animate.shift(RIGHT * sp), run_time=0.45)
            self.play(FadeOut(lauf), run_time=0.5)

            # Induktionsanfang
            self.erklaere(f"Induktionsanfang: {P}({n0}) wird direkt geprüft. Das erste Domino ist angestossen.")
            self.play(steine[0].animate.set_stroke(th.accent, 5), namen[0].animate.set_color(th.accent),
                      Indicate(steine[0], color=th.accent, scale_factor=1.12), run_time=0.9)
            self.warte(0.4)

            # Kettenreaktion
            self.erklaere(f"Kettenreaktion: {P}({n0}) ⇒ {P}({n0 + 1}) ⇒ {P}({n0 + 2}) ⇒ … Alle fallen um.")
            faelle = []
            for s, x in zip(steine, xs):
                ecke = np.array([x + breit / 2, y_unten, 0.0])
                faelle.append(AnimationGroup(Rotate(s, angle=-1.3, about_point=ecke),
                                             s.animate.set_fill(th.accent, 1).set_stroke(th.accent, 3)))
            self.play(AnimationGroup(*faelle, lag_ratio=0.4), *[t.animate.set_color(th.accent) for t in namen],
                      run_time=1.8 + 0.5 * N)
            self.warte(0.4)
            schluss = self.pille(f"{P}(n) gilt für alle n ≥ {n0}", 30, fuell=th.accent).move_to([0, 1.7, 0])
            self.erklaere("Anfang und Schritt zusammen beweisen die Aussage für alle n ≥ n₀.")
            self.play(FadeIn(schluss, shift=DOWN * 0.2), run_time=0.8)
            self.ende()

    class InduktionQuadrateScene(Basis):
        """Quadrat aus L-Schichten: 1 + 3 + 5 + … + (2n − 1) = n²."""

        def construct(self):
            th, d = self.th, self.d
            N = d["n_max"]
            z = min(0.62, 4.2 / N)
            ox, oy = -3.6, -1.9                                   # unten links des Quadrats
            self.kopf("Beweis durch vollständige Induktion", "P(n):  1 + 3 + 5 + … + (2n − 1) = n²")

            def zelle(i, j, farbe, deck):
                return Rectangle(width=z, height=z, stroke_color=th.background, stroke_width=3,
                                 fill_color=farbe, fill_opacity=deck).move_to(
                    [ox + (i + 0.5) * z, oy + (j + 0.5) * z, 0])

            schichten = []
            for n in range(1, N + 1):                              # Schicht n: rechte Spalte und obere Zeile
                zs = [zelle(n - 1, j, th.muted, 0.35) for j in range(n)] + \
                     [zelle(i, n - 1, th.muted, 0.35) for i in range(n - 1)]
                schichten.append(VGroup(*zs))
            gleichung = self.txt("1 = 1²", 34).move_to([3.0, 1.4, 0]).align_to([0.6, 0, 0], LEFT)
            self.erklaere("Induktionsanfang: n = 1. Eine Zelle ist ein Quadrat mit Seite 1.")
            self.play(FadeIn(schichten[0]), FadeIn(gleichung), run_time=0.9)
            for n in range(2, N + 1):
                summe = " + ".join(str(2 * k - 1) for k in range(1, n + 1)) if n <= 5 else \
                    "1 + 3 + … + " + str(2 * n - 1)
                self.erklaere(f"n = {n}: ein L mit {2 * n - 1} Zellen kommt dazu, das Quadrat wächst auf {n} × {n}.")
                neu = self.txt(f"{summe} = {n}²", 34).move_to(gleichung).align_to(gleichung, LEFT)
                self.play(*[s.animate.set_fill(th.muted, 0.18) for s in schichten[:n - 1]],
                          LaggedStart(*[FadeIn(c.set_fill(th.accent, 0.9))
                                        for c in schichten[n - 1]], lag_ratio=0.12),
                          Transform(gleichung, neu), run_time=1.2 + 0.1 * n)
                self.warte(0.3)

            # Induktionsschritt allgemein: n → n + 1
            self.erklaere("Induktionsschritt: Gilt P(n), kommt für n + 1 ein L aus n + n + 1 Zellen dazu.")
            letzte = schichten[-1]
            nn = N - 1
            spalte = VGroup(*[letzte[j] for j in range(nn)])
            zeile = VGroup(*letzte[nn + 1:])
            ecke = letzte[nn]
            for s in schichten[:-1]:
                s.set_fill(th.muted, 0.18)
            lab_n1 = self.txt("n", 28, th.accent).next_to(spalte, RIGHT, buff=0.2)
            lab_n2 = self.txt("n", 28, th.accent).next_to(zeile, UP, buff=0.2)
            lab_1 = self.txt("1", 28, th.accent).next_to(ecke, UP + RIGHT, buff=0.05)
            quadrat_n = self.txt("n²", 40, th.text).move_to([ox + (N - 1) * z / 2, oy + (N - 1) * z / 2, 0])
            self.play(FadeIn(lab_n1), FadeIn(lab_n2), FadeIn(lab_1), FadeIn(quadrat_n), run_time=1.0)
            formel = self.txt("n²  +  (n + n + 1)  =  (n + 1)²", 34, th.text).move_to([3.0, -0.3, 0]).align_to([0.6, 0, 0], LEFT)
            self.play(FadeIn(formel, shift=UP * 0.2), run_time=1.0)
            self.warte(0.5)
            rest = self.pille("n² + 2n + 1 = (n + 1)²", 30, fuell=th.accent).move_to([3.0, -1.5, 0]).align_to([0.6, 0, 0], LEFT)
            self.erklaere("Mit der Induktionsvoraussetzung n² ergibt das genau (n + 1)²: P(n) ⇒ P(n + 1).")
            self.play(FadeIn(rest, shift=UP * 0.2), run_time=0.9)
            self.ende()

    return {"domino": DominoScene, "induktion_quadrate": InduktionQuadrateScene}
