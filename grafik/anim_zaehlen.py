#!/usr/bin/env python3
"""
Manim-Szenen zu den Zähltechniken (SW 8 und 9):

  kombinationen  Wie viele k-Teilmengen hat eine n-Menge? Erst alle geordneten
                 Auswahlen (n·(n−1)·…), dann fallen sie in Gruppen zu je k!
                 Reihenfolgen; die Gruppen werden gezählt: C(n, k).
                 Auftrag: job_from_kombinationen.
  inklusion      Inklusion und Exklusion am Venn-Diagramm: erst alle Mengen
                 summieren (Schnitte doppelt), dann Paarschnitte abziehen,
                 dann den Dreierschnitt addieren. Auftrag: job_from_inklusion.
"""

from __future__ import annotations

import importlib
import itertools
import math

from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_N = 6
MAX_K = 4


def _fmt(v: int) -> str:
    return f"{v:,}".replace(",", "’")


def job_from_kombinationen(n: int = 5, k: int = 3, *, theme: Theme | None = None, quality: str = "low",
                           title: str = "") -> AnimationJob:
    """Auftrag 'kombinationen': C(n, k) ohne Wiederholung (n höchstens 6, k höchstens 4)."""
    if not (1 <= k <= min(n, MAX_K) and n <= MAX_N):
        raise ValueError(f"Die Animation zeigt n ≤ {MAX_N} und 1 ≤ k ≤ min(n, {MAX_K}).")
    namen = "ABCDEF"[:n]
    gruppen = ["".join(c) for c in itertools.combinations(namen, k)]
    daten = {"n": n, "k": k, "namen": list(namen), "gruppen": gruppen,
             "geordnet": math.perm(n, k), "reihenfolgen": math.factorial(k), "anzahl": math.comb(n, k)}
    return auftrag("kombinationen", daten, title or f"C({n}, {k}): Teilmengen zählen", theme, quality)


def job_from_inklusion(limit: int = 1000, divisors=(2, 3, 5), *, theme: Theme | None = None,
                       quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'inklusion': Zahlen von 1 bis limit, die durch mindestens einen von 2 oder 3 Teilern teilbar sind."""
    ds = [int(d) for d in divisors]
    if len(ds) not in (2, 3) or min(ds) < 2 or limit < max(ds):
        raise ValueError("Zwei oder drei Teiler (je ≥ 2) und limit ≥ grösster Teiler.")

    def schnitt(teil):
        return limit // math.lcm(*[ds[i] for i in teil])
    einzel = [schnitt((i,)) for i in range(len(ds))]
    paare = [[i, j, schnitt((i, j))] for i, j in itertools.combinations(range(len(ds)), 2)]
    dreier = schnitt(tuple(range(3))) if len(ds) == 3 else None
    total = sum(einzel) - sum(p[2] for p in paare) + (dreier or 0)
    daten = {"limit": limit, "teiler": ds, "einzel": einzel, "paare": paare, "dreier": dreier, "summe": total}
    return auftrag("inklusion", daten, title or "Inklusion und Exklusion", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Circle, Intersection, Indicate, LaggedStart, Transform, Dot,
     RoundedRectangle, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in ("VGroup FadeIn FadeOut Create Circle Intersection Indicate LaggedStart "
                                  "Transform Dot RoundedRectangle DOWN UP LEFT RIGHT").split())
    import numpy as np

    from .anim_kern import bauen
    Basis = bauen()

    class KombinationenScene(Basis):
        """Geordnete Auswahlen fallen in Gruppen zu je k! Reihenfolgen; die Gruppen sind die Teilmengen."""

        def construct(self):
            th, d = self.th, self.d
            n, k, namen = d["n"], d["k"], d["namen"]
            gruppen, geordnet, kfak, anzahl = d["gruppen"], d["geordnet"], d["reihenfolgen"], d["anzahl"]
            self.kopf(f"Teilmengen zählen: C({n}, {k})", f"{k} von {n} Elementen wählen, die Reihenfolge ist egal")

            # Elemente
            krs = VGroup(*[VGroup(Circle(radius=0.34, stroke_color=th.text, stroke_width=3),
                                  self.txt(a, 28)) for a in namen])
            for c in krs:
                c[1].move_to(c[0])
            krs.arrange(RIGHT, buff=0.45).move_to([0, 1.9, 0])
            self.erklaere(f"Die Menge hat {n} Elemente: {', '.join(namen)}.")
            self.play(LaggedStart(*[FadeIn(c, shift=DOWN * 0.2) for c in krs], lag_ratio=0.12), run_time=1.2)

            # Eine Auswahl, k! Reihenfolgen
            erste = gruppen[0]
            self.erklaere(f"Wählt man {k} Elemente in einer Reihenfolge, entstehen {k}·…·1 = {kfak} Anordnungen derselben Auswahl.")
            self.play(*[krs[namen.index(a)][0].animate.set_fill(th.accent, 1).set_stroke(th.accent)
                        for a in erste], *[krs[namen.index(a)][1].animate.set_color(th.background) for a in erste],
                      run_time=0.8)
            perms = ["".join(p) for p in itertools.permutations(erste)]
            zeigen = perms[:12]
            pills = VGroup(*[self.pille(p, 22, rand=th.soft, innen=0.14) for p in zeigen])
            pills.arrange_in_grid(rows=min(3, math.ceil(len(zeigen) / 6)) if len(zeigen) > 6 else 1, buff=0.18)
            pills.move_to([3.3, 1.9, 0])
            self.play(LaggedStart(*[FadeIn(p, shift=RIGHT * 0.2) for p in pills], lag_ratio=0.15),
                      run_time=1.0 + 0.1 * len(zeigen))
            self.warte(0.5)
            self.play(FadeOut(pills), *[krs[namen.index(a)][0].animate.set_fill(th.background, 0).set_stroke(th.text)
                                         for a in erste],
                      *[krs[namen.index(a)][1].animate.set_color(th.text) for a in erste], run_time=0.6)

            # Alle geordneten Auswahlen als Punkte
            faktoren = " · ".join(str(n - i) for i in range(k))
            self.erklaere(f"Alle geordneten Auswahlen: {faktoren} = {_fmt(geordnet)}.")
            ab = 0.17 if geordnet > 120 else 0.22
            cols = 24 if geordnet > 120 else 20
            rows = math.ceil(geordnet / cols)
            start = [np.array([-cols * ab / 2 + (i % cols) * ab + ab / 2, 0.9 - (i // cols) * ab, 0.0])
                     for i in range(geordnet)]
            punkte = VGroup(*[Dot(p, radius=ab * 0.38, color=th.muted) for p in start])
            zahl = self.txt(f"{faktoren} = {_fmt(geordnet)}", 34, th.text).move_to([0, 0.9 - rows * ab - 0.55, 0])
            self.play(LaggedStart(*[FadeIn(p) for p in punkte], lag_ratio=0.5 / max(geordnet, 1)),
                      FadeIn(zahl), run_time=1.5)
            self.warte(0.6)

            # In Gruppen zu je k! Punkten umordnen
            self.erklaere(f"Jede Auswahl kommt {kfak}-mal vor: die {_fmt(geordnet)} Punkte fallen in Gruppen zu je {kfak}.")
            gc = math.ceil(math.sqrt(anzahl * 1.8))
            gr = math.ceil(anzahl / gc)
            kw, kh = min(1.9, 10.0 / gc), min(1.3, 3.0 / gr)
            pcols = max(1, min(kfak, int(round(math.sqrt(kfak * 2)))))
            karten, ziele = VGroup(), []
            for gi, g in enumerate(gruppen):
                cx = ((gi % gc) - (gc - 1) / 2) * (kw + 0.2)
                cy = 0.55 - (gi // gc) * (kh + 0.2)
                karten.add(VGroup(RoundedRectangle(corner_radius=0.12, width=kw, height=kh, stroke_color=th.soft,
                                                   stroke_width=2.5),
                                  self.txt(g, 20, th.muted).move_to([cx, cy + kh / 2 - 0.2, 0])))
                karten[-1][0].move_to([cx, cy, 0])
                prow = math.ceil(kfak / pcols)
                for pi in range(kfak):
                    ziele.append(np.array([cx + ((pi % pcols) - (pcols - 1) / 2) * 0.26,
                                           cy - 0.12 - ((pi // pcols) - (prow - 1) / 2) * 0.24, 0.0]))
            self.play(FadeOut(zahl), *[Create(c[0]) for c in karten], *[FadeIn(c[1]) for c in karten], run_time=0.8)
            self.play(LaggedStart(*[p.animate.move_to(t).set_color(th.text) for p, t in zip(punkte, ziele)],
                                  lag_ratio=0.6 / max(geordnet, 1)), run_time=2.0)
            self.warte(0.3)

            # Gruppen zählen
            self.erklaere(f"Jede Gruppe ist eine Teilmenge. Gezählt: {_fmt(geordnet)} ÷ {kfak} = {anzahl}.")
            zaehler = self.txt("0", 56, th.accent).move_to([5.6, 0.2, 0])
            self.play(FadeIn(zaehler), run_time=0.3)
            for i, c in enumerate(karten, 1):
                neu = self.txt(str(i), 56, th.accent).move_to(zaehler)
                self.play(c[0].animate.set_stroke(th.accent, 4), c[1].animate.set_color(th.accent),
                          Transform(zaehler, neu), run_time=max(0.18, 1.8 / anzahl))
            formel = self.pille(f"C({n}, {k}) = {n}! / ({k}! · {n - k}!) = {anzahl}", 30, fuell=th.accent)
            formel.move_to([0, -2.3, 0])
            self.play(FadeIn(formel, shift=UP * 0.2), run_time=0.9)
            self.ende()

    class InklusionScene(Basis):
        """Venn-Diagramm: Summe, Paarschnitte abziehen, Dreierschnitt addieren."""

        def construct(self):
            th, d = self.th, self.d
            ds, ein, paare, dreier = d["teiler"], d["einzel"], d["paare"], d["dreier"]
            m = len(ds)
            self.kopf("Inklusion und Exklusion", f"Zahlen von 1 bis {_fmt(d['limit'])}, teilbar durch " +
                      " oder ".join(str(x) for x in ds))
            r = 1.3
            zentren = [np.array(p) for p in ([(-0.7, 0.45), (0.7, 0.45), (0.0, -0.75)] if m == 3
                                             else [(-0.75, 0.0), (0.75, 0.0)])]
            off = np.array([-3.4, -0.1, 0.0])
            kreise = [Circle(radius=r, stroke_color=th.text, stroke_width=3.5, fill_color=th.muted,
                             fill_opacity=0.10).move_to(off + np.append(c, 0.0)) for c in zentren]
            mitte0 = np.mean(zentren, axis=0)
            namen = []
            for x, c in zip(ds, zentren):
                v = (c - mitte0) / max(np.linalg.norm(c - mitte0), 1e-9)
                namen.append(self.txt(f"durch {x}", 24, th.muted).move_to(
                    off + np.append(c + v * (r + 0.5), 0.0)))
            self.erklaere("Jede Menge Sᵢ enthält die Vielfachen eines Teilers dᵢ.")
            self.play(*[Create(c) for c in kreise], *[FadeIn(t) for t in namen], run_time=1.4)

            def lage(i):
                """Beschriftungsort im Teil von Kreis i, der zu keinem anderen gehört."""
                c = zentren[i]
                mitte = np.mean(zentren, axis=0)
                richtung = (c - mitte) / max(np.linalg.norm(c - mitte), 1e-9)
                return off + np.append(c + richtung * r * 0.5, 0.0)

            zahlen = [self.txt(_fmt(e), 30, th.text).move_to(lage(i)) for i, e in enumerate(ein)]
            summe = sum(ein)
            teil = "  +  ".join(_fmt(e) for e in ein)
            gl = self.txt(f"{teil}  =  {_fmt(summe)}", 32, th.text).move_to([3.4, 1.4, 0])
            if gl.width > 6.0:
                gl.scale(6.0 / gl.width)
            gl.align_to([0.7, 0, 0], LEFT)
            self.erklaere("1. Summe: alle Mengen einzeln zählen. Zahlen in mehreren Mengen sind doppelt gezählt.")
            self.play(LaggedStart(*[FadeIn(z) for z in zahlen], lag_ratio=0.3), FadeIn(gl), run_time=1.5)
            self.warte(0.5)

            # Paarschnitte
            regionen = {}
            for i, j, wert in paare:
                reg = Intersection(kreise[i], kreise[j], stroke_width=0, fill_color=th.accent, fill_opacity=0.45)
                regionen[(i, j)] = (reg, wert)
            kopf2 = "  −  ".join(_fmt(w) for _, _, w in paare)
            ex = sum(w for _, _, w in paare)
            gl2 = self.txt(f"−  {kopf2}  =  {_fmt(summe - ex)}", 32, th.text).move_to(gl).shift(DOWN * 0.9)
            gl2.align_to(gl, LEFT)
            if gl2.width > 6.0:
                gl2.scale(6.0 / gl2.width).align_to(gl, LEFT)
            self.erklaere("2. Exklusion: die Schnitte von je zwei Mengen einmal abziehen.")
            labs = []
            for (i, j), (reg, wert) in regionen.items():
                if m == 3:
                    mid = (zentren[i] + zentren[j]) / 2
                    ort = off + np.append(mid + (mid - zentren[3 - i - j]) / max(np.linalg.norm(mid - zentren[3 - i - j]), 1e-9)
                                          * r * 0.55, 0.0)
                else:
                    ort = reg.get_center()
                lab = self.txt(_fmt(wert), 22, th.text).move_to(ort)
                labs.append(lab)
            self.play(*[FadeIn(reg) for reg, _ in regionen.values()], FadeIn(gl2),
                      *[z.animate.set_opacity(0.45) for z in zahlen], run_time=1.2)
            self.play(*[FadeIn(l) for l in labs], run_time=0.6)
            self.warte(0.5)

            if dreier is not None:
                mitte = Intersection(kreise[0], kreise[1], kreise[2], stroke_width=0, fill_color=th.accent,
                                     fill_opacity=0.9)
                gl3 = self.txt(f"+  {_fmt(dreier)}  =  {_fmt(d['summe'])}", 32, th.text).move_to(gl2).shift(DOWN * 0.9)
                gl3.align_to(gl, LEFT)
                lab3 = self.txt(_fmt(dreier), 20, th.background).move_to(mitte.get_center())
                self.erklaere("3. Inklusion: der Schnitt aller drei wurde zu oft abgezogen, er kommt einmal zurück.")
                self.play(FadeIn(mitte), FadeIn(lab3), FadeIn(gl3), run_time=1.2)
                letzte = gl3
            else:
                letzte = gl2
            ende = self.pille(f"|S| = {_fmt(d['summe'])}", 36, fuell=th.accent)
            ende.next_to(letzte, DOWN, buff=0.5).align_to(gl, LEFT)
            self.erklaere(f"{_fmt(d['summe'])} Zahlen sind teilbar, {_fmt(d['limit'] - d['summe'])} nicht.")
            self.play(FadeIn(ende, shift=UP * 0.2), run_time=0.9)
            self.ende()

    return {"kombinationen": KombinationenScene, "inklusion": InklusionScene}
