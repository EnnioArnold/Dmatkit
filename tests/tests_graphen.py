#!/usr/bin/env python3
"""Tests für dmatkit.rechnen.graphen (Semesterwoche 11): python3 tests/tests_graphen.py

Soll-Werte stammen aus den handschriftlichen Lösungen in der Serie-11-PDF (Aufgaben 1 bis 14) oder aus unabhängigem Python.
"""
import itertools
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from dmatkit.rechnen import graphen as GR
from dmatkit.rechnen.graphen import (Graph, adjacency_list, adjacency_matrix, average_degree, degrees_from_matrices, edge_incidence, graph,
                                     graph_info, graph_storage, handshake, incidence_matrix, is_isomorphic, isomorphism_time,
                                     lookup_costs, neighborhood, parse_graph)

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


# Aufgabe 1: soziales Netzwerk
g1 = graph("A-B, B-C, C-D, C-A, E-F, F-G, G-H, H-E, I-J, J-K, K-L, K-J".replace(", K-J", ""))
eq(g1.nodes, list("ABCDEFGHIJKL"))
eq(len(g1.edges), 11)
info = graph_info(g1)
ok(info.value["einfach"] and not g1.loops and not g1.parallel)
shows(info)
# Definition 1: Schleifen und parallele Kanten
m = graph([("A", "A"), ("A", "B"), ("B", "A"), ("A", "B")], directed=False)
eq(m.loops, [("A", "A")])
eq(m.parallel, [[2, 3, 4]])
ok(not m.is_simple)
md = graph([("A", "B"), ("B", "A")], directed=True)
ok(md.is_simple and not md.parallel, "gegenläufig ist nicht parallel")
raises(ValueError, adjacency_matrix, m)

# Aufgabe 4: Strassennetz, Nachbarschaft und Grad
us = graph([("LA", "LC"), ("LC", "J"), ("LC", "T"), ("J", "DB"), ("T", "O"), ("DB", "O")])
nb = neighborhood(us).value
eq(nb["LA"], {"N": ["LC"], "g": 1})
eq(nb["LC"]["g"], 3)
eq(set(nb["LC"]["N"]), {"LA", "J", "T"})
eq({k: v["g"] for k, v in nb.items()}, {"LA": 1, "LC": 3, "J": 2, "T": 2, "DB": 2, "O": 2})
shows(neighborhood(us))
eq(neighborhood(us, "J").value["J"]["g"], 2)
raises(ValueError, neighborhood, us, "Z")

# Aufgabe 5: gerichteter Graph (Kanten 1 bis 11 laut Lösung)
pos_ = "ABBCCDEEFFH"
neg_ = "BCEDEGBFEHG"
d5 = graph(list(zip(pos_, neg_)), directed=True, nodes=list("ABCDEFGH"))
nd = neighborhood(d5).value
eq({x: (set(v["N_in"]), set(v["N_out"])) for x, v in nd.items()},
   {"A": (set(), {"B"}), "B": ({"A", "E"}, {"C", "E"}), "C": ({"B"}, {"D", "E"}), "D": ({"C"}, {"G"}), "E": ({"B", "C", "F"}, {"B", "F"}),
    "F": ({"E"}, {"E", "H"}), "G": ({"D", "H"}, set()), "H": ({"F"}, {"G"})})
eq([nd[x]["g_in"] for x in "ABCDEFGH"], [0, 2, 1, 1, 3, 1, 2, 1])
eq([nd[x]["g_out"] for x in "ABCDEFGH"], [1, 2, 2, 1, 2, 2, 0, 1])
eq(edge_incidence(d5).value[4], (5, ("C", "E")))
shows(neighborhood(d5))

# Aufgabe 6 bis 8: Handshaking
hs = graph("A-B, B-C, B-E, C-E, D-G, E-F, G-H")
eq(handshake(hs).value["Summe"], 14)
eq(sorted(handshake(hs).value["ungerade"]), ["A", "B", "D", "E", "F", "H"])
shows(handshake(hs))
rnd = random.Random(11)
for _ in range(40):
    n = rnd.randint(2, 12)
    ed = rnd.sample(list(itertools.combinations(range(n), 2)), rnd.randint(0, n * (n - 1) // 2))
    G = Graph(ed, nodes=list(range(n)))
    hr = handshake(G)
    eq(hr.value["Summe"], 2 * len(ed))
    ok(len(hr.value["ungerade"]) % 2 == 0)
    gd = Graph([(a, b) for a, b in ed] + [(b, a) for a, b in ed[:3]], nodes=list(range(n)), directed=True)
    h2 = handshake(gd).value
    eq(h2["Summe_in"], h2["Summe_out"])
eq(average_degree(100, 250).value, 5)
eq(average_degree(25, 1000).value, 80)
ok(average_degree(25, 1000).warnings, "1000 > 300: parallele Kanten nötig")
ok(not average_degree(25, 100).warnings)

# Aufgabe 9: vier Graphen, Lösungen von Hand
E1 = [("A", "B"), ("B", "C"), ("B", "E"), ("C", "D"), ("C", "E"), ("D", "E"), ("D", "G"), ("E", "F"), ("F", "H"), ("G", "H")]
L1 = [["B"], ["A", "C", "E"], ["B", "D", "E"], ["C", "E", "G"], ["B", "C", "D", "F"], ["E", "H"], ["D", "H"], ["F", "G"]]
G1 = Graph(E1, nodes=list("ABCDEFGH"))
eq(adjacency_list(G1).value, dict(zip("ABCDEFGH", L1)))
A1 = [[0, 1, 0, 0, 0, 0, 0, 0], [1, 0, 1, 0, 1, 0, 0, 0], [0, 1, 0, 1, 1, 0, 0, 0], [0, 0, 1, 0, 1, 0, 1, 0],
      [0, 1, 1, 1, 0, 1, 0, 0], [0, 0, 0, 0, 1, 0, 0, 1], [0, 0, 0, 1, 0, 0, 0, 1], [0, 0, 0, 0, 0, 1, 1, 0]]
eq(adjacency_matrix(G1).value, A1)
I1 = incidence_matrix(G1).value
eq([sum(r) for r in I1], [len(L) for L in L1], "Zeilensumme Inzidenz = Grad")
eq(I1[0], [1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
eq(I1[4], [0, 0, 1, 0, 1, 1, 0, 1, 0, 0])
E2 = [("A", "H"), ("B", "D"), ("B", "E"), ("C", "H"), ("C", "E"), ("E", "F"), ("F", "G")]
L2 = [["H"], ["D", "E"], ["E", "H"], ["B"], ["B", "C", "F"], ["E", "G"], ["F"], ["A", "C"]]
G2 = Graph(E2, nodes=list("ABCDEFGH"))
eq(adjacency_list(G2).value, dict(zip("ABCDEFGH", L2)))
E3 = [("A", "B"), ("A", "C"), ("B", "H"), ("B", "E"), ("C", "D"), ("C", "H"), ("D", "G"), ("D", "H"), ("E", "B"), ("G", "F")]
G3 = Graph(E3, nodes=list("ABCDEFGH"), directed=True)
eq(adjacency_list(G3).value, dict(zip("ABCDEFGH", [["B", "C"], ["E", "H"], ["D", "H"], ["G", "H"], ["B"], [], ["F"], []])))
I3 = incidence_matrix(G3).value
eq(I3[1], [-1, 0, 1, 1, 0, 0, 0, 0, -1, 0])
eq(I3[7], [0, 0, -1, 0, 0, -1, 0, -1, 0, 0])
eq(I3[5], [0] * 9 + [-1])
G4 = Graph([("A", "B"), ("A", "D"), ("A", "C"), ("D", "A")], nodes=list("ABCD"), directed=True)
eq(adjacency_list(G4).value, {"A": ["B", "C", "D"], "B": [], "C": [], "D": ["A"]})
eq(adjacency_matrix(G4).value, [[0, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0]])
eq(incidence_matrix(G4).value, [[1, 1, 1, -1], [-1, 0, 0, 0], [0, 0, -1, 0], [0, -1, 0, 1]])
for G in (G1, G2, G3, G4):
    shows(graph_storage(G))
    d = degrees_from_matrices(G)           # Aufgabe 10: wirft, wenn Zeilensummen nicht stimmen
    shows(d)
    A = adjacency_matrix(G).value
    eq(sorted(Graph.from_adjacency_matrix(A, G.nodes, G.directed).edges), sorted((tuple(sorted(e)) if not G.directed else e) for e in G.edges))
eq(sorted(Graph.from_adjacency_list(dict(zip("ABCDEFGH", L1))).edges), sorted(E1))
raises(ValueError, Graph.from_adjacency_matrix, [[0, 1], [0, 0]])               # ungerichtet, nicht symmetrisch

# Aufgabe 11: Worst-Case je Speichervariante
lc = lookup_costs(G1, "E", "B").value
eq(lc[("A", "Adjazenzliste")], 3)                      # g(Y), Y = B
eq(lc[("B", "Adjazenzliste")], 4)                      # g(X), X = E
eq((lc[("A", "Adjazenzmatrix")], lc[("B", "Adjazenzmatrix")]), (1, 8))
eq((lc[("A", "Inzidenzmatrix")], lc[("B", "Inzidenzmatrix")]), (10, 10 * 7))
shows(lookup_costs(G1))

# Aufgabe 12: 200!·0.001 s (die Lösung vergisst den Faktor 0.001 und kommt auf 10³⁷⁴ s bzw. 2.5·10³⁶⁷ Jahre)
t = isomorphism_time(200, "0.001")
eq(t.value["abbildungen"], math.factorial(200))
sec_log = math.log10(t.value["sekunden"].numerator) - math.log10(t.value["sekunden"].denominator)
yrs_log = math.log10(t.value["jahre"].numerator) - math.log10(t.value["jahre"].denominator)
ok(abs(sec_log - (math.lgamma(201) / math.log(10) - 3)) < 1e-9, "log10(200!·0.001)")
ok(abs(sec_log - 371.8969) < 1e-3 and abs(yrs_log - 364.398) < 1e-3, (sec_log, yrs_log))
ok("7.887" in t.summary and "10^371" in t.summary and "10^364" in t.summary, t.summary)
eq(isomorphism_time(3, "1").value["sekunden"], 6)
shows(t)
raises(ValueError, isomorphism_time, 0)

# Aufgabe 13: Petersen-Graph (Matrix aus der Lösung) und f
# unabhängig aufgeschrieben: äusserer Kreis A-B-C-D-E, Speichen A-F B-G C-H D-I E-J, innerer Stern F-H, H-J, J-G, G-I, I-F
P = [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("E", "A"), ("A", "F"), ("B", "G"), ("C", "H"), ("D", "I"), ("E", "J"),
     ("F", "H"), ("H", "J"), ("J", "G"), ("G", "I"), ("I", "F")]
f13 = dict(zip("ABCDEFGHIJ", [1, 2, 3, 4, 5, 0, 7, 9, 6, 8]))
Pa = Graph(P, nodes=list("ABCDEFGHIJ"))
Pb = Graph([(f13[a], f13[b]) for a, b in P], nodes=[1, 2, 3, 4, 5, 0, 7, 9, 6, 8])
iso = is_isomorphic(Pa, Pb)
ok(iso.isomorphic and bool(iso))
ok(all(Pa.has_edge(a, b) == Pb.has_edge(iso.mapping[a], iso.mapping[b]) for a in Pa.nodes for b in Pa.nodes), "gefundenes f erhält die Kanten")
ok(len(set(iso.mapping.values())) == 10)
shows(iso)
# Graph 3 der Aufgabe: nicht alle Grade 3
star = graph("A-B, A-C, A-D, A-E, B-C, C-D, D-E, E-F, F-G, G-H")
ok(not is_isomorphic(Pa, star).isomorphic)

# Aufgabe 14: vier Graphen
H1 = graph("A-B, A-C, A-E, B-D, B-F, C-D, C-G, D-H, E-F, E-G, F-H, G-H")
H2 = graph("J-O, J-P, J-L, O-I, O-M, P-I, P-K, I-N, L-M, L-K, M-N, K-N")
H3 = graph("B-G, B-C, B-A, G-A, G-F, C-D, A-D, A-E, F-E, D-E")
H4 = graph("J-K, K-M, M-H, J-L, L-M, L-H, L-N, N-I, H-I")
ok(is_isomorphic(H1, H2).isomorphic)
ok(not is_isomorphic(H3, H4).isomorphic and "Anzahl" in is_isomorphic(H3, H4).reason)
eq(is_isomorphic("A-B, B-C, C-D", "A-B, A-C, A-D").reason, "verschiedene Gradlisten")
ok(not is_isomorphic(H1, H3).isomorphic and "Anzahl" in is_isomorphic(H1, H3).reason)
eq(sorted(H3.degree(x) for x in H3.nodes), [2, 2, 3, 3, 3, 3, 4])
eq(sorted(H4.degree(x) for x in H4.nodes).count(2), 4)
# gleiche Gradliste, nicht isomorph: C6 gegen zwei Dreiecke
c6 = graph("1-2, 2-3, 3-4, 4-5, 5-6, 6-1")
t2 = graph("A-B, B-C, C-A, D-E, E-F, F-D")
r = is_isomorphic(c6, t2)
ok(not r.isomorphic and "Kanten" in r.reason)
# Lerngerüst 11 (c): C5 und Stern, zweites Paar
ok(is_isomorphic("A-B, B-C, C-D, D-E, E-A", "1-4, 4-2, 2-5, 5-3, 3-1").isomorphic)
ok(is_isomorphic("A-B, A-D, A-E, B-C, B-D, B-E, C-D, D-E", "1-5, 1-4, 1-3, 2-5, 2-3, 3-5, 3-4, 4-5").isomorphic)
# Zufall: umbenannte Graphen sind isomorph; ein verschobenes Kantenpaar meist nicht
for _ in range(60):
    n = rnd.randint(2, 9)
    allp = list(itertools.combinations(range(n), 2))
    ed = rnd.sample(allp, rnd.randint(0, len(allp)))
    perm = list(range(n))
    rnd.shuffle(perm)
    a = Graph(ed, nodes=list(range(n)))
    b = Graph([(perm[x], perm[y]) for x, y in ed], nodes=list(range(n)))
    ok(is_isomorphic(a, b).isomorphic)
    dirs = Graph(ed + [(y, x) for x, y in ed[:2]], nodes=list(range(n)), directed=True)
    dperm = Graph([(perm[x], perm[y]) for x, y in dirs.edges], nodes=list(range(n)), directed=True)
    ok(is_isomorphic(dirs, dperm).isomorphic)
raises(ValueError, is_isomorphic, graph("A-B"), graph("A>B"))

# Parser
eq(parse_graph("A-B, B-C, D").nodes, list("ABCD"))
ok(parse_graph("A>B, B->C").directed)
eq(parse_graph("1-2, 2-3").edges, [(1, 2), (2, 3)])
raises(ValueError, parse_graph, "A-B, B>C")
raises(ValueError, parse_graph, "")
raises(ValueError, Graph, [("A", "B", "C")])
raises(ValueError, Graph, [("A", "B")], nodes=["A"])

print(f"tests_graphen.py: {N[0]} Prüfungen bestanden")
