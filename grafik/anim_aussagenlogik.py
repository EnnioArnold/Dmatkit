#!/usr/bin/env python3
"""
Manim-Szenen zur Aussagenlogik (SW 2):

  wahrheitstabelle  Eine Formel wird Spalte für Spalte ausgewertet: erst die
                    Belegungen, dann jede Teilformel von innen nach aussen, am
                    Ende läuft ein Zeiger über die Ergebnisspalte und zählt die
                    Modelle. Auftrag: job_from_wahrheitstabelle.
  aequivalenz       Äquivalenzumformung: die Formel verwandelt sich Gesetz für
                    Gesetz (simplify), am Ende stimmen die Wahrheitsvektoren
                    von Anfang und Ende überein. Auftrag: job_from_aequivalenz.
"""

from __future__ import annotations

import importlib

from ..rechnen import aussagenlogik as al
from ..rechnen.core import Const, Var, assignments, bit, parse
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_VARS = 4

#: Kurze Lesart je Verknüpfung für die Erklärzeile.
_REGEL = {"Not": "¬ (nicht) kehrt jeden Wert um.",
          "And": "∧ (und) ist nur 1, wenn beide Seiten 1 sind.",
          "Or": "∨ (oder) ist nur 0, wenn beide Seiten 0 sind.",
          "Implies": "→ (wenn, dann) ist nur 0, wenn links 1 und rechts 0 steht.",
          "Iff": "↔ (genau dann, wenn) ist 1, wenn beide Seiten gleich sind.",
          "Xor": "⊕ (entweder, oder) ist 1, wenn genau eine Seite 1 ist."}


def job_from_wahrheitstabelle(formel, *, theme: Theme | None = None, quality: str = "low",
                              title: str = "") -> AnimationJob:
    """Auftrag 'wahrheitstabelle': Spalten (Variablen, dann Teilformeln), Zeilen, Operanden je Spalte."""
    f = parse(formel)
    names = f.variables()
    if not names or len(names) > MAX_VARS:
        raise ValueError(f"Die Animation zeigt Formeln mit 1 bis {MAX_VARS} Variablen.")
    teile = [s for s in f.subformulas() if not isinstance(s, (Var, Const))]
    if not teile:
        raise ValueError("Die Formel hat keine Verknüpfung, die sich auswerten liesse.")
    spalten = [Var(n) for n in names] + teile
    index = {s: i for i, s in enumerate(spalten)}
    belegungen = assignments(names)
    zeilen = [[bit(s.eval(env)) for s in spalten] for env in belegungen]
    operanden = [[index[c] for c in s.children if c in index] for s in teile]
    daten = {"formel": al._fs(f), "n_vars": len(names),
             "kopf": [al._col(s) for s in spalten], "zeilen": zeilen,
             "ops": [type(s).__name__ for s in teile], "operanden": operanden}
    return auftrag("wahrheitstabelle", daten, title or "Wahrheitstabelle", theme, quality)


def job_from_aequivalenz(formel, *, theme: Theme | None = None, quality: str = "low",
                         title: str = "") -> AnimationJob:
    """Auftrag 'aequivalenz': die Umformungskette von simplify (Gesetz, Formel nach dem Schritt)."""
    r = al.simplify(formel)
    if not r.trace:
        raise ValueError("Für diese Formel gibt es keine Umformung zu zeigen.")
    f = r.original
    names = f.variables()
    if len(names) > MAX_VARS:
        raise ValueError(f"Die Animation zeigt Formeln mit höchstens {MAX_VARS} Variablen.")
    daten = {"start": al._fs(f), "schritte": [[law, al._fs(g)] for law, _detail, g in r.trace],
             "vektor_start": [bit(f.eval(e)) for e in assignments(names)],
             "vektor_ende": [bit(r.result.eval(e)) for e in assignments(names)],
             "namen": names,
             "einstufung": "Tautologie" if r.is_tautology else
                           "Kontradiktion" if r.is_contradiction else ""}
    return auftrag("aequivalenz", daten, title or "Äquivalenzumformung", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Line, Rectangle, Indicate, LaggedStart, TransformFromCopy,
     Transform, DOWN, UP, LEFT, RIGHT, ORIGIN) = (
        getattr(mod, n) for n in ("VGroup FadeIn FadeOut Create Line Rectangle Indicate LaggedStart "
                                  "TransformFromCopy Transform DOWN UP LEFT RIGHT ORIGIN").split())
    from .anim_kern import bauen
    Basis = bauen()

    class WahrheitstabelleScene(Basis):
        """Tabelle baut sich auf; ein Zeiger zählt am Ende die Modelle."""

        def construct(self):
            th, d = self.th, self.d
            kopf, zeilen, ops, operanden = d["kopf"], d["zeilen"], d["ops"], d["operanden"]
            nv, nc, nr = d["n_vars"], len(kopf), len(zeilen)
            self.kopf("Wahrheitstabelle", d["formel"])

            # Geometrie: Zeilenhöhe und Schrift nach Zeilenzahl, Spaltenbreite nach Kopf
            zh = min(0.62, 4.4 / (nr + 1))
            gr = max(20, int(zh * 78))
            breiten = []
            for i, k in enumerate(kopf):
                t = self.txt(k, gr)
                breiten.append(max(0.95 if i < nv else 1.1, t.width + 0.45))
            sx = [sum(breiten[:i]) + breiten[i] / 2 for i in range(nc)]      # Spaltenmitten
            gesamt = sum(breiten)
            x0 = -gesamt / 2
            ytop = 1.15 if nr > 8 else 1.35

            def mitte(i, r):                                                # r = 0 ist die Kopfzeile
                return [x0 + sx[i], ytop - r * zh - zh / 2, 0]

            kopfzellen = [self.txt(k, gr, th.text if i >= nv else th.muted).move_to(mitte(i, 0))
                          for i, k in enumerate(kopf)]
            zellen = [[self.txt(w, gr + 2, th.text if w == "1" else th.muted).move_to(mitte(i, r + 1))
                       for i, w in enumerate(z)] for r, z in enumerate(zeilen)]
            unter = Line([x0 - 0.1, ytop - zh, 0], [x0 + gesamt + 0.1, ytop - zh, 0],
                         color=th.text, stroke_width=3)
            trenner = Line([x0 + sum(breiten[:nv]), ytop + 0.05, 0],
                           [x0 + sum(breiten[:nv]), ytop - (nr + 1) * zh, 0], color=th.soft, stroke_width=3)

            def spalte_band(i, farbe, deck=0.14):
                return Rectangle(width=breiten[i], height=(nr + 1) * zh, stroke_width=0, fill_color=farbe,
                                 fill_opacity=deck).move_to([x0 + sx[i], ytop - (nr + 1) * zh / 2, 0])

            # 1) Köpfe der Variablen, Belegungen als Zählen im Binärsystem
            self.erklaere(f"{nv} Variablen: 2{'⁰¹²³⁴⁵'[nv]} = {nr} mögliche Belegungen.")
            self.play(FadeIn(VGroup(*kopfzellen[:nv])), Create(unter), Create(trenner), run_time=1.0)
            self.play(LaggedStart(*[FadeIn(VGroup(*z[:nv]), shift=DOWN * 0.1) for z in zellen],
                                  lag_ratio=0.12), run_time=1.0 + 0.1 * nr)
            self.warte(0.5)

            # 2) Teilformeln von innen nach aussen
            for k, (op, opd) in enumerate(zip(ops, operanden)):
                i = nv + k
                letzte = k == len(ops) - 1
                self.erklaere(_REGEL[op] + ("  Das ist die ganze Formel." if letzte else ""))
                band = spalte_band(i, th.accent, 0.12)
                quellen = [spalte_band(j, th.muted, 0.14) for j in opd]
                self.play(FadeIn(kopfzellen[i], shift=DOWN * 0.15), *[FadeIn(q) for q in quellen],
                          FadeIn(band), run_time=0.8)
                self.play(LaggedStart(*[TransformFromCopy(VGroup(*[zellen[r][j] for j in opd]), zellen[r][i])
                                        for r in range(nr)], lag_ratio=0.1),
                          run_time=0.8 + 0.1 * nr)
                self.play(*[FadeOut(q) for q in quellen], run_time=0.4)
                if not letzte:
                    self.play(FadeOut(band), run_time=0.3)
            ende = nc - 1
            self.play(Indicate(kopfzellen[ende], color=th.accent), run_time=0.8)

            # 3) Zeiger über die Ergebnisspalte, Modelle zählen
            self.erklaere("Jede Zeile mit 1 in der letzten Spalte ist ein Modell der Formel.")
            zeiger = Rectangle(width=gesamt + 0.2, height=zh, stroke_color=th.accent, stroke_width=3,
                               fill_color=th.accent, fill_opacity=0.08).move_to(
                [x0 + gesamt / 2, mitte(0, 1)[1], 0])
            zahl = self.txt("Modelle: 0", 30, th.accent).to_corner(UP + RIGHT, buff=0.7)
            self.play(FadeIn(zeiger), FadeIn(zahl), run_time=0.5)
            modelle = 0
            for r in range(nr):
                if r:
                    self.play(zeiger.animate.move_to([x0 + gesamt / 2, mitte(0, r + 1)[1], 0]), run_time=0.3)
                if zeilen[r][ende] == "1":
                    modelle += 1
                    neu = self.txt(f"Modelle: {modelle}", 30, th.accent).move_to(zahl).align_to(zahl, RIGHT)
                    self.play(Transform(zahl, neu), zellen[r][ende].animate.set_color(th.accent).scale(1.25),
                              run_time=0.35)
            self.play(FadeOut(zeiger), run_time=0.3)
            urteil = ("Tautologie: in jeder Zeile wahr." if modelle == nr else
                      "Kontradiktion: in keiner Zeile wahr." if modelle == 0 else
                      f"Erfüllbar, aber keine Tautologie: {modelle} von {nr} Zeilen sind wahr.")
            pill = self.pille(urteil.split(":")[0], 28, fuell=th.accent).next_to(zahl, DOWN, buff=0.35, aligned_edge=RIGHT)
            self.erklaere(urteil)
            self.play(FadeIn(pill, shift=LEFT * 0.2), run_time=0.7)
            self.ende()

    class AequivalenzScene(Basis):
        """Eine Formel, Gesetz für Gesetz umgeformt; am Ende stimmen die Wahrheitsvektoren überein."""

        def construct(self):
            th, d = self.th, self.d
            schritte = d["schritte"]
            self.kopf("Äquivalenzumformung", "jeder Schritt ändert die Form, nie den Wahrheitswert")
            n = len(schritte) + 1
            dy = min(0.7, 3.5 / n)
            y = 2.0

            def zeile(s, farbe, size=32):
                t = self.txt(s, size, farbe)
                if t.width > 9.0:
                    t.scale(9.0 / t.width)
                return t.move_to([-2.0, y, 0]).align_to([-6.3, 0, 0], LEFT)

            aktuell = zeile(d["start"], th.text)
            self.erklaere("Start: die gegebene Formel.")
            self.play(FadeIn(aktuell, shift=RIGHT * 0.3), run_time=0.9)
            self.warte(0.5)
            for k, (gesetz, formel) in enumerate(schritte):
                y -= dy
                letzte = k == len(schritte) - 1
                neu = zeile(formel, th.accent if letzte else th.text)
                gleich = self.txt("≡", 30, th.muted).move_to([-6.7, y, 0])
                name = self.pille(gesetz, 20, rand=th.soft, innen=0.18).move_to([6.0, y, 0]).align_to([6.8, 0, 0], RIGHT)
                self.erklaere(f"Gesetz: {gesetz}.")
                self.play(TransformFromCopy(aktuell, neu), FadeIn(gleich), FadeIn(name, shift=LEFT * 0.2),
                          aktuell.animate.set_color(th.muted), run_time=1.3)
                aktuell = neu
                self.warte(0.4)
            if d["einstufung"]:
                self.play(FadeIn(self.pille(d["einstufung"], 20, fuell=th.accent, innen=0.15)
                                 .next_to(aktuell, RIGHT, buff=0.4)), run_time=0.7)

            # Wahrheitsvektoren Anfang und Ende
            self.erklaere("Probe: Anfang und Ende haben denselben Wahrheitsvektor.")
            a, b = d["vektor_start"], d["vektor_ende"]
            w = min(0.5, 7.0 / len(a))

            def streifen(vek, yy, nm):
                zs = VGroup(*[self.zelle(v, w, 0.5, 22, th.text if v == "1" else th.muted) for v in vek])
                zs.arrange(RIGHT, buff=0)
                lab = self.txt(nm, 22, th.muted)
                return VGroup(lab, zs).arrange(RIGHT, buff=0.3).move_to([2.6, yy, 0]), zs

            gs, zs1 = streifen(a, y - dy - 0.4, "Anfang")
            ge, zs2 = streifen(b, y - dy - 1.05, "Ende")
            ge.shift(RIGHT * (zs1.get_left()[0] - zs2.get_left()[0]))        # Streifen bündig
            rand = max(gs.get_right()[0], ge.get_right()[0])
            if rand > 6.9:
                gs.shift(LEFT * (rand - 6.9))
                ge.shift(LEFT * (rand - 6.9))
            self.play(FadeIn(gs), FadeIn(ge), run_time=0.9)
            gleich = a == b
            klammer = VGroup(*[Rectangle(width=w, height=1.4, stroke_width=0, fill_color=th.accent,
                                         fill_opacity=0.13).move_to([(p.get_center()[0]), (gs.get_center()[1] + ge.get_center()[1]) / 2, 0])
                               for p in zs1])
            if gleich:
                self.play(LaggedStart(*[FadeIn(k) for k in klammer], lag_ratio=0.08), run_time=1.0)
            self.ende()

    return {"wahrheitstabelle": WahrheitstabelleScene, "aequivalenz": AequivalenzScene}
