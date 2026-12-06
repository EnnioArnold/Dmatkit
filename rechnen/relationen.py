#!/usr/bin/env python3
"""
Relationen (Semesterwoche 10, Serie 10).

Was hier steht (alles exakt gerechnet, nie ``eval``/``exec`` auf Eingaben; Regeln und Definitionen wie in der Serie):

  Frage 1: n-stellige Relationen
    make_relation(pairs, A, B)          eine Relation R ⊂ A × B aus Paaren, einem Namen (»kleiner«, »istTeilerVon« …)
                                        oder einer Regel (Text »x < y« oder Funktion); R = [[x, y], …]
    relation_complement(R, A, B)        Komplementärrelation  R̄ = A × B \\ R              (Definition 2)
    relation_inverse(R)                 Umkehrrelation  R⁻¹: [y, x] ∈ R⁻¹ ⇔ [x, y] ∈ R   (Definition 2)
    relation_compose(R, S)              Verkettung  R ∘ S = {[x, z] : ∃y [x, y] ∈ R und [y, z] ∈ S}   (Definition 3)
    count_relations(n)                  wie viele Relationen R ⊂ A² gibt es: 2^(n²)       (Aufgabe 8)
    all_relations(A)                    alle Relationen auf A mit ihren Eigenschaften      (Aufgabe 6)
    find_relation(A, must, must_not)    kleinstes Beispiel mit vorgegebenen Eigenschaften  (Aufgabe 8 a bis g)

  Frage 2: Eigenschaften und Hüllen
    relation_properties(R, A)           reflexiv, irreflexiv, symmetrisch, antisymmetrisch, asymmetrisch, transitiv
                                        (Definition 4 bis 6), je mit Gegenbeispiel    (Aufgaben 5, 7, Lerngerüst)
    relation_closure(R, kind, A)        reflexive, symmetrische oder transitive Hülle     (Definition 7, Aufgabe 12)
    relation_closures(R, A)             alle drei Hüllen in einem Rechenweg

  Frage 3: Äquivalenzen und Ordnungen
    equivalence_classes(R, A)           Zerlegung in Äquivalenzklassen                  (Satz 1, Aufgaben 13, 14)
    residue_classes(m)                  x ≡ y ⇔ m teilt x − y auf ℤ: die Klassen [0], …, [m−1]  (Seite 13, Aufgabe 13)
    hasse_diagram(R, A)                 minimale/maximale Elemente, direkte Nachfolger, Höhen   (Satz 3, Aufgabe 15)

Schreibweise wie in der Serie: ein Paar steht als [x, y], eine Infix-Schreibweise als x R y. Bei der Verkettung gilt die
Reihenfolge der Serie: R ∘ S heisst *erst R, dann S* (nicht wie in der Analysis »erst S«).

Hinweise zu den Unterlagen:
  * Die PDF-Serie 10 enthält nur die Aufgabenstellungen, keine Lösungen. Alle Resultate sind eigene Rechnungen, gegen
    unabhängige Aufzählungen geprüft (siehe tests/tests_relationen.py).
  * Die Serie schreibt »Teilmenge« (⊂) für die Ordnung auf P({1, 2, 3}) und nennt sie eine Teilordnung, also meint sie ⊆
    (reflexiv). ``make_relation("Teilmenge", …)`` rechnet darum mit ⊆.
  * »alphabetisch« (Aufgabe 15 d) ist die lexikographische Ordnung: ein Wort ist kleiner als jede Verlängerung (a < aa).
"""

from __future__ import annotations

import itertools

from .praedikate import Predicate
from .render import Result, Step, Table

# ==========================================================================
# Grenzen
# ==========================================================================

MAX_ELEMENTS = 300             # Elemente der Grundmenge
MAX_PAIRS = 100_000            # Paare einer Relation
MAX_ALL = 3                    # all_relations: höchstens 2^9 = 512 Relationen
MAX_ROWS = 60                  # Zeilen einer Tabelle im Rechenweg

__all__ = ["RelationResult", "PropertiesResult", "ClassesResult", "HasseResult", "NAMED_RELATIONS",
           "PROPERTY_NAMES", "make_relation", "relation_complement", "relation_inverse", "relation_compose",
           "count_relations", "all_relations", "find_relation", "relation_properties", "relation_closure",
           "relation_closures", "equivalence_classes", "residue_classes", "hasse_diagram"]


# ==========================================================================
# Anzeige von Elementen und Paaren
# ==========================================================================

def _key(x):
    """Sortierschlüssel für gemischte Elemente: Zahlen, Texte, Mengen."""
    if isinstance(x, bool):
        return (3, str(x))
    if isinstance(x, (int, float)):
        return (0, x, "")
    if isinstance(x, frozenset):
        return (2, len(x), [_key(e) for e in sorted(x, key=_key)])
    return (1, 0, str(x))


def _show(x) -> str:
    if isinstance(x, frozenset):
        return "∅" if not x else "{" + ", ".join(_show(e) for e in sorted(x, key=_key)) + "}"
    return str(x)


def _pair(p) -> str:
    return f"[{_show(p[0])}, {_show(p[1])}]"


def _set(pairs) -> str:
    ps = sorted(pairs, key=lambda p: (_key(p[0]), _key(p[1])))
    return "{" + ", ".join(_pair(p) for p in ps) + "}" if ps else "∅"


def _elems(xs) -> str:
    return "{" + ", ".join(_show(x) for x in sorted(xs, key=_key)) + "}" if xs else "∅"


def _pairs_of(R) -> frozenset:
    """Paare aus einer Relation: Ergebnisobjekt, Menge/Liste von Paaren oder Text »[1, 2], [1, 4]«."""
    if isinstance(R, RelationResult):
        return R.relation
    if isinstance(R, str):
        import re
        out = []
        for m in re.finditer(r"[\[(]\s*([^,\[\]()]+?)\s*,\s*([^,\[\]()]+?)\s*[\])]", R):
            out.append(tuple(_atom(t) for t in m.groups()))
        if not out and R.strip() not in ("", "{}", "∅", "[]"):
            raise ValueError(f"Relation nicht lesbar: {R!r}. Erwartet Paare wie [1, 2], [1, 4].")
        return frozenset(out)
    try:
        out = []
        for p in R:
            a, b = p
            out.append((a, b))
        return frozenset(out)
    except (TypeError, ValueError):
        raise ValueError("Eine Relation ist eine Menge von Paaren [x, y].") from None


def _atom(t: str):
    t = t.strip()
    try:
        return int(t)
    except ValueError:
        return t


def _universe(A, R=None) -> list:
    if A is None:
        xs = set()
        for a, b in (R or ()):
            xs.update((a, b))
    elif isinstance(A, int) and not isinstance(A, bool):
        xs = set(range(1, A + 1))
    else:
        xs = set(A)
    if len(xs) > MAX_ELEMENTS:
        raise ValueError(f"Höchstens {MAX_ELEMENTS} Elemente")
    return sorted(xs, key=_key)


def _uni(A, R, rel) -> list:
    """Grundmenge: A, sonst die der Ergebnisobjekt-Relation (auch Elemente ohne Paar), sonst alle vorkommenden Elemente."""
    if A is None and isinstance(R, RelationResult) and R.universe:
        return list(R.universe)
    return _universe(A, rel)


def power_set(A) -> list:
    """Potenzmenge P(A) als Liste von frozensets, nach Grösse geordnet (für die Teilmengenrelation)."""
    xs = sorted(set(A), key=_key)
    if len(xs) > 8:
        raise ValueError("P(A) nur bis |A| = 8")
    return [frozenset(c) for k in range(len(xs) + 1) for c in itertools.combinations(xs, k)]


# ==========================================================================
# Ergebnisobjekt
# ==========================================================================

class RelationResult(Result):
    """
    ``relation`` (frozenset von Paaren), ``universe`` (Grundmenge A, sortiert), ``added`` (bei Hüllen: die neu
    ergänzten Paare), ``is_a_set`` (Text der Relation), ``pairs`` (sortierte Liste der Paare).
    """
    relation: frozenset = frozenset()
    universe: list = []
    added: frozenset = frozenset()

    @property
    def pairs(self) -> list:
        return sorted(self.relation, key=lambda p: (_key(p[0]), _key(p[1])))

    @property
    def text(self) -> str:
        return _set(self.relation)

    def __len__(self):
        return len(self.relation)

    def __contains__(self, p):
        return tuple(p) in self.relation

    def figure(self, *, dark: bool = False, figsize=None, title=None):
        from ..grafik.plots import plot_relation
        return plot_relation(self.relation, self.universe, getattr(self, "second", None), highlight=self.added,
                             dark=dark, figsize=figsize, title=title)


def _result(rel, universe, title, summary="", second=None) -> RelationResult:
    r = RelationResult()
    r.relation, r.universe, r.title, r.summary = frozenset(rel), list(universe), title, summary
    r.second = second
    r.highlights = [("R", _set(r.relation))]
    return r


def _matrix(rel, rows, cols) -> Table:
    return Table(["R"] + [_show(c) for c in cols],
                 [[_show(r)] + ["1" if (r, c) in rel else "0" for c in cols] for r in rows])


# ==========================================================================
# Frage 1: Relationen aufstellen, Komplement, Umkehr, Verkettung
# ==========================================================================

def _divides(x, y):
    return x != 0 and y % x == 0


def _is_prefix_order(x, y):
    return str(x) <= str(y)         # Python vergleicht Texte lexikographisch: »a« < »aa« < »aab«


NAMED_RELATIONS = {
    "gleich": ("=", lambda x, y: x == y),
    "kleiner": ("<", lambda x, y: x < y),
    "kleinergleich": ("⩽", lambda x, y: x <= y),
    "groesser": (">", lambda x, y: x > y),
    "grösser": (">", lambda x, y: x > y),
    "groessergleich": ("⩾", lambda x, y: x >= y),
    "grössergleich": ("⩾", lambda x, y: x >= y),
    "istteilervon": ("istTeilerVon", _divides),
    "teilmenge": ("⊆", lambda x, y: frozenset(x) <= frozenset(y)),
    "alphabetisch": ("alphabetisch", _is_prefix_order),
}


def make_relation(rule, A, B=None, *, name: str | None = None) -> RelationResult:
    """
    Die Relation R ⊂ A × B (Definition 1): ``rule`` ist eine Menge von Paaren, ein Name aus ``NAMED_RELATIONS``
    (»kleiner«, »kleinergleich«, »istTeilerVon«, »Teilmenge«, »alphabetisch« …), ein Ausdruck in x und y (»x + y == 5«)
    oder eine Funktion f(x, y). B ist standardmässig A.

    >>> make_relation("istTeilerVon", [1, 2, 3, 4]).text
    '{[1, 1], [1, 2], [1, 3], [1, 4], [2, 2], [2, 4], [3, 3], [4, 4]}'
    """
    xs = _universe(A)
    ys = xs if B is None else _universe(B)
    if len(xs) * len(ys) > MAX_PAIRS:
        raise ValueError(f"A × B hat mehr als {MAX_PAIRS} Paare")
    if isinstance(rule, str) and rule.strip().lower().replace(" ", "") in NAMED_RELATIONS:
        sym, fn = NAMED_RELATIONS[rule.strip().lower().replace(" ", "")]
        label = rule.strip()
    elif isinstance(rule, str) and not rule.lstrip().startswith(("[", "(", "{", "∅")) and rule.strip():
        pred = Predicate("R(x, y)", expr=rule)
        sym, fn, label = rule.strip(), (lambda x, y: bool(pred(x, y))), rule.strip()
    elif callable(rule):
        sym, fn, label = name or "R", rule, name or "R"
    else:
        pairs = _pairs_of(rule)
        outside = [p for p in pairs if p[0] not in xs or p[1] not in ys]
        if outside:
            raise ValueError(f"Das Paar {_pair(outside[0])} liegt nicht in A × B")
        return _full_make(pairs, xs, ys, "gegebene Paare")
    rel = {(x, y) for x in xs for y in ys if fn(x, y)}
    return _full_make(rel, xs, ys, label)


def _full_make(rel, xs, ys, label) -> RelationResult:
    res = _result(rel, xs, f"Relation {label} ⊂ A × B", f"{len(rel)} von {len(xs) * len(ys)} Paaren stehen in Relation.", ys if ys != xs else None)
    res.steps.append(Step("Grundmengen", "Jede Teilmenge R ⊂ A × B ist eine binäre Relation; x R y heisst [x, y] ∈ R.",
                          items=[("A", _elems(xs))] + ([("B", _elems(ys))] if ys != xs else []), rule="Definition 1"))
    res.steps.append(Step("Paare", f"Alle Paare [x, y] ∈ A × B, für die »{label}« gilt.", items=[("R", _set(rel))], rule="Definition 1"))
    if len(xs) <= 14 and len(ys) <= 14:
        res.steps.append(Step("Tabelle", "Eine 1 steht, wenn [x, y] ∈ R.", table=_matrix(rel, xs, ys)))
    return res


def relation_complement(R, A=None, B=None) -> RelationResult:
    """
    Komplementärrelation R̄ = A × B \\ R (Definition 2): zwei Objekte stehen in R̄ in Relation, wenn sie es in R nicht sind.
    Fehlt A, dient die Menge aller vorkommenden Elemente.

    >>> relation_complement([(1, 2)], [1, 2]).text
    '{[1, 1], [2, 1], [2, 2]}'
    """
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    ys = xs if B is None else _universe(B)
    if len(xs) * len(ys) > MAX_PAIRS:
        raise ValueError(f"A × B hat mehr als {MAX_PAIRS} Paare")
    if any(p[0] not in xs or p[1] not in ys for p in rel):
        raise ValueError("R enthält Paare ausserhalb von A × B")
    comp = {(x, y) for x in xs for y in ys} - rel
    res = _result(comp, xs, "Komplementärrelation R̄ = A × B \\ R", f"{len(comp)} Paare, |A × B| = {len(xs) * len(ys)}, |R| = {len(rel)}", ys if ys != xs else None)
    res.steps.append(Step("Alle Paare", "A × B enthält alle möglichen Paare.", items=[("|A × B|", len(xs) * len(ys)), ("|R|", len(rel))], rule="Definition 2"))
    res.steps.append(Step("Wegnehmen", "Alle Paare von A × B, die nicht in R stehen.", items=[("R̄", _set(comp))], rule="Komplementärrelation"))
    res.steps.append(Step("Probe", "R und R̄ zerlegen A × B: |R| + |R̄| = |A × B|.", items=[("", f"{len(rel)} + {len(comp)} = {len(rel) + len(comp)}")]))
    return res


def relation_inverse(R, A=None) -> RelationResult:
    """
    Umkehrrelation R⁻¹ (Definition 2): x und y werden vertauscht, [y, x] ∈ R⁻¹ ⇔ [x, y] ∈ R.

    >>> relation_inverse([(1, 2), (1, 3)]).text
    '{[2, 1], [3, 1]}'
    """
    rel = _pairs_of(R)
    inv = {(y, x) for x, y in rel}
    res = _result(inv, _uni(A, R, rel | inv), "Umkehrrelation R⁻¹", f"{len(inv)} Paare (jedes Paar von R umgedreht)")
    res.steps.append(Step("Vertauschen", "In jedem Paar [x, y] ∈ R werden x und y vertauscht.", items=[("R", _set(rel)), ("R⁻¹", _set(inv))], rule="Umkehrrelation"))
    return res


def relation_compose(R, S) -> RelationResult:
    """
    Verkettung R ∘ S (Definition 3, Reihenfolge der Serie: erst R, dann S): alle [x, z] mit einem y, so dass
    [x, y] ∈ R und [y, z] ∈ S. Der Rechenweg listet jede Verbindung über ein y auf.

    >>> relation_compose([(1, 2), (2, 3)], [(2, 5), (3, 6)]).text
    '{[1, 5], [2, 6]}'
    """
    r, s = _pairs_of(R), _pairs_of(S)
    by_first: dict = {}
    for y, z in s:
        by_first.setdefault(y, set()).add(z)
    paths = [(x, y, z) for x, y in sorted(r, key=lambda p: (_key(p[0]), _key(p[1]))) for z in sorted(by_first.get(y, ()), key=_key)]
    out = {(x, z) for x, _y, z in paths}
    res = _result(out, _universe(None, r | s | out), "Verkettung R ∘ S", f"{len(out)} Paare; {len(paths)} Verbindungen über ein y")
    res.steps.append(Step("Idee", "[x, z] ∈ R ∘ S, wenn es ein y gibt mit [x, y] ∈ R und [y, z] ∈ S: erst R, dann S.",
                          items=[("R", _set(r)), ("S", _set(s))], rule="Definition 3"))
    shown = paths[:MAX_ROWS]
    res.steps.append(Step("Verbindungen über y", "Zu jedem [x, y] ∈ R alle [y, z] ∈ S suchen.",
                          table=Table(["x", "y", "z", "[x, z]"], [[_show(x), _show(y), _show(z), _pair((x, z))] for x, y, z in shown]
                                      + ([["…", "", "", ""]] if len(paths) > len(shown) else [])), rule="Verkettung"))
    res.steps.append(Step("Ergebnis", "Gleiche Paare [x, z] nur einmal aufschreiben (eine Menge).", items=[("R ∘ S", _set(out))], rule="Verkettung"))
    return res


# ==========================================================================
# Eigenschaften
# ==========================================================================

PROPERTY_NAMES = ("reflexiv", "irreflexiv", "symmetrisch", "antisymmetrisch", "asymmetrisch", "transitiv")

_DEFS = {
    "reflexiv": ("Definition 4", "für alle x ∈ A gilt [x, x] ∈ R"),
    "irreflexiv": ("Definition 4", "für alle x ∈ A gilt [x, x] ∉ R"),
    "symmetrisch": ("Definition 5", "wenn [x, y] ∈ R, dann auch [y, x] ∈ R"),
    "antisymmetrisch": ("Definition 5", "wenn [x, y] ∈ R und x ≠ y, dann [y, x] ∉ R"),
    "asymmetrisch": ("Definition 5", "wenn [x, y] ∈ R, dann [y, x] ∉ R"),
    "transitiv": ("Definition 6", "wenn [x, y] ∈ R und [y, z] ∈ R, dann [x, z] ∈ R"),
}


def _violations(rel: frozenset, xs: list) -> dict:
    """Gegenbeispiele je Eigenschaft (leere Liste = Eigenschaft gilt)."""
    nxt: dict = {}
    for a, b in rel:
        nxt.setdefault(a, set()).add(b)
    key = lambda t: tuple(_key(e) for e in t)       # noqa: E731
    out = {
        "reflexiv": [(x,) for x in xs if (x, x) not in rel],
        "irreflexiv": [(x,) for x in xs if (x, x) in rel],
        "symmetrisch": [(x, y) for x, y in rel if (y, x) not in rel],
        "antisymmetrisch": [(x, y) for x, y in rel if x != y and (y, x) in rel],
        "asymmetrisch": [(x, y) for x, y in rel if (y, x) in rel],
    }
    trans = []
    for x, y in rel:
        for z in nxt.get(y, ()):
            if (x, z) not in rel:
                trans.append((x, y, z))
    out["transitiv"] = trans
    return {k: sorted(v, key=key) for k, v in out.items()}


def _witness_text(prop: str, w: tuple) -> str:
    if prop == "reflexiv":
        return f"[{_show(w[0])}, {_show(w[0])}] ∉ R"
    if prop == "irreflexiv":
        return f"[{_show(w[0])}, {_show(w[0])}] ∈ R"
    if prop == "symmetrisch":
        return f"{_pair(w)} ∈ R, aber {_pair((w[1], w[0]))} ∉ R"
    if prop in ("antisymmetrisch", "asymmetrisch"):
        return f"{_pair(w)} ∈ R und {_pair((w[1], w[0]))} ∈ R"
    return f"{_pair(w[:2])} ∈ R und {_pair(w[1:])} ∈ R, aber {_pair((w[0], w[2]))} ∉ R"


class PropertiesResult(Result):
    """
    ``reflexive`` … ``transitive`` (bool), ``properties`` (Menge der geltenden Namen), ``counterexamples`` (Eigenschaft →
    Gegenbeispiele), ``kind`` (»Äquivalenz«, »Teilordnung« …, sonst ""), ``total`` (Totalordnung?), ``relation``, ``universe``.
    """
    relation: frozenset = frozenset()
    universe: list = []
    properties: frozenset = frozenset()
    counterexamples: dict = {}
    kind = ""
    total = False

    def __getattr__(self, name):
        alias = {"reflexive": "reflexiv", "irreflexive": "irreflexiv", "symmetric": "symmetrisch",
                 "antisymmetric": "antisymmetrisch", "asymmetric": "asymmetrisch", "transitive": "transitiv"}
        if name in alias:
            return alias[name] in self.__dict__.get("properties", ())
        raise AttributeError(name)

    def figure(self, *, dark: bool = False, figsize=None, title=None):
        from ..grafik.plots import plot_relation
        return plot_relation(self.relation, self.universe, dark=dark, figsize=figsize, title=title)


def _kind_of(props: set, rel, xs) -> tuple[str, bool]:
    refl, irr, sym, anti, trans = ("reflexiv" in props, "irreflexiv" in props, "symmetrisch" in props,
                                   "antisymmetrisch" in props, "transitiv" in props)
    total = all((x, y) in rel or (y, x) in rel for x in xs for y in xs)
    if refl and sym and trans:
        return "Äquivalenz", total
    if refl and anti and trans:
        return ("Totalordnung" if total else "Teilordnung"), total
    if irr and anti and trans:
        return ("strikte Totalordnung" if all((x, y) in rel or (y, x) in rel for x in xs for y in xs if x != y) else "strenge Teilordnung"), total
    return "", total


def relation_properties(R, A=None) -> PropertiesResult:
    """
    Welche Eigenschaften hat R ⊂ A² (Definitionen 4 bis 6)? Je Eigenschaft ein Schritt mit der Definition und, wenn sie nicht
    gilt, einem Gegenbeispiel. Danach die Einordnung: Äquivalenz (reflexiv, symmetrisch, transitiv), Teilordnung (reflexiv,
    antisymmetrisch, transitiv), strenge Teilordnung (irreflexiv, antisymmetrisch, transitiv), Totalordnung (je zwei vergleichbar).

    >>> sorted(relation_properties([(1, 1), (2, 2)], [1, 2]).properties)
    ['antisymmetrisch', 'reflexiv', 'symmetrisch', 'transitiv']
    """
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    if len(rel) > MAX_PAIRS:
        raise ValueError(f"Höchstens {MAX_PAIRS} Paare")
    bad = [p for p in rel if p[0] not in xs or p[1] not in xs]
    if bad:
        raise ValueError(f"Das Paar {_pair(bad[0])} liegt nicht in A × A")
    viol = _violations(rel, xs)
    props = {p for p in PROPERTY_NAMES if not viol[p]}
    kind, total = _kind_of(props, rel, xs)
    res = PropertiesResult()
    res.relation, res.universe, res.properties, res.counterexamples = rel, xs, frozenset(props), viol
    res.kind, res.total = kind, total
    res.title = "Eigenschaften der Relation R ⊂ A²" + (f": {kind}" if kind else "")
    res.summary = ("gilt: " + ", ".join(p for p in PROPERTY_NAMES if p in props)) if props else "keine der sechs Eigenschaften"
    res.steps.append(Step("Gegeben", "A und R.", items=[("A", _elems(xs)), ("R", _set(rel))]))
    for p in PROPERTY_NAMES:
        rule, defn = _DEFS[p]
        ok = p in props
        detail = f"{p}: {defn}."
        note = "Gilt." if ok else "Gilt nicht, Gegenbeispiel: " + _witness_text(p, viol[p][0]) + "."
        if p == "antisymmetrisch" and ok:
            note = "Gilt: zwei verschiedene Objekte stehen höchstens in einer Richtung in Relation."
        if p == "asymmetrisch" and ok:
            note = "Gilt: auch [x, x] ∈ R kommt nicht vor (asymmetrisch = antisymmetrisch und irreflexiv)."
        res.steps.append(Step(p[0].upper() + p[1:], detail, items=[("", "ja" if ok else "nein")], note=note, rule=rule))
    if kind:
        why = {"Äquivalenz": "reflexiv, symmetrisch und transitiv", "Teilordnung": "reflexiv, antisymmetrisch und transitiv",
               "Totalordnung": "Teilordnung, und je zwei Elemente sind vergleichbar ([x, y] ∈ R oder [y, x] ∈ R)",
               "strenge Teilordnung": "irreflexiv, antisymmetrisch und transitiv",
               "strikte Totalordnung": "strenge Teilordnung, und je zwei verschiedene Elemente sind vergleichbar"}[kind]
        res.steps.append(Step("Einordnung", f"R ist eine {kind}: {why}.", items=[("", kind)], rule="Definition 8"))
    else:
        res.steps.append(Step("Einordnung", "Weder Äquivalenz noch Ordnung (Definition 8)."))
    res.highlights = [(p, "ja" if p in props else "nein") for p in PROPERTY_NAMES]
    return res


# ==========================================================================
# Hüllen
# ==========================================================================

_KINDS = {"reflexiv": "reflexiv", "reflexive": "reflexiv", "symmetrisch": "symmetrisch", "symmetrische": "symmetrisch",
          "transitiv": "transitiv", "transitive": "transitiv"}


def _closure_pairs(rel: frozenset, xs: list, kind: str):
    """(Hülle, Runden): Runden = Liste neu ergänzter Paarmengen (bei reflexiv/symmetrisch genau eine)."""
    if kind == "reflexiv":
        new = {(x, x) for x in xs} - rel
        return rel | new, ([new] if new else [])
    if kind == "symmetrisch":
        new = {(y, x) for x, y in rel} - rel
        return rel | new, ([new] if new else [])
    cur, rounds = set(rel), []
    while True:
        nxt: dict = {}
        for a, b in cur:
            nxt.setdefault(a, set()).add(b)
        new = {(x, z) for x, y in cur for z in nxt.get(y, ())} - cur
        if not new:
            return frozenset(cur), rounds
        rounds.append(new)
        cur |= new


def relation_closure(R, kind: str, A=None) -> RelationResult:
    """
    Die reflexive, symmetrische oder transitive Hülle von R (Definition 7): die kleinste Menge H mit R ⊂ H ⊂ A × A, die
    die Eigenschaft hat. Es werden nur Paare ergänzt, die die Eigenschaft erzwingt. Bei der transitiven Hülle wird nach jeder
    Runde neu geprüft, bis kein Paar mehr fehlt. ``added`` sind die ergänzten Paare.

    >>> relation_closure([(1, 2), (2, 3)], "transitiv").text
    '{[1, 2], [1, 3], [2, 3]}'
    """
    k = _KINDS.get(str(kind).strip().lower())
    if k is None:
        raise ValueError("kind muss »reflexiv«, »symmetrisch« oder »transitiv« sein")
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    if len(rel) > MAX_PAIRS or len(xs) > 120 and k == "transitiv":
        raise ValueError("Relation zu gross für die Hülle")
    hull, rounds = _closure_pairs(rel, xs, k)
    adds = hull - rel
    res = _result(hull, xs, "Hülle von R", f"{len(adds)} Paare ergänzt, {len(hull)} insgesamt")
    res.title = {"reflexiv": "Reflexive Hülle von R", "symmetrisch": "Symmetrische Hülle von R", "transitiv": "Transitive Hülle von R"}[k]
    res.added = frozenset(adds)
    res.steps.append(Step("Gegeben", "Die kleinste Menge H mit R ⊂ H ⊂ A × A, die die Eigenschaft hat; ergänze Paare, bis sie gilt.",
                          items=[("A", _elems(xs)), ("R", _set(rel))], rule="Definition 7"))
    if k == "reflexiv":
        res.steps.append(Step("Fehlende [x, x]", "Zu jedem x ∈ A muss [x, x] in H stehen.", items=[("ergänzt", _set(adds))], rule="reflexive Hülle"))
    elif k == "symmetrisch":
        res.steps.append(Step("Fehlende Gegenrichtung", "Zu jedem [x, y] ∈ R muss [y, x] in H stehen.", items=[("ergänzt", _set(adds))], rule="symmetrische Hülle"))
    else:
        for i, new in enumerate(rounds, 1):
            res.steps.append(Step(f"Runde {i}", "Aus [x, y] und [y, z] folgt [x, z]; alle fehlenden Paare ergänzen und danach alle Paare erneut prüfen.",
                                  items=[("neu", _set(new))], rule="transitive Hülle"))
        res.steps.append(Step("Abschluss", "In der letzten Runde fehlt kein Paar mehr: H ist transitiv." if rounds
                              else "Es fehlt von Anfang an kein Paar: R ist schon transitiv.", rule="transitive Hülle"))
    res.steps.append(Step("Ergebnis", "H = R ∪ ergänzte Paare.", items=[("H", _set(hull))]))
    checker = {"reflexiv": "reflexiv", "symmetrisch": "symmetrisch", "transitiv": "transitiv"}[k]
    if checker not in {p for p in PROPERTY_NAMES if not _violations(hull, xs)[p]} or not rel <= hull:
        raise AssertionError("Hülle hat die Eigenschaft nicht")                  # nie erwartet
    res.steps.append(Step("Probe", f"H ist {k} und enthält R."))
    return res


def relation_closures(R, A=None) -> RelationResult:
    """Reflexive, symmetrische und transitive Hülle in einem Rechenweg (Aufgabe 12). Die Hüllen stehen in ``reflexive``,
    ``symmetric`` und ``transitive`` (je ein ``RelationResult``)."""
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    parts = {k: relation_closure(rel, k, xs) for k in ("reflexiv", "symmetrisch", "transitiv")}
    res = _result(rel, xs, "Die drei Hüllen von R", "reflexiv, symmetrisch, transitiv")
    for name, p in parts.items():
        for s in p.steps:
            res.steps.append(Step(f"{p.title}: {s.title}", s.detail, list(s.items), s.note, s.rule, s.table))
    res.reflexive, res.symmetric, res.transitive = parts["reflexiv"], parts["symmetrisch"], parts["transitiv"]
    res.highlights = [("reflexive Hülle", _set(res.reflexive.relation)), ("symmetrische Hülle", _set(res.symmetric.relation)),
                      ("transitive Hülle", _set(res.transitive.relation))]
    return res


# ==========================================================================
# Anzahl und Suche
# ==========================================================================

def count_relations(n: int) -> int:
    """Anzahl der Relationen R ⊂ A² für |A| = n: jedes der n² Paare steht drin oder nicht, also 2^(n²) (Aufgabe 8).

    >>> count_relations(3)
    512
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 10:
        raise ValueError("n muss eine ganze Zahl von 0 bis 10 sein")
    return 2 ** (n * n)


def _enum(xs):
    pairs = [(x, y) for x in xs for y in xs]
    for mask in range(2 ** len(pairs)):
        yield frozenset(p for i, p in enumerate(pairs) if mask >> i & 1)


class _TableResult(Result):
    """``rows`` (Liste von (Relation, Eigenschaftsmenge, Art)), ``count``."""
    rows: list = []
    count = 0


def all_relations(A) -> _TableResult:
    """
    Alle Relationen R ⊂ A² mit ihren Eigenschaften (Aufgabe 6: A = {1, 2}, 16 Relationen). Nur bis |A| = 3 (512 Zeilen).
    """
    xs = _universe(A)
    if len(xs) > MAX_ALL:
        raise ValueError(f"Alle Relationen nur bis |A| = {MAX_ALL}")
    rows = []
    for rel in _enum(xs):
        v = _violations(rel, xs)
        props = frozenset(p for p in PROPERTY_NAMES if not v[p])
        rows.append((rel, props, _kind_of(set(props), rel, xs)[0]))
    res = _TableResult()
    res.rows, res.count = rows, len(rows)
    res.title = f"Alle {len(rows)} Relationen R ⊂ A²" + f" für A = {_elems(xs)}"
    res.summary = f"2^({len(xs)}²) = {count_relations(len(xs))}"
    res.steps.append(Step("Anzahl", f"A × A hat {len(xs) ** 2} Paare; jedes steht in R oder nicht (Produktregel).", items=[("|{R : R ⊂ A²}|", f"2^{len(xs) ** 2} = {len(rows)}")], rule="Produktregel"))
    short = {"reflexiv": "refl", "irreflexiv": "irr", "symmetrisch": "sym", "antisymmetrisch": "antisym", "asymmetrisch": "asym", "transitiv": "trans"}
    res.steps.append(Step("Tabelle", "Jede Relation mit den Eigenschaften, die gelten.",
                          table=Table(["Nr", "R", "Eigenschaften", "Art"], [[str(i), _set(rel), ", ".join(short[p] for p in PROPERTY_NAMES if p in props) or "–", kind or "–"]
                                                                          for i, (rel, props, kind) in enumerate(rows[:MAX_ALL ** 6], 1)])))
    return res


def _want(spec) -> set:
    out = set()
    for s in spec or ():
        s = s.lower()
        hit = [p for p in PROPERTY_NAMES if p.startswith(s) or p == s]
        if not hit:
            raise ValueError(f"Unbekannte Eigenschaft {s!r}. Möglich: {', '.join(PROPERTY_NAMES)}")
        out.add(hit[0])
    return out


def find_relation(A, must=(), must_not=()) -> RelationResult:
    """
    Eine Relation auf A mit den Eigenschaften ``must`` und ohne die Eigenschaften ``must_not`` (Aufgabe 8 a bis g); bei
    mehreren die mit den wenigsten Paaren. Aufgezählt werden alle 2^(n²) Relationen (n ≤ 3).

    >>> find_relation([1, 2, 3], ["reflexiv", "transitiv"], ["symmetrisch"]).text
    '{[1, 1], [1, 2], [2, 2], [3, 3]}'
    """
    xs = _universe(A)
    if len(xs) > MAX_ALL:
        raise ValueError(f"Nur bis |A| = {MAX_ALL}")
    want, avoid = _want(must), _want(must_not)
    if want & avoid:
        raise ValueError("Eine Eigenschaft kann nicht gelten und nicht gelten")
    best = None
    n_hit = 0
    for rel in _enum(xs):
        v = _violations(rel, xs)
        props = {p for p in PROPERTY_NAMES if not v[p]}
        if want <= props and not (avoid & props):
            n_hit += 1
            cand = (len(rel), [tuple(_key(e) for e in p) for p in sorted(rel, key=lambda p: (_key(p[0]), _key(p[1])))])
            if best is None or cand < best[0]:
                best = (cand, rel)
    if best is None:
        raise ValueError("Keine solche Relation (Aufzählung aller Relationen ohne Treffer)")
    rel = best[1]
    res = _result(rel, xs, "Beispiel mit vorgegebenen Eigenschaften", f"{n_hit} von {count_relations(len(xs))} Relationen passen; hier eine kleinste")
    res.count = n_hit
    res.steps.append(Step("Aufgabe", "Gesucht: eine Relation mit den Eigenschaften und ohne die anderen.",
                          items=[("gilt", ", ".join(sorted(want)) or "–"), ("gilt nicht", ", ".join(sorted(avoid)) or "–")]))
    res.steps.append(Step("Beispiel", "Eine Relation mit möglichst wenigen Paaren.", items=[("R", _set(rel))]))
    p = relation_properties(rel, xs)
    res.steps.append(Step("Nachprüfen", "Die Eigenschaften von R einzeln geprüft.", items=[("gilt", ", ".join(q for q in PROPERTY_NAMES if q in p.properties) or "–")], rule="Definition 4 bis 6"))
    return res


# ==========================================================================
# Äquivalenzen und Ordnungen
# ==========================================================================

class ClassesResult(Result):
    """``classes`` (Liste von frozensets), ``representatives``, ``partition`` (Text), ``relation``."""
    classes: list = []
    representatives: list = []
    relation: frozenset = frozenset()

    def figure(self, *, dark: bool = False, figsize=None, title=None):
        from ..grafik.plots import plot_relation
        return plot_relation(self.relation, sorted(set().union(*self.classes), key=_key), dark=dark, figsize=figsize, title=title,
                             classes=self.classes)


def equivalence_classes(R, A=None) -> ClassesResult:
    """
    Zerlegt A mit einer Äquivalenzrelation R in Äquivalenzklassen [x] = {y : x R y} (Satz 1): die Klassen sind paarweise
    disjunkt und ergeben zusammen A. Ist R keine Äquivalenz, nennt der Fehler die verletzte Eigenschaft.

    >>> [sorted(c) for c in equivalence_classes([(1, 1), (2, 2), (1, 2), (2, 1)], [1, 2]).classes]
    [[1, 2]]
    """
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    props = relation_properties(rel, xs)
    if props.kind != "Äquivalenz":
        miss = [p for p in ("reflexiv", "symmetrisch", "transitiv") if p not in props.properties]
        raise ValueError("R ist keine Äquivalenz: " + "; ".join(f"nicht {p} ({_witness_text(p, props.counterexamples[p][0])})" for p in miss))
    seen, classes = set(), []
    res = ClassesResult()
    res.steps.append(Step("Äquivalenz", "R ist reflexiv, symmetrisch und transitiv, also zerlegt R die Menge A in Klassen.", items=[("A", _elems(xs))], rule="Satz 1"))
    rows = []
    for x in xs:
        if x in seen:
            continue
        cls = frozenset(y for y in xs if (x, y) in rel)
        classes.append(cls)
        seen |= cls
        rows.append([f"[{_show(x)}]", _elems(cls)])
    res.steps.append(Step("Klassen", "Für das nächste noch nicht erfasste x: [x] = alle y mit x R y.", table=Table(["Klasse", "Elemente"], rows), rule="Äquivalenzklasse"))
    if sum(len(c) for c in classes) != len(xs) or frozenset().union(*classes) != frozenset(xs):
        raise AssertionError("Klassen bilden keine Partition")                   # nie erwartet
    res.steps.append(Step("Partition", f"Die {len(classes)} Klassen sind paarweise disjunkt und ihre Vereinigung ist A.",
                          items=[("Anzahl Klassen", len(classes)), ("Grössen", ", ".join(str(len(c)) for c in classes))], rule="Satz 1"))
    res.classes, res.representatives, res.relation = classes, [min(c, key=_key) for c in classes], rel
    res.title = f"Äquivalenzklassen: {len(classes)} Klassen"
    res.summary = " | ".join(_elems(c) for c in classes[:8]) + (" …" if len(classes) > 8 else "")
    res.highlights = [("Anzahl Klassen", len(classes))]
    return res


def residue_classes(m: int, show: int | None = None) -> ClassesResult:
    """
    x ≡ y genau dann, wenn x − y durch m teilbar ist, auf ℤ (Seite 13, Aufgabe 13 mit m = 12): die Klassen [0], …, [m−1]
    sind die Zahlen mit demselben Rest bei Division durch m. Gezeigt werden die Zahlen von −2m bis 2m (``show`` = Zahl der
    Perioden). Zur Probe wird die Relation auf diesem Ausschnitt mit ``equivalence_classes`` zerlegt.

    >>> residue_classes(3).classes[0] >= {-3, 0, 3}
    True
    """
    if isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 60:
        raise ValueError("m muss eine ganze Zahl von 1 bis 60 sein")
    k = 2 if show is None else int(show)
    window = list(range(-k * m, k * m + 1))
    rel = {(x, y) for x in window for y in window if (x - y) % m == 0}
    res = ClassesResult()
    classes = [frozenset(x for x in window if x % m == r) for r in range(m)]
    res.steps.append(Step("Äquivalenz", f"x ≡ y ⇔ {m} teilt x − y: reflexiv (x − x = 0), symmetrisch (y − x = −(x − y)) und transitiv "
                          "(Summe zweier Vielfacher von m ist ein Vielfaches von m).", rule="Satz 1"))
    res.steps.append(Step("Klassen", f"x steht mit 0 in Relation, wenn m | x, also Rest 0; allgemein [r] = {{x : x mod {m} = r}}. Es gibt genau {m} Klassen.",
                          table=Table(["Klasse", f"Zahlen von {-k * m} bis {k * m}"],
                                      [[f"[{r}]", "{…, " + ", ".join(str(x) for x in sorted(classes[r])) + ", …}"] for r in range(m)]), rule="Äquivalenzklasse"))
    probe = equivalence_classes(rel, window)
    if sorted(map(sorted, probe.classes)) != sorted(map(sorted, classes)):
        raise AssertionError("Restklassen weichen ab")                           # nie erwartet
    res.steps.append(Step("Partition", f"Jede ganze Zahl liegt in genau einer der Klassen [0], …, [{m - 1}]; die Klassen sind disjunkt.",
                          items=[("Anzahl Klassen", m)], rule="Satz 1"))
    res.classes, res.representatives, res.relation = classes, list(range(m)), frozenset(rel)
    res.title = f"Äquivalenzklassen von x ≡ y (mod {m}) auf ℤ"
    res.summary = f"{m} Klassen [0], …, [{m - 1}]"
    res.highlights = [("Anzahl Klassen", m)]
    return res


class HasseResult(Result):
    """``minimal``, ``maximal`` (Mengen), ``levels`` (Liste von Listen, unten = minimal), ``edges`` (direkte Nachfolger [x, y]),
    ``order`` (Relation als Paare), ``total`` (Totalordnung?), ``strict`` (strenge Ordnung gegeben?)."""
    minimal: list = []
    maximal: list = []
    levels: list = []
    edges: list = []
    order: frozenset = frozenset()
    total = False
    strict = False

    def figure(self, *, dark: bool = False, figsize=None, title=None):
        from ..grafik.plots import plot_hasse
        return plot_hasse(self.order, sorted(set().union(*map(set, self.levels)), key=_key), dark=dark, figsize=figsize, title=title)


def hasse_diagram(R, A=None) -> HasseResult:
    """
    Hasse-Diagramm einer Ordnungsrelation auf einer endlichen Menge (Satz 3, Aufgabe 15): die minimalen Elemente (ohne
    Vorgänger) stehen unten auf gleicher Höhe, darüber die direkten Nachfolger. Teilordnung und strenge Teilordnung sind
    erlaubt; sonst nennt der Fehler die verletzte Eigenschaft. ``edges`` sind die Linien (x unter y, y direkter Nachfolger).
    """
    rel = _pairs_of(R)
    xs = _uni(A, R, rel)
    props = relation_properties(rel, xs)
    pr = props.properties
    if not ("transitiv" in pr and "antisymmetrisch" in pr and ("reflexiv" in pr or "irreflexiv" in pr)):
        miss = [p for p in ("antisymmetrisch", "transitiv") if p not in pr] or ["reflexiv oder irreflexiv"]
        raise ValueError("R ist keine Ordnung: nicht " + ", nicht ".join(miss))
    kind = props.kind if props.kind and props.kind != "Äquivalenz" else ("Teilordnung" if "reflexiv" in pr else "strenge Teilordnung")
    strict = {(x, y) for x, y in rel if x != y}
    below: dict = {x: {a for a, b in strict if b == x} for x in xs}
    above: dict = {x: {b for a, b in strict if a == x} for x in xs}
    minimal = [x for x in xs if not below[x]]
    maximal = [x for x in xs if not above[x]]
    edges = [(x, y) for x, y in sorted(strict, key=lambda p: (_key(p[0]), _key(p[1]))) if not any((x, z) in strict and (z, y) in strict for z in xs)]
    height: dict = {}
    for x in sorted(xs, key=lambda e: len(below[e])):       # Vorgänger zuerst: |below| wächst entlang jeder Kette
        height[x] = 1 + max((height[a] for a in below[x]), default=-1)
    levels = [[x for x in xs if height[x] == h] for h in range(max(height.values(), default=-1) + 1)]
    res = HasseResult()
    res.minimal, res.maximal, res.levels, res.edges = minimal, maximal, levels, edges
    res.order, res.total, res.strict = frozenset(rel | {(x, x) for x in xs}), props.total or all((x, y) in rel or (y, x) in rel for x in xs for y in xs if x != y), kind.startswith(("strenge", "strikte"))
    res.title = f"Hasse-Diagramm: {len(xs)} Elemente, {len(levels)} Höhen"
    res.summary = ("Totalordnung (eine Kette)" if res.total else "Teilordnung") + f"; minimal: {_elems(minimal)}, maximal: {_elems(maximal)}"
    res.steps.append(Step("Ordnung", f"R ist eine {kind}; Satz 3: auf einer endlichen Menge gibt es mindestens ein minimales und ein maximales Element.",
                          items=[("A", _elems(xs))], rule="Definition 8, Satz 3"))
    res.steps.append(Step("Minimale und maximale Elemente", "Minimal: kein Vorgänger (kein y ≠ x mit y ⪯ x). Maximal: kein Nachfolger.",
                          items=[("minimal", _elems(minimal)), ("maximal", _elems(maximal))], rule="Satz 3"))
    res.steps.append(Step("Direkte Nachfolger", "y ist direkter Nachfolger von x, wenn x ≺ y und kein z mit x ≺ z ≺ y existiert; nur diese Paare werden verbunden.",
                          table=Table(["x (unten)", "y (oben)"], [[_show(x), _show(y)] for x, y in edges[:MAX_ROWS]] + ([["…", ""]] if len(edges) > MAX_ROWS else [])), rule="Hasse-Diagramm"))
    res.steps.append(Step("Höhen", "Höhe 0: alle minimalen Elemente; ein Element liegt eine Stufe über seinem höchsten Vorgänger.",
                          table=Table(["Höhe", "Elemente"], [[str(h), _elems(lv)] for h, lv in reversed(list(enumerate(levels)))]), rule="Hasse-Diagramm"))
    # Probe: die Ordnung lässt sich entlang der Linien wieder herauslesen (reflexiv-transitiver Abschluss der Linien)
    reach = {(x, x) for x in xs} | set(edges)
    while True:
        more = {(a, d) for a, b in reach for c, d in reach if b == c} - reach
        if not more:
            break
        reach |= more
    if reach != set(res.order):
        raise AssertionError("Linien ergeben die Ordnung nicht")                 # nie erwartet
    res.steps.append(Step("Probe", "Entlang der Linien aufwärts gelesen ergibt sich genau die Ordnungsrelation."))
    res.highlights = [("minimal", _elems(minimal)), ("maximal", _elems(maximal)), ("direkte Nachfolger", len(edges))]
    return res
