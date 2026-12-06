#!/usr/bin/env python3
"""
Manim-Szenen zu den Spezialgraphen (SW 12):

  matching   Ein bipartiter Graph: die Kanten des perfekten Matchings leuchten Paar für Paar
             auf; gibt es keines, zeigt die Hall-Menge S ⊂ L mit |N(S)| < |S| warum.
             Auftrag: job_from_matching (perfect_matching).
  bipartit   Knoten werden abwechselnd auf L und R gefärbt; gelingt es, ordnen sie sich in
             zwei Spalten, sonst leuchtet ein Kreis ungerader Länge auf.
             Auftrag: job_from_bipartit (bipartite_check).
  euler      |V| − |E| + |F| = 2: ein Baum startet mit 2, jede weitere Kante schliesst einen
             Kreis und schafft eine Fläche. Auftrag: job_from_euler (planar_check).
  baum       Wurzel wählen, nach Tiefe ordnen, Blätter finden, Kanten zählen (n − 1).
             Auftrag: job_from_baum (tree_structure).
"""

from __future__ import annotations

import importlib

from ..rechnen import graphen as gr
from ..rechnen import spezialgraphen as sg
from .anim import AnimationJob, Theme, engine
from .anim_graphen import graph_daten
from .anim_kern import auftrag


def _kante(G, a, b) -> list:
    return [str(a), str(b)]


def job_from_matching(G, parts=None, *, theme: Theme | None = None, quality: str = "low",
                      title: str = "") -> AnimationJob:
    """Auftrag 'matching': bipartiter Graph in zwei Spalten; Matching aus `perfect_matching`, sonst Hall-Menge oder Grund."""
    G = gr._g(G)
    bp = sg.bipartite_check(G)
    if not bp.bipartite:
        raise ValueError("Matching nach Hall braucht einen bipartiten Graphen (L, R); dieser hat einen Kreis ungerader Länge.")
    L, R = (list(parts[0]), list(parts[1])) if parts else (bp.L, bp.R)
    if max(len(L), len(R)) > 6:
        raise ValueError("Höchstens 6 Knoten je Seite.")
    G, d = graph_daten(G, "bipartite", max_knoten=12, max_kanten=20, parts=(L, R))
    m = sg.perfect_matching(G, (L, R))
    d.update({"L": [str(v) for v in L], "R": [str(v) for v in R],
              "matching": [_kante(G, a, b) for a, b in m.matching] if m.exists else None,
              "hall": [str(v) for v in m.hall] if m.hall else None,
              "nachbarn": [str(y) for y in sorted({y for x in m.hall for y in G.n_out(x)}, key=gr._key)] if m.hall else None,
              "grund": m.reason})
    return auftrag("matching", d, title or ("Perfektes Matching" if m.exists else "Kein perfektes Matching"), theme, quality)


def job_from_bipartit(G, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'bipartit': das abwechselnde Färben Knoten für Knoten und sein Ausgang (`bipartite_check`)."""
    G, d = graph_daten(G, "circle")
    bp = sg.bipartite_check(G)
    farbe, schritte, konflikt = {}, [], None
    for s0 in G.nodes:                      # wie sg._bipartition: Breitensuche, Nachbarn zuerst gefärbt
        if s0 in farbe or konflikt:
            continue
        farbe[s0] = 0
        schritte.append([str(s0), 0, None])
        queue = [s0]
        for x in queue:
            for y in G.n_out(x):
                if y not in farbe:
                    farbe[y] = 1 - farbe[x]
                    schritte.append([str(y), farbe[y], str(x)])
                    queue.append(y)
                elif farbe[y] == farbe[x] and not konflikt:
                    konflikt = [str(x), str(y)]
    if (konflikt is None) != bp.bipartite or (konflikt and not set(konflikt) <= {str(v) for v in bp.odd_cycle}):
        raise AssertionError("Färbung und bipartite_check weichen ab")           # nie erwartet
    d.update({"schritte": schritte, "konflikt": konflikt, "kreis": [str(v) for v in bp.odd_cycle] if konflikt else None})
    if bp.bipartite:
        from .plots_graph import _layout
        pos = _layout(G, "bipartite", (bp.L, bp.R), None)
        d["pos2"] = {str(v): [round(x, 4), round(y, 4)] for v, (x, y) in pos.items()}
        d["L"] = [str(v) for v in bp.L]
    return auftrag("bipartit", d, title or ("Bipartit: zwei Seiten" if bp.bipartite else "Nicht bipartit: ungerader Kreis"), theme, quality)


def _kreuzt(pos, kanten) -> bool:
    """Schneiden sich zwei Kanten ohne gemeinsamen Endpunkt (echte Überkreuzung)?"""
    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])
    for i, (a, b) in enumerate(kanten):
        for c, e in kanten[i + 1:]:
            if len({a, b, c, e}) < 4:
                continue
            if ccw(pos[a], pos[b], pos[c]) * ccw(pos[a], pos[b], pos[e]) < 0 and ccw(pos[c], pos[e], pos[a]) * ccw(pos[c], pos[e], pos[b]) < 0:
                return True
    return False


def job_from_euler(G, pos=None, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """
    Auftrag 'euler': ein zusammenhängender planarer Graph, Kante für Kante aufgebaut (Spannbaum, dann die übrigen Kanten).
    `pos` = {Knoten: (x, y)} mit Werten 0..1 für eine kreuzungsfreie Zeichnung; ohne `pos` wird Kreis oder Federlayout versucht.
    """
    from .plots_graph import _layout
    G, d = graph_daten(G, "circle", max_knoten=9, max_kanten=16)
    pl = sg.planar_check(G)
    if not pl.connected or not pl.planar:
        raise ValueError("Das Theorem von Euler braucht einen zusammenhängenden planaren Graphen.")
    if pos is None:
        for name in ("circle", "spring"):
            lage = _layout(G, name, None, None)
            if not _kreuzt(lage, G.edges):
                break
        else:
            raise ValueError("Kein kreuzungsfreies Layout gefunden: bitte pos={Knoten: (x, y)} angeben.")
    else:
        lage = {v: tuple(pos[v]) for v in G.nodes}
        if _kreuzt(lage, G.edges):
            raise ValueError("Die Kanten kreuzen sich in der gegebenen Zeichnung.")
    d["pos"] = {str(v): [round(x, 4), round(y, 4)] for v, (x, y) in lage.items()}
    start = G.nodes[0]
    eltern, baum, order = {start: None}, [], [start]
    for x in order:
        for y in G.n_out(x):
            if y not in eltern:
                eltern[y] = x
                baum.append((x, y))
                order.append(y)
    rest = [e for e in G.edges if frozenset(e) not in {frozenset(b) for b in baum}]

    def weg(v):
        out = [v]
        while eltern[out[-1]] is not None:
            out.append(eltern[out[-1]])
        return out
    zusatz = []
    for a, b in rest:
        pa, pb = weg(a), weg(b)
        gem = next(v for v in pa if v in pb)
        kreis = pa[:pa.index(gem) + 1] + pb[:pb.index(gem)][::-1]
        zusatz.append({"kante": [str(a), str(b)], "kreis": [str(v) for v in kreis]})
    if len(rest) + 1 != pl.faces:
        raise AssertionError("Flächenzahl weicht von planar_check ab")           # nie erwartet
    d.update({"start": str(start), "baum": [[str(a), str(b)] for a, b in baum], "zusatz": zusatz, "flaechen": pl.faces})
    return auftrag("euler", d, title or "Das Theorem von Euler", theme, quality)


def job_from_baum(G, root, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'baum': `tree_structure(G, root)` mit Tiefe, Eltern und Blättern; frei gezeichnet, dann nach der Wurzel geordnet."""
    ts = sg.tree_structure(G, root)
    G, d = graph_daten(ts.graph, "spring", max_knoten=10, max_kanten=9)
    from .plots_graph import _layout
    pos = _layout(G, "tree", None, root)
    d.update({"pos2": {str(v): [round(x, 4), round(y, 4)] for v, (x, y) in pos.items()}, "wurzel": str(root),
              "tiefe": {str(v): t for v, t in ts.depth.items()},
              "eltern": {str(v): (None if p is None else str(p)) for v, p in ts.parent.items()},
              "blaetter": [str(v) for v in ts.leaves], "innere": [str(v) for v in ts.inner], "hoehe": ts.height})
    return auftrag("baum", d, title or "Bäume", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Transform, LaggedStart, DashedLine, UP, LEFT, RIGHT) = (
        getattr(mod, n) for n in "VGroup FadeIn FadeOut Create Transform LaggedStart DashedLine UP LEFT RIGHT".split())
    import numpy as np

    from .anim_graphen import an, aus, graph_objekte, szenenpos, tausche
    from .anim_kern import bauen
    Basis = bauen()

    class MatchingScene(Basis):
        """Matching: Kanten ohne gemeinsamen Knoten; Hall: S braucht mindestens |S| Nachbarn."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka, L, R = d["knoten"], d["kanten"], d["L"], d["R"]
            sp = szenenpos(d["pos"], (-1.6, -0.7), 5.0, 3.3 if max(len(L), len(R)) > 1 else 1.0)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            kante = {frozenset(e): l for e, l in zip(map(tuple, ka), linien)}
            kl = self.txt("L", 30, th.muted).move_to([sp[L[0]][0], 1.65, 0])
            kr = self.txt("R", 30, th.muted).move_to([sp[R[0]][0], 1.65, 0])
            self.kopf("Perfektes Matching", "jeder Knoten liegt in genau einer gewählten Kante")
            self.erklaere("Ein Matching wählt Kanten, die sich keinen Knoten teilen.")
            self.play(*[Create(l) for l in linien], FadeIn(kl), FadeIn(kr), run_time=1.0)
            self.play(*[FadeIn(p) for p in punkte.values()], run_time=0.7)
            if d["matching"]:
                zaehl = self.txt("Paare: 0", 30).move_to([4.0, 1.2, 0], aligned_edge=LEFT)
                self.play(FadeIn(zaehl), run_time=0.4)
                for i, (a, b) in enumerate(d["matching"], 1):
                    self.play(kante[frozenset((a, b))].animate.set_stroke(th.accent, 8), *an(self, punkte[a]),
                              *an(self, punkte[b]), tausche(self, zaehl, self.txt(f"Paare: {i}", 30), True), run_time=0.7)
                self.erklaere(f"Alle {len(kn)} Knoten sind in genau einer orangen Kante: ein perfektes Matching.")
            elif d["hall"]:
                S, N = d["hall"], d["nachbarn"]
                self.erklaere("Hall: hat eine Menge S ⊂ L weniger Nachbarn als Elemente, gibt es kein perfektes Matching.")
                self.play(*[a_ for v in S for a_ in an(self, punkte[v])], run_time=0.8)
                aus_s = [kante[frozenset(e)].animate.set_stroke(th.accent, 8) for e in map(tuple, ka) if e[0] in S or e[1] in S]
                self.play(*aus_s, *[punkte[v][0].animate.set_stroke(th.accent, 8) for v in N], run_time=0.9)
                t1 = self.txt(f"|S| = {len(S)}", 32, th.accent).move_to([4.0, 1.2, 0], aligned_edge=LEFT)
                t2 = self.txt(f"|N(S)| = {len(N)}", 32, th.accent).move_to([4.0, 0.5, 0], aligned_edge=LEFT)
                self.play(FadeIn(t1), FadeIn(t2), run_time=0.7)
                self.erklaere(f"{len(S)} Knoten brauchen verschiedene Partner, haben aber nur {len(N)} Nachbarn: es geht nicht.")
            else:
                self.erklaere("Kein perfektes Matching: " + d["grund"] + ".")
            self.ende()

    class BipartitScene(Basis):
        """Abwechselnd färben: Nachbarn kommen auf die andere Seite; ein Widerspruch ist ein ungerader Kreis."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka = d["knoten"], d["kanten"]
            sp = szenenpos(d["pos"], (-3.0, -0.3), 4.6 if len(kn) > 2 else 2.0, 3.8)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            kante = {frozenset(e): l for e, l in zip(map(tuple, ka), linien)}
            farben = (th.text, th.muted)
            self.kopf("Bipartit?", "V = L ∪ R, Kanten nur zwischen L und R")
            self.erklaere("Wir färben abwechselnd: die Nachbarn eines Knotens kommen immer auf die andere Seite.")
            self.play(*[Create(l) for l in linien], run_time=0.9)
            self.play(*[FadeIn(p) for p in punkte.values()], run_time=0.6)
            leg = VGroup(self.pille("L", 26, fuell=farben[0]), self.pille("R", 26, fuell=farben[1])).arrange(
                RIGHT, buff=0.3).move_to([4.2, 1.6, 0])
            self.play(FadeIn(leg), run_time=0.4)
            tempo = min(1.0, 8.0 / len(d["schritte"]))
            for v, seite, von in d["schritte"]:
                a = an(self, punkte[v], farben[seite])
                if von is not None:
                    a.append(kante[frozenset((von, v))].animate.set_stroke(th.accent, 7))
                self.play(*a, run_time=0.6 * tempo)
                if von is not None:
                    self.play(kante[frozenset((von, v))].animate.set_stroke(th.text, 3.5), run_time=0.2 * tempo)
            if d["konflikt"]:
                x, y = d["konflikt"]
                self.erklaere(f"{x} und {y} sind Nachbarn und haben dieselbe Seite: Widerspruch.")
                self.play(kante[frozenset((x, y))].animate.set_stroke(th.accent, 8), run_time=0.8)
                kr = d["kreis"]
                paare = list(zip(kr, kr[1:] + kr[:1]))
                self.erklaere(f"Der Kreis {' – '.join(kr)} – {kr[0]} hat die ungerade Länge {len(kr)}: nicht bipartit.")
                self.play(*[kante[frozenset(p)].animate.set_stroke(th.accent, 8) for p in paare],
                          *[punkte[v][0].animate.set_stroke(th.accent, 8) for v in kr], run_time=1.0)
            else:
                self.erklaere("Keine Kante verbindet zwei Knoten derselben Seite: der Graph ist bipartit.")
                sp2 = szenenpos(d["pos2"], (-1.0, -0.3), 4.6, 3.8)
                p2, l2 = graph_objekte(self, kn, ka, sp2)
                for v, (sd, p) in {v: (0 if v in d["L"] else 1, p2[v]) for v in kn}.items():
                    p[0].set_fill(farben[sd], 1).set_stroke(farben[sd])
                    p[1].set_color(th.background)
                self.wait(0.6)
                self.play(*[Transform(punkte[v], p2[v]) for v in kn], *[Transform(a, b) for a, b in zip(linien, l2)],
                          leg.animate.move_to([4.2, 1.6, 0]), run_time=1.8)
                self.erklaere("Links L, rechts R: alle Kanten laufen zwischen den beiden Spalten.")
            self.ende()

    class EulerScene(Basis):
        """|V| − |E| + |F| bleibt 2: Baumkanten ändern V und E gleich, jede Zusatzkante schafft eine Fläche."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka = d["knoten"], d["kanten"]
            sp = szenenpos(d["pos"], (-3.3, -0.3), 4.8 if len(kn) > 2 else 2.0, 3.7)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            kante = {frozenset(e): l for e, l in zip(map(tuple, ka), linien)}
            v_, e_, f_ = 1, 0, 1
            ts = [self.txt(t, 32, c).move_to([1.6, y, 0], aligned_edge=LEFT) for t, y, c in
                  ((f"|V| = {v_}", 1.5, th.text), (f"|E| = {e_}", 0.8, th.text), (f"|F| = {f_}", 0.1, th.text))]
            gl = self.txt(f"|V| − |E| + |F| = {v_} − {e_} + {f_} = 2", 28, th.accent).move_to([1.6, -0.9, 0], aligned_edge=LEFT)
            self.kopf("Theorem von Euler", "zusammenhängend und planar: |V| − |E| + |F| = 2")
            self.erklaere("Start: ein einzelner Knoten. Es gibt eine Fläche, die äussere.")
            self.play(FadeIn(punkte[d["start"]]), *[FadeIn(t) for t in ts], FadeIn(gl), run_time=0.9)

            def zahlen():
                return [tausche(self, ts[0], self.txt(f"|V| = {v_}", 32), True), tausche(self, ts[1], self.txt(f"|E| = {e_}", 32), True),
                        tausche(self, ts[2], self.txt(f"|F| = {f_}", 32), True),
                        tausche(self, gl, self.txt(f"|V| − |E| + |F| = {v_} − {e_} + {f_} = {v_ - e_ + f_}", 28, th.accent), True)]
            tempo = min(1.0, 9.0 / (len(d["baum"]) + len(d["zusatz"])))
            for i, (a, b) in enumerate(d["baum"]):
                if i == 0:
                    self.erklaere("Ein Baum: jede neue Kante bringt einen neuen Knoten, V und E wachsen gleich.")
                v_ += 1
                e_ += 1
                self.play(Create(kante[frozenset((a, b))]), FadeIn(punkte[b]), *zahlen(), run_time=0.8 * tempo)
            for i, z in enumerate(d["zusatz"]):
                if i == 0:
                    self.erklaere("Jede weitere Kante schliesst einen Kreis und schafft eine neue Fläche.")
                a, b = z["kante"]
                kr = z["kreis"]
                rand = [kante[frozenset(p)] for p in zip(kr, kr[1:] + kr[:1])]
                e_ += 1
                f_ += 1
                self.play(*[k.animate.set_stroke(th.accent, 7) if k is not kante[frozenset((a, b))] else Create(k.set_stroke(th.accent, 7))
                            for k in rand], *zahlen(), run_time=1.0 * tempo)
                self.play(*[k.animate.set_stroke(th.text, 3.5) for k in rand], run_time=0.3 * tempo)
            self.erklaere(f"Immer {v_ - e_ + f_}: bei |V| = {v_} und |E| = {e_} gibt es |F| = {f_} Flächen (die äussere mitgezählt).")
            self.ende()

    class BaumScene(Basis):
        """Wurzel wählen, nach Tiefe ordnen, Blätter erkennen, die n − 1 Kanten zählen."""

        def construct(self):
            th, d = self.th, self.d
            kn, ka, tiefe, eltern = d["knoten"], d["kanten"], d["tiefe"], d["eltern"]
            w = d["wurzel"]
            sp = szenenpos(d["pos"], (-0.5, -0.3), 5.0, 3.6)
            sp2 = szenenpos(d["pos2"], (0.0, -0.3), 7.0 if len(kn) > 2 else 2.0, 3.4 if d["hoehe"] else 1.0)
            punkte, linien = graph_objekte(self, kn, ka, sp)
            p2, l2 = graph_objekte(self, kn, ka, sp2)
            kante = {frozenset(e): l for e, l in zip(map(tuple, ka), linien)}
            self.kopf("Bäume", "zusammenhängend und ohne Kreis")
            self.erklaere("Ein Baum hängt zusammen und enthält keinen Kreis.")
            self.play(*[Create(l) for l in linien], run_time=0.9)
            self.play(*[FadeIn(p) for p in punkte.values()], run_time=0.6)
            self.erklaere(f"Wir wählen {w} als Wurzel: jeder Knoten kann Wurzel sein.")
            self.play(*an(self, punkte[w]), run_time=0.7)
            for v in kn:                      # Zielzeichnung: Wurzel orange, Rest wie jetzt
                if v == w:
                    p2[v][0].set_fill(th.accent, 1).set_stroke(th.accent)
                    p2[v][1].set_color(th.background)
            self.play(*[Transform(punkte[v], p2[v]) for v in kn], *[Transform(a, b) for a, b in zip(linien, l2)], run_time=1.8)
            ebenen = sorted(set(tiefe.values()))
            marken = []
            for t in ebenen:
                y = next(sp2[v][1] for v in kn if tiefe[v] == t)
                marken.append(self.txt(f"Tiefe {t}", 22, th.muted).move_to([-6.2, y, 0], aligned_edge=LEFT))
            self.erklaere("Die Tiefe zählt die Kanten von der Wurzel bis zum Knoten.")
            self.play(LaggedStart(*[FadeIn(m) for m in marken], lag_ratio=0.25), run_time=1.2)
            bl = [v for v in d["blaetter"] if v != w]
            if bl:
                self.erklaere("Blätter (grau) haben keine Kinder, die übrigen Knoten sind innere Knoten.")
                self.play(*[a_ for v in bl for a_ in an(self, punkte[v], th.muted)], run_time=0.9)
            zaehl = self.txt("Kanten: 0", 30).move_to([4.6, 2.1, 0], aligned_edge=LEFT)
            self.erklaere("Jeder Knoten ausser der Wurzel hat genau eine Kante zu seinem Elternknoten.")
            self.play(FadeIn(zaehl), run_time=0.4)
            rest = sorted((v for v in kn if v != w), key=lambda v: (tiefe[v], kn.index(v)))
            tempo = min(1.0, 7.0 / len(rest)) if rest else 1.0
            for i, v in enumerate(rest, 1):
                k = kante[frozenset((v, eltern[v]))]
                self.play(k.animate.set_stroke(th.accent, 8), tausche(self, zaehl, self.txt(f"Kanten: {i}", 30), True),
                          run_time=0.6 * tempo)
            self.erklaere(f"{len(kn)} Knoten, {len(ka)} Kanten: ein Baum mit n Knoten hat n − 1 Kanten.")
            self.ende()

    return {"matching": MatchingScene, "bipartit": BipartitScene, "euler": EulerScene, "baum": BaumScene}
