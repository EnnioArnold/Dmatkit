#!/usr/bin/env python3
"""
Manim-Szenen zur Analyse von Algorithmen (SW 5):

  wachstum    Laufzeitfunktionen wachsen gleichzeitig mit n; die Punkte laufen
              auf den Kurven mit, rechts stehen die aktuellen Werte, die
              Exponentialfunktion verlässt das Bild. Auftrag: job_from_wachstum.
  o_notation  f ∈ O(g): g wird mit der Konstanten C hochgezogen, bis C·g über f
              liegt; der Schnittpunkt wandert zu n₀. Auftrag: job_from_o_notation.
"""

from __future__ import annotations

import importlib

import sympy as sp

from ..rechnen import algorithmen as alg
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag, hoch

STANDARD = {"n": "n", "n·log₂ n": "n*log(n,2)", "n²": "n**2", "2ⁿ": "2**n"}


def _wert(expr: str, n: float) -> float:
    return float(alg.parse_term(expr).subs(alg._sym("n"), n).evalf())


def job_from_wachstum(funcs: dict | None = None, n_max: int = 10, *, theme: Theme | None = None,
                      quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'wachstum': {Beschriftung: Term in n}, der letzte wächst am schnellsten (Orange)."""
    funcs = funcs or STANDARD
    if not 2 <= len(funcs) <= 5 or not 4 <= n_max <= 40:
        raise ValueError("2 bis 5 Funktionen und n_max zwischen 4 und 40.")
    eintraege = []
    for name, term in funcs.items():
        e = alg.parse_term(term)
        if e.free_symbols - {alg._sym("n")}:
            raise ValueError(f"Der Term {term!r} darf nur n enthalten.")
        eintraege.append([name, str(e)])
    daten = {"funktionen": eintraege, "n_max": n_max}
    return auftrag("wachstum", daten, title or "Wachstum von Laufzeiten", theme, quality)


def job_from_o_notation(f: str, g: str, *, C=None, x0=None, n_max: int | None = None,
                        theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """
    Auftrag 'o_notation': f ∈ O(g) mit Zeugen C und n₀. Ohne C und x0 sucht `big_o` die Zeugen; sie werden
    nachgeprüft (f(n) ≤ C·g(n) für alle ganzen n ≥ n₀ bis n_max).
    """
    fe, ge = alg.parse_term(f), alg.parse_term(g)
    if C is None or x0 is None:
        r = alg.big_o(str(fe).replace("n", "x"), str(ge).replace("n", "x"))
        if not r.holds:
            raise ValueError("f ist nicht in O(g).")
        C, x0 = (r.C if C is None else C), (r.x0 if x0 is None else x0)
    n_max = n_max or max(8, int(3 * x0))
    for n in range(max(int(x0), 1), n_max + 1):
        if _wert(str(fe), n) > C * _wert(str(ge), n) + 1e-9:
            raise ValueError(f"Mit C = {C} und n₀ = {x0} gilt f(n) ≤ C·g(n) nicht für n = {n}.")
    daten = {"f": str(fe), "g": str(ge), "C": float(C), "x0": float(x0), "n_max": n_max}
    return auftrag("o_notation", daten, title or "Die O-Notation", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    import numpy as np
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Line, Dot, ValueTracker, always_redraw, VMobject, DashedLine,
     Rectangle, Indicate, interpolate_color, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in ("VGroup FadeIn FadeOut Create Line Dot ValueTracker always_redraw VMobject "
                                  "DashedLine Rectangle Indicate interpolate_color DOWN UP LEFT RIGHT").split())
    from .anim_kern import bauen
    Basis = bauen()
    n_sym = alg._sym("n")

    def zahl(x: float) -> str:
        return f"{x:,.0f}".replace(",", "’") if x >= 100 else f"{x:.1f}".rstrip("0").rstrip(".")

    class Koord(Basis):
        """Achsen links, Platz für Beschriftungen rechts."""

        def achsen(self, xmax, ymax, ursprung=(-5.6, -2.3), breite=8.8, hoehe=4.0, xticks=None):
            th = self.th
            o = np.array([ursprung[0], ursprung[1], 0.0])
            self.p = lambda x, y: o + np.array([x / xmax * breite, y / ymax * hoehe, 0.0])
            self.xmax, self.ymax = xmax, ymax
            xa = Line(self.p(0, 0), self.p(xmax, 0) + RIGHT * 0.2, color=th.text, stroke_width=3)
            ya = Line(self.p(0, 0), self.p(0, ymax) + UP * 0.2, color=th.text, stroke_width=3)
            ticks = VGroup()
            for t in (xticks or range(0, int(xmax) + 1, max(1, int(xmax) // 8))):
                ticks.add(Line(self.p(t, 0) + DOWN * 0.07, self.p(t, 0) + UP * 0.07, color=th.text, stroke_width=2))
                ticks.add(self.txt(str(t), 20, th.muted).next_to(self.p(t, 0), DOWN, buff=0.15))
            nx = self.txt("n", 26, th.muted).next_to(xa, RIGHT, buff=0.1)
            ny = self.txt("Schritte", 22, th.muted).next_to(ya, UP, buff=0.12).align_to(ya, LEFT)
            return VGroup(xa, ya, ticks, nx, ny)

        def kurve(self, fn, bis, farbe, breite=5, schritte=90):
            """Polygonzug von 0 bis `bis`, am oberen Rand abgeschnitten."""
            xs = np.linspace(0.02, max(bis, 0.03), max(2, int(schritte * bis / self.xmax) + 2))
            pts, last = [], None
            for x in xs:
                y = fn(x)
                if y > self.ymax:
                    if last is not None:
                        t = (self.ymax - last[1]) / (y - last[1])
                        pts.append(self.p(last[0] + t * (x - last[0]), self.ymax))
                    break
                pts.append(self.p(x, y))
                last = (x, y)
            m = VMobject(stroke_color=farbe, stroke_width=breite)
            m.set_points_as_corners(pts if len(pts) >= 2 else [self.p(0, 0), self.p(0.01, 0)])
            return m

    class WachstumScene(Koord):
        """Kurven wachsen mit n; Punkte, Namen und Werte gehen mit."""

        def construct(self):
            th, d = self.th, self.d
            namen = [f[0] for f in d["funktionen"]]
            fns = [sp.lambdify(n_sym, alg.parse_term(f[1]), "math") for f in d["funktionen"]]
            nm = d["n_max"]
            werte = sorted(fn(nm) for fn in fns)
            ymax = (werte[-2] if len(werte) > 2 else werte[-1]) * 1.12
            k = len(fns)
            farben = [interpolate_color(th.text, th.muted, i / max(k - 2, 1)) for i in range(k - 1)] + [th.accent]
            self.kopf("Wachstum von Laufzeiten", "Schritte T(n) bei Eingabegrösse n")
            ax = self.achsen(nm, ymax)
            self.erklaere("Jede Funktion zählt die Schritte eines Algorithmus bei Eingabegrösse n.")
            self.play(Create(ax), run_time=1.2)

            t = ValueTracker(0.02)
            kurven = [always_redraw(lambda fn=fn, c=c: self.kurve(fn, t.get_value(), c)) for fn, c in zip(fns, farben)]

            def punkt(fn, c):
                return always_redraw(lambda: Dot(self.p(*self._spitze(fn, t.get_value())), radius=0.09, color=c))

            def beschr(i, fn, c):
                return always_redraw(lambda: self.txt(namen[i], 24, c).next_to(
                    self.p(*self._spitze(fn, t.get_value())), RIGHT, buff=0.2))

            self._spitze = lambda fn, x: (x, min(fn(x), self.ymax))
            punkte = [punkt(fn, c) for fn, c in zip(fns, farben)]
            labels = [beschr(i, fn, c) for i, (fn, c) in enumerate(zip(fns, farben))]
            senkrecht = always_redraw(lambda: DashedLine(self.p(t.get_value(), 0),
                                                         self.p(t.get_value(), self.ymax), color=th.soft, stroke_width=3))

            # Tabelle der aktuellen Werte, nur neu gesetzt, wenn sich ganzzahliges n ändert
            tab = VGroup()
            tab.cache = None

            def baue(m):
                n = int(round(t.get_value()))
                if n == m.cache:
                    return
                m.cache = n
                zeilen = [self.txt(f"bei n = {n}", 24, th.muted)]
                for i, fn in enumerate(fns):
                    zeilen.append(self.txt(f"{namen[i]} = {zahl(fn(max(n, 0.0001)))}", 26, farben[i]))
                neu = VGroup(*zeilen).arrange(DOWN, aligned_edge=LEFT, buff=0.22).to_corner(UP + RIGHT, buff=0.8)
                neu.shift(DOWN * 0.8)
                m.become(neu)
                m.cache = n

            tab.add_updater(baue)
            self.add(senkrecht, *kurven, *punkte, *labels, tab)
            self.erklaere("Mit wachsendem n laufen die Kurven auseinander.")
            self.play(t.animate.set_value(nm), run_time=8.0, rate_func=mod.linear)
            for m in (*punkte, *labels, senkrecht, tab):
                m.clear_updaters()
            self.warte(0.5)
            self.erklaere("2ⁿ verlässt das Bild: Exponentielle Laufzeit ist für grosse n unbrauchbar.")
            self.play(Indicate(labels[-1], color=th.accent), run_time=0.9)
            rang = "  <  ".join(f"Θ({hoch(n)})" for n in [x.replace("·log₂ n", " log n") for x in namen])
            self.erklaere("Rangfolge: " + rang)
            self.ende()

    class ONotationScene(Koord):
        """C·g wird hochgezogen; der Schnittpunkt mit f wandert zu n₀."""

        def construct(self):
            th, d = self.th, self.d
            f = sp.lambdify(n_sym, alg.parse_term(d["f"]), "math")
            g = sp.lambdify(n_sym, alg.parse_term(d["g"]), "math")
            C, x0, nm = d["C"], d["x0"], d["n_max"]
            ymax = f(nm) * 1.05
            self.kopf("Die O-Notation: f ∈ O(g)", f"f(n) = {hoch(d['f'].replace('**', '^').replace('*', '·'))}"
                      f",   g(n) = {hoch(d['g'].replace('**', '^').replace('*', '·'))}")
            ax = self.achsen(nm, ymax, xticks=sorted({0, int(x0), nm, *range(0, nm + 1, max(1, nm // 6))}))
            self.erklaere("f ist die Laufzeit, g die Vergleichsfunktion.")
            self.play(Create(ax), run_time=1.0)
            kf = self.kurve(f, nm, th.text)
            lf = self.txt("f", 30, th.text).next_to(self.p(nm, min(f(nm), ymax)), RIGHT, buff=0.15)
            self.play(Create(kf), FadeIn(lf), run_time=1.5)

            c = ValueTracker(1.0)
            kg = always_redraw(lambda: self.kurve(lambda x: c.get_value() * g(x), nm, th.accent))
            lg = always_redraw(lambda: self.txt(f"{zahl(c.get_value())}·g", 30, th.accent).next_to(
                self.p(nm, min(c.get_value() * g(nm), ymax)), RIGHT, buff=0.15))

            def kreuz():
                """Letzter Punkt, an dem f noch über C·g liegt (sonst 0)."""
                xs = np.linspace(0.02, nm, 3000)
                ueber = [x for x in xs if f(x) > c.get_value() * g(x)]
                return ueber[-1] if ueber else 0.0

            marke = always_redraw(lambda: VGroup(
                DashedLine(self.p(kreuz(), 0), self.p(kreuz(), min(f(kreuz()), ymax)), color=th.muted, stroke_width=3),
                Dot(self.p(kreuz(), min(f(kreuz()), ymax)), radius=0.09, color=th.text)))
            n0 = always_redraw(lambda: self.txt(f"n₀ ≈ {kreuz():.1f}", 24, th.muted).next_to(
                self.p(kreuz(), 0), DOWN, buff=0.45))
            self.erklaere("g wird mit einer Konstanten C multipliziert und wächst nach oben.")
            self.add(kg, lg, marke, n0)
            self.play(FadeIn(kg), FadeIn(lg), run_time=0.6)
            self.play(c.animate.set_value(C), run_time=5.0)
            self.warte(0.4)
            self.erklaere(f"Ab n₀ liegt C·g über f: f(n) ≤ {zahl(C)}·g(n) für alle n ≥ {zahl(d['x0'])}.")
            band = Rectangle(width=self.p(nm, 0)[0] - self.p(d["x0"], 0)[0], height=self.p(0, ymax)[1] - self.p(0, 0)[1],
                             stroke_width=0, fill_color=th.accent, fill_opacity=0.08).move_to(
                [(self.p(nm, 0)[0] + self.p(d["x0"], 0)[0]) / 2, (self.p(0, ymax)[1] + self.p(0, 0)[1]) / 2, 0])
            self.play(FadeIn(band), run_time=1.0)
            kasten = VGroup(self.pille("f ∈ O(g)", 30, fuell=th.accent),
                            self.txt(f"C = {zahl(C)},  n₀ = {zahl(d['x0'])}", 26, th.text)).arrange(DOWN, buff=0.25)
            kasten.move_to([5.4, 0.2, 0])
            self.play(FadeIn(kasten, shift=LEFT * 0.2), run_time=0.8)
            self.ende()

    return {"wachstum": WachstumScene, "o_notation": ONotationScene}
