#!/usr/bin/env python3
"""Tests für dmatkit.rechnen.relationen (Semesterwoche 10): python3 tests/tests_relationen.py

Soll-Werte stammen aus der Serie 10 (Beispiele Seiten 10, 13) oder aus unabhängigem Python (Mengenoperationen,
itertools, Warshall) — nie aus dem Ergebnis des Moduls selbst.
"""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from dmatkit.rechnen import relationen as RL
from dmatkit.rechnen.relationen import (all_relations, count_relations, equivalence_classes, find_relation, hasse_diagram,
                                        make_relation, relation_closure, relation_closures, relation_complement,
                                        relation_compose, relation_inverse, relation_properties, residue_classes)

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


# Unabhängige Referenzen ----------------------------------------------------------------------------------------
def compose_ref(r, s):
    return {(x, z) for (x, y) in r for (y2, z) in s if y == y2}


def warshall(r, xs):
    m = set(r)
    for k in xs:
        for i in xs:
            for j in xs:
                if (i, k) in m and (k, j) in m:
                    m.add((i, j))
    return m


def props_ref(r, xs):
    refl = all((x, x) in r for x in xs)
    irr = all((x, x) not in r for x in xs)
    sym = all((y, x) in r for x, y in r)
    anti = all(not ((y, x) in r and x != y) for x, y in r)
    asym = all((y, x) not in r for x, y in r)
    trans = all((x, w) in r for x, y in r for z, w in r if y == z)
    return {k for k, v in dict(reflexiv=refl, irreflexiv=irr, symmetrisch=sym, antisymmetrisch=anti,
                               asymmetrisch=asym, transitiv=trans).items() if v}


# 1. Seite 3 bis 5: Relationen aufstellen, Komplement, Umkehr, Verkettung
A4 = [1, 2, 3, 4]
for name, fn in (("kleiner", lambda x, y: x < y), ("kleinergleich", lambda x, y: x <= y), ("istTeilerVon", lambda x, y: y % x == 0),
                 ("gleich", lambda x, y: x == y), ("grösser", lambda x, y: x > y)):
    r = make_relation(name, A4)
    ref = {(x, y) for x in A4 for y in A4 if fn(x, y)}
    eq(set(r.relation), ref, name)
    eq(set(relation_complement(r, A4).relation), {(x, y) for x in A4 for y in A4} - ref, "Komplement " + name)
    eq(set(relation_inverse(r).relation), {(y, x) for x, y in ref}, "Umkehr " + name)
    shows(r)
eq(relation_complement(make_relation("kleiner", A4)).relation, make_relation("grössergleich", A4).relation, "kleiner-Komplement = ⩾")
eq(make_relation("x + y == 5", [1, 2, 3, 4]).relation, frozenset({(1, 4), (2, 3), (3, 2), (4, 1)}), "Regel als Text")
eq(make_relation("[1, 2], [2, 3]", [1, 2, 3]).relation, frozenset({(1, 2), (2, 3)}))
raises(ValueError, make_relation, "[1, 9]", [1, 2])
raises(Exception, make_relation, "__import__('os').system('x')", [1, 2])

# Aufgabe 2: R ∘ S und S ∘ R (Reihenfolge: erst R, dann S)
R = {(1, 2), (1, 4), (2, 4), (2, 5), (3, 3), (3, 4), (5, 2), (5, 5)}
S = {(1, 1), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (3, 2), (4, 1), (4, 5), (5, 5)}
eq(set(relation_compose(R, S).relation), compose_ref(R, S), "R∘S")
eq(set(relation_compose(S, R).relation), compose_ref(S, R), "S∘R")
ok(relation_compose(R, S).relation != relation_compose(S, R).relation, "nicht kommutativ")
shows(relation_compose(R, S))
eq(set(relation_compose([(1, 2), (2, 3)], [(2, 5), (3, 6)]).relation), {(1, 5), (2, 6)})
eq(relation_compose([], S).relation, frozenset())
# Zufallsproben
rnd = random.Random(10)
for _ in range(60):
    a = {(rnd.randint(1, 5), rnd.randint(1, 5)) for _ in range(rnd.randint(0, 12))}
    b = {(rnd.randint(1, 5), rnd.randint(1, 5)) for _ in range(rnd.randint(0, 12))}
    eq(set(relation_compose(a, b).relation), compose_ref(a, b))
    # (R ∘ S)⁻¹ = S⁻¹ ∘ R⁻¹
    eq(relation_inverse(relation_compose(a, b)).relation, relation_compose(relation_inverse(b), relation_inverse(a)).relation)
    xs = list(range(1, 6))
    eq(set(relation_properties(a, xs).properties), props_ref(a, xs), f"Eigenschaften {sorted(a)}")
    eq(set(relation_closure(a, "transitiv", xs).relation), warshall(a, xs), "transitive Hülle = Warshall")
    eq(set(relation_closure(a, "reflexiv", xs).relation), a | {(x, x) for x in xs})
    eq(set(relation_closure(a, "symmetrisch", xs).relation), a | {(y, x) for x, y in a})

# Aufgaben 3 und 4: Datenbank-Verkettungen
senators = {("Idaho", "Dirk Kempthorne"), ("Idaho", "Larry Craig"), ("Illinois", "Paul Simon"), ("Illinois", "Carol Moseley Braun"),
            ("Indiana", "Richard Lugar"), ("Indiana", "Dan Coats"), ("Iowa", "Tom Harkin"), ("Iowa", "Chuck Grassley")}
parties = {("Dan Coats", "Republican"), ("Larry Craig", "Republican"), ("Chuck Grassley", "Republican"), ("Tom Harkin", "Democratic"),
           ("Dirk Kempthorne", "Republican"), ("Richard Lugar", "Republican"), ("Carol Moseley Braun", "Democratic"), ("Paul Simon", "Democratic")}
eq(set(relation_compose(senators, parties).relation), {("Idaho", "Republican"), ("Illinois", "Democratic"), ("Indiana", "Republican"),
                                                       ("Iowa", "Republican"), ("Iowa", "Democratic")}, "Senatoren ∘ Parteien")
tage = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
mt = {(m, t) for m, t in tage.items()} | {(2, 29)}
mm = relation_compose(mt, relation_inverse(mt))                                   # Monat ∘ Monat⁻¹: Monate mit gemeinsamer Tageszahl
eq(set(mm.relation), {(a, b) for a in tage for b in tage if (tage[a] == tage[b] or {a, b} <= {2} or (a == 2 and b == 2))}
   | {(2, 2)} , "MonatTage ∘ MonatTage⁻¹")
ty = relation_compose(relation_inverse(mt), mt)
eq(set(ty.relation), {(28, 28), (28, 29), (29, 28), (29, 29)} | {(30, 30), (31, 31)}, "MonatTage⁻¹ ∘ MonatTage")
# Aufgabe 14: MonatTage ∘ MonatTage⁻¹ ist keine Äquivalenz wegen 2: [2,2] ok, aber 29/28 → alle Monate mit 28 oder 29 Tagen
ok(relation_properties(mm, list(range(1, 13))).kind == "Äquivalenz")
cl = equivalence_classes(mm, list(range(1, 13)))
eq(sorted(map(sorted, cl.classes)), [[1, 3, 5, 7, 8, 10, 12], [2], [4, 6, 9, 11]], "Klassen nach Tagen")
shows(cl)

# 2. Eigenschaften: Aufgaben 5 und 7
eq(set(relation_properties(make_relation("gleich", A4)).properties), {"reflexiv", "symmetrisch", "antisymmetrisch", "transitiv"})
eq(set(relation_properties(make_relation("kleiner", A4)).properties), {"irreflexiv", "antisymmetrisch", "asymmetrisch", "transitiv"})
eq(set(relation_properties(make_relation("kleinergleich", A4)).properties), {"reflexiv", "antisymmetrisch", "transitiv"})
eq(set(relation_properties(make_relation("istTeilerVon", A4)).properties), {"reflexiv", "antisymmetrisch", "transitiv"})
eq(relation_properties(make_relation("kleinergleich", A4)).kind, "Totalordnung")
eq(relation_properties(make_relation("istTeilerVon", A4)).kind, "Teilordnung")
eq(relation_properties(make_relation("gleich", A4)).kind, "Äquivalenz")
eq(relation_properties(make_relation("kleiner", A4)).kind, "strikte Totalordnung")
a7 = {"a": {(2, 2), (2, 3), (2, 4), (3, 2), (3, 3), (3, 4)}, "b": {(2, 4), (4, 2)}, "c": {(1, 1), (1, 2), (2, 1), (2, 2), (3, 3), (4, 4)},
      "d": {(1, 2), (2, 3), (3, 4)}, "e": {(1, 3), (1, 4), (2, 3), (2, 4), (3, 1), (3, 4)}, "f": {(1, 1), (2, 2), (3, 3), (4, 4)},
      "g": {(1, 3), (2, 4), (3, 3), (4, 1)}, "h": {(1, 1), (2, 2), (3, 1), (4, 2)}, "i": {(1, 1), (2, 1), (3, 1), (4, 1), (1, 2), (1, 3), (1, 4)},
      "j": {(1, 2), (2, 3), (3, 4), (4, 1)}}
for k, v in a7.items():
    eq(set(relation_properties(v, A4).properties), props_ref(v, A4), "Aufgabe 7" + k)
eq(relation_properties(a7["c"], A4).kind, "Äquivalenz")
res = relation_properties(a7["d"], A4)
eq(res.counterexamples["transitiv"][0], (1, 2, 3), "Gegenbeispiel transitiv")
eq(res.counterexamples["reflexiv"][0], (1,), "Gegenbeispiel reflexiv")
shows(res)
# leere Relation und leere Menge
eq(set(relation_properties([], [1, 2]).properties), {"irreflexiv", "symmetrisch", "antisymmetrisch", "asymmetrisch", "transitiv"})
eq(set(relation_properties([], []).properties), set(RL.PROPERTY_NAMES))

# Aufgabe 6 und 8
eq(len(all_relations([1, 2]).rows), 16)
eq(count_relations(2), 16)
eq(count_relations(3), 512)
for rel, props, kind in all_relations([1, 2]).rows:
    eq(set(props), props_ref(rel, [1, 2]))
# asymmetrisch = irreflexiv und antisymmetrisch (immer)
for rel, props, kind in all_relations([1, 2, 3]).rows:
    ok(("asymmetrisch" in props) == ("irreflexiv" in props and "antisymmetrisch" in props))
A3 = [1, 2, 3]
cases = {"a": (["reflexiv", "transitiv"], ["symmetrisch"]), "b": (["reflexiv", "symmetrisch"], ["transitiv"]),
         "c": (["transitiv", "symmetrisch"], ["reflexiv"]), "d": (["reflexiv"], ["symmetrisch", "transitiv"]),
         "e": (["symmetrisch"], ["reflexiv", "transitiv"]), "f": (["transitiv"], ["reflexiv", "symmetrisch"]),
         "g": ([], ["reflexiv", "symmetrisch", "transitiv"])}
for k, (m, n) in cases.items():
    f = find_relation(A3, m, n)
    p = props_ref(set(f.relation), A3)
    ok(set(m) <= p and not (set(n) & p), "Aufgabe 8" + k)
eq(len(find_relation(A3, ["symmetrisch", "transitiv"], ["reflexiv"]).relation), 0, "kleinstes Beispiel c: leere Relation")
raises(ValueError, find_relation, A3, ["reflexiv"], ["reflexiv"])
raises(ValueError, find_relation, A3, ["reflexiv", "irreflexiv"])                  # keine Relation auf nichtleerer Menge

# 3. Hüllen: Beispiel Seite 10
Rb = {("a", "d"), ("b", "a"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "c")}
xs = ["a", "b", "c", "d"]
h = relation_closures(Rb)
eq(set(h.reflexive.relation), Rb | {(x, x) for x in xs})
eq(set(h.symmetric.relation), Rb | {(y, x) for x, y in Rb})
eq(set(h.transitive.relation), warshall(Rb, xs))
eq(set(h.transitive.added), warshall(Rb, xs) - Rb)
shows(h)
eq(len(relation_closure([(1, 2), (2, 3), (3, 4)], "transitiv").added), 3)
eq(relation_closure([(1, 2)], "transitiv").added, frozenset())
raises(ValueError, relation_closure, [(1, 2)], "bunt")

# Seite 12: Äquivalenz mod 3, Aufgabe 13 mod 12
r3 = residue_classes(3)
ok(all(all(x % 3 == i for x in c) for i, c in enumerate(r3.classes)))
eq(len(residue_classes(12).classes), 12)
ok({-12, 0, 12, 24} <= set(residue_classes(12, 3).classes[0]) or {-12, 0, 12} <= set(residue_classes(12).classes[0]))
shows(r3)
raises(ValueError, residue_classes, 0)
raises(ValueError, equivalence_classes, [(1, 2)], [1, 2])

# Hasse-Diagramme (Aufgabe 15)
hd = hasse_diagram(make_relation("kleiner", [1, 2, 3, 4, 5]))
eq(hd.edges, [(1, 2), (2, 3), (3, 4), (4, 5)])
ok(hd.total and hd.strict)
eq(hd.minimal, [1])
eq(hd.maximal, [5])
P3 = RL.power_set({1, 2, 3})
sub = make_relation("Teilmenge", P3)
h3 = hasse_diagram(sub)
eq(len(h3.edges), 12, "P({1,2,3}): 12 Linien")
eq([len(l) for l in h3.levels], [1, 3, 3, 1])
eq(h3.minimal, [frozenset()])
eq(h3.maximal, [frozenset({1, 2, 3})])
h4 = hasse_diagram(make_relation("Teilmenge", RL.power_set({1, 2, 3, 4})))
eq(len(h4.edges), 32)
eq([len(l) for l in h4.levels], [1, 4, 6, 4, 1])
hd2 = hasse_diagram(make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12]))
eq(hd2.edges, [(1, 2), (1, 3), (2, 4), (2, 6), (3, 6), (4, 8), (4, 12), (6, 12)])
eq(hd2.minimal, [1])
eq(hd2.maximal, [8, 12])
eq([sorted(l) for l in hd2.levels], [[1], [2, 3], [4, 6], [8, 12]])
words = ["a", "aba", "abb", "aab", "aa", "aaaa"]
hw = hasse_diagram(make_relation("alphabetisch", words))
eq(hw.edges, [("a", "aa"), ("aa", "aaaa"), ("aaaa", "aab"), ("aab", "aba"), ("aba", "abb")], "alphabetisch: eine Kette")
ok(hw.total)
shows(hd2)
raises(ValueError, hasse_diagram, [(1, 2), (2, 1)], [1, 2])                         # nicht antisymmetrisch
# minimale/maximale Elemente existieren immer (Satz 3): Zufallsordnungen = Teilmengen zufälliger Mengen
for _ in range(30):
    base = [frozenset(rnd.sample(range(4), rnd.randint(0, 3))) for _ in range(rnd.randint(1, 6))]
    base = list(set(base))
    o = hasse_diagram(make_relation("Teilmenge", base))
    ok(o.minimal and o.maximal)
    ok(all(not any(c < m for c in base) for m in o.minimal))

# Grundmenge eines Ergebnisobjekts bleibt erhalten (auch Elemente ohne Paar)
lst = [(1,), (2,), (1, 2), (2, 2)]
rr = make_relation(lambda a, b: max(a) < min(b), lst)
eq(sorted(hasse_diagram(rr).minimal), [(1,), (1, 2)], "isolierte Elemente zählen als minimal")
eq(sorted(equivalence_classes(make_relation("gleich", [1, 2, 3])).classes, key=min), [frozenset({1}), frozenset({2}), frozenset({3})])

# Lerngerüst 10 (d): Bytes
byt = list(range(256))
byt_rel = {"gerade Summe": lambda a, b: (bin(a).count("1") + bin(b).count("1")) % 2 == 0,
           "drei erste Bits": lambda a, b: a >> 5 == b >> 5,
           "erstes und letztes Bit": lambda a, b: (a >> 7, a & 1) == (b >> 7, b & 1)}
eq(len(equivalence_classes(make_relation(byt_rel["gerade Summe"], byt), byt).classes), 2)
eq(len(equivalence_classes(make_relation(byt_rel["drei erste Bits"], byt), byt).classes), 8)
eq(len(equivalence_classes(make_relation(byt_rel["erstes und letztes Bit"], byt), byt).classes), 4)

print(f"tests_relationen.py: {N[0]} Prüfungen bestanden")
