#!/usr/bin/env python3
"""
Manim-Szenen zu den Relationen (SW 10):

  verkettung          R ∘ S: jeder Weg x → y → z (erst R, dann S) leuchtet auf und liefert das
                      Paar [x, z]. Auftrag: job_from_verkettung (relation_compose).
  huellen             Die reflexive, symmetrische oder transitive Hülle: die fehlenden Pfeile
                      wachsen in Orange dazu, beim Transitiven Runde für Runde über ein y.
                      Auftrag: job_from_huellen (relation_closure).
  aequivalenzklassen  Aus x wird [x]: die Elemente mit x R y wandern in einen Kasten, bis A
                      zerlegt ist. Aufträge: job_from_aequivalenzklassen, job_from_restklassen.
  hasse               Aus allen Paaren x ≺ y wird das Hasse-Diagramm: Linien, die aus zwei
                      anderen folgen, fallen weg. Auftrag: job_from_hasse (hasse_diagram).
"""

from __future__ import annotations

import importlib

from ..rechnen import relationen as rl
from .anim import AnimationJob, Theme, engine
from .anim_kern import auftrag

MAX_ELEMENTE = 8
MAX_PAARE = 16
MAX_ERGAENZT = 14


def _s(x) -> str:
    return rl._show(x)


def _paare(R) -> list:
    return sorted(rl._pairs_of(R), key=lambda p: (rl._key(p[0]), rl._key(p[1])))


def _eindeutig(xs) -> list:
    t = [_s(x) for x in xs]
    if len(set(t)) != len(t):
        raise ValueError("Zwei verschiedene Elemente haben dieselbe Schreibweise.")
    return t


def job_from_verkettung(R, S, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'verkettung': R ∘ S (erst R, dann S) mit allen Wegen x → y → z; Ergebnis aus `relation_compose`."""
    r, s = _paare(R), _paare(S)
    if not r or not s or len(r) > MAX_PAARE or len(s) > MAX_PAARE:
        raise ValueError(f"R und S brauchen je 1 bis {MAX_PAARE} Paare.")
    res = rl.relation_compose(r, s)
    wege = [(x, y, z) for x, y in r for y2, z in s if y == y2]
    if {(x, z) for x, _, z in wege} != set(res.relation):
        raise AssertionError("Wege und Verkettung weichen ab")         # nie erwartet
    if len(wege) > 14 or len(res.relation) > 10:
        raise ValueError("Die Animation zeigt höchstens 14 Wege und 10 Ergebnispaare.")
    spalten = [sorted({x for x, _ in r}, key=rl._key), sorted({y for _, y in r} | {y for y, _ in s}, key=rl._key),
               sorted({z for _, z in s}, key=rl._key)]
    if max(map(len, spalten)) > 6:
        raise ValueError("Höchstens 6 Elemente je Spalte.")
    daten = {"spalten": [_eindeutig(c) for c in spalten], "r": [[_s(a), _s(b)] for a, b in r],
             "s": [[_s(a), _s(b)] for a, b in s], "wege": [[_s(x), _s(y), _s(z)] for x, y, z in wege],
             "ergebnis": [[_s(a), _s(b)] for a, b in res.pairs]}
    return auftrag("verkettung", daten, title or "Verkettung R ∘ S", theme, quality)


def job_from_huellen(R, kind: str, A=None, *, theme: Theme | None = None, quality: str = "low",
                     title: str = "") -> AnimationJob:
    """Auftrag 'huellen': die Hülle `relation_closure(R, kind, A)`; je Runde die ergänzten Paare mit Zeuge y."""
    res = rl.relation_closure(R, kind, A)
    rel = rl._pairs_of(R)
    xs = rl._uni(A, R, rel)
    k = rl._KINDS[str(kind).strip().lower()]
    hull, runden = rl._closure_pairs(rel, xs, k)
    if len(xs) > MAX_ELEMENTE or len(rel) > MAX_PAARE or len(res.added) > MAX_ERGAENZT:
        raise ValueError(f"Höchstens {MAX_ELEMENTE} Elemente, {MAX_PAARE} Paare und {MAX_ERGAENZT} ergänzte Paare.")
    cur, schritte = set(rel), []
    for neu in runden:
        zeile = []
        for x, z in sorted(neu, key=lambda p: (rl._key(p[0]), rl._key(p[1]))):
            y = next((y for y in xs if k == "transitiv" and (x, y) in cur and (y, z) in cur), None)
            zeile.append([_s(x), _s(z), None if y is None else _s(y)])
        schritte.append(zeile)
        cur |= neu
    daten = {"art": k, "knoten": _eindeutig(xs), "paare": [[_s(a), _s(b)] for a, b in _paare(rel)],
             "schritte": schritte, "huelle": len(hull)}
    return auftrag("huellen", daten, title or {"reflexiv": "Die reflexive Hülle", "symmetrisch": "Die symmetrische Hülle",
                                               "transitiv": "Die transitive Hülle"}[k], theme, quality)


def _klassen_job(res, xs, titel, theme, quality, title):
    if len(xs) > 18 or len(res.classes) > 9:
        raise ValueError("Die Animation zeigt höchstens 18 Elemente und 9 Klassen.")
    daten = {"titel": titel, "elemente": _eindeutig(xs),
             "klassen": [_eindeutig(sorted(c, key=rl._key)) for c in res.classes],
             "vertreter": [_s(v) for v in res.representatives]}
    return auftrag("aequivalenzklassen", daten, title or titel, theme, quality)


def job_from_aequivalenzklassen(R, A=None, *, theme: Theme | None = None, quality: str = "low",
                                title: str = "") -> AnimationJob:
    """Auftrag 'aequivalenzklassen': Zerlegung von A durch `equivalence_classes(R, A)` (Satz 1)."""
    rel = rl._pairs_of(R)
    return _klassen_job(rl.equivalence_classes(rel, A), rl._uni(A, R, rel), "Äquivalenzklassen", theme, quality, title)


def job_from_restklassen(m: int = 3, *, theme: Theme | None = None, quality: str = "low",
                         title: str = "") -> AnimationJob:
    """Auftrag 'aequivalenzklassen' für x ≡ y (mod m) auf den Zahlen von −m bis m (`residue_classes`, m ≤ 6)."""
    if isinstance(m, bool) or not isinstance(m, int) or not 2 <= m <= 6:
        raise ValueError("m muss eine ganze Zahl von 2 bis 6 sein.")
    res = rl.residue_classes(m, show=1)
    return _klassen_job(res, sorted(set().union(*res.classes)), f"Restklassen mod {m}", theme, quality, title)


def _hasse_lage(ebenen, kanten):
    """x-Lage je Element: Mitte über den Vorgängern (Schwerpunkt), dann der Reihe nach entwirrt."""
    unter = {v: [a for a, b in kanten if b == v] for lv in ebenen for v in lv}
    x = {v: j - (len(lv) - 1) / 2 for lv in ebenen for j, v in enumerate(lv)}
    ebenen = [list(lv) for lv in ebenen]
    for _ in range(6):
        for i in range(1, len(ebenen)):
            ebenen[i].sort(key=lambda v: (sum(x[u] for u in unter[v]) / len(unter[v]) if unter[v] else x[v], rl._key(v)))
            for j, v in enumerate(ebenen[i]):
                x[v] = j - (len(ebenen[i]) - 1) / 2
    return x


def job_from_hasse(R, A=None, *, theme: Theme | None = None, quality: str = "low", title: str = "") -> AnimationJob:
    """Auftrag 'hasse': alle Paare x ≺ y, davon die direkten Nachfolger (`hasse_diagram`), Lage nach Ebenen."""
    h = rl.hasse_diagram(R, A)
    xs = sorted(set().union(*map(set, h.levels)), key=rl._key)
    strikt = sorted(((a, b) for a, b in h.order if a != b), key=lambda p: (rl._key(p[0]), rl._key(p[1])))
    if len(xs) > 12 or len(strikt) > 40:
        raise ValueError("Die Animation zeigt höchstens 12 Elemente und 40 Paare x ≺ y.")
    x = _hasse_lage(h.levels, h.edges)
    daten = {"elemente": _eindeutig(xs), "ebenen": [[_s(v) for v in lv] for lv in h.levels],
             "x": {_s(v): x[v] for v in xs}, "paare": [[_s(a), _s(b)] for a, b in strikt],
             "kanten": [[_s(a), _s(b)] for a, b in h.edges], "minimal": [_s(v) for v in h.minimal],
             "maximal": [_s(v) for v in h.maximal], "kette": bool(h.total)}
    return auftrag("hasse", daten, title or "Das Hasse-Diagramm", theme, quality)


def build_scenes():
    """Szenenklassen erst beim Rendern bauen."""
    mod = importlib.import_module(engine())
    (VGroup, FadeIn, FadeOut, Create, Transform, Indicate, LaggedStart, Line, Arrow, Circle, ArcBetweenPoints,
     DOWN, UP, LEFT, RIGHT) = (getattr(mod, n) for n in "VGroup FadeIn FadeOut Create Transform Indicate LaggedStart "
                                                        "Line Arrow Circle ArcBetweenPoints DOWN UP LEFT RIGHT".split())
    import numpy as np

    from .anim_graphen import an, aus, graph_objekte, szenenpos
    from .anim_kern import bauen
    from .plots_graph import _circle
    Basis = bauen()

    def pfeil(th, a, b, r, bogen=0.0, farbe=None, breite=3.5):
        """Pfeil von a nach b (Szenenpunkte), vor den Knoten (Radius r) abgeschnitten; bogen ≠ 0: gekrümmt."""
        v = (b - a) / np.linalg.norm(b - a)
        s0, e0 = a + v * r, b - v * r
        if bogen:
            k = ArcBetweenPoints(s0, e0, angle=bogen, stroke_width=breite)
            k.add_tip(tip_length=0.2)
        else:
            k = Arrow(s0, e0, buff=0, stroke_width=breite, tip_length=0.2, max_tip_length_to_length_ratio=0.5)
        return k.set_color(farbe or th.text).set_stroke(width=breite).set_z_index(0)

    def schleife(th, p, mitte, r, farbe=None, breite=3.5):
        """Schleife [x, x]: kleiner Kreis ausserhalb des Knotens (von der Mitte der Zeichnung weg)."""
        n = np.linalg.norm(p - mitte)
        out = (p - mitte) / n if n > 1e-6 else UP
        k = Circle(radius=0.2, stroke_color=farbe or th.text, stroke_width=breite).move_to(p + out * (r + 0.19))
        return k.set_z_index(0)

    class VerkettungScene(Basis):
        """Erst R, dann S: jeder Weg über ein y ergibt ein Paar [x, z] von R ∘ S."""

        def construct(self):
            th, d = self.th, self.d
            sp_, r, s_, wege, erg = d["spalten"], d["r"], d["s"], d["wege"], d["ergebnis"]
            xs = [-4.8, -2.0, 0.8]
            sp, namen, punkte = {}, {}, {}
            for c, (xc, spalte) in enumerate(zip(xs, sp_)):
                dy = min(0.85, 3.6 / max(len(spalte) - 1, 1))
                for i, v in enumerate(spalte):
                    k = f"{c}:{v}"
                    sp[k] = np.array([xc, -0.25 + (len(spalte) - 1) * dy / 2 - i * dy, 0.0])
                    namen[k] = v
            punkte, _ = graph_objekte(self, list(sp), [], sp, 0.27, 24, namen)
            R = [pfeil(th, sp[f"0:{a}"], sp[f"1:{b}"], 0.27) for a, b in r]
            S = [pfeil(th, sp[f"1:{a}"], sp[f"2:{b}"], 0.27) for a, b in s_]
            kopfz = [self.txt(t, 30, th.muted).move_to([x, 2.15, 0]) for t, x in zip("ABC", xs)]
            tr = self.txt("R", 30, th.accent).move_to([(xs[0] + xs[1]) / 2, 2.15, 0])
            ts = self.txt("S", 30, th.accent).move_to([(xs[1] + xs[2]) / 2, 2.15, 0])
            self.kopf("Verkettung R ∘ S", "erst R, dann S")
            self.erklaere("Ein Pfeil [x, y] gehört zu R, ein Pfeil [y, z] zu S.")
            self.play(*[FadeIn(p) for p in punkte.values()], *[FadeIn(k) for k in kopfz], run_time=0.8)
            self.play(LaggedStart(*[Create(a) for a in R], lag_ratio=0.15), FadeIn(tr), run_time=1.0)
            self.play(LaggedStart(*[Create(a) for a in S], lag_ratio=0.15), FadeIn(ts), run_time=1.0)
            panel = self.txt("R ∘ S", 30, th.accent).move_to([5.0, 2.15, 0])
            self.play(FadeIn(panel), run_time=0.4)
            ri = {tuple(p): i for i, p in enumerate(r)}
            si = {tuple(p): i for i, p in enumerate(s_)}
            gesehen, liste = [], []
            tempo = min(1.0, 8.0 / len(wege))
            for j, (x, y, z) in enumerate(wege):
                if j == 0:
                    self.erklaere("Führt ein Weg x → y → z über ein y, so gehört [x, z] zu R ∘ S.")
                a1, a2 = R[ri[(x, y)]], S[si[(y, z)]]
                kn = [punkte[f"0:{x}"], punkte[f"1:{y}"], punkte[f"2:{z}"]]
                self.play(a1.animate.set_color(th.accent).set_stroke(width=7), a2.animate.set_color(th.accent).set_stroke(width=7),
                          *[a_ for k in kn for a_ in an(self, k)], run_time=0.7 * tempo)
                neu = [x, z] not in gesehen
                anims = []
                if neu:
                    gesehen.append([x, z])
                    i = len(liste)
                    pl = self.pille(f"[{x}, {z}]", 24, farbe=th.accent, rand=th.accent, innen=0.14)
                    pl.move_to([4.0 + (i // 6) * 2.1, 1.45 - (i % 6) * 0.62, 0])
                    liste.append(pl)
                    anims.append(FadeIn(pl, shift=LEFT * 0.2))
                elif not getattr(self, "_dop", False):
                    self._dop = 1
                    self.erklaere(f"[{x}, {z}] steht schon in R ∘ S: eine Menge enthält ein Paar nur einmal.")
                    self.wait(1.2)
                self.play(*anims, a1.animate.set_color(th.text).set_stroke(width=3.5),
                          a2.animate.set_color(th.text).set_stroke(width=3.5),
                          *[a_ for k in kn for a_ in aus(self, k)], run_time=0.5 * tempo)
            self.erklaere(f"R ∘ S hat {len(erg)} Paare. Die Reihenfolge zählt: erst R, dann S.")
            self.play(*[Indicate(p, color=th.accent, scale_factor=1.08) for p in liste], run_time=0.9)
            self.ende()

    class HuellenScene(Basis):
        """Fehlende Pfeile wachsen in Orange dazu, bis die Eigenschaft gilt."""

        def construct(self):
            th, d = self.th, self.d
            art, kn, paare, schritte = d["art"], d["knoten"], d["paare"], d["schritte"]
            pos = _circle(list(range(len(kn))))
            sp = szenenpos({k: pos[i] for i, k in enumerate(kn)}, (-3.0, -0.3), 4.4, 4.0)
            mitte = np.mean([sp[k] for k in kn], axis=0)
            r = 0.27
            punkte, _ = graph_objekte(self, kn, [], sp, r, 24)
            alle = {tuple(p) for p in paare} | {(x, z) for rd in schritte for x, z, _ in rd}
            pf = {}

            farbe = {}

            def neu(x, z, farbe_):
                if x == z:
                    k = schleife(th, sp[x], mitte, r, farbe_)
                else:
                    k = pfeil(th, sp[x], sp[z], r, 0.35 if (z, x) in alle else 0.0, farbe_)
                pf[(x, z)] = k
                farbe[(x, z)] = farbe_
                return k
            vorher = [neu(x, z, th.text) for x, z in paare]
            tit = {"reflexiv": "reflexiv: zu jedem x gehört [x, x]",
                   "symmetrisch": "symmetrisch: zu [x, y] gehört [y, x]",
                   "transitiv": "transitiv: aus [x, y] und [y, z] folgt [x, z]"}[art]
            self.kopf({"reflexiv": "Reflexive Hülle", "symmetrisch": "Symmetrische Hülle",
                       "transitiv": "Transitive Hülle"}[art], tit)
            self.erklaere("Die Hülle ist die kleinste Relation H ⊃ R mit der Eigenschaft: wir ergänzen nur, was sie erzwingt.")
            self.play(*[FadeIn(p) for p in punkte.values()], run_time=0.7)
            self.play(LaggedStart(*[Create(k) for k in vorher], lag_ratio=0.12), run_time=1.0)
            kopfh = self.txt("ergänzt", 26, th.muted).move_to([4.4, 2.15, 0])
            self.play(FadeIn(kopfh), run_time=0.3)
            liste = []

            def eintrag(x, z):
                i = len(liste)
                pl = self.pille(f"[{x}, {z}]", 22, farbe=th.accent, rand=th.accent, innen=0.13)
                pl.move_to([3.6 + (i // 7) * 2.0, 1.55 - (i % 7) * 0.58, 0])
                liste.append(pl)
                return FadeIn(pl, shift=LEFT * 0.2)
            ges = sum(len(rd) for rd in schritte)
            tempo = min(1.0, 8.0 / max(ges, 1))
            if not ges:
                self.erklaere("Es fehlt nichts: R hat die Eigenschaft schon, die Hülle ist R selbst.")
            for n, rd in enumerate(schritte, 1):
                if art == "reflexiv":
                    self.erklaere("Zu jedem Element x fehlt noch ein Pfeil [x, x]: eine Schleife.")
                    self.play(*[Create(neu(x, z, th.accent)) for x, z, _ in rd], *[eintrag(x, z) for x, z, _ in rd],
                              run_time=1.2)
                    continue
                if art == "symmetrisch":
                    self.erklaere("Zu jedem Pfeil [x, y] fehlt der Gegenpfeil [y, x].")
                if art == "transitiv":
                    self.erklaere(f"Runde {n}: aus [x, y] und [y, z] folgt [x, z]; fehlt dieses Paar, kommt es dazu.")
                for x, z, y in rd:
                    zp = [(z, x)] if art == "symmetrisch" else [(x, y), (y, z)]
                    self.play(*[pf[p].animate.set_color(th.accent).set_stroke(width=7) for p in zp], run_time=0.55 * tempo)
                    self.play(Create(neu(x, z, th.accent)), eintrag(x, z),
                              *[pf[p].animate.set_color(farbe[p]).set_stroke(width=3.5) for p in zp], run_time=0.6 * tempo)
            if ges:
                self.erklaere(f"Fertig: H hat {d['huelle']} Paare, {ges} davon sind neu (orange)." if art != "transitiv" else
                              f"In der letzten Runde fehlt nichts mehr: H hat {d['huelle']} Paare, {ges} davon sind neu.")
            self.ende()

    class AequivalenzklassenScene(Basis):
        """[x] = alle y mit x R y: die Elemente einer Klasse wandern in einen Kasten."""

        def construct(self):
            th, d = self.th, self.d
            el, kl, vt = d["elemente"], d["klassen"], d["vertreter"]
            n = len(el)
            zeile = 10 if n > 10 else n
            pos = {}
            for i, v in enumerate(el):
                a, b = divmod(i, zeile)
                pos[v] = np.array([(b - (min(zeile, n - a * zeile) - 1) / 2) * 0.85, 1.55 - a * 0.8, 0.0])
            punkte, _ = graph_objekte(self, el, [], pos, 0.28, 24)
            # Kastenplätze: Reihen (bei Überlauf eine weitere), je Reihe mittig
            breiten = [max(1.3, len(c) * 0.7 + 0.5) for c in kl]
            reihen, x = [[]], 0.0
            for i, b in enumerate(breiten):
                if x + b > 12.8 and reihen[-1]:
                    reihen.append([])
                    x = 0.0
                reihen[-1].append(i)
                x += b + 0.3
            plaetze = {}
            for ri, rh in enumerate(reihen):
                x = -(sum(breiten[i] for i in rh) + 0.3 * (len(rh) - 1)) / 2
                for i in rh:
                    plaetze[i] = (x + breiten[i] / 2, -0.85 - ri * 1.55)
                    x += breiten[i] + 0.3
            self.kopf(d.get("titel", "Äquivalenzklassen"), "[x] = alle y mit x R y")
            self.erklaere("R ist reflexiv, symmetrisch und transitiv: sie zerlegt A in Klassen.")
            self.play(LaggedStart(*[FadeIn(p) for p in punkte.values()], lag_ratio=0.06), run_time=1.0)
            kaesten = []
            for i, (c, v) in enumerate(zip(kl, vt)):
                cx, cy = plaetze[i]
                self.erklaere(f"Wir nehmen x = {v}: [{v}] besteht aus allen y mit {v} R y." if i == 0 else
                              f"Das nächste Element ohne Klasse: x = {v}.")
                lin = [Line(pos[v], pos[y], color=th.accent, stroke_width=4).set_z_index(0) for y in c if y != v]
                self.play(*[a_ for y in c for a_ in an(self, punkte[y])], *[Create(l) for l in lin], run_time=0.8)
                kasten = self.karte(breiten[i], 1.0, rand=th.soft).move_to([cx, cy, 0])
                beschr = self.txt(f"[{v}]", 24, th.muted).next_to(kasten, UP, buff=0.06, aligned_edge=LEFT)
                ziele = {y: np.array([cx + (j - (len(c) - 1) / 2) * 0.7, cy, 0.0]) for j, y in enumerate(c)}
                self.play(Create(kasten), FadeIn(beschr), *[FadeOut(l) for l in lin],
                          *[punkte[y].animate.move_to(ziele[y]) for y in c], run_time=1.0)
                self.play(*[a_ for y in c for a_ in aus(self, punkte[y])], run_time=0.3)
                kaesten.append(VGroup(kasten, beschr))
            self.erklaere(f"{len(kl)} Klassen: jedes Element liegt in genau einer, keine zwei Klassen überlappen.")
            self.play(*[Indicate(k, color=th.accent, scale_factor=1.04) for k in kaesten], run_time=0.9)
            self.ende()

    class HasseScene(Basis):
        """Alle Paare x ≺ y als Linien, dann fallen die weg, die aus zwei anderen folgen."""

        def construct(self):
            th, d = self.th, self.d
            eb, xl = d["ebenen"], d["x"]
            h = len(eb)
            dy = min(1.3, 4.0 / max(h - 1, 1))
            breit = max(max(len(lv) for lv in eb) - 1, 1)
            dx = min(2.4, 9.0 / breit)
            sp = {v: np.array([xl[v] * dx, -0.15 + (h - 1) * dy / 2 - (h - 1 - i) * dy, 0.0]) for i, lv in enumerate(eb) for v in lv}
            pillen = {}
            for v in sp:
                p = self.pille(v, 26, rand=th.text, innen=0.18)
                p[0].set_fill(th.background, 1)
                pillen[v] = p.move_to(sp[v]).set_z_index(1)
            direkt = {tuple(k) for k in d["kanten"]}
            linien = {tuple(p): Line(sp[p[0]], sp[p[1]], color=th.muted, stroke_width=2.5).set_z_index(0) for p in d["paare"]}
            self.kopf("Hasse-Diagramm", "nur die direkten Nachfolger werden verbunden")
            self.erklaere("Minimale Elemente haben keinen Vorgänger: sie stehen unten, alle auf gleicher Höhe.")
            self.play(*[FadeIn(pillen[v], shift=UP * 0.15) for v in eb[0]], run_time=0.8)
            self.play(*[pillen[v][0].animate.set_stroke(th.accent, 4) for v in d["minimal"]], run_time=0.5)
            if h > 1:
                self.erklaere("Darüber folgen die Elemente Ebene für Ebene: ein Element steht über all seinen Vorgängern.")
            for lv in eb[1:]:
                self.play(*[FadeIn(pillen[v], shift=UP * 0.15) for v in lv], run_time=0.7)
            self.erklaere("Zuerst zeichnen wir für jedes Paar x ≺ y eine Linie von x nach oben zu y.")
            self.play(LaggedStart(*[Create(l) for l in linien.values()], lag_ratio=0.05), run_time=1.6)
            weg = [l for p, l in linien.items() if p not in direkt]
            if weg:
                self.erklaere("Gilt x ≺ y ≺ z, so folgt x ≺ z schon: diese Linie lassen wir weg.")
                self.play(*[l.animate.set_color(th.accent).set_stroke(width=5) for l in weg], run_time=0.7)
                self.play(*[FadeOut(l) for l in weg], run_time=0.8)
            self.play(*[l.animate.set_color(th.text).set_stroke(width=3.5) for p, l in linien.items() if p in direkt],
                      run_time=0.6)
            self.erklaere("Man liest aufwärts: x ⪯ y, wenn y von x aus über Linien nach oben erreichbar ist (oder y = x).")
            self.play(*[pillen[v][0].animate.set_stroke(th.accent, 4) for v in d["maximal"]], run_time=0.6)
            self.wait(0.6)
            art = "Totalordnung: eine einzige Kette." if d["kette"] else \
                f"Minimal: {', '.join(d['minimal'])}.  Maximal: {', '.join(d['maximal'])} (orange)."
            self.erklaere(art)
            self.ende()

    return {"verkettung": VerkettungScene, "huellen": HuellenScene, "aequivalenzklassen": AequivalenzklassenScene,
            "hasse": HasseScene}
