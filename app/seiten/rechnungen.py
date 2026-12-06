"""
Die Rechnungen der App als Daten und Funktionen, ganz ohne Fenster: Eingaben lesen (nie eval),
die Seiten SW1 bis SW12 mit ihren Feldern und Beispielen, `calc` (Text-Eingaben -> dmatkit-Ergebnis)
und `make_figure` (Ergebnis -> Matplotlib-Figur). `dmatkit_qt` zeigt das nur an; die Tests rufen es direkt auf.
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

import numpy as np
import sympy as sp

import dmatkit as dk
from dmatkit.rechnen.core import fmt

MINUS = "−"


# ==========================================================================
# Eingaben lesen und Fehler freundlich sagen
# ==========================================================================
#
# Alles in diesem und den folgenden Abschnitten bis »Farben und Schriften«
# kommt ohne Fenster aus und lässt sich im Test direkt aufrufen. Nichts davon
# benutzt eval: Zahlen, Listen und Mengen liest ast.literal_eval, Formeln und
# Prädikate liest der Kern selbst.

class InputError(ValueError):
    """Eine Eingabe, die der Mensch korrigieren kann — mit fertigem Satz."""


FORMULA_HELP = ("Erlaubt sind and/or/not/xor, ∧ ∨ ¬ ⊕, -> und <->, Klammern sowie "
                "Variablen wie A, B, P, Q (Beispiel: (A or B) and not C).")
MAX_INPUT = 4000


def _clip(text: str, what: str = "Die Eingabe") -> str:
    if len(text) > MAX_INPUT:
        raise InputError(f"{what} ist zu lang (höchstens {MAX_INPUT} Zeichen).")
    return text


def get_text(p: dict, key: str, what: str) -> str:
    s = (p.get(key) or "").strip()
    if not s:
        raise InputError(f"Bitte {what} eingeben.")
    return _clip(s)


def get_int(p: dict, key: str, what: str, lo: int | None = None, hi: int | None = None) -> int:
    raw = get_text(p, key, what)
    s = raw.replace(MINUS, "-").replace("'", "").replace("’", "").replace("_", "").replace(" ", "")
    try:
        value = int(s)
    except ValueError:
        raise InputError(f"»{raw}« ist keine ganze Zahl (gebraucht für {what}).") from None
    if lo is not None and value < lo:
        raise InputError(f"{what[0].upper() + what[1:]} muss mindestens {lo} sein (eingegeben: {value}).")
    if hi is not None and value > hi:
        raise InputError(f"{what[0].upper() + what[1:]} darf höchstens {hi} sein (eingegeben: {value}).")
    return value


def get_fraction(p: dict, key: str, what: str, positive: bool = True) -> Fraction:
    raw = get_text(p, key, what)
    try:
        value = Fraction(raw.replace(",", ".").replace(MINUS, "-").replace(" ", ""))
    except (ValueError, ZeroDivisionError):
        raise InputError(f"»{raw}« ist keine Zahl (gebraucht für {what}). Erlaubt sind 60, 0.5, "
                         "3/2 oder 1e9.") from None
    if positive and value <= 0:
        raise InputError(f"{what[0].upper() + what[1:]} muss grösser als 0 sein.")
    return value


def split_top(text: str, sep: str = ",") -> list[str]:
    """Teilt an `sep` ausserhalb von Klammern und Anführungszeichen."""
    parts, depth, quote, cur = [], 0, "", []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [x.strip() for x in parts if x.strip()]


def _literal(text: str, what: str):
    try:
        return ast.literal_eval(text.strip())
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        raise InputError(f"»{text.strip()[:40]}« lässt sich nicht lesen ({what}). Erlaubt sind "
                         "Zahlen, Texte in Anführungszeichen und Listen wie [3, 1, 4].") from None


def read_list(text: str, what: str = "die Liste") -> list:
    """»3, 2, 1« oder »[3, 2, 1]« oder »a b c« (Wörter) → Python-Liste."""
    s = _clip((text or "").strip())
    if not s:
        raise InputError(f"Bitte {what} eingeben, zum Beispiel 3, 1, 4, 1, 5.")
    if s[0] in "[(":
        value = _literal(s, what)
    else:
        value = [_literal(x, what) if re.fullmatch(r"[-+]?\d+(\.\d+)?|['\"].*['\"]", x)
                 else x for x in split_top(s.replace(";", ","))]
    if not isinstance(value, (list, tuple)):
        raise InputError(f"»{s[:40]}« ist keine Liste.")
    return list(value)


def read_kwargs(text: str) -> dict:
    """»x=25, Liste=[3, 1, 2]« → {'x': 25, 'Liste': [3, 1, 2]}."""
    out: dict = {}
    for part in split_top(_clip(text or "")):
        name, eq, value = part.partition("=")
        name = name.strip()
        if not eq or not re.fullmatch(r"[A-Za-z_]\w*", name):
            raise InputError(f"Eingaben bitte als Name=Wert schreiben (etwa x=25 oder "
                             f"Liste=[3, 1, 2], Element=2), nicht »{part[:30]}«.")
        out[name] = _literal(value, f"Wert von {name}")
    return out


_BOOLS = {"1": True, "0": False, "true": True, "false": False, "wahr": True, "falsch": False,
          "w": True, "f": False, "t": True}


def read_assign(text: str) -> dict:
    """»A=1, B=0« → {'A': True, 'B': False} (auch wahr/falsch, True/False)."""
    out = {}
    for part in split_top(_clip(text or "").replace(";", ",")):
        name, eq, value = part.partition("=")
        name, value = name.strip(), value.strip().lower()
        if not eq or not re.fullmatch(r"[A-Za-z_]\w*", name) or value not in _BOOLS:
            raise InputError(f"Belegungen bitte als A=1, B=0 schreiben (oder wahr/falsch), nicht »{part[:30]}«.")
        out[name] = _BOOLS[value]
    return out


def read_universe(text: str, what: str = "das Universum"):
    """
    Universum aus Text: range(1, 10), 1..9, {1, 2, 3}, [a, b], N, Z, R, Q.
    Gibt etwas zurück, das der Kern als Universum annimmt (range, Liste, Universum).
    """
    s = _clip((text or "").strip())
    if not s:
        raise InputError(f"Bitte {what} angeben, zum Beispiel range(1, 10) oder {{1, 2, 3}}.")
    if s.replace("ℕ", "N").replace("ℤ", "Z").replace("ℝ", "R").replace("ℚ", "Q") in (
            "N", "Z", "R", "Q", "N*"):
        return dk.named_universe(s.replace("ℕ", "N").replace("ℤ", "Z").replace("ℝ", "R")
                                 .replace("ℚ", "Q"))
    m = re.fullmatch(r"range\(\s*(-?\d+)\s*(?:,\s*(-?\d+)\s*)?(?:,\s*(-?\d+)\s*)?\)", s)
    if m:
        nums = [int(g) for g in m.groups() if g is not None]
        try:
            return range(*nums)
        except ValueError:
            raise InputError("Bei range(a, b, Schritt) darf der Schritt nicht 0 sein.") from None
    m = re.fullmatch(r"(-?\d+)\s*\.\.\.?\s*(-?\d+)", s)
    if m:
        return range(int(m.group(1)), int(m.group(2)) + 1)
    if s[0] in "{[(" and s[-1] in "}])":
        s = s[1:-1]
    items = []
    for x in split_top(s):
        if re.fullmatch(r"[-+]?\d+", x):
            items.append(int(x))
        elif re.fullmatch(r"[-+]?\d*\.\d+", x):
            items.append(float(x))
        else:
            items.append(x.strip("'\""))
    if not items:
        raise InputError(f"{what[0].upper() + what[1:]} ist leer. Schreibe zum Beispiel {{1, 2, 3}}.")
    return items


def read_universes(text: str, spec: str) -> dict:
    """
    »x: range(1, 4); y: {1, 2}« → {'x': range(1, 4), 'y': [1, 2]}. Ohne »name:«
    gilt das Universum für alle Variablen der Quantorenfolge.
    """
    try:
        prefix = dk.praedikate._parse_prefix(spec, {}, need_universe=False)  # ponytail: privat, aber die einzige Stelle, die Variablen zuverlässig liest
    except ValueError as exc:
        raise InputError(str(exc)) from None
    names = [v for _, v, _ in prefix]
    if not names:
        raise InputError("Die Quantorenfolge ist leer. Schreibe etwa ∀x, ∃y oder ∀x ∃y.")
    explicit = {n: u for _, n, u in prefix if u is not None}
    out: dict = {}
    pieces = split_top(_clip(text or ""), ";") if re.search(r"(^|;)\s*[A-Za-z_]\w*\s*:", text or "") else []
    if pieces:
        for piece in pieces:
            name, _, rest = piece.partition(":")
            out[name.strip()] = read_universe(rest, f"das Universum von {name.strip()}")
    elif (text or "").strip():
        uni = read_universe(text)
        out = {n: uni for n in names}
    for n in names:
        if n in explicit:
            out.setdefault(n, explicit[n])
        if n not in out:
            raise InputError(f"Für die Variable {n} fehlt das Universum. Schreibe zum Beispiel "
                             f"»{n}: range(1, 10)« oder ein gemeinsames Universum für alle.")
    return out


def read_funcs(text: str, what: str = "die Funktionen") -> dict:
    """Zeilen »A: n*log(n,2)« oder nur »n**2« → {'A': 'n*log(n,2)', …}."""
    out: dict = {}
    for k, line in enumerate(l.strip() for l in _clip(text or "").splitlines()):
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^\s*([A-Za-zÄÖÜäöü]\w{0,11}|[A-Za-z][²³]?)\s*[:=]\s*(.+)$", line)
        if m and not re.match(r"^\s*(log|ln|sqrt|factorial|exp|floor|ceiling)\s*\(", line):
            name, expr = m.group(1), m.group(2).strip()
        else:
            name, expr = chr(ord("A") + len(out)), line
        if name in out:
            raise InputError(f"Der Name {name} kommt zweimal vor.")
        out[name] = expr
    if not out:
        raise InputError(f"Bitte {what} eingeben, eine pro Zeile, zum Beispiel »A: n*log(n,2)«.")
    if len(out) > 8:
        raise InputError("Es sind höchstens 8 Funktionen möglich.")
    return out


def read_formulas(text: str, what: str = "die Wissensbasis") -> list[str]:
    """Eine Formel pro Zeile; Leerzeilen und Zeilen mit # werden übersprungen."""
    lines = [l.strip() for l in _clip(text or "").replace(";", "\n").splitlines()]
    out = [l for l in lines if l and not l.startswith("#")]
    if not out:
        raise InputError(f"Bitte {what} eingeben, eine Formel pro Zeile.")
    return out


def friendly_error(exc: BaseException) -> str:
    """Macht aus einer Ausnahme einen Satz, den man lesen will."""
    if isinstance(exc, InputError):
        return str(exc)
    if isinstance(exc, ZeroDivisionError):
        return "Hier wird durch 0 geteilt. Die Rechnung ist so nicht definiert — andere Werte wählen."
    if isinstance(exc, RecursionError):
        return "Der Ausdruck ist zu verschachtelt: die Rechnung wurde abgebrochen."
    if isinstance(exc, MemoryError):
        return "Die Rechnung braucht zu viel Speicher. Bitte kleinere Werte wählen."
    if isinstance(exc, SyntaxError):
        return f"Das lässt sich nicht lesen (Syntaxfehler). {FORMULA_HELP}"
    if isinstance(exc, NotImplementedError):
        return "Das kann dmatkit für diese Eingabe nicht rechnen" + (f": {exc}" if str(exc) else ".")
    if isinstance(exc, (ValueError, KeyError)) and str(exc):
        return str(exc).strip("'\"")
    return (f"Das hat nicht geklappt ({type(exc).__name__}: {exc}). Bitte die Eingabe prüfen — "
            "ein einfacheres Beispiel hilft herauszufinden, was stört.")


# ==========================================================================
# Die neun Seiten als Daten: Felder, Rechnungen, Beispiele
# ==========================================================================
#
# Jede Seite hat eine Liste von Rechnungen (»Actions«). Jede Rechnung nennt
# ihre Eingabefelder; die Seite baut das Formular daraus selbst. Alle Eingaben
# sind Text in einem Wörterbuch `p`, so lassen sie sich merken und im Test
# direkt verwenden.

@dataclass
class Field:
    key: str
    caption: str
    kind: str = "line"          # line | lines | code | choice | preset
    default: str = ""
    ph: str = ""                # Platzhalter
    w: int = 0                  # > 0: kurzes Feld, steht mit Nachbarn in einer Zeile
    options: tuple = ()         # choice: ((Wert, Beschriftung), …); preset: ((Name, {Feld: Wert}), …)
    rows: int = 3
    pv: str = ""                # »formula«: Live-Vorschau der gelesenen Formel
    note: str = ""


@dataclass
class Action:
    key: str
    label: str
    desc: str
    fields: list
    decimal: bool = False       # nur dann zeigt die Seite den Schalter Exakt/Dezimal


def F(*a, **k) -> Field:
    return Field(*a, **k)


SET_OPS = (("∩", "∩"), ("∪", "∪"), ("\\", "∖"), ("komplement", "Aᶜ"))

DATENTYPEN = [
    Action("bool", "Boolescher Ausdruck", "Wahrheitswert Schritt für Schritt: not vor and vor or, Klammern zuerst",
           [F("expr", "Ausdruck", default="False or True and False and True or False",
              ph="False or True and False and True or False"),
            F("env", "Belegung der Variablen (optional)", ph="A=1, B=0", w=0),
            F("short", "Schreibweise", "choice", "short", options=(("short", "T / F"), ("long", "True / False")))]),
    Action("intop", "Ganzzahl-Operation", "a + b, a − b, a · b, a // b, a % b mit Probe a = q·b + r",
           [F("ia", "a", default="10", w=130), F("ib", "b", default="3", w=130),
            F("iop", "Operation", "choice", "//", options=(("+", "+"), ("-", "−"), ("*", "·"),
                                                        ("//", "//"), ("%", "%"), ("divmod", "beides")))]),
    Action("base", "Zahl → Zahlsystem", "Dezimalzahl in Binär, Hex oder jede Basis 2 bis 36: Division mit Rest, Stellenwerttabelle",
           [F("bn", "Dezimalzahl", default="25", w=170), F("bb", "Basis", default="2", w=80),
            F("bw", "Stellen (optional)", default="", w=130),
            F("bm", "Verfahren", "choice", "both", options=(("both", "beide"), ("division", "Division"),
                                                           ("table", "Tabelle")))]),
    Action("frombase", "Zahlsystem → Zahl", "Ziffernfolge zur Basis b in eine Dezimalzahl: Stellenwerte und Horner-Schema",
           [F("ft", "Ziffern", default="11001", w=220), F("fb", "Basis", default="2", w=80)]),
    Action("repeat", "Periodische Zahl → Bruch", "Kommazahl mit Periode in Klammern: zwei Zehnerpotenzen, subtrahieren",
           [F("rt", "Zahl mit Periode", default="2.10(365)", ph="2.10(365)", w=220),
            F("rb", "Basis", default="10", w=80)], decimal=True),
    Action("fracbin", "Bruch → Binär", "Nachkommaanteil fortlaufend mal 2 nehmen; die Periode wird erkannt",
           [F("xt", "Zahl oder Bruch", default="0.3", ph="0.3, 1/6 oder 35.2")]),
    Action("ieee", "IEEE 754", "Zahl als float (32 Bit) oder double (64 Bit): Vorzeichen, Exponent, Mantisse",
           [F("ix", "Zahl", default="35.2", ph="35.2 oder 0.00(10) (binär)"),
            F("ibits", "Genauigkeit", "choice", "32", options=(("32", "32 Bit"), ("64", "64 Bit"))),
            F("ibase", "Eingabe ist", "choice", "10", options=(("10", "Dezimal"), ("2", "Binär")))],
           decimal=True),
    Action("twos", "Zweierkomplement", "Ganze Zahl als Bitmuster fester Länge, auch rückwärts",
           [F("tn", "Zahl oder Muster", default="-10", w=200), F("tbits", "Bit", default="8", w=80),
            F("tdir", "Richtung", "choice", "fwd", options=(("fwd", "Zahl → Muster"), ("back", "Muster → Zahl")))]),
    Action("setop", "Mengenoperation", "Durchschnitt, Vereinigung, Differenz, Komplement mit Tabelle »∈ A?, ∈ B?«",
           [F("sa", "Menge A", default="{a, b, c}"), F("sop", "Operation", "choice", "∩", options=SET_OPS),
            F("sb", "Menge B", default="{b, c, d}"),
            F("su", "Grundmenge (nur für Aᶜ)", default="", ph="{a, b, c, d, e}")]),
]

LOGIK = [
    Action("tt", "Wahrheitstabelle", "Spalte je Teilformel von innen nach aussen, Einstufung und Modelle",
           [F("f", "Formel", default="(Q -> P) and not P", ph="(A or B) and not C", pv="formula"),
            F("order", "Zeilenreihenfolge", "choice", "0", options=(("0", "0 zuerst"), ("1", "1 zuerst")))]),
    Action("equiv", "Äquivalenz prüfen", "f ≡ g mit Wahrheitstabelle; sonst ein Gegenbeispiel",
           [F("f", "Formel f", default="P -> (Q | R)", pv="formula"),
            F("g", "Formel g", default="Q | (~P | R)", pv="formula")]),
    Action("impl", "Implikation prüfen", "Gilt f ⇒ g in jeder Zeile? Mit Umkehrung und Kontraposition",
           [F("f", "Formel f", default="P -> (Q | R)", pv="formula"),
            F("g", "Formel g", default="Q | (~P | R)", pv="formula")]),
    Action("simplify", "Vereinfachen", "Mit den Rechengesetzen, jeder Schritt mit Namen des Gesetzes",
           [F("f", "Formel", default="(~(~P | ~Q) & (P -> Q)) -> P", pv="formula")]),
    Action("nf", "Normalformen", "Kanonische DNF (Minterme) oder KNF (Maxterme) aus der Wahrheitstabelle",
           [F("f", "Formel", default="A xor B", pv="formula"),
            F("nfkind", "Normalform", "choice", "dnf", options=(("dnf", "DNF"), ("knf", "KNF")))]),
    Action("tree", "Syntaxbaum", "Aufbau einer Formel oder eines Terms wie 2*x+y als Baum",
           [F("expr", "Formel oder Term", default="((A -> B) & ~B) <-> ~A", ph="2*x + y"),
            F("tkind", "Art", "choice", "auto", options=(("auto", "automatisch"), ("formula", "Formel"),
                                                         ("term", "Term")))]),
]

QUANT_NOTE = ("Universum: range(1, 10), 1..9, {1, 2, 3}, N, Z. Bei mehreren Variablen "
              "»x: range(1, 4); y: {1, 2}«.")

PRAEDIKATE = [
    Action("quant", "Quantor auswerten", "∀ und ∃ (auch Folgen wie ∀x ∃y) über einem endlichen Universum",
           [F("qs", "Quantoren", default="∀x", ph="∀x   oder   ∃x   oder   ∀x ∃y", w=0),
            F("qp", "Prädikat P", default="x % 2 == 0", ph="x % 2 == 0"),
            F("qu", "Universum", default="range(1, 10)", ph="range(1, 10)", note=QUANT_NOTE)]),
    Action("list", "Duplikat in Liste", "∃i ∃j: i ≠ j ∧ a[i] = a[j] — und das Gegenteil, alle verschieden",
           [F("la", "Liste a", default="3, 2, 1, 1, 4, 4, 2, 3, 1", ph="3, 2, 1, 1, 4"),
            F("lm", "Frage", "choice", "dup", options=(("dup", "Doppelt vorhanden?"), ("distinct", "Alle verschieden?"))),
            F("lo", "Positionen", "choice", "1", options=(("1", "ab 1"), ("0", "ab 0")))]),
    Action("negq", "Quantor negieren", "¬∀ ≡ ∃¬ und ¬∃ ≡ ∀¬ an einem Prädikat, mit Gegenprobe",
           [F("qs", "Quantoren", default="∀x", ph="∀x   oder   ∃x ∀y"),
            F("qp", "Prädikat P", default="x % 2 == 0", ph="x % 2 == 0"),
            F("qu", "Universum", default="range(1, 10)", note=QUANT_NOTE)]),
    Action("negf", "Formel negieren", "Gegenteil einer Formel bilden, Negation hinter alle Quantoren schieben",
           [F("nfo", "Formel", default="∀x ∈ N: ∃y ∈ N: x > y",
              ph="∀x ∈ N: ∃y ∈ N: x > y", note="Quantoren ∀ ∃ mit »∈ Menge«, dazu ∧ ∨ ¬ → und Vergleiche."),
            F("nsimp", "Vergleiche", "choice", "1", options=(("1", "x ≥ y schreiben"), ("0", "¬(x < y) lassen")))]),
]

KALKUEL = [
    Action("entails", "Folgerung WB ⊨ Q", "Mit Wahrheitstabelle, Deduktionstheorem und Widerspruchsbeweis",
           [F("wb", "Wissensbasis (eine Formel pro Zeile)", "lines", "A -> B\nA", rows=4),
            F("q", "Anfrage Q", default="B", pv="formula"),
            F("em", "Methode", "choice", "all", options=(("all", "alle drei"), ("table", "Tabelle"),
                                                       ("deduction", "Deduktion"), ("contradiction", "Widerspruch")))]),
    Action("res", "Resolution", "KNF, negierte Anfrage, Resolventen bis zur leeren Klausel □",
           [F("wb", "Wissensbasis (eine Formel pro Zeile)", "lines", "A -> B\nA", rows=4),
            F("q", "Anfrage Q", default="B", pv="formula")]),
    Action("cnf", "KNF-Umformung", "Äquivalenz und Implikation auflösen, De Morgan, Distributivgesetz",
           [F("cf", "Formel", default="(A or B) -> (C and D)", pv="formula")]),
    Action("derive", "Ableitung WB ⊢ Q", "Schlussregeln: Modus ponens, tollens, Syllogismen, Resolution",
           [F("wb", "Wissensbasis (eine Formel pro Zeile)", "lines", "A -> B\nA", rows=4),
            F("q", "Anfrage Q", default="B", pv="formula")]),
]

#: Vorbefüllung des Code-Feldes: (Name, {Feld: Wert}); die Referenzalgorithmen kommen aus dem Kern.
REF_INPUTS = {
    "decToBin": "x=25", "linearSearch": "Liste=[3, 1, 4, 1, 5], Element=9",
    "selectionSort": "Liste=[5, 2, 4, 1, 3]", "insertionSort": "Liste=[5, 2, 4, 1, 3]",
    "bubbleSort": "Liste=[5, 2, 4, 1, 3]", "binarySearch": "Liste=[1, 3, 5, 7, 9, 11, 13], Element=7",
    "nestedLoops": "n=5"}
OWN_CODE = ("def summe(n):\n    s = 0\n    for i in range(1, n + 1):\n        s = s + i\n    return s")


def _presets() -> tuple:
    out = []
    for name in dk.reference_algorithms():
        out.append((name, {"code": dk.reference_code(name), "cin": REF_INPUTS.get(name, ""), "cfn": ""}))
    out.append(("Eigenes Beispiel: Summe 1 … n", {"code": OWN_CODE, "cin": "n=10", "cfn": ""}))
    return tuple(out)


FUNCS_SERIE5 = "A: n*log(n,2)\nB: n**2\nC: factorial(n)"
CODE_FIELD = F("code", "Code (Python-Teilmenge)", "code", dk.reference_code("decToBin"), rows=9,
               note="Zählregeln der Vorlesung; erlaubt sind def, for, while, if, Zuweisungen, Rechnen, Listen.")

ALGORITHMEN = [
    Action("count", "Schritte zählen", "Rechenschritte eines Programms nach den Zählregeln, Zeile für Zeile",
           [F("_ref", "Referenzalgorithmus laden", "preset", options=_presets()), CODE_FIELD,
            F("cin", "Eingaben", default="x=25", ph="x=25   oder   Liste=[3, 1, 2], Element=2"),
            F("cfn", "Funktion (optional)", default="", ph="Name der aufgerufenen Funktion", w=0),
            F("cbr", "if-Zählung", "choice", "actual", options=(("actual", "tatsächlich"), ("max", "teurer Zweig")))]),
    Action("case", "Worst / Best Case", "Grösste oder kleinste Schrittzahl über alle Eingaben der Grösse n, als Formel",
           [F("_ref", "Referenzalgorithmus laden", "preset", options=_presets()), CODE_FIELD,
            F("cn", "n-Werte (optional)", default="", ph="z. B. 1, 2, 3, 4, 5, 6, 7, 8"),
            F("ckind", "Fall", "choice", "worst", options=(("worst", "Worst Case"), ("best", "Best Case")))]),
    Action("growth", "Wachstum vergleichen", "Tabelle der Schrittzahlen mehrerer Funktionen und ihre Rangfolge",
           [F("gf", "Funktionen (eine pro Zeile)", "lines", FUNCS_SERIE5, rows=4,
              note="Namen n, log(n,2), ln, sqrt, factorial, exp, floor, ceiling; Potenz mit ** oder ^."),
            F("gn", "n-Werte", default="5, 10, 20, 50, 100", ph="5, 10, 20, 50"),
            F("gr", "Logarithmen", "choice", "none", options=(("none", "exakt"), ("ceil", "aufrunden"))),
            F("gt", "Zeit pro Schritt in s (optional)", default="", ph="1e-9", w=170)], decimal=True),
    Action("maxn", "Grösstes n", "Grösste Eingabe, die in einer Frist noch berechnet wird (z. B. 1 Minute)",
           [F("mf", "Funktionen (eine pro Zeile)", "lines", FUNCS_SERIE5, rows=4),
            F("mt", "Zeitlimit in Sekunden", default="60", w=170),
            F("ms", "Schritte pro Sekunde", default="1e9", w=170)], decimal=True),
    Action("landau", "Landau-Symbole", "f ∈ O(g), Ω(g) oder Θ(g) mit Zeugen C, c und x₀",
           [F("lf", "f(x)", default="4*x**5 + 15*x**3 - 10*x**2 - 8"),
            F("lg", "g(x)", default="x**6"),
            F("lr", "Symbol", "choice", "O", options=(("O", "O"), ("Omega", "Ω"), ("Theta", "Θ")))]),
]


REKURSION = [
    Action("tree", "Rekursionsbaum", "Aufrufe von summe, Fakultät, mergeSort oder Türme von Hanoi als Baum, mit Rückgabewerten",
           [F("ralg", "Algorithmus", "choice", "mergeSort", options=(("summe", "summe(n)"), ("fakultaet", "Fakultät n!"),
                                                                   ("mergeSort", "mergeSort(Liste)"), ("hanoi", "Türme von Hanoi"))),
            F("rarg", "Eingabe", default="4, 6, 5, 1, 7, 4, 3, 1", ph="n  oder  Liste: 4, 6, 5, 1",
              note="summe, Fakultät: n bis 12. Hanoi: n bis 7. mergeSort: Liste mit höchstens 32 ganzen Zahlen.")]),
    Action("master", "Master-Satz", "T(n) = a·T(n/b) + c·nᵏ: Rekursionsbaum je Ebene, dann Θ(n^log_b a), Θ(nᵏ log n) oder Θ(nᵏ)",
           [F("ma", "a (Teilprobleme)", default="2", w=130), F("mb", "b (Teilung n/b)", default="2", w=130),
            F("mk", "k (Zerlegen: nᵏ)", default="1", w=130), F("mc", "c", default="1", w=100)]),
    Action("linrec", "Lineare Rekursion", "T(n) = c₁·T(n−1) + c₂·T(n−2) + F(n): charakteristische Gleichung, Ansatz, Konstanten",
           [F("lc", "Koeffizienten c₁, c₂", default="6, -9", ph="5   oder   6, -9", w=0),
            F("lF", "F(n) (0 = homogen)", default="0", ph="0   oder   2**n   oder   7*n"),
            F("li", "Anfangswerte", default="T(0)=1, T(1)=6", ph="T(0)=1, T(1)=6")]),
]


INDUKTION = [
    Action("sum", "Summenformel", "Σ term(i) = Formel(n) mit schwacher Induktion beweisen: Verankerung, Schritt, Probe",
           [F("ut", "Summand in i", default="2*i - 1", ph="s + i*d   oder   i**2"),
            F("uc", "Formel des Algorithmus in n", default="n**2", ph="n*(n+1)/2"),
            F("uf", "i von", default="1", w=110), F("ul", "i bis", default="n", w=110, ph="n   oder   n-1"),
            F("u0", "Start n₀", default="1", w=110)]),
    Action("loop", "while-Schleife terminiert nie", "aⁿ mod m liegt immer in einer Menge, oder m teilt aⁿ − bⁿ (Serie 7, Aufgaben 5 bis 7)",
           [F("lk", "Art", "choice", "residue", options=(("residue", "aⁿ mod m ∈ Menge"), ("divisible", "m teilt aⁿ − bⁿ"))),
            F("la", "a", default="9", w=100), F("lb", "b (nur Teilbarkeit)", default="3", w=140), F("lm", "m", default="10", w=100),
            F("lr", "Erlaubte Reste", default="1, 9", ph="1, 9")]),
    Action("tile", "Parkettierung", "2ⁿ × 2ⁿ-Brett mit Winkel-Fliesen, ein Feld bleibt frei (Aufgabe 8)",
           [F("tn", "n (Brett 2ⁿ × 2ⁿ)", default="3", w=140), F("tr", "Loch: Zeile", default="5", w=110), F("tc", "Loch: Spalte", default="2", w=110)]),
    Action("coins", "Münzen", "n Franken als 2a + 5b, starke Induktion (Aufgabe 10)", [F("cn", "n (ab 4)", default="11")]),
    Action("quick", "quickSort", "Aufrufe mit Pivot, L und R; Korrektheit mit starker Induktion (Aufgabe 11)",
           [F("qa", "Liste", default="4, 6, 5, 1, 7, 4, 3, 1", ph="4, 6, 5, 1"),
            F("qp", "Pivot", "choice", "first", options=(("first", "erstes"), ("middle", "mittleres"), ("last", "letztes"), ("random", "zufällig")))]),
]

ZAEHLEN = [
    Action("rule", "Zählregel", "Summen-, Produkt-, Zuordnungs- oder Gegenteilregel",
           [F("zr", "Regel", "choice", "product", options=(("sum", "Summenregel"), ("product", "Produktregel"), ("assign", "Zuordnungsregel"), ("compl", "Gegenteil zählen"))),
            F("zs", "Grössen", default="62, 62, 62", ph="Summe/Produkt: 3, 2   Zuordnung: |A|, k   Gegenteil: alle, unerwünscht")]),
    Action("fund", "Sechs Zählprobleme", "Permutation, Variation, Kombination, mit und ohne Wiederholungen",
           [F("fk", "Problem", "choice", "comb", options=(("perm", "Permutation (n!)"), ("permrep", "Permutation mit Wiederholungen"), ("var", "Variation"), ("comb", "Kombination"))),
            F("fn", "n", default="5", w=100), F("fk2", "k", default="3", w=100),
            F("fr", "mit Wiederholungen?", "choice", "nein", options=(("nein", "ohne"), ("ja", "mit")), w=170),
            F("fs", "Wiederholungen s₁, s₂, …", default="3, 1, 1", ph="nur Permutation mit Wiederholungen")]),
    Action("bits", "Bitwörter", "Länge n mit genau oder höchstens k Einsen (Aufgaben 1 bis 3, 13)",
           [F("bn", "n", default="8", w=100), F("bk", "k (leer = alle)", default="2", w=140),
            F("bm", "Einsen", "choice", "genau", options=(("genau", "genau k"), ("hoechstens", "höchstens k")), w=170)]),
    Action("surj", "Verteilung ohne leeres Fach", "n verschiedene Objekte auf m Fächer, jedes belegt (Aufgabe 19 c)",
           [F("sn", "n Objekte", default="9", w=120), F("sm", "m Fächer", default="3", w=120)]),
    Action("grid", "Gitterwege", "Kürzeste Wege im Gitter, optional über einen Punkt (Aufgabe 20)",
           [F("gr", "nach rechts", default="6", w=110), F("gu", "nach oben", default="4", w=110),
            F("gv", "über Punkt (r, u)", default="2, 2", ph="leer = ohne", w=150)]),
    Action("ip", "IPv4-Teilnetz", "Netzname, Broadcast und Hosts (Aufgabe 22)", [F("ipc", "Adresse/Präfix", default="191.0.13.143/26")]),
]

ZAEHLKOMPLEX = [
    Action("ie", "Inklusion/Exklusion", "Vereinigung mehrerer Mengen: Summe + Inklusion − Exklusion (Aufgabe 1)",
           [F("im", "Mengen, mit ; getrennt", default="1, 4, 5, 7; 2, 4, 6, 7; 3, 5, 6, 7", ph="Elemente mit Komma, Mengen mit Strichpunkt")]),
    Action("div", "Teilbare Zahlen", "Zahlen von 1 bis n, teilbar durch einen der Teiler (Aufgaben 2 bis 4)",
           [F("dl", "bis n", default="100000", w=140), F("dd", "Teiler", default="2, 3, 5, 7", ph="2, 3, 5, 7")]),
    Action("sieve", "Siebformel", "Vertauschungen mit festem Platz (Aufgabe 5) oder Aufträge mit freiem Drucker (Aufgabe 6)",
           [F("sk", "Problem", "choice", "fixed", options=(("fixed", "Vertauschung mit festem Platz"), ("unused", "Verteilung mit freiem Fach")), w=250),
            F("sn", "n (Buchstaben/Aufträge)", default="8", w=170), F("sm", "m (Fächer, nur Verteilung)", default="5", w=190)]),
    Action("rec", "Zählen mit Rekursion", "s(n) über eine Rekursionsbeziehung (Aufgaben 7 bis 11)",
           [F("rp", "Problem", "choice", "no00", options=(("no00", "keine zwei Nullen nebeneinander"), ("even_zeros", "Ziffern, gerade Anzahl Nullen"),
                                                          ("no000", "keine drei Nullen nebeneinander"), ("contains01", "enthält das Muster 01"),
                                                          ("stairs", "Treppe, 1 oder 2 Stufen"))),
            F("rn", "n", default="8", w=100)]),
    Action("gf", "Erzeugende Funktion", "Anzahl Lösungen von x₁ + … + xₙ = Summe mit Einschränkungen (Aufgaben 12, 13)",
           [F("gm", "Erlaubte Werte je Variable", default="2, 3, 4; 3, 4; 4, 5", ph="Strichpunkt trennt Variablen, 1..6 steht für 1 bis 6"),
            F("gt", "Summe", default="11", w=100)]),
    Action("coins", "Münzen", "Betrag mit Münzen bezahlen oder einwerfen, mit erzeugender Funktion (Aufgabe 14)",
           [F("cm", "Münzen", default="1, 2, 5", w=160), F("ct", "Betrag", default="15", w=100),
            F("co", "Zählweise", "choice", "nein", options=(("nein", "bezahlen (ohne Reihenfolge)"), ("ja", "der Reihe nach einwerfen")), w=240)]),
]


REL_A = F("ra", "Menge A", default="1, 2, 3, 4", ph="1, 2, 3   oder   1..6   oder   a, b, c", w=260)
REL_R = F("rs", "Relation R", default="istTeilerVon", ph="Name (kleiner, istTeilerVon, Teilmenge …), Regel »x + y == 5« oder Paare [1, 2], [2, 3]")
GRAPH_T = F("gt", "Graph", default="A-B, B-C, C-D, D-A, A-C", ph="ungerichtet A-B, B-C   gerichtet A>B, B>C   Einzelknoten: D")

RELATIONEN = [
    Action("make", "Relation aufstellen", "R ⊂ A × B aus Name, Regel oder Paaren, mit Matrix und Pfeilen (Definition 1)", [REL_A, REL_R]),
    Action("props", "Eigenschaften", "reflexiv, symmetrisch, antisymmetrisch, transitiv … je mit Gegenbeispiel (Aufgaben 5, 7)", [REL_A, REL_R]),
    Action("closure", "Hüllen", "reflexive, symmetrische und transitive Hülle (Aufgaben 12, B1)",
           [REL_A, REL_R, F("rk", "Hülle", "choice", "alle", options=(("alle", "alle drei"), ("reflexiv", "reflexiv"), ("symmetrisch", "symmetrisch"), ("transitiv", "transitiv")), w=240)]),
    Action("ops", "Komplement, Umkehr, Verkettung", "R̄, R⁻¹ und R ∘ S (erst R, dann S; Aufgaben 1 bis 4)",
           [REL_A, REL_R, F("ro", "Operation", "choice", "inverse", options=(("compl", "Komplement R̄"), ("inverse", "Umkehrrelation R⁻¹"), ("compose", "Verkettung R ∘ S")), w=260),
            F("rs2", "Relation S (für R ∘ S)", default="kleiner", ph="wie R")]),
    Action("classes", "Äquivalenzklassen", "Zerlegung von A durch eine Äquivalenzrelation (Aufgaben 13, 14)", [REL_A, REL_R]),
    Action("residue", "Restklassen mod m", "x ≡ y genau dann, wenn m teilt x − y (Aufgabe 13)", [F("rm", "m", default="12", w=100)]),
    Action("hasse", "Hasse-Diagramm", "Minimale Elemente, direkte Nachfolger, Höhen (Aufgabe 15)", [REL_A, REL_R]),
    Action("find", "Beispiel finden", "kleinste Relation auf A mit vorgegebenen Eigenschaften (Aufgabe 8 a bis g)",
           [F("rfa", "Menge A", default="1, 2, 3", w=260),
            F("rmust", "muss gelten", default="reflexiv, transitiv", ph="reflexiv, symmetrisch, antisymmetrisch, asymmetrisch, transitiv"),
            F("rnot", "darf nicht gelten", default="symmetrisch")]),
]

GRAPHEN = [
    Action("info", "Graph und Grade", "V, E, Schleifen, parallele Kanten; Nachbarschaft N(X) und Grad g(X) (Aufgaben 1 bis 5)",
           [GRAPH_T, F("gx", "Knoten X (leer = alle)", default="", w=200)]),
    Action("hand", "Handshaking Lemma", "Σ g(X) = 2·|E| und die gerade Zahl ungerader Knoten (Aufgaben 6, 7)", [GRAPH_T]),
    Action("avg", "Durchschnittlicher Grad", "2·|E| / |V| für n Knoten und m Kanten (Aufgabe 8)",
           [F("gn", "Knoten n", default="25", w=120), F("gm", "Kanten m", default="1000", w=120)]),
    Action("store", "Speichern", "Adjazenzliste, Adjazenzmatrix und Inzidenzmatrix (Aufgabe 9)", [GRAPH_T]),
    Action("deg", "Grade aus Matrizen", "Zeilensummen der Matrizen lesen (Aufgabe 10)", [GRAPH_T]),
    Action("lookup", "Suchkosten", "Worst Case für »ist X Nachbar von Y?« je Speichervariante (Aufgabe 11)",
           [GRAPH_T, F("lx", "Knoten X", default="A", w=120), F("ly", "Knoten Y", default="C", w=120)]),
    Action("iso", "Isomorphie", "Bijektion f suchen und mit Adjazenzmatrizen belegen (Aufgaben 13, 14)",
           [F("ig1", "Graph 1", default="A-B, B-C, C-D, D-A", ph="A-B, B-C"), F("ig2", "Graph 2", default="1-2, 2-3, 3-4, 4-1", ph="1-2, 2-3")]),
    Action("isotime", "Isomorphie-Test: Laufzeit", "n! Abbildungen, je Abbildung eine Prüfzeit (Aufgabe 12)",
           [F("zn", "Knoten n", default="200", w=120), F("zs", "Sekunden je Prüfung", default="0.001", w=170)]),
]

SPEZIALGRAPHEN = [
    Action("family", "Vollständig, regulär, bipartit", "Kantenzahl und Zeichnung (Aufgabe 1, Lerngerüst a, b)",
           [F("sf", "Graph", "choice", "complete", options=(("complete", "vollständig K(n)"), ("regular", "k-regulär"), ("kbip", "vollständig bipartit K(n, m)"))),
            F("sn", "n", default="7", w=100), F("sk", "k bzw. m", default="3", w=100)]),
    Action("clique", "Cliquenzahl", "grösste Menge paarweise benachbarter Knoten (Lerngerüst c)", [GRAPH_T]),
    Action("match", "Perfektes Matching", "Paarung aller Knoten; sonst der Grund (Aufgaben 3, 4)", [GRAPH_T]),
    Action("assign", "Aufgaben verteilen", "jede Person eine Aufgabe, jede Aufgabe eine Person (Aufgabe 4, Lerngerüst d)",
           [F("so", "Person: mögliche Aufgaben", default="A: 1, 2; B: 1; C: 2, 3", ph="Person: Aufgaben, mit Strichpunkt getrennt")]),
    Action("countm", "Matchings zählen", "Matchings mit k Kanten im Kₙ (Aufgabe 5)", [F("cn", "n", default="6", w=100), F("ck", "k", default="2", w=100)]),
    Action("bip", "Bipartit?", "Zweiteilung L/R oder ein Kreis ungerader Länge (Aufgaben 6 bis 8)", [GRAPH_T]),
    Action("maxbip", "Grösster bipartiter Graph", "grösste Kantenzahl bei n Knoten insgesamt (Aufgabe 8)", [F("mn", "n", default="10", w=100)]),
    Action("euler", "Euler-Formel", "|V| − |E| + |F| = 2; genau eine Grösse darf fehlen (Aufgabe 9, Lerngerüst e)",
           [F("ev", "|V|", default="8", w=100), F("ee", "|E|", default="11", w=100), F("ef", "|F|", default="", w=100)]),
    Action("pbound", "Schranken planar", "|E| ≤ 3·|V| − 6 bzw. 2·|V| − 4 ohne Dreiecke (Aufgaben 10, 11)",
           [F("pv", "|V|", default="6", w=100), F("pe", "|E|", default="9", w=100),
            F("et", "ohne Dreiecke?", "choice", "ja", options=(("nein", "nein"), ("ja", "ja (bipartit)")), w=170)]),
    Action("planar", "Planar?", "Zeichnung ohne Kreuzung oder Unterteilung von K₅/K₃,₃ (Aufgabe 11)",
           [F("pg", "Graph", default="A-B, A-C, A-D, B-C, B-D, C-D", ph="A-B, B-C")]),
    Action("tree", "Baum", "Baum prüfen, mit Wurzel Eltern, Kinder, Blätter, Tiefe (Aufgaben 12, 16, B1)",
           [F("tg", "Graph", default="A-B, A-C, C-D, C-E", ph="A-B, B-C"), F("gr", "Wurzel (leer = nur prüfen)", default="A", w=200)]),
    Action("treenum", "Zahlen am Baum", "Kanten eines Baums mit n Knoten; Knoten eines k-fachen Baums mit Tiefe d (Aufgaben 14, 15)",
           [F("tn", "n Knoten", default="10", w=120), F("tk", "k (Verzweigung)", default="3", w=140), F("td", "Tiefe d", default="8", w=110),
            F("tw", "Rechnung", "choice", "edges", options=(("edges", "Kanten (n − 1)"), ("nodes", "grösster k-facher Baum")))]),
]

@dataclass
class PageSpec:
    key: str
    title: str
    tab: str
    lede: str
    actions: list
    examples: list
    help: str = ""

    @property
    def week(self) -> str:
        m = re.search(r"SW(\d+)", self.tab)
        return f"SW {m.group(1)}" if m else ""


def _ex(name, action, **p):
    return (name, dict(action=action, **p))


EX_DATENTYPEN = [
    _ex("Serie 1·1a: False or True and False and True or False", "bool"),
    _ex("Serie 1·1d: not(not True or not(False and not True)) or False", "bool",
        expr="not(not True or not(False and not True)) or False"),
    _ex("Mit Variablen: A and not B, A = 1, B = 0", "bool", expr="A and not B", env="A=1, B=0"),
    _ex("10 // 3 (mit Probe)", "intop", ia="10", ib="3", iop="//"),
    _ex("−7 // 2 (Rest ist nie negativ)", "intop", ia="-7", ib="2", iop="//"),
    _ex("10 % 3", "intop", ia="10", ib="3", iop="%"),
    _ex("17 : 5 mit Quotient und Rest", "intop", ia="17", ib="5", iop="divmod"),
    _ex("409 in Binär", "base", bn="409", bb="2"),
    _ex("25 in Binär, 8 Stellen", "base", bn="25", bb="2", bw="8"),
    _ex("255 in Hex (Basis 16)", "base", bn="255", bb="16"),
    _ex("(11001)₂ → Dezimal", "frombase", ft="11001", fb="2"),
    _ex("FF (Basis 16) → Dezimal", "frombase", ft="FF", fb="16"),
    _ex("Serie 1·3: 2.10(365) → Bruch", "repeat", rt="2.10(365)"),
    _ex("14.2(51) → Bruch", "repeat", rt="14.2(51)"),
    _ex("14.05 → Bruch", "repeat", rt="14.05"),
    _ex("Lerngerüst: 0.173(15) → Bruch", "repeat", rt="0.173(15)"),
    _ex("Binär: 0.0(1001) → Bruch (Basis 2)", "repeat", rt="0.0(1001)", rb="2"),
    _ex("0.625 → Binär", "fracbin", xt="0.625"),
    _ex("0.3 → Binär (Periode)", "fracbin", xt="0.3"),
    _ex("0.1 → Binär", "fracbin", xt="0.1"),
    _ex("35.2 → Binär", "fracbin", xt="35.2"),
    _ex("Serie 1·5a: 0.00(10) binär als float", "ieee", ix="0.00(10)", ibits="32", ibase="2"),
    _ex("Serie 1·5b: 35.2 als float", "ieee", ix="35.2", ibits="32", ibase="10"),
    _ex("35.2 als double (64 Bit)", "ieee", ix="35.2", ibits="64", ibase="10"),
    _ex("Lerngerüst: 0.0(110) binär als float", "ieee", ix="0.0(110)", ibits="32", ibase="2"),
    _ex("−10 im Zweierkomplement (8 Bit)", "twos", tn="-10", tbits="8", tdir="fwd"),
    _ex("5 im Zweierkomplement (8 Bit)", "twos", tn="5", tbits="8", tdir="fwd"),
    _ex("11110110 → Zahl (8 Bit)", "twos", tn="11110110", tbits="8", tdir="back"),
    _ex("{a,b,c} ∩ {b,c,d}", "setop", sa="{a, b, c}", sop="∩", sb="{b, c, d}", su=""),
    _ex("{a,b,c} ∪ {b,c,d}", "setop", sa="{a, b, c}", sop="∪", sb="{b, c, d}", su=""),
    _ex("{a,b,c} ∖ {b,c,d}", "setop", sa="{a, b, c}", sop="\\", sb="{b, c, d}", su=""),
    _ex("Komplement von {a,b} in {a,b,c,d,e}", "setop", sa="{a, b}", sop="komplement", sb="", su="{a, b, c, d, e}"),
]

EX_LOGIK = [
    _ex("(Q → P) ∧ ¬P", "tt", f="(Q -> P) and not P"),
    _ex("(A ∨ B) ∧ ¬C", "tt", f="(A or B) and not C"),
    _ex("A xor (B or C)", "tt", f="A xor (B or C)"),
    _ex("Tautologie: A ∨ ¬A", "tt", f="A or not A"),
    _ex("Serie 2·4: P → (Q ∨ R) ≡ Q ∨ (¬P ∨ R)", "equiv", f="P -> (Q | R)", g="Q | (~P | R)"),
    _ex("Nicht äquivalent: P → (Q ∨ R) und (Q ∧ ¬R) → P", "equiv", f="P -> (Q | R)", g="(Q & ~R) -> P"),
    _ex("Kontraposition: A → B ≡ ¬B → ¬A", "equiv", f="A -> B", g="not B -> not A"),
    _ex("Implikation: A ∧ B ⇒ A", "impl", f="A and B", g="A"),
    _ex("Vorlesung: (¬(¬P ∨ ¬Q) ∧ (P → Q)) → P", "simplify", f="(~(~P | ~Q) & (P -> Q)) -> P"),
    _ex("Absorption: A ∨ (A ∧ B)", "simplify", f="A or (A and B)"),
    _ex("De Morgan: ¬(A ∧ B) ∨ A", "simplify", f="not (A and B) or A"),
    _ex("DNF von A xor B", "nf", f="A xor B", nfkind="dnf"),
    _ex("KNF von A ↔ B", "nf", f="A <-> B", nfkind="knf"),
    _ex("Syntaxbaum ((A→B) ∧ ¬B) ↔ ¬A", "tree", expr="((A -> B) & ~B) <-> ~A", tkind="auto"),
    _ex("Syntaxbaum (P ∨ Q) → R ↔ (P→R) ∧ (Q→R)", "tree", expr="(P | Q) -> R <-> (P -> R) & (Q -> R)", tkind="auto"),
    _ex("Syntaxbaum des Terms 2·x + y", "tree", expr="2*x + y", tkind="auto"),
]

EX_PRAEDIKATE = [
    _ex("∀x gerade, x ∈ 1 … 9", "quant", qs="∀x", qp="x % 2 == 0", qu="range(1, 10)"),
    _ex("∃x gerade, x ∈ 1 … 9", "quant", qs="∃x", qp="x % 2 == 0", qu="range(1, 10)"),
    _ex("∀x: x < 10, x ∈ 1 … 9", "quant", qs="∀x", qp="x < 10", qu="range(1, 10)"),
    _ex("∃x: x² = 49", "quant", qs="∃x", qp="x*x == 49", qu="range(0, 12)"),
    _ex("∀x ∃y: x < y über 1 … 3", "quant", qs="∀x ∃y", qp="x < y", qu="x: range(1, 4); y: range(1, 4)"),
    _ex("∃x ∀y: x ≤ y über 1 … 3", "quant", qs="∃x ∀y", qp="x <= y", qu="x: range(1, 4); y: range(1, 4)"),
    _ex("Liste 3 2 1 1 4 4 2 3 1: Duplikat?", "list", la="3, 2, 1, 1, 4, 4, 2, 3, 1", lm="dup"),
    _ex("Liste 3 2 1 4: alle verschieden?", "list", la="3, 2, 1, 4", lm="distinct"),
    _ex("Liste 3 2 1 3: alle verschieden?", "list", la="3, 2, 1, 3", lm="distinct"),
    _ex("¬∀x gerade ≡ ∃x ¬gerade", "negq", qs="∀x", qp="x % 2 == 0", qu="range(10)"),
    _ex("¬∃x ∀y: x ≤ y", "negq", qs="∃x ∀y", qp="x <= y", qu="x: range(1, 4); y: range(1, 4)"),
    _ex("Negation von ∀x ∈ N: ∃y ∈ N: x > y", "negf", nfo="∀x ∈ N: ∃y ∈ N: x > y"),
    _ex("Serie 3·7: ∀u ∃a ∀f: Freund(u,f) → Geladen(f,a)", "negf",
        nfo="∀u ∈ U: ∃a ∈ A: ∀f ∈ U: (Freund(u, f) → Geladen(f, a))"),
]

EX_KALKUEL = [
    _ex("A → B und A ⊨ B", "entails", wb="A -> B\nA", q="B"),
    _ex("Vorlesung: (A ∨ B) ∧ (C ∨ (¬B ∧ ¬A) ∨ B) ⊨ A ∨ B", "entails",
        wb="(A or B) and (C or (not B and not A) or B)", q="A or B"),
    _ex("A ∨ B ⊭ A (Gegenbeispiel)", "entails", wb="A or B", q="A"),
    _ex("Serie 4·5: (S ∨ N) ∧ ¬S ∧ (P ∨ N) ∧ (¬N ∨ P) ⊨ ¬S ∧ N ∧ P", "res",
        wb="(S or N) and not S and (P or N) and (not N or P)", q="not S and N and P"),
    _ex("Resolution: A → B, B → C ⊨ A → C", "res", wb="A -> B\nB -> C", q="A -> C"),
    _ex("Resolution: A ∨ B ⊭ A", "res", wb="A or B", q="A"),
    _ex("Serie 4·4: KNF von (A ∨ B) → (C ∧ D)", "cnf", cf="(A or B) -> (C and D)"),
    _ex("KNF von A ↔ B", "cnf", cf="A <-> B"),
    _ex("Ableitung: (A ∨ B) ∧ (B → C) ⊢ A ∨ C", "derive", wb="(A or B) and (B -> C)", q="A or C"),
    _ex("Modus ponens: p → q, p ⊢ q", "derive", wb="p -> q\np", q="q"),
]

EX_ALGORITHMEN = [
    _ex("decToBin(25): 3 + 7·5 + 1 Schritte", "count", code=dk.reference_code("decToBin"), cin="x=25", cfn="", cbr="actual"),
    _ex("linearSearch: Element nicht vorhanden (2n + 1)", "count", code=dk.reference_code("linearSearch"),
        cin=REF_INPUTS["linearSearch"], cfn="", cbr="actual"),
    _ex("selectionSort einer 5er-Liste", "count", code=dk.reference_code("selectionSort"),
        cin=REF_INPUTS["selectionSort"], cfn="", cbr="actual"),
    _ex("Eigenes Programm: Summe 1 … 10", "count", code=OWN_CODE, cin="n=10", cfn="", cbr="actual"),
    _ex("Worst Case insertionSort", "case", code=dk.reference_code("insertionSort"), cn="", ckind="worst"),
    _ex("Worst Case decToBin", "case", code=dk.reference_code("decToBin"), cn="", ckind="worst"),
    _ex("Best Case linearSearch", "case", code=dk.reference_code("linearSearch"), cn="", ckind="best"),
    _ex("Serie 5·1: A, B, C bei n = 5 (aufgerundet)", "growth", gf=FUNCS_SERIE5, gn="5", gr="ceil", gt=""),
    _ex("Wachstum bei n = 5 … 100 (exakt)", "growth", gf=FUNCS_SERIE5, gn="5, 10, 20, 50, 100", gr="none", gt="1e-9"),
    _ex("Serie 5·1: grösstes n in 1 Minute (10⁹ Schritte/s)", "maxn", mf=FUNCS_SERIE5, mt="60", ms="1e9"),
    _ex("Nur n² in einer Stunde", "maxn", mf="n**2", mt="3600", ms="1e9"),
    _ex("4x⁵ + 15x³ − 10x² − 8 ∈ O(x⁶)", "landau", lf="4*x**5 + 15*x**3 - 10*x**2 - 8", lg="x**6", lr="O"),
    _ex("5x² − 2x + 8 ∈ Θ(x²)", "landau", lf="5*x**2 - 2*x + 8", lg="x**2", lr="Theta"),
    _ex("x³ ∉ O(x²)", "landau", lf="x**3", lg="x**2", lr="O"),
]

EX_REKURSION = [
    _ex("Serie 6·1: summe(5), Rekursionsbaum", "tree", ralg="summe", rarg="5"),
    _ex("Serie 6·1: Fakultät 5", "tree", ralg="fakultaet", rarg="5"),
    _ex("Serie 6·2: mergeSort [4, 6, 5, 1, 7, 4, 3, 1]", "tree", ralg="mergeSort", rarg="4, 6, 5, 1, 7, 4, 3, 1"),
    _ex("Serie 6·3: Türme von Hanoi, n = 3", "tree", ralg="hanoi", rarg="3"),
    _ex("Serie 6·5: TA(n) = 2·T(n/2) + 1", "master", ma="2", mb="2", mk="0", mc="1"),
    _ex("Serie 6·5: TB(n) = 2·T(n/2) + n (mergeSort)", "master", ma="2", mb="2", mk="1", mc="1"),
    _ex("Serie 6·5: TC(n) = 2·T(n/2) + n²", "master", ma="2", mb="2", mk="2", mc="1"),
    _ex("Serie 6·7a: 4·T(n/3) + n²", "master", ma="4", mb="3", mk="2", mc="1"),
    _ex("Serie 6·7c: 16·T(n/4) + n²", "master", ma="16", mb="4", mk="2", mc="1"),
    _ex("Serie 6·7d: 4·T(n/2) + 1", "master", ma="4", mb="2", mk="0", mc="1"),
    _ex("Serie 6·8a: T(n) = 5·T(n−1), T(0) = 4", "linrec", lc="5", lF="0", li="T(0)=4"),
    _ex("Serie 6·8b: T(n) = 6·T(n−1) − 9·T(n−2)", "linrec", lc="6, -9", lF="0", li="T(0)=1, T(1)=6"),
    _ex("Serie 6·8c: T(n) = T(n−1) + 2·T(n−2)", "linrec", lc="1, 2", lF="0", li="T(0)=2, T(1)=7"),
    _ex("Serie 6·8d: T(n) = 3·T(n−1) + 2ⁿ, T(1) = 3", "linrec", lc="3", lF="2**n", li="T(1)=3"),
    _ex("Serie 6·8e: T(n) = 5·T(n−1) − 6·T(n−2) + 7n", "linrec", lc="5, -6", lF="7*n", li="T(0)=1, T(1)=15"),
    _ex("Hanoi: T(n) = 2·T(n−1) + 1", "linrec", lc="2", lF="1", li="T(1)=1"),
]

EX_INDUKTION = [
    _ex("Serie 7·1: s + (s+d) + … mit summe(s, n, d)", "sum", ut="s + i*d", uc="n*s + n*(n-1)/2*d", uf="0", ul="n-1", u0="1"),
    _ex("Serie 7·2: geometrische Summe", "sum", ut="s*q**i", uc="s*(q**n - 1)/(q - 1)", uf="0", ul="n-1", u0="1"),
    _ex("Serie 7·3: Summe der Quadratzahlen", "sum", ut="i**2", uc="n*(n+1)*(2*n+1)/6", uf="1", ul="n", u0="1"),
    _ex("Serie 7·4: Summe der ungeraden Zahlen", "sum", ut="2*i - 1", uc="n**2", uf="1", ul="n", u0="1"),
    _ex("Serie 7·5: 5 teilt 8ⁿ − 3ⁿ", "loop", lk="divisible", la="8", lb="3", lm="5", lr="1"),
    _ex("Serie 7·6: 9ⁿ mod 10 ∈ {1, 9}", "loop", lk="residue", la="9", lb="3", lm="10", lr="1, 9"),
    _ex("Serie 7·7: 2ⁿ mod 7 ∈ {1, 2, 4}", "loop", lk="residue", la="2", lb="3", lm="7", lr="1, 2, 4"),
    _ex("Serie 7·8: Parkettierung 8 × 8", "tile", tn="3", tr="5", tc="2"),
    _ex("Serie 7·10: 11 Franken", "coins", cn="11"),
    _ex("Serie 7·11: quickSort [4, 6, 5, 1, 7, 4, 3, 1]", "quick", qa="4, 6, 5, 1, 7, 4, 3, 1", qp="first"),
]

EX_ZAEHLEN = [
    _ex("Serie 8·1: 8-Bit-Worte mit genau 2 Einsen", "bits", bn="8", bk="2", bm="genau"),
    _ex("Serie 8·4: URLs der Länge 7", "rule", zr="product", zs="62, 62, 62, 62, 62, 62, 62"),
    _ex("Serie 8·7: Handshakes (1000·999 / 2)", "rule", zr="assign", zs="999000, 2"),
    _ex("Serie 8·10: 42 Threads auf 4 Prozessoren", "fund", fk="comb", fn="4", fk2="42", fr="ja"),
    _ex("Serie 8·12a: Warteschlangen", "fund", fk="permrep", fn="29", fk2="0", fr="nein", fs="5, 9, 5, 3, 7"),
    _ex("Serie 8·13: 32 Bit mit höchstens 8 Einsen", "bits", bn="32", bk="8", bm="hoechstens"),
    _ex("Serie 8·16: 6 Worte auf 9 Register", "fund", fk="var", fn="9", fk2="6", fr="nein"),
    _ex("Serie 8·19c: 9 Programme auf 3 Rechner", "surj", sn="9", sm="3"),
    _ex("Serie 8·20b: Wege über C", "grid", gr="6", gu="4", gv="2, 2"),
    _ex("Serie 8·22: 191.0.13.143/26", "ip", ipc="191.0.13.143/26"),
]
EX_ZAEHLKOMPLEX = [
    _ex("Serie 9·1: vier Mengen, {1, …, 15}", "ie", im="1, 5, 6, 7, 11, 12, 13, 15; 2, 5, 8, 9, 11, 12, 14, 15; 3, 6, 8, 10, 11, 13, 14, 15; 4, 7, 9, 10, 12, 13, 14, 15"),
    _ex("Seite 2: drei Mengen, {1, …, 7}", "ie", im="1, 4, 5, 7; 2, 4, 6, 7; 3, 5, 6, 7"),
    _ex("Serie 9·2: teilbar durch 2, 3, 5 (bis 1000)", "div", dl="1000", dd="2, 3, 5"),
    _ex("Serie 9·3: teilbar durch 6, 7, 8 (bis 10000)", "div", dl="10000", dd="6, 7, 8"),
    _ex("Serie 9·4: teilbar durch 2, 3, 5, 7 (bis 100000)", "div", dl="100000", dd="2, 3, 5, 7"),
    _ex("Serie 9·5: COMPUTER, fester Platz", "sieve", sk="fixed", sn="8", sm="5"),
    _ex("Serie 9·6: 7 Aufträge, 5 Drucker", "sieve", sk="unused", sn="7", sm="5"),
    _ex("Serie 9·7: keine zwei Nullen (n = 8)", "rec", rp="no00", rn="8"),
    _ex("Serie 9·9: keine drei Nullen (n = 8)", "rec", rp="no000", rn="8"),
    _ex("Serie 9·10: Muster 01 (n = 8)", "rec", rp="contains01", rn="8"),
    _ex("Serie 9·11: Treppe mit 10 Stufen", "rec", rp="stairs", rn="10"),
    _ex("Serie 9·12: vier Würfel, Summe 13", "gf", gm="1..6; 1..6; 1..6; 1..6", gt="13"),
    _ex("Serie 9·13: 8 Jobs auf 3 Server", "gf", gm="2..4; 2..4; 2..4", gt="8"),
    _ex("Seite 12: x₁ + x₂ + x₃ = 11", "gf", gm="2, 3, 4; 3, 4; 4, 5", gt="11"),
    _ex("Serie 9·14a: 15 Franken bezahlen", "coins", cm="1, 2, 5", ct="15", co="nein"),
    _ex("Serie 9·14b: 15 Franken einwerfen", "coins", cm="1, 2, 5", ct="15", co="ja"),
]
EX_RELATIONEN = [
    _ex("istTeilerVon auf {1, 2, 3, 4}", "make"),
    _ex("Serie 10·7a: R auf {1, 2, 3, 4}", "props", ra="1, 2, 3, 4", rs="[2, 2], [2, 3], [2, 4], [3, 2], [3, 3], [3, 4]"),
    _ex("Serie 10·7d: R auf {1, 2, 3, 4}", "props", ra="1, 2, 3, 4", rs="[1, 2], [2, 3], [3, 4]"),
    _ex("Serie 10·B1: Hüllen auf {a, b, c, d}", "closure", ra="a, b, c, d", rs="[a, d], [b, a], [b, c], [c, a], [c, d], [d, c]", rk="alle"),
    _ex("Serie 10·1: Umkehr von kleiner auf {1, …, 4}", "ops", ra="1, 2, 3, 4", rs="kleiner", ro="inverse"),
    _ex("Verkettung kleiner ∘ istTeilerVon", "ops", ra="1, 2, 3, 4", rs="kleiner", ro="compose", rs2="istTeilerVon"),
    _ex("Serie 10·13: Restklassen mod 12", "residue", rm="12"),
    _ex("Äquivalenz: Kongruenz mod 3 auf {1, …, 6}", "classes", ra="1..6", rs="x % 3 == y % 3"),
    _ex("Serie 10·15c: istTeilerVon auf {1, 2, 3, 4, 6, 8, 12}", "hasse", ra="1, 2, 3, 4, 6, 8, 12", rs="istTeilerVon"),
    _ex("Serie 10·8a: reflexiv, transitiv, nicht symmetrisch", "find", rfa="1, 2, 3", rmust="reflexiv, transitiv", rnot="symmetrisch"),
]
EX_GRAPHEN = [
    _ex("Viereck mit Diagonale: Grade und Nachbarschaft", "info"),
    _ex("Gerichteter Graph: N_in und N_out", "info", gt="A>B, B>C, C>A, C>D", gx=""),
    _ex("Handshaking im Viereck mit Diagonale", "hand"),
    _ex("Lerngerüst 11a: 25 Flughäfen, 1000 Verbindungen", "avg", gn="25", gm="1000"),
    _ex("Speichern: Adjazenzliste, -matrix, Inzidenzmatrix", "store", gt="A-B, B-C, C-D, D-A, A-C"),
    _ex("Grade aus den Matrizen", "deg", gt="A-B, B-C, C-D, D-A, A-C"),
    _ex("Suchkosten: ist A Nachbar von C?", "lookup", gt="A-B, B-C, C-D, D-A, A-C", lx="A", ly="C"),
    _ex("Isomorphie: Viereck und 1-2-3-4", "iso", ig1="A-B, B-C, C-D, D-A", ig2="1-2, 2-3, 3-4, 4-1"),
    _ex("Nicht isomorph: Pfad und Stern", "iso", ig1="A-B, B-C, C-D", ig2="1-2, 1-3, 1-4"),
    _ex("Serie 11·12: Isomorphie-Test mit 200 Knoten", "isotime", zn="200", zs="0.001"),
]
EX_SPEZIALGRAPHEN = [
    _ex("Serie 12·1b: K₇", "family", sf="complete", sn="7"),
    _ex("Serie 12·1a: 3-regulär mit 8 Knoten", "family", sf="regular", sn="8", sk="3"),
    _ex("K₃,₃ (Utilities Problem)", "family", sf="kbip", sn="3", sk="3"),
    _ex("Cliquenzahl: Viereck mit Diagonale", "clique", gt="A-B, B-C, C-D, D-A, A-C"),
    _ex("Perfektes Matching im Pfad A-B-C-D", "match", gt="A-B, B-C, C-D"),
    _ex("Aufgaben verteilen: drei Personen", "assign"),
    _ex("Matchings mit 2 Kanten im K₆", "countm", cn="6", ck="2"),
    _ex("Bipartit: Viereck", "bip", gt="A-B, B-C, C-D, D-A"),
    _ex("Nicht bipartit: Dreieck", "bip", gt="A-B, B-C, C-A"),
    _ex("Serie 12·8: grösster bipartiter Graph mit 10 Knoten", "maxbip", mn="10"),
    _ex("Lerngerüst 12e: 8 Pfosten, 11 Drähte", "euler", ev="8", ee="11", ef=""),
    _ex("Schranke: 6 Knoten, 9 Kanten, bipartit", "pbound", pv="6", pe="9", et="ja"),
    _ex("K₄ ist planar", "planar"),
    _ex("K₃,₃ ist nicht planar", "planar", pg="a-1, a-2, a-3, b-1, b-2, b-3, c-1, c-2, c-3"),
    _ex("Baum mit Wurzel A", "tree"),
    _ex("Serie 12·14: Kanten eines Baums mit 10 Knoten", "treenum", tn="10", tw="edges"),
    _ex("Serie 12·15: 3-facher Baum, Tiefe 8", "treenum", tk="3", td="8", tw="nodes"),
]

PAGES: dict[str, PageSpec] = {
    "datentypen": PageSpec("datentypen", "Datentypen", "Datentypen (SW1)",
                           "Boolesche Ausdrücke, Zahlsysteme, Brüche, IEEE 754, Zweierkomplement und Mengen.",
                           DATENTYPEN, EX_DATENTYPEN),
    "logik": PageSpec("logik", "Aussagenlogik", "Aussagenlogik (SW2)",
                      "Wahrheitstabellen, Äquivalenz, Vereinfachen mit Gesetzen, Normalformen und Syntaxbäume.",
                      LOGIK, EX_LOGIK),
    "praedikate": PageSpec("praedikate", "Prädikatenlogik", "Prädikatenlogik (SW3)",
                           "Quantoren ∀ und ∃ über einem Universum, Duplikate in Listen und Negation.",
                           PRAEDIKATE, EX_PRAEDIKATE),
    "kalkuel": PageSpec("kalkuel", "Beweiskalkül", "Beweiskalkül (SW4)",
                        "Folgerung WB ⊨ Q mit drei Methoden, Resolution, KNF-Umformung und Ableitung.",
                        KALKUEL, EX_KALKUEL),
    "algorithmen": PageSpec("algorithmen", "Algorithmen", "Algorithmen (SW5)",
                            "Rechenschritte zählen, Worst Case, Wachstum vergleichen, grösstes n und Landau-Symbole.",
                            ALGORITHMEN, EX_ALGORITHMEN),
    "rekursion": PageSpec("rekursion", "Rekursion", "Rekursion (SW6)",
                          "Rekursionsbäume, Türme von Hanoi, Master-Satz für divide and conquer und lineare Rekursionsbeziehungen.",
                          REKURSION, EX_REKURSION),
    "induktion": PageSpec("induktion", "Induktion", "Induktion (SW7)",
                          "Summenformeln und while-Schleifen mit schwacher Induktion, Parkettierung, Münzen und quickSort mit starker Induktion.",
                          INDUKTION, EX_INDUKTION),
    "zaehlen": PageSpec("zaehlen", "Zählen", "Zähltechniken (SW8)",
                        "Summen-, Produkt- und Zuordnungsregel, die sechs fundamentalen Zählprobleme, Gitterwege und IPv4-Teilnetze.",
                        ZAEHLEN, EX_ZAEHLEN),
    "zaehlkomplex": PageSpec("zaehlkomplex", "Zählen II", "Zählen II (SW9)",
                             "Inklusion und Exklusion, Zählen mit Rekursion (divide and conquer) und mit erzeugenden Funktionen.",
                             ZAEHLKOMPLEX, EX_ZAEHLKOMPLEX),
    "relationen": PageSpec("relationen", "Relationen", "Relationen (SW10)",
                           "Relationen aufstellen, Eigenschaften und Hüllen, Verkettung, Äquivalenzklassen und Hasse-Diagramme.",
                           RELATIONEN, EX_RELATIONEN),
    "graphen": PageSpec("graphen", "Graphen", "Graphen (SW11)",
                        "Graphen als Datenstruktur: Grad und Nachbarschaft, Handshaking, Adjazenz- und Inzidenzmatrix, Isomorphie.",
                        GRAPHEN, EX_GRAPHEN),
    "spezialgraphen": PageSpec("spezialgraphen", "Spezielle Graphen", "Spezielle Graphen (SW12)",
                               "Vollständige und reguläre Graphen, Matching, bipartite und planare Graphen, Bäume.",
                               SPEZIALGRAPHEN, EX_SPEZIALGRAPHEN),
}
PAGE_KEYS = tuple(PAGES)


def defaults_of(spec: PageSpec) -> dict:
    out = {"action": spec.actions[0].key}
    for act in spec.actions:
        for fld in act.fields:
            if fld.kind != "preset":
                out.setdefault(fld.key, fld.default)
    return out


DEFAULTS: dict[str, dict] = {k: defaults_of(s) for k, s in PAGES.items()}
EXAMPLES: dict[str, list] = {k: s.examples for k, s in PAGES.items()}


def action_of(page: str, key: str) -> Action:
    for act in PAGES[page].actions:
        if act.key == key:
            return act
    raise InputError("Unbekannte Rechnung.")


# ==========================================================================
# Die Rechnungen: Eingaben (Text) -> dmatkit-Ergebnis
# ==========================================================================

def calc_datentypen(p: dict):
    a = p.get("action", "bool")
    if a == "bool":
        env = read_assign(p.get("env", ""))
        return dk.eval_bool(get_text(p, "expr", "den Ausdruck"), short=p.get("short") != "long", **env)
    if a == "intop":
        x, y = get_int(p, "ia", "die Zahl a"), get_int(p, "ib", "die Zahl b")
        op = p.get("iop", "//")
        if op == "divmod":
            return dk.divmod_steps(x, y)
        return dk.int_op(x, op, y)
    if a == "base":
        width = get_int(p, "bw", "die Stellenzahl", 1, 128) if (p.get("bw") or "").strip() else None
        return dk.to_base(get_int(p, "bn", "die Zahl", 0), get_int(p, "bb", "die Basis", 2, 36),
                          p.get("bm", "both"), width)
    if a == "frombase":
        return dk.from_base(get_text(p, "ft", "die Ziffernfolge"), get_int(p, "fb", "die Basis", 2, 36))
    if a == "repeat":
        return dk.repeating_to_fraction(get_text(p, "rt", "die Zahl, etwa 2.10(365)"),
                                        get_int(p, "rb", "die Basis", 2, 36))
    if a == "fracbin":
        return dk.frac_to_binary(get_text(p, "xt", "die Zahl, etwa 0.3"))
    if a == "ieee":
        return dk.ieee754(get_text(p, "ix", "die Zahl, etwa 35.2"), int(p.get("ibits", "32")),
                          base=int(p.get("ibase", "10")))
    if a == "twos":
        if p.get("tdir") == "back":
            pattern = get_text(p, "tn", "das Bitmuster, etwa 11110110")
            if not re.fullmatch(r"[01 ]+", pattern):
                raise InputError(f"»{pattern}« ist kein Bitmuster: erlaubt sind nur 0 und 1.")
            return dk.from_twos_complement(pattern.replace(" ", ""))
        return dk.twos_complement(get_int(p, "tn", "die Zahl"), get_int(p, "tbits", "die Bitzahl", 2, 64))
    if a == "setop":
        op = p.get("sop", "∩")
        uni = (p.get("su") or "").strip()
        if op == "komplement":
            if not uni:
                raise InputError("Für das Komplement braucht es eine Grundmenge, etwa {a, b, c, d, e}.")
            return dk.set_op(get_text(p, "sa", "die Menge A"), op, None, uni)
        return dk.set_op(get_text(p, "sa", "die Menge A"), op, get_text(p, "sb", "die Menge B"))
    raise InputError("Unbekannte Rechnung.")


def calc_logik(p: dict):
    a = p.get("action", "tt")
    if a == "tt":
        return dk.truth_table(get_text(p, "f", "die Formel"), true_first=p.get("order") == "1")
    if a == "equiv":
        return dk.check_equivalence(get_text(p, "f", "die Formel f"), get_text(p, "g", "die Formel g"))
    if a == "impl":
        return dk.check_implication(get_text(p, "f", "die Formel f"), get_text(p, "g", "die Formel g"))
    if a == "simplify":
        return dk.simplify(get_text(p, "f", "die Formel"))
    if a == "nf":
        f = get_text(p, "f", "die Formel")
        return dk.canonical_knf(f) if p.get("nfkind") == "knf" else dk.canonical_dnf(f)
    if a == "tree":
        return dk.syntax_tree(get_text(p, "expr", "die Formel oder den Term"), p.get("tkind", "auto"))
    raise InputError("Unbekannte Rechnung.")


def calc_praedikate(p: dict):
    a = p.get("action", "quant")
    if a in ("quant", "negq"):
        spec = get_text(p, "qs", "die Quantoren, etwa ∀x")
        pred = get_text(p, "qp", "das Prädikat, etwa x % 2 == 0")
        unis = read_universes(p.get("qu", ""), spec)
        return (dk.quantify if a == "quant" else dk.negate_quantifier)(spec, pred, unis)
    if a == "list":
        values = read_list(p.get("la", ""), "die Liste")
        if len(values) > 200:
            raise InputError("Die Liste darf höchstens 200 Elemente haben.")
        one = p.get("lo", "1") != "0"
        return (dk.has_duplicate if p.get("lm") != "distinct" else dk.all_distinct)(values, one_based=one)
    if a == "negf":
        return dk.negate_formula(get_text(p, "nfo", "die Formel"), simplify=p.get("nsimp", "1") != "0")
    raise InputError("Unbekannte Rechnung.")


def calc_kalkuel(p: dict):
    a = p.get("action", "entails")
    if a == "cnf":
        return dk.to_cnf(get_text(p, "cf", "die Formel"))
    wb = read_formulas(p.get("wb", ""))
    q = get_text(p, "q", "die Anfrage Q")
    if a == "entails":
        return dk.entails(wb, q, method=p.get("em", "all"))
    if a == "res":
        return dk.resolution(wb, q)
    if a == "derive":
        return dk.derive(wb, q)
    raise InputError("Unbekannte Rechnung.")


def _reference_name(code: str) -> str | None:
    """Der Name eines Referenzalgorithmus, wenn der Code genau dessen Text ist."""
    norm = lambda s: "\n".join(l.rstrip() for l in s.strip().splitlines())
    for name in dk.reference_algorithms():
        if norm(code) == norm(dk.reference_code(name)):
            return name
    return None


def _int_list(text: str, what: str) -> list[int] | None:
    if not (text or "").strip():
        return None
    out = []
    for v in read_list(text, what):
        if isinstance(v, bool) or not isinstance(v, int):
            raise InputError(f"Bitte {what} als ganze Zahlen angeben, etwa 1, 2, 4, 8.")
        out.append(v)
    if len(out) > 60:
        raise InputError(f"Zu viele Werte in {what} (höchstens 60).")
    return out


def calc_algorithmen(p: dict):
    a = p.get("action", "count")
    if a in ("count", "case"):
        code = get_text(p, "code", "den Code")
    if a == "count":
        inputs = read_kwargs(p.get("cin", ""))
        func = (p.get("cfn") or "").strip() or None
        return dk.count_steps(code, func=func, branch=p.get("cbr", "actual"), **inputs)
    if a == "case":
        algo = _reference_name(code) or code
        nvals = _int_list(p.get("cn", ""), "die n-Werte")
        fn = dk.best_case if p.get("ckind") == "best" else dk.worst_case
        return fn(algo, nvals)
    if a == "growth":
        nvals = _int_list(p.get("gn", ""), "die n-Werte") or [5, 10, 20, 50, 100]
        step = float(get_fraction(p, "gt", "die Zeit pro Schritt")) if (p.get("gt") or "").strip() else None
        return dk.compare_growth(read_funcs(p.get("gf", "")), nvals, round_log=p.get("gr", "none"),
                                 step_time_s=step)
    if a == "maxn":
        funcs = read_funcs(p.get("mf", ""))
        limit = get_fraction(p, "mt", "das Zeitlimit")
        sps = int(get_fraction(p, "ms", "die Schritte pro Sekunde"))
        if len(funcs) == 1:
            return dk.max_input_size(next(iter(funcs.values())), float(limit), steps_per_second=sps)
        return dk.max_input_sizes(funcs, float(limit), steps_per_second=sps)
    if a == "landau":
        f, g = get_text(p, "lf", "die Funktion f"), get_text(p, "lg", "die Funktion g")
        fn = {"O": dk.big_o, "Omega": dk.big_omega, "Theta": dk.big_theta}[p.get("lr", "O")]
        return fn(f, g)
    raise InputError("Unbekannte Rechnung.")

def _read_init(text: str) -> dict:
    """»T(0)=1, T(1)=6« oder »1, 6« (dann ab Index 0) -> {0: 1, 1: 6}."""
    s = (text or "").replace(MINUS, "-")
    pairs = re.findall(r"T\(\s*(-?\d+)\s*\)\s*=\s*(-?\d+(?:/\d+)?)", s)
    if pairs:
        return {int(i): Fraction(v) for i, v in pairs}
    vals = read_list(s, "die Anfangswerte")
    if not vals or not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise InputError("Bitte die Anfangswerte als T(0)=1, T(1)=6 angeben (oder als 1, 6).")
    return {i: v for i, v in enumerate(vals)}


def calc_rekursion(p: dict):
    a = p.get("action", "tree")
    if a == "tree":
        alg = p.get("ralg", "mergeSort")
        if alg == "mergeSort":
            vals = read_list(p.get("rarg", ""), "die Liste")
            if not vals or not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
                raise InputError("mergeSort braucht eine Liste ganzer Zahlen, etwa 4, 6, 5, 1.")
            return dk.recursion_tree("mergeSort", vals)
        n = get_int(p, "rarg", "n", 1, 7 if alg == "hanoi" else 12)
        return dk.hanoi(n) if alg == "hanoi" else dk.recursion_tree(alg, n)
    if a == "master":
        return dk.master_theorem(get_int(p, "ma", "a", 1, 10 ** 6), get_int(p, "mb", "b", 2, 10 ** 6),
                                 get_int(p, "mk", "k", 0, 100), get_fraction(p, "mc", "c"), levels=6)
    if a == "linrec":
        coeffs = [Fraction(v.replace(MINUS, "-")) if re.fullmatch(r"-?[\d/]+", v.replace(MINUS, "-")) else None
                  for v in split_top(get_text(p, "lc", "die Koeffizienten c₁, c₂"))]
        if None in coeffs:
            raise InputError("Die Koeffizienten sind Zahlen, etwa 6, -9.")
        coeffs = [int(c) if c.denominator == 1 else c for c in coeffs]
        f = (p.get("lF") or "0").strip() or "0"
        return dk.solve_recurrence(coeffs, f, _read_init(p.get("li", "")))
    raise InputError("Unbekannte Rechnung.")


def _ints(text: str, what: str, lo: int, hi: int) -> list[int]:
    vals = read_list(text, what)
    if not vals or not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise InputError(f"Bitte {what} als ganze Zahlen angeben, etwa 3, 2.")
    if not all(lo <= v <= hi for v in vals):
        raise InputError(f"{what[0].upper() + what[1:]}: Werte zwischen {lo} und {hi}.")
    return vals


def calc_induktion(p: dict):
    a = p.get("action", "sum")
    if a == "sum":
        return dk.prove_sum(get_text(p, "ut", "den Summanden"), get_text(p, "uc", "die Formel"), first=get_text(p, "uf", "die untere Grenze"),
                            last=get_text(p, "ul", "die obere Grenze"), n0=get_int(p, "u0", "n₀", 0, 100))
    if a == "loop":
        m = get_int(p, "lm", "m", 2, 10 ** 6)
        base = get_int(p, "la", "a", 2, 10 ** 6)
        if p.get("lk") == "divisible":
            return dk.prove_divisible(base, get_int(p, "lb", "b", 1, 10 ** 6), m)
        return dk.prove_residue(base, m, _ints(p.get("lr", ""), "die erlaubten Reste", 0, m - 1))
    if a == "tile":
        n = get_int(p, "tn", "n", 1, 5)
        return dk.tile_board(n, (get_int(p, "tr", "die Zeile", 0, 2 ** n - 1), get_int(p, "tc", "die Spalte", 0, 2 ** n - 1)))
    if a == "coins":
        return dk.coins(get_int(p, "cn", "n", 4, 10 ** 6))
    if a == "quick":
        return dk.quick_sort(_ints(p.get("qa", ""), "die Liste", -10 ** 9, 10 ** 9), pivot=p.get("qp", "first"))
    raise InputError("Unbekannte Rechnung.")


def _groups(text: str, what: str, lo: int = -10 ** 6, hi: int = 10 ** 6) -> list[list[int]]:
    """»1, 4; 2..4« -> [[1, 4], [2, 3, 4]]: Gruppen mit Strichpunkt, Bereiche mit »..«."""
    out = []
    for part in (text or "").replace(MINUS, "-").split(";"):
        vals: list[int] = []
        for tok in part.replace(",", " ").split():
            try:
                if ".." in tok:
                    a, b = (int(t) for t in tok.split(".."))
                    if b - a > 10_000:
                        raise ValueError
                    vals += list(range(a, b + 1))
                else:
                    vals.append(int(tok))
            except ValueError:
                raise InputError(f"»{tok}« ist keine ganze Zahl oder kein Bereich wie 1..6 (gebraucht für {what}).") from None
        if vals:
            out.append(vals)
    if not out:
        raise InputError(f"Bitte {what} eingeben.")
    if not all(lo <= v <= hi for g in out for v in g):
        raise InputError(f"{what[0].upper() + what[1:]}: Werte zwischen {lo} und {hi}.")
    return out


def calc_zaehlkomplex(p: dict):
    a = p.get("action", "ie")
    if a == "ie":
        return dk.inclusion_exclusion(_groups(p.get("im"), "die Mengen"))
    if a == "div":
        return dk.count_divisible(get_int(p, "dl", "n", 1, 10 ** 12), _ints(p.get("dd", ""), "die Teiler", 1, 10 ** 9))
    if a == "sieve":
        if p.get("sk") == "unused":
            return dk.count_unused(get_int(p, "sn", "n", 0, 400), get_int(p, "sm", "m", 1, 200))
        return dk.count_fixed_point(get_int(p, "sn", "n", 1, 400))
    if a == "rec":
        return dk.count_recursive(p.get("rp", "no00"), get_int(p, "rn", "n", 1, 2000))
    if a == "gf":
        return dk.gf_count(_groups(p.get("gm"), "die erlaubten Werte", 0, 5000), get_int(p, "gt", "die Summe", 0, 5000))
    if a == "coins":
        return dk.gf_coins(_ints(p.get("cm", ""), "die Münzen", 1, 5000), get_int(p, "ct", "den Betrag", 0, 5000), ordered=p.get("co") == "ja")
    raise InputError("Unbekannte Rechnung.")


def calc_zaehlen(p: dict):
    a = p.get("action", "rule")
    if a == "rule":
        v = _ints(p.get("zs", ""), "die Grössen", 0, 10 ** 12)
        k = p.get("zr", "product")
        if k == "sum":
            return dk.sum_rule(*v)
        if k == "product":
            return dk.product_rule(*v)
        if len(v) != 2:
            raise InputError("Hier genau zwei Zahlen angeben, etwa 999000, 2.")
        return dk.assignment_rule(*v) if k == "assign" else dk.complement_rule(*v)
    if a == "fund":
        k, rep = p.get("fk", "comb"), p.get("fr") == "ja"
        if k == "permrep":
            return dk.count_permutations(repeats=_ints(p.get("fs", ""), "die Wiederholungen", 1, 5000))
        n = get_int(p, "fn", "n", 0, 5000)
        if k == "perm":
            return dk.count_permutations(n)
        kk = get_int(p, "fk2", "k", 0, 5000)
        return dk.count_variations(n, kk, rep) if k == "var" else dk.count_combinations(n, kk, rep)
    if a == "bits":
        n = get_int(p, "bn", "n", 0, 5000)
        if not (p.get("bk") or "").strip():
            return dk.count_bitwords(n)
        k = get_int(p, "bk", "k", 0, n)
        return dk.count_bitwords(n, at_most=k) if p.get("bm") == "hoechstens" else dk.count_bitwords(n, ones=k)
    if a == "surj":
        return dk.count_surjections(get_int(p, "sn", "n", 0, 400), get_int(p, "sm", "m", 1, 200))
    if a == "grid":
        r, u = get_int(p, "gr", "rechts", 0, 5000), get_int(p, "gu", "oben", 0, 5000)
        via = _ints(p["gv"], "den Punkt", 0, 5000) if (p.get("gv") or "").strip() else None
        if via is not None and len(via) != 2:
            raise InputError("Der Punkt besteht aus zwei Zahlen, etwa 2, 2.")
        return dk.lattice_paths(r, u, tuple(via) if via else None)
    if a == "ip":
        return dk.ip_network(get_text(p, "ipc", "die Adresse mit Präfix"))
    raise InputError("Unbekannte Rechnung.")

# --- SW10 bis SW12 -------------------------------------------------------

def _elems(text: str, what: str) -> list:
    """Elemente »1, 2, 3«, »a, b« oder »1..6«; Zahlen werden Zahlen, alles andere Text."""
    out = []
    for t in split_top(_clip(text or "", what)):
        t = t.strip()
        if not t:
            continue
        m = re.fullmatch(r"(-?\d+)\s*\.\.\s*(-?\d+)", t)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if hi - lo > 300:
                raise InputError("Höchstens 300 Elemente.")
            out += range(lo, hi + 1)
        else:
            out.append(int(t) if re.fullmatch(r"-?\d+", t) else t)
    return out


def _relation(p: dict, key: str = "rs", akey: str = "ra"):
    """Relation aus Name, Regel oder Paaren; ohne Menge A aus den vorkommenden Elementen."""
    rule = get_text(p, key, "die Relation")
    A = _elems(p.get(akey, ""), "die Menge A")
    if not A:
        pairs = dk.relationen._pairs_of(rule) if rule.lstrip().startswith(("[", "(", "{", "∅")) else None
        if pairs is None:
            raise InputError("Die Menge A fehlt.")
        A = sorted({x for pr in pairs for x in pr}, key=dk.relationen._key)
    return dk.relationen.make_relation(rule, A)


def calc_relationen(p: dict):
    a, rel = p.get("action", "make"), dk.relationen
    if a == "residue":
        return rel.residue_classes(get_int(p, "rm", "m", 1, 200))
    if a == "find":
        names = lambda k: [t.strip() for t in split_top(p.get(k, "")) if t.strip()]
        return rel.find_relation(_elems(p.get("rfa", ""), "die Menge A"), names("rmust"), names("rnot"))
    R = _relation(p)
    if a == "make":
        return R
    A = R.universe
    if a == "props":
        return rel.relation_properties(R, A)
    if a == "closure":
        return rel.relation_closures(R, A) if p.get("rk", "alle") == "alle" else rel.relation_closure(R, p["rk"], A)
    if a == "ops":
        o = p.get("ro", "inverse")
        if o == "compl":
            return rel.relation_complement(R, A)
        return rel.relation_inverse(R, A) if o == "inverse" else rel.relation_compose(R, _relation(p, "rs2"))
    if a == "classes":
        return rel.equivalence_classes(R, A)
    if a == "hasse":
        return rel.hasse_diagram(R, A)
    raise InputError("Unbekannte Rechnung.")


def _opt_int(p: dict, key: str, what: str):
    return get_int(p, key, what, 0, 10 ** 6) if (p.get(key) or "").strip() else None


def calc_graphen(p: dict):
    a, g = p.get("action", "info"), dk.graphen
    if a == "avg":
        return g.average_degree(get_int(p, "gn", "n", 1, 10 ** 9), get_int(p, "gm", "m", 0, 10 ** 12))
    if a == "isotime":
        return g.isomorphism_time(get_int(p, "zn", "n", 1, 10 ** 6), get_text(p, "zs", "die Sekunden"))
    if a == "iso":
        return g.is_isomorphic(g.graph(get_text(p, "ig1", "Graph 1")), g.graph(get_text(p, "ig2", "Graph 2")))
    G = g.graph(get_text(p, "gt", "den Graphen"))
    if a == "info":
        x = (p.get("gx") or "").strip()
        return g.neighborhood(G, [g._atom(t) for t in split_top(x)] if x else None)
    if a == "hand":
        return g.handshake(G)
    if a == "store":
        return g.graph_storage(G)
    if a == "deg":
        return g.degrees_from_matrices(G)
    if a == "lookup":
        return g.lookup_costs(G, g._atom(get_text(p, "lx", "X")), g._atom(get_text(p, "ly", "Y")))
    raise InputError("Unbekannte Rechnung.")


def _options(text: str) -> dict:
    """»A: 1, 2; B: 1« -> {A: [1, 2], B: [1]}"""
    out = {}
    for part in _clip(text or "", "die Aufgaben").split(";"):
        if part.strip():
            name, _, rest = part.partition(":")
            if not rest.strip():
                raise InputError("Je Person »Name: Aufgaben«, etwa A: 1, 2; B: 1.")
            out[name.strip()] = _elems(rest, "die Aufgaben")
    return out


def calc_spezialgraphen(p: dict):
    a, s = p.get("action", "family"), dk.spezialgraphen
    if a == "family":
        n, f = get_int(p, "sn", "n", 1, 60), p.get("sf", "complete")
        if f == "complete":
            return s.complete_graph(n)
        k = get_int(p, "sk", "k", 0, 60)
        return s.regular_graph(n, k) if f == "regular" else s.complete_bipartite(n, k)
    if a == "assign":
        return s.assignment(_options(p.get("so", "")))
    if a == "countm":
        return s.count_matchings(get_int(p, "cn", "n", 0, 60), get_int(p, "ck", "k", 0, 30))
    if a == "maxbip":
        return s.max_bipartite_edges(get_int(p, "mn", "n", 1, 10 ** 6))
    if a == "euler":
        return s.euler_formula(_opt_int(p, "ev", "|V|"), _opt_int(p, "ee", "|E|"), _opt_int(p, "ef", "|F|"))
    if a == "pbound":
        return s.planar_bounds(_opt_int(p, "pv", "|V|"), _opt_int(p, "pe", "|E|"), p.get("et") == "ja")
    if a == "treenum":
        if p.get("tw") == "nodes":
            return s.max_tree_nodes(get_int(p, "tk", "k", 1, 60), get_int(p, "td", "die Tiefe", 0, 200))
        return s.tree_edge_count(get_int(p, "tn", "n", 1, 10 ** 9))
    if a == "planar":
        return s.planar_check(get_text(p, "pg", "den Graphen"))
    if a == "tree":
        G = get_text(p, "tg", "den Graphen")
        root = (p.get("gr") or "").strip()
        return s.tree_structure(G, dk.graphen._atom(root)) if root else s.tree_check(G)
    G = get_text(p, "gt", "den Graphen")
    if a not in ("clique", "match", "bip"):
        raise InputError("Unbekannte Rechnung.")
    return {"clique": s.clique_number, "match": s.perfect_matching, "bip": s.bipartite_check}[a](G)


CALC = {"datentypen": calc_datentypen, "logik": calc_logik, "praedikate": calc_praedikate,
        "kalkuel": calc_kalkuel, "algorithmen": calc_algorithmen, "rekursion": calc_rekursion,
        "induktion": calc_induktion, "zaehlen": calc_zaehlen, "zaehlkomplex": calc_zaehlkomplex,
        "relationen": calc_relationen, "graphen": calc_graphen, "spezialgraphen": calc_spezialgraphen}


def calc(page: str, p: dict):
    """Rechnet eine Seite. Wirft InputError mit freundlichem Satz bei Fehlern."""
    try:
        return CALC[page](p)
    except InputError:
        raise
    except Exception as exc:                  # der Kern wirft ValueError, SymPy und der Parser vielerlei
        raise InputError(friendly_error(exc)) from exc


# ==========================================================================
# Die Zeichnungen
# ==========================================================================

NO_FIGURE = "Zu dieser Rechnung gibt es keine Zeichnung."


def figure_names(page: str, p: dict) -> list[str]:
    """Die Zeichnungen, zwischen denen die Seite umschalten kann."""
    act = p.get("action")
    if page == "logik" and act == "simplify" or page == "kalkuel" and act == "cnf":
        return ["Vorher", "Nachher"]
    if page == "algorithmen" and act == "growth":
        return ["Logarithmisch", "Linear"]
    if page == "rekursion" and act == "tree":
        return ["Aufrufe", "Mit Rückgabe"]
    if page == "induktion" and act == "quick":
        return ["Aufrufe", "Mit Rückgabe"]
    return ["Zeichnung"]


def _bit_width(n: int) -> int:
    return min(64, max(8, 8 * math.ceil(max(1, n.bit_length()) / 8)))


def _quant_figure(res, dark: bool):
    evals = getattr(res, "evaluations", None)
    if not evals:
        raise NotImplementedError(NO_FIGURE)
    nvars = len(evals[0][0])
    if nvars > 2:
        raise NotImplementedError("Die Zeichnung zeigt höchstens zwei Variablen.")
    if len(evals) > 1500:
        raise NotImplementedError("Das Universum ist für eine Zeichnung zu gross.")
    keys = [e[0] if nvars > 1 else e[0][0] for e in evals]
    name = getattr(res.predicate, "name", "") or "P"
    return dk.plot_quantifier(keys, [bool(e[1]) for e in evals], name=name,
                              variables=tuple(res.vars) if nvars > 1 else None, dark=dark)


def _nvals_of(p: dict, key: str, default: int) -> int:
    try:
        vals = _int_list(p.get(key, ""), "n") or []
    except InputError:
        vals = []
    return max(vals) if vals else default


def growth_args(p: dict, result):
    """(Funktionen, grösstes n, Rechenbudget oder None) für plot_growth und plotly_growth."""
    if p.get("action") == "growth":
        return read_funcs(p["gf"]), max(10, min(_nvals_of(p, "gn", 20), 100)), None
    results = result.results if hasattr(result, "results") else {"f": result}
    budget = float(next(iter(results.values())).budget)
    n_max = max(10, min(2 * min(r.n for r in results.values()) + 2, 200))
    return read_funcs(p["mf"]), n_max, budget


def make_figure(page: str, p: dict, result, dark: bool = False, variant: int = 0):
    """
    Die Matplotlib-Figur zur Rechnung. Wirft NotImplementedError, wenn es zu
    dieser Rechnung keine Zeichnung gibt (zum Beispiel die Ganzzahl-Operation).
    """
    a = p.get("action")
    if page == "datentypen":
        if a == "bool":
            return dk.plot_syntax_tree(result.formula, dark=dark)
        if a in ("base", "frombase"):
            return dk.plot_bits(int(result.number), width=_bit_width(int(result.number)), dark=dark)
        if a == "twos":
            return dk.plot_bits(result.pattern, width=len(result.pattern), signed=True, dark=dark)
        if a == "ieee":
            return dk.plot_bits(re.sub(r"[^01]", "", result.pattern), width=result.bits, dark=dark)
        raise NotImplementedError(NO_FIGURE)
    if page == "logik":
        if a == "tt" or a == "nf":
            return dk.plot_truth_table(result.formula, dark=dark)
        if a == "equiv":
            return dk.plot_truth_table(dk.Iff(result.f, result.g), dark=dark)
        if a == "impl":
            return dk.plot_truth_table(dk.Implies(result.f, result.g), dark=dark)
        if a == "simplify":
            return dk.plot_syntax_tree(result.original if variant == 0 else result.result, dark=dark)
        if a == "tree":
            return dk.plot_syntax_tree(result.root, dark=dark)
    if page == "praedikate":
        if a in ("quant", "list"):
            return _quant_figure(result, dark)
        if a == "negq":
            return _quant_figure(dk.quantify(p["qs"], p["qp"], read_universes(p.get("qu", ""), p["qs"])), dark)
        raise NotImplementedError(NO_FIGURE)
    if page == "kalkuel":
        if a == "entails":
            return dk.plot_entailment(result.wb_parts, result.q, dark=dark)
        if a == "res":
            return dk.plot_resolution(result.graph, dark=dark)
        if a == "cnf":
            return dk.plot_syntax_tree(result.original if variant == 0 else result.formula, dark=dark)
        if a == "derive":
            return dk.plot_entailment(result.wb_parts, result.q, dark=dark)
    if page == "algorithmen":
        if a == "count":
            x = getattr(result, "arguments", {}).get("x")
            if result.func == "decToBin" and isinstance(x, int) and 0 < x < 10**9:
                return dk.plot_halving(x, dark=dark)
            raise NotImplementedError("Für diese Zeichnung 'Worst / Best Case' wählen: sie zeigt "
                                      "die Schritte über n.")
        if a == "case":
            ns = sorted(result.measured)
            fit = None
            if getattr(result, "fit", None) is not None:
                fit = str(result.fit.expr.subs(result.fit.var, sp.Symbol("n"))).replace("**", "^") \
                    if result.fit.var != sp.Symbol("n") else str(result.fit.expr)
            try:
                return dk.plot_steps(ns, [result.measured[n] for n in ns], fit=fit, dark=dark)
            except Exception:
                return dk.plot_steps(ns, [result.measured[n] for n in ns], dark=dark)
        if a in ("growth", "maxn"):
            funcs, n_max, limit = growth_args(p, result)
            return dk.plot_growth(funcs, n_max=n_max, log=(variant == 0 or limit is not None),
                                  mark_limit=limit, dark=dark)   # ponytail: mit Rechenbudget nur logarithmisch, linear bricht plot_growth ab
        if a == "landau":
            if result.C is None and getattr(result, "c", None) is None:
                raise NotImplementedError("Die Aussage gilt nicht — es gibt keine Konstanten zum Einzeichnen.")
            to_n = lambda e: re.sub(r"\bx\b", "n", str(e))
            funcs = {"f": to_n(result.f)}
            if result.c is not None:
                funcs[f"{result.c}·g"] = f"({result.c})*({to_n(result.g)})"
            if result.C is not None:
                funcs[f"{result.C}·g"] = f"({result.C})*({to_n(result.g)})"
            x0 = int(result.x0) if result.x0 is not None else 1
            return dk.plot_growth(funcs, n_max=max(10, min(x0 * 3, 60)), dark=dark)
    if page == "rekursion":
        if a == "tree":
            res = result if p.get("ralg") != "hanoi" else dk.recursion_tree("hanoi", result.n)
            return res.figure(values=(variant == 1), dark=dark)
        if a == "master":
            ns = sorted(result.values)
            return dk.plot_steps(ns, [int(result.values[n]) for n in ns], dark=dark, log=True,
                                 title="T(n) aus der Rekursion für n = bʲ (logarithmische Achse)")
        if a == "linrec":
            i0 = min(int(k) for k in (result.init or {0: 0}))
            ns = list(range(i0, i0 + 13))
            vals = [result.at(n) for n in ns]
            vals = [int(v) if v == int(v) else float(v) for v in vals]
            return dk.plot_steps(ns, vals, dark=dark, title="T(n) für die ersten Werte")
    if page == "induktion":
        if a == "tile":
            return result.figure(dark=dark)
        if a == "quick":
            return result.figure(values=(variant == 1), dark=dark)
    if page in ("relationen", "graphen", "spezialgraphen"):
        if not hasattr(result, "figure") or (hasattr(result, "graph") and result.graph is None):
            raise NotImplementedError(NO_FIGURE)
        return result.figure(dark=dark)
    if page == "zaehlkomplex":
        if a == "rec":
            ns = sorted(result.values)
            return dk.plot_steps(ns, [result.values[k] for k in ns], dark=dark, title="s(n) für die ersten Werte")
        if a in ("gf", "coins"):
            ks = sorted(result.poly)
            return dk.plot_steps(ks, [result.poly[k] for k in ks], dark=dark, title="Koeffizienten der erzeugenden Funktion")
    raise NotImplementedError(NO_FIGURE)


