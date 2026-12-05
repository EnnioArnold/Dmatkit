#!/usr/bin/env python3
"""Tests für dmatkit.grafik.plots_graph (Relationen und Graphen zeichnen) — laufen ohne Bildschirm: python3 tests/tests_plots_graph.py"""
import os
import sys

os.environ["MPLBACKEND"] = "Agg"
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_here, '..', '..'))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

from dmatkit.grafik import plots as P  # noqa: E402
from dmatkit.grafik.plots_graph import plot_graph, plot_hasse, plot_relation  # noqa: E402
from dmatkit.rechnen import relationen as RL  # noqa: E402
from dmatkit.rechnen import spezialgraphen as SG  # noqa: E402
from dmatkit.rechnen.graphen import Graph, graph  # noqa: E402

SHOTS = os.path.join(_here, "shots")
os.makedirs(SHOTS, exist_ok=True)
N = [0]


def ok(cond, msg=""):
    N[0] += 1
    assert cond, msg


def raises(exc, fn, *a, **k):
    N[0] += 1
    try:
        fn(*a, **k)
    except exc:
        return
    raise AssertionError(f"{exc.__name__} erwartet")


def fig_ok(fig, name=None):
    ok(isinstance(fig, Figure))
    fig.canvas.draw()
    if name:
        fig.savefig(os.path.join(SHOTS, name + ".png"), dpi=70)


ok(P.plot_graph is plot_graph and P.plot_hasse is plot_hasse and P.plot_relation is plot_relation, "Kurznamen in plots")
R = {("a", "d"), ("b", "a"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "c")}
fig_ok(plot_relation(R, list("abcd")), "rel_a2")
fig_ok(plot_relation(R, list("abcd"), dark=True), "rel_a2_d")
fig_ok(RL.relation_closure(R, "transitiv").figure(), "rel_closure")
fig_ok(plot_relation({(1, "x"), (1, "y"), (2, "y")}, [1, 2, 3], ["x", "y"]), "rel_ab")
fig_ok(plot_relation([], [1, 2]))
fig_ok(RL.equivalence_classes(RL.make_relation("x % 3 == y % 3", range(1, 10))).figure(), "klassen")
fig_ok(RL.residue_classes(12).figure())
fig_ok(RL.hasse_diagram(RL.make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12])).figure(), "hasse")
fig_ok(RL.hasse_diagram(RL.make_relation("Teilmenge", RL.power_set({1, 2, 3}))).figure(), "hasse_p3")
fig_ok(plot_hasse(RL.make_relation("kleiner", [1, 2, 3, 4, 5]).relation, [1, 2, 3, 4, 5], dark=True))
fig_ok(plot_hasse([(1, 1)], [1]))
raises(ValueError, plot_hasse, [(1, 2), (2, 1)], [1, 2])
raises(ValueError, plot_relation, "kein Paar", [1])
raises(ValueError, plot_relation, [(1, 2)], [1, 2], figsize=(0, 0))

fig_ok(plot_graph("A-B, B-C, C-A, C-D"), "graph")
fig_ok(plot_graph("A-B, B-C, C-A, C-D", highlight_nodes="ABC", highlight_edges=[("A", "B")], edge_numbers=True, dark=True))
d = graph([("C", "A"), ("A", "B"), ("B", "C"), ("B", "D"), ("C", "E"), ("E", "C")], directed=True)
fig_ok(plot_graph(d, edge_numbers=True), "digraph")
fig_ok(plot_graph(Graph([("A", "A"), ("A", "B"), ("A", "B"), ("B", "C")])), "multigraph")
fig_ok(plot_graph(SG.complete_bipartite(3, 3).graph, layout="bipartite"), "k33")
fig_ok(plot_graph(SG.regular_graph(10, 3).graph, layout="spring"))
fig_ok(plot_graph(Graph([], nodes=["A"])))
fig_ok(plot_graph("A-B, A-C, C-D, C-E, E-F, E-G", layout="tree", root="A"), "baum")
fig_ok(SG.tree_structure("A-B, A-C, C-D, C-E", "C").figure())
fig_ok(SG.clique_number("A-B, B-C, C-A, C-D").figure())
fig_ok(SG.bipartite_check("A-B, B-C, C-A").figure())
fig_ok(SG.bipartite_check("A-B, B-C, C-D, D-A").figure())
fig_ok(SG.assignment({"A": [1, 2], "B": [1]}).figure())
fig_ok(SG.perfect_matching("A-B, B-C, C-D, D-A").figure())
fig_ok(SG.complete_graph(6).figure())
raises(ValueError, plot_graph, "A-B, B-C, C-A", layout="bipartite")
raises(ValueError, plot_graph, "A-B", layout="quer")
raises(ValueError, plot_graph, Graph(list(zip(range(70), range(1, 71)))))
raises(ValueError, plot_graph, "A-B", layout="tree", root="Z")

print(f"tests_plots_graph.py: {N[0]} Prüfungen bestanden")
