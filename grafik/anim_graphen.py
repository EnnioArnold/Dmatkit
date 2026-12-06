#!/usr/bin/env python3
"""
Manim-Szenen zu den Graphen (SW 11):

  handshake       Jede Kante erhöht genau zwei Grade um 1: die Gradzähler laufen mit,
                  am Ende steht Σ g(X) = 2·|E|. Auftrag: job_from_handshake.
  isomorphie      Die Abbildung f wandert Knoten für Knoten von G nach G′; danach
                  leuchten zusammengehörige Kanten auf. Auftrag: job_from_isomorphie.
  adjazenzmatrix  Der Graph wird Zeile für Zeile zur Adjazenzmatrix: die Nachbarn
                  des Knotens sind die Einsen der Zeile. Auftrag: job_from_adjazenzmatrix.

Die Hilfen `graph_daten`, `graph_objekte` und `szenenpos` gelten auch für anim_spezialgraphen.
"""

from __future__ import annotations

import importlib

from ..rechnen import graphen as gr
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_KNOTEN = 8
MAX_KANTEN = 14


def graph_daten(G, layout: str = "circle", *, max_knoten: int = MAX_KNOTEN, max_kanten: int = MAX_KANTEN,
                parts=None, root=None) -> tuple[gr.Graph, dict]:
    """(Graph, Daten): ungerichteter einfacher Graph; Knoten als Text, Lage 0..1 aus plots_graph."""
    from .plots_graph import _layout
    G = gr._g(G)
    if G.directed or not G.is_simple:
        raise ValueError("Die Animation zeigt nur einfache ungerichtete Graphen (ohne Schleifen und parallele Kanten).")
    if not G.nodes or len(G.nodes) > max_knoten or len(G.edges) > max_kanten:
        raise ValueError(f"Die Animation zeigt höchstens {max_knoten} Knoten und {max_kanten} Kanten.")
    pos = _layout(G, layout, parts, root)
    return G, {"knoten": [str(v) for v in G.nodes], "kanten": [[str(a), str(b)] for a, b in G.edges],
               "pos": {str(v): [round(x, 4), round(y, 4)] for v, (x, y) in pos.items()}}


def szenenpos(pos: dict, mitte, breite: float, hoehe: float) -> dict:
    """Lage 0..1 → Szenenkoordinaten um `mitte` (x, y) im Rechteck breite × hoehe."""
    import numpy as np
    return {v: np.array([mitte[0] + (x - 0.5) * breite, mitte[1] + (y - 0.5) * hoehe, 0.0]) for v, (x, y) in pos.items()}


def graph_objekte(s, knoten, kanten, sp, r: float = 0.27, size: int = 24, namen: dict | None = None):
    """(punkte, linien): Knoten (Kreis + Beschriftung, nach vorn) und Kanten (Liste, gleiche Reihenfolge wie `kanten`);
    `namen` bildet Schlüssel auf eine andere Beschriftung ab."""
    mod, th = s.mod, s.th
    linien = [mod.Line(sp[a], sp[b], color=th.text, stroke_width=3.5).set_z_index(0) for a, b in kanten]
    punkte = {}
    for v in knoten:
        kreis = mod.Circle(radius=r, stroke_color=th.text, stroke_width=3, fill_color=th.background, fill_opacity=1)
        t = s.txt((namen or {}).get(v, v), size)
        if t.width > 1.5 * r:
            t.scale(1.5 * r / t.width)
        punkte[v] = mod.VGroup(kreis, t.move_to(kreis)).move_to(sp[v]).set_z_index(1)
    return punkte, linien


def an(s, punkt, farbe=None):
    """Animation: Knoten gefüllt in Orange (Text in Creme)."""
    f = farbe or s.th.accent
    return [punkt[0].animate.set_fill(f, 1).set_stroke(f), punkt[1].animate.set_color(s.th.background)]


def aus(s, punkt):
    """Animation: Knoten zurück in Tinte auf Creme."""
    return [punkt[0].animate.set_fill(s.th.background, 1).set_stroke(s.th.text), punkt[1].animate.set_color(s.th.text)]


def tausche(s, alt, neu, links: bool = False):
    """Animation: `alt` geht in die neue Beschriftung `neu` über, an derselben Stelle (mittig oder linksbündig)."""
    neu.move_to(alt, aligned_edge=s.mod.LEFT) if links else neu.move_to(alt)
    return s.mod.Transform(alt, neu)


def job_from_handshake(G, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'handshake': Kante für Kante zählen alle Grade mit; `handshake(G)` prüft Σ g(X) = 2·|E|."""
    G, d = graph_daten(G)
    h = gr.handshake(G).value
    d["grade"] = {str(x): G.degree(x) for x in G.nodes}
    d["summe"], d["ungerade"] = h["Summe"], [str(x) for x in h["ungerade"]]
    return auftrag("handshake", d, title or "Handshaking Lemma", theme, quality)


def job_from_isomorphie(G1, G2, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'isomorphie': die von `is_isomorphic` gefundene Abbildung f: V → V′ (G im Kreis, G′ frei gezeichnet)."""
    iso = gr.is_isomorphic(G1, G2)
    if not iso.isomorphic:
        raise ValueError("Die Graphen sind nicht isomorph: " + iso.reason + ".")
    _, a = graph_daten(G1, "circle")
    G2 = gr._g(G2)
    _, b = graph_daten(G2, "spring")
    d = {"a": a, "b": b, "f": {str(x): str(y) for x, y in iso.mapping.items()}}
    return auftrag("isomorphie", d, title or "Isomorphe Graphen", theme, quality)


def job_from_adjazenzmatrix(G, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'adjazenzmatrix': Zeile i der Matrix = Nachbarn von Knoten i (`adjacency_matrix(G).value`)."""
    G, d = graph_daten(G)
    d["matrix"] = gr.adjacency_matrix(G).value
    return auftrag("adjazenzmatrix", d, title or "Adjazenzmatrix", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Transform, Indicate, LaggedStart, DashedLine, Line, Text_, DOWN, UP, LEFT,
     RIGHT) = (getattr(mod, n) for n in "VGroup FadeIn FadeOut Create Transform Indicate LaggedStart DashedLine "
                                        "Line Text DOWN UP LEFT RIGHT".split())
    import numpy as np

    from .anim_kern import bauen
    Basis = bauen()

    class HandshakeScene(Basis):
        """Jede Kante hat zwei Enden: beide Gradzähler steigen um 1, die Summe wächst um 2."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka, grade = d["knoten"], d["kanten"], d["grade"]
            sp = szenenpos(d["pos"], (-3.4, 0.0), 4.6 if len(kn) > 2 else 2.0, 3.9)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            mitte = np.mean([sp[v] for v in kn], axis=0)
            zaehler = {}
            for v in kn:
                aus_ = sp[v] - mitte
                n = np.linalg.norm(aus_)
                richtung = aus_ / n if n > 1e-6 else UP
                zaehler[v] = self.txt("0", 24, th.muted).move_to(sp[v] + richtung * 0.62)
            self.kopf("Handshaking Lemma", "Σ g(X) = 2·|E|")
            self.erklaere("Der Grad g(X) zählt, wie viele Kantenenden an X sitzen.")
            self.play(LaggedStart(*[Create(l) for l in linien], lag_ratio=0.1), run_time=1.2)
            self.play(LaggedStart(*[FadeIn(p) for p in punkte.values()], lag_ratio=0.1),
                      *[FadeIn(z) for z in zaehler.values()], run_time=0.9)
            e_txt = self.txt("Kanten |E| = 0", 28).move_to([0.9, 1.3, 0], aligned_edge=LEFT)
            s_txt = self.txt("Σ g(X) = 0", 28, th.accent).move_to([0.9, 0.5, 0], aligned_edge=LEFT)
            self.play(FadeIn(e_txt), FadeIn(s_txt), run_time=0.6)
            werte = {v: 0 for v in kn}
            tempo = min(1.0, 8.0 / len(ka))
            for j, (a, b) in enumerate(ka, 1):
                if j == 1:
                    self.erklaere("Jede Kante hat zwei Enden: sie erhöht genau zwei Grade um 1.")
                werte[a] += 1
                werte[b] += 1
                self.play(linien[j - 1].animate.set_stroke(th.accent, 7),
                          tausche(self, zaehler[a], self.txt(str(werte[a]), 26, th.accent)),
                          tausche(self, zaehler[b], self.txt(str(werte[b]), 26, th.accent)),
                          tausche(self, e_txt, self.txt(f"Kanten |E| = {j}", 28), True),
                          tausche(self, s_txt, self.txt(f"Σ g(X) = {2 * j}", 28, th.accent), True),
                          run_time=0.8 * tempo)
                self.play(linien[j - 1].animate.set_stroke(th.text, 3.5),
                          zaehler[a].animate.set_color(th.text), zaehler[b].animate.set_color(th.text),
                          run_time=0.3 * tempo)
            summe = " + ".join(str(grade[v]) for v in kn)
            self.erklaere("Alle Kanten gezählt: die Summe der Grade ist das Doppelte der Kantenzahl.")
            formel = self.txt(f"{summe} = {d['summe']} = 2·{len(ka)}", 26 if len(kn) <= 6 else 21, th.accent)
            if formel.width > 6.0:
                formel.scale(6.0 / formel.width)
            formel.move_to([0.9, -0.5, 0], aligned_edge=LEFT)
            self.play(FadeIn(formel, shift=UP * 0.1), run_time=0.8)
            if d["ungerade"]:
                self.erklaere(f"{len(d['ungerade'])} Knoten haben ungeraden Grad: " +
                              "die Summe ist gerade, also gibt es davon eine gerade Anzahl.")
            else:
                self.erklaere("Kein Knoten hat ungeraden Grad: eine gerade Anzahl, nämlich 0.")
            self.play(*[a_ for v in d["ungerade"] for a_ in an(self, punkte[v])] or [Indicate(formel)], run_time=0.8)
            self.ende()

    class IsomorphieScene(Basis):
        """f schickt X nach f(X); die Kante {X, Y} geht dabei in die Kante {f(X), f(Y)} über."""

        def construct(self):
            th, d = self.th, self.d
            a, b, f = d["a"], d["b"], d["f"]
            spa = szenenpos(a["pos"], (-3.7, -0.5), 4.0, 3.2)
            spb = szenenpos(b["pos"], (3.7, -0.5), 4.0, 3.2)
            pa, la = graph_objekte(self, a["knoten"], a["kanten"], spa, 0.25, 22)
            pb, lb = graph_objekte(self, b["knoten"], b["kanten"], spb, 0.25, 22)
            ta = self.txt("G", 30, th.muted).move_to([-3.7, 1.55, 0])
            tb = self.txt("G′", 30, th.muted).move_to([3.7, 1.55, 0])
            self.kopf("Isomorphe Graphen", "f: V → V′ erhält die Nachbarschaft")
            self.erklaere("Zwei Graphen mit verschiedener Zeichnung können dieselbe Struktur haben.")
            self.play(*[Create(l) for l in la + lb], run_time=1.1)
            self.play(*[FadeIn(p) for p in list(pa.values()) + list(pb.values())], FadeIn(ta), FadeIn(tb), run_time=0.9)
            self.erklaere("Wir ordnen jedem Knoten X von G einen Knoten f(X) von G′ zu.")
            tempo = min(1.0, 7.0 / len(a["knoten"]))
            pillen = VGroup()
            for x in a["knoten"]:
                y = f[x]
                lin = DashedLine(spa[x], spb[y], color=th.accent, stroke_width=3)
                p = self.pille(f"{x} ↦ {y}", 22, innen=0.14)
                pillen.add(p)
                pillen.arrange(RIGHT, buff=0.2).move_to([0, -2.8, 0])
                self.play(*an(self, pa[x]), *an(self, pb[y]), Create(lin), FadeIn(p, shift=UP * 0.1),
                          run_time=0.8 * tempo)
                self.play(FadeOut(lin), *aus(self, pa[x]), *aus(self, pb[y]), run_time=0.3 * tempo)
            self.erklaere("Jede Kante {X, Y} von G geht in die Kante {f(X), f(Y)} von G′ über, und umgekehrt.")
            ind = {x: i for i, x in enumerate(a["knoten"])}
            for j, (x, y) in enumerate(a["kanten"]):
                u, v = sorted((f[x], f[y]), key=lambda t: b["knoten"].index(t))
                k = next(i for i, (p, q) in enumerate(b["kanten"]) if {p, q} == {u, v})
                self.play(la[j].animate.set_stroke(th.accent, 7), lb[k].animate.set_stroke(th.accent, 7),
                          run_time=0.5 * tempo)
            self.erklaere(f"Alle {len(a['kanten'])} Kanten passen: G und G′ sind isomorph.")
            self.play(*[Indicate(p, color=th.accent, scale_factor=1.06) for p in pillen], run_time=0.9)
            self.ende()

    class AdjazenzmatrixScene(Basis):
        """Zeile i der Matrix: eine 1 bei jedem Nachbarn von Knoten i, sonst 0."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka, m = d["knoten"], d["kanten"], d["matrix"]
            n = len(kn)
            sp = szenenpos(d["pos"], (-3.9, -0.3), 4.4, 4.0)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            kante = {frozenset(e): l for e, l in zip(map(tuple, ka), linien)}
            c = 0.56
            x0, y0 = 3.5 - n * c / 2, -0.15 + n * c / 2
            zellen = [[self.zelle("", c, c).move_to([x0 + (j + .5) * c, y0 - (i + .5) * c, 0]) for j in range(n)]
                      for i in range(n)]
            kopfz = [self.txt(v, 22, th.muted).move_to([x0 + (j + .5) * c, y0 + 0.4, 0]) for j, v in enumerate(kn)]
            kopfs = [self.txt(v, 22, th.muted).move_to([x0 - 0.4, y0 - (i + .5) * c, 0]) for i, v in enumerate(kn)]
            self.kopf("Adjazenzmatrix", "a_ij = 1, wenn j ein Nachbar von i ist")
            self.erklaere("Wir übertragen den Graphen in eine Tabelle: eine Zeile und eine Spalte je Knoten.")
            self.play(*[Create(l) for l in linien], run_time=1.0)
            self.play(*[FadeIn(p) for p in punkte.values()],
                      *[FadeIn(g) for z in zellen for g in z], *[FadeIn(t) for t in kopfz + kopfs], run_time=1.0)
            tempo = min(1.0, 7.0 / n)
            for i, v in enumerate(kn):
                if i == 0:
                    self.erklaere(f"Zeile {v}: eine 1 bei jedem Nachbarn von {v}, sonst eine 0.")
                nb = [kn[j] for j in range(n) if m[i][j]]
                an_ = [a_ for a_ in an(self, punkte[v])]
                an_ += [kante[frozenset((v, w))].animate.set_stroke(th.accent, 7) for w in nb]
                an_ += [punkte[w][0].animate.set_stroke(th.accent, 7) for w in nb]
                self.play(*an_, run_time=0.6 * tempo)
                werte = [self.txt(str(m[i][j]), 24, th.accent if m[i][j] else th.muted)
                         .move_to(zellen[i][j]) for j in range(n)]
                self.play(*[FadeIn(w) for w in werte], run_time=0.5 * tempo)
                zellen[i] = [VGroup(z, w) for z, w in zip(zellen[i], werte)]
                self.play(*aus(self, punkte[v]), *[kante[frozenset((v, w))].animate.set_stroke(th.text, 3.5) for w in nb],
                          *[punkte[w][0].animate.set_stroke(th.text, 3) for w in nb], run_time=0.3 * tempo)
            diag = DashedLine([x0 - 0.1, y0 + 0.1, 0], [x0 + n * c + 0.1, y0 - n * c - 0.1, 0], color=th.muted,
                              stroke_width=3)
            self.erklaere("Die Matrix ist symmetrisch (a_ij = a_ji), denn die Kanten haben keine Richtung.")
            self.play(Create(diag), run_time=1.0)
            gr_ = [self.txt(str(sum(m[i])), 24, th.accent).move_to([x0 + n * c + 0.45, y0 - (i + .5) * c, 0])
                   for i in range(n)]
            kopfg = self.txt("g", 22, th.muted).move_to([x0 + n * c + 0.45, y0 + 0.4, 0])
            self.erklaere("Die Zeilensumme ist der Grad des Knotens.")
            self.play(FadeOut(diag), *[FadeIn(g) for g in gr_], FadeIn(kopfg), run_time=0.9)
            self.ende()

    return {"handshake": HandshakeScene, "isomorphie": IsomorphieScene, "adjazenzmatrix": AdjazenzmatrixScene}
