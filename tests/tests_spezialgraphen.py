#!/usr/bin/env python3
"""Tests für dmatkit.rechnen.spezialgraphen (Semesterwoche 12): python3 tests/tests_spezialgraphen.py

Soll-Werte aus unabhängigem Python (itertools, Brute Force) und, nur im Test, aus networkx (Planarität, Cliquen), falls installiert.
"""
import itertools
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from dmatkit.rechnen import spezialgraphen as SG
from dmatkit.rechnen.graphen import Graph, graph
from dmatkit.rechnen.spezialgraphen import (assignment, bipartite_check, clique_number, complete_bipartite, complete_graph, count_matchings,
                                            euler_formula, max_bipartite_edges, max_tree_nodes, perfect_matching, planar_bounds,
                                            planar_check, regular_graph, tree_check, tree_edge_count, tree_structure)

try:
    import networkx as nx
except ImportError:           # pragma: no cover
    nx = None

N = [0]


def ok(cond, msg=""):
    N[0] += 1
    assert cond, msg


def eq(a, b, msg=""):
    N[0] += 1
    assert a == b, f"{msg}: {a!r} != {b!r}"


def raises(exc, fn, *a, **k):
    N[0] += 1
    try:
        fn(*a, **k)
    except exc:
        return
    raise AssertionError(f"{exc.__name__} erwartet")


def shows(res):
    ok(isinstance(repr(res), str) and res._repr_html_().startswith("<style>") and isinstance(res.latex(), str))


rnd = random.Random(12)

# Aufgabe 1: regulär, vollständig
eq(regular_graph(10, 5).value, 25)
eq(regular_graph(4, 3).value, 6)
ok(not regular_graph(7, 3).exists and regular_graph(7, 3).value is None, "Lerngerüst 12 b")
ok(not regular_graph(5, 5).exists)
for n in range(1, 13):
    for k in range(0, n):
        r = regular_graph(n, k)
        eq(r.exists, (n * k) % 2 == 0, f"{n},{k}")
        if r.exists:
            ok(all(r.graph.degree(x) == k for x in r.graph.nodes) and r.graph.is_simple and len(r.graph.edges) == n * k // 2)
eq(regular_graph(10, 4).value, 20, "Aufgabe 3: zehn Teams, je vier Gegner: 20 Spiele")
shows(regular_graph(10, 5))
shows(regular_graph(7, 3))
for n in range(1, 10):
    eq(complete_graph(n).value, math.comb(n, 2))
    eq(len(complete_graph(n).graph.edges), math.comb(n, 2))
shows(complete_graph(5))

# Aufgabe 2: Cliquen
eq(clique_number(complete_graph(5).graph).number, 5)
eq(clique_number(complete_bipartite(3, 4).graph).number, 2, "bipartit: Cliquenzahl 2")
eq(clique_number("A-B, B-C, C-A, C-D").number, 3)
eq(clique_number(Graph([], nodes=["A", "B"])).number, 1)
eq(clique_number("A-B, B-C, C-D, D-A").clique and len(clique_number("A-B, B-C, C-D, D-A").clique), 2)
shows(clique_number("A-B, B-C, C-A, C-D"))
for _ in range(25):
    n = rnd.randint(2, 9)
    ed = rnd.sample(list(itertools.combinations(range(n), 2)), rnd.randint(0, n * (n - 1) // 2))
    G = Graph(ed, nodes=list(range(n)))
    cn = clique_number(G).number
    ref = max(len(c) for k in range(1, n + 1) for c in itertools.combinations(range(n), k) if all(G.has_edge(a, b) for a, b in itertools.combinations(c, 2)))
    eq(cn, ref, "Cliquenzahl gegen Brute Force")

# Aufgabe 4: perfektes Matching / Zuordnung
tabelle = {"A": [1, 3], "B": [1, 7], "C": [1, 2], "D": [1, 7, 3], "E": [2, 5], "F": [2, 4, 3], "G": [6, 3]}
a4 = assignment(tabelle)
ok(a4.possible and bool(a4))
ok(all(a4.assignment[p] in tabelle[p] for p in tabelle) and sorted(a4.assignment.values()) == [1, 2, 3, 4, 5, 6, 7], "gültige Zuordnung")
shows(a4)
servers = {"A1": ["S1", "S2", "S3"], "A2": ["S2", "S4"], "A3": ["S1", "S3", "S5"], "A4": ["S3", "S4", "S5"], "A5": ["S1", "S2", "S5"]}
a5 = assignment(servers)
ok(a5.possible and all(a5.assignment[p] in servers[p] for p in servers) and len(set(a5.assignment.values())) == 5)
bad = assignment({"A": [1], "B": [1], "C": [2, 3]})
ok(not bad.possible and bad.assignment is None and bad.hall is not None and sorted(bad.hall) == ["A", "B"], bad.reason)
bad2 = assignment({"A": [1], "B": [1], "C": [1]})
ok(not bad2.possible)
ok(not perfect_matching("A-B, B-C, C-D, D-E").exists and "ungerade" in perfect_matching("A-B, B-C, C-D, D-E").reason)
ok(perfect_matching("A-B, B-C, C-D, D-A").exists)
ok(not perfect_matching("A-B, A-C, A-D, A-E").exists, "Stern")
# gegen Brute Force
for _ in range(40):
    n = rnd.choice([2, 4, 6, 8])
    ed = rnd.sample(list(itertools.combinations(range(n), 2)), rnd.randint(0, min(n * (n - 1) // 2, 12)))
    G = Graph(ed, nodes=list(range(n)))

    def has_pm(vs, es):
        if not vs:
            return True
        v = vs[0]
        return any(has_pm([u for u in vs if u not in e], es) for e in es if v in e and all(u in vs for u in e))
    pm = perfect_matching(G)
    eq(pm.exists, has_pm(list(range(n)), [tuple(e) for e in ed]), f"Matching {ed}")
    if pm.exists:
        ok(sorted(v for e in pm.matching for v in e) == list(range(n)) and all(G.has_edge(*e) for e in pm.matching))
# Aufgabe 5
eq([count_matchings(4, k).value for k in range(4)], [1, 6, 3, 0])
eq(count_matchings(6, 3).value, 15)
eq(count_matchings(8, 2).value, math.comb(8, 2) * math.comb(6, 2) // 2)
eq(count_matchings(5, 0).value, 1)
shows(count_matchings(6, 2))

# Aufgaben 6 bis 8: bipartit
ok(bipartite_check("A-B, B-C, C-D, D-A").bipartite)
c = bipartite_check("A-B, B-C, C-A")
ok(not c.bipartite and len(c.odd_cycle) % 2 == 1 and set(c.odd_cycle) == {"A", "B", "C"})
c5 = bipartite_check("1-2, 2-3, 3-4, 4-5, 5-1")
ok(not c5.bipartite and len(c5.odd_cycle) == 5)
ok(bipartite_check(complete_bipartite(3, 3).graph).bipartite)
bp = bipartite_check("A-B, B-C, D-E")
ok(bp.bipartite and all(not ((a in bp.L) == (b in bp.L)) for a, b in bp.graph.edges))
shows(c) and shows(bp)
for _ in range(40):
    n = rnd.randint(2, 8)
    ed = rnd.sample(list(itertools.combinations(range(n), 2)), rnd.randint(0, min(12, n * (n - 1) // 2)))
    G = Graph(ed, nodes=list(range(n)))
    ref = any(all((a in S) != (b in S) for a, b in ed) for k in range(n + 1) for S in map(set, itertools.combinations(range(n), k)))
    eq(bipartite_check(G).bipartite, ref, f"bipartit {ed}")
eq(complete_bipartite(3, 4).value, 12)
eq(len(complete_bipartite(3, 4).graph.edges), 12)
for n in range(2, 15):
    eq(max_bipartite_edges(n).value, max(a * (n - a) for a in range(1, n)))
    eq(max_bipartite_edges(n).value, n * n // 4)
# Aufgabe 7: Gradsummen in L und R sind gleich (immer |E|), ihre Summe gerade; die Summe in L allein muss nicht gerade sein
kb = complete_bipartite(3, 3)
eq(sum(kb.graph.degree(x) for x in kb.L), sum(kb.graph.degree(x) for x in kb.R))
eq(sum(kb.graph.degree(x) for x in kb.L), 9, "9 ist ungerade: Behauptung b) falsch")

# Aufgabe 10 und 11: Euler, Schranken
eq(euler_formula(V=8, E=11).value, 5, "Lerngerüst 12 e: 5 Flächen, 4 Weiden")
eq(euler_formula(V=6, F=8).value, 12)
eq(euler_formula(E=9, F=6).value, 5)
ok(euler_formula(V=8, E=11, F=5).value is True and euler_formula(V=8, E=11, F=6).value is False)
raises(ValueError, euler_formula, V=3)
shows(euler_formula(V=8, E=11))
pb = planar_bounds(V=6, E=9, triangle_free=True)
ok(pb.value["erfuellt"] is False and pb.value["max_kanten"] == 8)
ok(planar_bounds(V=6, E=12).value["erfuellt"] is True and planar_bounds(V=6, E=12).value["max_kanten"] == 12)
shows(pb)
shows(planar_bounds())

# Aufgabe 9 und 12: planar
ok(planar_check(complete_graph(4).graph).planar)
ok(not planar_check(complete_graph(5).graph).planar)
k33 = planar_check(complete_bipartite(3, 3).graph)
ok(not k33.planar and "2·|V| − 4" in "".join(s.detail for s in k33.steps), "Utilities: Schranke ohne Dreiecke")
eq(planar_check(complete_graph(4).graph).faces, 4)
eq(planar_check(Graph([(i, (i + 1) % 6) for i in range(6)])).faces, 2)
# New England (Seite 7): 7 Knoten, 11 Kanten, 6 Flächen
ne = graph("VT-NH, VT-MA, VT-NY, NH-ME, NH-MA, ME-MA, NY-MA, NY-CT, CT-MA, MA-RI, CT-RI")
nr = planar_check(ne)
ok(nr.planar and nr.faces == 2 - 7 + 11 == 6)
shows(nr) and shows(k33)
# Petersen: Kantenschranke genügt, nicht planar
pet = Graph([(i, (i + 1) % 5) for i in range(5)] + [(i, i + 5) for i in range(5)] + [(5 + i, 5 + (i + 2) % 5) for i in range(5)])
ok(not planar_check(pet).planar and 15 <= 3 * 10 - 6)
# Würfel, Rad und Zufallsgraphen gegen networkx
cube = Graph([(a, b) for a, b in itertools.combinations(range(8), 2) if bin(a ^ b).count("1") == 1])
ok(planar_check(cube).planar)
if nx is not None:
    for _ in range(400):
        n = rnd.randint(3, 10)
        allp = list(itertools.combinations(range(n), 2))
        ed = rnd.sample(allp, rnd.randint(0, min(len(allp), 3 * n - 4)))
        ref = nx.check_planarity(nx.Graph(ed))[0] if ed else True
        eq(planar_check(Graph(ed, nodes=list(range(n)))).planar, ref, f"planar {n} {ed}")
    # Einbettungsverfahren allein (ohne Kantenschranke) gegen networkx
    for _ in range(300):
        n = rnd.randint(4, 9)
        allp = list(itertools.combinations(range(n), 2))
        ed = rnd.sample(allp, rnd.randint(n, min(len(allp), 3 * n - 6 + 3)))
        G = Graph(ed, nodes=list(range(n)))
        got = all(SG._embeds([tuple(e) for e in blk]) for blk in SG._blocks(G))
        eq(got, nx.check_planarity(nx.Graph(ed))[0], f"DMP {ed}")
else:
    print("(networkx fehlt: Planaritätsproben gegen networkx übersprungen)")

# Aufgabe 14 bis 16: Bäume
trees = {1: "A-B, A-E, C-D, D-F", 2: "A-C, B-C, B-E, C-F, D-E", 3: "A-D, B-E, B-F, C-D, C-F", 4: "A-C, A-D, A-F, B-F, C-E, C-F"}
ok([tree_check(trees[i]).is_tree for i in (1, 2, 3, 4)] == [False, True, True, False], "Aufgabe 16")
ok(not tree_check(trees[1]).connected and tree_check(trees[1]).acyclic)
ok(tree_check(trees[4]).connected and not tree_check(trees[4]).acyclic and set(tree_check(trees[4]).cycle) == {"A", "C", "F"})
shows(tree_check(trees[1])) and shows(tree_check(trees[2]))
for _ in range(60):
    n = rnd.randint(1, 12)
    # zufälliger Baum: jeder Knoten i > 0 hängt an einem früheren
    ed = [(i, rnd.randrange(i)) for i in range(1, n)]
    G = Graph(ed, nodes=list(range(n)))
    ok(tree_check(G).is_tree and len(G.edges) == n - 1 == tree_edge_count(n).value)
    if n >= 3:
        ed2 = ed + [rnd.choice([p for p in itertools.combinations(range(n), 2) if p not in {tuple(sorted(e)) for e in ed}] or [(0, 1)])]
        if len(set(map(lambda e: tuple(sorted(e)), ed2))) == len(ed2):
            ok(not tree_check(Graph(ed2, nodes=list(range(n)))).is_tree, "eine Kante mehr: kein Baum")
    if n >= 2:
        ok(not tree_check(Graph(ed[:-1], nodes=list(range(n)))).is_tree, "eine Kante weniger: kein Baum")
# Seite 11: Baum mit Wurzel A
bm = graph("A-B, A-C, C-D, C-E, E-F, E-G, E-H, G-I")
ts = tree_structure(bm, "A")
eq(ts.depth, {"A": 0, "B": 1, "C": 1, "D": 2, "E": 2, "F": 3, "G": 3, "H": 3, "I": 4})
eq(ts.parent["E"], "C") and eq(ts.children["E"], ["F", "G", "H"]) and eq(ts.siblings["E"], ["D"])
eq(ts.inner, ["A", "C", "E", "G"], "innere Knoten inkl. Wurzel (Abbildung Seite 11)")
eq(ts.leaves, ["B", "D", "F", "H", "I"])
eq(tree_structure(bm, "E").depth["J" if False else "A"], 2, "andere Wurzel")
shows(ts)
# Lerngerüst 12 (g): Adjazenzmatrix, Wurzel C
M = [[0, 0, 1, 0, 0, 0, 1, 0], [0, 0, 0, 1, 0, 0, 0, 0], [1, 0, 0, 1, 0, 1, 0, 0], [0, 1, 1, 0, 0, 0, 0, 1],
     [0, 0, 0, 0, 0, 0, 0, 1], [0, 0, 1, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 1, 1, 0, 0, 0]]
tg = tree_structure(Graph.from_adjacency_matrix(M, list("ABCDEFGH")), "C")
eq(tg.inner, ["A", "C", "D", "H"])
eq(tg.children["D"], ["B", "H"])
eq(tg.siblings["A"], ["D", "F"])
eq(tg.parent["E"], "H")
raises(ValueError, tree_structure, trees[1], "A")
raises(ValueError, tree_structure, trees[2], "Z")
# Aufgabe 15 und Lerngerüst (f)
eq(max_tree_nodes(3, 8).value, 9841)
eq(max_tree_nodes(4, 3).leaves, 64)
eq(max_tree_nodes(2, 3).value, 15)
eq(max_tree_nodes(1, 5).value, 6)
for k in range(1, 5):
    for d in range(0, 5):
        eq(max_tree_nodes(k, d).value, sum(k ** i for i in range(d + 1)))
shows(max_tree_nodes(3, 8))
shows(tree_edge_count(10))

# Eingaben prüfen
raises(ValueError, planar_check, graph("A>B"))
raises(ValueError, planar_check, graph([("A", "A"), ("A", "B")]))
raises(ValueError, regular_graph, -1, 2)
raises(ValueError, complete_graph, 0)

print(f"tests_spezialgraphen.py: {N[0]} Prüfungen bestanden")
