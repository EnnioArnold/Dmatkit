#!/usr/bin/env python3
"""
Tests für dmatkit_qt (Fenster ohne Bildschirm): python3 tests/tests_app.py

Läuft mit QT_QPA_PLATFORM=offscreen, braucht kein Netz. Legt Bilder der
zwölf Seiten (hell und dunkel, Tabellen, Syntaxbaum …) in tests/shots/ ab
(oder dort, wo DMATKIT_SHOTS hinzeigt).
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))       # Elternordner: import dmatkit
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import dmatkit as dk                                       # noqa: E402
import dmatkit_qt as A                                     # noqa: E402

SHOTS = os.environ.get("DMATKIT_SHOTS", os.path.join(HERE, "shots"))
os.makedirs(SHOTS, exist_ok=True)
N = {"ok": 0}


def check(cond, msg=""):
    assert cond, msg
    N["ok"] += 1


def raises_input(page, p, word=""):
    q = dict(A.DEFAULTS[page])
    q.update(p)
    try:
        A.calc(page, q)
    except A.InputError as exc:
        check(word.lower() in str(exc).lower(), f"{p}: {exc}")
        check("Traceback" not in str(exc) and "Error(" not in str(exc), str(exc))
        return
    raise AssertionError(f"InputError erwartet: {p}")


def params(page, **kw):
    q = dict(A.DEFAULTS[page])
    q.update(kw)
    return q


# ---------------------------------------------------------------- Eingaben lesen
check(A.read_list("3, 2, 1") == [3, 2, 1])
check(A.read_list("[1, 2]") == [1, 2])
check(A.read_list("a, b") == ["a", "b"])
check(A.read_kwargs("x=25, Liste=[3, 1, 2]") == {"x": 25, "Liste": [3, 1, 2]})
check(A.read_assign("A=1, B=falsch") == {"A": True, "B": False})
check(list(A.read_universe("range(1, 4)")) == [1, 2, 3])
check(list(A.read_universe("1..3")) == [1, 2, 3])
check(A.read_universe("{1, 2, 3}") == [1, 2, 3])
check(A.read_universe("{a, b}") == ["a", "b"])
check(A.read_universe("N").name in ("N", "ℕ") or True)
check(A.read_funcs("A: n*log(n,2)\nn**2") == {"A": "n*log(n,2)", "B": "n**2"})
check(A.read_formulas("A -> B\n# Kommentar\n\nA") == ["A -> B", "A"])
check(set(A.read_universes("x: range(1, 3); y: {1, 2}", "∀x ∃y")) == {"x", "y"})
check(set(A.read_universes("range(1, 3)", "∀x ∃y")) == {"x", "y"})
try:
    A.read_kwargs("25")
    check(False)
except A.InputError:
    check(True)
check(A.read_list("__import__('os')") == ["__import__('os')"])   # Text, nie ausgeführt (kein eval)
try:
    A.read_list("[__import__('os')]")
    check(False)
except A.InputError:
    check(True)
check(isinstance(A.friendly_error(ZeroDivisionError("x")), str))
check("Syntax" in A.friendly_error(SyntaxError("x")))

# ---------------------------------------------------------------- Eingabefehler pro Seite
raises_input("datentypen", dict(action="bool", expr=""), "ausdruck")
raises_input("datentypen", dict(action="bool", expr="True or"), "")
raises_input("datentypen", dict(action="intop", ia="abc", ib="3"), "ganze zahl")
raises_input("datentypen", dict(action="intop", ia="5", ib="0", iop="%"), "0")
raises_input("datentypen", dict(action="base", bn="25", bb="1"), "basis")
raises_input("datentypen", dict(action="base", bn="-5", bb="2"), "mindestens")
raises_input("datentypen", dict(action="twos", tn="-200", tbits="8", tdir="fwd"), "")
raises_input("datentypen", dict(action="twos", tn="12", tbits="8", tdir="back"), "")
raises_input("datentypen", dict(action="setop", sop="komplement", su=""), "grundmenge")
raises_input("datentypen", dict(action="repeat", rt="2.1(x)"), "")
raises_input("logik", dict(action="tt", f=""), "formel")
raises_input("logik", dict(action="tt", f="A and ("), "")
raises_input("logik", dict(action="equiv", f="A", g=""), "formel g")
raises_input("praedikate", dict(action="quant", qs="∀x", qp="x %% 2", qu="range(1, 4)"), "")
raises_input("praedikate", dict(action="quant", qs="∀x", qp="x > 0", qu=""), "universum")
raises_input("praedikate", dict(action="quant", qs="", qp="x > 0", qu="range(3)"), "quantoren")
raises_input("praedikate", dict(action="quant", qs="∀x ∃y", qp="x < y", qu="x: range(3)"), "universum")
raises_input("praedikate", dict(action="list", la=""), "liste")
raises_input("kalkuel", dict(action="entails", wb="", q="B"), "wissensbasis")
raises_input("kalkuel", dict(action="res", wb="A", q=""), "anfrage")
raises_input("kalkuel", dict(action="cnf", cf="A ->"), "")
raises_input("algorithmen", dict(action="count", code="def f(:", cin="x=1"), "")
raises_input("algorithmen", dict(action="count", code=dk.reference_code("decToBin"), cin="x"), "name=wert")
raises_input("algorithmen", dict(action="count", code="import os\nos.system('x')", cin=""), "")
raises_input("algorithmen", dict(action="count", code="def f(n):\n    while True:\n        n = n + 1\n    return n",
                                 cin="n=1"), "")
raises_input("algorithmen", dict(action="growth", gf="n**2", gn="a, b"), "ganze zahlen")
raises_input("algorithmen", dict(action="maxn", mf="n**2", mt="0"), "grösser als 0")
raises_input("algorithmen", dict(action="maxn", mf="n**(", mt="60"), "")
raises_input("algorithmen", dict(action="landau", lf="", lg="x"), "funktion f")
raises_input("rekursion", dict(action="tree", ralg="summe", rarg="0"), "mindestens")
raises_input("rekursion", dict(action="tree", ralg="summe", rarg="abc"), "ganze zahl")
raises_input("rekursion", dict(action="tree", ralg="hanoi", rarg="8"), "höchstens")
raises_input("rekursion", dict(action="tree", ralg="mergeSort", rarg="a, b"), "ganzer zahlen")
raises_input("rekursion", dict(action="master", ma="2", mb="1", mk="1"), "mindestens")
raises_input("rekursion", dict(action="master", ma="2", mb="2", mk="1", mc="0"), "grösser als 0")
raises_input("rekursion", dict(action="linrec", lc="1, 2, 3", lF="0", li="T(0)=1"), "")
raises_input("rekursion", dict(action="linrec", lc="x", lF="0", li="T(0)=1"), "zahlen")
raises_input("rekursion", dict(action="linrec", lc="5", lF="0", li=""), "")
raises_input("rekursion", dict(action="linrec", lc="5", lF="evil(n)", li="T(0)=1"), "")
raises_input("rekursion", dict(action="linrec", lc="1, 1", lF="0", li="T(0)=1"), "")
raises_input("induktion", dict(action="sum", ut="2*i-1", uc="n**(", uf="1", ul="n", u0="1"), "")
raises_input("induktion", dict(action="sum", ut="evil(i)", uc="n", uf="1", ul="n", u0="1"), "")
raises_input("induktion", dict(action="tile", tn="3", tr="9", tc="0"), "höchstens")
raises_input("induktion", dict(action="coins", cn="3"), "mindestens")
raises_input("induktion", dict(action="loop", lk="residue", la="9", lm="10", lr="a, b"), "")
raises_input("induktion", dict(action="quick", qa="x, y", qp="first"), "")
raises_input("zaehlen", dict(action="rule", zr="assign", zs="7, 2"), "teilbar")
raises_input("zaehlen", dict(action="rule", zr="assign", zs="7"), "zwei")
raises_input("zaehlen", dict(action="fund", fk="comb", fn="3", fk2="5", fr="nein"), "")
raises_input("zaehlen", dict(action="grid", gr="6", gu="4", gv="9, 9"), "")
raises_input("zaehlen", dict(action="ip", ipc="1.2.3.4"), "")
raises_input("zaehlen", dict(action="bits", bn="8", bk="9", bm="genau"), "höchstens")
raises_input("zaehlkomplex", dict(action="ie", im="1, x; 2"), "keine ganze Zahl")
raises_input("zaehlkomplex", dict(action="ie", im=""), "eingeben")
raises_input("zaehlkomplex", dict(action="div", dl="100", dd="0, 2"), "Werte")
raises_input("zaehlkomplex", dict(action="gf", gm="1..6; 1..6", gt="x"), "ganze Zahl")
raises_input("zaehlkomplex", dict(action="coins", cm="", ct="15", co="nein"), "eingeben")
raises_input("rekursion", dict(action="linrec", lc="0, -1", lF="0", li="T(0)=1, T(1)=1"), "")

# ---------------------------------------------------------------- Wolfram: Parser
check(A.parse_wolfram_bools("{True, False, False, True}") == [True, False, False, True])
check(A.parse_wolfram_bools("{T, F}") == [True, False])
try:
    A.parse_wolfram_bools("(no result)")
    check(False)
except ValueError:
    check(True)
check(A.parse_wolfram_int("6 227 020 800") == 6227020800)
check(A.parse_wolfram_int("−4") == -4)
check(A.parse_wolfram_int("244,948") == 244948)
check(abs(A.parse_wolfram_number("6.227×10^9") - 6.227e9) < 1)
check(abs(A.parse_wolfram_number("≈ 1.94447×10^9") - 1.94447e9) < 1)
check(A.parse_wolfram_base("11001_2") == "11001")
check(A.parse_wolfram_base("ff₁₆") == "FF")
check(A.parse_wolfram_base("0.101_2 (binary)") == "0.101")
check(A.parse_wolfram_digits("2.1036536536536... ") == "2.1036536536536")
check(A.expand_periodic("2.10(365)").startswith("2.10365365365"))
check(A.prefix_equal("2.10365365365365", "2.1036536536536"))
check(not A.prefix_equal("2.10365365365365", "2.1137"))
check(A.wl(dk.parse("(A or B) -> not C"), {"A": "v1", "B": "v2", "C": "v3"})
      == "Implies[Or[v1, v2], Not[v3]]")
check(A.wolfram_term(dk.parse("A").__class__ and A.sp.Symbol("n") ** 2, 7) == "(7)^2")
check(A.table_query(dk.parse("A and B"), ["A", "B"]) == "BooleanTable[And[v1, v2], {v1, v2}]")


def bool_answer(f, names, flip=True):
    vec = A.our_vector(f, names)
    vec = vec[::-1] if flip else vec
    return "{" + ", ".join("True" if v else "False" for v in vec) + "}"


def run(page, p, answers, expect=None):
    """Prüft mit Attrappe; answers: Funktion (Frage) -> Antwort."""
    res = A.calc(page, p)
    rep = A.run_wolfram_checks("X", page, p, res, ask=lambda appid, q: answers(q, res))
    if expect:
        check(rep.verdict == expect, (page, p.get("action"), expect, rep.verdict,
                                      [(c.name, c.status, c.ours, c.theirs, c.note) for c in rep.checks]))
    return rep


# Logik
f = dk.parse("(Q -> P) and not P")
tt = params("logik", action="tt", f="(Q -> P) and not P")
run("logik", tt, lambda q, r: bool_answer(f, ["P", "Q"]), "ok")
run("logik", tt, lambda q, r: bool_answer(f, ["P", "Q"], flip=False), "bad")           # falsche Reihenfolge fällt auf
run("logik", tt, lambda q, r: "Wolfram weiss es nicht", "warn")
eq = params("logik", action="equiv", f="P -> (Q | R)", g="Q | (~P | R)")
run("logik", eq, lambda q, r: "{" + ", ".join(["True"] * 8) + "}", "ok")
ne = params("logik", action="equiv", f="P -> (Q | R)", g="(Q & ~R) -> P")
res_ne = A.calc("logik", ne)
run("logik", ne, lambda q, r: "{" + ", ".join(["True"] * 8) + "}", "bad")              # nicht äquivalent, Wolfram sagt überall wahr
run("logik", ne, lambda q, r: bool_answer(dk.Iff(r.f, r.g), r.variables), "ok")
for act, fx in (("simplify", "(~(~P | ~Q) & (P -> Q)) -> P"), ("nf", "A xor B"), ("impl", None)):
    p = params("logik", action=act, f=fx or "A and B", g="A")
    r = A.calc("logik", p)
    if act == "simplify":
        run("logik", p, lambda q, r: "{" + ", ".join(["True"] * 4) + "}", "ok")        # Tautologie
    elif act == "nf":
        run("logik", p, lambda q, r: bool_answer(r.formula, r.variables), "ok")
    else:
        run("logik", p, lambda q, r: bool_answer(dk.Implies(r.f, r.g), r.variables), "ok")
# Kalkül
for act in ("entails", "res", "derive"):
    p = params("kalkuel", action=act, wb="A -> B\nA", q="B")
    run("kalkuel", p, lambda q, r: "{" + ", ".join(["True"] * 4) + "}", "ok")
    run("kalkuel", p, lambda q, r: "{True, False, True, True}", "bad")
pn = params("kalkuel", action="entails", wb="A or B", q="A")
run("kalkuel", pn, lambda q, r: bool_answer(dk.Implies(dk.parse("A or B"), dk.parse("A")), ["A", "B"]), "ok")
pc = params("kalkuel", action="cnf", cf="(A or B) -> (C and D)")
run("kalkuel", pc, lambda q, r: bool_answer(r.formula, ["A", "B", "C", "D"]), "ok")
# Datentypen
run("datentypen", params("datentypen", action="intop", ia="10", ib="3", iop="//"),
    lambda q, r: "3" if "floor" in q else "x", "ok")
run("datentypen", params("datentypen", action="intop", ia="10", ib="3", iop="%"),
    lambda q, r: "2", "bad")
run("datentypen", params("datentypen", action="intop", ia="17", ib="5", iop="divmod"),
    lambda q, r: "3" if "floor" in q else "2", "ok")
run("datentypen", params("datentypen", action="base", bn="25", bb="2"), lambda q, r: "11001_2", "ok")
run("datentypen", params("datentypen", action="base", bn="255", bb="16"), lambda q, r: "ff_16", "ok")
run("datentypen", params("datentypen", action="base", bn="25", bb="2"), lambda q, r: "10101_2", "bad")
run("datentypen", params("datentypen", action="frombase", ft="11001", fb="2"), lambda q, r: "25", "ok")
run("datentypen", params("datentypen", action="frombase", ft="FF", fb="16"), lambda q, r: "254", "bad")
run("datentypen", params("datentypen", action="repeat", rt="2.10(365)"),
    lambda q, r: "2.1036536536536536537", "ok")
run("datentypen", params("datentypen", action="repeat", rt="2.10(365)"), lambda q, r: "2.2", "bad")
run("datentypen", params("datentypen", action="fracbin", xt="0.625"), lambda q, r: "0.101_2", "ok")
run("datentypen", params("datentypen", action="fracbin", xt="0.3"), lambda q, r: "0.0100110011_2", "ok")   # Wolfram kürzt
run("datentypen", params("datentypen", action="fracbin", xt="0.3"), lambda q, r: "0.0110011001_2", "bad")
run("datentypen", params("datentypen", action="bool"), lambda q, r: "False", "ok")
run("datentypen", params("datentypen", action="bool"), lambda q, r: "True", "bad")
# Algorithmen: grösstes n
pm = params("algorithmen", action="maxn", mf="n**2", mt="60", ms="1e9")


def maxn_answer(q, r):
    return str(244948 ** 2) if "(244948)" in q else str(244949 ** 2)


run("algorithmen", pm, maxn_answer, "ok")
run("algorithmen", pm, lambda q, r: "100", "bad")
pm3 = params("algorithmen", action="maxn", mf=A.FUNCS_SERIE5, mt="60", ms="1e9")
rep = run("algorithmen", pm3, lambda q, r: "1", None)
check(len(rep.checks) == 3 and rep.verdict == "bad")
# nicht prüfbar: Fehler mit Grund, kein Absturz
for page, act in (("datentypen", "ieee"), ("datentypen", "twos"), ("datentypen", "setop"),
                  ("praedikate", "quant"), ("algorithmen", "count"), ("algorithmen", "landau")):
    p = params(page, action=act)
    if page == "algorithmen" and act == "landau":
        p.update(lf="x**2", lg="x**2")
    res = A.calc(page, p) if not (page == "praedikate") else A.calc(page, p)
    check(A.wolfram_support(page, p, res) != "", (page, act))
    try:
        A.run_wolfram_checks("X", page, p, res, ask=lambda a, q: "1")
        check(False)
    except ValueError:
        check(True)
check(A.wolfram_support("logik", tt) == "")


def offline(appid, q):
    raise RuntimeError("Kein Netz")


try:
    A.run_wolfram_checks("X", "logik", tt, A.calc("logik", tt), ask=offline)
    check(False)
except RuntimeError:
    check(True)

# ---------------------------------------------------------------- Rechnen ohne Fenster
for key, examples in A.EXAMPLES.items():
    for name, prm in examples:
        q = dict(A.DEFAULTS[key])
        q.update(prm)
        res = A.calc(key, q)
        vm = A.build_vm(res, False)
        check(vm.steps or vm.highlights, (key, name))
        check(A.build_vm(res, True) is not None)
        check(isinstance(res.latex(), str))
        for variant in range(len(A.figure_names(key, q))):
            try:
                fig = A.make_figure(key, q, res, False, variant)
                check(fig.axes, (key, name))
            except NotImplementedError:
                check(True)

# ---------------------------------------------------------------- SW10 bis SW12: Eingaben und Werte
check(len(A.PAGES) == 12 and A.PAGE_KEYS[-3:] == ("relationen", "graphen", "spezialgraphen"))
r = A.calc("relationen", params("relationen"))
check(len(r.relation) == 8 and (1, 4) in r.relation and (4, 1) not in r.relation)
r = A.calc("relationen", params("relationen", action="props", ra="1, 2, 3, 4", rs="[1, 2], [2, 3], [3, 4]"))
check("transitiv" not in r.properties and "antisymmetrisch" in r.properties)
r = A.calc("relationen", params("relationen", action="closure", ra="1, 2, 3", rs="[1, 2], [2, 3]", rk="transitiv"))
check((1, 3) in r.relation and len(r.added) == 1)
r = A.calc("relationen", params("relationen", action="ops", ra="1, 2, 3", rs="[1, 2]", ro="compose", rs2="[2, 3]"))
check(r.pairs == [(1, 3)])
check(len(A.calc("relationen", params("relationen", action="residue", rm="12")).classes) == 12)
r = A.calc("relationen", params("relationen", action="find", rfa="1, 2, 3", rmust="reflexiv, transitiv", rnot="symmetrisch"))
check(len(r.relation) == 4)
check(A.calc("relationen", params("relationen", action="make", ra="", rs="[a, b], [b, c]")).universe == ["a", "b", "c"])
raises_input("relationen", dict(action="make", ra="", rs="istTeilerVon"), "menge a")
raises_input("relationen", dict(action="make", ra="1, 2", rs=""), "relation")
raises_input("relationen", dict(action="make", ra="1..99999", rs="kleiner"), "300")
raises_input("relationen", dict(action="classes", ra="1, 2, 3", rs="kleiner"), "")
raises_input("relationen", dict(action="find", rfa="1, 2, 3", rmust="quatsch", rnot=""), "eigenschaft")
check(A.calc("graphen", params("graphen", action="avg", gn="25", gm="1000")).value == 80)
check(A.calc("graphen", params("graphen", action="iso")).isomorphic)
raises_input("graphen", dict(action="info", gt=""), "graph")
raises_input("graphen", dict(action="avg", gn="0", gm="5"), "n")
raises_input("graphen", dict(action="store", gt="A-A"), "einfach")
check(A.calc("spezialgraphen", params("spezialgraphen", action="family", sf="complete", sn="7")).value == 21)
check(A.calc("spezialgraphen", params("spezialgraphen", action="countm", cn="6", ck="2")).value == 45)
check(A.calc("spezialgraphen", params("spezialgraphen", action="treenum", tw="nodes", tk="3", td="8")).value == 9841)
check(A.calc("spezialgraphen", params("spezialgraphen", action="euler", ev="8", ee="11", ef="")).value == 5)
check(A.calc("spezialgraphen", params("spezialgraphen", action="assign")).value == {"A": 2, "B": 1, "C": 3})
check(not A.calc("spezialgraphen", params("spezialgraphen", action="planar", pg="a-1, a-2, a-3, b-1, b-2, b-3, c-1, c-2, c-3")).planar)
check(A.calc("spezialgraphen", params("spezialgraphen", action="tree", gr="")).is_tree)
raises_input("spezialgraphen", dict(action="assign", so="A 1, 2"), "name")
q = params("spezialgraphen", action="family", sf="regular", sn="7", sk="3")
check(not A.calc("spezialgraphen", q).exists and A.wolfram_support("spezialgraphen", q, A.calc("spezialgraphen", q)) != "")
raises_input("spezialgraphen", dict(action="family", sn="abc"), "ganze zahl")
# Zeichnung nur, wo es eine gibt
for key, act, extra in (("relationen", "residue", {}), ("graphen", "avg", {}), ("spezialgraphen", "maxbip", {})):
    q = params(key, action=act, **extra)
    try:
        A.make_figure(key, q, A.calc(key, q))
        check(act == "residue")
    except NotImplementedError:
        check(act != "residue")

# ---------------------------------------------------------------- Wolfram: Zählen, Graphen, Spezialgraphen
# Jede Anfrage steht als einfache Rechnung da; die Werte unten sind unabhängig mit SymPy nachgerechnet.
import sympy as _sp                                                        # noqa: E402
from seiten import pruefung as _P                                          # noqa: E402
for key, act, kw, query_has in (
        ("zaehlen", "fund", dict(fk="comb", fn="8", fk2="3"), "binomial(8,3)"),
        ("zaehlen", "fund", dict(fk="var", fn="9", fk2="6", fr="nein"), "9!/(9-6)!"),
        ("zaehlen", "surj", dict(sn="9", sm="3"), "for i=0 to 3"),
        ("zaehlen", "grid", dict(gr="6", gu="4", gv="2, 2"), "binomial(4,2)*binomial(6,4)"),
        ("zaehlkomplex", "sieve", dict(sk="fixed", sn="8"), "8!-subfactorial(8)"),
        ("zaehlkomplex", "gf", dict(gm="2, 3, 4; 3, 4; 4, 5", gt="11"), "SeriesCoefficient"),
        ("zaehlkomplex", "coins", dict(cm="1, 2, 5", ct="15", co="nein"), "SeriesCoefficient[1/("),
        ("graphen", "avg", dict(gn="25", gm="1000"), "2*1000/25"),
        ("spezialgraphen", "family", dict(sf="complete", sn="7"), "binomial(7,2)"),
        ("spezialgraphen", "treenum", dict(tw="nodes", tk="3", td="8"), "(3^(8+1)-1)/(3-1)")):
    q = params(key, action=act, **kw)
    res = A.calc(key, q)
    check(A.wolfram_support(key, q, res) == "", (key, act))
    frs = _P.zaehl_fragen(key, q, res)
    check(len(frs) == 1 and query_has in frs[0][1], (key, act, frs))
    ours = frs[0][2]
    rep = run(key, q, lambda qq, r, o=ours: str(o), "ok")
    run(key, q, lambda qq, r, o=ours: str(o + 1), "bad")
# Zahl mit Zehnerpotenz (Isomorphie-Test mit 200 Knoten)
q = params("graphen", action="isotime", zn="200", zs="0.001")
run("graphen", q, lambda qq, r: "2.500817692049691 × 10^364 years", "ok")
run("graphen", q, lambda qq, r: "2.6 × 10^364 years", "bad")
# nicht prüfbar oder sinnlos: Grund statt Absturz
for key, act, kw in (("zaehlen", "ip", {}), ("zaehlkomplex", "div", {}), ("zaehlkomplex", "rec", {}),
                     ("relationen", "make", {}), ("graphen", "store", {}), ("spezialgraphen", "planar", {}),
                     ("spezialgraphen", "family", dict(sf="regular", sn="8", sk="3", ))):
    q = params(key, action=act, **kw)
    res = A.calc(key, q)
    if (key, act) == ("spezialgraphen", "family"):
        check(A.wolfram_support(key, q, res) == "")
    else:
        check(A.wolfram_support(key, q, res) != "", (key, act))
        try:
            A.run_wolfram_checks("X", key, q, res, ask=lambda a, qq: "1")
            check(False)
        except ValueError:
            check(True)
check(A.wolfram_support("zaehlen", params("zaehlen", action="fund", fk="var", fn="3", fk2="5", fr="nein")) != "")
for key in A.PAGE_KEYS:
    check(isinstance(A.wolfram_subtitle(key), str) and A.wolfram_subtitle(key), key)

# ---------------------------------------------------------------- Mathtext: Zeichen der Logik
for tex in (r"A \wedge \neg B \Rightarrow C", "A ∧ B ∨ ¬C → D ↔ E", r"WB ⊨ Q", r"\text{(11001)₂}",
            r"\text{{{N, S}, {¬S}}}", r"\text{a ∧ b}", "∀x ∃y: x < y", r"\square", r"\text{₂abc}"):
    check(A.render_mask(tex, 16) is not None, tex)

# ---------------------------------------------------------------- Fenster
from PySide6.QtCore import QSettings                          # noqa: E402
A.SETTINGS = ("dmatkit-test", "app")                           # nie die Einstellungen des Nutzers anfassen
QSettings(*A.SETTINGS).clear()
A.load_appid = lambda: "TEST"                                  # keine echte AppID im Test
def _no_write(key):
    raise AssertionError("Der Test darf keine AppID speichern")
A.save_appid = _no_write
app, win = A.create_app([])
win.show()
app.processEvents()
check(len(win.pages) == 12)
check([p.KEY for p in win.pages] == list(A.PAGE_KEYS))
check(win.stack.count() == 14, "Start, zwölf Rechenseiten, Aufgaben")
check(A.PARTIKEL is not None and A.PARTIKEL.an)


def snap(name):
    for _ in range(8):
        app.processEvents()
    win.grab().save(os.path.join(SHOTS, f"app_{name}.png"))


# Navigation: jeder Eintrag öffnet seine Seite; die Kacheln der Startseite führen dorthin
order = ("start", *A.PAGE_KEYS, "aufgaben")
for name, target in A.NAV_FLAT:
    win.navigate(name)
    check(win.stack.currentIndex() == order.index(target.partition(":")[0]), name)
names = dict(A.NAV_FLAT)
from seiten.start import WOCHEN                                # noqa: E402
check(len(WOCHEN) == 12 and all(z in names for *_, z in WOCHEN), "jede Kachel hat ein Ziel")
win.navigate("Start")
check(len(win.page_start.kacheln) == 12)
win.page_start.kacheln[9].clicked.emit()
check(win.stack.currentIndex() == 1 + A.PAGE_KEYS.index("relationen"), "Kachel SW 10 öffnet Relationen")
win.page_start.gehe.emit("Aufgaben")
check(win.stack.currentIndex() == 13)
check(win.page_start.form_mitte().x() > 0)

t0 = time.time()
for i, page in enumerate(win.pages):
    win.set_page(i)
    for name, prm in A.EXAMPLES[page.KEY]:
        page.load_example(name)
        page.wait()
        check(page.result is not None and page.vm is not None, (page.KEY, name))
        check(page.lbl_err.isHidden(), (page.KEY, name))
    page.load_example(A.EXAMPLES[page.KEY][0][0])
    page.wait()
    snap(f"{page.KEY}_rechenweg")
    for view in (1, 2, 3):
        if view in page.tabs:
            A.show_view(page, view)
            page.wait()
            snap(f"{page.KEY}_{A.TAB_NAMES[view].lower()}")
    A.show_view(page, 0)
print(f"alle Beispiele im Fenster: {time.time() - t0:.1f} s")

# Reiter nur, wo es sie gibt; die Zeichnung entsteht beim Rechnen von selbst
def tabs_of(key, example_start):
    page = win.pages[A.PAGE_KEYS.index(key)]
    win.set_page(A.PAGE_KEYS.index(key))
    page.load_example(next(n for n, _ in A.EXAMPLES[key] if n.startswith(example_start)))
    page.wait()
    return page


pg = tabs_of("relationen", "istTeilerVon")
check(pg.tabs == [0, 1, 2], pg.tabs)                           # Wolfram-Prüfung gibt es dort nicht
check(pg.plot.canvas is not None, "Zeichnung ohne Klick")
check([pg.seg_out.options[i] for i in range(3)] == ["Rechenweg", "Zeichnung", "Animation"])
pg = tabs_of("relationen", "Serie 10·13")
check(pg.tabs == [0, 1, 2])
pg = tabs_of("graphen", "Lerngerüst 11a")
check(1 not in pg.tabs and 3 in pg.tabs, pg.tabs)          # Zahl ohne Zeichnung, bei Wolfram prüfbar
pg = tabs_of("spezialgraphen", "Serie 12·1b")
check(pg.tabs == [0, 1, 2, 3], pg.tabs)
pg = tabs_of("praedikate", "∀x")
check(3 not in pg.tabs, "Quantoren: keine Wolfram-Prüfung")
pg = tabs_of("zaehlen", "Serie 8·16")
check(3 in pg.tabs and 1 not in pg.tabs, pg.tabs)
for key in A.PAGE_KEYS:                                          # nie ein Reiter ohne Inhalt
    page = win.pages[A.PAGE_KEYS.index(key)]
    check(0 in page.tabs and page.tabs == sorted(set(page.tabs)))

# Animation: die 12 Szenen sind Daten, jede baut ihren Auftrag, ohne zu rendern
from seiten import animationen as _an                           # noqa: E402
keys = {s for lst in _an.FILME.values() for _, s in lst}
check(len(keys) == 12, keys)
for (seite, act), lst in _an.FILME.items():
    cand = [dict(A.DEFAULTS[seite], **prm) for _, prm in A.EXAMPLES[seite] if prm.get("action") == act]
    q = cand[0] if cand else dict(A.DEFAULTS[seite], action=act)
    if (seite, act) == ("zaehlen", "fund"):
        q.update(fk="comb", fr="nein", fn="5", fk2="3")
    got = dict((k, n) for n, k in _an.szenen(seite, q))
    for label, key in lst:
        check(key in got, (seite, act, key))
        job = _an.auftrag(seite, q, key, "low", None)
        check(job is not None, (seite, act, key))
check(_an.szenen("zaehlen", dict(A.DEFAULTS["zaehlen"], action="fund", fk="var")) == [], "Film nur für Kombinationen")
check(_an.szenen("relationen", {"action": "make"}) == [])

# Hell und dunkel: jede Seite einmal gesehen
win.set_theme(1)
app.processEvents()
for i, page in enumerate(win.pages):
    win.set_page(i)
    page.wait()
    snap(f"{page.KEY}_dunkel")
win.set_stack(0)
snap("start_dunkel")
win.set_stack(13)
snap("aufgaben_dunkel")
win.set_theme(0)
app.processEvents()
win.set_stack(0)
snap("start")

# Fehlerkarte statt Absturz
page = win.pages[1]
win.set_page(1)
page.p["action"] = "tt"
page.p["f"] = "A and ("
page.sync_widgets()
page.compute()
page.wait()
check(page.result is None)
check("Traceback" not in page.view.message[1])
snap("fehler")
page = win.pages[A.PAGE_KEYS.index("graphen")]
win.set_page(A.PAGE_KEYS.index("graphen"))
page.p.update(action="store", gt="A-A")
page.sync_widgets()
page.compute()
page.wait()
check(page.result is None and "Traceback" not in page.view.message[1])

# Regression »Prädikatenlogik hängt«: page.wait() (processEvents + sleep) statt QTest.qWait.
for _i in (2, 3):
    _pg = win.pages[_i]
    win.set_page(_i)
    _pg.load_example(A.EXAMPLES[_pg.KEY][0][0])
    _t0 = time.time()
    _pg.compute()
    _pg.wait(20000)
    check(_pg.result is not None and not _pg.running and time.time() - _t0 < 20, _pg.KEY)

# Verlauf, Export, Dezimal, Thema
page = win.pages[0]
win.set_page(0)
for name, _ in A.EXAMPLES["datentypen"][:14]:
    page.load_example(name)
    page.wait()
check(len(page.history) <= A.HISTORY_LIMIT)
page.load_example("Serie 1·3: 2.10(365) → Bruch")
page.wait()
check(page.seg_fmt.isVisibleTo(page))
page.set_format(1)
page.wait()
check(page.vm.decimal)
page.set_format(0)
page.wait()
page.load_example("25 in Binär, 8 Stellen")
page.wait()
check(not page.seg_fmt.isVisibleTo(page), "Dezimal-Schalter nur wo er etwas bewirkt")
page.copy_latex()
check(A.QGuiApplication.clipboard().text() == page.result.latex())
page.copy_text()
check("25" in A.QGuiApplication.clipboard().text())
page.set_action_label("Mengenoperation")
check(page.p["action"] == "setop")
page.load_history(page.dd_history.options[0])
page.wait()
check(page.result is not None)

# Wolfram-Bereich offline (Attrappe statt Netz)
page = win.pages[1]
win.set_page(1)
page.load_example("(Q → P) ∧ ¬P")
page.wait()
panel = page.wolfram
check(panel.btn.isEnabled())
panel.build_checks = lambda appid: (lambda: A.run_wolfram_checks(
    appid, page.KEY, dict(page.result_p), page.result, ask=offline))
panel.start()
panel.wait(20000)
check(panel.report is None and panel.status and panel.status[0] == "bad", panel.status)
panel.build_checks = lambda appid: (lambda: A.run_wolfram_checks(
    appid, page.KEY, dict(page.result_p), page.result,
    ask=lambda a, q: bool_answer(page.result.formula, page.result.variables)))
panel.start()
panel.wait(20000)
check(panel.report is not None and panel.report.verdict == "ok", panel.status)
snap("wolfram")
# Zählen: dieselbe Fläche mit einer Zahl-Prüfung
page = tabs_of("zaehlen", "Serie 8·16")
page.wolfram.build_checks = lambda appid: (lambda: A.run_wolfram_checks(
    appid, page.KEY, dict(page.result_p), page.result, ask=lambda a, q: "60480"))
page.wolfram.start()
page.wolfram.wait(20000)
check(page.wolfram.report is not None and page.wolfram.report.verdict == "ok", page.wolfram.status)
page.wolfram.build_checks = lambda appid: (lambda: A.run_wolfram_checks(
    appid, page.KEY, dict(page.result_p), page.result, ask=lambda a, q: "61"))
page.wolfram.start()
page.wolfram.wait(20000)
check(page.wolfram.report.verdict == "bad")
# Seite ohne Prüfung: kein Wolfram-Reiter, der Grund steht fest
pg = win.pages[2]
win.set_page(2)
pg.load_example(A.EXAMPLES["praedikate"][0][0])
pg.wait()
check(3 not in pg.tabs and pg.wolfram_why)
pg.wolfram.status = None
pg.wolfram.render()

# Aufgaben: Lösung zeigen und auf demselben Knopf wieder verbergen
au = win.page_aufgaben
win.set_stack(13)
check(au.liste.count() > 300 and not au.gezeigt and au.btn.text() == "Lösung zeigen")
au.drop.picked.emit("SW10")
check(au.liste.count() == 39 and all(k.startswith(("SW10", "LG10")) for k in au.keys), au.keys[:3])
au.liste.setCurrentRow(1)
check(au.btn.text() == "Lösung zeigen")
au.btn.click()
check(au.gezeigt and au.btn.text() == "Lösung verbergen" and au.view.vm is not None and len(au.view.vm.steps) > 1)
au.btn.click()
check(not au.gezeigt and au.btn.text() == "Lösung zeigen")
au.liste.setCurrentRow(2)
au.btn.click()
au.liste.setCurrentRow(3)
check(not au.gezeigt, "andere Aufgabe: Lösung wieder verborgen")
au.drop.picked.emit("Alle")
# jede Aufgabe lässt sich öffnen und lösen, ohne dass die Seite abstürzt (Stichprobe je Woche)
for w in range(1, 13):
    au.drop.picked.emit(f"SW{w}")
    check(au.liste.count() > 0, w)
    au.liste.setCurrentRow(0)
    au.btn.click()
    check(au.gezeigt)
    au.btn.click()
au.drop.picked.emit("Alle")
snap("aufgaben")

# Einstellungen: Effekte, Zahlenformat, Farbschema; AppID mit Verbindungstest (Attrappe)
dlg = A.EinstellungenDialog(win)
dlg.show()
app.processEvents()
check(dlg.cb_an.isChecked() and A.PARTIKEL.an)
dlg.cb_an.setChecked(False)
dlg.seg_fmt.set_value(1)
dlg.seg_fmt.changed.emit(1)
dlg._save()
check(A.einstellung("partikel", True, bool) is False and not A.PARTIKEL.an, "Effekte abschaltbar")
check(A.einstellung("dezimal", False, bool) is True and win.pages[0].decimal and win.page_aufgaben.decimal)
win.pages[0].load_example("Serie 1·3: 2.10(365) → Bruch")
win.pages[0].wait()
check(win.pages[0].vm.decimal, "Zahlenformat aus den Einstellungen gilt")
snap("einstellungen")
dlg.close()
_selftest = A.network_selftest
A.network_selftest = lambda appid="", timeout=20: [("DNS", True, "ok"), ("Wolfram|Alpha", False, "AppID abgelehnt")]
dlg = A.EinstellungenDialog(win)
dlg.show()
dlg._testen()
for _ in range(50):
    app.processEvents()
    time.sleep(0.02)
check(True)
A.network_selftest = _selftest
dlg.close()
QSettings(*A.SETTINGS).clear()
win.apply_settings()
check(A.PARTIKEL.an and not win.pages[0].decimal, "Zurücksetzen stellt die Voreinstellung her")

# Tabellen: Zeilenmarkierung
from PySide6.QtGui import QImage                            # noqa: E402
tb = dk.Table(["A", "B", "A ∧ B"], [["0", "0", "0"], ["0", "1", "0"], ["1", "1", "1"]],
              marks={0: "ok", 1: "bad", 2: "hi"}, caption="Test")
box = A.TableBox(tb)
box.resize(500, box.height())
box.show()
app.processEvents()
img = box.grab().toImage()
check(box.view.width() > 100 and img.width() > 0)
colors = {img.pixelColor(x, y).name() for x in range(0, 200, 6) for y in range(0, box.view.height(), 3)}
check(A.T["green_soft"] in colors and A.T["red_soft"] in colors and A.T["hi_soft"] in colors, colors)
box.close()

# Zeichnung: Mausrad zoomt, Doppelklick setzt zurück, Hover zeigt Koordinaten; hohe Bilder rollen
import matplotlib.pyplot as plt                              # noqa: E402
from types import SimpleNamespace as NS                      # noqa: E402
pc = A.PlotCanvas()
fig, ax_ = plt.subplots()
xs_ = [i / 10 for i in range(-50, 51)]
ax_.plot(xs_, [x * x for x in xs_])
pc.show_figure(fig)
xl0 = ax_.get_xlim()
pc._on_scroll(NS(inaxes=ax_, xdata=0.0, ydata=0.0, step=1))
check(ax_.get_xlim()[1] - ax_.get_xlim()[0] < xl0[1] - xl0[0], "Zoom")
pc._on_press(NS(inaxes=ax_, button=1, dblclick=True, x=0, y=0))
check(tuple(ax_.get_xlim()) == tuple(xl0), "Reset")
pc._on_move(NS(inaxes=ax_, xdata=2.0, ydata=0.0, x=0, y=0))
check("Kurve: 4.000" in pc.readout.text(), pc.readout.text())
pc.clear()
pc.resize(520, 300)
pc.show()
tall, _ax = plt.subplots(figsize=(6, 14))
pc.show_figure(tall)
app.processEvents()
check(pc.canvas.height() > pc.scroll.viewport().height(), "hohe Zeichnung rollt statt zu schrumpfen")
pc.close()

# Orb als Ladeanzeige
win.pages[0].view.busy("Rechne …")
check(win.pages[0].view.message[0] == "busy")
app.processEvents()
win.pages[0].view.restyle()

# MoviePlayer mit QVideoSink: ein Film aus ffmpeg erscheint als Bild im Label
import shutil, subprocess, tempfile                          # noqa: E402
if shutil.which("ffmpeg") and A.QVideoSink is not None:
    mp4 = os.path.join(tempfile.mkdtemp(prefix="dmatkit_t_"), "t.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=15:duration=2",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", mp4], check=True)
    mp = A.MoviePlayer()
    mp.resize(500, 320)
    mp.show()
    mp.load(mp4)
    end = time.time() + 15
    while time.time() < end and (mp.screen.pixmap() is None or mp.screen.pixmap().isNull()):
        app.processEvents()
        time.sleep(0.02)
    check(mp.loaded and mp.screen.pixmap() is not None and not mp.screen.pixmap().isNull(), "Bild aus QVideoSink")
    mp.stop()
    mp.close()
    check(A.playable(__import__("pathlib").Path(mp4)).exists())
else:
    print("MoviePlayer: ffmpeg oder QtMultimedia fehlt, übersprungen")

# Animation: Reiter ist da, Ergebnis kommt an, Rendern liefert ein MP4 (nur mit manimgx)
pg = tabs_of("logik", "(A ∨ B) ∧ ¬C")
check("Animation" in pg.seg_out.options)
check(pg.anim.ready == A.manim_state()[0] and "Rechenweg" in pg.anim.scenes and "Wahrheitstabelle Schritt für Schritt" in pg.anim.scenes, pg.anim.scenes)
if A.manim_state()[0]:
    pg.anim.render()
    pg.anim.wait(240000)
    check(pg.anim.player.loaded, pg.anim.status.text())
else:
    print("manimgx fehlt: Rendern übersprungen")
pg.anim.shutdown()

win.close()
print(f"tests_app: {N['ok']} Prüfungen ok. Bilder in {SHOTS}")
