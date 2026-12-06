#!/usr/bin/env python3
"""
Spezielle Graphen (Semesterwoche 12, Serie 12).

Was hier steht (alles exakt gerechnet, nie ``eval``/``exec`` auf Eingaben; Begriffe wie in der Serie):

  Frage 1: k-reguläre Graphen, Cliquen, Matchings
    regular_graph(n, k)               Kanten eines k-regulären Graphen mit n Knoten: n·k/2, und ob es ihn gibt  (Aufgaben 1, 3)
    complete_graph(n)                 vollständiger Graph Kₙ mit n(n−1)/2 Kanten
    clique_number(G)                  grösste Clique und Cliquenzahl                                        (Aufgabe 2)
    perfect_matching(G)               perfektes Matching (1-regulärer Teilgraph auf allen Knoten) oder Grund, warum nicht (Aufgabe 4)
    assignment(options)               Personen auf Aufgaben verteilen = perfektes Matching im bipartiten Graphen (Aufgabe 4)
    count_matchings(n, k)             Matchings mit k Kanten im Kₙ                                          (Aufgabe 5)

  Frage 2: bipartite Graphen
    bipartite_check(G)                Partition V = L ∪ R oder ein Kreis ungerader Länge                    (Aufgabe 6)
    complete_bipartite(n, m)          K_{n,m} mit n·m Kanten                                                (Aufgaben 7, 8)
    max_bipartite_edges(n)            grösste Kantenzahl eines vollständigen bipartiten Graphen mit n Knoten: ⌊n²/4⌋

  Frage 3: planare Graphen
    euler_formula(V, E, F)            |V| − |E| + |F| = 2 nach der fehlenden Grösse auflösen                (Theorem von Euler)
    planar_bounds(V, E)               2·|E| ⩾ 3·|F|, |E| ⩽ 3·|V| − 6, mittlerer Grad < 6                    (Aufgabe 10)
    planar_check(G)                   planar? Schranken, Einbettung ohne Kreuzung oder Begründung        (Aufgaben 9, 11, 12)

  Frage 4: Bäume
    tree_check(G)                     Baum = zusammenhängend und kreisfrei                                  (Aufgabe 16)
    tree_structure(G, root)           Eltern-, Kind-, Geschwisterknoten, innere Knoten, Blätter, Tiefe
    tree_edge_count(n)                ein Baum mit n Knoten hat n − 1 Kanten                                (Aufgabe 14)
    max_tree_nodes(k, depth)          grösste Knoten- und Blattzahl eines k-fachen Baums der Tiefe d        (Aufgabe 15)

Hinweise zu den Unterlagen:
  * Die PDF-Serie 12 enthält nur die Aufgabenstellungen, keine Lösungen. Alle Resultate sind eigene Rechnungen, gegen unabhängige
    Aufzählungen geprüft (siehe tests/tests_spezialgraphen.py).
  * Aufgabe 1 trägt zweimal die Beschriftung »a)«; gemeint sind a) und b).
  * Innere Knoten sind alle Knoten mit mindestens einem Kind, auch die Wurzel (so zeigt es die Abbildung auf Seite 11 der Serie);
    Blattknoten haben keine Kinder.
  * Aufgabe 15/Lerngerüst (f): »höchstens« heisst: alle inneren Knoten haben genau k Kinder (voller Baum).
  * Aufgabe 11 und der Euler-Satz zählen die äussere Fläche mit. Zu »Wie viele Weiden sind umzäunt?« (Lerngerüst 12 e) gehören nur
    die beschränkten Flächen: |F| − 1 (Voraussetzung: das Gitter ist zusammenhängend).
  * ``planar_check`` entscheidet mit einer Einbettung (Verfahren von Demoucron, Malgrange und Pertuiset); der Satz von Kuratowski
    (K₅ und K₃,₃) steht nicht in der Serie und wird nur als Zusatz genannt.
"""

from __future__ import annotations

import itertools
import math

from .graphen import Graph, GraphResult, _edge_text, _g, _key, _res, _set
from .render import Step, Table

MAX_CLIQUE_NODES = 80
MAX_MATCH_NODES = 40
MAX_HALL = 18
MAX_PLANAR_EDGES = 600

__all__ = ["regular_graph", "complete_graph", "clique_number", "CliqueResult", "perfect_matching", "MatchingResult", "assignment",
           "count_matchings", "bipartite_check", "BipartiteResult", "complete_bipartite", "max_bipartite_edges", "euler_formula",
           "planar_bounds", "planar_check", "PlanarResult", "tree_check", "TreeResult", "tree_structure", "TreeStructure",
           "tree_edge_count", "max_tree_nodes"]


def _int(v, name, lo=0, hi=10 ** 6) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{name} muss eine ganze Zahl sein, nicht {v!r}")
    if not lo <= v <= hi:
        raise ValueError(f"{name} muss zwischen {lo} und {hi} liegen")
    return v


def _undirected(G) -> Graph:
    G = _g(G)
    if G.directed:
        raise ValueError("Diese Eigenschaft ist für einfache ungerichtete Graphen erklärt (Serie 12)")
    if not G.is_simple:
        raise ValueError("Diese Eigenschaft ist für einfache Graphen erklärt (ohne Schleifen und parallele Kanten)")
    return G


# ==========================================================================
# Frage 1: regulär, vollständig, Clique, Matching
# ==========================================================================

def complete_graph(n: int) -> GraphResult:
    """
    Der vollständige Graph Kₙ: jeder Knoten ist mit jedem anderen verbunden, also (n−1)-regulär mit n·(n−1)/2 Kanten
    (Aufgabe 1 b: Handshaking, Σ g = n·(n−1) = 2·|E|). ``graph`` ist Kₙ mit den Knoten 1, …, n.

    >>> complete_graph(5).value
    10
    """
    n = _int(n, "n", 1, 60)
    G = Graph(list(itertools.combinations(range(1, n + 1), 2)), nodes=list(range(1, n + 1)))
    res = _res(G, f"Vollständiger Graph K{n}", f"{n} Knoten, jeder mit {n - 1} Nachbarn", n * (n - 1) // 2)
    res.steps.append(Step("Grad", "In Kₙ ist jeder Knoten mit allen n−1 anderen verbunden: g(X) = n − 1.", items=[("g(X)", n - 1)], rule="vollständig = (n−1)-regulär"))
    res.steps.append(Step("Kanten", "Handshaking Lemma: Σ g(X) = 2·|E|, also n·(n−1) = 2·|E|.", items=[("|E|", f"{n}·{n - 1} / 2 = {n * (n - 1) // 2}")], rule="Handshaking Lemma"))
    if len(G.edges) != n * (n - 1) // 2:
        raise AssertionError("Kantenzahl weicht ab")                             # nie erwartet
    res.highlights = [("|E|", n * (n - 1) // 2)]
    return res


def regular_graph(n: int, k: int) -> GraphResult:
    """
    Ein k-regulärer Graph mit n Knoten (jeder Knoten hat Grad k): Handshaking Lemma Σ g = n·k = 2·|E|, also |E| = n·k/2 (Aufgabe 1 a).
    Ist n·k ungerade, gibt es keinen solchen Graphen (Lerngerüst 12 b: 3-regulär mit 7 Knoten); ist k ≥ n, auch nicht (höchstens
    n − 1 Nachbarn). Sonst wird ein Beispiel gebaut und nachgeprüft. ``value`` = Kantenzahl (oder ``None``), ``exists``.

    >>> regular_graph(10, 5).value
    25
    >>> regular_graph(7, 3).exists
    False
    """
    n, k = _int(n, "n", 1, 200), _int(k, "k", 0, 200)
    res = _res(None, f"{k}-regulärer Graph mit {n} Knoten")
    res.steps.append(Step("Handshaking", "In einem k-regulären Graphen hat jeder der n Knoten Grad k; die Summe aller Grade ist die doppelte Kantenzahl.",
                          items=[("Σ g", f"{n}·{k} = {n * k}"), ("|E|", f"{n * k} / 2" + (f" = {n * k // 2}" if n * k % 2 == 0 else ""))], rule="Handshaking Lemma"))
    res.exists = False
    if k > n - 1:
        res.summary = f"gibt es nicht: ein Knoten hat höchstens {n - 1} Nachbarn"
        res.steps.append(Step("Existenz", f"Jeder Knoten hat höchstens n − 1 = {n - 1} Nachbarn, k = {k} ist zu gross.", items=[("existiert", "nein")]))
    elif (n * k) % 2:
        res.summary = f"gibt es nicht: n·k = {n * k} ist ungerade, |E| = {n * k}/2 wäre keine ganze Zahl"
        res.steps.append(Step("Existenz", f"|E| muss eine ganze Zahl sein: n·k = {n * k} ist ungerade, also gibt es keinen {k}-regulären Graphen mit {n} Knoten. "
                              "Gleichwertig: die Anzahl Knoten mit ungeradem Grad muss gerade sein.", items=[("existiert", "nein")], rule="Handshaking Lemma"))
    else:
        edges = set()
        for i in range(n):
            for d in range(1, k // 2 + 1):
                edges.add(frozenset((i, (i + d) % n)))
            if k % 2:
                edges.add(frozenset((i, (i + n // 2) % n)))
        G = Graph([tuple(sorted(e)) for e in sorted(edges, key=lambda e: sorted(e))], nodes=list(range(n)))
        if any(G.degree(x) != k for x in G.nodes) or len(G.edges) != n * k // 2:
            raise AssertionError("Beispielgraph ist nicht regulär")              # nie erwartet
        res.graph, res.exists, res.value = G, True, n * k // 2
        res.summary = f"{n * k // 2} Kanten"
        res.steps.append(Step("Existenz", f"n·k ist gerade; ein Beispiel (jeder Knoten i mit den {k // 2} nächsten Nachbarn auf dem Kreis" + (" und dem gegenüberliegenden Knoten" if k % 2 else "") + ") hat überall Grad k.",
                              items=[("existiert", "ja"), ("|E|", n * k // 2)]))
        res.highlights = [("|E|", n * k // 2)]
        return res
    res.value = None
    res.highlights = [("existiert", "nein")]
    return res


class CliqueResult(GraphResult):
    """``number`` (Cliquenzahl), ``clique`` (eine grösste Clique), ``cliques`` (alle grössten), ``maximal`` (alle maximalen)."""
    number = 0
    clique: list = []
    cliques: list = []
    maximal: list = []

    def figure(self, *, dark: bool = False, figsize=None, title=None, **kw):
        from ..grafik.plots import plot_graph
        return plot_graph(self.graph, highlight_nodes=self.clique, highlight_edges=list(itertools.combinations(self.clique, 2)),
                          dark=dark, figsize=figsize, title=title or f"Cliquenzahl {self.number}", **kw)


def clique_number(G) -> CliqueResult:
    """
    Die Cliquenzahl: die Anzahl Knoten einer grössten Clique (Teilmenge von Knoten, die alle paarweise verbunden sind). Alle
    maximalen Cliquen werden mit dem Algorithmus von Bron und Kerbosch bestimmt; die grössten stehen in ``cliques``.

    >>> clique_number("A-B, B-C, C-A, C-D").number
    3
    """
    G = _undirected(G)
    if len(G.nodes) > MAX_CLIQUE_NODES:
        raise ValueError(f"Höchstens {MAX_CLIQUE_NODES} Knoten")
    nb = {x: set(G.n_out(x)) for x in G.nodes}
    found = []

    def bk(r, p, x):
        if not p and not x:
            found.append(sorted(r, key=_key))
            return
        pivot = max(p | x, key=lambda v: len(nb[v] & p))
        for v in sorted(p - nb[pivot], key=_key):
            bk(r | {v}, p & nb[v], x & nb[v])
            p = p - {v}
            x = x | {v}

    bk(set(), set(G.nodes), set())
    found.sort(key=lambda c: (-len(c), [_key(v) for v in c]))
    num = len(found[0]) if found else 0
    best = [c for c in found if len(c) == num]
    res = CliqueResult()
    res.graph, res.number, res.clique, res.cliques, res.maximal, res.value = G, num, (best[0] if best else []), best, found, num
    res.title = f"Cliquenzahl: {num}"
    res.summary = "grösste Clique " + _set(res.clique) if res.clique else "leerer Graph"
    res.steps.append(Step("Definition", "Eine Clique ist eine Teilmenge von Knoten, die alle paarweise durch eine Kante verbunden sind (ein vollständiger Teil des Graphen). "
                          "Die Cliquenzahl ist die Knotenzahl einer grössten Clique.", items=[("V", _set(G.nodes))], rule="Clique"))
    shown = found[:40]
    res.steps.append(Step("Maximale Cliquen", "Cliquen, die sich durch keinen weiteren Knoten vergrössern lassen.",
                          table=Table(["Clique", "Grösse"], [[_set(c), str(len(c))] for c in shown] + ([["…", ""]] if len(found) > len(shown) else [])), rule="Clique"))
    res.steps.append(Step("Cliquenzahl", "Die Grösse der grössten maximalen Clique.", items=[("Cliquenzahl", num), ("grösste Cliquen", _set([_set(c) for c in best]))]))
    for c in best:                                              # Probe
        if any(not G.has_edge(a, b) for a, b in itertools.combinations(c, 2)):
            raise AssertionError("keine Clique")                                 # nie erwartet
    res.highlights = [("Cliquenzahl", num)]
    return res


class MatchingResult(GraphResult):
    """``exists`` (bool), ``matching`` (Liste von Kanten oder None), ``reason`` (Text, wenn es keines gibt), ``hall`` (Knotenmenge
    S ⊂ L mit weniger als |S| Nachbarn in R, wenn bipartit)."""
    exists = False
    matching = None
    reason = ""
    hall = None

    def __bool__(self):
        return self.exists

    def figure(self, *, dark: bool = False, figsize=None, title=None, **kw):
        from ..grafik.plots import plot_graph
        return plot_graph(self.graph, highlight_edges=self.matching or [], dark=dark, figsize=figsize, title=title or "Perfektes Matching",
                          layout=kw.pop("layout", "bipartite" if getattr(self, "parts", None) else "circle"), parts=getattr(self, "parts", None), **kw)


def _find_perfect(G: Graph):
    """Paarung aller Knoten durch Rückverfolgung: (Liste von Kanten | None)."""
    nb = {x: [y for y in G.n_out(x) if y != x] for x in G.nodes}
    steps = [0]
    match: dict = {}

    def rec():
        free = [v for v in G.nodes if v not in match]
        if not free:
            return True
        v = min(free, key=lambda u: (sum(1 for w in nb[u] if w not in match), _key(u)))
        for w in nb[v]:
            if w in match:
                continue
            steps[0] += 1
            if steps[0] > 2_000_000:
                raise ValueError("Die Suche wird zu gross")
            match[v], match[w] = w, v
            if rec():
                return True
            del match[v], match[w]
        return False

    if not rec():
        return None
    out = []
    for v in G.nodes:
        if v in match and _key(v) <= _key(match[v]) and (v, match[v]) not in out:
            out.append((v, match[v]))
    return out


def _bipartition(G: Graph):
    color: dict = {}
    parent: dict = {}
    for s in G.nodes:
        if s in color:
            continue
        color[s] = 0
        parent[s] = None
        queue = [s]
        for x in queue:
            for y in G.n_out(x):
                if y not in color:
                    color[y], parent[y] = 1 - color[x], x
                    queue.append(y)
                elif color[y] == color[x]:
                    def up(v):
                        out = [v]
                        while parent[out[-1]] is not None:
                            out.append(parent[out[-1]])
                        return out
                    a, b = up(x), up(y)
                    common = next(v for v in a if v in b)
                    cyc = a[:a.index(common) + 1] + b[:b.index(common)][::-1]
                    return None, cyc
    return ([v for v in G.nodes if color[v] == 0], [v for v in G.nodes if color[v] == 1]), None


def perfect_matching(G, parts=None) -> MatchingResult:
    """
    Ein perfektes Matching (Paarung aller Knoten): eine Teilmenge von Kanten, mit der der Graph 1-regulär ist. Ohne Lösung nennt
    ``reason`` den Grund: ungerade Knotenzahl, ungleich grosse Seiten L und R (bipartit) oder eine Knotenmenge S ⊂ L, die weniger
    Nachbarn hat als sie selbst gross ist (``hall``); sonst sind alle Paarungen durchprobiert. ``parts`` = (L, R) nur fürs Zeichnen.

    >>> perfect_matching("A-B, B-C, C-D").exists
    True
    """
    G = _undirected(G)
    if len(G.nodes) > MAX_MATCH_NODES:
        raise ValueError(f"Höchstens {MAX_MATCH_NODES} Knoten")
    res = MatchingResult()
    res.graph, res.parts = G, parts
    res.title = "Perfektes Matching"
    res.steps.append(Step("Definition", "Ein perfektes Matching ist eine Teilmenge der Kanten, mit der der Graph 1-regulär ist: jeder Knoten liegt in genau einer gewählten Kante.",
                          items=[("V", _set(G.nodes)), ("E", "{" + ", ".join(_edge_text(False, e) for e in G.edges) + "}")], rule="perfektes Matching"))
    n = len(G.nodes)
    if n % 2:
        res.reason = "ungerade Anzahl Knoten: ein Knoten bliebe ohne Partner"
    else:
        m = _find_perfect(G)
        if m is not None:
            if sorted(v for e in m for v in e) != sorted(G.nodes, key=_key) and sorted(map(str, (v for e in m for v in e))) != sorted(map(str, G.nodes)):
                raise AssertionError("Matching deckt nicht alle Knoten")           # nie erwartet
            res.exists, res.matching, res.value = True, m, m
            res.summary = "Matching: " + ", ".join(_edge_text(False, e) for e in m)
            res.steps.append(Step("Paarung", "Jeder Knoten bekommt genau einen Partner; der Teilgraph aus diesen Kanten ist 1-regulär.",
                                  items=[("Matching", "{" + ", ".join(_edge_text(False, e) for e in m) + "}"), ("|Matching|", f"{len(m)} = |V|/2")], rule="perfektes Matching"))
            res.highlights = [("perfektes Matching", "ja")]
            return res
        res.reason = "keine Paarung aller Knoten gelingt"
    bip, _cyc = _bipartition(G)
    res.exists, res.matching, res.value = False, None, None
    if bip is not None and n % 2 == 0 and len(bip[0]) <= MAX_HALL:
        L, R = bip
        for size in range(1, len(L) + 1):
            hit = next((S for S in itertools.combinations(L, size) if len({y for x in S for y in G.n_out(x)}) < len(S)), None)
            if hit:
                nbrs = sorted({y for x in hit for y in G.n_out(x)}, key=_key)
                res.hall = list(hit)
                res.reason = f"die {len(hit)} Knoten {_set(hit)} haben zusammen nur {len(nbrs)} Nachbarn {_set(nbrs)}"
                break
        if res.hall is None and len(L) != len(R):
            res.reason = f"die Seiten sind verschieden gross (|L| = {len(L)}, |R| = {len(R)})"
    res.summary = "es gibt kein perfektes Matching: " + res.reason
    res.steps.append(Step("Kein Matching", res.reason + ".", items=[("perfektes Matching", "nein")], rule="perfektes Matching"))
    res.highlights = [("perfektes Matching", "nein")]
    return res


def assignment(options) -> MatchingResult:
    """
    Aufgaben auf Personen verteilen, so dass jede Person genau eine Aufgabe löst und jede Aufgabe genau eine Person bekommt
    (Aufgabe 4, Lerngerüst 12 d): ``options`` bildet jede Person auf ihre möglichen Aufgaben ab. Modell: bipartiter Graph L = Personen,
    R = Aufgaben, Kante bei »kann übernehmen«; gesucht ist ein perfektes Matching. ``assignment`` (Wörterbuch) in ``value``.

    >>> assignment({"A": [1, 2], "B": [1]}).value
    {'A': 2, 'B': 1}
    """
    if not isinstance(options, dict) or not options:
        raise ValueError("options ist ein Wörterbuch Person → Liste der möglichen Aufgaben")
    people = list(options)
    tasks = sorted({t for ts in options.values() for t in ts}, key=_key)
    pset = {str(p) for p in people}
    pn = {p: str(p) for p in people}
    tn = {t: (str(t) if str(t) not in pset else f"Aufgabe {t}") for t in tasks}
    G = Graph([(pn[p], tn[t]) for p in people for t in options[p]], nodes=[pn[p] for p in people] + [tn[t] for t in tasks])
    res = perfect_matching(G, parts=([pn[p] for p in people], [tn[t] for t in tasks]))
    res.title = "Aufgaben verteilen: perfektes Matching im bipartiten Graphen"
    res.steps.insert(0, Step("Modell", "Knoten links: Personen (L), rechts: Aufgaben (R); eine Kante verbindet eine Person mit jeder Aufgabe, die sie übernehmen kann. "
                             "Jede Person genau eine Aufgabe und jede Aufgabe genau eine Person heisst: perfektes Matching.",
                             table=Table(["Person", "kann übernehmen"], [[str(p), ", ".join(map(str, options[p]))] for p in people]), rule="bipartiter Graph"))
    res.possible = res.exists
    res.assignment = res.value = None
    if res.exists:
        back = {tn[t]: t for t in tasks}
        mp = {}
        for a, b in res.matching:
            person, task = (a, b) if a in pset else (b, a)
            mp[person] = back[task]
        res.assignment = res.value = {p: mp[pn[p]] for p in people}
        res.summary = "möglich: " + ", ".join(f"{p} → {t}" for p, t in res.assignment.items())
    return res


def count_matchings(n: int, k: int) -> GraphResult:
    """
    Wie viele verschiedene Matchings mit k Kanten gibt es im vollständigen Graphen Kₙ (Aufgabe 5, optional)? Die 2k Knoten der
    Kanten wählen: C(n, 2k); sie in k ungeordnete Paare zerlegen: (2k)! / (2ᵏ·k!) = 1·3·5·…·(2k−1). Zusammen n! / (2ᵏ·k!·(n−2k)!).
    Für n ≤ 8 wird zur Probe aufgezählt.

    >>> count_matchings(4, 2).value
    3
    """
    n, k = _int(n, "n", 0, 500), _int(k, "k", 0, 500)
    if 2 * k > n:
        val = 0
    else:
        val = math.factorial(n) // (2 ** k * math.factorial(k) * math.factorial(n - 2 * k))
    res = _res(None, f"Matchings mit {k} Kanten in K{n}", f"{val}", val)
    res.steps.append(Step("Knoten wählen", f"Die {2 * k} Knoten, die im Matching vorkommen: C({n}, {2 * k}).", items=[(f"C({n}, {2 * k})", math.comb(n, 2 * k) if 2 * k <= n else 0)], rule="Kombinationen"))
    res.steps.append(Step("Paare bilden", f"Diese {2 * k} Knoten in {k} Paare zerlegen: (2k)! / (2ᵏ·k!) (die Reihenfolge der Paare und innerhalb der Paare zählt nicht).",
                          items=[("Zerlegungen", math.factorial(2 * k) // (2 ** k * math.factorial(k)))], rule="Permutationen mit Wiederholung"))
    res.steps.append(Step("Produkt", "n! / (2ᵏ·k!·(n−2k)!)", items=[("Anzahl", val)], rule="Produktregel"))
    if n <= 8:
        def rec(vs, left):
            if left == 0:
                return 1
            if not vs:
                return 0
            v, rest = vs[0], vs[1:]
            return rec(rest, left) + sum(rec(rest[:i] + rest[i + 1:], left - 1) for i in range(len(rest)))
        if rec(list(range(n)), k) != val:
            raise AssertionError("Aufzählung weicht ab")                         # nie erwartet
        res.steps.append(Step("Probe", f"Alle Matchings in K{n} aufgezählt: gleiches Ergebnis."))
    res.highlights = [("Matchings", val)]
    return res


# ==========================================================================
# Frage 2: bipartit
# ==========================================================================

class BipartiteResult(GraphResult):
    """``bipartite`` (bool), ``L``, ``R`` (Partition oder None), ``odd_cycle`` (Kreis ungerader Länge, wenn nicht bipartit)."""
    bipartite = False
    L = None
    R = None
    odd_cycle = None

    def __bool__(self):
        return self.bipartite

    def figure(self, *, dark: bool = False, figsize=None, title=None, **kw):
        from ..grafik.plots import plot_graph
        if self.bipartite:
            return plot_graph(self.graph, layout="bipartite", parts=(self.L, self.R), dark=dark, figsize=figsize, title=title or "Bipartiter Graph", **kw)
        cyc = self.odd_cycle or []
        return plot_graph(self.graph, highlight_nodes=cyc, highlight_edges=list(zip(cyc, cyc[1:] + cyc[:1])), dark=dark, figsize=figsize,
                          title=title or "Nicht bipartit: Kreis ungerader Länge", **kw)


def bipartite_check(G) -> BipartiteResult:
    """
    Ist der Graph bipartit (V = L ∪ R, Kanten nur zwischen L und R, Definition auf Seite 4)? Die Knoten werden abwechselnd
    gefärbt (Nachbarn immer die andere Seite); ein Widerspruch ist ein Kreis ungerader Länge. Das ist der Grund: ein Graph ist genau
    dann bipartit, wenn er keinen Kreis ungerader Länge enthält.

    >>> bipartite_check("A-B, B-C, C-D, D-A").bipartite
    True
    >>> bipartite_check("A-B, B-C, C-A").bipartite
    False
    """
    G = _undirected(G)
    part, cyc = _bipartition(G)
    res = BipartiteResult()
    res.graph, res.bipartite = G, part is not None
    res.title = "Bipartit?"
    res.steps.append(Step("Idee", "Einen Knoten links (L) setzen, alle seine Nachbarn rechts (R), deren Nachbarn wieder links, usw. Stösst man auf eine Kante innerhalb einer Seite, ist der Graph nicht bipartit.",
                          items=[("V", _set(G.nodes))], rule="bipartiter Graph"))
    if part is not None:
        res.L, res.R = part
        res.value = (res.L, res.R)
        res.summary = f"bipartit: L = {_set(res.L)}, R = {_set(res.R)}"
        res.steps.append(Step("Partition", "Alle Kanten verbinden einen Knoten aus L mit einem aus R.", items=[("L", _set(res.L)), ("R", _set(res.R))], rule="bipartiter Graph"))
        if any((a in res.L) == (b in res.L) for a, b in G.edges):
            raise AssertionError("Kante innerhalb einer Seite")                  # nie erwartet
        res.highlights = [("bipartit", "ja")]
    else:
        res.odd_cycle = cyc
        res.summary = f"nicht bipartit: Kreis ungerader Länge {len(cyc)}"
        res.steps.append(Step("Widerspruch", f"Zwei benachbarte Knoten müssten auf derselben Seite stehen. Der Kreis {' – '.join(map(str, cyc))} – {cyc[0]} hat die ungerade Länge {len(cyc)}: "
                              "entlang einer Kante wechselt die Seite, nach ungerade vielen Kanten stünde man auf der falschen.", items=[("Kreis", " – ".join(map(str, cyc + [cyc[0]]))), ("Länge", len(cyc))], rule="Kreis ungerader Länge"))
        if len(cyc) % 2 == 0:
            raise AssertionError("Kreis gerade")                                 # nie erwartet
        res.highlights = [("bipartit", "nein")]
    return res


def complete_bipartite(n: int, m: int) -> BipartiteResult:
    """
    Der vollständige bipartite Graph K_{n,m}: alle n Knoten in L sind mit allen m Knoten in R verbunden, also n·m Kanten (Aufgabe 8);
    Knotengrade n bzw. m. Knoten heissen L1, …, Ln und R1, …, Rm.

    >>> complete_bipartite(3, 3).value
    9
    """
    n, m = _int(n, "n", 1, 60), _int(m, "m", 1, 60)
    L, R = [f"L{i}" for i in range(1, n + 1)], [f"R{j}" for j in range(1, m + 1)]
    G = Graph([(a, b) for a in L for b in R], nodes=L + R)
    res = BipartiteResult()
    res.graph, res.bipartite, res.L, res.R, res.value = G, True, L, R, n * m
    res.title = f"Vollständiger bipartiter Graph K{n},{m}"
    res.summary = f"{n + m} Knoten, {n * m} Kanten"
    res.steps.append(Step("Kanten", f"Jeder der {n} Knoten in L ist mit jedem der {m} Knoten in R verbunden: Produktregel.", items=[("|E|", f"{n}·{m} = {n * m}")], rule="Produktregel"))
    res.steps.append(Step("Grade", "Knoten in L haben Grad m, Knoten in R Grad n; die Summe der Grade in L und die in R ist je |E|.",
                          items=[("g(L-Knoten)", m), ("g(R-Knoten)", n), ("Σ g in L", n * m), ("Σ g in R", m * n)], rule="Handshaking Lemma"))
    res.highlights = [("|E|", n * m)]
    return res


def max_bipartite_edges(n: int) -> GraphResult:
    """
    Wie viele Kanten kann ein vollständiger bipartiter Graph mit insgesamt n Knoten höchstens haben (Aufgabe 8)? Mit |L| = a und
    |R| = n − a hat K_{a,n−a} genau a·(n−a) Kanten; das ist am grössten bei möglichst gleichen Seiten: ⌊n²/4⌋.

    >>> max_bipartite_edges(7).value
    12
    """
    n = _int(n, "n", 2, 10_000)
    rows = [(a, a * (n - a)) for a in range(1, n // 2 + 1)]
    best = max(e for _, e in rows)
    if best != n * n // 4:
        raise AssertionError("Formel weicht ab")                                 # nie erwartet
    res = _res(None, f"Grösste Kantenzahl von K_a,b mit {n} Knoten", f"⌊{n}²/4⌋ = {best}", best)
    res.steps.append(Step("Ansatz", "|L| = a, |R| = n − a, also a·(n − a) Kanten. Symmetrisch in a ↔ n − a, darum a ≤ n/2.", rule="Produktregel"))
    shown = rows if len(rows) <= 20 else rows[:5] + rows[-5:]
    res.steps.append(Step("Werte", "a·(n−a) wächst bis a = n/2.", table=Table(["a", "n − a", "Kanten"], [[str(a), str(n - a), str(e)] for a, e in shown])))
    res.steps.append(Step("Maximum", "a·(n−a) = n²/4 − (a − n/2)²: am grössten bei a = ⌊n/2⌋ (gerade n: n²/4, ungerade n: (n²−1)/4 = ⌊n²/4⌋).", items=[("max", best)]))
    res.highlights = [("max |E|", best)]
    return res


# ==========================================================================
# Frage 3: planar
# ==========================================================================

def euler_formula(V=None, E=None, F=None) -> GraphResult:
    """
    Das Theorem von Euler für zusammenhängende planare Graphen: |V| − |E| + |F| = 2 (|F| zählt die äussere Fläche mit). Genau eine der
    drei Grössen darf fehlen und wird berechnet; sind alle drei gegeben, wird die Formel geprüft.

    >>> euler_formula(V=8, E=11).value
    5
    """
    given = {k: v for k, v in (("V", V), ("E", E), ("F", F)) if v is not None}
    for k, v in given.items():
        _int(v, k, 0, 10 ** 9)
    if len(given) < 2:
        raise ValueError("Mindestens zwei der drei Grössen V, E, F angeben")
    if len(given) == 3:
        holds = given["V"] - given["E"] + given["F"] == 2
        res = _res(None, "Theorem von Euler prüfen", "gilt" if holds else "gilt nicht", holds)
        res.steps.append(Step("Einsetzen", "|V| − |E| + |F| = 2", items=[("|V| − |E| + |F|", f"{given['V']} − {given['E']} + {given['F']} = {given['V'] - given['E'] + given['F']}")], rule="Theorem von Euler"))
        return res
    missing = next(k for k in "VEF" if k not in given)
    v, e, f = given.get("V"), given.get("E"), given.get("F")
    val = {"V": lambda: 2 + e - f, "E": lambda: v + f - 2, "F": lambda: 2 - v + e}[missing]()
    name = {"V": "Knoten", "E": "Kanten", "F": "Flächen"}[missing]
    res = _res(None, f"Theorem von Euler: |{missing}| gesucht", f"|{missing}| = {val} ({name})", val)
    res.steps.append(Step("Theorem", "In jedem zusammenhängenden planaren Graphen gilt |V| − |E| + |F| = 2.", rule="Theorem von Euler"))
    res.steps.append(Step("Auflösen", {"V": "|V| = 2 + |E| − |F|", "E": "|E| = |V| + |F| − 2", "F": "|F| = 2 − |V| + |E|"}[missing],
                          items=[(f"|{missing}|", {"V": f"2 + {e} − {f}", "E": f"{v} + {f} − 2", "F": f"2 − {v} + {e}"}[missing] + f" = {val}")], rule="Theorem von Euler"))
    if val < 0:
        res.warnings.append("Negatives Ergebnis: mit diesen Angaben gibt es keinen solchen Graphen.")
    if missing == "F" and val >= 1:
        res.steps.append(Step("Weiden", "Die äussere (unbeschränkte) Fläche zählt mit; die beschränkten Flächen (z. B. umzäunte Weiden) sind |F| − 1.", items=[("beschränkte Flächen", val - 1)]))
    res.highlights = [(f"|{missing}|", val)]
    return res


def planar_bounds(V=None, E=None, triangle_free: bool = False) -> GraphResult:
    """
    Die Schranken für zusammenhängende planare Graphen (Aufgabe 10): (a) jede Fläche wird von mindestens 3 Kanten begrenzt und jede
    Kante grenzt an höchstens 2 Flächen, also 2·|E| ⩾ 3·|F|; (b) mit Euler folgt |E| ⩽ 3·|V| − 6; (c) mit dem Handshaking Lemma ist der
    mittlere Grad 2·|E|/|V| ⩽ 6 − 12/|V| < 6. Ohne Dreiecke (z. B. bipartit) grenzen mindestens 4 Kanten an eine Fläche: |E| ⩽ 2·|V| − 4
    (das ist der Beweis zu Aufgabe 11). Mit ``V`` (und ``E``) wird die Schranke für diesen Graphen ausgerechnet.

    >>> planar_bounds(V=6, E=9, triangle_free=True).value["erfuellt"]
    False
    """
    k = 4 if triangle_free else 3
    res = _res(None, "Schranken für planare Graphen" + (" ohne Dreiecke" if triangle_free else ""))
    res.steps.append(Step("a) Flächen und Kanten", f"Jede Fläche wird von mindestens {k} Kanten begrenzt (bei einem zusammenhängenden Graphen mit mehr als einer Kante"
                          + (", ohne Dreiecke ist jeder Kreis mindestens 4 lang" if triangle_free else "") + f"); jede Kante grenzt an höchstens 2 Flächen. Zählt man die Paare (Kante, Fläche), gilt 2·|E| ⩾ {k}·|F|.",
                          items=[("Ungleichung", f"2·|E| ⩾ {k}·|F|")], rule="Flächen zählen"))
    res.steps.append(Step("b) Mit Euler", f"|F| = 2 − |V| + |E| einsetzen: 2·|E| ⩾ {k}·(2 − |V| + |E|), also {k - 2}·|E| ⩽ {k}·|V| − {2 * k}.",
                          items=[("Schranke", "|E| ⩽ 3·|V| − 6" if k == 3 else "|E| ⩽ 2·|V| − 4")], rule="Theorem von Euler"))
    if k == 3:
        res.steps.append(Step("c) Durchschnittsgrad", "Handshaking: Σ g = 2·|E| ⩽ 6·|V| − 12, also Ø g = 2·|E|/|V| ⩽ 6 − 12/|V| < 6: ein planarer Graph hat Knoten mit höchstens 5 Nachbarn.",
                              items=[("Ø g", "< 6")], rule="Handshaking Lemma"))
    val = {"schranke": "3·|V| − 6" if k == 3 else "2·|V| − 4"}
    if V is not None:
        v = _int(V, "V", 1, 10 ** 9)
        bound = 3 * v - 6 if k == 3 else 2 * v - 4
        val["max_kanten"] = bound
        res.steps.append(Step("Für diesen Graphen", f"Mit |V| = {v}: höchstens {bound} Kanten.", items=[("max |E|", bound)]))
        if E is not None:
            e = _int(E, "E", 0, 10 ** 9)
            ok = v < 3 or e <= bound
            val["erfuellt"] = ok
            res.steps.append(Step("Vergleich", f"|E| = {e} {'⩽' if ok else '>'} {bound}: " + ("die Schranke ist eingehalten (das beweist noch nicht, dass der Graph planar ist)." if ok else "die Schranke ist verletzt, der Graph kann nicht planar sein."),
                                  items=[("planar möglich", "ja" if ok else "nein")]))
    res.value = val
    return res


def _blocks(G: Graph):
    """Zweifach zusammenhängende Blöcke als Kantenlisten (Tarjan, iterativ)."""
    nb = {x: G.n_out(x) for x in G.nodes}
    disc, low, blocks, stack = {}, {}, [], []
    t = [0]
    for root in G.nodes:
        if root in disc:
            continue
        disc[root] = low[root] = t[0]
        t[0] += 1
        work = [(root, None, iter(nb[root]))]
        while work:
            v, par, it = work[-1]
            adv = False
            for w in it:
                if w == par:
                    continue
                if w not in disc:
                    disc[w] = low[w] = t[0]
                    t[0] += 1
                    stack.append((v, w))
                    work.append((w, v, iter(nb[w])))
                    adv = True
                    break
                if disc[w] < disc[v]:
                    stack.append((v, w))
                    low[v] = min(low[v], disc[w])
            if adv:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
                if low[v] >= disc[u]:
                    comp = []
                    while True:
                        e = stack.pop()
                        comp.append(e)
                        if e == (u, v):
                            break
                    blocks.append(comp)
    return blocks


def _embeds(edges: list) -> bool:
    """Verfahren von Demoucron, Malgrange und Pertuiset für einen zweifach zusammenhängenden Block."""
    adj: dict = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    if len(edges) <= 2 or len(adj) <= 2:
        return True
    # ein Kreis
    start = next(iter(adj))
    parent = {start: None}
    stack = [start]
    cyc = None
    while stack and cyc is None:
        x = stack.pop()
        for y in sorted(adj[x], key=str):
            if y == parent[x]:
                continue
            if y in parent:
                a, b = [x], [y]
                while parent[a[-1]] is not None:
                    a.append(parent[a[-1]])
                while parent[b[-1]] is not None:
                    b.append(parent[b[-1]])
                common = next(v for v in a if v in b)
                cyc = a[:a.index(common) + 1] + b[:b.index(common)][::-1]
                break
            parent[y] = x
            stack.append(y)
    emb_v = set(cyc)
    emb_e = {frozenset(e) for e in zip(cyc, cyc[1:] + cyc[:1])}
    faces = [list(cyc), list(cyc[::-1])]
    all_e = {frozenset(e) for e in edges}
    while emb_e != all_e:
        frags = []
        for e in all_e - emb_e:
            a, b = tuple(e)
            if a in emb_v and b in emb_v:
                frags.append(({a, b}, None, [a, b]))
        rest = set(adj) - emb_v
        seen = set()
        for s in sorted(rest, key=str):
            if s in seen:
                continue
            comp, st = set(), [s]
            seen.add(s)
            while st:
                x = st.pop()
                comp.add(x)
                for y in adj[x]:
                    if y in rest and y not in seen:
                        seen.add(y)
                        st.append(y)
            att = {y for x in comp for y in adj[x] if y in emb_v}
            frags.append((att, comp, None))
        best = None
        for att, comp, path in frags:
            adm = [i for i, f in enumerate(faces) if att <= set(f)]
            if not adm:
                return False
            if best is None or len(adm) < len(best[3]):
                best = (att, comp, path, adm)
        att, comp, path, adm = best
        if path is None:
            a = sorted(att, key=str)[0]
            prev = {}
            queue = [y for y in adj[a] if y in comp]
            for y in queue:
                prev[y] = a
            found = None
            for x in queue:
                hit = next((b for b in sorted(adj[x], key=str) if b in att and b != a), None)
                if hit is not None:
                    found = (x, hit)
                    break
                for y in adj[x]:
                    if y in comp and y not in prev:
                        prev[y] = x
                        queue.append(y)
            x, b = found
            mid = [x]
            while prev[mid[-1]] != a:
                mid.append(prev[mid[-1]])
            path = [a] + mid[::-1] + [b]
        i = adm[0]
        f = faces.pop(i)
        u, v = path[0], path[-1]
        g = f[f.index(u):] + f[:f.index(u)]
        j = g.index(v)
        inner = path[1:-1]
        faces.append(g[:j + 1] + inner[::-1])
        faces.append(g[j:] + [u] + inner)
        emb_v |= set(path)
        emb_e |= {frozenset(p) for p in zip(path, path[1:])}
    return True


class PlanarResult(GraphResult):
    """``planar`` (bool), ``connected``, ``faces`` (Anzahl Flächen nach Euler, wenn planar und zusammenhängend), ``reason`` (Text)."""
    planar = False
    connected = False
    faces = None
    reason = ""

    def __bool__(self):
        return self.planar


def _has_triangle(G: Graph) -> bool:
    nb = {x: set(G.n_out(x)) for x in G.nodes}
    return any(nb[a] & nb[b] for a, b in G.edges)


def planar_check(G) -> PlanarResult:
    """
    Ist der Graph planar (kann er ohne Kantenkreuzung gezeichnet werden)? Rechenweg: Zusammenhang, die Kantenschranke
    |E| ⩽ 3·|V| − 6 (ohne Dreiecke |E| ⩽ 2·|V| − 4), danach eine Einbettung ohne Kreuzung (Demoucron-Malgrange-Pertuiset). Planar und
    zusammenhängend: die Flächenzahl folgt aus Euler, |F| = 2 − |V| + |E|.

    >>> planar_check(complete_graph(4).graph).planar
    True
    >>> planar_check(complete_graph(5).graph).planar
    False
    """
    G = _undirected(G)
    if len(G.edges) > MAX_PLANAR_EDGES:
        raise ValueError(f"Höchstens {MAX_PLANAR_EDGES} Kanten")
    v, e = len(G.nodes), len(G.edges)
    comps = G.components()
    res = PlanarResult()
    res.graph, res.connected = G, len(comps) == 1
    res.title = "Planar?"
    res.steps.append(Step("Graph", "Planar heisst: isomorph zu einem Graphen, bei dem sich alle Kanten nicht schneiden.", items=[("|V|", v), ("|E|", e)], rule="planarer Graph"))
    res.steps.append(Step("Zusammenhang", "Das Theorem von Euler gilt für zusammenhängende Graphen.", items=[("Komponenten", len(comps)), ("zusammenhängend", "ja" if res.connected else "nein")]))
    tri = _has_triangle(G)
    bound = 3 * v - 6 if tri or v < 3 else 2 * v - 4
    if v >= 3:
        res.steps.append(Step("Kantenschranke", ("|E| ⩽ 3·|V| − 6" if tri else "Der Graph hat kein Dreieck, jede Fläche braucht mindestens 4 Kanten: |E| ⩽ 2·|V| − 4")
                              + f" = {bound}; hier |E| = {e}.", items=[("max |E|", bound), ("|E|", e)], rule="Theorem von Euler"))
    if v >= 3 and e > bound:
        res.reason = f"die Kantenschranke ist verletzt (|E| = {e} > {bound}): es hätte zu viele Kanten für eine kreuzungsfreie Zeichnung"
        res.planar = False
    else:
        res.planar = all(_embeds([tuple(x) for x in blk]) for blk in _blocks(G))
        if res.planar:
            res.reason = "es gibt eine Einbettung ohne Kreuzung" if e else "keine Kanten"
        else:
            res.reason = "die Kantenschranke genügt, aber keine Einbettung gelingt: an einer Stelle passt ein Kantenzug in keine Fläche (der Graph enthält eine Unterteilung von K₅ oder K₃,₃, Satz von Kuratowski)"
        res.steps.append(Step("Einbettung", "Einen Kreis zeichnen, dann jeden weiteren Kantenzug in eine Fläche legen, in der alle seine Anschlussknoten liegen (Verfahren von Demoucron, Malgrange und Pertuiset).",
                              items=[("kreuzungsfrei zeichenbar", "ja" if res.planar else "nein")]))
    if res.planar and res.connected:
        res.faces = 2 - v + e
        res.steps.append(Step("Flächen", "Planar und zusammenhängend: |V| − |E| + |F| = 2, also |F| = 2 − |V| + |E|.", items=[("|F|", f"2 − {v} + {e} = {res.faces}")], rule="Theorem von Euler"))
    res.value = res.planar
    res.summary = ("planar: " if res.planar else "nicht planar: ") + res.reason
    res.steps.append(Step("Ergebnis", res.reason + ".", items=[("planar", "ja" if res.planar else "nein")]))
    res.highlights = [("planar", "ja" if res.planar else "nein")] + ([("|F|", res.faces)] if res.faces is not None else [])
    return res


# ==========================================================================
# Frage 4: Bäume
# ==========================================================================

class TreeResult(GraphResult):
    """``is_tree`` (bool), ``connected``, ``acyclic``, ``cycle`` (ein Kreis, wenn vorhanden), ``components``."""
    is_tree = False
    connected = False
    acyclic = False
    cycle = None
    components: list = []

    def __bool__(self):
        return self.is_tree


def _find_cycle(G: Graph):
    parent: dict = {}
    for s in G.nodes:
        if s in parent:
            continue
        parent[s] = None
        stack = [s]
        while stack:
            x = stack.pop()
            for y in G.n_out(x):
                if y == parent[x]:
                    continue
                if y in parent:
                    a, b = [x], [y]
                    while parent[a[-1]] is not None:
                        a.append(parent[a[-1]])
                    while parent[b[-1]] is not None:
                        b.append(parent[b[-1]])
                    common = next(u for u in a if u in b)
                    return a[:a.index(common) + 1] + b[:b.index(common)][::-1]
                parent[y] = x
                stack.append(y)
    return None


def tree_check(G) -> TreeResult:
    """
    Ist der Graph ein Baum (einfach, ungerichtet, zusammenhängend und ohne Kreis)? Gilt eines von beiden nicht, nennt der Rechenweg die
    Komponenten oder einen Kreis. Probe: ein Baum mit n Knoten hat n − 1 Kanten.

    >>> tree_check("A-B, B-C, B-D").is_tree
    True
    """
    G = _undirected(G)
    comps = G.components()
    cyc = _find_cycle(G)
    res = TreeResult()
    res.graph, res.components, res.connected, res.acyclic, res.cycle = G, comps, len(comps) == 1, cyc is None, cyc
    res.is_tree = res.connected and res.acyclic
    v, e = len(G.nodes), len(G.edges)
    res.title = "Baum?"
    res.steps.append(Step("Definition", "Ein einfacher ungerichteter Graph heisst Baum, wenn er zusammenhängend ist und keine Kreise enthält.", items=[("|V|", v), ("|E|", e)], rule="Baum"))
    res.steps.append(Step("Zusammenhängend?", "Alle Knoten über Kantenfolgen verbunden?", items=[("Komponenten", " | ".join(_set(c) for c in comps)), ("zusammenhängend", "ja" if res.connected else "nein")], rule="Baum"))
    res.steps.append(Step("Kreisfrei?", "Gibt es eine Kantenfolge, die zu einem Knoten zurückführt?", items=[("Kreis", " – ".join(map(str, cyc + [cyc[0]])) if cyc else "keiner"), ("kreisfrei", "ja" if res.acyclic else "nein")], rule="Baum"))
    probe = (e == v - 1)
    res.steps.append(Step("Probe", "Ein Baum mit n Knoten hat n − 1 Kanten; umgekehrt genügt bei einem zusammenhängenden Graphen |E| = |V| − 1 für »Baum«.", items=[("|E| = |V| − 1", f"{e} = {v - 1}: " + ("ja" if probe else "nein"))]))
    if res.is_tree != (res.connected and probe):
        raise AssertionError("Baumkriterien widersprechen sich")                 # nie erwartet
    res.value = res.is_tree
    res.summary = "Baum" if res.is_tree else ("kein Baum: " + ("nicht zusammenhängend" if not res.connected else "enthält einen Kreis"))
    res.steps.append(Step("Ergebnis", res.summary + ".", items=[("Baum", "ja" if res.is_tree else "nein")]))
    res.highlights = [("Baum", "ja" if res.is_tree else "nein")]
    return res


class TreeStructure(GraphResult):
    """``root``, ``parent`` (Knoten → Elternknoten), ``children``, ``siblings``, ``depth`` (Knoten → Tiefe), ``inner``, ``leaves``, ``height``."""
    root = None
    parent: dict = {}
    children: dict = {}
    siblings: dict = {}
    depth: dict = {}
    inner: list = []
    leaves: list = []
    height = 0

    def figure(self, *, dark: bool = False, figsize=None, title=None, **kw):
        from ..grafik.plots import plot_graph
        return plot_graph(self.graph, layout="tree", root=self.root, highlight_nodes=[self.root], dark=dark, figsize=figsize,
                          title=title or f"Baum mit Wurzel {self.root}", **kw)


def tree_structure(G, root) -> TreeStructure:
    """
    Wurzel, Elternknoten, Kindknoten, Geschwisterknoten, innere Knoten, Blattknoten und Tiefe (Anzahl Kanten ab der Wurzel) eines
    Baums. Jeder Knoten kann Wurzel sein. Innere Knoten haben mindestens ein Kind (die Wurzel gehört dazu), Blattknoten keines.

    >>> tree_structure("A-B, A-C, C-D", "A").depth["D"]
    2
    """
    G = _undirected(G)
    chk = tree_check(G)
    if not chk.is_tree:
        raise ValueError("Das ist kein Baum: " + chk.summary)
    if root not in G.nodes:
        raise ValueError(f"Die Wurzel {root} gehört nicht zum Graphen")
    parent, depth, order = {root: None}, {root: 0}, [root]
    for x in order:
        for y in G.n_out(x):
            if y not in parent:
                parent[y], depth[y] = x, depth[x] + 1
                order.append(y)
    children = {x: [y for y in G.n_out(x) if parent.get(y) == x] for x in G.nodes}
    siblings = {x: ([y for y in children[parent[x]] if y != x] if parent[x] is not None else []) for x in G.nodes}
    inner = [x for x in G.nodes if children[x]]
    leaves = [x for x in G.nodes if not children[x]]
    res = TreeStructure()
    res.graph, res.root, res.parent, res.children, res.siblings, res.depth, res.inner, res.leaves = G, root, parent, children, siblings, depth, inner, leaves
    res.height = max(depth.values())
    res.title = f"Baum mit Wurzelknoten {root}"
    res.summary = f"innere Knoten {_set(inner)}, Blätter {_set(leaves)}, Tiefe {res.height}"
    res.value = {"inner": inner, "leaves": leaves, "depth": depth, "parent": parent, "children": children}
    res.steps.append(Step("Wurzel", "Der gewählte Knoten ist die Wurzel; von ihr aus zählt die Tiefe (Anzahl Kanten bis zum Knoten).", items=[("Wurzel", root)], rule="Wurzelknoten"))
    res.steps.append(Step("Eltern, Kinder, Geschwister", "Der Elternknoten liegt einen Schritt näher an der Wurzel; die Nachbarn weiter weg sind die Kindknoten; Kinder desselben Elternknotens sind Geschwister.",
                          table=Table(["Knoten", "Tiefe", "Elternknoten", "Kindknoten", "Geschwisterknoten"],
                                      [[str(x), str(depth[x]), str(parent[x]) if parent[x] is not None else "–", _set(children[x]), _set(siblings[x])] for x in G.nodes]), rule="Baum"))
    res.steps.append(Step("Innere Knoten und Blätter", "Innere Knoten haben Kinder, Blattknoten nicht.", items=[("innere Knoten", _set(inner)), ("Blattknoten", _set(leaves))], rule="Baum"))
    res.highlights = [("innere Knoten", _set(inner)), ("Blattknoten", _set(leaves))]
    return res


def tree_edge_count(n: int) -> GraphResult:
    """
    Ein Baum mit n Knoten hat n − 1 Kanten (Aufgabe 14): Wurzel wählen; jeder andere Knoten hat genau einen Elternknoten, und damit
    genau eine Kante zu ihm; jede Kante gehört so zu genau einem Nicht-Wurzel-Knoten.

    >>> tree_edge_count(10).value
    9
    """
    n = _int(n, "n", 1, 10 ** 9)
    res = _res(None, f"Kanten eines Baums mit {n} Knoten", f"{n - 1} Kanten", n - 1)
    res.steps.append(Step("Wurzel wählen", "Jeder Knoten kann Wurzel sein. Dann hat jeder der anderen n − 1 Knoten genau einen Elternknoten (einen Weg zur Wurzel, kein Kreis).", rule="Baum"))
    res.steps.append(Step("Kanten zuordnen", "Ordne jedem Nicht-Wurzel-Knoten die Kante zu seinem Elternknoten zu: das ergibt jede Kante genau einmal.", items=[("|E|", f"n − 1 = {n - 1}")]))
    res.highlights = [("|E|", n - 1)]
    return res


def max_tree_nodes(k: int, depth: int) -> GraphResult:
    """
    Wie viele Knoten (und Blätter) kann ein k-facher Baum (alle inneren Knoten haben höchstens k Kinder) mit maximaler Tiefe d höchstens
    haben (Aufgabe 15, Lerngerüst 12 f)? Tiefe i hat höchstens kⁱ Knoten, insgesamt 1 + k + … + kᵈ = (kᵈ⁺¹ − 1)/(k − 1); Blätter höchstens kᵈ.

    >>> max_tree_nodes(3, 8).value
    9841
    >>> max_tree_nodes(4, 3).leaves
    64
    """
    k, d = _int(k, "k", 1, 100), _int(depth, "Tiefe", 0, 200)
    levels = [k ** i for i in range(d + 1)]
    total = sum(levels)
    res = _res(None, f"{k}-facher Baum mit Tiefe {d}", f"höchstens {total} Knoten, {k ** d} Blätter", total)
    res.leaves = k ** d
    res.steps.append(Step("Ebenen", f"In Tiefe i gibt es höchstens {k}ⁱ Knoten (jeder Knoten der Ebene davor hat höchstens {k} Kinder).",
                          table=Table(["Tiefe", "höchstens Knoten"], [[str(i), str(n)] for i, n in enumerate(levels)]), rule="Produktregel"))
    res.steps.append(Step("Summe", "Alle Ebenen zusammenzählen (geometrische Summe).", items=[("Knoten", f"1 + {k} + … + {k}^{d} = " + (f"({k}^{d + 1} − 1)/{k - 1} = " if k > 1 else "") + f"{total}")], rule="geometrische Summe"))
    res.steps.append(Step("Blätter", "Blattknoten (keine Kinder) gibt es am meisten, wenn alle inneren Knoten k Kinder haben: alle Knoten der letzten Ebene.", items=[("Blätter", f"{k}^{d} = {k ** d}")]))
    if k > 1 and total != (k ** (d + 1) - 1) // (k - 1):
        raise AssertionError("Summenformel weicht ab")                           # nie erwartet
    res.highlights = [("Knoten", total), ("Blätter", k ** d)]
    return res
