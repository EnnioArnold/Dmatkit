#!/usr/bin/env python3
"""
Manim-Szenen zum Beweiskalkül (SW 4):

  resolution   Resolutionsbeweis als Baum: die Klauseln der Wissensbasis und
               der negierten Anfrage oben, jede Resolvente wächst aus ihren
               zwei Eltern, bis □ (die leere Klausel) dasteht.
               Auftrag: job_from_resolution.
  schlussregel Syntaktische Ableitung (`derive`): Zeile für Zeile, Pfeile
               zeigen, aus welchen früheren Zeilen die Regel (Modus ponens,
               Modus tollens, …) die neue gewinnt. Auftrag: job_from_schlussregel.
"""

from __future__ import annotations

import importlib

from ..rechnen import kalkuel as kk
from ..rechnen.core import fmt
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_KLAUSELN = 14
MAX_ZEILEN = 9


def _formeln(teile) -> str:
    return ",  ".join(fmt(f) for f in teile)


def job_from_resolution(wb, q, *, theme: Theme | None = None, quality: str = "low",
                        title: str = "") -> AnimationJob:
    """Auftrag 'resolution': Klauselgraph (id, Klausel, Eltern, Herkunft, Pivot) von `resolution(wb, q)`."""
    r = kk.resolution(wb, q)
    if len(r.graph) > MAX_KLAUSELN:
        raise ValueError(f"Der Beweis hat {len(r.graph)} Klauseln; die Animation zeigt höchstens {MAX_KLAUSELN}.")
    pivot = {l.id: l.pivot for l in r.lines}
    knoten = [{"id": g["id"], "klausel": g["clause"], "eltern": list(g["parents"]),
               "herkunft": g["origin"], "pivot": pivot.get(g["id"])} for g in r.graph]
    daten = {"knoten": knoten, "leer": bool(r.derived_empty), "folgt": r.entailed,
             "wb": _formeln(r.wb_parts), "anfrage": fmt(r.q)}
    return auftrag("resolution", daten, title or "Resolutionsbeweis", theme, quality)


def job_from_schlussregel(wb, q, *, theme: Theme | None = None, quality: str = "low",
                          title: str = "") -> AnimationJob:
    """Auftrag 'schlussregel': der nummerierte Beweis von `derive(wb, q)` (nur wenn Q ableitbar ist)."""
    r = kk.derive(wb, q)
    if not r.derived:
        raise ValueError("Q lässt sich mit den Schlussregeln nicht ableiten; es gibt keinen Beweis zu zeigen.")
    if len(r.proof) > MAX_ZEILEN:
        raise ValueError(f"Der Beweis hat {len(r.proof)} Zeilen; die Animation zeigt höchstens {MAX_ZEILEN}.")
    zeilen = [{"nr": z.nr, "formel": fmt(z.formula), "regel": z.rule, "refs": list(z.refs)} for z in r.proof]
    daten = {"zeilen": zeilen, "wb": _formeln(r.wb_parts), "ziel": fmt(r.q)}
    return auftrag("schlussregel", daten, title or "Ableitung mit Schlussregeln", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Line, TransformFromCopy, Transform, Indicate, LaggedStart,
     CurvedArrow, DOWN, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in ("VGroup FadeIn FadeOut Create Line TransformFromCopy Transform Indicate "
                                  "LaggedStart CurvedArrow DOWN UP LEFT RIGHT").split())
    import numpy as np

    from .anim_kern import bauen
    Basis = bauen()

    class ResolutionScene(Basis):
        """Der Beweisbaum wächst von den Blättern nach unten bis □."""

        def construct(self):
            th, d = self.th, self.d
            kn = {k["id"]: k for k in d["knoten"]}
            ebene = {}
            for k in d["knoten"]:                                     # Eltern haben kleinere ids
                ebene[k["id"]] = 1 + max((ebene[p] for p in k["eltern"]), default=-1)
            tiefe = max(ebene.values())
            self.kopf("Resolutionskalkül", f"Wissensbasis: {d['wb']}   Anfrage: {d['anfrage']}")
            self.erklaere("Beweis durch Widerspruch: WB ∧ ¬Q wird in Klauseln zerlegt.")

            blaetter = [k for k in d["knoten"] if not k["eltern"]]
            xb = np.linspace(-1, 1, len(blaetter)) * min(5.8, 2.0 * (len(blaetter) - 1)) \
                if len(blaetter) > 1 else [0.0]
            dy = min(1.5, 3.4 / max(tiefe, 1))
            y0 = 1.4
            pos = {}
            for k, x in zip(blaetter, xb):
                pos[k["id"]] = np.array([x, y0, 0.0])
            for lv in range(1, tiefe + 1):
                zeile = sorted([k for k in d["knoten"] if ebene[k["id"]] == lv],
                               key=lambda k: np.mean([pos[p][0] for p in k["eltern"]]))
                want = [float(np.mean([pos[p][0] for p in k["eltern"]])) for k in zeile]
                xs = list(want)
                for i in range(1, len(xs)):                           # Mindestabstand
                    xs[i] = max(xs[i], xs[i - 1] + 2.2)
                if xs:
                    xs = [x + (np.mean(want) - np.mean(xs)) for x in xs]
                for k, x in zip(zeile, xs):
                    pos[k["id"]] = np.array([x, y0 - lv * dy, 0.0])

            def pill(k):
                leer = k["klausel"] == "□"
                p = self.pille(k["klausel"], 34 if leer else 30, fuell=th.accent if leer else None,
                               rand=None if leer else th.text, innen=0.22)
                return p.move_to(pos[k["id"]])

            pills = {k["id"]: pill(k) for k in d["knoten"]}
            # Gruppen-Beschriftung der Blätter
            for herkunft, name in (("Wissensbasis", "Wissensbasis"), ("Negierte Anfrage", "negierte Anfrage ¬Q")):
                gr = [k for k in blaetter if k["herkunft"] == herkunft]
                if not gr:
                    continue
                xl = min(pos[k["id"]][0] for k in gr) - 0.9
                xr = max(pos[k["id"]][0] for k in gr) + 0.9
                lab = self.txt(name, 22, th.muted).move_to([(xl + xr) / 2, y0 + 0.85, 0])
                lin = Line([xl, y0 + 0.55, 0], [xr, y0 + 0.55, 0], color=th.soft, stroke_width=3)
                self.play(FadeIn(lab), Create(lin),
                          LaggedStart(*[FadeIn(pills[k["id"]], shift=DOWN * 0.2) for k in gr], lag_ratio=0.25),
                          run_time=1.0 + 0.25 * len(gr))
            self.warte(0.4)

            for k in d["knoten"]:
                if not k["eltern"]:
                    continue
                a, b = (kn[p] for p in k["eltern"])
                piv = k["pivot"]
                self.erklaere(f"Resolution über {piv}: {a['klausel']} und {b['klausel']} ergeben {k['klausel']}.")
                eltern = [pills[p] for p in k["eltern"]]
                kanten = [Line(pills[p].get_bottom(), pills[k["id"]].get_top(), color=th.accent, stroke_width=3.5)
                          for p in k["eltern"]]
                self.play(*[e[0].animate.set_stroke(th.accent, 4) for e in eltern], run_time=0.5)
                self.play(*[Create(l) for l in kanten],
                          TransformFromCopy(VGroup(*eltern), pills[k["id"]]), run_time=1.3)
                self.play(*[e[0].animate.set_stroke(th.text, 2.5) for e in eltern],
                          *[l.animate.set_color(th.muted) for l in kanten], run_time=0.4)
                if k["klausel"] == "□":
                    self.play(Indicate(pills[k["id"]][0], color=th.accent, scale_factor=1.3), run_time=0.9)
            if d["leer"]:
                self.erklaere("□ abgeleitet: WB ∧ ¬Q ist widersprüchlich, also gilt WB ⊨ Q.")
            else:
                self.erklaere("Keine leere Klausel ableitbar: WB ⊨ Q gilt nicht.")
            self.ende()

    class SchlussregelScene(Basis):
        """Zeile für Zeile; Pfeile von den zitierten Zeilen zur neuen."""

        def construct(self):
            th, d = self.th, self.d
            zl = d["zeilen"]
            self.kopf("Ableitung mit Schlussregeln", f"Gegeben: {d['wb']}   Ziel: {d['ziel']}")
            dy = min(0.8, 4.0 / len(zl))
            x_nr, x_f = -5.4, -4.7
            gezeigt = {}
            self.erklaere("Die Prämissen stehen fest; jede weitere Zeile folgt aus früheren.")
            for i, z in enumerate(zl):
                y = 1.9 - i * dy
                nr = self.txt(f"{z['nr']}.", 28, th.muted).move_to([x_nr, y, 0])
                f = self.txt(z["formel"], 32, th.accent if i == len(zl) - 1 else th.text)
                f.move_to([x_f, y, 0]).align_to([x_f, 0, 0], LEFT)
                regel = self.pille(z["regel"] + (f"  ({', '.join(str(r) for r in z['refs'])})" if z["refs"] else ""),
                                   22, rand=th.soft, innen=0.18)
                regel.move_to([4.8, y, 0]).align_to([6.8, 0, 0], RIGHT)
                if z["refs"]:
                    self.erklaere(f"{z['regel']}: Zeile {' und '.join(str(r) for r in z['refs'])} ergeben {z['formel']}.")
                    quellen = [gezeigt[r][1] for r in z["refs"] if r in gezeigt]
                    self.play(*[q.animate.set_color(th.accent) for q in quellen], run_time=0.5)
                    pfeile = [CurvedArrow([x_nr - 0.55, q.get_center()[1], 0], [x_nr - 0.55, f.get_center()[1], 0],
                                          angle=1.5, color=th.accent, stroke_width=3.5, tip_length=0.18).set_fill(opacity=0) for q in quellen]
                    self.play(*[Create(p) for p in pfeile], FadeIn(nr), FadeIn(f, shift=RIGHT * 0.3),
                              FadeIn(regel, shift=LEFT * 0.2), run_time=1.3)
                    self.play(*[q.animate.set_color(th.text) for q in quellen],
                              *[FadeOut(p) for p in pfeile], run_time=0.5)
                else:
                    self.play(FadeIn(nr), FadeIn(f, shift=RIGHT * 0.3), FadeIn(regel, shift=LEFT * 0.2), run_time=0.8)
                gezeigt[z["nr"]] = (nr, f)
            self.play(Indicate(f, color=th.accent, scale_factor=1.1), run_time=0.9)
            self.erklaere(f"Ziel erreicht: WB ⊢ {d['ziel']}.")
            self.ende()

    return {"resolution": ResolutionScene, "schlussregel": SchlussregelScene}
