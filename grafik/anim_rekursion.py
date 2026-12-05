#!/usr/bin/env python3
"""
Manim-Szene zur Rekursion (SW 6):

  aufrufbaum  Der Rekursionsbaum entsteht in der Reihenfolge der Aufrufe: ein
              Zeiger wandert hinab (Aufruf) und wieder hinauf (Rückkehr, der
              Rückgabewert steht am Knoten); rechts wächst und schrumpft der
              Aufrufstapel. Auftrag: job_from_aufrufbaum.
"""

from __future__ import annotations

import importlib

from ..rechnen import rekursion as rek
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_KNOTEN = 31


def job_from_aufrufbaum(alg: str, arg, *, theme: Theme | None = None, quality: str = "low",
                        title: str = "") -> AnimationJob:
    """Auftrag 'aufrufbaum': `recursion_tree(alg, arg)` als Knotenliste (Vorordnung) mit Eltern, Tiefe, Wert."""
    r = rek.recursion_tree(alg, arg)
    if r.calls > MAX_KNOTEN:
        raise ValueError(f"Der Baum hat {r.calls} Aufrufe; die Animation zeigt höchstens {MAX_KNOTEN}.")
    ids = {id(k): i for i, k in enumerate(r.nodes)}
    eltern = {}
    for k in r.nodes:
        for c in k.children:
            eltern[ids[id(c)]] = ids[id(k)]
    knoten = [{"label": k.label, "wert": str(k.value), "tiefe": k.depth, "eltern": eltern.get(i, -1)}
              for i, k in enumerate(r.nodes)]
    daten = {"knoten": knoten, "kopf": r.root.label, "aufrufe": r.calls, "ergebnis": str(r.value)}
    return auftrag("aufrufbaum", daten, title or "Der Rekursionsbaum", theme, quality)


def build_scenes():
    """Szenenklasse erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Line, Dot, Indicate, LaggedStart, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in "VGroup FadeIn FadeOut Create Line Dot Indicate LaggedStart "
                                 "DOWN UP LEFT RIGHT".split())
    import numpy as np

    from .anim_kern import bauen
    Basis = bauen()

    class AufrufbaumScene(Basis):
        """Aufruf hinab, Rückkehr hinauf; der Stapel auf der rechten Seite geht mit."""

        def construct(self):
            th, d = self.th, self.d
            kn = d["knoten"]
            n = len(kn)
            kinder = {i: [] for i in range(n)}
            for i, k in enumerate(kn):
                if k["eltern"] >= 0:
                    kinder[k["eltern"]].append(i)
            tiefe = max(k["tiefe"] for k in kn)
            # x: Blätter gleichmässig, Eltern in der Mitte ihrer Kinder
            x, zaehler = {}, [0]

            def lege(i):
                if not kinder[i]:
                    x[i] = zaehler[0]
                    zaehler[0] += 1
                else:
                    for c in kinder[i]:
                        lege(c)
                    x[i] = (x[kinder[i][0]] + x[kinder[i][-1]]) / 2
            lege(0)
            blaetter = max(zaehler[0], 1)
            dx = min(2.3, 7.4 / max(blaetter - 1, 1)) if blaetter > 1 else 0
            mitte = (blaetter - 1) / 2
            dy = min(1.25, 3.9 / max(tiefe, 1))
            pos = {i: np.array([-2.0 + (x[i] - mitte) * dx, 2.1 - kn[i]["tiefe"] * dy, 0.0]) for i in range(n)}
            gr = 30 if n <= 7 else 24 if n <= 15 else 19
            tempo = min(1.0, 9.0 / n) if n > 9 else 1.0

            self.kopf("Rekursionsbaum", d["kopf"])
            self.erklaere("Jeder Aufruf ist ein Knoten, die Kinder sind seine rekursiven Aufrufe.")
            pills = {i: self.pille(kn[i]["label"], gr, rand=th.text, innen=0.18).move_to(pos[i]) for i in range(n)}
            kanten = {i: Line(pos[kn[i]["eltern"]] + DOWN * 0.28, pos[i] + UP * 0.28, color=th.soft, stroke_width=3.5)
                      for i in range(1, n)}
            panel_x = 5.3
            titel = self.txt("Aufrufstapel", 24, th.muted).move_to([panel_x, 2.4, 0])
            stapel = []
            zeiger = Dot(radius=0.13, color=th.accent).move_to(pos[0] + UP * 0.6)

            def eintrag(i):
                t = self.pille(kn[i]["label"], 20, rand=th.soft, innen=0.12)
                if t.width > 3.6:
                    t.scale(3.6 / t.width)
                y = 1.8 - len(stapel) * 0.55
                return t.move_to([panel_x, y, 0])

            self.play(FadeIn(titel), FadeIn(zeiger), run_time=0.6)
            werte = {}

            def aufruf(i):
                anims = [FadeIn(pills[i], shift=DOWN * 0.15), zeiger.animate.move_to(pos[i] + UP * 0.6)]
                if i:
                    anims.insert(0, Create(kanten[i]))
                e = eintrag(i)
                stapel.append(e)
                anims.append(FadeIn(e, shift=LEFT * 0.2))
                self.play(*anims, run_time=0.7 * tempo)

            gesagt = set()

            def rueckkehr(i):
                art = "blatt" if not kinder[i] else "innen"
                if art not in gesagt:
                    gesagt.add(art)
                    self.erklaere("Basisfall: kein weiterer Aufruf, der Wert steht sofort fest." if art == "blatt"
                                  else "Rückkehr: der Aufruf setzt sein Ergebnis aus den Werten seiner Kinder zusammen.")
                w = self.txt(f"→ {kn[i]['wert']}", max(gr - 4, 16), th.accent)
                w.next_to(pills[i], RIGHT if blaetter == 1 else DOWN, buff=0.3 if blaetter == 1 else 0.06)
                e = stapel.pop()
                ziel = pos[kn[i]["eltern"]] + UP * 0.6 if kn[i]["eltern"] >= 0 else pos[i] + UP * 0.6
                self.play(pills[i][0].animate.set_stroke(th.accent, 4), FadeIn(w, shift=UP * 0.1),
                          FadeOut(e, shift=RIGHT * 0.2), run_time=0.5 * tempo)
                self.play(pills[i][0].animate.set_stroke(th.text, 2.5), zeiger.animate.move_to(ziel),
                          run_time=0.5 * tempo)
                werte[i] = w

            def lauf(i):
                aufruf(i)
                for c in kinder[i]:
                    lauf(c)
                rueckkehr(i)

            lauf(0)
            self.erklaere(f"{d['aufrufe']} Aufrufe. Die Wurzel liefert das Ergebnis {d['ergebnis']}.")
            self.play(FadeOut(zeiger), Indicate(werte[0], color=th.accent, scale_factor=1.3), run_time=0.9)
            self.ende()

    return {"aufrufbaum": AufrufbaumScene}
