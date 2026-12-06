#!/usr/bin/env python3
"""
Graphen als Datenstruktur (Semesterwoche 11, Serie 11).

Was hier steht (alles exakt gerechnet, nie ``eval``/``exec`` auf Eingaben; Begriffe wie in der Serie):

  Frage 1: Was ist ein Graph?
    graph(edges, directed, nodes)        einen Graphen (V, E) aufstellen: Kanten als Paare oder Text »A-B, B-C« (ungerichtet,
                                         {X, Y}) bzw. »A>B, B>C« (gerichtet, [X, Y]); Kanten sind nummeriert
    graph_info(G)                        V, E, Schleifen, parallele Kanten, einfach?               (Definition 1, Aufgaben 1 bis 3)
    neighborhood(G)                      Nachbarschaft N(X) und Grad g(X); gerichtet N_out, N_in, g_out, g_in
                                         (Definition 2 und 3, Aufgaben 4 und 5)
    edge_incidence(G)                    je Kante die verbundenen bzw. start-/end-verbundenen Knoten (Aufgaben 4 b, 5 b)
    handshake(G)                         Σ g(X) = 2·|E|, mit Folgerung: gerade Anzahl Knoten mit ungeradem Grad
                                         (Handshaking Lemma, Aufgaben 6 und 7)
    average_degree(n, m)                 durchschnittlicher Grad 2·|E| / |V|                         (Aufgabe 8)

  Frage 2: Wie können Graphen abgespeichert werden?
    adjacency_list(G)                    Adjazenzliste   (Definition 4)
    adjacency_matrix(G)                  Adjazenzmatrix  a_ij = 1, wenn X_j Nachbar bzw. Nachfolger von X_i ist
    incidence_matrix(G)                  Inzidenzmatrix  Spalte j = Kante j: ungerichtet 1 an beiden Enden; gerichtet +1 am Start,
                                         −1 am Ende
    graph_storage(G)                     alle drei zusammen                                           (Aufgabe 9)
    degrees_from_matrices(G)             Grade aus den Zeilensummen der Matrizen ablesen              (Aufgabe 10)
    lookup_costs(G, X, Y)                Worst-Case-Laufzeit »ist X Nachbar von Y?« und »Nachbarschaft von X?« je Speichervariante
                                         (Aufgabe 11)

  Frage 3: Was sind isomorphe Graphen?
    is_isomorphic(G1, G2)                bijektive Abbildung f suchen und mit Adjazenzmatrizen belegen (Definition 5, Aufgaben 13, 14)
    isomorphism_time(n, seconds)         Worst-Case für das Prüfen aller n! Abbildungen                (Aufgabe 12)

Hinweise zu den Unterlagen:
  * Die PDF »Serie11-final« enthält handschriftliche Lösungen. Aufgaben 1 bis 14 stimmen mit ihnen überein, ausser:
    - Aufgabe 12: 200! ≈ 7.887·10³⁷⁴ ist die Zahl der Abbildungen; mal 0.001 s sind das 7.887·10³⁷¹ s ≈ 2.5·10³⁶⁴ Jahre. In der
      Lösung steht 7.887·10³⁷⁴ s ≈ 2.5·10³⁶⁷ Jahre (der Faktor 0.001 fehlt), die Rechnung hier liefert 2.5·10³⁶⁴.
    - Aufgabe 14: Im Lösungstext steht »im Graph 2 haben nur zwei Knoten Grad 2«; gemeint ist Graph 3.
  * Die Serie nennt einen Graphen *einfach*, wenn er keine Schleifen und keine parallelen Kanten hat. Adjazenz-, Inzidenzmatrix
    und -liste sind nur für einfache Graphen erklärt; für andere Graphen melden die Funktionen einen Fehler.
  * Lerngerüst Serie 11 (a): 1000 Flugverbindungen unter 25 Flughäfen sind mehr als in einem einfachen Graphen Platz haben (höchstens
    25·24/2 = 300); gemeint sind parallele Kanten (mehrere Flüge je Flughafenpaar). Der Durchschnitt 2·1000/25 = 80 gilt trotzdem.
  * Inzidenzmatrix gerichteter Graphen: Startknoten +1, Endknoten −1 (Seite 8 der Serie).
  * Aufgabe 11 (Worst-Case): Inzidenzmatrix »Frage B« kostet |E|·(|V|−1) Schritte nach der Lösung (in jeder Spalte, in der X steht,
    die zweite 1 suchen); bei einer Kante je Spalte wären es höchstens |E| Spalten mit je |V| Zeilen.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from .render import Result, Step, Table

# ==========================================================================
# Grenzen
# ==========================================================================

MAX_NODES = 200
MAX_EDGES = 5000
MAX_MATRIX_SHOW = 24           # grössere Matrizen werden nicht als Tabelle gezeigt
MAX_ISO_STEPS = 3_000_000      # Rechenschritte der Isomorphiesuche

__all__ = ["Graph", "graph", "parse_graph", "GraphResult", "graph_info", "neighborhood", "edge_incidence", "handshake",
           "average_degree", "adjacency_list", "adjacency_matrix", "incidence_matrix", "graph_storage",
           "degrees_from_matrices", "lookup_costs", "IsoResult", "is_isomorphic", "isomorphism_time"]


# ==========================================================================
# Der Graph
# ==========================================================================

def _key(x):
    return (0, x, "") if isinstance(x, (int, float)) and not isinstance(x, bool) else (1, 0, str(x))


def _atom(t: str):
    t = t.strip()
    return int(t) if re.fullmatch(r"-?\d+", t) else t


class Graph:
    """
    Ein Graph (V, E): ``nodes`` (Liste V), ``edges`` (Liste E, Kante j hat die Nummer j + 1), ``directed``.
    Eine ungerichtete Kante {X, Y} steht als Paar (X, Y); eine gerichtete Kante [X, Y] geht von X nach Y.
    """

    def __init__(self, edges=(), nodes=None, directed: bool = False):
        es = [tuple(e) for e in edges]
        if any(len(e) != 2 for e in es):
            raise ValueError("Eine Kante besteht aus genau zwei Knoten")
        vs = list(nodes) if nodes is not None else []
        for a, b in es:
            for x in (a, b):
                if x not in vs:
                    if nodes is not None:
                        raise ValueError(f"Die Kante {_edge_text(directed, (a, b))} enthält den Knoten {x}, der nicht in V steht")
                    vs.append(x)
        if len(set(vs)) != len(vs):
            raise ValueError("Ein Knoten kommt in V doppelt vor")
        if nodes is None:
            vs = sorted(vs, key=_key)
        if len(vs) > MAX_NODES or len(es) > MAX_EDGES:
            raise ValueError(f"Höchstens {MAX_NODES} Knoten und {MAX_EDGES} Kanten")
        self.nodes, self.edges, self.directed = vs, es, bool(directed)

    # -- Begriffe der Serie -------------------------------------------------
    def _norm(self, e):
        return e if self.directed else frozenset(e)

    @property
    def loops(self) -> list:
        """Schleifen: Kanten, die einen Knoten mit sich selbst verbinden (Definition 1)."""
        return [e for e in self.edges if e[0] == e[1]]

    @property
    def parallel(self) -> list:
        """Parallele Kanten: Gruppen von Kanten mit gleichem Start- und Endknoten (Definition 1)."""
        seen: dict = {}
        for i, e in enumerate(self.edges):
            seen.setdefault(self._norm(e), []).append(i + 1)
        return [nums for nums in seen.values() if len(nums) > 1]

    @property
    def is_simple(self) -> bool:
        return not self.loops and not self.parallel

    def n_out(self, x) -> list:
        """Nachbarschaft (ungerichtet) bzw. Ausgangsmenge (gerichtet), sortiert."""
        if self.directed:
            return sorted({b for a, b in self.edges if a == x}, key=_key)
        return sorted({b for a, b in self.edges if a == x} | {a for a, b in self.edges if b == x}, key=_key)

    def n_in(self, x) -> list:
        """Eingangsmenge (gerichtet); ungerichtet gleich der Nachbarschaft."""
        if not self.directed:
            return self.n_out(x)
        return sorted({a for a, b in self.edges if b == x}, key=_key)

    def degree(self, x) -> int:
        """Grad = Zahl der Kantenenden bei x (eine Schleife zählt doppelt); bei einfachen Graphen |N(x)|."""
        return sum((a == x) + (b == x) for a, b in self.edges)

    def out_degree(self, x) -> int:
        return sum(a == x for a, _ in self.edges)

    def in_degree(self, x) -> int:
        return sum(b == x for _, b in self.edges)

    def has_edge(self, x, y) -> bool:
        return (x, y) in self.edges if self.directed else ((x, y) in self.edges or (y, x) in self.edges)

    def neighbors(self, x) -> list:
        return self.n_out(x)

    def adjacency(self) -> list:
        """Adjazenzmatrix als Liste von Zeilen (einfache Graphen)."""
        _need_simple(self)
        ix = {v: i for i, v in enumerate(self.nodes)}
        m = [[0] * len(self.nodes) for _ in self.nodes]
        for a, b in self.edges:
            m[ix[a]][ix[b]] = 1
            if not self.directed:
                m[ix[b]][ix[a]] = 1
        return m

    def components(self) -> list:
        """Zusammenhangskomponenten (Richtung ignoriert)."""
        und = {v: set() for v in self.nodes}
        for a, b in self.edges:
            und[a].add(b)
            und[b].add(a)
        seen, out = set(), []
        for v in self.nodes:
            if v in seen:
                continue
            comp, stack = [], [v]
            seen.add(v)
            while stack:
                x = stack.pop()
                comp.append(x)
                for y in und[x]:
                    if y not in seen:
                        seen.add(y)
                        stack.append(y)
            out.append(sorted(comp, key=_key))
        return out

    # -- Bau ----------------------------------------------------------------
    @classmethod
    def from_adjacency_list(cls, lists, directed: bool = False, labels=None) -> "Graph":
        """Aus einer Adjazenzliste: ``{"A": ["B"], …}`` oder eine Liste von Listen (Knoten A, B, C … bzw. ``labels``)."""
        if not isinstance(lists, dict):
            labels = labels or [chr(65 + i) for i in range(len(lists))]
            lists = dict(zip(labels, lists))
        edges, seen = [], set()
        for x, ys in lists.items():
            for y in ys:
                key = (x, y) if directed else frozenset((x, y))
                if directed or key not in seen:
                    seen.add(key)
                    edges.append((x, y))
        return cls(edges, nodes=list(lists), directed=directed)

    @classmethod
    def from_adjacency_matrix(cls, matrix, labels=None, directed: bool = False) -> "Graph":
        """Aus einer Adjazenzmatrix (Zeilen = Start, Spalten = Ende); ungerichtet muss sie symmetrisch sein."""
        n = len(matrix)
        if any(len(r) != n for r in matrix):
            raise ValueError("Die Adjazenzmatrix muss quadratisch sein")
        labels = list(labels) if labels is not None else [chr(65 + i) for i in range(n)]
        if len(labels) != n:
            raise ValueError("Es braucht genau einen Namen je Zeile")
        edges = []
        for i in range(n):
            for j in range(n):
                if matrix[i][j] not in (0, 1):
                    raise ValueError("Einträge einer Adjazenzmatrix sind 0 oder 1")
                if matrix[i][j] and (directed or i <= j):
                    if not directed and not matrix[j][i]:
                        raise ValueError("Ungerichtete Adjazenzmatrix muss symmetrisch sein")
                    edges.append((labels[i], labels[j]))
        return cls(edges, nodes=labels, directed=directed)

    def __repr__(self):
        return f"Graph(V={self.nodes}, E={[_edge_text(self.directed, e) for e in self.edges]}, {'gerichtet' if self.directed else 'ungerichtet'})"


def _edge_text(directed: bool, e) -> str:
    return f"[{e[0]}, {e[1]}]" if directed else "{" + f"{e[0]}, {e[1]}" + "}"


def _need_simple(G: Graph):
    if G.loops or G.parallel:
        raise ValueError("Adjazenz- und Inzidenzmatrix sowie Adjazenzliste sind nur für einfache Graphen erklärt "
                         "(Definition 4); dieser Graph hat Schleifen oder parallele Kanten")


def parse_graph(text: str, directed: bool | None = None) -> Graph:
    """
    Graph aus Text: Kanten durch Komma getrennt, ``A-B`` (ungerichtet), ``A>B`` oder ``A->B`` (gerichtet); ein einzelner Name
    ohne Kante ist ein Knoten ohne Verbindung: ``"A-B, B-C, D"``.

    >>> parse_graph("A-B, B-C, D").nodes
    ['A', 'B', 'C', 'D']
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Der Graph ist leer")
    edges, singles, kinds = [], [], set()
    for tok in re.split(r"[,;\n]+", text):
        tok = tok.strip().strip("{}[]()")
        if not tok:
            continue
        m = re.fullmatch(r"(.+?)\s*(->|→|>|--|-|–)\s*(.+)", tok)
        if m:
            kinds.add(m.group(2) in ("->", "→", ">"))
            edges.append((_atom(m.group(1)), _atom(m.group(3))))
        else:
            singles.append(_atom(tok))
    if len(kinds) > 1:
        raise ValueError("Ungerichtete und gerichtete Kanten gemischt")
    d = bool(kinds and next(iter(kinds))) if directed is None else directed
    nodes = []
    for a, b in edges:
        for x in (a, b):
            if x not in nodes:
                nodes.append(x)
    nodes += [s for s in singles if s not in nodes]
    return Graph(edges, nodes=sorted(nodes, key=_key), directed=d)


def graph(edges=(), directed: bool = False, nodes=None) -> Graph:
    """
    Einen Graphen aufstellen: ``graph([("A", "B"), ("B", "C")])`` oder ``graph("A-B, B-C")`` (Text, siehe ``parse_graph``).
    Knoten ohne Kante über ``nodes=…``.

    >>> graph("A-B, B-C").edges
    [('A', 'B'), ('B', 'C')]
    """
    if isinstance(edges, Graph):
        return edges
    if isinstance(edges, str):
        g = parse_graph(edges, directed=True if directed else None)
        return Graph(g.edges, nodes=g.nodes if nodes is None else list(nodes), directed=g.directed)
    return Graph(edges, nodes=nodes, directed=directed)


def _g(G) -> Graph:
    return G if isinstance(G, Graph) else graph(G)


def _set(xs) -> str:
    return "{" + ", ".join(str(x) for x in xs) + "}" if xs else "∅"


class GraphResult(Result):
    """``graph`` (der Graph), ``value`` (je nach Funktion: Zahl, Liste, Matrix oder Tabelle von Werten)."""
    graph: Graph | None = None
    value = None

    def figure(self, *, dark: bool = False, figsize=None, title=None, **kw):
        from ..grafik.plots import plot_graph
        return plot_graph(self.graph, dark=dark, figsize=figsize, title=title, **kw)


def _res(G, title, summary="", value=None) -> GraphResult:
    r = GraphResult()
    r.graph, r.title, r.summary, r.value = G, title, summary, value
    return r


def _ve_items(G: Graph):
    return [("V", _set(G.nodes)), ("E", "{" + ", ".join(_edge_text(G.directed, e) for e in G.edges) + "}")]


# ==========================================================================
# Frage 1: Graph, Nachbarschaft, Grad
# ==========================================================================

def graph_info(G) -> GraphResult:
    """
    Knotenmenge V, Kantenmenge E, Schleifen und parallele Kanten; einfach heisst: keine von beiden (Definition 1, Aufgaben 1 bis 3).

    >>> graph_info("A-B, B-C").value["einfach"]
    True
    """
    G = _g(G)
    res = _res(G, f"Graph (V, E): |V| = {len(G.nodes)}, |E| = {len(G.edges)}", "gerichtet" if G.directed else "ungerichtet")
    res.steps.append(Step("Knoten und Kanten", "V = Menge der Knoten, E = Menge der Kanten; " + ("eine Kante [X, Y] geht von X nach Y (gerichtet)."
                          if G.directed else "eine Kante {X, Y} verbindet X und Y (ungerichtet)."), items=_ve_items(G)))
    res.steps.append(Step("Schleifen", "Eine Kante, die einen Knoten mit sich selbst verbindet.", items=[("Schleifen", _set([_edge_text(G.directed, e) for e in G.loops]))], rule="Definition 1"))
    res.steps.append(Step("Parallele Kanten", "Zwei Kanten mit denselben Start- und Endknoten.",
                          items=[("parallel", _set(["Kanten " + " und ".join(map(str, g)) for g in G.parallel]))], rule="Definition 1"))
    res.steps.append(Step("Einfach?", "Einfach heisst: keine Schleifen und keine parallelen Kanten.", items=[("einfach", "ja" if G.is_simple else "nein")], rule="Definition 1"))
    res.value = {"V": list(G.nodes), "E": list(G.edges), "Schleifen": G.loops, "parallel": G.parallel, "einfach": G.is_simple}
    res.highlights = [("|V|", len(G.nodes)), ("|E|", len(G.edges)), ("einfach", "ja" if G.is_simple else "nein")]
    return res


def neighborhood(G, X=None) -> GraphResult:
    """
    Nachbarschaft N(X) und Grad g(X) (ungerichtet), bzw. Ausgangsmenge N_out, Eingangsmenge N_in, Ausgangsgrad g_out und
    Eingangsgrad g_in (gerichtet) für einen Knoten oder alle Knoten (Definition 3, Aufgaben 4 und 5).
    ``value`` ist ein Wörterbuch Knoten → Wörterbuch (``N``, ``g`` bzw. ``N_out``, ``N_in``, ``g_out``, ``g_in``).

    >>> neighborhood("A-B, B-C", "B").value["B"]["g"]
    2
    """
    G = _g(G)
    xs = G.nodes if X is None else [X]
    for x in xs:
        if x not in G.nodes:
            raise ValueError(f"Der Knoten {x} gehört nicht zum Graphen")
    val = {}
    if G.directed:
        for x in xs:
            o, i = G.n_out(x), G.n_in(x)
            val[x] = {"N_out": o, "N_in": i, "g_out": len(o), "g_in": len(i)}
        table = Table(["X", "N_in(X)", "N_out(X)", "g_in(X)", "g_out(X)"], [[str(x), _set(val[x]["N_in"]), _set(val[x]["N_out"]), str(val[x]["g_in"]), str(val[x]["g_out"])] for x in xs])
        detail = ("N_out = Menge aller Nachfolger, N_in = Menge aller Vorgänger; g_out und g_in sind deren Grössen. "
                  "Vorgänger X von Y: [X, Y] ∈ E.")
    else:
        for x in xs:
            n = G.n_out(x)
            val[x] = {"N": n, "g": len(n)}
        table = Table(["X", "N(X)", "g(X)"], [[str(x), _set(val[x]["N"]), str(val[x]["g"])] for x in xs])
        detail = "N(X) = Menge aller Knoten, die mit X benachbart sind; g(X) = |N(X)| (Anzahl Knoten in der Nachbarschaft)."
    res = _res(G, "Nachbarschaft und Grad" if not G.directed else "Eingangs- und Ausgangsmengen, Grade", "gerichtet" if G.directed else "ungerichtet", val)
    if not G.is_simple:
        res.warnings.append("Der Graph ist nicht einfach: g(X) zählt hier die Knoten der Nachbarschaft, nicht die Kantenenden.")
    res.steps.append(Step("Graph", "", items=_ve_items(G)))
    res.steps.append(Step("Mengen und Grade", detail, table=table, rule="Definition 3"))
    res.highlights = [(f"g({x})" if not G.directed else f"g_in({x}), g_out({x})", val[x]["g"] if not G.directed else f"{val[x]['g_in']}, {val[x]['g_out']}") for x in xs[:12]]
    return res


def edge_incidence(G) -> GraphResult:
    """
    Zu jeder Kante die inzidenten Knoten (Definition 2): ungerichtet »X und Y sind mit der Kante verbunden«, gerichtet
    X start-verbunden (positiv inzident), Y end-verbunden (negativ inzident). Kante j hat die Nummer j (Reihenfolge der Eingabe).
    """
    G = _g(G)
    res = _res(G, "Inzidente Knoten je Kante", value=[(i + 1, e) for i, e in enumerate(G.edges)])
    if G.directed:
        res.steps.append(Step("Kanten", "Kante e = [X, Y]: X ist start-verbunden (positiv inzident), Y end-verbunden (negativ inzident).",
                              table=Table(["Kante", "positiv inzident (Start)", "negativ inzident (Ende)"], [[str(i + 1), str(a), str(b)] for i, (a, b) in enumerate(G.edges)]), rule="Definition 2"))
    else:
        res.steps.append(Step("Kanten", "Kante e = {X, Y}: X und Y sind benachbart, jeder ist mit e verbunden (inzident).",
                              table=Table(["Kante", "verbundene Knoten"], [[str(i + 1), f"{a} und {b}"] for i, (a, b) in enumerate(G.edges)]), rule="Definition 2"))
    return res


def handshake(G) -> GraphResult:
    """
    Handshaking Lemma (ungerichtet): Σ g(X) = 2·|E|, denn jede Kante hat zwei Enden und erhöht bei genau zwei Knoten den Grad um 1.
    Folgerung (Aufgabe 7): die Summe aller Grade ist gerade, die der geraden Grade auch, also ist die Summe der ungeraden Grade
    gerade, und das geht nur bei einer geraden Anzahl Knoten mit ungeradem Grad. Gerichtet: Σ g_in = Σ g_out = |E|.

    >>> handshake("A-B, B-C").value["Summe"]
    4
    """
    G = _g(G)
    res = _res(G, "Handshaking Lemma")
    if G.directed:
        gi, go = [G.in_degree(x) for x in G.nodes], [G.out_degree(x) for x in G.nodes]
        res.steps.append(Step("Grade", "Jede gerichtete Kante hat genau einen Start und ein Ende.",
                              table=Table(["X", "g_in", "g_out"], [[str(x), str(a), str(b)] for x, a, b in zip(G.nodes, gi, go)])))
        res.steps.append(Step("Summen", "Σ g_in(X) = Σ g_out(X) = |E|", items=[("Σ g_in", sum(gi)), ("Σ g_out", sum(go)), ("|E|", len(G.edges))], rule="Handshaking Lemma (gerichtet)"))
        if not (sum(gi) == sum(go) == len(G.edges)):
            raise AssertionError("Gradsummen weichen ab")                       # nie erwartet
        res.value = {"Summe_in": sum(gi), "Summe_out": sum(go), "Kanten": len(G.edges)}
        return res
    gs = [G.degree(x) for x in G.nodes]
    s = sum(gs)
    res.steps.append(Step("Grade", "g(X) für alle Knoten.", table=Table(["X", "g(X)"], [[str(x), str(g)] for x, g in zip(G.nodes, gs)])))
    res.steps.append(Step("Summe", "Σ g(X) = 2·|E|: jede Kante erhöht den Grad bei genau zwei Knoten um 1.",
                          items=[("Σ g(X)", " + ".join(map(str, gs)) + f" = {s}"), ("2·|E|", f"2·{len(G.edges)} = {2 * len(G.edges)}")], rule="Handshaking Lemma"))
    odd = [x for x, g in zip(G.nodes, gs) if g % 2]
    res.steps.append(Step("Ungerade Grade", "Die Summe aller Grade ist gerade (2·|E|), die Summe der geraden Grade auch; also ist die Summe der ungeraden Grade "
                          "gerade. Das geht nur mit einer geraden Anzahl Summanden.", items=[("Knoten mit ungeradem Grad", _set(odd)), ("Anzahl", len(odd))], rule="Handshaking Lemma"))
    if s != 2 * len(G.edges) or len(odd) % 2:
        raise AssertionError("Handshaking verletzt")                            # nie erwartet
    res.value = {"Summe": s, "Kanten": len(G.edges), "ungerade": odd}
    res.highlights = [("Σ g(X)", s), ("2·|E|", 2 * len(G.edges))]
    return res


def average_degree(n: int, m: int) -> GraphResult:
    """
    Durchschnittlicher Grad in einem ungerichteten Graphen mit n Knoten und m Kanten: Σ g(X) = 2·m, also 2·m / n
    (Aufgabe 8: 250 Freundschaften unter 100 Benutzern, 5 Freunde; Lerngerüst: 1000 Verbindungen unter 25 Flughäfen, 80).

    >>> average_degree(100, 250).value
    Fraction(5, 1)
    """
    for v, name in ((n, "n"), (m, "m")):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise ValueError(f"{name} muss eine ganze Zahl ≥ 0 sein")
    if n < 1:
        raise ValueError("n muss mindestens 1 sein")
    avg = Fraction(2 * m, n)
    res = _res(None, f"Durchschnittlicher Grad: {n} Knoten, {m} Kanten", f"{avg} Verbindungen je Knoten", avg)
    res.steps.append(Step("Handshaking", "g(X₁) + … + g(Xₙ) = 2·|E|: die Summe der Grade ist die doppelte Kantenzahl.", items=[("Σ g", f"2·{m} = {2 * m}")], rule="Handshaking Lemma"))
    res.steps.append(Step("Durchschnitt", "Die Summe auf alle Knoten verteilen.", items=[("Ø g", f"{2 * m} / {n} = {avg}")], rule="Handshaking Lemma"))
    if m > n * (n - 1) // 2:
        res.warnings.append(f"Ein einfacher Graph hat höchstens n(n−1)/2 = {n * (n - 1) // 2} Kanten; {m} Kanten gehen nur mit parallelen Kanten "
                            "(Definition 1), etwa mehreren Flügen zwischen denselben Flughäfen. Der Durchschnitt gilt trotzdem (Handshaking Lemma).")
    res.highlights = [("Ø Grad", avg)]
    return res


# ==========================================================================
# Frage 2: Speichern
# ==========================================================================

def adjacency_list(G) -> GraphResult:
    """Adjazenzliste (Definition 4): je Knoten die Nachbarschaft bzw. Ausgangsmenge. ``value``: Knoten → Liste."""
    G = _g(G)
    _need_simple(G)
    val = {x: G.n_out(x) for x in G.nodes}
    res = _res(G, "Adjazenzliste", "Nachbarschaft" if not G.directed else "Ausgangsmenge", val)
    res.steps.append(Step("Liste", "In einer Liste L steht für jeden Knoten seine " + ("Nachbarschaft." if not G.directed else "Ausgangsmenge (alle Nachfolger)."),
                          table=Table(["Knoten", "Liste"], [[str(x), ", ".join(map(str, v)) or "--"] for x, v in val.items()]), rule="Adjazenzliste"))
    res.value_list = [val[x] for x in G.nodes]
    return res


def adjacency_matrix(G) -> GraphResult:
    """
    Adjazenzmatrix (Definition 4): |V| Zeilen und Spalten; a_ij = 1, wenn Knoten j Nachbar (bzw. Nachfolger) von Knoten i ist, sonst 0.
    Ungerichtet ist sie symmetrisch. ``value``: Liste von Zeilen.
    """
    G = _g(G)
    m = G.adjacency()
    res = _res(G, "Adjazenzmatrix", f"{len(G.nodes)} × {len(G.nodes)}", m)
    res.steps.append(Step("Matrix", "a_ij = 1, wenn der Knoten j " + ("ein Nachbar" if not G.directed else "ein Nachfolger") + " vom Knoten i ist; sonst 0."
                          + (" Ungerichtet ist die Matrix symmetrisch." if not G.directed else ""),
                          table=Table([""] + [str(x) for x in G.nodes], [[str(x)] + [str(v) for v in row] for x, row in zip(G.nodes, m)]), rule="Adjazenzmatrix"))
    if not G.directed and any(m[i][j] != m[j][i] for i in range(len(m)) for j in range(len(m))):
        raise AssertionError("ungerichtet, aber nicht symmetrisch")             # nie erwartet
    return res


def _incidence(G: Graph):
    _need_simple(G)
    ix = {v: i for i, v in enumerate(G.nodes)}
    m = [[0] * len(G.edges) for _ in G.nodes]
    for j, (a, b) in enumerate(G.edges):
        if G.directed:
            m[ix[a]][j], m[ix[b]][j] = 1, -1
        else:
            m[ix[a]][j] = m[ix[b]][j] = 1
    return m


def incidence_matrix(G) -> GraphResult:
    """
    Inzidenzmatrix (Definition 4): |V| Zeilen und |E| Spalten; Spalte j gehört zur Kante Nummer j. Ungerichtet stehen 1 bei beiden
    Endpunkten, gerichtet +1 beim Startknoten und −1 beim Endknoten. ``value``: Liste von Zeilen.
    """
    G = _g(G)
    m = _incidence(G)
    res = _res(G, "Inzidenzmatrix", f"{len(G.nodes)} × {len(G.edges)}", m)
    res.steps.append(Step("Kanten nummerieren", "Spalte j = Kante Nummer j.", items=[(str(i + 1), _edge_text(G.directed, e)) for i, e in enumerate(G.edges)][:30]))
    res.steps.append(Step("Matrix", ("Gerichtet: +1 beim Startknoten, −1 beim Endknoten der Kante." if G.directed else "Ungerichtet: 1 bei beiden Endpunkten der Kante.") + " Alle anderen Einträge sind 0.",
                          table=Table([""] + [str(j + 1) for j in range(len(G.edges))], [[str(x)] + [str(v) for v in row] for x, row in zip(G.nodes, m)]), rule="Inzidenzmatrix"))
    return res


def graph_storage(G) -> GraphResult:
    """Adjazenzliste, Adjazenzmatrix und Inzidenzmatrix in einem Rechenweg (Aufgabe 9). ``value`` hat die Schlüssel
    ``liste``, ``adjazenz`` und ``inzidenz``."""
    G = _g(G)
    parts = [adjacency_list(G), adjacency_matrix(G), incidence_matrix(G)]
    res = _res(G, "Adjazenzliste, Adjazenzmatrix und Inzidenzmatrix", "gerichtet" if G.directed else "ungerichtet",
               {"liste": parts[0].value, "adjazenz": parts[1].value, "inzidenz": parts[2].value})
    res.steps.append(Step("Graph", "", items=_ve_items(G)))
    for p in parts:
        for s in p.steps:
            res.steps.append(Step(f"{p.title}: {s.title}", s.detail, list(s.items), s.note, s.rule, s.table))
    return res


def degrees_from_matrices(G) -> GraphResult:
    """
    Die Grade aus den Matrizen ablesen (Aufgabe 10): Zeilensumme der Adjazenzmatrix = g(X) (gerichtet g_out, Spaltensumme g_in);
    Zeilensumme der Inzidenzmatrix = g(X) (gerichtet: Anzahl der +1 = g_out, Anzahl der −1 = g_in).
    """
    G = _g(G)
    a, inc = G.adjacency(), _incidence(G)
    rows, val = [], {}
    for i, x in enumerate(G.nodes):
        if G.directed:
            go_a, gi_a = sum(a[i]), sum(r[i] for r in a)
            go_i, gi_i = sum(v == 1 for v in inc[i]), sum(v == -1 for v in inc[i])
            if (go_a, gi_a) != (go_i, gi_i) or (go_a, gi_a) != (G.out_degree(x), G.in_degree(x)):
                raise AssertionError("Grade weichen ab")                        # nie erwartet
            rows.append([str(x), str(gi_a), str(go_a), str(gi_i), str(go_i)])
            val[x] = (gi_a, go_a)
        else:
            ga, gi = sum(a[i]), sum(inc[i])
            if ga != gi or ga != G.degree(x):
                raise AssertionError("Grade weichen ab")                        # nie erwartet
            rows.append([str(x), str(ga), str(gi)])
            val[x] = ga
    res = _res(G, "Grade aus den Matrizen ablesen", value=val)
    if G.directed:
        res.steps.append(Step("Zeilen- und Spaltensummen", "Adjazenzmatrix: Zeilensumme = g_out, Spaltensumme = g_in. Inzidenzmatrix: Anzahl +1 in der Zeile = g_out, Anzahl −1 = g_in.",
                              table=Table(["X", "g_in (Adj., Spalte)", "g_out (Adj., Zeile)", "g_in (Inz., −1)", "g_out (Inz., +1)"], rows), rule="Adjazenz- und Inzidenzmatrix"))
    else:
        res.steps.append(Step("Zeilensummen", "In beiden Matrizen ist die Zeilensumme von X der Grad g(X).",
                              table=Table(["X", "Zeilensumme Adjazenzmatrix", "Zeilensumme Inzidenzmatrix"], rows), rule="Adjazenz- und Inzidenzmatrix"))
    res.steps.append(Step("Probe", "Beide Ablesungen stimmen mit der Nachbarschaft überein."))
    return res


def lookup_costs(G, X=None, Y=None) -> GraphResult:
    """
    Worst-Case-Laufzeit für (A) »Ist X ein Nachbar von Y?« und (B) »Was ist die Nachbarschaft von X?« je Speichervariante
    (Aufgabe 11), mit den Zahlen für diesen Graphen: Adjazenzliste g(Y) und g(X) Iterationen; Adjazenzmatrix 1 und |V|; Inzidenzmatrix
    |E| und |E|·(|V|−1). Fehlen X und Y, gilt der Knoten mit dem grössten Grad. Empfehlung: A → Matrix, B → Liste.
    """
    G = _g(G)
    _need_simple(G)
    big = max(G.nodes, key=lambda v: (len(G.n_out(v)), -G.nodes.index(v)))
    X = big if X is None else X
    Y = big if Y is None else Y
    v, e = len(G.nodes), len(G.edges)
    gx, gy = len(G.n_out(X)), len(G.n_out(Y))
    cost = {("A", "Adjazenzliste"): gy, ("A", "Adjazenzmatrix"): 1, ("A", "Inzidenzmatrix"): e,
            ("B", "Adjazenzliste"): gx, ("B", "Adjazenzmatrix"): v, ("B", "Inzidenzmatrix"): e * (v - 1)}
    res = _res(G, f"Worst-Case-Laufzeit: X = {X}, Y = {Y}", "A: Adjazenzmatrix, B: Adjazenzliste", cost)
    res.steps.append(Step("Fragen", "(A) Ist X ein Nachbar von Y?  (B) Was ist die Nachbarschaft von X?", items=[("|V|", v), ("|E|", e), ("g(X)", gx), ("g(Y)", gy)]))
    res.steps.append(Step("Worst-Case", "Anzahl Iterationen im schlimmsten Fall.", table=Table(
        ["", "Adjazenzliste", "Adjazenzmatrix", "Inzidenzmatrix"],
        [["Frage A: in der Liste von Y nach X suchen / Eintrag a_YX prüfen / Spalten mit Y und X suchen", f"g(Y) = {gy}", "1", f"|E| = {e}"],
         ["Frage B: Liste von X lesen / Zeile X ganz lesen / Zeile X und zweite 1 je Spalte suchen", f"g(X) = {gx}", f"|V| = {v}", f"|E|·(|V|−1) = {e * (v - 1)}"]]),
        rule="Worst-Case-Analyse"))
    res.steps.append(Step("Empfehlung", "Frage A beantwortet die Adjazenzmatrix am schnellsten (1 Schritt), Frage B die Adjazenzliste (nur die g(X) Nachbarn).",
                          items=[("Frage A", "Adjazenzmatrix"), ("Frage B", "Adjazenzliste")]))
    return res


# ==========================================================================
# Frage 3: Isomorphie
# ==========================================================================

class IsoResult(GraphResult):
    """``isomorphic`` (bool), ``mapping`` (Knoten von G1 → Knoten von G2 oder None), ``reason`` (Text, warum nicht), ``tried``."""
    isomorphic = False
    mapping = None
    reason = ""
    tried = 0

    def __bool__(self):
        return self.isomorphic


def _signature(G: Graph, x):
    return (G.in_degree(x), G.out_degree(x)) if G.directed else (G.degree(x),)


def _search(G1: Graph, G2: Graph):
    """Rückverfolgung mit Gradprüfung; (Abbildung | None, Anzahl Versuche)."""
    order = sorted(G1.nodes, key=lambda x: (-sum(_signature(G1, x)), _key(x)))
    # Knoten nach Nachbarschaft zum Bereits-Gewählten ordnen, damit früh geprüft wird
    placed, seq = [], []
    rest = list(order)
    while rest:
        nxt = max(rest, key=lambda x: (sum(G1.has_edge(x, p) or G1.has_edge(p, x) for p in placed), sum(_signature(G1, x))))
        rest.remove(nxt)
        placed.append(nxt)
        seq.append(nxt)
    cand = {x: [y for y in G2.nodes if _signature(G2, y) == _signature(G1, x)] for x in G1.nodes}
    f, used, tried = {}, set(), [0]

    def ok(x, y):
        if G1.has_edge(x, x) != G2.has_edge(y, y):
            return False
        return all(G1.has_edge(x, p) == G2.has_edge(y, f[p]) and G1.has_edge(p, x) == G2.has_edge(f[p], y) for p in f)

    def rec(i):
        if i == len(seq):
            return True
        x = seq[i]
        for y in cand[x]:
            if y in used:
                continue
            tried[0] += 1
            if tried[0] > MAX_ISO_STEPS:
                raise ValueError("Die Isomorphiesuche wird zu gross (Graph zu gross oder zu symmetrisch)")
            if ok(x, y):
                f[x] = y
                used.add(y)
                if rec(i + 1):
                    return True
                del f[x]
                used.discard(y)
        return False

    return (dict(f) if rec(0) else None), tried[0]


def is_isomorphic(G1, G2) -> IsoResult:
    """
    Sind zwei Graphen isomorph (Definition 5)? Gesucht ist eine bijektive Abbildung f: V → V′, so dass genau dann eine Kante
    zwischen X und Y (bzw. von X nach Y) existiert, wenn es eine zwischen f(X) und f(Y) gibt. Der Rechenweg prüft erst Knoten- und
    Kantenzahl und die Gradliste (notwendig, nicht hinreichend), sucht dann f und belegt es mit den beiden Adjazenzmatrizen.

    >>> is_isomorphic("A-B, B-C, C-A", "1-2, 2-3, 3-1").isomorphic
    True
    """
    a, b = _g(G1), _g(G2)
    if a.directed != b.directed:
        raise ValueError("Ein gerichteter und ein ungerichteter Graph sind nie isomorph (verschiedene Art)")
    res = IsoResult()
    res.graph = a
    res.steps.append(Step("Definition", "Isomorph: es gibt eine bijektive Abbildung f von V nach V′, und X, Y sind genau dann verbunden, wenn f(X), f(Y) verbunden sind.", rule="Definition 5"))
    res.steps.append(Step("Knoten und Kanten", "Eine Bijektion braucht gleich viele Knoten; gleich gestaltete Graphen haben gleich viele Kanten.",
                          items=[("|V|, |V′|", f"{len(a.nodes)}, {len(b.nodes)}"), ("|E|, |E′|", f"{len(a.edges)}, {len(b.edges)}")]))
    res.title = "Isomorphie zweier Graphen"
    if len(a.nodes) != len(b.nodes) or len(a.edges) != len(b.edges):
        res.reason = "verschiedene Anzahl Knoten oder Kanten"
        res.summary = "nicht isomorph: " + res.reason
        res.steps.append(Step("Ergebnis", "Verschiedene Anzahl Knoten oder Kanten: nicht isomorph.", items=[("isomorph", "nein")]))
        res.highlights = [("isomorph", "nein")]
        return res
    deg = lambda G: sorted((_signature(G, x) for x in G.nodes), reverse=True)  # noqa: E731
    da, db = deg(a), deg(b)
    fmt = (lambda l: ", ".join(f"({i},{o})" for i, o in l)) if a.directed else (lambda l: ", ".join(str(g[0]) for g in l))
    res.steps.append(Step("Gradlisten", "Die sortierten Grade müssen übereinstimmen (bei gerichteten: (g_in, g_out)). Das ist nötig, aber nicht ausreichend.",
                          items=[("Grade G", fmt(da)), ("Grade G′", fmt(db))], rule="notwendige Bedingung"))
    if da != db:
        res.reason = "verschiedene Gradlisten"
        res.summary = "nicht isomorph: " + res.reason
        res.steps.append(Step("Ergebnis", "Die Gradlisten unterscheiden sich: nicht isomorph.", items=[("isomorph", "nein")]))
        res.highlights = [("isomorph", "nein")]
        return res
    f, tried = _search(a, b)
    res.tried = tried
    if f is None:
        res.reason = "keine Abbildung erhält die Kanten"
        res.summary = "nicht isomorph: gleiche Gradlisten, aber " + res.reason
        res.steps.append(Step("Abbildung suchen", "Alle Zuordnungen, die die Grade respektieren, ausprobiert; keine erhält die Nachbarschaftsbeziehung.",
                              items=[("Versuche", tried)], rule="Definition 5"))
        res.steps.append(Step("Ergebnis", "Gleiche Gradlisten genügen nicht: die Graphen sind nicht isomorph.", items=[("isomorph", "nein")]))
        res.highlights = [("isomorph", "nein")]
        return res
    res.isomorphic, res.mapping = True, f
    order = list(a.nodes)
    res.steps.append(Step("Abbildung f", "Eine bijektive Abbildung, die die Nachbarschaft erhält.", table=Table(["X"] + [str(x) for x in order], [["f(X)"] + [str(f[x]) for x in order]]), rule="Definition 5"))
    ima = [f[x] for x in order]
    ix = {v: i for i, v in enumerate(b.nodes)}
    ma, mb = a.adjacency(), b.adjacency()
    mb_re = [[mb[ix[p]][ix[q]] for q in ima] for p in ima]
    if ma != mb_re:
        raise AssertionError("Abbildung erhält die Kanten nicht")                # nie erwartet
    res.steps.append(Step("Adjazenzmatrix von G", "Zeilen und Spalten in der Reihenfolge der Knoten von G.",
                          table=Table([""] + [str(x) for x in order], [[str(x)] + [str(v) for v in row] for x, row in zip(order, ma)]), rule="Adjazenzmatrix"))
    res.steps.append(Step("Adjazenzmatrix von G′", "Zeilen und Spalten in der Reihenfolge f(X): sie ist identisch mit der von G.",
                          table=Table([""] + [str(y) for y in ima], [[str(y)] + [str(v) for v in row] for y, row in zip(ima, mb_re)]), rule="Adjazenzmatrix"))
    res.steps.append(Step("Ergebnis", "Mit dieser Abbildung sind die Adjazenzmatrizen identisch: die Graphen sind isomorph.", items=[("isomorph", "ja")], rule="Definition 5"))
    res.summary = "isomorph, f: " + ", ".join(f"{x} ↦ {f[x]}" for x in order[:10]) + (" …" if len(order) > 10 else "")
    res.highlights = [("isomorph", "ja")]
    return res


def _sci(q: Fraction, digits: int = 3) -> str:
    if q == 0:
        return "0"
    e = len(str(q.numerator // q.denominator)) - 1 if q >= 1 else -len(str(q.denominator // q.numerator))
    mant = float(q / Fraction(10) ** e) if abs(e) < 300 else float(Fraction(q.numerator * 10 ** 600, q.denominator * 10 ** (e + 600)))
    if mant >= 10:
        mant, e = mant / 10, e + 1
    return f"{mant:.{digits}f}·10^{e}"


def isomorphism_time(n: int, seconds_per_check: float | str = "0.001") -> GraphResult:
    """
    Worst-Case-Zeit, um die Isomorphie zweier Graphen mit je n Knoten zu prüfen, wenn jede Abbildung f in ``seconds_per_check``
    Sekunden getestet wird (Aufgabe 12: n = 200, 0.001 s): im schlimmsten Fall alle n! Permutationen der Knoten, also
    n!·t Sekunden. ``value`` ist ein Wörterbuch (``abbildungen``, ``sekunden``, ``jahre`` als Brüche).

    >>> isomorphism_time(3, "1").value["abbildungen"]
    6
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 5000:
        raise ValueError("n muss eine ganze Zahl von 1 bis 5000 sein")
    t = Fraction(str(seconds_per_check))
    if t <= 0:
        raise ValueError("Die Prüfzeit muss positiv sein")
    perms = math.factorial(n)
    sec = perms * t
    year = Fraction(365 * 24 * 3600)
    yrs = sec / year
    res = _res(None, f"Isomorphie von zwei Graphen mit je {n} Knoten prüfen (Worst-Case)", f"{_sci(sec)} s ≈ {_sci(yrs)} Jahre",
               {"abbildungen": perms, "sekunden": sec, "jahre": yrs})
    res.steps.append(Step("Worst-Case", "Im schlimmsten Fall muss jede bijektive Abbildung V → V′ probiert werden: alle Permutationen ohne Wiederholung der Länge n.",
                          items=[("Anzahl Abbildungen", f"{n}! ≈ {_sci(Fraction(perms))}")], rule="Permutationen"))
    res.steps.append(Step("Zeit", "Jede Abbildung kostet die Prüfzeit (Nachbarschaft vergleichen).", items=[("n!·t", f"{_sci(Fraction(perms))}·{t} s ≈ {_sci(sec)} s")]))
    res.steps.append(Step("Jahre", "1 Jahr = 365·24·3600 s = 31 536 000 s.", items=[("Jahre", f"≈ {_sci(yrs)}")]))
    res.highlights = [("Sekunden", _sci(sec)), ("Jahre", _sci(yrs))]
    return res
