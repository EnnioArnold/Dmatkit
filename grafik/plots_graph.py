#!/usr/bin/env python3
"""
Zeichnungen zu Relationen (SW10) und Graphen (SW11, SW12): Pfeildiagramm einer Relation, Hasse-Diagramm, Graph (ungerichtet,
gerichtet, bipartit, Baum). Farben und Schrift kommen aus `plots` (also aus design.py): Original in der Tinte `fg`, Hervorhebung
(ergänzte Paare, Clique, Matching, gewählte Wurzel) im Akzent `accent`, Hilfslinien gestrichelt in `muted`.

    plot_relation(make_relation("kleiner", [1, 2, 3, 4]).relation, [1, 2, 3, 4])
    plot_relation(R, [1, 2, 3], highlight=relation_closure(R, "transitiv").added)
    plot_hasse(make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12]).relation, [1, 2, 3, 4, 6, 8, 12])
    plot_graph("A-B, B-C, C-A, C-D", highlight_nodes="ABC")
    plot_graph(complete_bipartite(3, 3).graph, layout="bipartite")
    plot_graph(tree, layout="tree", root="C")

Jede Funktion gibt eine `matplotlib.figure.Figure` zurück (kein pyplot-Zustand), mit `dark=True` die dunkle Variante.
"""

from __future__ import annotations

import math

import numpy as np

from .plots import _check_size, _esc, _new_figure, _style

__all__ = ["plot_relation", "plot_hasse", "plot_graph"]

MAX_DRAW_NODES = 60
MAX_DRAW_EDGES = 400


# ==========================================================================
# Layouts: Knoten -> (x, y) im Bereich 0..1
# ==========================================================================

def _circle(nodes):
    n = len(nodes)
    if n == 1:
        return {nodes[0]: (0.5, 0.5)}
    return {v: (0.5 + 0.5 * math.cos(math.pi / 2 - 2 * math.pi * i / n), 0.5 + 0.5 * math.sin(math.pi / 2 - 2 * math.pi * i / n)) for i, v in enumerate(nodes)}


def _columns(left, right):
    def col(vs, x):
        k = len(vs)
        return {v: (x, 0.5 if k == 1 else 1 - i / (k - 1)) for i, v in enumerate(vs)}
    pos = col(left, 0.0)
    pos.update(col(right, 1.0))
    return pos


def _tree_pos(G, root):
    adj = {v: [] for v in G.nodes}
    for a, b in G.edges:
        adj[a].append(b)
        adj[b].append(a)
    depth, parent, order = {root: 0}, {root: None}, [root]
    for x in order:
        for y in adj[x]:
            if y not in depth:
                depth[y], parent[y] = depth[x] + 1, x
                order.append(y)
    for v in G.nodes:                                # nicht erreichbare Knoten: unter dem Baum in einer Reihe
        if v not in depth:
            depth[v], parent[v] = max(depth.values()) + 1, None
    kids = {v: [] for v in G.nodes}
    for v in G.nodes:
        if parent[v] is not None:
            kids[parent[v]].append(v)
    xs, nxt = {}, [0.0]

    def place(v):
        if not kids[v]:
            xs[v] = nxt[0]
            nxt[0] += 1
        else:
            for c in kids[v]:
                place(c)
            xs[v] = (xs[kids[v][0]] + xs[kids[v][-1]]) / 2
    place(root)
    for v in G.nodes:
        if parent[v] is None and v != root:
            place(v)
    w, h = max(max(xs.values()), 1), max(max(depth.values()), 1)
    return {v: (xs[v] / w, 1 - depth[v] / h) for v in G.nodes}


def _spring(G):
    n = len(G.nodes)
    if n == 1:
        return {G.nodes[0]: (0.5, 0.5)}
    ix = {v: i for i, v in enumerate(G.nodes)}
    rng = np.random.RandomState(7)
    pos = rng.rand(n, 2)
    k = math.sqrt(1.0 / n)
    t = 0.1
    for _ in range(300):
        d = pos[:, None, :] - pos[None, :, :]
        dist = np.maximum(np.linalg.norm(d, axis=2), 1e-3)
        force = (k * k / dist ** 2)[:, :, None] * d
        disp = force.sum(axis=1)
        for a, b in G.edges:
            i, j = ix[a], ix[b]
            if i == j:
                continue
            delta = pos[i] - pos[j]
            dd = max(np.linalg.norm(delta), 1e-3)
            f = delta * dd / k
            disp[i] -= f
            disp[j] += f
        length = np.maximum(np.linalg.norm(disp, axis=1), 1e-9)
        pos += disp / length[:, None] * np.minimum(length, t)[:, None]
        t *= 0.985
    lo, hi = pos.min(axis=0), pos.max(axis=0)
    pos = (pos - lo) / np.maximum(hi - lo, 1e-9)
    return {v: (float(pos[ix[v], 0]), float(pos[ix[v], 1])) for v in G.nodes}


def _layout(G, layout, parts, root):
    if layout == "circle":
        return _circle(G.nodes)
    if layout == "bipartite":
        if parts is None:
            from ..rechnen.spezialgraphen import _bipartition
            part, _ = _bipartition(G)
            if part is None:
                raise ValueError("layout='bipartite': der Graph ist nicht bipartit")
            parts = part
        L, R = [v for v in G.nodes if v in set(parts[0])], [v for v in G.nodes if v in set(parts[1])]
        return _columns(L, R)
    if layout == "tree":
        r = G.nodes[0] if root is None else root
        if r not in G.nodes:
            raise ValueError(f"Die Wurzel {r} gehört nicht zum Graphen")
        return _tree_pos(G, r)
    if layout == "spring":
        return _spring(G)
    raise ValueError("layout muss 'circle', 'bipartite', 'tree' oder 'spring' sein")


# ==========================================================================
# Zeichnen
# ==========================================================================

def _draw(ax, th, pos, nodes, edges, *, directed, radius, hi_nodes=(), hi_edges=(), edge_numbers=False, dashed_edges=(), label=str, font=11):
    """Knoten, Kanten (Pfeile/Linien/Schleifen, Bögen für parallele und gegenläufige Kanten), Beschriftung. Datenkoordinaten."""
    from matplotlib.patches import Circle, FancyArrowPatch
    hi_e = {e if directed else frozenset(e) for e in hi_edges}
    dash_e = {e if directed else frozenset(e) for e in dashed_edges}
    hi_n = set(hi_nodes)
    disc = {}
    for v in nodes:
        on = v in hi_n
        c = Circle(pos[v], radius, facecolor=th["accent"] if on else th["soft"], edgecolor=th["accent"] if on else th["fg"], linewidth=1.4, zorder=5)
        ax.add_patch(c)
        disc[v] = c
    both = {(a, b) for a, b in edges if a != b}
    seen: dict = {}
    for j, (a, b) in enumerate(edges):
        key = (a, b) if directed else frozenset((a, b))
        k = seen.get(key, 0)
        seen[key] = k + 1
        hi = key in hi_e
        col = th["accent"] if hi else th["fg"]
        lw = 2.6 if hi else 1.4
        ls = (0, (4, 3)) if key in dash_e else "-"
        z = 3 if hi else 2
        xa, ya = pos[a]
        xb, yb = pos[b]
        if a == b:                                                    # Schleife: kleiner Kreis ausserhalb des Knotens
            cx, cy = xa - 0.5, ya - 0.5
            norm = math.hypot(cx, cy) or 1.0
            ox, oy = xa + cx / norm * radius * 1.4, ya + cy / norm * radius * 1.4
            ax.add_patch(Circle((ox, oy), radius * 0.65, fill=False, edgecolor=col, linewidth=lw, zorder=z, linestyle=ls))
            mid = (ox + cx / norm * radius * 0.65, oy + cy / norm * radius * 0.65)
        else:
            rad = 0.0
            if k:
                rad = 0.25 * ((k + 1) // 2) * (1 if k % 2 else -1)
            elif directed and (b, a) in both:
                rad = 0.2
            ax.add_patch(FancyArrowPatch((xa, ya), (xb, yb), arrowstyle="-|>" if directed else "-", mutation_scale=13, patchA=disc[a], patchB=disc[b],
                                         shrinkA=0, shrinkB=0, linewidth=lw, color=col, linestyle=ls, connectionstyle=f"arc3,rad={rad}", zorder=z))
            dx, dy = xb - xa, yb - ya
            mid = ((xa + xb) / 2 - dy * rad / 2, (ya + yb) / 2 + dx * rad / 2)
        if edge_numbers:
            ax.text(mid[0], mid[1], str(j + 1), fontsize=font - 3, color=th["muted"], ha="center", va="center", zorder=4,
                    bbox=dict(boxstyle="round,pad=0.12", fc=th["bg"], ec="none"))
    for v in nodes:
        x, y = pos[v]
        ax.text(x, y, _esc(label(v)), fontsize=font, ha="center", va="center_baseline", zorder=6, color=th["on_color"] if v in hi_n else th["fg"], fontweight="bold")


def _finish(ax, pos, radius, title, th, pad=None):
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    m = radius * 2.2 if pad is None else pad
    ax.set_xlim(min(xs) - m, max(xs) + m)
    ax.set_ylim(min(ys) - m, max(ys) + m)
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.set_title(_esc(title), loc="left", fontsize=12, fontweight="bold", color=th["fg"])


def _size(w, h, size):
    return _check_size(size) or (w, h)


def plot_graph(G, *, layout: str = "circle", parts=None, root=None, highlight_nodes=(), highlight_edges=(), edge_numbers: bool = False,
               dark: bool = False, figsize=None, title=None):
    """
    Zeichnet einen Graphen (Graph, Kantenliste oder Text wie »A-B, B-C«). ``layout``: ``"circle"`` (Kreis), ``"bipartite"`` (L links,
    R rechts; ``parts=(L, R)`` oder automatisch), ``"tree"`` (Wurzel ``root`` oben), ``"spring"``. Hervorgehobene Knoten und Kanten
    (Clique, Matching, Wurzel, Kreis) im Akzent; ``edge_numbers=True`` schreibt die Kantennummern (Inzidenzmatrix) an die Kanten.

        plot_graph("A-B, B-C, C-A", highlight_nodes=["A", "B", "C"])
    """
    from ..rechnen.graphen import _g
    G = _g(G)
    if len(G.nodes) > MAX_DRAW_NODES or len(G.edges) > MAX_DRAW_EDGES:
        raise ValueError(f"plot_graph: höchstens {MAX_DRAW_NODES} Knoten und {MAX_DRAW_EDGES} Kanten")
    if not G.nodes:
        raise ValueError("plot_graph: der Graph hat keine Knoten")
    pos = _layout(G, layout, parts, root)
    n = len(G.nodes)
    radius = max(0.035, min(0.075, 0.4 / math.sqrt(n)))
    if layout == "tree":
        radius = max(0.03, min(0.07, 0.5 / max(n, 1) ** 0.6))
    with _style(dark) as th:
        side = max(4.6, min(9.5, 3.4 + 0.45 * n))
        w, h = (side * (1.25 if layout in ("tree", "bipartite") else 1.0), side * (0.8 if layout in ("tree", "bipartite") else 1.0))
        fig = _new_figure(_size(w, h, figsize), th, layout="constrained")
        ax = fig.add_subplot()
        _draw(ax, th, pos, G.nodes, G.edges, directed=G.directed, radius=radius, hi_nodes=highlight_nodes, hi_edges=[tuple(e) for e in highlight_edges],
              edge_numbers=edge_numbers, font=11 if n <= 14 else 9)
        _finish(ax, pos, radius, title if title is not None else f"Graph  ({n} Knoten, {len(G.edges)} Kanten)", th)
        return fig


def plot_relation(R, A=None, B=None, *, highlight=(), classes=None, dark: bool = False, figsize=None, title=None):
    """
    Pfeildiagramm einer Relation (Serie 10, Seite 2): R ⊂ A × B mit A links und B rechts; R ⊂ A² auf einem Kreis, ein Pfeil [x, y]
    von x nach y, eine Schleife bei [x, x]. ``highlight`` (z. B. die von einer Hülle ergänzten Paare) im Akzent. Mit ``classes``
    (Liste von Mengen, siehe ``equivalence_classes``) werden stattdessen die Äquivalenzklassen als Kästen gezeichnet.

        plot_relation({(1, 2), (2, 3)}, [1, 2, 3], highlight={(1, 3)})
    """
    from ..rechnen.relationen import _elems, _pairs_of, _show, _universe
    rel = _pairs_of(R)
    xs = _universe(A, rel)
    ys = None if B is None else _universe(B)
    if len(xs) > MAX_DRAW_NODES or (ys is not None and len(ys) > MAX_DRAW_NODES) or len(rel) > MAX_DRAW_EDGES * 4:
        raise ValueError(f"plot_relation: höchstens {MAX_DRAW_NODES} Elemente")
    hi = set(_pairs_of(highlight)) if highlight else set()
    from matplotlib.patches import FancyBboxPatch
    with _style(dark) as th:
        if classes is not None:
            cls = [sorted(c, key=lambda e: (str(type(e)), str(e))) for c in classes]
            if len(cls) > 24:
                raise ValueError("plot_relation: höchstens 24 Klassen")
            fig = _new_figure(_size(7.6, 4.8, figsize), th, layout="constrained")
            ax = fig.add_subplot()
            cols = min(len(cls), 4)
            rows = math.ceil(len(cls) / cols)
            pos = {}
            for i, c in enumerate(cls):
                r_i, c_i = divmod(i, cols)
                cx, cy = c_i * 3.0, -r_i * 2.6
                k = len(c)
                inner = _circle(list(range(k)))
                sc = 0.5 + 0.18 * min(k, 12)
                for j, e in enumerate(c):
                    pos[(i, j)] = (cx + (inner[j][0] - 0.5) * sc * 2 if k > 1 else cx, cy + (inner[j][1] - 0.5) * sc * 2 if k > 1 else cy)
                ax.add_patch(FancyBboxPatch((cx - 1.3, cy - 1.1), 2.6, 2.2, boxstyle="round,pad=0.02,rounding_size=0.3", fc="none", ec=th["accent"] if i == 0 else th["fg"], lw=1.6, zorder=1))
                ax.text(cx - 1.2, cy + 1.2, _esc(f"[{_show(c[0])}]"), fontsize=10, color=th["muted"], ha="left", va="bottom", fontweight="bold")
                for j, e in enumerate(c[:12]):
                    ax.text(pos[(i, j)][0], pos[(i, j)][1], _esc(_show(e)), fontsize=10 if k <= 8 else 8, ha="center", va="center_baseline", color=th["fg"])
                if k > 12:
                    ax.text(cx, cy - 0.95, f"… {k} Elemente", fontsize=8, ha="center", color=th["muted"])
            ax.set_xlim(-1.6, cols * 3.0 - 0.7)
            ax.set_ylim(-rows * 2.6 + 1.2, 1.7)
            ax.set_aspect("equal")
            ax.axis("off")
            ax.set_title(_esc(title if title is not None else f"Äquivalenzklassen  ({len(cls)} Klassen)"), loc="left", fontsize=12, fontweight="bold", color=th["fg"])
            return fig
        if ys is None:
            pos = _circle(xs)
            radius = max(0.04, min(0.09, 0.42 / math.sqrt(len(xs))))
            fig = _new_figure(_size(5.4, 5.4, figsize), th, layout="constrained")
            ax = fig.add_subplot()
            edges = sorted(rel, key=lambda p: (str(p[0]), str(p[1])))
            _draw(ax, th, pos, xs, edges, directed=True, radius=radius, hi_edges=hi, label=_show, font=11 if len(xs) <= 10 else 9)
            _finish(ax, pos, radius, title if title is not None else f"Relation R ⊂ A²  ({len(rel)} Paare)", th)
            return fig
        left, right = [("A", x) for x in xs], [("B", y) for y in ys]
        pos = _columns(left, right)
        radius = max(0.03, min(0.07, 0.35 / math.sqrt(max(len(xs), len(ys)))))
        fig = _new_figure(_size(5.6, max(3.6, 0.55 * max(len(xs), len(ys)) + 1.6), figsize), th, layout="constrained")
        ax = fig.add_subplot()
        edges = [(("A", x), ("B", y)) for x, y in sorted(rel, key=lambda p: (str(p[0]), str(p[1])))]
        _draw(ax, th, pos, left + right, edges, directed=True, radius=radius, hi_edges={(("A", x), ("B", y)) for x, y in hi},
              label=lambda v: _show(v[1]), font=11 if max(len(xs), len(ys)) <= 12 else 8)
        ax.text(0, 1.0 + radius * 2.3, "A", ha="center", color=th["muted"], fontsize=10)
        ax.text(1, 1.0 + radius * 2.3, "B", ha="center", color=th["muted"], fontsize=10)
        _finish(ax, pos, radius, title if title is not None else f"Relation R ⊂ A × B  ({len(rel)} Paare)", th, pad=radius * 3.2)
        return fig


def plot_hasse(order, A=None, *, dark: bool = False, figsize=None, title=None):
    """
    Hasse-Diagramm einer Ordnungsrelation (Serie 10, Frage 3): minimale Elemente unten auf gleicher Höhe, darüber die direkten
    Nachfolger, verbunden mit ihren direkten Vorgängern; die Ordnung liest man entlang der Linien aufwärts. Minimale und maximale
    Elemente tragen den Akzent. ``order`` ist eine Teilordnung oder strenge Teilordnung (Paare), siehe ``hasse_diagram``.

        plot_hasse(make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12]).relation, [1, 2, 3, 4, 6, 8, 12])
    """
    from ..rechnen.relationen import _key, _pairs_of, _show, _universe, hasse_diagram
    rel = _pairs_of(order)
    xs = _universe(A, rel)
    if len(xs) > 40:
        raise ValueError("plot_hasse: höchstens 40 Elemente")
    h = hasse_diagram(rel, xs)
    levels = [list(l) for l in h.levels]
    above = {x: [y for a, y in h.edges if a == x] for x in xs}
    below = {x: [a for a, y in h.edges if y == x] for x in xs}
    xpos = {}
    for i, lv in enumerate(levels):
        for j, v in enumerate(lv):
            xpos[v] = float(j) - (len(lv) - 1) / 2
    for _ in range(6):                                         # Mitte über den Vorgängern, dann der Reihe nach entwirren
        for i in range(1, len(levels)):
            levels[i].sort(key=lambda v: (np.mean([xpos[u] for u in below[v]]) if below[v] else xpos[v], _key(v)))
            for j, v in enumerate(levels[i]):
                xpos[v] = float(j) - (len(levels[i]) - 1) / 2
    wide = max(len(l) for l in levels)
    with _style(dark) as th:
        label_w = max(len(_show(v)) for v in xs)
        fig = _new_figure(_size(max(4.6, 1.15 * wide + 1.6 + 0.12 * label_w * wide), max(3.4, 1.1 * len(levels) + 1.2), figsize), th, layout="constrained")
        ax = fig.add_subplot()
        for a, b in h.edges:
            ax.plot([xpos[a], xpos[b]], [_level_of(levels, a), _level_of(levels, b)], color=th["fg"], linewidth=1.4, zorder=2, solid_capstyle="butt")
        ext = set(h.minimal) | set(h.maximal)
        for i, lv in enumerate(levels):
            for v in lv:
                ax.text(xpos[v], i, _esc(_show(v)), fontsize=11 if label_w <= 8 else 9, ha="center", va="center_baseline", zorder=4, color=th["fg"],
                        fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.8", fc=th["soft"], ec=th["accent"] if v in ext and len(xs) > 1 else th["fg"], lw=1.4))
        ax.set_xlim(min(xpos.values()) - 0.8, max(xpos.values()) + 0.8)
        ax.set_ylim(-0.6, len(levels) - 0.4)
        ax.axis("off")
        ax.set_title(_esc(title if title is not None else f"Hasse-Diagramm  ({len(xs)} Elemente, {len(h.edges)} Linien)"), loc="left", fontsize=12, fontweight="bold", color=th["fg"])
        ax.text(0.0, -0.02, "Rand im Akzent: minimale und maximale Elemente", transform=ax.transAxes, fontsize=8.5, color=th["muted"], va="top")
        return fig


def _level_of(levels, v):
    for i, lv in enumerate(levels):
        if v in lv:
            return i
    raise KeyError(v)
