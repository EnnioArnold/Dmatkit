#!/usr/bin/env python3
"""
Die Aufgaben der Übungsserien 1 bis 12 (DMATH-ALGO) — als Daten, mit Selbstkontrolle.

Jede Aufgabe ist ein Datensatz

    Exercise(id, week, title, task, call, expected, hint)

    id        »SW3.5a«: Serie 3, Aufgabe 5, Teilaufgabe a.  »SW3.B1« ist ein Beispiel aus der
              Vorlesung (Mitschrift), »LG2.c1« eine Aufgabe aus dem Lerngerüst (Serie 2, c, erster Term).
    task      der Aufgabentext, knapp und auf Deutsch
    call      eine Funktion ohne Argumente, die das Ergebnisobjekt (mit Rechenweg) liefert
    expected  maschinell prüfbare Erwartungen (Erwartung(...)). Die Soll-Werte stammen aus den
              Serien, aus der Mitschrift oder aus einer unabhängigen Rechnung (Python-Builtins,
              Brute-Force) — nie aus dem Ergebnis des Tools selbst.
    hint      ein Anstoss, keine Lösung

Benutzung

    from dmatkit.aufgaben.exercises import liste, aufgabe, loesen, pruefen, alle_pruefen

    liste(3)                  # was es in Serie 3 gibt
    aufgabe("SW3.5a")         # Aufgabentext und Hinweis (ohne Lösung)
    loesen("SW3.5a")          # Rechenweg mit Regelnamen
    pruefen("SW3.5a")         # stimmt das Ergebnis mit dem Soll überein?
    alle_pruefen()            # alle Aufgaben laufen lassen — alle müssen grün sein

Die Aufgaben zum Selbstprogrammieren (ohne Lösung) stehen in `dmatkit.aufgaben.uebung`.
"""

from __future__ import annotations

import difflib
import itertools
import math
import re
import struct
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable

import sympy as sp

from ..rechnen import algorithmen as ag
from ..rechnen import aussagenlogik as al
from ..rechnen import datentypen as dt
from ..rechnen import induktion as ind
from ..rechnen import kalkuel as ka
from ..rechnen import praedikate as pr
from ..rechnen import rekursion as rk
from ..rechnen import zaehlen as zl
from ..rechnen.render import Result, Step, Table, text_any

__all__ = ["Exercise", "Erwartung", "Bericht", "Gesamtbericht", "Sammlung", "EXERCISES",
           "aufgabe", "liste", "loesen", "pruefen", "alle_pruefen"]


# ==========================================================================
# Datenstrukturen
# ==========================================================================

@dataclass(frozen=True)
class Erwartung:
    """
    Eine maschinell prüfbare Erwartung.

    `lesen(ergebnis)` holt einen Wert aus dem Ergebnisobjekt, `soll` ist der erwartete Wert
    (aus der Serie oder unabhängig gerechnet), `quelle` sagt woher.
    """
    text: str
    lesen: Callable[[Any], Any]
    soll: Any
    quelle: str = ""

    def pruefen(self, ergebnis) -> tuple[bool, Any, str]:
        """(bestanden, ist, Fehlertext). Eine Ausnahme beim Lesen zählt als nicht bestanden."""
        try:
            ist = self.lesen(ergebnis)
        except Exception as exc:                     # noqa: BLE001 - jede Panne ist ein Befund
            return False, None, f"Wert nicht lesbar: {type(exc).__name__}: {exc}"
        return _gleich(ist, self.soll), ist, ""


def _gleich(ist, soll) -> bool:
    """Vergleich mit Sinn für Wahrheitswerte, Brüche, Gleitkommazahlen, Mengen und Listen."""
    if isinstance(soll, bool):
        return isinstance(ist, bool) and ist == soll
    if isinstance(ist, bool):                        # True ist nicht 1 (siehe tests_exercises)
        return False
    if isinstance(soll, float) or isinstance(ist, float):
        try:
            return math.isclose(float(ist), float(soll), rel_tol=1e-12, abs_tol=1e-12)
        except (TypeError, ValueError):
            return False
    if isinstance(soll, (list, tuple)) and isinstance(ist, (list, tuple)):
        return len(soll) == len(ist) and all(_gleich(a, b) for a, b in zip(ist, soll))
    if isinstance(soll, dict) and isinstance(ist, dict):
        return set(soll) == set(ist) and all(_gleich(ist[k], soll[k]) for k in soll)
    try:
        return bool(ist == soll)
    except Exception:                                # noqa: BLE001
        return False


def _zeige(wert) -> str:
    if isinstance(wert, (frozenset, set)):
        return "{" + ", ".join(sorted(map(str, wert))) + "}"
    text = text_any(wert) if not isinstance(wert, (list, tuple, dict)) else str(wert)
    return text if len(text) <= 120 else text[:117] + "…"


@dataclass
class Exercise:
    """Eine Aufgabe mit Aufgabentext, Rechenweg (`call`) und Soll-Werten (`expected`)."""
    id: str
    week: int
    title: str
    task: str
    call: Callable[[], Any]
    expected: tuple = ()
    hint: str = ""
    kind: str = "Serie"        # "Serie" | "Beispiel" | "Lerngerüst" | "optional"
    source: str = ""           # z. B. "Serie 3, Aufgabe 5a"

    def __repr__(self) -> str:
        lines = [f"{self.id} — {self.title}   [{self.kind}]", f"  {self.task}"]
        if self.source:
            lines.append(f"  Quelle: {self.source}")
        if self.hint:
            lines.append(f"  Hinweis: {self.hint}")
        return "\n".join(lines)

    def _repr_html_(self) -> str:
        import html
        out = (f"<div style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif\">"
               f"<p style='font-weight:600;margin:0'>{html.escape(self.id)} — {html.escape(self.title)}"
               f" <span style='color:#86868b;font-weight:400;font-size:12px'>[{html.escape(self.kind)}]</span></p>"
               f"<p style='color:#6e6e73;font-size:13px;margin:2px 0 6px'>{html.escape(self.task)}</p>")
        if self.source:
            out += f"<p style='color:#86868b;font-size:12px;margin:0'>Quelle: {html.escape(self.source)}</p>"
        if self.hint:
            out += f"<p style='color:#86868b;font-size:12px;margin:0'>Hinweis: {html.escape(self.hint)}</p>"
        return out + "</div>"

    # -- Lösen und Prüfen ---------------------------------------------------

    def loesen(self):
        """Das Ergebnisobjekt mit Rechenweg."""
        return self.call()

    def pruefen(self) -> "Bericht":
        """Rechnet die Aufgabe und vergleicht mit allen Erwartungen."""
        zeilen: list[tuple[bool, str, str]] = []
        try:
            res = self.call()
        except Exception as exc:                     # noqa: BLE001
            zeilen.append((False, "Aufgabe läuft", f"Ausnahme {type(exc).__name__}: {exc}"))
            return Bericht(self.id, self.title, zeilen)
        # Jede Aufgabe muss einen Rechenweg zeigen und lesbar ausgeben können.
        try:
            hat_weg = isinstance(res, Result) and len(res.steps) > 0
            ausgabe = repr(res)
            res._repr_html_()
            res.latex()
            zeilen.append((hat_weg and bool(ausgabe), "Rechenweg vorhanden und darstellbar",
                           "" if hat_weg else "das Ergebnis hat keine Schritte"))
        except Exception as exc:                     # noqa: BLE001
            zeilen.append((False, "Rechenweg vorhanden und darstellbar",
                           f"Darstellung scheitert: {type(exc).__name__}: {exc}"))
        for erw in self.expected:
            ok, ist, fehler = erw.pruefen(res)
            if ok:
                zeilen.append((True, erw.text, f"{_zeige(erw.soll)}" + (f"   ({erw.quelle})" if erw.quelle else "")))
            else:
                detail = fehler or f"erwartet {_zeige(erw.soll)}, erhalten {_zeige(ist)}"
                zeilen.append((False, erw.text, detail))
        return Bericht(self.id, self.title, zeilen)


class Bericht:
    """Ergebnis von `pruefen(id)`. `bool(bericht)` ist True, wenn alle Erwartungen stimmen."""

    def __init__(self, id: str, title: str, zeilen):
        self.id, self.title, self.zeilen = id, title, list(zeilen)

    @property
    def ok(self) -> bool:
        return all(z[0] for z in self.zeilen)

    def __bool__(self) -> bool:
        return self.ok

    @property
    def fehler(self) -> list[tuple[str, str]]:
        return [(z[1], z[2]) for z in self.zeilen if not z[0]]

    def __repr__(self) -> str:
        n_ok = sum(1 for z in self.zeilen if z[0])
        lines = [f"{self.id} — {self.title}: {n_ok} von {len(self.zeilen)} Prüfungen bestanden"]
        for ok, text, detail in self.zeilen:
            lines.append(f"  {'✓' if ok else '✗'} {text}" + (f" — {detail}" if detail else ""))
        return "\n".join(lines)

    def _repr_html_(self) -> str:
        import html
        rows = "".join(
            f"<tr><td style='color:{'#1f9d55' if ok else '#d93025'};font-weight:700'>{'✓' if ok else '✗'}</td>"
            f"<td style='padding:0 12px 0 6px'>{html.escape(text)}</td>"
            f"<td style='color:#6e6e73'>{html.escape(detail)}</td></tr>"
            for ok, text, detail in self.zeilen)
        return (f"<div style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-size:13px\">"
                f"<p style='font-weight:600;margin:0 0 6px'>{html.escape(self.id)} — {html.escape(self.title)}</p>"
                f"<table style='border-collapse:collapse'>{rows}</table></div>")


class Gesamtbericht:
    """Ergebnis von `alle_pruefen()`: alle Berichte und eine Zusammenfassung."""

    def __init__(self, berichte: list[Bericht]):
        self.berichte = berichte

    @property
    def gesamt(self) -> int:
        return len(self.berichte)

    @property
    def bestanden(self) -> int:
        return sum(1 for b in self.berichte if b.ok)

    @property
    def ok(self) -> bool:
        return self.gesamt > 0 and self.bestanden == self.gesamt

    @property
    def fehlgeschlagen(self) -> list[str]:
        return [b.id for b in self.berichte if not b.ok]

    def __bool__(self) -> bool:
        return self.ok

    def __repr__(self) -> str:
        wochen: dict[int, list[Bericht]] = {}
        for b in self.berichte:
            wochen.setdefault(EXERCISES[b.id].week, []).append(b)
        lines = [f"{self.bestanden} von {self.gesamt} Aufgaben stimmen mit dem Soll überein"]
        for w in sorted(wochen):
            bs = wochen[w]
            lines.append(f"  SW{w}: {sum(1 for b in bs if b.ok)} von {len(bs)}")
        for b in self.berichte:
            if not b.ok:
                lines.append("")
                lines.append(repr(b))
        if self.ok:
            lines.append("Alles grün.")
        return "\n".join(lines)

    def _repr_html_(self) -> str:
        import html
        return "<pre>" + html.escape(repr(self)) + "</pre>"


class Sammlung(Result):
    """
    Mehrere Teilrechnungen einer Aufgabe in einem Ergebnis.

    `teile` bildet Beschriftungen auf Ergebnisobjekte (oder einfache Werte) ab; der Rechenweg
    enthält die Schritte jeder Teilrechnung mit der Beschriftung davor.
    """

    def __init__(self, title: str, teile: dict, summary: str = "", highlights=None):
        super().__init__()
        self.title = title
        self.summary = summary
        self.teile = dict(teile)
        self.werte = {k: getattr(v, "value", v) for k, v in self.teile.items()}
        for label, teil in self.teile.items():
            if isinstance(teil, Result):
                for s in teil.steps:
                    self.steps.append(Step(f"{label}: {s.title}", s.detail, list(s.items), s.note,
                                           s.rule, s.table))
                if not teil.steps:
                    self.steps.append(Step(label, teil.summary))
            else:
                self.steps.append(Step(label, "", [("", teil)]))
        self.highlights = list(highlights) if highlights is not None else [
            (k, v) for k, v in self.werte.items()]

    def __getitem__(self, key):
        return self.teile[key]


# ==========================================================================
# Sammlung und Zugriff
# ==========================================================================

EXERCISES: dict[str, Exercise] = {}
_LOWER: dict[str, str] = {}


def _week_of(id: str) -> int:
    m = re.match(r"(?:SW|LG)(\d+)\.", id)
    if not m:
        raise ValueError(f"Aufgabenschlüssel {id!r} ohne Woche")
    return int(m.group(1))


def _ex(id: str, title: str, task: str, call, expected, hint: str = "", kind: str = "", source: str = ""):
    if id in EXERCISES:
        raise ValueError(f"Doppelter Aufgabenschlüssel {id}")
    if not kind:
        kind = "Lerngerüst" if id.startswith("LG") else ("Beispiel" if ".B" in id else "Serie")
    if not source and kind == "Beispiel":
        source = f"Beispiel aus der Vorlesung (SW{_week_of(id)})"
    ex = Exercise(id, _week_of(id), title, task, call, tuple(expected), hint, kind, source)
    EXERCISES[id] = ex
    _LOWER[id.lower()] = id


def E(text, lesen, soll, quelle=""):
    """Kurzform für `Erwartung`."""
    return Erwartung(text, lesen, soll, quelle)


class Liste(list):
    """Liste von Aufgabenschlüsseln, die sich als Tabelle anzeigt."""

    def __repr__(self) -> str:
        if not self:
            return "(keine Aufgaben)"
        w = max(len(k) for k in self)
        return "\n".join(f"{k:<{w}}  {EXERCISES[k].title}" for k in self)

    def _repr_html_(self) -> str:
        import html
        rows = "".join(
            f"<tr><td style='padding:1px 14px 1px 0;font-family:monospace;font-size:13px'>{html.escape(k)}</td>"
            f"<td style='font-size:13px'>{html.escape(EXERCISES[k].title)}</td>"
            f"<td style='font-size:12px;color:#86868b;padding-left:12px'>{html.escape(EXERCISES[k].kind)}</td></tr>"
            for k in self)
        return f"<table style='border-collapse:collapse'>{rows}</table>"


def _woche(week) -> int | None:
    if week is None:
        return None
    if isinstance(week, int) and not isinstance(week, bool):
        w = week
    else:
        m = re.fullmatch(r"\s*(?:SW|LG|S)?\s*(\d+)\s*", str(week), flags=re.I)
        if not m:
            raise KeyError(f"Unbekannte Woche {week!r}. Gemeint ist eine Zahl von 1 bis 12 oder »SW3«.")
        w = int(m.group(1))
    if w not in {e.week for e in EXERCISES.values()}:
        raise KeyError(f"Für Woche {week!r} gibt es keine Aufgaben. Vorhanden sind Wochen 1 bis 12.")
    return w


def liste(week=None, art: str | None = None) -> Liste:
    """
    Die Aufgabenschlüssel, optional einer Woche (`3` oder `"SW3"`) und einer Art
    (`"Serie"`, `"Beispiel"`, `"Lerngerüst"`, `"optional"`).

        liste(3)
        liste(art="Lerngerüst")
    """
    w = _woche(week)
    out = [k for k, e in EXERCISES.items()
           if (w is None or e.week == w) and (art is None or e.kind.lower() == art.lower())]
    return Liste(out)


def _schluessel(id: str) -> str:
    key = str(id).strip()
    low = key.lower().replace(" ", "")
    if low in _LOWER:
        return _LOWER[low]
    if re.fullmatch(r"\d+\.\w+", low) and ("sw" + low) in _LOWER:       # »3.5a« statt »SW3.5a«
        return _LOWER["sw" + low]
    kinder = [v for k, v in _LOWER.items() if k.startswith(low) and low]
    if kinder:
        raise KeyError(f"Unbekannte Aufgabe {id!r}. Gemeint: {', '.join(kinder[:8])}"
                       + (" …" if len(kinder) > 8 else ""))
    nah = difflib.get_close_matches(low, list(_LOWER), n=4, cutoff=0.6)
    if nah:
        raise KeyError(f"Unbekannte Aufgabe {id!r}. Gemeint: {', '.join(_LOWER[n] for n in nah)}")
    raise KeyError(f"Unbekannte Aufgabe {id!r}. `liste()` zeigt alle Schlüssel (Woche: SW1 bis SW12).")


def aufgabe(id: str) -> Exercise:
    """Aufgabentext und Hinweis (ohne Lösung). `aufgabe("SW3.5a")`."""
    return EXERCISES[_schluessel(id)]


def loesen(id: str):
    """Rechnet die Aufgabe und liefert das Ergebnisobjekt mit Rechenweg."""
    return aufgabe(id).loesen()


def pruefen(id: str) -> Bericht:
    """Rechnet die Aufgabe und vergleicht mit den Soll-Werten. `bool(...)` ist True, wenn alles stimmt."""
    return aufgabe(id).pruefen()


def alle_pruefen(week=None, art: str | None = None) -> Gesamtbericht:
    """
    Lässt alle Aufgaben (oder die einer Woche) laufen und fasst zusammen.
    `bool(...)` ist True, wenn alle Aufgaben mit dem Soll übereinstimmen.
    """
    return Gesamtbericht([EXERCISES[k].pruefen() for k in liste(week, art)])


# ==========================================================================
# Unabhängige Hilfsrechnungen für die Soll-Werte (reines Python, ohne dmatkit)
# ==========================================================================

def _imp(a, b):
    return (not a) or b


def _iff(a, b):
    return a == b


def _vektor(f, n):
    """Wahrheitsvektor einer Python-Funktion über bool-Argumenten, Reihenfolge 0…0 zuerst."""
    return [bool(f(*v)) for v in itertools.product([False, True], repeat=n)]


def _klasse(f, n):
    v = _vektor(f, n)
    return "Tautologie" if all(v) else "Kontradiktion" if not any(v) else "erfüllbar (kontingent)"


def _modelle(f, n):
    return sum(_vektor(f, n))


def _vec_dk(formel, namen):
    """Wahrheitsvektor einer dmatkit-Formel über den Namen (sortiert), 0…0 zuerst."""
    return [bool(formel.eval(dict(zip(namen, v)))) for v in itertools.product([False, True], repeat=len(namen))]


def _bits(x, bits):
    return "".join(f"{b:08b}" for b in struct.pack(">f" if bits == 32 else ">d", x))


def _zerlege(muster, bits):
    e = 8 if bits == 32 else 11
    return muster[0], muster[1:1 + e], muster[1 + e:]


def _wert_binaer(text):
    """Wert einer Binärzahl mit Komma und Periode, z. B. '0.1(10)' oder '11.0(01)' — als Fraction."""
    m = re.fullmatch(r"(\d*)\.?(\d*)(?:\((\d+)\))?", text)
    ganz, pre, per = m.group(1) or "0", m.group(2), m.group(3)
    wert = Fraction(int(ganz, 2))
    if pre:
        wert += Fraction(int(pre, 2), 2 ** len(pre))
    if per:
        wert += Fraction(int(per, 2), (2 ** len(per) - 1) * 2 ** len(pre))
    return wert


def _ist_prim(n):
    return n > 1 and all(n % d for d in range(2, math.isqrt(n) + 1))


def _knoten(text):
    """Zählt Knoten eines Terms aus seinem Text: Variablen und Junktoren (ohne Klammern)."""
    return len(re.findall(r"<->|<=>|->|=>|[A-Za-z]|[&|~^∧∨¬⊕⇒⇔]", text))


# Schrittzähler für Algorithmen, von Hand aus den Zählregeln der Vorlesung abgeleitet (Serie 5,
# Aufgabe 2: Zuweisung, Rechenoperation, Vergleich, return und jeder for-Durchlauf zählen je 1;
# Listenzugriff, len() und die Argumente von range() zählen nicht). Sie laufen unabhängig vom
# Interpreter in dmatkit.

def _schritte_dectobin(x):
    """3 Anfangsschritte + 7 je Durchlauf + 1 für return (Mitschrift)."""
    return 3 + 7 * x.bit_length() + 1 if x else 4


def _schritte_linear(liste_, element):
    s = 0
    for v in liste_:
        s += 2                                      # for-Durchlauf und Vergleich
        if v == element:
            return s + 1                            # return True
    return s + 1                                    # return False


def _schritte_selection(liste_, worst_bound=False):
    """Je i: for + minIndex = i + Tausch (3) = 5; je j: for + Vergleich = 2, plus 1 für minIndex = j."""
    a = list(liste_)
    n = len(a)
    s = 5 * n
    for i in range(n):
        mi = i
        for j in range(i + 1, n):
            s += 2
            if worst_bound:
                s += 1                              # Vorlesung: Zuweisung minIndex = j immer mitgezählt
            if a[j] < a[mi]:
                if not worst_bound:
                    s += 1
                mi = j
        a[i], a[mi] = a[mi], a[i]
    return s


def _schritte_insertion(liste_):
    """Je i: for + j = i = 2. Je Schleifentest: j > 0 (1), j-1 und Vergleich (2). Je Durchlauf
    des Rumpfs 7 (temp = ...: 1; die beiden Listenzuweisungen je 2; j = j-1: 2)."""
    a = list(liste_)
    s = 0
    for i in range(1, len(a)):
        s += 2
        j = i
        while True:
            s += 1                                  # j > 0
            if not j > 0:
                break
            s += 2                                  # j-1 und Liste[j] < Liste[j-1]
            if not a[j] < a[j - 1]:
                break
            s += 7
            a[j], a[j - 1] = a[j - 1], a[j]
            j -= 1
    return s


def _schritte_bubble(liste_):
    """Je i: for = 1. Je j: for, j+1, Vergleich = 3; Tausch 5 (temp: 1; zwei Listenzuweisungen je 2)."""
    a = list(liste_)
    n = len(a)
    s = n
    for i in range(n):
        for j in range(n - 1):
            s += 3
            if a[j] > a[j + 1]:
                s += 5
                a[j], a[j + 1] = a[j + 1], a[j]
    return s


def _schritte_binaer(liste_, element):
    """left = 0 (1), right = len-1 (2); je Durchlauf: Test 1, middle 3, ==: 1, >: 1, neue Grenze 2."""
    s = 3
    left, right = 0, len(liste_) - 1
    while True:
        s += 1                                      # left <= right
        if not left <= right:
            return s + 1                            # return False
        mitte = (left + right) // 2
        s += 3 + 1                                  # middle berechnen und zuweisen; ==
        if liste_[mitte] == element:
            return s + 1                            # return True
        s += 1 + 2                                  # > und Grenze (right = middle-1 / left = middle+1)
        if liste_[mitte] > element:
            right = mitte - 1
        else:
            left = mitte + 1


def _schritte_geschachtelt(n):
    """Lerngerüst Serie 5 (a), rot gefärbt: Zuweisungen, <, + und * (ohne return)."""
    s = 2                                           # anzahl = 0; i = 0
    i = 0
    while True:
        s += 1                                      # i < n
        if not i < n:
            break
        s += 1                                      # j = 0
        j = 0
        while True:
            s += 1                                  # j < i
            if not j < i:
                break
            s += 2 + 2 + 2                          # anzahl = anzahl + 1; anzahl = anzahl * 2; j = j + 1
            j += 1
        s += 2                                      # i = i + 1
        i += 1
    return s


# ==========================================================================
# Serie 1 — Elementare Datentypen
# ==========================================================================

_QUELLE1 = "Serie 1"

# -- Aufgabe 1: boolesche Ausdrücke --------------------------------------------
# Soll: Python wertet mit denselben Regeln aus (not vor and vor or, von links nach rechts).
_BOOL = {
    "a": ("False or True and False and True or False", False, "Serie 1, Aufgabe 1a (Mitschrift: False)"),
    "b": ("False and True or False and not True or False", False, "Serie 1, Aufgabe 1b (Mitschrift: False)"),
    "c": ("not False or not not True and False or not True", True, "Serie 1, Aufgabe 1c (aufbereitet: True)"),
    "d": ("not(not True or not(False and not True)) or False", False, "Serie 1, Aufgabe 1d (Mitschrift: False)"),
    "e": ("not((False or not True) or True) and not(False or True)", False, "Serie 1, Aufgabe 1e (aufbereitet: False)"),
}
_BOOL_PY = {
    "a": lambda: False or True and False and True or False,
    "b": lambda: False and True or False and not True or False,
    "c": lambda: not False or not not True and False or not True,
    "d": lambda: not (not True or not (False and not True)) or False,
    "e": lambda: not ((False or not True) or True) and not (False or True),
}
for _k, (_text, _soll, _q) in _BOOL.items():
    assert _BOOL_PY[_k]() is _soll
    _ex(f"SW1.1{_k}", f"Boolescher Ausdruck {_k})",
        f"Bestimmen Sie Schritt für Schritt den Wert von: {_text}",
        (lambda t=_text: dt.eval_bool(t)),
        [E("Wert", lambda r: r.value, _BOOL_PY[_k](), _q),
         E("letzte Zeile des Rechenwegs", lambda r: r.lines[-1], "T" if _soll else "F", "Rechenweg endet mit dem Wert")],
        "Zuerst not, dann and, am Schluss or; gleiche Operatoren von links nach rechts; Klammern zuerst.",
        source=f"Serie 1, Aufgabe 1{_k}")

# -- Aufgaben 2 bis 4: Zahlen in Binärdarstellung und Brüche ----------------------
_ex("SW1.2", "Binärdarstellung von 409", "Bestimmen Sie die Binärdarstellung von 409.",
    lambda: dt.to_binary(409),
    [E("Bits", lambda r: r.text, bin(409)[2:], "Python bin(409); Mitschrift: 110011001"),
     E("Bits laut Mitschrift", lambda r: r.text, "110011001", "Serie 1, Aufgabe 2"),
     E("Reste von unten nach oben (409 = 204·2 + 1, …)", lambda r: [row[2] for row in r.rows],
       [(409 >> k) & 1 for k in range((409).bit_length())], "unabhängig: Bit k von 409"),
     E("Gegenprobe 256 + 128 + 16 + 8 + 1", lambda r: int(r.text, 2), 256 + 128 + 16 + 8 + 1, "Mitschrift")],
    "Fortlaufend durch 2 teilen, die Reste von unten nach oben lesen.", source="Serie 1, Aufgabe 2")

_ex("SW1.3", "Bruch für 2.10(365)", "Bestimmen Sie einen Bruch, der 2.10365365… darstellt (Periode 365).",
    lambda: dt.repeating_to_fraction("2.10(365)"),
    [E("gekürzter Bruch", lambda r: r.value, Fraction(210365 - 210, 99900),
       "Mitschrift: 99900·x = 210365 − 210, gekürzt 42031/19980"),
     E("ungekürzt (Zähler, Nenner)", lambda r: r.unreduced, (210155, 99900), "Mitschrift"),
     E("Dezimalwert", lambda r: float(r.value), 2.10365365365365, "Gegenprobe als Dezimalzahl")],
    "Mit 10^5 und 10^2 multiplizieren, so dass beide dieselbe Periode haben, dann subtrahieren.",
    source="Serie 1, Aufgabe 3")

_ex("SW1.4", "Binärdarstellung von 1/6", "Bestimmen Sie die Binärdarstellung von 1/6.",
    lambda: dt.frac_to_binary("1/6"),
    [E("Binärbruch mit Periode", lambda r: r.text, "0.0(01)", "Mitschrift: 0.0‾01"),
     E("Wert der Darstellung (Vorkomma, Periode)", lambda r: _wert_binaer(r.text), Fraction(1, 6),
       "unabhängig: 2⁻³ + 2⁻⁵ + … = (1/8)/(1 − 1/4)")],
    "Fortlaufend mal 2 rechnen; der ganzzahlige Anteil ist das Bit. Wenn ein Rest wieder auftaucht, beginnt die Periode.",
    source="Serie 1, Aufgabe 4")

for _bits_n in (32, 64):
    _ex(f"SW1.5a{_bits_n}", f"0.00(10) als {_bits_n}-Bit-Fliesskommazahl",
        f"Bestimmen Sie die Darstellung der Binärzahl 0.00‾10 im {_bits_n}-Bit-Format.",
        (lambda b=_bits_n: dt.ieee754("0.00(10)", b, base=2)),
        [E("Vorzeichen", lambda r: r.sign, "0", "positiv"),
         E("Exponent-Feld", lambda r: r.exponent_bits,
           "01111100" if _bits_n == 32 else "01111111100",
           "Mitschrift: −3 + " + ("127 = 124" if _bits_n == 32 else "1023 = 1020")),
         E("Mantisse", lambda r: r.mantissa_bits,
           "01010101010101010101011" if _bits_n == 32 else "0101" * 13,
           "Mitschrift: 0101… auf " + ("23" if _bits_n == 32 else "52") + " Bit gerundet"),
         E("ganzes Bitmuster", lambda r: r.pattern, _bits(1 / 6, _bits_n), "unabhängig: struct.pack von 1/6")],
        "Normalisieren auf 1.0101… · 2^−3, dann Exponent + Bias.", source="Serie 1, Aufgabe 5a")
    _ex(f"SW1.5b{_bits_n}", f"35.2 als {_bits_n}-Bit-Fliesskommazahl",
        f"Bestimmen Sie die Darstellung der Dezimalzahl 35.2 im {_bits_n}-Bit-Format.",
        (lambda b=_bits_n: dt.ieee754("35.2", b)),
        [E("Vorzeichen", lambda r: r.sign, "0"),
         E("Exponent (35.2 = 1.000110011… · 2^5)", lambda r: r.exponent, 5, "von Hand: 35 = 100011₂ → 5 Stellen"),
         E("Exponent-Feld = 5 + Bias", lambda r: r.exponent_field, 5 + (127 if _bits_n == 32 else 1023)),
         E("ganzes Bitmuster", lambda r: r.pattern, _bits(35.2, _bits_n), "unabhängig: struct.pack von 35.2")],
        "35 = 100011₂, 0.2 = 0.0011… periodisch. Danach wie bei Aufgabe 5a.",
        source="Serie 1, Aufgabe 5b (in der Mitschrift noch offen: »zuhause machen«)")

# -- Aufgabe 6: Teilmengen -----------------------------------------------------------
_ex("SW1.6", "Alle Teilmengen von {a, b, c, d}", "Bestimmen Sie alle Teilmengen der Menge {a, b, c, d}.",
    lambda: dt.power_set("{a,b,c,d}"),
    [E("Anzahl 2⁴", lambda r: r.count, 2 ** 4, "Mitschrift: 16 Stück"),
     E("alle Teilmengen", lambda r: set(r.subsets),
       {frozenset(c) for k in range(5) for c in itertools.combinations("abcd", k)}, "unabhängig: itertools.combinations"),
     E("enthält ∅ und die Menge selbst", lambda r: frozenset() in r.subsets and frozenset("abcd") in r.subsets, True)],
    "Jedes Element ist drin oder nicht: 0000 bis 1111.", source="Serie 1, Aufgabe 6 (in der Mitschrift offen)")

# -- Aufgabe 7 (optional) ---------------------------------------------------------------
_ex("SW1.7a", "Kommazahl zu Bruch (optional)", "Bruchdarstellung einer rationalen Kommazahl: 3.1(6).",
    lambda: dt.repeating_to_fraction("3.1(6)"),
    [E("Bruch", lambda r: r.value, Fraction(316 - 31, 90), "unabhängig: (316 − 31)/90 = 19/6")],
    "Siehe Aufgabe 3. Selbst programmieren: `uebung.pruefe_dezimal_zu_bruch`.", kind="optional",
    source="Serie 1, Aufgabe 7a")
_ex("SW1.7b", "Rationale Zahl zu Binärstring (optional)", "Binärdarstellung als Zeichenkette für 5/6.",
    lambda: dt.frac_to_binary("5/6"),
    [E("Wert der Darstellung", lambda r: _wert_binaer(r.text), Fraction(5, 6), "unabhängig: Periode zurückrechnen"),
     E("Periode gefunden", lambda r: "(" in r.text, True)],
    "Selbst programmieren: `uebung.pruefe_binaer_nachkomma`.", kind="optional", source="Serie 1, Aufgabe 7b")
_ex("SW1.7c", "Quadratwurzel in Binärdarstellung (optional)", "√2 in Binärdarstellung auf 10 Stellen nach dem Komma.",
    lambda: dt.sqrt_binary(2, 10),
    [E("Binärstellen", lambda r: r.text,
       bin(math.isqrt(2 * 4 ** 10) >> 10)[2:] + "." + format(math.isqrt(2 * 4 ** 10) & 1023, "010b"),
       "unabhängig: ganzzahlige Wurzel von 2·4¹⁰")],
    "Mit 4^n multiplizieren, ganzzahlige Wurzel ziehen, durch 2^n teilen.", kind="optional",
    source="Serie 1, Aufgabe 7c")

# -- Beispiele aus der Vorlesung (Mitschrift) ---------------------------------------------
_ex("SW1.B1", "Binärdarstellung von 25", "Bestimmen Sie die Binärdarstellung von 25 (Stellenwerttabelle und Division).",
    lambda: dt.to_binary(25),
    [E("Bits", lambda r: r.text, "11001", "Mitschrift"),
     E("Stellenwerte 16 8 4 2 1", lambda r: r.weights, [16, 8, 4, 2, 1], "Mitschrift"),
     E("Gegenprobe", lambda r: int(r.text, 2), 25)], "25 = 12·2 + 1, 12 = 6·2 + 0, …")
_ex("SW1.B2", "14.2(51) als Bruch", "Bestimmen Sie den Bruch von 14.2515151…",
    lambda: dt.repeating_to_fraction("14.2(51)"),
    [E("ungekürzt 14109/990", lambda r: r.unreduced, (14109, 990), "Mitschrift"),
     E("gekürzt", lambda r: r.value, Fraction(14109, 990))], "1000x und 10x subtrahieren.")
_ex("SW1.B3", "14.05 als Bruch", "Bestimmen Sie den Bruch von 14.05 (ohne Periode).",
    lambda: dt.repeating_to_fraction("14.05"),
    [E("ungekürzt 1405/100", lambda r: r.unreduced, (1405, 100), "Mitschrift"),
     E("gekürzt", lambda r: r.value, Fraction(1405, 100))], "Ohne Periode: Kommastellen als Zehnerpotenz im Nenner.")
_ex("SW1.B4", "0.625 binär", "Bestimmen Sie die Binärdarstellung von 0.625.",
    lambda: dt.frac_to_binary("0.625"),
    [E("Bits von oben nach unten", lambda r: r.text, "0.101", "Mitschrift"),
     E("Wert", lambda r: _wert_binaer(r.text), Fraction(5, 8))], "Mal 2, ganzzahligen Anteil ablesen, bis Rest 0.")
_ex("SW1.B5", "0.3 binär (periodisch)", "Bestimmen Sie die Binärdarstellung von 0.3.",
    lambda: dt.frac_to_binary("0.3"),
    [E("Binärbruch mit Periode", lambda r: r.text, "0.0(1001)", "Mitschrift: (0.3)₂ = 0.0‾1001"),
     E("Wert", lambda r: _wert_binaer(r.text), Fraction(3, 10))],
    "Der Rest 0.6 taucht wieder auf: die Rechnung stoppt nie, die Periode ist ablesbar.")
_ex("SW1.B6", "0.7 + 0.1 == 0.9 − 0.1", "Was liefert der Vergleich in Python — und warum?",
    lambda: dt.float_compare("0.7 + 0.1 == 0.9 - 0.1"),
    [E("Python-Vergleich", lambda r: r.python_equal, 0.7 + 0.1 == 0.9 - 0.1, "Python selbst (Serie: False)"),
     E("exakt gerechnet gleich", lambda r: r.exact_equal, True, "4/5 = 4/5")],
    "Nie Floats mit == vergleichen.")
_MENGEN = {
    "a": ("Durchschnitt", "{a,b,c}", "∩", "{b,c,d}", set("abc") & set("bcd")),
    "b": ("Vereinigung", "{a,b,c}", "∪", "{b,c,d}", set("abc") | set("bcd")),
    "c": ("Differenz", "{a,b,c}", "\\", "{b,c,d}", set("abc") - set("bcd")),
    "d": ("Durchschnitt zweier fremder Mengen", "{a,b}", "∩", "{c,d}", set("ab") & set("cd")),
}
for _k, (_name, _l, _op, _r, _soll) in _MENGEN.items():
    _ex(f"SW1.B7{_k}", f"Menge: {_name}", f"Berechnen Sie {_l} {_op} {_r}.",
        (lambda l=_l, o=_op, r=_r: dt.set_op(l, o, r)),
        [E("Ergebnis", lambda r: r.result, frozenset(_soll), "Mitschrift; unabhängig mit Python-Mengen")],
        "Relation gibt wahr/falsch, Operation gibt ein neues Objekt.")
_ex("SW1.B7e", "Komplement", "Grundmenge {a,b,c,d,e}: Was ist das Komplement von {a,b}?",
    lambda: dt.set_op("{a,b}", "komplement", universe="{a,b,c,d,e}"),
    [E("Komplement", lambda r: r.result, frozenset(set("abcde") - set("ab")), "Mitschrift: cde")],
    "Alles aus der Grundmenge, was nicht in der Teilmenge ist.")
_ex("SW1.B7f", "Teilmenge oder Element", "Ist b ∈ {a,b,c}? Ist {b} ⊂ {a,b,c}? Ist {a,d} ⊂ {a,b,c}?",
    lambda: Sammlung("Element- und Teilmengenrelationen", {
        "b ∈ {a,b,c}": dt.set_relation("b", "∈", "{a,b,c}"),
        "{b} ⊂ {a,b,c}": dt.set_relation("{b}", "⊂", "{a,b,c}"),
        "{a,d} ⊂ {a,b,c}": dt.set_relation("{a,d}", "⊂", "{a,b,c}")}),
    [E("b ∈ {a,b,c}", lambda r: r.werte["b ∈ {a,b,c}"], "b" in {"a", "b", "c"}),
     E("{b} ⊂ {a,b,c}", lambda r: r.werte["{b} ⊂ {a,b,c}"], {"b"} <= {"a", "b", "c"}),
     E("{a,d} ⊂ {a,b,c}", lambda r: r.werte["{a,d} ⊂ {a,b,c}"], {"a", "d"} <= {"a", "b", "c"})],
    "∈ vergleicht ein Objekt mit einer Menge, ⊂ vergleicht zwei Mengen.")
_ex("SW1.B7g", "Partition", "Zerlegen {a,b} und {c,d,e} die Menge {a,b,c,d,e} in eine Partition?",
    lambda: dt.is_partition(["{a,b}", "{c,d,e}"], "{a,b,c,d,e}"),
    [E("Partition", lambda r: r.value,
       {"a", "b"}.isdisjoint({"c", "d", "e"}) and {"a", "b"} | {"c", "d", "e"} == set("abcde"))],
    "Fremde, nicht leere Teile, die zusammen die Grundmenge ergeben.")
_ex("SW1.B8", "Listenindex", "a = (5, 3, 8, 8, 1): Was ist a₂ = a[2] (Index ab 1)?",
    lambda: dt.list_index([5, 3, 8, 8, 1], 2),
    [E("a₂", lambda r: r.value, [5, 3, 8, 8, 1][2 - 1], "Mitschrift: 3 (Mathematik zählt ab 1, Python ab 0)")],
    "Index-Falle: Mathematiker zählen ab 1, Informatiker ab 0.")
_LISTEN = {
    "a": ("(1, 3, −1, 0, 1.5) + (1, 2, 2, 1, 0.5)", "[1, 3, -1, 0, 1.5] + [1, 2, 2, 1, 0.5]",
          [x + y for x, y in zip([1, 3, -1, 0, 1.5], [1, 2, 2, 1, 0.5])]),
    "b": ("(True, True, False) and (False, True, False)", "[True, True, False] and [False, True, False]",
          [x and y for x, y in zip([True, True, False], [False, True, False])]),
    "c": ("3 · (2, 5, 4, −2)", "3 * [2, 5, 4, -2]", [3 * x for x in [2, 5, 4, -2]]),
    "d": ("3 − (0, 1, 2, 3, 2, 1, 0)", "3 - [0, 1, 2, 3, 2, 1, 0]", [3 - x for x in [0, 1, 2, 3, 2, 1, 0]]),
    "e": ("not (True, False, False, True, False)", "not [True, False, False, True, False]",
          [not x for x in [True, False, False, True, False]]),
}
for _k, (_math, _code, _soll) in _LISTEN.items():
    _ex(f"SW1.B9{_k}", f"Listen komponentenweise ({_k})", f"Berechnen Sie {_math}.",
        (lambda c=_code: dt.broadcast_calc(c)),
        [E("Ergebnis", lambda r: r.value, _soll, "unabhängig: Python-Listenausdruck")],
        "Gleich lange Listen komponentenweise; einzelne Werte zuerst zur Liste aufblasen (Broadcasting).")
_ex("SW1.B10", "Matrixindex und Dimension", "A = (5 3 8 8 1 / 1 0 0 9 7): Was ist a₂₄, und welche Dimension hat A?",
    lambda: Sammlung("Matrix A", {
        "a₂₄": dt.matrix_index([[5, 3, 8, 8, 1], [1, 0, 0, 9, 7]], 2, 4),
        "Dimension": dt.matrix_dim([[5, 3, 8, 8, 1], [1, 0, 0, 9, 7]])}),
    [E("a₂₄", lambda r: r.werte["a₂₄"], [[5, 3, 8, 8, 1], [1, 0, 0, 9, 7]][1][3], "Serie: 9"),
     E("Dimension m × n", lambda r: tuple(r.werte["Dimension"]), (2, 5), "Mitschrift: 2×5, also 10 Elemente")],
    "Zeile zuerst, dann Spalte; links in m × n steht die Höhe.")
_ex("SW1.B11a", "Matrizen komponentenweise", "Berechnen Sie (1 2 / 3 4 / 7 5) + (0 4 / 1 1 / 5 2).",
    lambda: dt.broadcast_calc("[[1,2],[3,4],[7,5]] + [[0,4],[1,1],[5,2]]"),
    [E("Ergebnis", lambda r: r.value,
       [[x + y for x, y in zip(ra, rb)] for ra, rb in zip([[1, 2], [3, 4], [7, 5]], [[0, 4], [1, 1], [5, 2]])])],
    "Gleiche Dimension: Eintrag für Eintrag.")
_ex("SW1.B11b", "Wahrheitswert-Matrizen", "Berechnen Sie (F T / F T) or (T F / F T).",
    lambda: dt.broadcast_calc("[[False,True],[False,True]] or [[True,False],[False,True]]"),
    [E("Ergebnis", lambda r: r.value,
       [[x or y for x, y in zip(ra, rb)] for ra, rb in zip([[False, True], [False, True]], [[True, False], [False, True]])])],
    "or komponentenweise.")
_A3 = [[1, 2, 1, 1], [3, 4, 2, 2], [3, 5, 1, 1]]
_B3 = [[1, 2, 3, 2], [1, 5, 3, 3], [1, 2, 2, 5]]
_ex("SW1.B11c", "Broadcasting mit Matrizen", "Berechnen Sie 2 + A − (1;2;3) + (0 1 1 2)·B mit A, B wie in der Serie.",
    lambda: dt.broadcast_calc("2 + A - [[1],[2],[3]] + [[0,1,1,2]] * B", A=_A3, B=_B3),
    [E("Ergebnis (3×4)", lambda r: r.value,
       [[2 + _A3[i][j] - (i + 1) + [0, 1, 1, 2][j] * _B3[i][j] for j in range(4)] for i in range(3)],
       "unabhängig: Doppelschleife")],
    "Einzelwert, Spalte und Zeile werden auf 3×4 aufgeblasen, dann komponentenweise rechnen.")
def _dec_to_bin_serie(x):
    """Die Funktion decToBin aus der Serie, wörtlich in Python."""
    y = ""
    temp = x
    while temp != 0:
        if temp % 2 == 0:
            y = "0" + y
        else:
            y = "1" + y
        temp = temp // 2
    return y


_ex("SW1.B12", "decToBin(25)", "Was liefert der Algorithmus decToBin für x = 25?",
    lambda: Sammlung("decToBin", {"decToBin(25)": dt.to_binary(25)}, "Division durch 2, Reste von vorn anhängen."),
    [E("Ergebnis", lambda r: r.teile["decToBin(25)"].text, _dec_to_bin_serie(25), "Funktion der Serie, wörtlich ausgeführt"),
     E("bin(25)", lambda r: r.teile["decToBin(25)"].text, bin(25)[2:])],
    "Pro Durchlauf: Rest ablesen, durch 2 teilen.")
_ex("SW1.B13", "// und %", "Berechnen Sie 10 // 3, 10 % 3, 10 % 7 und 10 % 5.",
    lambda: Sammlung("Ganzzahldivision und Rest", {
        "10 // 3": dt.int_op(10, "//", 3), "10 % 3": dt.int_op(10, "%", 3),
        "10 % 7": dt.int_op(10, "%", 7), "10 % 5": dt.int_op(10, "%", 5)}),
    [E("10 // 3", lambda r: r.werte["10 // 3"], 10 // 3, "Mitschrift: 3"),
     E("10 % 3", lambda r: r.werte["10 % 3"], 10 % 3, "Mitschrift: 1, weil 3·3 + 1 = 10"),
     E("10 % 7", lambda r: r.werte["10 % 7"], 10 % 7, "Mitschrift: 3, weil 1·7 + 3 = 10"),
     E("10 % 5", lambda r: r.werte["10 % 5"], 10 % 5, "Mitschrift: 0, weil 2·5 + 0 = 10")],
    "a = q·b + r mit 0 ≤ r < b.")
_ex("SW1.B14", "Ist das eine Funktion?", "Ordnet f: {1,2,3} → {a,b} mit 1↦a, 2↦b, 3↦a jedem Element genau ein Element zu?",
    lambda: dt.check_function({1, 2, 3}, {"a", "b"}, {1: "a", 2: "b", 3: "a"}),
    [E("ist Funktion", lambda r: r.is_function, True, "jedes x hat genau ein Bild"),
     E("surjektiv", lambda r: r.surjective, set({1: "a", 2: "b", 3: "a"}.values()) == {"a", "b"}, "Bildmenge {a, b} = Wertebereich"),
     E("injektiv", lambda r: r.injective, len(set({1: "a", 2: "b", 3: "a"}.values())) == 3, "3 Elemente, aber nur 2 Bilder")],
    "Definition 7: jedem Element in D genau ein Element in W.")

# -- Lerngerüst Serie 1 -----------------------------------------------------------------------
_LG1A = {
    "a1": ("not True or not (not False and True)", lambda: not True or not (not False and True)),
    "a2": ("False and True or False or not True and not False",
           lambda: False and True or False or not True and not False),
}
for _k, (_text, _py) in _LG1A.items():
    _ex(f"LG1.{_k}", f"Boolescher Ausdruck ({_k})", f"Bestimmen Sie Schritt für Schritt den Wert von: {_text}",
        (lambda t=_text: dt.eval_bool(t)),
        [E("Wert", lambda r: r.value, _py(), "unabhängig: Python")],
        "not vor and vor or.", source="Lerngerüst Serie 1 (a)")
for _n in (123, 741):
    _ex(f"LG1.b{1 if _n == 123 else 2}", f"Binärdarstellung von {_n}", f"Bestimmen Sie die Binärdarstellung von {_n}.",
        (lambda n=_n: dt.to_binary(n)),
        [E("Bits", lambda r: r.text, bin(_n)[2:], "Python bin()")],
        "Fortlaufend durch 2 teilen.", source="Lerngerüst Serie 1 (b)")
_ex("LG1.c1", "Bruch für 20.1(445)", "Bestimmen Sie einen Bruch, der 20.1445445… darstellt.",
    lambda: dt.repeating_to_fraction("20.1(445)"),
    [E("Bruch", lambda r: r.value, Fraction(201445 - 201, 9990), "unabhängig: (201445 − 201)/9990")],
    "Wie Serie 1, Aufgabe 3.", source="Lerngerüst Serie 1 (c)")
_ex("LG1.c2", "Bruch für 0.173(15)", "Bestimmen Sie einen Bruch, der 0.17315151… darstellt.",
    lambda: dt.repeating_to_fraction("0.173(15)"),
    [E("Bruch", lambda r: r.value, Fraction(17315 - 173, 99000), "unabhängig: (17315 − 173)/99000")],
    "Wie Serie 1, Aufgabe 3.", source="Lerngerüst Serie 1 (c)")
_ex("LG1.d", "Binärdarstellung von 0.1", "Bestimmen Sie die Binärdarstellung von 0.1.",
    lambda: dt.frac_to_binary("0.1"),
    [E("Binärbruch mit Periode", lambda r: r.text, "0.0(0011)", "von Hand: 0.1·2 = 0 + 0.2, …, Rest 0.2 kehrt wieder"),
     E("Wert", lambda r: _wert_binaer(r.text), Fraction(1, 10))],
    "Wie 0.3 in der Vorlesung.", source="Lerngerüst Serie 1 (d)")
_ex("LG1.e", "0.0(110) als 32-Bit-Zahl", "Geben Sie die Binärzahl 0.0110110… als Fliesskommazahl im 32-Bit-Format an.",
    lambda: dt.ieee754("0.0(110)", 32, base=2),
    [E("Wert der Binärzahl", lambda r: r.exact, Fraction(3, 7), "unabhängig: 0.0(110)₂ = 6/14"),
     E("ganzes Bitmuster", lambda r: r.pattern, _bits(3 / 7, 32), "unabhängig: struct.pack von 3/7")],
    "Normalisieren: 1.10110… · 2^−2.", source="Lerngerüst Serie 1 (e)")
_ex("LG1.f", "Broadcasting", "Berechnen Sie (1 1 2 2 / 2 2 0 0) + 1 − (2 ; 1) mit Broadcasting.",
    lambda: dt.broadcast_calc("[[1,1,2,2],[2,2,0,0]] + 1 - [[2],[1]]"),
    [E("Ergebnis", lambda r: r.value,
       [[x + 1 - s for x in row] for row, s in zip([[1, 1, 2, 2], [2, 2, 0, 0]], [2, 1])], "unabhängig: Schleife")],
    "Die Spalte (2;1) wird auf alle vier Spalten ausgedehnt.", source="Lerngerüst Serie 1 (f)")


# ==========================================================================
# Serie 2 — Aussagenlogik
# ==========================================================================

def _modelle_liste(f, namen):
    """Alle erfüllenden Belegungen einer Python-Funktion (Reihenfolge 0…0 zuerst), als Dicts."""
    return [dict(zip(namen, v)) for v in itertools.product([False, True], repeat=len(namen)) if f(*v)]


def _tabelle_ref(spalten, n):
    """Zeilen einer Wahrheitstabelle (0/1 als Text) aus Python-Funktionen, 0…0 zuerst oder 1…1 zuerst."""
    return [[str(int(x)) for x in v] + [str(int(bool(s(*v)))) for s in spalten]
            for v in itertools.product([False, True], repeat=n)]


# -- Aufgabe 1: Syntaxbäume ---------------------------------------------------------------------
_SB1A = "((A -> B) & (~B)) <-> (~A)"
_ex("SW2.1a", "Syntaxbaum von ((A ⇒ B) ∧ ¬B) ⇔ ¬A", "Zeichnen Sie den Syntaxbaum des Terms ((A ⇒ B) ∧ (¬B)) ⇔ (¬A).",
    lambda: al.syntax_tree(_SB1A),
    [E("Wurzel", lambda r: r.root.label, "↔", "oberster Junktor ist ⇔"),
     E("Anzahl Knoten", lambda r: r.size, _knoten(_SB1A), "unabhängig: Variablen und Junktoren zählen"),
     E("Ebenen (Tiefe)", lambda r: r.depth, 4, "von Hand: ⇔ / ∧ ¬ / ⇒ ¬ A / A B B"),
     E("Blätter von links nach rechts", lambda r: r.leaves, re.findall(r"[A-Z]", _SB1A), "unabhängig"),
     E("Signatur", lambda r: r.signature, ["A", "B"]),
     E("Wahrheitswerte im Baum",
       lambda r: [r.evaluate(A=a, B=b) for a, b in itertools.product([False, True], repeat=2)],
       _vektor(lambda A, B: _iff(_imp(A, B) and not B, not A), 2), "unabhängig: Python")],
    "Von oben nach unten: der Junktor, der zuletzt ausgewertet wird, ist die Wurzel.",
    source="Serie 2, Aufgabe 1a")
_SB1B = "((P | Q) -> R) <-> ((P -> R) & (Q -> R))"
_ex("SW2.1b", "Syntaxbaum von ((P ∨ Q) ⇒ R) ⇔ ((P ⇒ R) ∧ (Q ⇒ R))", "Zeichnen Sie den Syntaxbaum des Terms.",
    lambda: al.syntax_tree(_SB1B),
    [E("Wurzel", lambda r: r.root.label, "↔"),
     E("Anzahl Knoten", lambda r: r.size, _knoten(_SB1B), "unabhängig"),
     E("Ebenen (Tiefe)", lambda r: r.depth, 4, "von Hand: ⇔ / ⇒ ∧ / ∨ R ⇒ ⇒ / P Q P R Q R"),
     E("Signatur", lambda r: r.signature, ["P", "Q", "R"]),
     E("allgemeingültig (alle 8 Interpretationen wahr)",
       lambda r: all(r.evaluate(P=p, Q=q, R=rr) for p, q, rr in itertools.product([False, True], repeat=3)),
       all(_vektor(lambda P, Q, R: _iff(_imp(P or Q, R), _imp(P, R) and _imp(Q, R)), 3)), "unabhängig: Python")],
    "Zuerst die Wurzel bestimmen, dann die Teilbäume links und rechts.",
    source="Serie 2, Aufgabe 1b (in der Mitschrift offen)")

# -- Aufgabe 2: Spezifikation ---------------------------------------------------------------------
_SPEC = {"A1": "~L -> Q", "A2": "~L -> B", "A3": "~L <-> N", "A4": "~Q -> B", "A5": "~B"}


def _spec(L, Q, B, N):
    return (_imp(not L, Q) and _imp(not L, B) and _iff(not L, N) and _imp(not Q, B) and not B)


_ex("SW2.2", "Ist die Spezifikation konsistent?",
    "A1: ¬L ⇒ Q; A2: ¬L ⇒ B; A3: ¬L ⇔ N; A4: ¬Q ⇒ B; A5: ¬B. Gibt es eine Interpretation, die alle fünf wahr macht?",
    lambda: al.check_consistency(_SPEC),
    [E("konsistent", lambda r: r.consistent, True, "Mitschrift: Erfüllbarkeit = Konsistenz"),
     E("einzige erfüllende Interpretation", lambda r: sorted(sorted(m.items()) for m in r.models),
       sorted(sorted(m.items()) for m in _modelle_liste(lambda B, L, N, Q: _spec(L, Q, B, N), ["B", "L", "N", "Q"])),
       "unabhängig: alle 16 Interpretationen in Python"),
     E("16 Zeilen in der Tabelle", lambda r: len(r.rows), 2 ** 4)],
    "Wahrheitstabelle über L, Q, B, N; eine Zeile mit lauter Einsen genügt.", source="Serie 2, Aufgabe 2")

# -- Aufgabe 3: erfüllbar, allgemeingültig, unerfüllbar ----------------------------------------------
_f3a = lambda A, B: (A and B) and ((not A) or (not B))
_f3b = lambda P, Q, R: _imp(_imp(P or Q, R), _imp(P, R) or _imp(Q, R))
_ex("SW2.3a", "Klassifizieren: (A ∧ B) ∧ (¬A ∨ ¬B)", "Ist der Term erfüllbar, allgemeingültig oder unerfüllbar?",
    lambda: al.classify("(A & B) & (~A | ~B)"),
    [E("Klasse", lambda r: r.classification, _klasse(_f3a, 2), "unabhängig: Python-Tabelle"),
     E("Anzahl erfüllender Zeilen", lambda r: len(r.models), _modelle(_f3a, 2))],
    "Wahrheitstabelle Schritt für Schritt.", source="Serie 2, Aufgabe 3a")
_ex("SW2.3b", "Klassifizieren: ((P ∨ Q) ⇒ R) ⇒ ((P ⇒ R) ∨ (Q ⇒ R))", "Ist der Term erfüllbar, allgemeingültig oder unerfüllbar?",
    lambda: al.classify("((P | Q) -> R) -> ((P -> R) | (Q -> R))"),
    [E("Klasse", lambda r: r.classification, _klasse(_f3b, 3), "unabhängig: Python-Tabelle"),
     E("Anzahl erfüllender Zeilen", lambda r: len(r.models), _modelle(_f3b, 3))],
    "Wahrheitstabelle Schritt für Schritt.", source="Serie 2, Aufgabe 3b (in der Mitschrift »lösen«)")


def _gegenbeispiele(f, g, namen):
    return sorted(tuple(sorted(d.items())) for d in
                  [dict(zip(namen, v)) for v in itertools.product([False, True], repeat=len(namen))
                   if bool(f(*v)) != bool(g(*v))])


_f4a1 = lambda P, Q, R: _imp(P, Q or R)
_f4a2 = lambda P, Q, R: Q or ((not P) or R)
_f4b2 = lambda P, Q, R: _imp(Q and not R, P)
_ex("SW2.4a", "Äquivalenz: P ⇒ (Q ∨ R) und Q ∨ (¬P ∨ R)", "Sind die beiden Terme äquivalent?",
    lambda: al.check_equivalence("P -> (Q | R)", "Q | (~P | R)"),
    [E("äquivalent", lambda r: r.equivalent, not _gegenbeispiele(_f4a1, _f4a2, "PQR"), "unabhängig: Python-Tabelle"),
     E("keine Gegenbeispiele", lambda r: len(r.counterexamples), 0)],
    "Zeile für Zeile beide Terme auswerten und vergleichen.", source="Serie 2, Aufgabe 4a")
_ex("SW2.4b", "Äquivalenz: P ⇒ (Q ∨ R) und (Q ∧ ¬R) ⇒ P", "Sind die beiden Terme äquivalent?",
    lambda: al.check_equivalence("P -> (Q | R)", "(Q & ~R) -> P"),
    [E("äquivalent", lambda r: r.equivalent, not _gegenbeispiele(_f4a1, _f4b2, "PQR"), "unabhängig: Python-Tabelle"),
     E("Gegenbeispiele", lambda r: sorted(tuple(sorted(d.items())) for d in r.counterexamples),
       _gegenbeispiele(_f4a1, _f4b2, "PQR"), "P=0,Q=1,R=0 und P=1,Q=0,R=0")],
    "Eine einzige Zeile mit verschiedenen Werten genügt für »nicht äquivalent«.",
    source="Serie 2, Aufgabe 4b")

# -- Aufgabe 5: Grösse der Wahrheitstabelle ---------------------------------------------------------
_ex("SW2.5", "Zeilen bei 50 atomaren Aussagen", "Wie viele Zeilen hat die Wahrheitstabelle bei 50 atomaren Aussagen?",
    lambda: al.table_size(50),
    [E("Zeilen", lambda r: r.rows, 1 << 50, "Mitschrift: 2^50 Zeilen = 1 125 899 906 842 624")],
    "Jede Aussage kann wahr oder falsch sein: 2·2·…·2.", source="Serie 2, Aufgabe 5")

# -- Aufgabe 6: Rechengesetze bestätigen --------------------------------------------------------------
_GESETZE = {   # Name -> Python-Funktionen (a, b, c) -> (links, rechts)
    "Doppelnegation": [lambda a, b, c: (not (not a), a)],
    "Idempotenz": [lambda a, b, c: (a or a, a), lambda a, b, c: (a and a, a)],
    "Dominanz": [lambda a, b, c: (a or True, True), lambda a, b, c: (a and False, False)],
    "Identität": [lambda a, b, c: (a or False, a), lambda a, b, c: (a and True, a)],
    "Invers": [lambda a, b, c: (a or not a, True), lambda a, b, c: (a and not a, False)],
    "Kommutativität": [lambda a, b, c: (a or b, b or a), lambda a, b, c: (a and b, b and a)],
    "Absorption": [lambda a, b, c: (a or (a and b), a), lambda a, b, c: (a and (a or b), a)],
    "Assoziativität": [lambda a, b, c: ((a or b) or c, a or (b or c)),
                       lambda a, b, c: ((a and b) and c, a and (b and c))],
    "Distributivität": [lambda a, b, c: (a or (b and c), (a or b) and (a or c)),
                        lambda a, b, c: (a and (b or c), (a and b) or (a and c))],
    "De Morgan": [lambda a, b, c: (not (a or b), (not a) and (not b)),
                  lambda a, b, c: (not (a and b), (not a) or (not b))],
}


def _gesetz_gilt(name):
    return all(l == r for fn in _GESETZE[name] for l, r in (fn(*v) for v in itertools.product([False, True], repeat=3)))


def _gesetze_teile():
    teile = {}
    for name in _GESETZE:
        for i, res in enumerate(al.verify_law(name), 1):
            teile[f"{name} ({i})"] = res
    return teile


_ex("SW2.6", "Rechengesetze mit Wahrheitstabellen bestätigen",
    "Bestätigen Sie ein paar der Gesetze (Doppelnegation, Idempotenz, Dominanz, Identität, Invers, Kommutativität, "
    "Absorption, Assoziativität, Distributivität, De Morgan) Schritt für Schritt mit einer Wahrheitstabelle.",
    lambda: Sammlung("Rechengesetze bestätigt", _gesetze_teile(),
                     highlights=[("Gesetze", ", ".join(_GESETZE))]),
    [E("alle Gesetze als äquivalent erkannt", lambda r: all(t.equivalent for t in r.teile.values()), True),
     E("jedes Gesetz gilt (Python-Brute-Force)",
       lambda r: all(_gesetz_gilt(k.split(" (")[0]) for k in r.teile), True, "unabhängig: Python-Tabelle"),
     E("Anzahl Gesetze", lambda r: len({k.split(" (")[0] for k in r.teile}), len(_GESETZE))],
    "Beide Seiten in einer Tabelle auswerten; die letzten Spalten müssen gleich sein.",
    source="Serie 2, Aufgabe 6")

# -- Aufgabe 7: Vereinfachen ----------------------------------------------------------------------------
_VEREINFACHEN = {
    "a": ("(A & B) | (~A & B)", "A, B", lambda A, B: (A and B) or ((not A) and B), "B"),
    "b": ("(P | ~(Q & P)) & (R | (S | R))", "P, Q, R, S",
          lambda P, Q, R, S: (P or not (Q and P)) and (R or (S or R)), "R ∨ S"),
    "c": ("(P & Q) -> (P | Q)", "P, Q", lambda P, Q: _imp(P and Q, P or Q), None),
    "d": ("(~Q & (P -> Q)) -> ~P", "P, Q", lambda P, Q: _imp((not Q) and _imp(P, Q), not P), None),
    "e": ("(P -> Q) & (Q -> R) -> (P -> R)", "P, Q, R", lambda P, Q, R: _imp(_imp(P, Q) and _imp(Q, R), _imp(P, R)), None),
}
_SIMPL_TEXT = {"a": "(A ∧ B) ∨ (¬A ∧ B)", "b": "(P ∨ ¬(Q ∧ P)) ∧ (R ∨ (S ∨ R))", "c": "(P ∧ Q) ⇒ (P ∨ Q)",
               "d": "(¬Q ∧ (P ⇒ Q)) ⇒ ¬P", "e": "((P ⇒ Q) ∧ (Q ⇒ R)) ⇒ (P ⇒ R)"}
for _k, (_text, _vars, _py, _ziel) in _VEREINFACHEN.items():
    _namen = sorted(v.strip() for v in _vars.split(","))
    _soll_vec = _vektor(_py, len(_namen))
    _erw = [E("Ergebnis ist äquivalent zum Ausgangsterm", lambda r, n=_namen: _vec_dk(r.result, n), _soll_vec,
              "unabhängig: Python-Tabelle des Ausgangsterms")]
    if _ziel is not None:
        _erw.append(E("vereinfachter Term", lambda r: r.result.to_str("unicode"), _ziel, "von Hand vereinfacht"))
    else:
        _erw.append(E("allgemeingültig (Ergebnis ist wahr)", lambda r: r.is_tautology, all(_soll_vec),
                      "unabhängig: Python-Tabelle"))
    _erw.append(E("nennt die angewandten Regeln", lambda r: all(s.rule for s in r.steps[1:-1]) and len(r.steps) > 2, True,
                  "jeder Schritt mit Regelname"))
    _ex(f"SW2.7{_k}", f"Vereinfachen: {_SIMPL_TEXT[_k]}", f"Vereinfachen Sie mit den Rechengesetzen so weit wie möglich: {_SIMPL_TEXT[_k]}",
        (lambda t=_text: al.simplify(t)), _erw,
        "Implikation auflösen, De Morgan, Kommutativität, Absorption, Inverse, Dominanz — immer mit Regelname.",
        source=f"Serie 2, Aufgabe 7{_k}")

# -- Beispiele aus der Vorlesung -------------------------------------------------------------------------------
_ex("SW2.B1", "Wahrheitstabelle von (Q ⇒ P) ∧ ¬P", "Stellen Sie die Wahrheitstabelle auf (Signatur {P, Q}).",
    lambda: al.truth_table("(Q -> P) and not P", true_first=True),
    [E("Spalten", lambda r: r.table.header, ["P", "Q", "Q → P", "¬P", "(Q → P) ∧ ¬P"], "Serie 2, Seite 6"),
     E("Zeilen (1 1 zuerst, wie in der Serie)", lambda r: r.table.rows,
       [[str(int(P)), str(int(Q)), str(int(_imp(Q, P))), str(int(not P)), str(int(_imp(Q, P) and not P))]
        for P, Q in itertools.product([True, False], repeat=2)], "unabhängig: Python"),
     E("Klasse", lambda r: r.classification, "erfüllbar (kontingent)", "Mitschrift: nur die letzte Zeile ist wahr")],
    "Teilterme von innen nach aussen.", source="Serie 2, Frage 3")
_ex("SW2.B2", "(Q ⇒ P) ∧ ¬P ≡ ¬(P ∨ Q)", "Zeigen Sie die Äquivalenz mit einer Wahrheitstabelle.",
    lambda: al.check_equivalence("(Q -> P) & ~P", "~(P | Q)", true_first=True),
    [E("äquivalent", lambda r: r.equivalent,
       not _gegenbeispiele(lambda P, Q: _imp(Q, P) and not P, lambda P, Q: not (P or Q), "PQ"), "unabhängig: Python")],
    "Zwei Terme sind äquivalent, wenn sie für alle Interpretationen gleich sind.", source="Serie 2, Frage 3")
_VERKNUEPFUNGEN = {
    "Negation": ("A", lambda a, b=None: not a),
    "Konjunktion": ("A, B", lambda a, b: a and b),
    "Disjunktion": ("A, B", lambda a, b: a or b),
    "Kontravalenz": ("A, B", lambda a, b: a != b),
    "Implikation": ("A, B", lambda a, b: _imp(a, b)),
    "Äquivalenz": ("A, B", lambda a, b: a == b),
}
_ex("SW2.B3", "Wahrheitstabellen der Junktoren", "Geben Sie die Wahrheitstabellen von ¬, ∧, ∨, ⊕, ⇒, ⇔ an.",
    lambda: al.connective_tables(),
    [E(f"{name}: letzte Spalte",
       lambda r, name=name: [row[-1] for row in r.tables[name].rows],
       [str(int(f(*v))) for v in itertools.product([False, True], repeat=1 if name == "Negation" else 2)],
       "unabhängig: Python-Operatoren")
     for name, (_, f) in _VERKNUEPFUNGEN.items()],
    "Merke: A ⇒ B ist nur falsch, wenn A wahr und B falsch ist.", source="Serie 2, Frage 2")
_ex("SW2.B4", "Vereinfachen: (¬(¬P ∨ ¬Q) ∧ (P ⇒ Q)) ⇒ P", "Zeigen Sie mit den Rechengesetzen, dass der Term allgemeingültig ist.",
    lambda: al.simplify("(~(~P | ~Q) & (P -> Q)) -> P"),
    [E("allgemeingültig", lambda r: r.is_tautology, all(_vektor(lambda P, Q: _imp((not ((not P) or (not Q))) and _imp(P, Q), P), 2)),
       "unabhängig: Python-Tabelle; Serie 2, Seite 12"),
     E("benutzt De Morgan", lambda r: any(s.rule == "De Morgan" for s in r.steps), True),
     E("benutzt Implikation auflösen", lambda r: any(s.rule == "Implikation" for s in r.steps), True)],
    "Die Rechenregeln: De Morgan, Implikation, Kommutativität, Absorption, Inverse, Dominanz.",
    source="Serie 2, Frage 4 (Beispiel)")
_ex("SW2.B5", "A ⊕ B ≡ ¬(A ⇔ B) und A ⇔ B ≡ (A ⇒ B) ∧ (B ⇒ A)", "Bestätigen Sie die beiden Zusammenhänge der Junktoren.",
    lambda: Sammlung("Zusammenhänge der Junktoren", {
        "A ⊕ B ≡ ¬(A ⇔ B)": al.check_equivalence("A ^ B", "~(A <-> B)"),
        "A ⇔ B ≡ (A ⇒ B) ∧ (B ⇒ A)": al.check_equivalence("A <-> B", "(A -> B) & (B -> A)")}),
    [E("⊕ ist die Negation von ⇔", lambda r: r.teile["A ⊕ B ≡ ¬(A ⇔ B)"].equivalent,
       not _gegenbeispiele(lambda A, B: A != B, lambda A, B: not (A == B), "AB")),
     E("⇔ ist Implikation in beide Richtungen", lambda r: r.teile["A ⇔ B ≡ (A ⇒ B) ∧ (B ⇒ A)"].equivalent,
       not _gegenbeispiele(lambda A, B: A == B, lambda A, B: _imp(A, B) and _imp(B, A), "AB"))],
    "Mitschrift »Merke«.", source="Serie 2, Zusammenhänge der Junktoren")
_ex("SW2.B6", "Erfüllbarkeit (SAT)", "Finden Sie eine Interpretation, die (A ∨ B) ∧ ¬A wahr macht.",
    lambda: al.sat("(A | B) & ~A"),
    [E("erfüllbar", lambda r: r.satisfiable, True),
     E("Modell", lambda r: r.model, {"A": False, "B": True}, "unabhängig: nur A=0, B=1 macht den Term wahr")],
    "Im schlimmsten Fall muss man alle 2^n Zeilen prüfen — das ist das SAT-Problem.", source="Serie 2, Frage 4")

# -- Lerngerüst Serie 2 ----------------------------------------------------------------------------------------------
_LG2A = "A & ~(B -> (P | Q)) & C"
_ex("LG2.a", "Syntaxbaum von A ∧ ¬(B ⇒ (P ∨ Q)) ∧ C", "Zeichnen Sie den Syntaxbaum von A ∧ (¬(B ⇒ (P ∨ Q)) ∧ C) — ∧ bindet von links nach rechts.",
    lambda: al.syntax_tree(_LG2A),
    [E("Anzahl Knoten", lambda r: r.size, _knoten(_LG2A), "unabhängig"),
     E("Ebenen (Tiefe)", lambda r: r.depth, 6, "von Hand: ∧ / ∧ C / A ¬ / ⇒ / B ∨ / P Q"),
     E("Blätter", lambda r: r.leaves, re.findall(r"[A-Z]", _LG2A), "unabhängig")],
    "Das Lerngerüst schreibt A ∧ ¬(…) ∧ C ohne Klammer um die ersten beiden Terme: links geklammert.",
    source="Lerngerüst Serie 2 (a)")
_ex("LG2.b", "Signatur und Interpretationen", "Was ist die Signatur von A ∧ ¬(B ⇒ (P ∨ Q)) ∧ C, und wie viele Interpretationen hat sie?",
    lambda: al.signature(_LG2A),
    [E("Signatur", lambda r: r.names, sorted(set(re.findall(r"[A-Z]", _LG2A))), "unabhängig: Buchstaben im Term"),
     E("Interpretationen 2⁵", lambda r: r.count, 2 ** len(set(re.findall(r"[A-Z]", _LG2A))))],
    "Anzahl der verschiedenen atomaren Aussagen n; Interpretationen: 2^n.", source="Lerngerüst Serie 2 (b)")
_LG2C = {
    "c1": ("((P -> Q) & (~P -> Q)) <-> Q", "((P ⇒ Q) ∧ (¬P ⇒ Q)) ⇔ Q", 2,
           lambda P, Q: _iff(_imp(P, Q) and _imp(not P, Q), Q)),
    "c2": ("(~(A | ~B) & (A -> B)) -> A", "(¬(A ∨ ¬B) ∧ (A ⇒ B)) ⇒ A", 2,
           lambda A, B: _imp((not (A or not B)) and _imp(A, B), A)),
    "c3": ("R & ((S -> ~R) <-> (S | ~R))", "R ∧ ((S ⇒ ¬R) ⇔ (S ∨ ¬R))", 2,
           lambda R, S: R and _iff(_imp(S, not R), S or not R)),
}
for _k, (_text, _show, _n, _py) in _LG2C.items():
    _ex(f"LG2.{_k}", f"Klassifizieren: {_show}", f"Ist {_show} erfüllbar, allgemeingültig oder unerfüllbar?",
        (lambda t=_text: al.classify(t)),
        [E("Klasse", lambda r: r.classification, _klasse(_py, _n), "unabhängig: Python-Tabelle"),
         E("Anzahl erfüllender Zeilen", lambda r: len(r.models), _modelle(_py, _n))],
        "Wahrheitstabelle Schritt für Schritt.", source="Lerngerüst Serie 2 (c)")
_LG2D = {
    "d1": ("~Q & (Q -> P)", "~(Q | ~P)", "¬Q ∧ (Q ⇒ P) und ¬(Q ∨ ¬P)", "PQ",
           lambda P, Q: (not Q) and _imp(Q, P), lambda P, Q: not (Q or not P)),
    "d2": ("B -> (B -> ~A)", "~(A & B)", "B ⇒ (B ⇒ ¬A) und ¬(A ∧ B)", "AB",
           lambda A, B: _imp(B, _imp(B, not A)), lambda A, B: not (A and B)),
}
for _k, (_f, _g, _show, _namen, _pf, _pg) in _LG2D.items():
    _ex(f"LG2.{_k}", f"Äquivalenz: {_show}", f"Sind {_show} äquivalent?",
        (lambda f=_f, g=_g: al.check_equivalence(f, g)),
        [E("äquivalent", lambda r: r.equivalent, not _gegenbeispiele(_pf, _pg, _namen), "unabhängig: Python-Tabelle"),
         E("Gegenbeispiele", lambda r: sorted(tuple(sorted(d.items())) for d in r.counterexamples),
           _gegenbeispiele(_pf, _pg, _namen))],
        "Beide Terme Zeile für Zeile vergleichen.", source="Lerngerüst Serie 2 (d)")
_LG2E = {
    "e1": ("(A & ~B) | (A & ~(B | C)) | (B & ~(B | C))", "(A ∧ ¬B) ∨ (A ∧ ¬(B ∨ C)) ∨ (B ∧ ¬(B ∨ C))", "ABC",
           lambda A, B, C: (A and not B) or (A and not (B or C)) or (B and not (B or C)), "A ∧ ¬B"),
    "e2": ("(~(~A | ~B) & (A -> B)) -> A", "(¬(¬A ∨ ¬B) ∧ (A ⇒ B)) ⇒ A", "AB",
           lambda A, B: _imp((not ((not A) or (not B))) and _imp(A, B), A), None),
    "e3": ("((~P | ~Q) & (Q -> P)) -> (P & ~Q)", "((¬P ∨ ¬Q) ∧ (Q ⇒ P)) ⇒ (P ∧ ¬Q)", "PQ",
           lambda P, Q: _imp(((not P) or (not Q)) and _imp(Q, P), P and not Q), "P ∨ Q"),
    "e4": ("((A -> B) -> (B -> C)) -> C", "((A ⇒ B) ⇒ (B ⇒ C)) ⇒ C", "ABC",
           lambda A, B, C: _imp(_imp(_imp(A, B), _imp(B, C)), C), "B ∨ C"),
}
for _k, (_text, _show, _namen, _py, _ziel) in _LG2E.items():
    _soll_vec = _vektor(_py, len(_namen))
    _erw = [E("Ergebnis ist äquivalent zum Ausgangsterm", lambda r, n=list(_namen): _vec_dk(r.result, n), _soll_vec,
              "unabhängig: Python-Tabelle des Ausgangsterms")]
    if _ziel is not None:
        _erw.append(E("vereinfachter Term", lambda r: r.result.to_str("unicode"), _ziel, "von Hand vereinfacht"))
    else:
        _erw.append(E("allgemeingültig", lambda r: r.is_tautology, all(_soll_vec), "unabhängig: Python-Tabelle"))
    _ex(f"LG2.{_k}", f"Vereinfachen: {_show}", f"Vereinfachen Sie mit den Rechengesetzen Schritt für Schritt: {_show}",
        (lambda t=_text: al.simplify(t)), _erw,
        "Auf dem Lerngerüst steht bei e4 eine Klammer um (A ⇒ B) ⇒ (B ⇒ C): ((A ⇒ B) ⇒ (B ⇒ C)) ⇒ C.",
        source="Lerngerüst Serie 2 (e)")


# ==========================================================================
# Serie 3 — Prädikatenlogik
# ==========================================================================
# Unendliche Universen (ℕ, ℤ, ℝ) kann ein Programm nur in einem endlichen Ausschnitt prüfen. Ein Zeuge oder
# Gegenbeispiel ist ein echter Beweis, »nichts gefunden« ist keiner. Die Soll-Werte sind darum die
# mathematisch richtigen Antworten, die Ausschnitte (bis 200 usw.) enthalten das entscheidende Beispiel.

# -- Aufgabe 1: Fermat ----------------------------------------------------------------------------------------
def _fermat_ok(e):
    return e["a"] ** e["n"] + e["b"] ** e["n"] == e["c"] ** e["n"]


_ex("SW3.1", "Prädikat Fermat(a, b, c, n)", "Finden Sie Werte a, b, c, n aus ℕ, so dass drei wahre und drei falsche Aussagen entstehen.",
    lambda: pr.find_examples(pr.FERMAT, pr.naturals(13, start=1), 3, 3),
    [E("drei wahre Beispiele", lambda r: len(r.true_examples), 3),
     E("alle wahren Beispiele stimmen (aⁿ + bⁿ = cⁿ)", lambda r: all(_fermat_ok(e) for e in r.true_examples), True,
       "unabhängig: Python-Arithmetik"),
     E("drei falsche Beispiele", lambda r: len(r.false_examples), 3),
     E("alle falschen Beispiele stimmen (aⁿ + bⁿ ≠ cⁿ)", lambda r: not any(_fermat_ok(e) for e in r.false_examples), True,
       "unabhängig: Python-Arithmetik")],
    "Mit n = 1 oder n = 2 geht es (3² + 4² = 5²); für n ≥ 3 gibt es keine wahre Aussage (Wiles).", source="Serie 3, Aufgabe 1")

# -- Aufgabe 2: Quantoren ohne Quantor ------------------------------------------------------------------------------
_ex("SW3.2a", "∀x ∈ U: P(x) ohne Quantor", "Schreiben Sie ∀x ∈ U: P(x) ohne Quantor und geben Sie einen Algorithmus an.",
    lambda: Sammlung("∀ ohne Quantor", {
        "allgemein (U = {x₁, …, xₙ})": pr.unroll("forall", [1, 2, 3]),
        "konkret: x < 4 über {0, 1, 2, 3}": pr.unroll("forall", range(4), "x < 4")}),
    [E("Konjunktion P(x₁) ∧ … ∧ P(xₙ)", lambda r: "∧" in r.teile["allgemein (U = {x₁, …, xₙ})"].expression, True,
       "Serie: P(x₁) ∧ P(x₂) ∧ … ∧ P(xₙ)"),
     E("Algorithmus gibt beim ersten Gegenbeispiel False zurück", lambda r: "return False" in r.teile["allgemein (U = {x₁, …, xₙ})"].algorithm, True,
       "Mitschrift: wenn return True kommt, ist es der Allquantor"),
     E("konkreter Wahrheitswert", lambda r: r.werte["konkret: x < 4 über {0, 1, 2, 3}"], all(x < 4 for x in range(4)),
       "unabhängig: Python all()")],
    "Alle Elemente durchlaufen; findet sich eines, für das P nicht gilt, ist die Aussage falsch.", source="Serie 3, Aufgabe 2a")
_ex("SW3.2b", "∃x ∈ U: P(x) ohne Quantor", "Schreiben Sie ∃x ∈ U: P(x) ohne Quantor und geben Sie einen Algorithmus an.",
    lambda: Sammlung("∃ ohne Quantor", {
        "allgemein (U = {x₁, …, xₙ})": pr.unroll("exists", [1, 2, 3]),
        "konkret: x·x = 9 über {0, …, 4}": pr.unroll("exists", range(5), "x * x == 9")}),
    [E("Disjunktion P(x₁) ∨ … ∨ P(xₙ)", lambda r: "∨" in r.teile["allgemein (U = {x₁, …, xₙ})"].expression, True,
       "Serie: P(x₁) ∨ P(x₂) ∨ … ∨ P(xₙ)"),
     E("Algorithmus gibt beim ersten Treffer True zurück", lambda r: "return True" in r.teile["allgemein (U = {x₁, …, xₙ})"].algorithm, True),
     E("konkreter Wahrheitswert", lambda r: r.werte["konkret: x·x = 9 über {0, …, 4}"], any(x * x == 9 for x in range(5)),
       "unabhängig: Python any()")],
    "Alle Elemente durchlaufen; beim ersten Treffer ist die Aussage wahr.", source="Serie 3, Aufgabe 2b (in der Mitschrift noch offen)")

# -- Aufgabe 3: Wahrheitswerte ----------------------------------------------------------------------------------------
_ex("SW3.3a", "∀x ∈ ℕ: (x gerade ⇒ x + 1 ungerade)", "Bestimmen Sie den Wahrheitswert.",
    lambda: pr.forall(pr.naturals(300), "x % 2 != 0 or (x + 1) % 2 == 1"),
    [E("Wahrheitswert", lambda r: r.value, True, "mathematisch: gerade + 1 ist ungerade"),
     E("auch im Ausschnitt 0…300 kein Gegenbeispiel", lambda r: r.value, all(x % 2 != 0 or (x + 1) % 2 == 1 for x in range(301)),
       "unabhängig: Python all()")],
    "Für ungerade x ist die Prämisse falsch und die Implikation damit wahr (F ⇒ … ist wahr).", source="Serie 3, Aufgabe 3a")
_ex("SW3.3b", "∃x ∈ ℕ: (x prim ∧ x > 100 ∧ x gerade)", "Bestimmen Sie den Wahrheitswert.",
    lambda: pr.exists(pr.naturals(1000), "is_prime(x) and x > 100 and x % 2 == 0"),
    [E("Wahrheitswert", lambda r: r.value, False, "mathematisch: die einzige gerade Primzahl ist 2"),
     E("im Ausschnitt kein Zeuge", lambda r: any(_ist_prim(x) and x > 100 and x % 2 == 0 for x in range(1001)), False,
       "unabhängig: Python any()"),
     E("kein Beweis (nur Ausschnitt)", lambda r: r.certain, False, "∃ über ℕ: »nichts gefunden« beweist nichts")],
    "Gerade Zahlen über 2 sind durch 2 teilbar, also nicht prim.", source="Serie 3, Aufgabe 3b")
_ex("SW3.3c", "∃x ∈ ℤ: x² < x", "Bestimmen Sie den Wahrheitswert.",
    lambda: pr.exists(pr.integers(60), "x * x < x"),
    [E("Wahrheitswert", lambda r: r.value, False, "mathematisch: x² ≥ x für alle ganzen Zahlen"),
     E("im Ausschnitt kein Zeuge", lambda r: any(x * x < x for x in range(-60, 61)), False, "unabhängig: Python any()")],
    "x² < x heisst x(x − 1) < 0, also 0 < x < 1 — keine ganze Zahl.", source="Serie 3, Aufgabe 3c")
_ex("SW3.3d", "∃x ∈ ℝ: x² < x", "Bestimmen Sie den Wahrheitswert.",
    lambda: pr.exists(pr.reals(2, 4), "x * x < x"),
    [E("Wahrheitswert", lambda r: r.value, True, "mathematisch: x = 1/2"),
     E("Zeuge erfüllt x² < x (exakt gerechnet)", lambda r: r.witness["x"] * r.witness["x"] < r.witness["x"], True,
       "unabhängig: Bruchrechnung")],
    "Probieren Sie Brüche zwischen 0 und 1.", source="Serie 3, Aufgabe 3d")
_ex("SW3.3e", "∀x ∈ ℕ: (x² gerade ⇔ x gerade)", "Bestimmen Sie den Wahrheitswert.",
    lambda: pr.forall(pr.naturals(300), pr.Predicate.from_expr("a", "x * x % 2 == 0").iff(pr.Predicate.from_expr("b", "x % 2 == 0"))),
    [E("Wahrheitswert", lambda r: r.value, True, "mathematisch: gerade·gerade = gerade, ungerade·ungerade = ungerade"),
     E("im Ausschnitt 0…300", lambda r: all((x * x % 2 == 0) == (x % 2 == 0) for x in range(301)), True,
       "unabhängig: Python all()")],
    "Beide Richtungen prüfen: gerade → gerade und ungerade → ungerade.", source="Serie 3, Aufgabe 3e")
_A3F = [3, 2, 1, 1, 4, 4, 2, 3, 1]
_ex("SW3.3f", "∀i ∃j: ¬(i = j) ∧ a[i] = a[j]", "Liste a = [3, 2, 1, 1, 4, 4, 2, 3, 1]: Kommt jedes Element mehrfach vor?",
    lambda: pr.occurs_multiple(_A3F),
    [E("Wahrheitswert", lambda r: r.value, all(_A3F.count(v) >= 2 for v in _A3F), "unabhängig: Python count()"),
     E("81 Paare (i, j) ausgewertet", lambda r: len(r.evaluations), 9 * 9),
     E("wahre Paare", lambda r: sum(1 for _, v in r.evaluations if v),
       sum(1 for i in range(9) for j in range(9) if i != j and _A3F[i] == _A3F[j]), "unabhängig: Doppelschleife")],
    "Für jede Position i ein Partner j an anderer Stelle mit demselben Wert.", source="Serie 3, Aufgabe 3f")
_ex("SW3.B4", "Paare (i = 1, j = 8) und (i = 2, j = 7)", "Rechnen Sie Q(i, j) = ¬(i = j) ∧ a[i] = a[j] für die beiden Paare aus (Index ab 1).",
    lambda: pr.has_duplicate(_A3F, pairs=[(1, 8), (2, 7)]),
    [E("Q(1, 8): a[1] = 3 = a[8]", lambda r: r.pair, (1, 8) if _A3F[0] == _A3F[7] else None, "unabhängig: Python"),
     E("es gibt Duplikate", lambda r: r.value, len(set(_A3F)) < len(_A3F), "unabhängig: Python set()"),
     E("Q(2, 7): a[2] = 2 = a[7]", lambda r: _A3F[1] == _A3F[6], True)],
    "Mitschrift: »Bitte ausrechnen«. Index ab 1.", source="Serie 3, Aufgabe 3f (Beispiele)")

# -- Aufgabe 4: Reihenfolge der Quantoren -----------------------------------------------------------------------------------
_LEUTE = ["Anna", "Ben", "Carl"]
_MAG = {("Anna", "Ben"), ("Ben", "Carl"), ("Carl", "Anna")}
_ex("SW3.4", "Everybody Loves Somebody", "Beschreiben Sie ∀x ∃y x liebt y und ∃y ∀x x liebt y in natürlicher Sprache — und prüfen Sie beide an einem Beispiel.",
    lambda: pr.everybody_loves_somebody(_LEUTE, _MAG),
    [E("∀x ∃y (jeder liebt jemanden)", lambda r: r.original.value, all(any((x, y) in _MAG for y in _LEUTE) for x in _LEUTE),
       "unabhängig: Python all/any"),
     E("∃y ∀x (jemand wird von allen geliebt)", lambda r: r.swapped.value, any(all((x, y) in _MAG for x in _LEUTE) for y in _LEUTE),
       "unabhängig: Python any/all"),
     E("die beiden Aussagen sind verschieden", lambda r: r.differ, True, "Mitschrift: zwei völlig unterschiedliche Behauptungen"),
     E("∃y ∀x ⇒ ∀x ∃y", lambda r: (not r.swapped.value) or r.original.value, True)],
    "Reihenfolge verschiedener Quantoren ist wichtig; gleiche dürfen vertauscht werden.", source="Serie 3, Aufgabe 4")

# -- Aufgabe 5: Monitore ------------------------------------------------------------------------------------------------------
MONITORE = {
    "A": [[1] * 6 for _ in range(6)],
    "B": [[0] * 6, [0] * 6, [0, 1, 0, 0, 0, 0], [0] * 6, [0] * 6, [0] * 6],
    "C": [[0, 0, 0, 1, 0, 0], [1, 0, 0, 0, 0, 0], [0, 1, 1, 1, 0, 0], [0, 0, 0, 0, 1, 0], [0] * 6, [0, 0, 0, 1, 0, 1]],
    "D": [[0, 1, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0], [1, 1, 0, 1, 0, 0], [0, 0, 0, 1, 1, 1], [0, 0, 0, 0, 1, 0], [0, 1, 0, 1, 0, 0]],
    "E": [[0] * 6, [0] * 6, [1] * 6, [0] * 6, [0] * 6, [0] * 6],
    "F": [[0, 0, 0, 0, 1, 0] for _ in range(6)],
}
# Notebook (Serie03.ipynb) und Tabelle der aufbereiteten Mitschrift: je Aussage die Werte für A, B, C, D, E, F.
_NOTEBOOK = {
    "a": [True, False, False, False, False, False], "b": [True, False, False, False, False, False],
    "c": [True] * 6, "d": [True] * 6,
    "e": [True, False, False, True, False, True], "f": [True, False, True, False, True, False],
    "g": [True, False, False, False, True, False], "h": [True, False, False, False, False, True],
}
_AUSSAGE5 = {"a": "∀i ∀j", "b": "∀j ∀i", "c": "∃i ∃j", "d": "∃j ∃i", "e": "∀i ∃j", "f": "∀j ∃i", "g": "∃i ∀j", "h": "∃j ∀i"}
_REF5 = {   # unabhängige Referenz mit reinem Python (Indizes ab 0)
    "a": lambda M: all(M[i][j] == 1 for i in range(6) for j in range(6)),
    "b": lambda M: all(M[i][j] == 1 for j in range(6) for i in range(6)),
    "c": lambda M: any(M[i][j] == 1 for i in range(6) for j in range(6)),
    "d": lambda M: any(M[i][j] == 1 for j in range(6) for i in range(6)),
    "e": lambda M: all(any(M[i][j] == 1 for j in range(6)) for i in range(6)),
    "f": lambda M: all(any(M[i][j] == 1 for i in range(6)) for j in range(6)),
    "g": lambda M: any(all(M[i][j] == 1 for j in range(6)) for i in range(6)),
    "h": lambda M: any(all(M[i][j] == 1 for i in range(6)) for j in range(6)),
}


class MonitorErgebnis(Result):
    """Wahrheitswert einer Quantorenfolge für die Monitore A bis F, mit Zeuge oder Gegenbeispiel."""

    def __init__(self, buchstabe: str):
        super().__init__()
        self.buchstabe = buchstabe
        self.aussage = _AUSSAGE5[buchstabe]
        self.title = f"Aufgabe 5{buchstabe}: {self.aussage}: P(M, i, j) für die Monitore A bis F"
        self.ergebnisse = {name: pr.matrix_quantors(M)[buchstabe] for name, M in MONITORE.items()}
        self.werte = {name: r.value for name, r in self.ergebnisse.items()}
        self.summary = "Wahr für Monitor " + (", ".join(n for n, v in self.werte.items() if v) or "(keinen)") + "."
        self.steps.append(Step("Aussage", f"{self.aussage}: P(M, i, j) mit P(M, i, j): m_ij = 1; Index ab 1.", rule="Quantoren auswerten"))
        rows = []
        for name, r in self.ergebnisse.items():
            beleg = r.witness if r.witness else r.counterexample
            art = "Zeuge" if r.witness else ("Gegenbeispiel" if r.counterexample else "")
            rows.append([name, "wahr" if r.value else "falsch", (f"{art}: " + ", ".join(f"{k} = {v}" for k, v in beleg.items())) if beleg else ""])
        self.steps.append(Step("Wahrheitswert je Monitor", "Jede Matrix ist 6×6.", table=Table(["Monitor", "Aussage", "Beleg"], rows)))
        self.highlights = [(f"Monitor {n}", "wahr" if v else "falsch") for n, v in self.werte.items()]


for _k in "abcdefgh":
    _ex(f"SW3.5{_k}", f"Monitore: {_AUSSAGE5[_k]} P(M, i, j)",
        f"Bestimmen Sie alle Matrizen A bis F, für die {_AUSSAGE5[_k]}: P(M, i, j) wahr ist (P: m_ij = 1).",
        (lambda k=_k: MonitorErgebnis(k)),
        [E(f"Werte für A, B, C, D, E, F", lambda r: [r.werte[n] for n in "ABCDEF"], _NOTEBOOK[_k],
           "Notebook zur Serie (Mitschrift, Tabelle)"),
         E("unabhängige Referenz (Python all/any)", lambda r, k=_k: [r.werte[n] for n in "ABCDEF"],
           [_REF5[_k](MONITORE[n]) for n in "ABCDEF"], "Python all()/any() über die Matrizen")],
        {"a": "Alle Einträge 1: nur Monitor A.", "b": "Gleiche Quantoren darf man vertauschen — wie a).",
         "c": "Mindestens eine 1: jeder Monitor, der nicht ganz dunkel ist.", "d": "Wie c).",
         "e": "Jede Zeile enthält mindestens eine 1.", "f": "Jede Spalte enthält mindestens eine 1.",
         "g": "Es gibt eine Zeile nur aus Einsen.", "h": "Es gibt eine Spalte nur aus Einsen."}[_k],
        source=f"Serie 3, Aufgabe 5{_k}")

# -- Aufgabe 6: Negation hinter die Quantoren --------------------------------------------------------------------------------------
_NEG6 = {
    "a": ("¬∃y ∈ R: ∀x ∈ R: x < y", "∀y ∈ R: ∃x ∈ R: x ≥ y", "¬∃ wird ∀¬, ¬∀ wird ∃¬, ¬(x < y) wird x ≥ y"),
    "b": ("¬∀x ∈ Z: ∃y ∈ Z: x = y + 1", "∃x ∈ Z: ∀y ∈ Z: x ≠ y + 1", "¬∀ wird ∃¬, ¬∃ wird ∀¬, ¬(x = y + 1) wird x ≠ y + 1"),
    "c": ("¬∃x ∈ U: ∀y ∈ U: ∃z ∈ U: P(x, y, z)", "∀x ∈ U: ∃y ∈ U: ∀z ∈ U: ¬P(x, y, z)", "Quantoren kehren sich alle um, ¬ steht am Schluss vor P"),
}
for _k, (_vorher, _nachher, _regel) in _NEG6.items():
    _ex(f"SW3.6{_k}", f"Negation: {_vorher}", f"Bringen Sie die Negation hinter alle Quantoren: {_vorher}",
        (lambda t=_vorher: pr.push_negation(t)),
        [E("Negation hinter den Quantoren", lambda r: str(r.result), _nachher, "von Hand: " + _regel)],
        "¬∀ ≡ ∃¬ und ¬∃ ≡ ∀¬; ¬(x < y) ≡ x ≥ y.", source=f"Serie 3, Aufgabe 6{_k}")

# -- Aufgabe 7: Übersetzen und negieren ---------------------------------------------------------------------------------------------
_S7 = ("Für jeden iPhone-Benutzer u aus U gibt es eine iPhone-App a aus A, sodass für jeden Freund f aus U gilt "
       "Freund(u, f) → Geladen(f, a)")
_ex("SW3.7", "iPhone-Benutzer und Apps", "Übersetzen Sie »Für jeden iPhone-Benutzer gibt es eine iPhone-App, die jeder seiner "
    "iPhone-benutzenden Freunde heruntergeladen hat« in die Prädikatenlogik und negieren Sie den Satz.",
    lambda: pr.to_formula(_S7),
    [E("Formel", lambda r: r.formula, "∀u ∈ U: ∃a ∈ A: ∀f ∈ U: (Freund(u, f) ⇒ Geladen(f, a))", "von Hand übersetzt"),
     E("Negation", lambda r: str(r.negation().result), "∃u ∈ U: ∀a ∈ A: ∃f ∈ U: (Freund(u, f) ∧ ¬Geladen(f, a))",
       "von Hand: ¬∀ ≡ ∃¬, ¬∃ ≡ ∀¬, ¬(P ⇒ Q) ≡ P ∧ ¬Q")],
    "Brauchen Sie die Bezeichnungen U für iPhone users und A für apps.", source="Serie 3, Aufgabe 7")

# -- Beispiele aus der Vorlesung -------------------------------------------------------------------------------------------------------
_ex("SW3.B1", "Prädikate werden zu Aussagen", "Bestimmen Sie sumEqualToFive(1, 3), sumEqualToFive(2, 3) und Pal(REITTIER).",
    lambda: Sammlung("Prädikate einsetzen", {
        "sumEqualToFive(1, 3)": pr.SUM_EQUAL_TO_FIVE.evaluate(1, 3),
        "sumEqualToFive(2, 3)": pr.SUM_EQUAL_TO_FIVE.evaluate(2, 3),
        "Pal(REITTIER)": pr.PAL.evaluate("REITTIER")}),
    [E("sumEqualToFive(1, 3) hat Wahrheitswert 0", lambda r: r.werte["sumEqualToFive(1, 3)"], 1 + 3 == 5, "Serie 3, Seite 2"),
     E("sumEqualToFive(2, 3)", lambda r: r.werte["sumEqualToFive(2, 3)"], 2 + 3 == 5),
     E("Pal(REITTIER) hat Wahrheitswert 1", lambda r: r.werte["Pal(REITTIER)"], "REITTIER" == "REITTIER"[::-1], "Serie 3, Seite 2")],
    "Erst wenn alle Lücken gefüllt sind, entsteht eine Aussage.", source="Serie 3, Frage 1")
_ex("SW3.B2", "¬∀x P(x) ≡ ∃x ¬P(x)", "Negieren Sie ∀x ∈ {0,…,9}: x gerade — und prüfen Sie beide Seiten.",
    lambda: pr.negate_quantifier("∀x", "x % 2 == 0", universes={"x": range(10)}),
    [E("∀x gerade ist falsch", lambda r: r.original.value, all(x % 2 == 0 for x in range(10)), "unabhängig: Python all()"),
     E("∃x ¬gerade ist wahr (Gegenbeispiel x = 1)", lambda r: r.negated.value, any(x % 2 != 0 for x in range(10))),
     E("Negation von ∀ ist ∃¬", lambda r: r.formula_negated.startswith("∃x"), True, "Serie 3, Frage 3"),
     E("beide Seiten stimmen überein", lambda r: r.consistent, True)],
    "Ein einziges Gegenbeispiel widerlegt eine ∀-Aussage.", source="Serie 3, Frage 3")
_ex("SW3.B3", "¬∃x P(x) ≡ ∀x ¬P(x)", "Negieren Sie ∃x ∈ {0,…,9}: x > 100 — und prüfen Sie beide Seiten.",
    lambda: pr.negate_quantifier("∃x", "x > 100", universes={"x": range(10)}),
    [E("∃x x > 100 ist falsch", lambda r: r.original.value, any(x > 100 for x in range(10))),
     E("∀x ¬(x > 100) ist wahr", lambda r: r.negated.value, all(not x > 100 for x in range(10))),
     E("Negation von ∃ ist ∀¬", lambda r: r.negated.formula.startswith("∀x"), True, "Serie 3, Frage 3")],
    "Um ∃ zu widerlegen, muss man alle Werte prüfen.", source="Serie 3, Frage 3")

# -- Lerngerüst Serie 3 -----------------------------------------------------------------------------------------------------------------
def _p_lg3a(x, y, n):
    return x < y and x ** n > y


_ex("LG3.a", "P(x, y, n): x < y und xⁿ > y", "Finden Sie Werte x, y, n aus ℕ, so dass eine wahre bzw. eine falsche Aussage entsteht.",
    lambda: pr.find_examples(pr.Predicate.from_expr("P(x, y, n)", "x < y and x**n > y"), pr.naturals(8, start=1), 2, 2),
    [E("wahre Beispiele", lambda r: len(r.true_examples) >= 1, True),
     E("alle wahren Beispiele stimmen", lambda r: all(_p_lg3a(e["x"], e["y"], e["n"]) for e in r.true_examples), True,
       "unabhängig: Python-Arithmetik"),
     E("falsche Beispiele", lambda r: len(r.false_examples) >= 1, True),
     E("alle falschen Beispiele stimmen", lambda r: not any(_p_lg3a(e["x"], e["y"], e["n"]) for e in r.false_examples), True,
       "unabhängig: Python-Arithmetik")],
    "Zum Beispiel x = 2, y = 3, n = 2 (2 < 3 und 4 > 3).", source="Lerngerüst Serie 3 (a)")
_LG3B = {
    "b1": ("∀x ∈ ℤ: (x durch 12 teilbar ⇒ x durch 8 teilbar)", "forall", lambda: pr.forall(pr.integers(60), "not divides(12, x) or divides(8, x)"),
           False, lambda x: x % 12 != 0 or x % 8 == 0, "x = 12 ist ein Gegenbeispiel"),
    "b2": ("∃x ∈ ℤ: (x durch 12 teilbar ⇒ x durch 8 teilbar)", "exists", lambda: pr.exists(pr.integers(60), "not divides(12, x) or divides(8, x)"),
           True, lambda x: x % 12 != 0 or x % 8 == 0, "x = 1: die Prämisse ist falsch, die Implikation damit wahr"),
    "b3": ("∀x ∈ ℕ: (x negativ ⇒ x gerade)", "forall", lambda: pr.forall(pr.naturals(300), "not (x < 0) or x % 2 == 0"),
           True, lambda x: not (x < 0) or x % 2 == 0, "in ℕ gibt es keine negativen Zahlen: die Prämisse ist immer falsch"),
    "b4": ("∀x ∈ ℕ: (x gerade ⇒ x durch 4 teilbar)", "forall", lambda: pr.forall(pr.naturals(300), "x % 2 != 0 or x % 4 == 0"),
           False, lambda x: x % 2 != 0 or x % 4 == 0, "x = 2 ist ein Gegenbeispiel"),
}
for _k, (_text, _art, _call, _soll, _py, _hint) in _LG3B.items():
    _bereich = range(-60, 61) if _k in ("b1", "b2") else range(0, 301)
    _ex(f"LG3.{_k}", f"Wahrheitswert: {_text}", f"Bestimmen Sie den Wahrheitswert von {_text}.", _call,
        [E("Wahrheitswert", lambda r: r.value, _soll, "mathematisch richtig"),
         E("im Ausschnitt gerechnet", lambda r: r.value, (all if _art == "forall" else any)(_py(x) for x in _bereich),
           "unabhängig: Python all()/any()")],
        _hint, source="Lerngerüst Serie 3 (b)")
_LG3C = {
    "c1": ("∀x ∈ ℕ: ∃y ∈ ℕ: x > y", "∀x ∃y", "N", "N", lambda x, y: x > y, 0, "∃x ∈ N: ∀y ∈ N: x ≤ y"),
    "c2": ("∀x ∈ ℕ: ∃y ∈ ℤ: x > y", "∀x ∃y", "N", "Z", lambda x, y: x > y, 0, "∃x ∈ N: ∀y ∈ Z: x ≤ y"),
    "c3": ("∃x ∈ ℕ: ∀y ∈ ℤ: x > y", "∃x ∀y", "N", "Z", lambda x, y: x > y, 0, "∀x ∈ N: ∃y ∈ Z: x ≤ y"),
    "c4": ("∃y ∈ ℤ: ∀x ∈ ℕ: x > y", "∃y ∀x", "Z", "N", lambda y, x: x > y, 0, "∀y ∈ Z: ∃x ∈ N: x ≤ y"),
}


def _lg3c_werte(k):
    """Wahrheitswert von Hand/Python: Ausschnitt ℕ = 0…30, ℤ = −30…30 (mathematisch ist der Wert schon klar)."""
    N, Z = range(0, 31), range(-30, 31)
    return {
        "c1": all(any(x > y for y in N) for x in N),
        "c2": all(any(x > y for y in Z) for x in N),
        "c3": any(all(x > y for y in Z) for x in N),
        "c4": any(all(x > y for x in N) for y in Z),
    }[k]


def _lg3c_call(k):
    text, spec, u1, u2, _, _, neg = _LG3C[k]
    if k == "c4":
        uni = {"y": pr.integers(30), "x": pr.naturals(30)}
        wert = pr.quantify("∃y ∀x", "x > y", uni)
    else:
        uni = {"x": pr.naturals(30), "y": pr.integers(30) if u2 == "Z" else pr.naturals(30)}
        wert = pr.quantify(spec, "x > y", uni)
    return Sammlung(f"Wahrheitswert und Negation von {text}", {"Wahrheitswert": wert, "Negation": pr.negate_formula(text.replace("ℕ", "N").replace("ℤ", "Z"))},
                    highlights=[("Wahrheitswert", wert.value), ("Negation", neg)])


for _k, (_text, _spec, _u1, _u2, _f, _z, _neg) in _LG3C.items():
    _ex(f"LG3.{_k}", f"Wahrheitswert und Negation: {_text}",
        f"Bestimmen Sie den Wahrheitswert von {_text} und schreiben Sie die Negation ohne Negationsoperator.",
        (lambda k=_k: _lg3c_call(k)),
        [E("Wahrheitswert", lambda r: r.werte["Wahrheitswert"], _lg3c_werte(_k), "unabhängig: Python all()/any()"),
         E("Negation ohne ¬", lambda r: str(r.teile["Negation"].result), _neg, "von Hand: Quantoren umkehren, Vergleich umkehren")],
        "N = {0, 1, 2, …}. ¬∀ ≡ ∃¬, ¬∃ ≡ ∀¬, ¬(x > y) ≡ x ≤ y.", source="Lerngerüst Serie 3 (c)")


# ==========================================================================
# Serie 4 — Beweiskalküle
# ==========================================================================
# Soll-Werte: Tabelle der Serie (Seite 2), Mitschrift (K6 = {N}, K7 = {P}) und Python-Brute-Force über alle Belegungen.
import itertools as _it


def _folgt(wb, q, namen):
    """Unabhängig: WB ⊨ Q durch Probieren aller Belegungen (wb, q sind Python-Funktionen der Belegung)."""
    for w in _it.product([False, True], repeat=len(namen)):
        e = dict(zip(namen, w))
        if wb(e) and not q(e):
            return False
    return True


def _wb1(e):
    return (e["A"] or e["B"]) and (e["C"] or (not e["B"] and not e["A"]) or e["B"])


_WB1 = "(A or B) and (C or (not B and not A) or B)"
_PDF_TAB = {(1, 1, 1): (1, 1), (1, 1, 0): (1, 1), (1, 0, 1): (1, 1), (1, 0, 0): (0, 1),
            (0, 1, 1): (1, 1), (0, 1, 0): (1, 1), (0, 0, 1): (0, 0), (0, 0, 0): (0, 0)}

_ex("SW4.1", "Folgerung per Wahrheitstabelle", f"Prüfen Sie mit einer Wahrheitstabelle, dass {_WB1} ⇒ (A ∨ B) eine Tautologie ist (WB ⊨ Q).",
    lambda: ka.entails(_WB1, "A or B", method="table"),
    [E("WB ⊨ Q", lambda r: r.entailed, True, "Serie 4, Seite 2: »Es gilt also WB ⊨ Q«"),
     E("Tabelle stimmt Zeile für Zeile mit der Serie überein",
       lambda r: all(_PDF_TAB[(int(z[0]), int(z[1]), int(z[2]))] == (int(z[3]), int(z[4])) for z in r.tables["table"].rows), True,
       "WB- und Q-Spalte aus der PDF-Tabelle"),
     E("acht Zeilen", lambda r: len(r.tables["table"].rows), 8),
     E("Brute-Force", lambda r: r.entailed, _folgt(_wb1, lambda e: e["A"] or e["B"], "ABC"), "Python über alle 8 Belegungen")],
    "Wo WB falsch ist, muss nichts geprüft werden. Wo WB wahr ist, muss auch Q wahr sein.", source="Serie 4, Aufgabe 1")
_ex("SW4.1b", "Tautologie mit den Rechengesetzen", f"Weisen Sie ({_WB1}) ⇒ (A ∨ B) mit den Rechengesetzen der Aussagenlogik nach.",
    lambda: ka.tautology_by_laws(f"({_WB1}) -> (A or B)"),
    [E("bewiesen", lambda r: r.proved, True, "Tautologie: Wahrheitstabelle Serie 4 / S. 2"),
     E("Brute-Force: Tautologie", lambda r: r.proved,
       all((not _wb1(dict(zip("ABC", w)))) or (w[0] or w[1]) for w in _it.product([False, True], repeat=3)), "Python")],
    "Implikation auflösen, De Morgan, Distributivgesetz, A ∨ ¬A = W.", source="Serie 4, Aufgabe 1")
_ex("SW4.2", "Widerspruchsbeweis per Tabelle", f"Prüfen Sie mit einer Wahrheitstabelle, dass {_WB1} ∧ ¬(A ∨ B) eine Kontradiktion ist.",
    lambda: ka.entails(_WB1, "A or B", method="contradiction"),
    [E("WB ∧ ¬Q ist unerfüllbar", lambda r: r.entailed, True, "Serie 4: WB ⊨ Q genau dann, wenn WB ∧ ¬Q Kontradiktion"),
     E("alle Zeilen WB ∧ ¬Q sind 0", lambda r: all(z[-1] == "0" for z in r.tables["contradiction"].rows), True),
     E("Brute-Force", lambda r: any(_wb1(dict(zip("ABC", w))) and not (w[0] or w[1]) for w in _it.product([False, True], repeat=3)), False, "Python")],
    "Eine Kontradiktion hat in jeder Zeile den Wert 0.", source="Serie 4, Aufgabe 2")
_ex("SW4.2b", "Kontradiktion mit den Rechengesetzen", f"Weisen Sie ({_WB1}) ∧ ¬(A ∨ B) mit den Rechengesetzen nach.",
    lambda: ka.contradiction_by_laws(f"({_WB1}) and not (A or B)"),
    [E("bewiesen", lambda r: r.proved, True, "Serie 4, Aufgabe 2")],
    "Zuerst ¬(A ∨ B) mit De Morgan zu ¬A ∧ ¬B umformen.", source="Serie 4, Aufgabe 2")
_ex("SW4.3", "Resolutionsregel semantisch", "Prüfen Sie mit einer Wahrheitstabelle, dass (A ∨ B) ∧ (B ⇒ C) ⊨ (A ∨ C) gilt.",
    lambda: ka.entails("(A or B) and (B -> C)", "A or C", method="table"),
    [E("WB ⊨ Q", lambda r: r.entailed, _folgt(lambda e: (e["A"] or e["B"]) and (not e["B"] or e["C"]), lambda e: e["A"] or e["C"], "ABC"),
       "Python über alle Belegungen"),
     E("Folgerung gilt", lambda r: r.entailed, True, "Serie 4: Resolutionsregel (A ∨ B) ∧ (¬B ∨ C) ⊢ (A ∨ C)")],
    "Gegenbeispiel gesucht: WB wahr, Q falsch. Gibt es keines, gilt die Folgerung.", source="Serie 4, Aufgabe 3")
_ex("SW4.3b", "Folgerung mit den Rechengesetzen", "Weisen Sie (A ∨ B) ∧ (B ⇒ C) ⊨ (A ∨ C) mit den Rechengesetzen nach.",
    lambda: ka.entails_by_laws("(A or B) and (B -> C)", "A or C"),
    [E("bewiesen", lambda r: r.proved, True, "Serie 4, Aufgabe 3")], "Deduktionstheorem: (WB ⇒ Q) muss eine Tautologie sein.",
    source="Serie 4, Aufgabe 3")
_ex("SW4.4", "KNF von (A ∨ B) ⇒ (C ∧ D)", "Formen Sie mit den Rechengesetzen (A ∨ B) ⇒ (C ∧ D) in KNF um.",
    lambda: ka.to_cnf("(A or B) -> (C and D)"),
    [E("vier Klauseln (von Hand: (¬A ∨ C) ∧ (¬A ∨ D) ∧ (¬B ∨ C) ∧ (¬B ∨ D))", lambda r: r.clauses,
       frozenset({frozenset({"¬A", "C"}), frozenset({"¬A", "D"}), frozenset({"¬B", "C"}), frozenset({"¬B", "D"})}),
       "von Hand: ¬(A ∨ B) ∨ (C ∧ D) = (¬A ∧ ¬B) ∨ (C ∧ D), ausmultipliziert"),
     E("in KNF", lambda r: ka.is_cnf(r.formula), True),
     E("äquivalent zur Ausgangsformel (Brute-Force)", lambda r: all(
         (not (e[0] or e[1]) or (e[2] and e[3])) == all(any((e["ABCD".index(l.lstrip("¬"))] != l.startswith("¬")) for l in k) for k in r.clauses)
         for e in _it.product([False, True], repeat=4)), True, "Python über 16 Belegungen")],
    "Implikation auflösen, De Morgan, dann das Distributivgesetz.", source="Serie 4, Aufgabe 4")
_WB5 = "(S or N) and (not S) and (P or N) and (not N or P)"
_Q5 = "not S and N and P"
_ex("SW4.5", "Resolution: (¬S ∧ N ∧ P) aus WB", f"Beweisen Sie mit dem Resolutionskalkül, dass aus {_WB5} die Aussage ¬S ∧ N ∧ P abgeleitet werden kann.",
    lambda: ka.resolution(_WB5, _Q5),
    [E("leere Klausel □ abgeleitet", lambda r: r.derived_empty, True, "Serie 4, Aufgabe 5"),
     E("K1…K4 sind die Klauseln der WB", lambda r: r.clauses[:4], [{"S", "N"}, {"¬S"}, {"P", "N"}, {"¬N", "P"}],
       "Mitschrift: »bereits in KNF, 4 Klauseln«"),
     E("¬Q ist die Klausel {S, ¬N, ¬P} (K5)", lambda r: set(r.clauses[4]), {"S", "¬N", "¬P"}, "De Morgan von Hand"),
     E("K6 = {N} aus K1 und K2", lambda r: (set(r.clauses[5]), r.lines[5].parents), ({"N"}, (1, 2)), "Mitschrift"),
     E("K7 = {P} aus K3 und K4", lambda r: (set(r.clauses[6]), r.lines[6].parents), ({"P"}, (3, 4)), "Mitschrift"),
     E("Brute-Force: WB ⊨ Q", lambda r: r.entailed,
       _folgt(lambda e: (e["S"] or e["N"]) and not e["S"] and (e["P"] or e["N"]) and (not e["N"] or e["P"]),
              lambda e: not e["S"] and e["N"] and e["P"], "SNP"), "Python")],
    "Erst ¬Q mit De Morgan in eine Klausel verwandeln, dann Paare mit komplementären Literalen verbinden.", source="Serie 4, Aufgabe 5")
_ex("SW4.G", "Gödel: korrekt und vollständig", "Erklären Sie semantische Folgerung ⊨, syntaktische Ableitung ⊢, korrekt und vollständig.",
    lambda: ka.kalkuel_info(),
    [E("Begriffe vorhanden", lambda r: all(k in r.facts for k in ("Korrekt", "Vollständig", "Gödelscher Vollständigkeitssatz",
                                                                   "Gödelscher Unvollständigkeitssatz", "Entscheidbarkeit")), True,
       "Serie 4, Seiten 6 und 7")],
    "Korrekt: WB ⊢ Q ⇒ WB ⊨ Q. Vollständig: WB ⊨ Q ⇒ WB ⊢ Q.", source="Serie 4, Gödel")
_ex("SW4.P1", "Prolog: Wem gehört der Fisch?", "Lösen Sie das Zebrarätsel (15 Hinweise).",
    lambda: ka.fish_puzzle(),
    [E("Der Deutsche", lambda r: "Deutsche" in r.answer, True, "bekannte Lösung des Rätsels (Einstein-Rätsel, Variante der Serie)"),
     E("genau eine Lösung", lambda r: len(r.solutions), 1)],
    "Das Prolog-Programm der Serie probiert mit member/neben/links alle Möglichkeiten.", source="Serie 4, Frage 2, Aufgabe 1 (optional)")
_ex("SW4.P2", "Einstellungstest: acht Kästchen", "Füllen Sie acht Kästchen so, dass kein »durchgefallen«-Hinweis zutrifft.",
    lambda: ka.boxes_puzzle(),
    [E("genau eine Lösung", lambda r: len(r.solutions), 1)],
    "Alle 2⁸ Belegungen prüfen.", source="Serie 4, Frage 2, Aufgabe 2 (optional)")

# -- Beispiele aus der Vorlesung -------------------------------------------------------------------------------------------------------
_ex("SW4.B1", "Drei Prüfungen der Folgerung", "Prüfen Sie WB ⊨ Q mit Pfeilmethode, Deduktion und Widerspruch.",
    lambda: ka.entails(_WB1, "A or B"),
    [E("alle drei Prüfungen wahr", lambda r: r.verdicts, {"table": True, "deduction": True, "contradiction": True}, "Serie 4: Zusammenfassung der drei Prüfungen")],
    "Alle drei Methoden müssen dasselbe Ergebnis liefern.", source="Serie 4, Zusammenfassung")
_ex("SW4.B2", "Nicht-Folgerung mit Gegenbeispiel", "Folgt A aus A ∨ B?",
    lambda: ka.entails("A or B", "A"),
    [E("folgt nicht", lambda r: r.entailed, False), E("Gegenbeispiel A = 0, B = 1", lambda r: r.counterexample, {"A": False, "B": True}, "von Hand")],
    "A = 0, B = 1 macht A ∨ B wahr, aber A falsch.", source="Serie 4, Folgerung")
_ex("SW4.B3", "Resolutionsregel", "Resolvieren Sie {S, N} mit {¬S}.",
    lambda: ka.refute([{"S", "N"}, {"¬S"}]),
    [E("Resolvent {N} aus K1 und K2", lambda r: (set(r.clauses[2]), r.lines[2].parents), ({"N"}, (1, 2)), "Mitschrift: K6"),
     E("Einzelschritt resolve()", lambda r: [(l, set(k)) for l, k in ka.resolve({"S", "N"}, {"¬S"})], [("S", {"N"})], "von Hand")],
    "Das Paar S / ¬S streichen, den Rest vereinigen.", source="Serie 4, Resolutionsregel")
_ex("SW4.B4", "Semantisch gegen syntaktisch", "Beantworten Sie dieselbe Frage mit Tabelle und mit Resolution.",
    lambda: ka.semantic_vs_syntactic("(A or B) and (B -> C)", "A or C"),
    [E("beide Verfahren stimmen überein", lambda r: r.same, True), E("Wert wahr", lambda r: r.value, True)],
    "Gödel: ein korrekter und vollständiger Kalkül liefert dieselbe Antwort.", source="Serie 4, Gödel")
_ex("SW4.B5", "KNF von ¬Q", "Bringen Sie ¬(¬S ∧ N ∧ P) in KNF.",
    lambda: ka.to_cnf("not (not S and N and P)"),
    [E("eine Klausel {S, ¬N, ¬P}", lambda r: r.clauses, frozenset({frozenset({"S", "¬N", "¬P"})}), "von Hand: De Morgan")],
    "Mitschrift: De Morgan liefert eine Klausel.", source="Serie 4, Aufgabe 5")
_ex("SW4.B6", "Literal, Klausel, KNF", "Prüfen Sie A, A ∨ B und (A ∨ B) ∧ C.",
    lambda: Sammlung("Begriffe", {"Literal ¬A": ka.to_cnf("not A"), "Klausel": ka.to_cnf("A or not B"), "KNF": ka.to_cnf("(A or B) and (not A or C)")}),
    [E("Literal", lambda r: ka.is_literal("not A"), True), E("Klausel", lambda r: ka.is_clause("A or not B or C"), True),
     E("KNF", lambda r: ka.is_cnf("(A or B) and (not A or C)"), True),
     E("keine KNF", lambda r: ka.is_cnf("A or (B and C)"), False, "ODER über UND ist keine KNF")],
    "Literal: Variable mit oder ohne ¬. Klausel: ODER von Literalen. KNF: UND von Klauseln.", source="Serie 4, KNF")

# -- Lerngerüst Serie 4 -----------------------------------------------------------------------------------------------------------------
for _i, (_wb, _q, _t) in enumerate([("U and W", "U or W", "U"), ("(not H or S) and H", "S and H", "H"),
                                     ("(A or B or C) -> (P and Q)", "(A -> P) and (C -> Q)", "A")], 1):
    _ex(f"LG4.a{_i}", f"Folgerung: {_wb} ⊨ {_q}", f"Prüfen Sie mit einer Wahrheitstabelle, dass {_wb} ⊨ {_q}.",
        (lambda w=_wb, q=_q: ka.entails(w, q)),
        [E("WB ⊨ Q", lambda r: r.entailed, True, "Lerngerüst Serie 4 (a)"),
         E("Brute-Force", lambda r, i=_i: r.entailed, {
             1: _folgt(lambda e: e["U"] and e["W"], lambda e: e["U"] or e["W"], "UW"),
             2: _folgt(lambda e: (not e["H"] or e["S"]) and e["H"], lambda e: e["S"] and e["H"], "HS"),
             3: _folgt(lambda e: (not (e["A"] or e["B"] or e["C"])) or (e["P"] and e["Q"]),
                       lambda e: (not e["A"] or e["P"]) and (not e["C"] or e["Q"]), "ABCPQ")}[_i], "Python")],
        "Zeilen mit WB = 1 müssen auch Q = 1 haben.", source="Lerngerüst Serie 4 (a)")
_ex("LG4.b", "KNF von (A ∨ B ∨ C) ⇒ (P ∧ Q)", "Formen Sie den Term in KNF um.",
    lambda: ka.to_cnf("(A or B or C) -> (P and Q)"),
    [E("sechs Klauseln {¬X, Y}, X ∈ {A, B, C}, Y ∈ {P, Q}", lambda r: r.clauses,
       frozenset(frozenset({"¬" + x, y}) for x in "ABC" for y in "PQ"), "von Hand: ¬(A ∨ B ∨ C) ∨ (P ∧ Q)")],
    "(¬A ∧ ¬B ∧ ¬C) ∨ (P ∧ Q) ausmultiplizieren: 3 · 2 Klauseln.", source="Lerngerüst Serie 4 (b)")
_ex("LG4.c", "Resolution: (C ∧ B) aus (C ⇒ B) ∧ (A ∨ C) ∧ (A ⇒ C)", "Beweisen Sie mit dem Resolutionskalkül.",
    lambda: ka.resolution("(C -> B) and (A or C) and (A -> C)", "C and B"),
    [E("□ abgeleitet", lambda r: r.derived_empty, True, "Lerngerüst Serie 4 (c)"),
     E("Brute-Force", lambda r: r.entailed, _folgt(lambda e: (not e["C"] or e["B"]) and (e["A"] or e["C"]) and (not e["A"] or e["C"]),
                                                   lambda e: e["C"] and e["B"], "ABC"), "Python")],
    "A ∨ C und A ⇒ C ergeben C; mit C ⇒ B folgt B.", source="Lerngerüst Serie 4 (c)")
_ex("LG4.d", "Resolution: ¬C aus ¬(A ∧ B) ∧ (C ⇒ B) ∧ ((¬A ∧ B) ⇒ ¬C)", "Beweisen Sie mit dem Resolutionskalkül (Klammerung wie im PDF-Bild).",
    lambda: ka.resolution("not (A and B) and (C -> B) and ((not A and B) -> not C)", "not C"),
    [E("□ abgeleitet", lambda r: r.derived_empty, True, "Lerngerüst Serie 4 (d)"),
     E("Brute-Force", lambda r: r.entailed, _folgt(
         lambda e: not (e["A"] and e["B"]) and (not e["C"] or e["B"]) and (not (not e["A"] and e["B"]) or not e["C"]),
         lambda e: not e["C"], "ABC"), "Python")],
    "Das PDF-Bild zeigt (¬A ∧ B) ⇒ ¬C als eigene Klammer; ohne sie wäre die Folgerung falsch.", source="Lerngerüst Serie 4 (d)")


# ==========================================================================
# Serie 5 — Analyse von Algorithmen
# ==========================================================================
# Soll-Werte: Mitschrift (A: 15, B: 25, C: 120; 3 + 7 + … + 1), Python-Brute-Force und die von Hand hergeleiteten
# Zähler _schritte_* (Regeln der Vorlesung). Die Messung des Moduls ist nie die Quelle des Soll-Wertes.
import math as _math


def _max_ueber_permutationen(zaehler, n):
    return max(zaehler(list(p)) for p in _it.permutations(range(n)))


def _min_ueber_permutationen(zaehler, n):
    return min(zaehler(list(p)) for p in _it.permutations(range(n)))


def _groesstes_n(schritte, limit):
    """Unabhängig: grösstes n mit schritte(n) ≤ limit (ganzzahlig, monoton)."""
    n = 1
    while schritte(n + 1) <= limit:
        n += 1
    return n


def _binsuche_worst(n):
    return max(_schritte_binaer(list(range(n)), e) for e in range(-1, n + 1))


dk_classify = ag.classify  # ponytail: im Paket heisst es classify_growth (classify ist SW2), das Modul-Original ist dasselbe

_MINUTE = 60 * 10 ** 9      # Rechnungsschritte in einer Minute bei 10⁹ pro Sekunde

_ex("SW5.1a", "Rechnungsschritte für n = 5", "A: n·log₂(n), B: n², C: n!. Wie viele Schritte sind es bei n = 5 (log aufgerundet wie in der Vorlesung)?",
    lambda: ag.compare_growth({"A": "n*log(n,2)", "B": "n**2", "C": "factorial(n)"}, [5], round_log="ceil"),
    [E("A = 5·⌈log₂ 5⌉ = 15", lambda r: int(r.values["A"][5]), 5 * _math.ceil(_math.log2(5)), "Mitschrift: A: 15"),
     E("B = 5² = 25", lambda r: int(r.values["B"][5]), 25, "Mitschrift: B: 25"),
     E("C = 5! = 120", lambda r: int(r.values["C"][5]), _math.factorial(5), "Mitschrift: C: 120")],
    "log₂ 5 ≈ 2.32, aufgerundet 3.", source="Serie 5, Aufgabe 1")
_ex("SW5.1b", "Grösste Eingabe in einer Minute", "Wie viele Komponenten darf die Liste höchstens haben, damit der Output bei 10⁹ Schritten pro Sekunde innerhalb einer Minute berechnet wird?",
    lambda: ag.max_input_sizes({"A": "n*log(n,2)", "B": "n**2", "C": "factorial(n)"}),
    [E("A (n·log₂ n ≤ 6·10¹⁰)", lambda r: r.n["A"], 1944470450, "numerisch bestimmt, unten nachgerechnet"),
     E("A: n passt, n + 1 nicht (Python-Floats)", lambda r: (r.n["A"] * _math.log2(r.n["A"]) <= _MINUTE < (r.n["A"] + 1) * _math.log2(r.n["A"] + 1)), True,
       "unabhängig: math.log2"),
     E("B: n = ⌊√(6·10¹⁰)⌋", lambda r: r.n["B"], _math.isqrt(_MINUTE), "von Hand: n² ≤ 6·10¹⁰"),
     E("C: grösstes n mit n! ≤ 6·10¹⁰", lambda r: r.n["C"], _groesstes_n(_math.factorial, _MINUTE), "Python-Schleife")],
    "Nicht algebraisch lösbar: numerisch probieren.", source="Serie 5, Aufgabe 1 (Mitschrift: »Kann numerisch mit Algorithmik gelöst werden«)")

_ex("SW5.2a", "decToBin: Schritte für x = 25", "Bestimmen Sie die totale Anzahl Rechnungsschritte von decToBin(25).",
    lambda: ag.count_steps("decToBin", x=25),
    [E("3 + 7 · 5 + 1 = 39", lambda r: r.total, _schritte_dectobin(25), "Mitschrift: 3 Initialschritte + 7 je Durchlauf + 1 Return"),
     E("Ergebnis des Algorithmus", lambda r: r.value, bin(25)[2:], "Python bin()")],
    "x = 25 hat 5 Binärstellen, also 5 Durchläufe.", source="Serie 5, Aufgabe 2")
_ex("SW5.2b", "decToBin: Formel in x", "Bestimmen Sie die Schrittzahl abhängig von x.",
    lambda: ag.worst_case("decToBin", [1, 2, 3, 4, 8, 15, 16, 100, 1000]),
    [E("T(x) = 11 + 7·⌊log₂ x⌋", lambda r: [r.at(x) for x in (1, 2, 3, 4, 8, 15, 16, 100, 1000)],
       [11 + 7 * (x.bit_length() - 1) for x in (1, 2, 3, 4, 8, 15, 16, 100, 1000)], "Mitschrift: n + 1 = ⌊log₂ x⌋ + 1 Durchläufe"),
     E("von Hand für alle x ≤ 300", lambda r: all(_schritte_dectobin(x) == 11 + 7 * (x.bit_length() - 1) for x in range(1, 301)), True,
       "Python-Schleife")],
    "Anzahl Durchläufe = Anzahl Binärstellen = ⌊log₂ x⌋ + 1.", source="Serie 5, Aufgabe 2")

_ex("SW5.3", "Lineare Suche, Worst-Case", "Bestimmen Sie die Anzahl Rechnungsschritte der linearen Suche im Worst-Case.",
    lambda: ag.worst_case("linearSearch"),
    [E("2n + 1 für n = 1…12", lambda r: [r.at(n) for n in range(1, 13)], [2 * n + 1 for n in range(1, 13)], "von Hand: n × (for + Vergleich) + return"),
     E("Zähler unabhängig (Element fehlt)", lambda r: all(_schritte_linear(list(range(n)), -1) == 2 * n + 1 for n in range(13)), True, "Python-Zähler _schritte_linear")],
    "Worst-Case: das Element fehlt oder steht ganz hinten.", source="Serie 5, Aufgabe 3")

_ex("SW5.4a", "Selection Sort: Worst-Case", "Bestimmen Sie die Schrittzahl von selectionSort im Worst-Case (Vorlesung: 5n + 3·n(n−1)/2).",
    lambda: ag.worst_case("selectionSort"),
    [E("echtes Maximum (alle Permutationen) für n = 1…6",
       lambda r: [r.at(n) for n in range(1, 7)],
       [_max_ueber_permutationen(_schritte_selection, n) for n in range(1, 7)], "Python: Zähler über alle n! Permutationen"),
     E("Vorlesungsschranke 5n + 3n(n−1)/2 bei n = 5 ist 55", lambda r: 5 * 5 + 3 * (5 * 4 // 2), 55, "Mitschrift (Schranke: jeder Vergleich aktualisiert minIndex)"),
     E("Schranke liegt über dem Maximum", lambda r: all(5 * n + 3 * (n * (n - 1) // 2) >= r.at(n) for n in range(1, 13)), True)],
    "Der Gauss-Trick: (n−1) + (n−2) + … + 1 = n(n−1)/2.", source="Serie 5, Aufgabe 4")
_ex("SW5.4b", "Selection Sort: Best-Case", "Was ist die kleinste Schrittzahl von selectionSort?",
    lambda: ag.best_case("selectionSort"),
    [E("Minimum (alle Permutationen) für n = 1…6", lambda r: [r.at(n) for n in range(1, 7)],
       [_min_ueber_permutationen(_schritte_selection, n) for n in range(1, 7)], "Python über alle Permutationen"),
     E("n² + 4n", lambda r: [r.at(n) for n in range(1, 7)], [n * n + 4 * n for n in range(1, 7)], "von Hand: 5n + 2·n(n−1)/2 ohne Updates")],
    "Best-Case: sortierte Liste, minIndex wird nie überschrieben.", source="Serie 5, Aufgabe 4")
_ex("SW5.5a", "Insertion Sort: Worst-Case", "Bestimmen Sie die Schrittzahl von insertionSort im Worst-Case.",
    lambda: ag.worst_case("insertionSort"),
    [E("absteigende Liste für n = 1…6", lambda r: [r.at(n) for n in range(1, 7)],
       [_schritte_insertion(list(range(n, 0, -1))) for n in range(1, 7)], "Python-Zähler _schritte_insertion"),
     E("echtes Maximum (alle Permutationen)", lambda r: [r.at(n) for n in range(1, 7)],
       [_max_ueber_permutationen(_schritte_insertion, n) for n in range(1, 7)]),
     E("5n² − 2n − 3", lambda r: [r.at(n) for n in range(1, 7)], [5 * n * n - 2 * n - 3 for n in range(1, 7)], "von Hand")],
    "Worst-Case: absteigend sortiert, jedes Element wandert ganz nach vorn.", source="Serie 5, Aufgabe 5")
_ex("SW5.5b", "Insertion Sort: Best-Case", "Was ist die kleinste Schrittzahl von insertionSort?",
    lambda: ag.best_case("insertionSort"),
    [E("Minimum (alle Permutationen)", lambda r: [r.at(n) for n in range(1, 7)], [_min_ueber_permutationen(_schritte_insertion, n) for n in range(1, 7)]),
     E("5n − 5", lambda r: [r.at(n) for n in range(1, 7)], [5 * n - 5 for n in range(1, 7)], "von Hand: n−1 Durchläufe, je 5")],
    "Best-Case: sortiert, die while-Bedingung scheitert sofort.", source="Serie 5, Aufgabe 5")
_ex("SW5.6a", "Bubble Sort: Worst-Case", "Bestimmen Sie die Schrittzahl von bubbleSort im Worst-Case.",
    lambda: ag.worst_case("bubbleSort"),
    [E("echtes Maximum (alle Permutationen)", lambda r: [r.at(n) for n in range(1, 7)], [_max_ueber_permutationen(_schritte_bubble, n) for n in range(1, 7)]),
     E("11n²/2 − 9n/2", lambda r: [r.at(n) for n in range(1, 7)], [(11 * n * n - 9 * n) // 2 for n in range(1, 7)], "von Hand: n + 3n(n−1) + 5·n(n−1)/2")],
    "Worst-Case: absteigend, jeder Vergleich tauscht.", source="Serie 5, Aufgabe 6")
_ex("SW5.6b", "Bubble Sort: Best-Case", "Was ist die kleinste Schrittzahl von bubbleSort?",
    lambda: ag.best_case("bubbleSort"),
    [E("Minimum (alle Permutationen)", lambda r: [r.at(n) for n in range(1, 7)], [_min_ueber_permutationen(_schritte_bubble, n) for n in range(1, 7)]),
     E("3n² − 2n", lambda r: [r.at(n) for n in range(1, 7)], [3 * n * n - 2 * n for n in range(1, 7)], "von Hand: n + 3n(n−1)")],
    "Bubble Sort läuft immer alle n·(n−1) Vergleiche, auch bei sortierter Liste.", source="Serie 5, Aufgabe 6")
_ex("SW5.7a", "Binäre Suche: Worst-Case", "Bestimmen Sie die Schrittzahl von binarySearch im Worst-Case.",
    lambda: ag.worst_case("binarySearch"),
    [E("8·⌊log₂ n⌋ + 13 für n = 1…40", lambda r: [r.at(n) for n in range(1, 41)], [8 * (n.bit_length() - 1) + 13 for n in range(1, 41)], "von Hand"),
     E("echtes Maximum über alle Suchwerte", lambda r: [r.at(n) for n in range(1, 41)], [_binsuche_worst(n) for n in range(1, 41)],
       "Python-Zähler _schritte_binaer")],
    "Bei jedem Durchlauf halbiert sich der Suchbereich.", source="Serie 5, Aufgabe 7")
_ex("SW5.7b", "Binäre Suche: Best-Case", "Was ist die kleinste Schrittzahl von binarySearch?",
    lambda: ag.best_case("binarySearch"),
    [E("9 (Treffer in der Mitte)", lambda r: [r.at(n) for n in range(1, 21)], [9] * 20, "von Hand: 3 + Test 1 + middle 3 + == 1 + return 1"),
     E("Python-Zähler", lambda r: _schritte_binaer(list(range(7)), 3), 9)],
    "Das gesuchte Element liegt genau in der Mitte.", source="Serie 5, Aufgabe 7")

# -- Aufgabe 8: Big-O, Big-Ω, Big-Θ (Zeugen werden mit Floats/Brüchen unabhängig nachgerechnet) ----------------------------------
def _zeugen_ok(f, g, art, konst, x0, bis=400):
    """Prüft f(x) ≤ C·g(x) bzw. f(x) ≥ c·g(x) für alle ganzen x in [x0, bis] mit Bruchrechnung."""
    for x in range(max(int(x0), 2), bis + 1):
        fx, gx = f(x), g(x)
        if art == "O" and not fx <= konst * gx:
            return False
        if art == "Omega" and not fx >= konst * gx:
            return False
    return True


_F8 = {
    "a": ("4x⁵ + 15x³ − 10x² − 8", "4*x**5 + 15*x**3 - 10*x**2 - 8", "x**6", "O", "O(x⁶)", lambda x: 4 * x ** 5 + 15 * x ** 3 - 10 * x ** 2 - 8, lambda x: x ** 6),
    "b": ("4x⁵ + 15x³ − 10x² − 8", "4*x**5 + 15*x**3 - 10*x**2 - 8", "x**3", "Omega", "Ω(x³)", lambda x: 4 * x ** 5 + 15 * x ** 3 - 10 * x ** 2 - 8, lambda x: x ** 3),
    "d": ("5x·log₂(3ˣ) + 3x²", "5*x*log(3**x, 2) + 3*x**2", "x**2*log(x)", "O", "O(x² log x)",
          lambda x: 5 * x * x * _math.log2(3) + 3 * x * x, lambda x: x * x * _math.log(x)),
    "e": ("(8x + x²·log₁₀(5ˣ))·log₁₀(10x)", "(8*x + x**2*log(5**x, 10))*log(10*x, 10)", "x**3*log(x)", "O", "O(x³ log x)",
          lambda x: (8 * x + x * x * x * _math.log10(5)) * _math.log10(10 * x), lambda x: x ** 3 * _math.log(x)),
}
for _k, (_ft, _f, _g, _art, _gt, _pf, _pg) in _F8.items():
    _fn = {"O": ag.big_o, "Omega": ag.big_omega}[_art]
    _ex(f"SW5.8{_k}", f"f(x) = {_ft} in {_gt}", f"Begründen Sie, dass f(x) = {_ft} in {_gt} ist.",
        (lambda fn=_fn, f=_f, g=_g: fn(f, g)),
        [E("Aussage gilt", lambda r: r.holds, True, "Serie 5, Aufgabe 8"),
         E("Zeugen stimmen (Python, x0…400)", lambda r, pf=_pf, pg=_pg, a=_art: _zeugen_ok(pf, pg, a, r.C if a == "O" else r.c, r.x0), True,
           "unabhängig: Ungleichung f(x) ≤ C·g(x) bzw. ≥ c·g(x) Punkt für Punkt")],
        "Zeugen x₀ und C bzw. c angeben; Terme mit log umformen (log(aˣ) = x·log a).", source=f"Serie 5, Aufgabe 8{_k}")
_ex("SW5.8c", "f(x) = 5x² − 2x + 8 in Θ(x²)", "Begründen Sie, dass f(x) = 5x² − 2x + 8 in Θ(x²) ist.",
    lambda: ag.big_theta("5*x**2 - 2*x + 8", "x**2"),
    [E("Aussage gilt", lambda r: r.holds, True, "Serie 5, Aufgabe 8c"),
     E("c·x² ≤ f(x) ≤ C·x² für x ≥ x₀ (Bruchrechnung)", lambda r: all(r.c * x * x <= 5 * x * x - 2 * x + 8 <= r.C * x * x for x in range(max(int(r.x0), 1), 501)), True,
       "unabhängig: Python"),
     E("c ≤ 5 ≤ C (Leitkoeffizient)", lambda r: r.c <= 5 <= r.C, True, "von Hand")],
    "O und Ω getrennt zeigen.", source="Serie 5, Aufgabe 8c")

# -- Beispiele aus der Vorlesung -------------------------------------------------------------------------------------------------------
_ex("SW5.B1", "Gauss-Trick: 1 + 2 + … + 100", "Berechnen Sie 1 + 2 + … + 100 mit dem Gauss-Trick.",
    lambda: ag.gauss_sum(100),
    [E("5050", lambda r: r.value, sum(range(1, 101)), "Mitschrift: 100·101 = 2s, s = 5050")],
    "Erste + letzte Zahl = 101, das gibt 50 Paare.", source="Serie 5, Aufgabe 4 (Mitschrift)")
_ex("SW5.B2", "Gauss-Trick: 1 + … + (n−1)", "Berechnen Sie (n−1) + (n−2) + … + 1.",
    lambda: ag.gauss_sum("n-1"),
    [E("n(n−1)/2", lambda r: [int(r.value.subs(sorted(r.value.free_symbols, key=str)[0], k)) for k in (2, 5, 10)], [k * (k - 1) // 2 for k in (2, 5, 10)], "Mitschrift: (n−1)·n = 2s")],
    "N−1 + 1 = N, N−2 + 2 = N, …", source="Serie 5, Aufgabe 4 (Mitschrift)")
_ex("SW5.B3", "Komplexitätsklassen", "Nennen Sie die wichtigen Komplexitätsklassen.",
    lambda: ag.growth_classes(),
    [E("mindestens konstant, logarithmisch, linear, n log n, quadratisch", lambda r: [c.name for c in r.classes][:5],
       ["konstant", "logarithmisch", "linear", "n log n", "quadratisch"], "Serie 5, Frage 4: O(1) ⊂ O(log n) ⊂ O(n) ⊂ O(n log n) ⊂ O(n²)")],
    "O(1) ⊂ O(log n) ⊂ O(n) ⊂ O(n log n) ⊂ O(n²) ⊂ … ⊂ O(2ⁿ).", source="Serie 5, Frage 4")
_ex("SW5.B4", "n² + 3n + 3 und n² + 5n + 7", "Wie unterscheiden sich n² + 3n + 3 und n² + 5n + 7 asymptotisch?",
    lambda: Sammlung("Asymptotik", {"n² + 3n + 3": dk_classify("n**2+3*n+3"), "n² + 5n + 7": dk_classify("n**2+5*n+7")}),
    [E("beide in Θ(n²)", lambda r: [r.teile[k].notation for k in r.teile], ["Θ(n²)", "Θ(n²)"], "Serie 5, Frage 3: »dürfte keinen Unterschied machen«")],
    "Nur der höchste Exponent zählt.", source="Serie 5, Frage 3")
_ex("SW5.B5", "Wachstumsfaktor bei Verzehnfachung", "Wie viel langsamer wird ein Algorithmus mit n² Schritten, wenn man die Eingabe verzehnfacht?",
    lambda: Sammlung("Verzehnfachung", {"n²": ag.compare_growth({"B": "n**2"}, [7, 70])}),
    [E("Faktor 100", lambda r: ag.growth_factor("n**2", 7), (7 * 10) ** 2 // 7 ** 2, "von Hand: (10n)²/n² = 100"),
     E("Tabelle stimmt", lambda r: [int(r.teile["n²"].values["B"][n]) for n in (7, 70)], [49, 4900])],
    "Serie 5, Frage 1: »wie viel langsamer wird der Algorithmus, wenn wir die Grösse der Eingabe verzehnfachen?«", source="Serie 5, Frage 1")

# -- Lerngerüst Serie 5 -----------------------------------------------------------------------------------------------------------------
_ex("LG5.a", "Verschachtelte Schleifen (rot gefärbt)", "Bestimmen Sie die Anzahl Operationen (rot gefärbt: Zuweisungen, <, + und *) von nestedLoops(n) abhängig von n.",
    lambda: ag.count_steps("nestedLoops", n=5, rules={"return": 0}),
    [E("n = 5: 98 Schritte", lambda r: r.total, _schritte_geschachtelt(5), "von Hand gezählt (Python-Zähler _schritte_geschachtelt)"),
     E("Rückgabewert", lambda r: r.value, ag.REFERENCE_FUNCTIONS["nestedLoops"](5) if hasattr(ag, "REFERENCE_FUNCTIONS") else None)],
    "Innere Schleife läuft i-mal: 0 + 1 + … + (n−1) = n(n−1)/2 Durchläufe.", source="Lerngerüst Serie 5 (a)")
_P7 = lambda x: 7 * x ** 3 + 5 * x ** 6 - 3 * x ** 4 - x + 3
_LG5B = {   # Schlüssel: (Text, f, g, Art, Python-f, Python-g)
    "b1": ("6x³ − x² + 2x + 1123 in Θ(x³)", "6*x**3 - x**2 + 2*x + 1123", "x**3", "Theta", lambda x: 6 * x ** 3 - x ** 2 + 2 * x + 1123, lambda x: x ** 3),
    "b2": ("7x³ + 5x⁶ − 3x⁴ − x + 3 in O(x⁶)", "7*x**3 + 5*x**6 - 3*x**4 - x + 3", "x**6", "O", _P7, lambda x: x ** 6),
    "b3": ("7x³ + 5x⁶ − 3x⁴ − x + 3 in Ω(x⁶)", "7*x**3 + 5*x**6 - 3*x**4 - x + 3", "x**6", "Omega", _P7, lambda x: x ** 6),
    "b4": ("21x²·log(2ˣ) + 11x·log(3ˣ) in O(x³ log x)", "21*x**2*log(2**x, 2) + 11*x*log(3**x, 2)", "x**3*log(x)", "O",
           lambda x: 21 * x * x * x + 11 * x * x * _math.log2(3), lambda x: x ** 3 * _math.log(x)),
    "b5": ("(4x·log(x^(3x)) + x³·log(3ˣ))·log(5x) in O(x⁴ log x)", "(4*x*log(x**(3*x), 2) + x**3*log(3**x, 2))*log(5*x, 2)", "x**4*log(x)", "O",
           lambda x: (12 * x * x * _math.log2(x) + x ** 4 * _math.log2(3)) * _math.log2(5 * x), lambda x: x ** 4 * _math.log(x)),
}
for _k, (_t, _f, _g, _art, _pf, _pg) in _LG5B.items():
    _fn = {"O": ag.big_o, "Omega": ag.big_omega, "Theta": ag.big_theta}[_art]
    if _art == "Theta":
        _chk = E("c·g ≤ f ≤ C·g für x ≥ x₀ (Python, bis 500)", lambda r, pf=_pf, pg=_pg: all(r.c * pg(x) <= pf(x) <= r.C * pg(x) for x in range(max(int(r.x0), 2), 501)), True,
                 "unabhängig: Ungleichungen Punkt für Punkt")
    else:
        _chk = E("Zeugen stimmen (Python, bis 400)", lambda r, pf=_pf, pg=_pg, a=_art: _zeugen_ok(pf, pg, a, r.C if a == "O" else r.c, r.x0), True,
                 "unabhängig: Ungleichung Punkt für Punkt")
    _ex(f"LG5.{_k}", f"Asymptotik: {_t}", f"Begründen Sie Schritt für Schritt: f(x) = {_t}.",
        (lambda fn=_fn, f=_f, g=_g: fn(f, g)),
        [E("Aussage gilt", lambda r: r.holds, True, "Lerngerüst Serie 5 (b)"), _chk],
        "Zeugen x₀ und C bzw. c angeben; log(aˣ) = x·log a.", source="Lerngerüst Serie 5 (b)")


# ==========================================================================
# Serie 6 — Rekursive Algorithmen
# ==========================================================================
# In den Unterlagen steht nur die Aufgabenstellung (keine Musterlösung). Die Soll-Werte sind eigene Rechnungen,
# unabhängig vom Modul gerechnet: Python-Rekursion und Iteration der Rekursionsbeziehung mit Brüchen.
from fractions import Fraction as _Fr


def _t_dc(a, b, k, n):
    """T(n) = a·T(n/b) + n^k, T(1) = 1, für n = b^j — rein rekursiv gerechnet."""
    return 1 if n == 1 else a * _t_dc(a, b, k, n // b) + n ** k


def _t_iter(coeffs, f, init, n):
    """T(n) aus T(n) = Σ cᵢ·T(n−i) + f(n) und {Index: Wert} durch Iteration (Brüche)."""
    seq = {i: _Fr(v) for i, v in init.items()}
    for m in range(max(seq) + 1, n + 1):
        seq[m] = sum(_Fr(c) * seq[m - i - 1] for i, c in enumerate(coeffs)) + f(m)
    return seq[n]


def _t_merge(n):
    """mergeSort mit Aufteilung ⌈n/2⌉ + ⌊n/2⌋ und merge = n Schritte (Annahme), T(1) = 1."""
    return 1 if n == 1 else _t_merge((n + 1) // 2) + _t_merge(n // 2) + n


def _hanoi_regeln(zuege, n, start="B", ziel="C", hilf="A"):
    """Spielt die Züge nach: eine Scheibe pro Zug, nie gross auf klein, am Ende alles am Ziel."""
    stab = {start: list(range(n, 0, -1)), ziel: [], hilf: []}
    for scheibe, von, nach in zuege:
        if not stab[von] or stab[von][-1] != scheibe or (stab[nach] and stab[nach][-1] < scheibe):
            return False
        stab[nach].append(stab[von].pop())
    return stab[ziel] == list(range(n, 0, -1)) and not stab[start] and not stab[hilf]


def _hanoi_min(n):
    """Kürzeste Zugfolge per Breitensuche über alle Zustände (Position jeder Scheibe: 0, 1, 2)."""
    start, ziel = (1,) * n, (2,) * n        # Scheibe i liegt auf Stab t[i]; Start Mitte (1), Ziel rechts (2)
    dist, queue = {start: 0}, [start]
    for st in queue:
        if st == ziel:
            return dist[st]
        for d in range(n):                  # Scheibe d (0 = kleinste) darf ziehen, wenn keine kleinere auf ihrem Stab liegt
            if any(st[e] == st[d] for e in range(d)):
                continue
            for t in range(3):
                if t != st[d] and not any(st[e] == t for e in range(d)):
                    nxt = st[:d] + (t,) + st[d + 1:]
                    if nxt not in dist:
                        dist[nxt] = dist[st] + 1
                        queue.append(nxt)
    raise AssertionError("Ziel nicht erreichbar")


def _g_theta(k, j):
    """Vergleichsfunktion der Θ-Klasse von T(n) = 2T(n/2) + nᵏ bei n = 2ʲ: n, n·log₂ n, n²."""
    n = 2 ** j
    return {0: n, 1: n * j, 2: n * n}[k]


_A2 = [4, 6, 5, 1, 7, 4, 3, 1]

_ex("SW6.1a", "Rekursive Summe, Rekursionsbaum für n = 5", "Bestimmen Sie einen rekursiven Algorithmus für die Summe der ersten n natürlichen Zahlen und zeichnen Sie den Rekursionsbaum für n = 5.",
    lambda: rk.recursion_tree("summe", 5),
    [E("Summe = 15", lambda r: r.value, sum(range(1, 6)), "Python sum()"),
     E("5 Aufrufe in 5 Ebenen (summe(5) … summe(1))", lambda r: (r.calls, r.height), (5, 5), "von Hand"),
     E("Aufrufe von oben nach unten", lambda r: [k.label for k in r.nodes], [f"summe({m})" for m in (5, 4, 3, 2, 1)], "von Hand")],
    "summe(n) = summe(n−1) + n, Basisfall n = 1. Der Baum ist eine Kette.", source="Serie 6, Aufgabe 1; Lösung eigen")
_ex("SW6.1b", "Rekursive Fakultät, Rekursionsbaum für n = 5", "Bestimmen Sie einen rekursiven Algorithmus für die Fakultät n! und zeichnen Sie den Rekursionsbaum für n = 5.",
    lambda: rk.recursion_tree("fakultaet", 5),
    [E("5! = 120", lambda r: r.value, _math.factorial(5), "math.factorial"),
     E("5 Aufrufe in 5 Ebenen", lambda r: (r.calls, r.height), (5, 5), "von Hand"),
     E("Rückgaben von unten: 1, 2, 6, 24, 120", lambda r: [k.value for k in reversed(r.nodes)], [1, 2, 6, 24, 120], "von Hand")],
    "fakultaet(n) = fakultaet(n−1) · n, Basisfall n = 1.", source="Serie 6, Aufgabe 1; Lösung eigen")
_ex("SW6.2", "mergeSort-Rekursionsbaum", "Zeichnen Sie einen Rekursionsbaum von mergeSort für A = [4, 6, 5, 1, 7, 4, 3, 1].",
    lambda: rk.recursion_tree("mergeSort", _A2),
    [E("sortierte Liste", lambda r: r.value, sorted(_A2), "Python sorted()"),
     E("15 Aufrufe, 4 Ebenen (1, 2, 4, 8 Knoten)", lambda r: (r.calls, [len(lv) for lv in r.levels]), (15, [1, 2, 4, 8]), "von Hand: 2·8 − 1 Knoten"),
     E("Blätter sind die 8 Einzelelemente", lambda r: [k.label for k in r.levels[3]], [f"[{x}]" for x in _A2], "von Hand"),
     E("Ebene 1: beide Hälften", lambda r: [k.label for k in r.levels[1]], ["[4, 6, 5, 1]", "[7, 4, 3, 1]"], "range(len(A)//2) wie in der Serie")],
    "Jede Liste wird in der Mitte geteilt; bei Länge 1 hört die Rekursion auf. Danach verschmilzt merge.", source="Serie 6, Aufgabe 2; Lösung eigen")
_ex("SW6.3", "Türme von Hanoi, 3 Scheiben", "Entwickeln Sie einen rekursiven Algorithmus für die Türme von Hanoi (Turm in der Mitte, Ziel rechts) und führen Sie ihn für n = 3 aus.",
    lambda: rk.hanoi(3),
    [E("7 = 2³ − 1 Züge", lambda r: r.count, 2 ** 3 - 1, "von Hand"),
     E("alle Züge regelkonform, Turm am Ziel", lambda r: _hanoi_regeln(r.moves, 3), True, "unabhängig nachgespielt"),
     E("optimal: weniger geht nicht (Python-Breitensuche über alle Zustände)", lambda r: _hanoi_min(3), 7, "unabhängig: BFS")],
    "hanoi(n−1, start, hilf, ziel); grösste Scheibe start → ziel; hanoi(n−1, hilf, ziel, start). Start ist hier B (Mitte), Ziel C (rechts).",
    source="Serie 6, Aufgabe 3 (Mitschrift: »n=3 → 3 Plätze«); Lösung eigen")
_ex("SW6.4a", "Rekursionsbeziehung der Summe", "Bestimmen Sie für die rekursive Berechnung der Summe eine Big-Θ-Abschätzung.",
    lambda: rk.solve_recurrence([1], 1, {1: 1}),
    [E("T(n) = n für alle n (Iteration)", lambda r: [r.at(n) for n in range(1, 9)], [_t_iter([1], lambda m: 1, {1: 1}, n) for n in range(1, 9)], "eigene Rechnung: T(n) = T(n−1) + 1"),
     E("linear: T(n) = n", lambda r: str(r.solution), "n", "eigene Rechnung")],
    "Eigene Herleitung: T(n) = T(n−1) + c, T(1) = c. Die Beziehung in der PDF-Serie ist ein Bild und nicht lesbar. TODO: mit der Vorlesung abgleichen.",
    source="Serie 6, Aufgabe 4 (Beziehung eigene Annahme, TODO); Lösung eigen")
_ex("SW6.4b", "Rekursionsbeziehung der Fakultät", "Bestimmen Sie für die rekursive Berechnung der Fakultät eine Big-Θ-Abschätzung.",
    lambda: rk.solve_recurrence([1], 1, {1: 1}),
    [E("T(n) = n (je Aufruf eine Multiplikation)", lambda r: [r.at(n) for n in range(1, 9)], list(range(1, 9)), "eigene Rechnung: T(n) = T(n−1) + 1")],
    "Wie bei der Summe: ein Aufruf mit n−1 und konstanter Aufwand. TODO: Schrittzählung der Vorlesung abgleichen.",
    source="Serie 6, Aufgabe 4 (Beziehung eigene Annahme, TODO); Lösung eigen")
for _k, (_a, _b, _kk, _th) in {"a": (2, 2, 0, "Θ(n)"), "b": (2, 2, 1, "Θ(n log n)"), "c": (2, 2, 2, "Θ(n²)")}.items():
    _ex(f"SW6.5{_k}", f"T{_k.upper()}(n) = 2·T(n/2) + {'1' if _kk == 0 else 'n' if _kk == 1 else 'n²'}", f"Bestimmen Sie eine Big-Θ-Abschätzung für T(n) = 2·T(n/2) + {'1' if _kk == 0 else 'n' if _kk == 1 else 'n²'}, T(1) = 1.",
        (lambda a=_a, b=_b, kk=_kk: rk.master_theorem(a, b, kk)),
        [E(f"{_th}", lambda r: r.theta, _th, "Satz auf Seite 7 der Serie, Fall bᵏ " + ("< a" if _kk == 0 else "= a" if _kk == 1 else "> a")),
         E("T(2^j) stimmt mit der Rekursion überein", lambda r, a=_a, b=_b, kk=_kk: all(int(v) == _t_dc(a, b, kk, m) for m, v in r.values.items()), True, "unabhängig: Python-Rekursion"),
         E("T(n)/g(n) liegt zwischen 1 und 2 (n = 2^1 … 2^16)", lambda r, a=_a, b=_b, kk=_kk: all(1 <= _t_dc(a, b, kk, 2 ** j) / _g_theta(kk, j) <= 2 for j in range(1, 17)), True,
           "unabhängig: Θ-Probe mit g = n, n·log₂ n bzw. n²")],
        "Rekursionsbaum für n = 2ᵏ zeichnen: Ebene i hat 2ⁱ Knoten der Grösse n/2ⁱ.", source=f"Serie 6, Aufgabe 5 (Teil {_k}); Lösung eigen")
_ex("SW6.6", "mergeSort ist in Θ(n log n)", "Zeigen Sie, dass mergeSort in Θ(n log n) ist (merge: c·n Schritte, Annahme).",
    lambda: rk.master_theorem(2, 2, 1),
    [E("Θ(n log n)", lambda r: r.theta, "Θ(n log n)", "T(n) = 2T(n/2) + n: a = 2, bᵏ = 2"),
     E("T(2^j) = 2^j·(j + 1)", lambda r: all(int(v) == int(m) * (m.bit_length()) for m, v in r.values.items()), True, "von Hand: j + 1 Ebenen mit je n Schritten"),
     E("genaue Rekursion mit ⌈n/2⌉ + ⌊n/2⌋: n·log₂ n ≤ T(n) ≤ 2·n·log₂ n (2 ≤ n ≤ 1000)",
       lambda r: all(n * _math.log2(n) <= _t_merge(n) <= 2 * n * _math.log2(n) for n in range(2, 1001)), True, "unabhängig: Python-Rekursion")],
    "Ebenen: log₂ n + 1; auf jeder Ebene werden insgesamt n Elemente verschmolzen. Annahme: merge braucht c·n Schritte (steht nicht in der Serie).",
    source="Serie 6, Aufgabe 6; Lösung eigen")
_F7 = {"a": (4, 3, 2, "Θ(n²)"), "b": (2, 3, 4, "Θ(n⁴)"), "c": (16, 4, 2, "Θ(n² log n)"), "d": (4, 2, 0, "Θ(n²)"), "e": (4, 4, 1, "Θ(n log n)")}
for _k, (_a, _b, _kk, _th) in _F7.items():
    _w = "1" if _kk == 0 else "n" if _kk == 1 else f"n{'²³⁴'[_kk - 2]}"
    _ex(f"SW6.7{_k}", f"T(n) = {_a}·T(n/{_b}) + {_w}", f"Bestimmen Sie mit dem Satz eine Big-Θ-Abschätzung für T(n) = {_a}·T(n/{_b}) + {_w}, T(1) = 1.",
        (lambda a=_a, b=_b, kk=_kk: rk.master_theorem(a, b, kk)),
        [E(_th, lambda r: r.theta, _th, "Satz auf Seite 7 der Serie: bᵏ " + ("<" if _b ** _kk < _a else "=" if _b ** _kk == _a else ">") + " a"),
         E("Fall nach bᵏ ⋚ a", lambda r, a=_a, b=_b, kk=_kk: r.case, (1 if _b ** _kk < _a else 2 if _b ** _kk == _a else 3), "von Hand"),
         E("T(b^j) stimmt mit der Rekursion überein", lambda r, a=_a, b=_b, kk=_kk: all(int(v) == _t_dc(a, b, kk, m) for m, v in r.values.items()), True, "unabhängig: Python-Rekursion")],
        "b^k mit a vergleichen: kleiner → Θ(n^(log_b a)), gleich → Θ(n^k log n), grösser → Θ(n^k).", source=f"Serie 6, Aufgabe 7{_k}; Lösung eigen")
_F8 = {  # Teil: (c, F, Anfangswerte, Formel, Text der Beziehung, Text der Lösung)
    "a": ([5], 0, {0: 4}, lambda n: 4 * 5 ** n, "T(n) = 5·T(n−1), T(0) = 4", "T(n) = 4·5ⁿ"),
    "b": ([6, -9], 0, {0: 1, 1: 6}, lambda n: (1 + n) * 3 ** n, "T(n) = 6·T(n−1) − 9·T(n−2), T(0) = 1, T(1) = 6", "T(n) = (1 + n)·3ⁿ (doppelte Wurzel 3)"),
    "c": ([1, 2], 0, {0: 2, 1: 7}, lambda n: 3 * 2 ** n - (-1) ** n, "T(n) = T(n−1) + 2·T(n−2), T(0) = 2, T(1) = 7", "T(n) = 3·2ⁿ − (−1)ⁿ (Wurzeln 2 und −1)"),
    "d": ([3], "2**n", {1: 3}, lambda n: _Fr(7, 3) * 3 ** n - 2 ** (n + 1), "T(n) = 3·T(n−1) + 2ⁿ, T(1) = 3", "T(n) = 7/3·3ⁿ − 2ⁿ⁺¹"),
    "e": ([5, -6], "7*n", {0: 1, 1: 15}, lambda n: -33 * 2 ** n + _Fr(87, 4) * 3 ** n + _Fr(7, 2) * n + _Fr(49, 4),
          "T(n) = 5·T(n−1) − 6·T(n−2) + 7n, T(0) = 1, T(1) = 15", "T(n) = −33·2ⁿ + 87/4·3ⁿ + 7n/2 + 49/4"),
}
_FN8 = {"a": lambda n: 0, "b": lambda n: 0, "c": lambda n: 0, "d": lambda n: 2 ** n, "e": lambda n: 7 * n}
for _k, (_c, _f, _i, _fn, _rec, _txt) in _F8.items():
    _ex(f"SW6.8{_k}", f"Rekursionsbeziehung: {_rec}", f"Bestimmen Sie die Auflösung der Rekursionsbeziehung {_rec}.",
        (lambda c=_c, f=_f, i=_i: rk.solve_recurrence(c, f, i)),
        [E("Formel stimmt mit Iteration der Rekursion überein (bis n = 12)", lambda r, c=_c, i=_i, k=_k: all(_Fr(str(r.at(n))) == _t_iter(c, _FN8[k], i, n) for n in range(max(i), 13)), True, "unabhängig: Iteration mit Brüchen"),
         E("Formel von Hand hergeleitet", lambda r, fn=_fn, i=_i: all(_Fr(str(r.at(n))) == _Fr(fn(n)) for n in range(min(i), 13)), True, _txt)],
        "Charakteristische Gleichung (Satz 1), bei inhomogen Ansatz für Tₚ (Satz 2), Konstanten aus den Anfangswerten.", source=f"Serie 6, Aufgabe 8{_k}; Lösung eigen: {_txt}")

# -- Beispiele aus der Vorlesung / Mitschrift -------------------------------------------------------------------------------------------
_ex("SW6.B1", "mergeSort: Rekursionsbaum mit Rückgabewerten", "Wie kommt die sortierte Liste im Baum zustande?",
    lambda: rk.recursion_tree("mergeSort", [4, 6, 5, 1]),
    [E("Wurzel gibt [1, 4, 5, 6] zurück", lambda r: r.value, [1, 4, 5, 6], "Python sorted()"),
     E("7 Aufrufe", lambda r: r.calls, 7, "von Hand: 1 + 2 + 4")],
    "Base Case: Länge 1. Dann von unten nach oben verschmelzen.", source="Serie 6, Aufgabe 2 (Mitschrift: »Base Case = hat die Liste die Länge 1?«)")
_ex("SW6.B2", "Hanoi: Zuganzahl 2ⁿ − 1", "Wie viele Züge braucht der Turm mit n Scheiben?",
    lambda: rk.solve_recurrence([2], 1, {1: 1}),
    [E("T(n) = 2ⁿ − 1 (Iteration)", lambda r: [r.at(n) for n in range(1, 11)], [2 ** n - 1 for n in range(1, 11)], "von Hand: T(n) = 2T(n−1) + 1"),
     E("n = 64 (Legende der Serie): 2⁶⁴ − 1 Züge", lambda r: r.at(64), 2 ** 64 - 1, "von Hand")],
    "T(n) = 2·T(n−1) + 1: die n−1 Scheiben zweimal, dazu ein Zug.", source="Serie 6, Aufgabe 3 (Zuganzahl; Rekursionsbeziehung eigene Herleitung)")


# ==========================================================================
# Serie 7 — Mathematische Induktion
# ==========================================================================
# In den Unterlagen steht nur die Aufgabenstellung (keine Musterlösung). Die Beweise sind eigene Rechnungen; die Soll-Werte
# stammen aus unabhängigen Python-Schleifen (Summen, Reste, Brute Force), nicht aus dem Modul.
import random as _random


def _parkett_ok(grid, hole):
    """Jedes Feld ausser hole genau einmal, jede Fliese = 3 Felder eines 2×2-Blocks (ein Winkel)."""
    n = len(grid)
    fliesen = {}
    for r in range(n):
        for c in range(n):
            if (r, c) == hole:
                if grid[r][c] != 0:
                    return False
            else:
                fliesen.setdefault(grid[r][c], []).append((r, c))
    return 0 not in fliesen and all(
        len(v) == 3 and max(p[0] for p in v) - min(p[0] for p in v) == 1 and max(p[1] for p in v) - min(p[1] for p in v) == 1
        for v in fliesen.values())


def _springer_ok(weg, n):
    """Nur Springerzüge, alle n² Felder kommen vor."""
    return (all(abs(a[0] - b[0]) * abs(a[1] - b[1]) == 2 for a, b in zip(weg, weg[1:]))
            and set(weg) == {(r, c) for r in range(n) for c in range(n)})


_SW7 = {  # Aufgabe: (Titel, Aufgabentext, Summand, Formel, Grenzen, Python-Schleife als Gegenprobe)
    "1": ("Summe mit Startwert s und Schrittweite d", "Ist summe(s, n, d) = n*s + n*(n-1)/2*d eine korrekte Implementierung für s + (s+d) + (s+2d) + … + (s+(n−1)d)?",
          "s + i*d", "n*s + n*(n-1)/2*d", dict(first=0, last="n-1"), lambda n: all(sum(s + k * d for k in range(n)) * 2 == 2 * n * s + n * (n - 1) * d for s in (-3, 0, 4) for d in (-2, 0, 5))),
    "2": ("Geometrische Summe", "Zeigen Sie mit schwacher Induktion die Korrektheit von summe(s, n, q) = s*(q**n-1)/(q-1) für s + sq + sq² + … + sq^(n−1).",
          "s*q**i", "s*(q**n - 1)/(q - 1)", dict(first=0, last="n-1"), lambda n: all(sum(s * q ** k for k in range(n)) * (q - 1) == s * (q ** n - 1) for s in (-3, 1, 4) for q in (-2, 2, 3, 5))),
    "3": ("Summe der Quadratzahlen", "Zeigen Sie mit schwacher Induktion die Korrektheit von summQuad(n) = n*(n+1)*(2*n+1)/6 für 1² + 2² + … + n².",
          "i**2", "n*(n+1)*(2*n+1)/6", {}, lambda n: sum(k * k for k in range(1, n + 1)) * 6 == n * (n + 1) * (2 * n + 1)),
    "4": ("Summe der ungeraden Zahlen", "Zeigen Sie mit schwacher Induktion die Korrektheit von summe(s, n, q) = n**2 für 1 + 3 + 5 + … + (2n−1).",
          "2*i - 1", "n**2", {}, lambda n: sum(2 * k - 1 for k in range(1, n + 1)) == n * n),
}
for _k, (_t, _task, _term, _closed, _kw, _loop) in _SW7.items():
    _ex(f"SW7.{_k}", _t, _task, (lambda t=_term, c=_closed, kw=_kw: ind.prove_sum(t, c, **kw)),
        [E("Verankerung und Induktionsschritt gelingen", lambda r: (r.anchor_ok, r.step_ok, r.valid), (True, True, True), "eigene Rechnung, Induktionsschritt algebraisch"),
         E("Induktionsschritt: Differenz = 0", lambda r: r.difference, 0, "von Hand umgeformt"),
         E("Gegenprobe: Schleife und Formel stimmen für n = 1 … 40 überein", lambda r, f=_loop: all(f(n) for n in range(1, 41)), True, "unabhängig: Python-Schleife"),
         E("Probe im Rechenweg ohne Gegenbeispiel", lambda r: r.counterexample, None, "Summe ausgerechnet")],
        "P(n) aufstellen, Verankerung mit n₀ nachrechnen, im Schritt die Induktionsvoraussetzung einsetzen und die rechte Seite von P(n+1) herausbekommen.",
        source=f"Serie 7, Aufgabe {_k}; Lösung eigen" + ("; die Serie nennt den Algorithmus summe(s, n, q), gemeint ist n**2" if _k == "4" else ""))
_ex("SW7.B1", "Summe mit d und s, falsche Formel", "Wäre n*s + n*(n+1)/2*d (statt n−1) auch korrekt? (Gegenprobe zu Aufgabe 1)",
    lambda: ind.prove_sum("s + i*d", "n*s + n*(n+1)/2*d", first=0, last="n-1"),
    [E("kein Beweis möglich", lambda r: r.valid, False, "von Hand: n = 1 gibt 2s statt s"),
     E("Gegenbeispiel schon bei n = 1", lambda r: r.counterexample, 1, "von Hand")],
    "Wenn die Verankerung schon falsch ist, ist die Behauptung falsch; der Schritt allein genügt nicht.", source="Serie 7, Aufgabe 1 (Gegenprobe, eigene Variante); Lösung eigen")
_ex("SW7.5", "while-Schleife mit 8ⁿ − 3ⁿ terminiert nie", "Zeigen Sie mit schwacher Induktion, dass while (8**n - 3**n) % 5 == 0 nicht terminiert.",
    lambda: ind.prove_divisible(8, 3, 5),
    [E("Verankerung (n = 0) und Schritt gelingen", lambda r: (r.anchor_ok, r.step_ok, r.valid), (True, True, True), "eigene Rechnung: 8ⁿ⁺¹ − 3ⁿ⁺¹ = 8·(8ⁿ − 3ⁿ) + 5·3ⁿ"),
     E("Bedingung ist für n = 0 … 499 wahr", lambda r: all((8 ** n - 3 ** n) % 5 == 0 for n in range(500)), True, "unabhängig: Python-Schleife")],
    "P(n): 5 teilt 8ⁿ − 3ⁿ. Umformen: 8ⁿ⁺¹ − 3ⁿ⁺¹ = 8·(8ⁿ − 3ⁿ) + 5·3ⁿ.", source="Serie 7, Aufgabe 5; Lösung eigen")
_ex("SW7.6", "while-Schleife mit 9ⁿ mod 10 terminiert nie", "Zeigen Sie mit schwacher Induktion, dass while 9**n%10 == 1 or 9**n%10 == 9 nicht terminiert.",
    lambda: ind.prove_residue(9, 10, [1, 9]),
    [E("Verankerung (n = 0: Rest 1) und Schritt gelingen", lambda r: (r.anchor_ok, r.step_ok, r.valid), (True, True, True), "eigene Rechnung: 9·1 = 9, 9·9 = 81 → 1"),
     E("Rest ist für n = 0 … 499 immer 1 oder 9", lambda r: all(pow(9, n, 10) in (1, 9) for n in range(500)), True, "unabhängig: Python pow(9, n, 10)")],
    "P(n): 9ⁿ mod 10 ∈ {1, 9}. Im Schritt beide Fälle einzeln: 9·1 = 9, 9·9 = 81 ≡ 1.", source="Serie 7, Aufgabe 6; Lösung eigen")
_ex("SW7.7", "while-Schleife mit 2ⁿ mod 7 terminiert nie", "Zeigen Sie mit schwacher Induktion, dass while 2**n%7 == 1 or 2**n%7 == 2 or 2**n%7 == 4 nicht terminiert.",
    lambda: ind.prove_residue(2, 7, [1, 2, 4]),
    [E("Verankerung (n = 0: Rest 1) und Schritt gelingen", lambda r: (r.anchor_ok, r.step_ok, r.valid), (True, True, True), "eigene Rechnung: 2·1 = 2, 2·2 = 4, 2·4 = 8 ≡ 1"),
     E("Rest ist für n = 0 … 499 immer 1, 2 oder 4", lambda r: all(pow(2, n, 7) in (1, 2, 4) for n in range(500)), True, "unabhängig: Python pow(2, n, 7)")],
    "P(n): 2ⁿ mod 7 ∈ {1, 2, 4}. Drei Fälle im Schritt.", source="Serie 7, Aufgabe 7; Lösung eigen")
_ex("SW7.8", "Parkettierung mit Winkel-Fliesen", "findeÜberdeckung(n): Parkettierung eines 2ⁿ × 2ⁿ-Schachbretts mit Winkel-Fliesen, ein Feld bleibt frei. Zeigen Sie mit schwacher Induktion, dass das immer geht (hier n = 3, freies Feld (5, 2)).",
    lambda: ind.tile_board(3, (5, 2)),
    [E("21 = (4³ − 1)/3 Fliesen", lambda r: r.tiles, (4 ** 3 - 1) // 3, "von Hand"),
     E("alle Felder ausser (5, 2) genau einmal, jede Fliese ein Winkel", lambda r: _parkett_ok(r.grid, r.hole), True, "unabhängig nachgeprüft"),
     E("jedes der 64 Felder kann das freie sein", lambda r: all(_parkett_ok(ind.tile_board(3, (a, b)).grid, (a, b)) for a in range(8) for b in range(8)), True, "unabhängig nachgeprüft")],
    "Brett in vier Quadrate teilen, eine Fliese in die Mitte, dann viermal dasselbe mit n−1 (Induktionsschritt = Rekursion).", source="Serie 7, Aufgabe 8; Lösung eigen")
_ex("SW7.9", "Springerweg über alle Felder (optional)", "findeWeg(n): ein Weg für einen Springer auf einem n×n-Brett (n ≥ 4), der jedes Feld mindestens einmal besucht (hier n = 5).",
    lambda: ind.knight_walk(5),
    [E("nur Springerzüge, alle 25 Felder besucht", lambda r: _springer_ok(r.path, 5), True, "unabhängig nachgeprüft"),
     E("auch n = 4 … 10 gelingen", lambda r: all(_springer_ok(ind.knight_walk(m).path, m) for m in range(4, 11)), True, "unabhängig nachgeprüft")],
    "Der Weg wird konstruiert und geprüft; der Induktionsbeweis selbst (Rand um ein Brett legen) ist nicht ausgearbeitet. TODO: mit der Vorlesung abgleichen.", kind="optional",
    source="Serie 7, Aufgabe 9 (optional); Lösung eigen, Beweis TODO")
_ex("SW7.10", "Zwei- und Fünffränkler (starke Induktion)", "münzen(n): für n ≥ 4 Franken Anzahlen a, b ≥ 0 von Zwei- und Fünffränklern mit 2a + 5b = n. Zeigen Sie mit starker Induktion, dass es sie immer gibt (hier n = 11).",
    lambda: ind.coins(11),
    [E("11 = 3·2 + 1·5", lambda r: (r.a, r.b), (3, 1), "von Hand"),
     E("für n = 4 … 300 gibt es eine Zerlegung", lambda r: all(2 * ind.coins(n).a + 5 * ind.coins(n).b == n and ind.coins(n).a >= 0 and ind.coins(n).b >= 0 for n in range(4, 301)), True, "unabhängig nachgerechnet"),
     E("von 1 bis 3 geht nur 2 (1 und 3 nicht)", lambda r: [n for n in range(1, 4) if any(2 * a + 5 * b == n for a in range(3) for b in range(2))], [2], "Brute Force")],
    "Zwei Verankerungen P(4), P(5). Schritt: n+1 ≥ 6 aus n−1 ≥ 4 durch einen Zweifränkler mehr (starke Induktion).", source="Serie 7, Aufgabe 10; Lösung eigen")
_ex("SW7.11", "Korrektheit von quickSort (starke Induktion)", "Zeigen Sie mit starker Induktion die Korrektheit von quickSort (Pivot zufällig; hier mit A = [4, 6, 5, 1, 7, 4, 3, 1] ausgeführt).",
    lambda: ind.quick_sort([4, 6, 5, 1, 7, 4, 3, 1], pivot="first"),
    [E("sortierte Liste", lambda r: r.value, [1, 1, 3, 4, 4, 5, 6, 7], "Python sorted()"),
     E("jede Teilliste ist kürzer als die Eingabe (starke Induktion)", lambda r: all(len(k.children[0].value) + len(k.children[1].value) == len(k.value) - 1 for k in r.nodes if k.children), True, "von Hand: |L| + |R| = n"),
     E("200 zufällige Listen mit zufälligem Pivot", lambda r: (lambda rng: all(ind.quick_sort(a, seed=rng.random()).value == sorted(a) for a in ([rng.randint(-5, 5) for _ in range(rng.randint(1, 20))] for _ in range(200))))(_random.Random(7)), True, "unabhängig: Python sorted()")],
    "L und R sind kürzer als A, darum darf P für alle kleineren Längen benutzt werden; L < Pivot ≤ R.", source="Serie 7, Aufgabe 11; Lösung eigen")


# ==========================================================================
# Serie 8 — Grundlegende Zähltechniken
# ==========================================================================
# In den Unterlagen steht nur die Aufgabenstellung (keine Musterlösung). Die Soll-Werte sind eigene Rechnungen, unabhängig mit
# Python (math, itertools, Brute Force) bestimmt.
import itertools as _it

_fa = _math.factorial
_cnt = lambda r: r.count      # noqa: E731


def _x(id, title, task, call, soll, quelle, hint, extra=(), source=""):
    """Aufgabe der Serie 8: Anzahl (`count`) gegen den unabhängig gerechneten Wert; `extra` = weitere Erwartungen."""
    _ex(id, title, task, call, [E(f"{_fmt_zahl(soll)}", _cnt, soll, quelle), *extra], hint, source=source)


def _wege_ueber(rechts, hoch, punkt):
    """Alle kürzesten Wege (Wörter aus R und O) ablaufen und die zählen, die über ``punkt`` führen."""
    n = 0
    for pos in _it.combinations(range(rechts + hoch), rechts):
        x = y = 0
        trifft = (x, y) == punkt
        for t in range(rechts + hoch):
            x, y = (x + 1, y) if t in pos else (x, y + 1)
            trifft = trifft or (x, y) == punkt
        n += trifft
    return n


def _fmt_zahl(v):
    return f"{v:,}".replace(",", "’")


_x("SW8.1", "8-Bit-Datenworte mit genau 2 Einsen", "Wie viele Datenworte der Länge 8 Bit gibt es, die genau 2 Einsen enthalten?",
   lambda: zl.count_bitwords(8, ones=2), 28, "Brute Force über alle 256 Bytes",
   "Partition nach den Stellen der beiden Einsen: C(8, 2) = 8·7/2.",
   [E("Brute Force: alle 256 Wörter durchzählen", lambda r: sum(1 for w in range(256) if bin(w).count("1") == 2), 28, "unabhängig")],
   source="Serie 8, Aufgabe 1; Lösung eigen")
_x("SW8.2", "64-Bit-Datenworte mit genau 2 Einsen", "Wie viele Datenworte der Länge 64 Bit gibt es, die genau 2 Einsen enthalten?",
   lambda: zl.count_bitwords(64, ones=2), 2016, "von Hand: 64·63/2", "Wie Aufgabe 1: C(64, 2).", source="Serie 8, Aufgabe 2; Lösung eigen")
_x("SW8.3", "16-Bit-Datenworte", "Wie viele Datenworte der Länge 16 Bit gibt es maximal?",
   lambda: zl.count_bitwords(16), 65536, "Python 2**16", "Produktregel: 2·2·…·2 (16 Mal).", source="Serie 8, Aufgabe 3; Lösung eigen")
_x("SW8.4", "URLs der Länge 7", "Wie viele URLs der Länge 7 gibt es, wenn Ziffern, Gross- und Kleinbuchstaben zulässige Zeichen sind?",
   lambda: zl.product_rule(*[62] * 7), 62 ** 7, "Python 62**7 = 3 521 614 606 208", "10 + 26 + 26 = 62 Zeichen (Summenregel), sieben Stellen (Produktregel).",
   source="Serie 8, Aufgabe 4; Lösung eigen")
_x("SW8.5", "MAC-Adressen", "Wie viele verschiedene MAC-Adressen gibt es (sechs Paare hexadezimaler Ziffern)?",
   lambda: zl.count_variations(16, 12, repetition=True), 16 ** 12, "Python 16**12 = 2**48",
   "Zwölf hexadezimale Stellen, je 16 Möglichkeiten; die Doppelpunkte zählen nicht.",
   [E("= 2⁴⁸", _cnt, 2 ** 48, "von Hand: 16 = 2⁴")], source="Serie 8, Aufgabe 5; Lösung eigen")
_ex("SW8.6", "Mächtigkeit der Potenzmenge", "Wie gross ist für eine endliche Menge A die Kardinalität von P(A)? (Zuordnung zu Bitwörtern, hier |A| = 2 mit {schwarz, weiss})",
    lambda: zl.count_subsets(objects=["schwarz", "weiss"]),
    [E("|P({schwarz, weiss})| = 4", _cnt, 4, "Beispiel der Serie: { }, {schwarz}, {weiss}, {schwarz, weiss}"),
     E("allgemein 2ⁿ für n = 0 … 10 (alle Teilmengen aufgezählt)", lambda r: all(zl.count_subsets(n).count == sum(1 for k in range(n + 1) for _ in _it.combinations(range(n), k)) for n in range(11)), True, "unabhängig: itertools")],
    "Jedem Element ein Bit: drin = 1. Teilmengen ↔ Bitwörter (bijektiv), also 2ⁿ.", source="Serie 8, Aufgabe 6; Lösung eigen")
_x("SW8.7", "Handshakes unter 1000 Rechnern", "Wie viele Verbindungen zwischen zwei verschiedenen Rechnern müssen bei 1000 Rechnern insgesamt aufgebaut werden?",
   lambda: zl.assignment_rule(1000 * 999, 2), 1000 * 999 // 2, "von Hand: 1000·999/2",
   "Geordnete Paare 1000·999, jede Verbindung kommt zweimal vor (Zuordnungsregel mit k = 2) = C(1000, 2).",
   [E("= C(1000, 2)", _cnt, _math.comb(1000, 2), "math.comb")], source="Serie 8, Aufgabe 7; Lösung eigen")
_A8 = sum(62 ** k for k in range(6, 9))
_x("SW8.8a", "Passwörter mit 6 bis 8 Zeichen", "Ein Passwort besteht aus sechs bis acht Zeichen (Kleinbuchstaben, Grossbuchstaben, Ziffern). Wie viele gibt es?",
   lambda: zl.sum_rule(*[zl.product_rule(*[62] * k).count for k in (6, 7, 8)]), _A8, "Python 62**6 + 62**7 + 62**8",
   "Nach der Länge aufteilen (Summenregel), je Länge 62ᵏ (Produktregel).", source="Serie 8, Aufgabe 8 a; Lösung eigen")
_x("SW8.8b", "Passwörter mit mindestens einer Ziffer", "Wie viele dieser Passwörter enthalten mindestens eine Ziffer?",
   lambda: zl.complement_rule(_A8, sum(52 ** k for k in range(6, 9))), _A8 - sum(52 ** k for k in range(6, 9)), "Python: alle minus ohne Ziffer (52 Buchstaben)",
   "Gegenteil zählen: alle Passwörter minus die ohne Ziffer (nur 52 Buchstaben).", source="Serie 8, Aufgabe 8 b; Lösung eigen")
_x("SW8.9", "EuroMillions-Datei", "Alle gültigen Einzeltipps (5 aus 50, 2 Sterne aus 12) stehen zeilenweise in einer Datei, eine Zeile hat 29 Byte. Wie viel Speicherplatz braucht die Datei?",
   lambda: zl.product_rule(zl.count_combinations(50, 5).count, zl.count_combinations(12, 2).count, 29), _math.comb(50, 5) * _math.comb(12, 2) * 29,
   "Python math.comb: 139 838 160 Zeilen · 29 Byte = 4 055 306 640 Byte",
   "Produktregel: C(50, 5) Zahlenwahlen mal C(12, 2) Sternwahlen mal 29 Byte je Zeile; die Reihenfolge der Zahlen ist egal. ≈ 3,78 GiB.",
   source="Serie 8, Aufgabe 9; Lösung eigen")
_x("SW8.10", "42 Threads auf 4 Prozessoren", "Ein Betriebssystem muss 42 Kernel-Threads 4 Prozessoren zuordnen; nur die Anzahl je Prozessor zählt. Wie viele Verteilungen sind theoretisch möglich?",
   lambda: zl.count_combinations(4, 42, repetition=True), 14190, "Brute Force: a + b + c ≤ 42, vierter Prozessor = Rest",
   "Kombinationen mit Wiederholungen: 42 Stück aus 4 Sorten, C(45, 42) = C(45, 3).",
   [E("Brute Force über (a, b, c, d) mit Summe 42", lambda r: sum(1 for a in range(43) for b in range(43 - a) for c in range(43 - a - b)), 14190, "unabhängig")],
   source="Serie 8, Aufgabe 10; Lösung eigen")
_x("SW8.11", "Unleserliches WLAN-Passwort", "Im Passwort a154bc0401011 ist 1 entweder 1, l oder I, und 0 entweder 0 oder O. Wie viele Passwörter müssen getestet werden, bevor alle Möglichkeiten ausgeschöpft sind?",
   lambda: zl.product_rule(*[3] * "a154bc0401011".count("1"), *[2] * "a154bc0401011".count("0")), 648, "von Hand: vier Einsen, drei Nullen: 3⁴·2³",
   "Produktregel: vier Stellen mit 3 Möglichkeiten, drei Stellen mit 2. TODO: ob die richtige Möglichkeit mitzählt (648) oder 647 Fehlversuche gemeint sind, mit der Vorlesung abgleichen.",
   [E("Zeichen im Passwort: vier ›1‹, drei ›0‹", lambda r: ("a154bc0401011".count("1"), "a154bc0401011".count("0")), (4, 3), "von Hand ausgezählt")],
   source="Serie 8, Aufgabe 11; Lösung eigen")
_W = "EEEEAEACCEBEBBAACBDDBDBABCBCB"
_ex("SW8.12a", "Warteschlangen: alle", "Wie viele verschiedene Warteschlangen gibt es bei 5 Paketen A, 9 B, 5 C, 3 D und 7 E?",
    lambda: zl.count_permutations(repeats=[5, 9, 5, 3, 7]),
    [E("29!/(5!·9!·5!·3!·7!)", _cnt, _fa(29) // (_fa(5) * _fa(9) * _fa(5) * _fa(3) * _fa(7)), "Python math.factorial"),
     E("Beispiel-Warteschlange hat 29 Pakete mit den richtigen Anzahlen", lambda r: (len(_W), [_W.count(x) for x in "ABCDE"]), (29, [5, 9, 5, 3, 7]), "von Hand ausgezählt")],
    "Permutationen mit Wiederholungen: n!/(s₁!·…·s_k!).", source="Serie 8, Aufgabe 12 a; Lösung eigen")
_ex("SW8.12b", "Warteschlangen: alle A nebeneinander", "Bei wie vielen Warteschlangen stehen alle fünf Pakete mit Adresse A nebeneinander?",
    lambda: zl.count_permutations(repeats=[1, 9, 5, 3, 7]),
    [E("25!/(9!·5!·3!·7!)", _cnt, _fa(25) // (_fa(9) * _fa(5) * _fa(3) * _fa(7)), "Python math.factorial"),
     E("Brute Force am Modell 2 A, 2 B, 1 C: A-Block ↔ 4!/2! = 12 Anordnungen", lambda r: sum(1 for x in set(_it.permutations("AABBC")) if "AA" in "".join(x)), 12, "unabhängig: itertools")],
    "Die fünf A zu einem Block zusammenfassen: 1 Block und 24 andere Pakete, also 25 Plätze.", source="Serie 8, Aufgabe 12 b; Lösung eigen")
_ex("SW8.12c", "Warteschlangen: je Adresse nebeneinander", "Bei wie vielen Warteschlangen stehen alle Pakete mit gleicher Adresse nebeneinander?",
    lambda: zl.count_permutations(5),
    [E("5! = 120", _cnt, 120, "von Hand: fünf Blöcke in beliebiger Reihenfolge"),
     E("Brute Force am Modell AABBC: 3! = 6", lambda r: sum(1 for x in set(_it.permutations("AABBC")) if "AA" in "".join(x) and "BB" in "".join(x)), 6, "unabhängig: itertools")],
    "Jede Adresse bildet einen Block: nur die Reihenfolge der 5 Blöcke zählt.", source="Serie 8, Aufgabe 12 c; Lösung eigen")
_x("SW8.13", "32-Bit-Datenworte mit höchstens 8 Einsen", "Wie viele 32-Bit-Datenworte mit höchstens 8 Einsen gibt es?",
   lambda: zl.count_bitwords(32, at_most=8), sum(_math.comb(32, j) for j in range(9)), "Python: Σ math.comb(32, j), j = 0 … 8 = 15 033 173",
   "Nach der Anzahl j der Einsen aufteilen (Summenregel), je j: C(32, j).", source="Serie 8, Aufgabe 13; Lösung eigen")
_x("SW8.14a", "Verbindungen im Neuronalen Netz", "Netz mit Schichten 10, 20, 15 und 3 Neuronen, je Neuron mit allen der nächsten Schicht verbunden. Wie viele Verbindungen hat es?",
   lambda: zl.sum_rule(zl.product_rule(10, 20).count, zl.product_rule(20, 15).count, zl.product_rule(15, 3).count), 545, "von Hand: 200 + 300 + 45",
   "Je Schichtpaar die Produktregel, die drei Paare addieren (Summenregel).", source="Serie 8, Aufgabe 14 a; Lösung eigen")
_x("SW8.14b", "Wege durchs Neuronale Netz", "Wie viele Wege gibt es von einem Neuron im Input Layer zu einem Neuron im Output Layer?",
   lambda: zl.product_rule(20, 15), 300, "von Hand: 20 Wege über First Hidden, dann 15 über Second Hidden",
   "Für ein festes Paar Input/Output: je ein Neuron aus den beiden Hidden Layern (Produktregel). TODO: gefragt sein könnten auch alle Paare (10·300·3 = 9000), mit der Vorlesung abgleichen.",
   source="Serie 8, Aufgabe 14 b; Lösung eigen (Deutung TODO)")
_x("SW8.15", "Ungerade 7-stellige Zahlen aus 1, 2, 3, 3, 0, 0, 0", "Wie viele Zahlen müssten mit den Ziffern 1, 2, 3, 3, 0, 0, 0 in der Datei stehen (alle ungeraden siebenstelligen Zahlen aus genau diesen Ziffern, keine führende 0)?",
   lambda: zl.sum_rule(
       zl.complement_rule(zl.count_permutations(repeats=[1, 2, 3]).count, zl.count_permutations(repeats=[1, 2, 2]).count).count,
       zl.complement_rule(zl.count_permutations(repeats=[1, 1, 1, 3]).count, zl.count_permutations(repeats=[1, 1, 1, 2]).count).count),
   len({"".join(p) for p in _it.permutations("1233000") if p[0] != "0" and p[-1] in "13"}), "Brute Force: alle Anordnungen von 1233000, erste Ziffer ≠ 0, letzte 1 oder 3 (90)",
   "Nach der letzten Ziffer aufteilen (1 oder 3). Je Fall: Anordnungen der übrigen sechs Ziffern minus die mit führender 0.",
   source="Serie 8, Aufgabe 15; Lösung eigen")
_x("SW8.16", "6 Datenworte auf 9 Register", "Auf wie viele Arten können 6 verschiedene 64-Bit-Datenworte auf 9 freie Register verteilt werden?",
   lambda: zl.count_variations(9, 6), 9 * 8 * 7 * 6 * 5 * 4, "von Hand: 9·8·7·6·5·4 = 60 480",
   "Variationen ohne Wiederholungen: jedes Register nimmt höchstens ein Datenwort auf; die Datenworte sind verschieden, also zählt die Reihenfolge der Wahl.",
   source="Serie 8, Aufgabe 16; Lösung eigen")
_x("SW8.17", "Unidirektionale Verbindungen im Switch", "Ein Switch hat 50 Ethernet-Ports. Wie viele unidirektionale Verbindungen sind maximal möglich?",
   lambda: zl.count_variations(50, 2), 50 * 49, "von Hand: 50·49 = 2450", "Variationen ohne Wiederholungen: Sender und Empfänger, zwei verschiedene Ports, Richtung zählt.",
   source="Serie 8, Aufgabe 17; Lösung eigen")
_x("SW8.18", "5 von 8 Dateien verschlüsseln", "Auf wie viele Arten kann man 5 von 8 Dateien je mit einem anderen Passwort verschlüsseln, wenn 8 verschiedene Passwörter zur Verfügung stehen?",
   lambda: zl.product_rule(zl.count_combinations(8, 5).count, zl.count_variations(8, 5).count), _math.comb(8, 5) * _math.perm(8, 5), "Python: C(8, 5)·8·7·6·5·4 = 56·6720 = 376 320",
   "Erst die 5 Dateien wählen (Kombination), dann jeder ein anderes Passwort (Variation ohne Wiederholungen); Produktregel.",
   source="Serie 8, Aufgabe 18; Lösung eigen")
_x("SW8.19a", "9 Programme auf 3 Rechner, ohne Vorgaben", "Es müssen 9 verschiedene Programme auf 3 Rechner verteilt werden. Auf wie viele Arten geht das, wenn keine Vorgaben gemacht werden?",
   lambda: zl.count_variations(3, 9, repetition=True), 3 ** 9, "Python 3**9 = 19 683", "Jedes Programm hat 3 Rechner zur Wahl: Produktregel, 3⁹.",
   source="Serie 8, Aufgabe 19 a; Lösung eigen")
_x("SW8.19b", "9 Programme, je Rechner drei", "… wenn auf jedem Rechner drei Programme laufen sollen?",
   lambda: zl.count_permutations(repeats=[3, 3, 3]), _fa(9) // _fa(3) ** 3, "Python: 9!/(3!)³ = 1680; Brute Force unten",
   "Wörter aus je drei R₁, R₂, R₃ (Rechner je Programm): Permutationen mit Wiederholungen 9!/(3!·3!·3!).",
   [E("Brute Force: Verteilungen {0,1,2}⁹ mit je drei Treffern", lambda r: sum(1 for g in _it.product(range(3), repeat=9) if all(g.count(i) == 3 for i in range(3))), 1680, "unabhängig")],
   source="Serie 8, Aufgabe 19 b; Lösung eigen")
_x("SW8.19c", "9 Programme, jeder Rechner mindestens eines", "… wenn auf jedem Rechner mindestens ein Programm laufen soll?",
   lambda: zl.count_surjections(9, 3), 18150, "Brute Force: Verteilungen {0,1,2}⁹, bei denen alle drei Rechner vorkommen",
   "Alle 3⁹ minus die Verteilungen mit einem leeren Rechner (Siebformel, nicht in der Serie): 3⁹ − 3·2⁹ + 3. TODO: Herleitung der Vorlesung abgleichen.",
   [E("Brute Force: alle drei Rechner kommen vor", lambda r: sum(1 for g in _it.product(range(3), repeat=9) if len(set(g)) == 3), 18150, "unabhängig")],
   source="Serie 8, Aufgabe 19 c; Lösung eigen (Siebformel, TODO)")
_ex("SW8.20a", "Kürzeste Wege A → B im Router-Gitter", "35 Router bilden ein 7×5-Gitter; A unten links, B oben rechts. Wie viele kürzeste Wege mit geringstem Hop-Count gibt es von A nach B?",
    lambda: zl.lattice_paths(6, 4),
    [E("C(10, 4) = 210", _cnt, 210, "von Hand: 6 Schritte nach rechts, 4 nach oben"),
     E("Brute Force: alle Wörter aus 6 R und 4 O", lambda r: sum(1 for w in _it.combinations(range(10), 6)), 210, "unabhängig: itertools")],
    "Jeder kürzeste Weg = Wort aus 6 R und 4 O (10 Schritte); Wahl der 6 Stellen für R: C(10, 6).", source="Serie 8, Aufgabe 20 a; Lösung eigen (Router C: dritte Spalte von links, dritte Reihe von unten)")
_ex("SW8.20b", "… über den Router C", "Wie viele dieser Wege führen über den Router C (zwei nach rechts, zwei nach oben von A)?",
    lambda: zl.lattice_paths(6, 4, via=(2, 2)),
    [E("C(4, 2)·C(6, 2) = 6·15 = 90", _cnt, 90, "von Hand: A → C 6 Wege, C → B 15 Wege"),
     E("Brute Force: alle 210 Wege nachgelaufen, die den Punkt (2, 2) treffen", lambda r: _wege_ueber(6, 4, (2, 2)), 90, "unabhängig: itertools")],
    "Produktregel: Wege von A nach C mal Wege von C nach B.", source="Serie 8, Aufgabe 20 b; Lösung eigen (Lage von C aus der Zeichnung gelesen)")
_x("SW8.21", "Ringtopologie mit 10 Rechnern", "Auf wie viele Arten können 10 Rechner in einer Ringtopologie angeordnet werden?",
   lambda: zl.assignment_rule(_fa(10), 20), 181440, "von Hand: 10!/(10·2); Brute Force bis n = 7 im Test",
   "10! Anordnungen in einer Reihe; ein Ring entsteht aus 10 Drehungen und 2 Spiegelungen jeder Anordnung (Zuordnungsregel, k = 20). TODO: mit der Vorlesung abgleichen (ohne Spiegelung 9! = 362 880).",
   source="Serie 8, Aufgabe 21; Lösung eigen (Deutung TODO)")
_x("SW8.22a", "Anzahl IPv4-Adressen", "Wie viele IPv4-Adressen gibt es maximal?",
   lambda: zl.count_variations(2, 32, repetition=True), 2 ** 32, "Python 2**32 = 4 294 967 296", "32 Bits, je 2 Möglichkeiten: Produktregel.", source="Serie 8, Aufgabe 22 a; Lösung eigen")
_ex("SW8.22b", "Hosts im Netz 186.13.157.160/27", "Wie viele Hosts sind im Netz 186.13.157.160/27 adressierbar?",
    lambda: zl.ip_network("186.13.157.160/27"),
    [E("2⁵ − 2 = 30 Hosts", lambda r: r.hosts, 30, "von Hand: 5 Hostbits"),
     E("Bereich .161 bis .190", lambda r: (r.first_host, r.last_host), ("186.13.157.161", "186.13.157.190"), "von Hand"),
     E("Python ipaddress: 30 Hosts", lambda r: len(list(__import__("ipaddress").IPv4Network("186.13.157.160/27").hosts())), 30, "unabhängig: Standardbibliothek")],
    "32 − 27 = 5 Hostbits: 2⁵ Adressen, minus Netzname und Broadcast.", source="Serie 8, Aufgabe 22 b; Lösung eigen")
_x("SW8.22c", "Anzahl IPv6-Adressen", "Wie viele IPv6-Adressen gibt es maximal (acht 4-stellige Hexadezimalzahlen)?",
   lambda: zl.count_variations(16, 32, repetition=True), 2 ** 128, "Python 2**128 = 340 282 366 920 938 463 463 374 607 431 768 211 456",
   "32 hexadezimale Stellen: 16³² = 2¹²⁸.", source="Serie 8, Aufgabe 22 c; Lösung eigen")
# -- Beispiele aus dem Text der Serie ----------------------------------------------------------------------------------------------------
_x("SW8.B1", "Summen- und Produktregel: Farben", "A = {rot, grün, blau}, B = {schwarz, weiss}: |A ∪ B| und |A × B|.",
   lambda: zl.sum_rule(3, 2), 5, "Serie 8, Frage 1", "Disjunkte Mengen: addieren; kartesisches Produkt: multiplizieren.",
   [E("|A × B| = 6", lambda r: zl.product_rule(3, 2).count, 6, "Serie 8, Frage 1")], source="Serie 8, Frage 1 (Beispiel im Text)")
_x("SW8.B2", "Permutationen von a, b, c", "Wie viele Permutationen der Länge 3 gibt es aus a, b, c?",
   lambda: zl.count_permutations(objects="abc"), 6, "Serie 8, Frage 2: sechs Listen aufgezählt", "3! = 6.",
   [E("alle sechs Listen aufgezählt", lambda r: len(r.items), 6, "Aufzählung im Rechenweg")], source="Serie 8, Frage 2 (Beispiel im Text)")
_x("SW8.B3", "Permutationen von a, a, a, b, c", "Wie viele Permutationen der Länge 5 gibt es aus a, a, a, b, c?",
   lambda: zl.count_permutations(objects="aaabc"), 20, "Serie 8, Frage 2: zwanzig Listen aufgezählt", "5!/3! = 20.",
   [E("alle zwanzig Listen aufgezählt", lambda r: len(r.items), 20, "Aufzählung im Rechenweg")], source="Serie 8, Frage 2 (Beispiel im Text)")
_x("SW8.B4", "Variationen aus a, b, c, d (Länge 2)", "Variationen ohne Wiederholungen der Länge 2 aus a, b, c, d.",
   lambda: zl.count_variations(objects="abcd", k=2), 12, "Serie 8, Frage 2: zwölf Listen aufgezählt", "4!/2! = 12.",
   [E("mit Wiederholungen: 16", lambda r: zl.count_variations(objects="abcd", k=2, repetition=True).count, 16, "Serie 8, Frage 2: sechzehn Listen")],
   source="Serie 8, Frage 2 (Beispiel im Text)")
_x("SW8.B5", "Kombinationen aus a, b, c, d, e (Länge 3)", "Kombinationen ohne Wiederholungen der Länge 3 aus a, b, c, d, e.",
   lambda: zl.count_combinations(objects="abcde", k=3), 10, "Serie 8, Frage 2: zehn Mengen aufgezählt", "C(5, 3) = 10.",
   [E("mit Wiederholungen: 35", lambda r: zl.count_combinations(objects="abcde", k=3, repetition=True).count, 35, "Serie 8, Frage 2: 7 Zeilen zu je 5 Mengen")],
   source="Serie 8, Frage 2 (Beispiel im Text)")
_ex("SW8.B6", "CIDR-Beispiel 191.0.13.143/26", "Netzname, Broadcast und Hostbereich zu 191.0.13.143/26.",
    lambda: zl.ip_network("191.0.13.143/26"),
    [E("Netzname 191.0.13.128, Broadcast 191.0.13.191", lambda r: (r.network, r.broadcast), ("191.0.13.128", "191.0.13.191"), "Serie 8, Aufgabe 22"),
     E("Hosts 191.0.13.129 – 191.0.13.190", lambda r: (r.first_host, r.last_host), ("191.0.13.129", "191.0.13.190"), "Serie 8, Aufgabe 22"),
     E("62 Hosts", lambda r: r.hosts, 62, "von Hand: 2⁶ − 2")],
    "Die letzten 6 Bits sind der Hostanteil.", source="Serie 8, Aufgabe 22 (Beispiel im Text)")


# ==========================================================================
# Serie 9 — Komplexere Zähltechniken
# ==========================================================================
# In den Unterlagen steht nur die Aufgabenstellung (keine Musterlösung). Die Soll-Werte sind eigene Rechnungen, unabhängig mit
# Python (itertools, Schleifen, Rekursion ohne Formel) bestimmt.
from ..rechnen import zaehlkomplex as zk

_S1 = {1, 5, 6, 7, 11, 12, 13, 15}
_S2 = {2, 5, 8, 9, 11, 12, 14, 15}
_S3 = {3, 6, 8, 10, 11, 13, 14, 15}
_S4 = {4, 7, 9, 10, 12, 13, 14, 15}


def _ie_teile(sets):
    """Summe, Inklusion, Exklusion unabhängig aus den Schnitten gerechnet (Seite 3 der Serie)."""
    t = {k: sum(len(set.intersection(*c)) for c in _it.combinations(sets, k)) for k in range(1, len(sets) + 1)}
    return t[1], sum(v for k, v in t.items() if k % 2 and k >= 3), sum(v for k, v in t.items() if k % 2 == 0)


_ex("SW9.1", "Inklusion/Exklusion prüfen: {1, …, 15} aus vier Mengen", "Prüfen Sie die Regel |S| = Summe + Inklusion − Exklusion für die Zerlegung von {1, …, 15} in vier Mengen S₁, …, S₄.",
    lambda: zk.inclusion_exclusion([_S1, _S2, _S3, _S4]),
    [E("|S| = 15", lambda r: r.count, 15, "Serie 9, Aufgabe 1: die Vereinigung ist {1, …, 15}"),
     E("Summe, Inklusion, Exklusion", lambda r: (r.summe, r.inklusion, r.exklusion), _ie_teile([_S1, _S2, _S3, _S4]), "unabhängig aus allen Schnitten gerechnet"),
     E("Vereinigung = {1, …, 15}", lambda r: _S1 | _S2 | _S3 | _S4, set(range(1, 16)), "Serie 9, Aufgabe 1")],
    "Summe der vier Mengen, dann Schnitte zu zweit (Exklusion), zu dritt und zu viert (Inklusion).", source="Serie 9, Aufgabe 1; Lösung eigen")


def _zaehle_teilbar(limit, ds):
    return sum(1 for m in range(1, limit + 1) if any(m % d == 0 for d in ds))


_ex("SW9.2", "doSomething() bei 2, 3 oder 5 (n bis 1000)", "Wie oft wird doSomething() aufgerufen (while n <= 1000, if n%2 == 0 or n%3 == 0 or n%5 == 0)?",
    lambda: zk.count_divisible(1000, [2, 3, 5]),
    [E("734 Aufrufe", lambda r: r.count, 734, "Schleife über n = 1 … 1000"),
     E("Schleife nachgezählt", lambda r: _zaehle_teilbar(1000, (2, 3, 5)), 734, "unabhängig")],
    "Sᵢ = Vielfache von 2, 3, 5 in 1 … 1000; die Schnitte sind die Vielfachen von 6, 10, 15 und 30.", source="Serie 9, Aufgabe 2; Lösung eigen")
_ex("SW9.3", "doSomethingElse() bei 6, 7 oder 8 (n bis 10000)", "Wie oft wird doSomethingElse() aufgerufen (while n <= 10000, if n%6 == 0 or n%7 == 0 or n%8 == 0 sonst doSomethingElse)?",
    lambda: zk.count_divisible(10000, [6, 7, 8]),
    [E("6429 else-Aufrufe", lambda r: r.complement, 6429, "Schleife über n = 1 … 10000"),
     E("doSomething 3571", lambda r: r.count, 3571, "Schleife über n = 1 … 10000"),
     E("Schleife nachgezählt", lambda r: 10000 - _zaehle_teilbar(10000, (6, 7, 8)), 6429, "unabhängig")],
    "Erst doSomething() zählen (kgV statt Produkt: 6 und 8 haben den Teiler 2: kgV(6, 8) = 24), dann das Gegenteil.", source="Serie 9, Aufgabe 3; Lösung eigen")
_ex("SW9.4", "Zahlen bis 100000 teilbar durch 2, 3, 5 oder 7", "Wie viele Zahlen von 1 bis und mit 100000 sind durch die Primzahl 2, 3, 5 oder 7 teilbar?",
    lambda: zk.count_divisible(100000, [2, 3, 5, 7]),
    [E("77 143 Zahlen", lambda r: r.count, 77143, "Schleife über 1 … 100000"),
     E("Schleife nachgezählt", lambda r: _zaehle_teilbar(100000, (2, 3, 5, 7)), 77143, "unabhängig"),
     E("Gegenteil: 22 857", lambda r: r.complement, 22857, "100000 − 77143")],
    "Vier Mengen, 15 Schnitte; bei Primzahlen ist jeder Schnitt das Produkt.", source="Serie 9, Aufgabe 4; Lösung eigen")
_ex("SW9.5", "COMPUTER: Vertauschungen mit mindestens einem festen Platz", "Bei wie vielen Vertauschungen der acht Buchstaben von COMPUTER steht mindestens ein Buchstabe am gleichen Platz?",
    lambda: zk.count_fixed_point(8),
    [E("25 487 Vertauschungen", lambda r: r.count, 25487, "Brute Force über alle 40 320 Vertauschungen"),
     E("Brute Force", lambda r: sum(1 for p in _it.permutations(range(8)) if any(p[i] == i for i in range(8))), 25487, "unabhängig: itertools"),
     E("ohne festen Platz: 14 833", lambda r: r.complement, 14833, "8! − 25 487 (Anzahl der fixpunktfreien Permutationen)")],
    "Sᵢ: der i-te Buchstabe bleibt stehen, |Sᵢ| = 7!; k Mengen: (8−k)!.", source="Serie 9, Aufgabe 5; Lösung eigen")
_ex("SW9.6", "7 Druckaufträge auf 5 Drucker, mindestens ein Drucker frei", "Auf wie viele Arten können 7 Druckaufträge auf 5 Drucker verteilt werden, so dass mindestens ein Drucker frei bleibt?",
    lambda: zk.count_unused(7, 5),
    [E("61 325 Verteilungen", lambda r: r.count, 61325, "Brute Force über alle 5⁷ = 78 125 Verteilungen"),
     E("Brute Force", lambda r: sum(1 for f in _it.product(range(5), repeat=7) if len(set(f)) < 5), 61325, "unabhängig: itertools"),
     E("alle belegt = Surjektionen: 16 800", lambda r: r.complement, 16800, "5⁷ − 61 325 = count_surjections(7, 5)")],
    "Sᵢ: Drucker i bleibt frei, |Sᵢ| = 4⁷; k Drucker frei: (5−k)⁷.", source="Serie 9, Aufgabe 6; Lösung eigen")


def _worte(n, schlecht):
    return sum(1 for w in _it.product("01", repeat=n) if schlecht not in "".join(w))


def _rek(id, title, task, problem, n, soll, quelle, hint, extra, nr):
    _ex(id, title, task, lambda: zk.count_recursive(problem, n),
        [E(f"s({n}) = {_fmt_zahl(soll)}", _cnt, soll, quelle), *extra], hint, source=f"Serie 9, Aufgabe {nr}; Lösung eigen")


_rek("SW9.7", "Keine zwei aufeinanderfolgenden Nullen", "In wie vielen Datenworten der Länge n Bit gibt es keine zwei aufeinanderfolgenden Nullen? (hier n = 8)",
     "no00", 8, 55, "Brute Force über alle 256 Worte",
     "s(n) = s(n−1) + s(n−2): das Wort endet auf 1 oder auf 10.",
     [E("Brute Force n = 1 … 14", lambda r: [_worte(n, "00") for n in range(1, 15)], [2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987], "unabhängig aufgezählt")], 7)
_rek("SW9.8", "Passwörter aus Ziffern mit gerader Anzahl Nullen", "Ein Computersystem akzeptiert nur Passwörter aus Ziffern, in denen eine gerade Anzahl Nullen vorkommt. Wie viele solche Passwörter gibt es? (Länge n, hier n = 4)",
     "even_zeros", 4, 5000 + 2048, "Brute Force über alle 10⁴ Ziffernwörter",
     "s(n) = 8·s(n−1) + 10ⁿ⁻¹; die Länge n ist in der Aufgabe nicht genannt (TODO), darum ein Parameter.",
     [E("Brute Force n = 1 … 5", lambda r: [sum(1 for w in _it.product("0123456789", repeat=n) if w.count("0") % 2 == 0) for n in range(1, 6)], [9, 82, 756, 7048, 66384], "unabhängig aufgezählt"),
      E("(10ⁿ + 8ⁿ)/2", _cnt, (10 ** 4 + 8 ** 4) // 2, "von Hand")], 8)
_rek("SW9.9", "Keine drei benachbarten Nullen", "Wie viele Datenworte der Länge n Bit gibt es, die keine drei benachbarten Nullen enthalten? (hier n = 8)",
     "no000", 8, 149, "Brute Force über alle 256 Worte",
     "s(n) = s(n−1) + s(n−2) + s(n−3): das Wort endet auf 1, 10 oder 100.",
     [E("Brute Force n = 1 … 14", lambda r: [_worte(n, "000") for n in range(1, 15)], [2, 4, 7, 13, 24, 44, 81, 149, 274, 504, 927, 1705, 3136, 5768], "unabhängig aufgezählt")], 9)
_rek("SW9.10", "Datenworte mit dem Muster 01", "Wie viele Datenworte der Länge n Bit gibt es, die das Muster 01 enthalten? (hier n = 8)",
     "contains01", 8, 247, "Brute Force über alle 256 Worte",
     "Worte ohne 01 haben die Form 1ᵃ0ᵇ (n + 1 Stück); also 2ⁿ − (n + 1). Rekursiv: t(n) = 2·t(n−1) + (n−1).",
     [E("Brute Force n = 1 … 14", lambda r: [2 ** n - _worte(n, "01") for n in range(1, 15)], [2 ** n - n - 1 for n in range(1, 15)], "unabhängig aufgezählt"),
      E("2ⁿ − (n + 1)", _cnt, 2 ** 8 - 9, "von Hand")], 10)
_rek("SW9.11", "Treppe mit n Stufen, 1 oder 2 Stufen pro Schritt", "Wie viele Möglichkeiten gibt es eine Treppe mit n Stufen hochzusteigen, wenn eine Stufe oder zwei Stufen pro Schritt erlaubt sind? (hier n = 10)",
     "stairs", 10, 89, "Aufzählen aller Schrittfolgen",
     "s(n) = s(n−1) + s(n−2): der letzte Schritt ist 1 oder 2 (Fibonacci).",
     [E("Aufzählen n = 1 … 15", lambda r: [sum(1 for _ in zk._stairs(n)) for n in range(1, 16)], [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987], "unabhängig aufgezählt")], 11)

_ex("SW9.12", "Vier Würfel, Augensumme 13", "Ein roter, blauer, grüner und gelber Würfel werden geworfen. Wie viele verschiedene Wurfbilder mit Augensumme 13 gibt es?",
    lambda: zk.gf_count([range(1, 7)] * 4, 13),
    [E("140 Wurfbilder", _cnt, 140, "Brute Force über alle 6⁴ = 1296 Würfe"),
     E("Brute Force", lambda r: sum(1 for c in _it.product(range(1, 7), repeat=4) if sum(c) == 13), 140, "unabhängig: itertools")],
    "Erzeugende Funktion (x + x² + … + x⁶)⁴, Koeffizient von x¹³.", source="Serie 9, Aufgabe 12; Lösung eigen")
_ex("SW9.13", "8 gleiche Jobs auf 3 Server, je 2 bis 4", "Auf wie viele Arten können 8 gleiche Jobs auf drei verschiedene Server verteilt werden, wenn jeder Server mindestens 2 aber höchstens 4 Jobs verarbeiten soll?",
    lambda: zk.gf_count([range(2, 5)] * 3, 8),
    [E("6 Verteilungen", _cnt, 6, "Brute Force über (x₁, x₂, x₃) mit 2 ≤ xᵢ ≤ 4 und Summe 8"),
     E("Brute Force", lambda r: sum(1 for c in _it.product(range(2, 5), repeat=3) if sum(c) == 8), 6, "unabhängig: itertools")],
    "x₁ + x₂ + x₃ = 8 mit xᵢ ∈ {2, 3, 4}: (x² + x³ + x⁴)³, Koeffizient von x⁸.", source="Serie 9, Aufgabe 13; Lösung eigen")


def _muenz_folgen(rest):
    return 1 if rest == 0 else sum(_muenz_folgen(rest - c) for c in (1, 2, 5) if c <= rest)


_ex("SW9.14a", "15 Franken mit 1-, 2-, 5-Franken-Stücken bezahlen", "Ein Geldautomat akzeptiert 1, 2 oder 5 Franken Stücke. Wie viele Möglichkeiten gibt es einen Betrag von 15 Franken mit solchen Münzen zu bezahlen (erzeugende Funktion)?",
    lambda: zk.gf_coins([1, 2, 5], 15),
    [E("18 Möglichkeiten", _cnt, 18, "Brute Force über (a, b, c) mit a + 2b + 5c = 15"),
     E("Brute Force", lambda r: sum(1 for a in range(16) for b in range(8) for c in range(4) if a + 2 * b + 5 * c == 15), 18, "unabhängig")],
    "Je Münze 1/(1 − xᶜ) = 1 + xᶜ + x²ᶜ + …; Koeffizient von x¹⁵ im Produkt.", source="Serie 9, Aufgabe 14 a; Lösung eigen")
_ex("SW9.14b", "15 Franken der Reihe nach einwerfen", "… einen Betrag von 15 Franken der Reihe nach einzuwerfen (erzeugende Funktion)?",
    lambda: zk.gf_coins([1, 2, 5], 15, ordered=True),
    [E("1843 Folgen", _cnt, 1843, "Aufzählen aller Münzfolgen mit Summe 15"),
     E("Aufzählen aller Folgen", lambda r: _muenz_folgen(15), 1843, "unabhängig: rekursiv ohne Potenzreihe")],
    "Eine Folge der Länge k hat die erzeugende Funktion (x + x² + x⁵)ᵏ; alle Längen: 1/(1 − (x + x² + x⁵)).", source="Serie 9, Aufgabe 14 b; Lösung eigen")
_ex("SW9.B1", "PIN mit vier Ziffern: ungültige PINs", "Ein PIN darf nicht mit drei gleichen Ziffern beginnen oder enden. Wie viele ungültige PINs gibt es? (|S₁ ∪ S₂| = 100 + 100 − 10)",
    lambda: zk.inclusion_exclusion([{f"{n:04d}" for n in range(10000) if len(set(f"{n:04d}"[:3])) == 1}, {f"{n:04d}" for n in range(10000) if len(set(f"{n:04d}"[1:])) == 1}]),
    [E("|S₁| = |S₂| = 100, |S₁ ∩ S₂| = 10, |S| = 190", lambda r: (r.summe, r.exklusion, r.count), (200, 10, 190), "Serie 9, Frage 1 (Beispiel im Text)")],
    "Summenregel zählt die 10 PINs 0000, 1111, … doppelt; einmal wegnehmen.", source="Serie 9, Frage 1 (Beispiel im Text)")
_ex("SW9.B2", "Drei Mengen: {1, …, 7}", "S = {1, …, 7} = {1, 4, 5, 7} ∪ {2, 4, 6, 7} ∪ {3, 5, 6, 7}: Prüfen Sie |S| = 4 + 4 + 4 − 2 − 2 − 2 + 1.",
    lambda: zk.inclusion_exclusion([{1, 4, 5, 7}, {2, 4, 6, 7}, {3, 5, 6, 7}]),
    [E("12 + 1 − 6 = 7", lambda r: (r.summe, r.inklusion, r.exklusion, r.count), (12, 1, 6, 7), "Serie 9, Frage 1 (Beispiel im Text)")],
    "Elemente 1, 2, 3 in keinem Schnitt, 4, 5, 6 in genau einem, 7 in allen vier.", source="Serie 9, Frage 1 (Beispiel im Text)")
_ex("SW9.B3", "Erzeugende Funktion: x₁ + x₂ + x₃ = 11", "Wie viele Lösungen hat x₁ + x₂ + x₃ = 11, wenn x₁ ∈ {2, 3, 4}, x₂ ∈ {3, 4} und x₃ ∈ {4, 5} gelten muss?",
    lambda: zk.gf_count([[2, 3, 4], [3, 4], [4, 5]], 11),
    [E("4 Lösungen (Koeffizient 4 bei x¹¹)", _cnt, 4, "Serie 9, Frage 3 (Beispiel im Text)"),
     E("x⁹ + 3x¹⁰ + 4x¹¹ + 3x¹² + x¹³", lambda r: dict(sorted(r.poly.items())), {9: 1, 10: 3, 11: 4, 12: 3, 13: 1}, "Serie 9, Seite 12")],
    "Produkt (x² + x³ + x⁴)(x³ + x⁴)(x⁴ + x⁵) ausmultiplizieren.", source="Serie 9, Frage 3 (Beispiel im Text)")


# ==========================================================================
# Lerngerüst zu den Serien 6, 8 und 9 (Nachtrag: die rechnerischen Teile; Beweise und Zeichenaufgaben mit Text fehlen noch)
# ==========================================================================
# Nicht abgedeckt: LG6 (a nur der Baum), LG7 (alle Induktionsbeweise), LG8 (a, b zweiter Teil, d, e dritter und vierter Teil), LG9 (b bis f, i).
_ex("LG6.a", "mergeSort-Rekursionsbaum für [9, 5, 7, 1, 4, 5, 11, 0]", "Zeichnen Sie den Ablauf des mergeSort-Algorithmus in einem Rekursionsbaum für A = [9, 5, 7, 1, 4, 5, 11, 0].",
    lambda: rk.recursion_tree("mergeSort", [9, 5, 7, 1, 4, 5, 11, 0]),
    [E("Ergebnis sortiert", lambda r: r.value, sorted([9, 5, 7, 1, 4, 5, 11, 0]), "Python sorted()"),
     E("4 Ebenen", lambda r: r.height, 4, "8 = 2³ Elemente: dreimal halbieren, also Ebenen 0 bis 3")],
    "Halbieren bis zu Listen der Länge 1, dann zusammenführen.", source="Lerngerüst Serie 6 (a); Lösung eigen")
for _k, (_a, _b, _kk, _th) in {"b1": (5, 2, 2, "Θ(n^(log_2 5))"), "b2": (8, 2, 3, "Θ(n³ log n)"), "b3": (7, 3, 2, "Θ(n²)")}.items():
    _ex(f"LG6.{_k}", f"T(n) = {_a}·T(n/{_b}) + n{'²³'[_kk - 2]}", f"Bestimmen Sie eine Big-Θ-Abschätzung für T(n) = {_a}·T(n/{_b}) + n{'²³'[_kk - 2]}, T(1) = 1.",
        (lambda a=_a, b=_b, kk=_kk: rk.master_theorem(a, b, kk)),
        [E(_th, lambda r: r.theta, _th, "Satz auf Seite 7 der Serie 6"),
         E("T(b^j) stimmt mit der Rekursion überein", lambda r, a=_a, b=_b, kk=_kk: all(int(v) == _t_dc(a, b, kk, m) for m, v in r.values.items()), True, "unabhängig: Python-Rekursion")],
        "Vergleiche bᵏ mit a: kleiner, gleich oder grösser.", source=f"Lerngerüst Serie 6 ({_k[0]}); Lösung eigen")


def _t_lin(coeffs, f, init, n):
    t = dict(init)
    for i in range(max(init) + 1, n + 1):
        t[i] = sum(c * t[i - 1 - j] for j, c in enumerate(coeffs)) + f(i)
    return t[n]


_ex("LG6.b4", "T(n) = 5T(n−1) − 6T(n−2) + 4n, T(0) = 9, T(1) = 36", "Bestimmen Sie eine Big-Θ-Abschätzung für T(n) = 5T(n−1) − 6T(n−2) + 4n mit T(0) = 9, T(1) = 36.",
    lambda: rk.solve_recurrence([5, -6], "4*n", {0: 9, 1: 36}),
    [E("T(0..12) stimmt mit der Rekursion überein", lambda r: [r.at(n) for n in range(13)], [_t_lin([5, -6], lambda i: 4 * i, {0: 9, 1: 36}, n) for n in range(13)], "unabhängig: Python-Rekursion"),
     E("T(n) = 23·3ⁿ − 21·2ⁿ + 2n + 7, also Θ(3ⁿ)", lambda r: all(r.at(n) == 23 * 3 ** n - 21 * 2 ** n + 2 * n + 7 for n in range(13)), True, "von Hand: Ansatz a·2ⁿ + b·3ⁿ + c·n + d")],
    "Homogener Teil: x² = 5x − 6, Nullstellen 2 und 3; dazu ein Ansatz c·n + d für 4n.", source="Lerngerüst Serie 6 (b); Lösung eigen")
_ex("LG6.b5", "T(n) = 4T(n−1) + 3n, T(0) = 5", "Bestimmen Sie eine Big-Θ-Abschätzung für T(n) = 4T(n−1) + 3n mit T(0) = 5.",
    lambda: rk.solve_recurrence([4], "3*n", {0: 5}),
    [E("T(0..12) stimmt mit der Rekursion überein", lambda r: [r.at(n) for n in range(13)], [_t_lin([4], lambda i: 3 * i, {0: 5}, n) for n in range(13)], "unabhängig: Python-Rekursion"),
     E("T(n) = (19·4ⁿ − 3n − 4)/3, also Θ(4ⁿ)", lambda r: all(3 * r.at(n) == 19 * 4 ** n - 3 * n - 4 for n in range(13)), True, "von Hand: Ansatz a·4ⁿ + c·n + d")],
    "Homogener Teil 4ⁿ, dazu ein Ansatz c·n + d.", source="Lerngerüst Serie 6 (b); Lösung eigen")
_ex("LG8.b1", "Jasskarten: 36 Karten auf vier Spieler", "36 Jasskarten werden auf vier Spieler verteilt, so dass jeder gleich viele Karten erhält. Wie viele Verteilungen gibt es?",
    lambda: zl.count_permutations(repeats=[9, 9, 9, 9]),
    [E("36!/(9!)⁴", lambda r: r.count, math.factorial(36) // math.factorial(9) ** 4, "Python math.factorial")],
    "Wörter aus je neun S₁, S₂, S₃, S₄ (Spieler je Karte): Permutationen mit Wiederholungen.", source="Lerngerüst Serie 8 (b); Lösung eigen")
_ex("LG8.c", "Dominosteine mit Zahlen von 0 bis 9", "Wie viele verschiedene Dominosteine gibt es, wenn auf einem Stein zwei Zahlen von 0 bis 9 stehen und die beiden Zahlen gleich sein dürfen?",
    lambda: zl.count_combinations(10, 2, repetition=True),
    [E("55", lambda r: r.count, len({tuple(sorted(p)) for p in itertools.product(range(10), repeat=2)}), "Brute Force: ungeordnete Paare")],
    "Kombinationen mit Wiederholungen: C(10 + 2 − 1, 2).", source="Lerngerüst Serie 8 (c); Lösung eigen")
_ex("LG8.e1", "10 Dateien auf 5 Clients: genau ein Client je Datei", "Ein Server verteilt 10 verschiedene Dateien an 5 Clients. Wie viele Verteilungen gibt es, wenn jede Datei auf genau einem Client gespeichert wird?",
    lambda: zl.count_variations(5, 10, repetition=True),
    [E("5¹⁰", lambda r: r.count, 5 ** 10, "Python 5**10")], "Jede Datei hat 5 Clients zur Wahl: Produktregel.", source="Lerngerüst Serie 8 (e); Lösung eigen")
_ex("LG8.e2", "10 Dateien auf 5 Clients: genau zwei Clients je Datei", "… wenn jede Datei auf genau zwei Clients gespeichert wird?",
    lambda: zl.count_variations(zl.count_combinations(5, 2).count, 10, repetition=True),
    [E("C(5, 2)¹⁰", lambda r: r.count, math.comb(5, 2) ** 10, "Python math.comb")], "Je Datei ein Zweierpaar aus 5 Clients wählen (10 Möglichkeiten), zehnmal: Produktregel.", source="Lerngerüst Serie 8 (e); Lösung eigen")
_ex("LG9.a1", "10 Dateien auf 5 Clients: mindestens ein Client ohne Datei", "Ein Server verteilt 10 verschiedene Dateien an 5 Clients (jede Datei an genau einen). Wie viele Verteilungen gibt es, bei denen mindestens ein Client keine Datei hat?",
    lambda: zl.complement_rule(5 ** 10, zl.count_surjections(10, 5).count),
    [E("5¹⁰ − Surjektionen", lambda r: r.count, 5 ** 10 - sum((-1) ** j * math.comb(5, j) * (5 - j) ** 10 for j in range(6)), "Siebformel, unabhängig ausgerechnet")],
    "Komplement: alle Verteilungen minus die, bei denen jeder Client mindestens eine Datei hat.", source="Lerngerüst Serie 9 (a); Lösung eigen")
_ex("LG9.a2", "10 Dateien auf 5 Clients: alle Clients mit mindestens einer Datei", "… bei denen auf allen Clients mindestens eine Datei gespeichert ist?",
    lambda: zl.count_surjections(10, 5),
    [E("5 103 000", lambda r: r.count, sum((-1) ** j * math.comb(5, j) * (5 - j) ** 10 for j in range(6)), "Siebformel, unabhängig ausgerechnet")],
    "Inklusion und Exklusion über die leeren Clients.", source="Lerngerüst Serie 9 (a); Lösung eigen")
_ex("LG9.g", "33 Register: höchstens fünf Einer-, mindestens zwei Viererblöcke", "33 Register sollen mit Blöcken aus einem, zwei oder vier Registern alloziert werden, mit höchstens fünf Einerblöcken und mindestens zwei Viererblöcken. Wie viele Möglichkeiten gibt es?",
    lambda: zk.gf_count([list(range(0, 6)), list(range(0, 34, 2)), list(range(8, 34, 4))], 33),
    [E("Koeffizient bei x³³", lambda r: r.count, sum(1 for a in range(6) for b in range(17) for c in range(2, 9) if a + 2 * b + 4 * c == 33), "Brute Force über (a, b, c)")],
    "Faktoren: Einerblöcke 1·a mit a ≤ 5, Zweier 2·b, Viererblöcke 4·c mit c ≥ 2; Koeffizient bei x³³.", source="Lerngerüst Serie 9 (g); Lösung eigen")
_ex("LG9.h", "20 Ressourcen auf 8 Prozesse, je 1 bis 4", "20 Ressourcen werden unter 8 Prozessen aufgeteilt, jeder Prozess erhält mindestens eine und höchstens 4. Wie viele Verteilungen gibt es (nur die Anzahl je Prozess zählt)?",
    lambda: zk.gf_count([[1, 2, 3, 4]] * 8, 20),
    [E("Koeffizient bei x²⁰", lambda r: r.count, sum(1 for t in itertools.product(range(1, 5), repeat=8) if sum(t) == 20), "Brute Force über alle 4⁸ Tupel")],
    "(x + x² + x³ + x⁴)⁸, Koeffizient bei x²⁰.", source="Lerngerüst Serie 9 (h); Lösung eigen")


# ==========================================================================
# Serie 10 — Relationen
# ==========================================================================
# Die Serie 10 enthält nur Aufgabenstellungen; die Lösungen sind eigene Rechnungen, geprüft gegen unabhängige Python-Definitionen.
# Nicht abgedeckt (reine Begründungen über Personen/Webseiten ohne Rechenanteil): Aufgabe 9, 10, 11 a, Lerngerüst 10 (b).
from ..rechnen import relationen as rl


class _Teile(Result):
    """Mehrere Teilaufgaben in einem Ergebnis: ``teile`` (Name -> Ergebnis), die Rechenwege werden hintereinander gestellt."""

    def __init__(self, title, teile):
        super().__init__()
        import dataclasses
        self.title, self.teile = title, dict(teile)
        self.summary = ", ".join(self.teile)
        for name, r in self.teile.items():
            self.steps += [dataclasses.replace(s, title=f"{name}: {s.title}") for s in r.steps]
        self.highlights = [(n, r.summary) for n, r in self.teile.items() if r.summary]


def _eig(r, xs):
    """Eigenschaften nach Definition 4 bis 6, unabhängig vom Modul."""
    r = set(r)
    d = {"reflexiv": all((x, x) in r for x in xs), "irreflexiv": all((x, x) not in r for x in xs),
         "symmetrisch": all((y, x) in r for x, y in r), "antisymmetrisch": all(not ((y, x) in r and x != y) for x, y in r),
         "asymmetrisch": all((y, x) not in r for x, y in r), "transitiv": all((x, w) in r for x, y in r for z, w in r if y == z)}
    return {k for k, v in d.items() if v}


def _verk(r, s):
    return {(x, z) for x, y in r for y2, z in s if y == y2}


def _warshall(r, xs):
    m = set(r)
    for k in xs:
        for i in xs:
            for j in xs:
                if (i, k) in m and (k, j) in m:
                    m.add((i, j))
    return m


_A4 = [1, 2, 3, 4]
_F4 = {"kleiner": lambda x, y: x < y, "kleinergleich": lambda x, y: x <= y, "istTeilerVon": lambda x, y: y % x == 0, "gleich": lambda x, y: x == y}
_ex("SW10.1", "Komplement und Umkehr von kleiner, kleinergleich, istTeilerVon", "Was ist die Komplementärrelation und Umkehrrelation von kleiner, kleinergleich und istTeilerVon ⊂ {1, 2, 3, 4}²?",
    lambda: _Teile("Komplement und Umkehr", [(f"{n} {t}", f(rl.make_relation(n, _A4)) if t == "Umkehr" else f(rl.make_relation(n, _A4), _A4))
                                             for n in ("kleiner", "kleinergleich", "istTeilerVon")
                                             for t, f in (("Komplement", rl.relation_complement), ("Umkehr", rl.relation_inverse))]),
    [E(f"{n}: {t}", lambda r, n=n, t=t: set(r.teile[f"{n} {t}"].relation),
       ({(x, y) for x in _A4 for y in _A4} - {(x, y) for x in _A4 for y in _A4 if _F4[n](x, y)}) if t == "Komplement" else {(y, x) for x in _A4 for y in _A4 if _F4[n](x, y)},
       "Definition 2, mengenweise gerechnet") for n in ("kleiner", "kleinergleich", "istTeilerVon") for t in ("Komplement", "Umkehr")],
    "Komplement: alle Paare aus A × B, die nicht in R sind. Umkehr: bei jedem Paar x und y vertauschen.", source="Serie 10, Aufgabe 1; Lösung eigen")
_R2 = {(1, 2), (1, 4), (2, 4), (2, 5), (3, 3), (3, 4), (5, 2), (5, 5)}
_SR2 = {(1, 1), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (3, 2), (4, 1), (4, 5), (5, 5)}
_ex("SW10.2", "Verkettungen R ∘ S und S ∘ R", "Bestimmen Sie die Verkettungen R ∘ S und S ∘ R von R = {[1, 2], [1, 4], [2, 4], [2, 5], [3, 3], [3, 4], [5, 2], [5, 5]} und S = {[1, 1], [2, 1], [2, 2], [2, 3], [2, 4], [2, 5], [3, 2], [4, 1], [4, 5], [5, 5]}.",
    lambda: _Teile("Verkettungen", [("R ∘ S", rl.relation_compose(_R2, _SR2)), ("S ∘ R", rl.relation_compose(_SR2, _R2))]),
    [E("R ∘ S", lambda r: set(r.teile["R ∘ S"].relation), _verk(_R2, _SR2), "Definition 3: erst R, dann S"),
     E("S ∘ R", lambda r: set(r.teile["S ∘ R"].relation), _verk(_SR2, _R2), "Definition 3"),
     E("nicht kommutativ", lambda r: r.teile["R ∘ S"].relation != r.teile["S ∘ R"].relation, True, "Vergleich der beiden Mengen")],
    "[x, z] ∈ R ∘ S, wenn es ein y mit [x, y] ∈ R und [y, z] ∈ S gibt. Die Reihenfolge der Verkettung ist erst R, dann S.", source="Serie 10, Aufgabe 2; Lösung eigen")
_SEN = {("Idaho", "Dirk Kempthorne"), ("Idaho", "Larry Craig"), ("Illinois", "Paul Simon"), ("Illinois", "Carol Moseley Braun"),
        ("Indiana", "Richard Lugar"), ("Indiana", "Dan Coats"), ("Iowa", "Tom Harkin"), ("Iowa", "Chuck Grassley")}
_PAR = {("Dan Coats", "Republican"), ("Larry Craig", "Republican"), ("Chuck Grassley", "Republican"), ("Tom Harkin", "Democratic"),
        ("Dirk Kempthorne", "Republican"), ("Richard Lugar", "Republican"), ("Carol Moseley Braun", "Democratic"), ("Paul Simon", "Democratic")}
_ex("SW10.3", "IStatesSenators ∘ SenatorsParties", "Bestimmen Sie für die Relationen IStatesSenators und SenatorsParties die Verkettung IStatesSenators ∘ SenatorsParties.",
    lambda: rl.relation_compose(_SEN, _PAR),
    [E("Staaten und Parteien", lambda r: set(r.relation), {("Idaho", "Republican"), ("Illinois", "Democratic"), ("Indiana", "Republican"), ("Iowa", "Republican"), ("Iowa", "Democratic")},
       "von Hand: Iowa hat je einen Senator beider Parteien")],
    "Für jeden Staat die Parteien seiner Senatoren sammeln (Join über den Senatoren).", source="Serie 10, Aufgabe 3; Lösung eigen")
_TAGE = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
_MT = {(m, t) for m, t in _TAGE.items()} | {(2, 29)}
_ex("SW10.4a", "MonatTage ∘ MonatTage⁻¹", "Sei MonatTage die Relation zu P(x, y): »Der Monat x hat y Tage.« Bestimmen Sie MonatTage ∘ MonatTage⁻¹.",
    lambda: rl.relation_compose(_MT, rl.relation_inverse(_MT)),
    [E("Monate mit gemeinsamer Tageszahl", lambda r: set(r.relation), {(a, b) for a in _TAGE for b in _TAGE if _TAGE[a] == _TAGE[b]} | {(2, 2)}, "Definition 3, Mengenrechnung"),
     E("Äquivalenz", lambda r: rl.relation_properties(r, list(range(1, 13))).kind, "Äquivalenz", "Aufgabe 14")],
    "Die Monate 1 bis 12 für die Namen nehmen; [a, b] gilt, wenn a und b eine gemeinsame Tageszahl haben.", source="Serie 10, Aufgabe 4 a; Lösung eigen")
_ex("SW10.4b", "MonatTage⁻¹ ∘ MonatTage", "… MonatTage⁻¹ ∘ MonatTage.",
    lambda: rl.relation_compose(rl.relation_inverse(_MT), _MT),
    [E("Tageszahlen mit gemeinsamem Monat", lambda r: set(r.relation), {(28, 28), (28, 29), (29, 28), (29, 29), (30, 30), (31, 31)}, "von Hand: nur der Februar hat zwei Tageszahlen")],
    "[28, 29] kommt über den Februar zustande, sonst hat jeder Monat nur eine Tageszahl.", source="Serie 10, Aufgabe 4 b; Lösung eigen")
_ex("SW10.5", "Eigenschaften von gleich, kleiner, kleinergleich, istTeilerVon", "Welche Eigenschaften haben die Relationen gleich, kleiner, kleinergleich und istTeilerVon (hier auf {1, 2, 3, 4})?",
    lambda: _Teile("Eigenschaften", [(n, rl.relation_properties(rl.make_relation(n, _A4), _A4)) for n in ("gleich", "kleiner", "kleinergleich", "istTeilerVon")]),
    [E(n, lambda r, n=n: set(r.teile[n].properties), _eig({(x, y) for x in _A4 for y in _A4 if _F4[n](x, y)}, _A4), "Definition 4 bis 6, nach Definition gerechnet")
     for n in ("gleich", "kleiner", "kleinergleich", "istTeilerVon")]
    + [E("Art", lambda r: [r.teile[n].kind for n in ("gleich", "kleiner", "kleinergleich", "istTeilerVon")], ["Äquivalenz", "strikte Totalordnung", "Totalordnung", "Teilordnung"], "Definitionen 7 und 8")],
    "Je Eigenschaft die Definition prüfen; reflexiv, symmetrisch und transitiv zusammen ergeben eine Äquivalenz.", source="Serie 10, Aufgabe 5; Lösung eigen")
_ex("SW10.6", "Alle Relationen R ⊂ {1, 2}²", "Bestimmen Sie alle Relationen R ⊂ {1, 2}² und geben Sie ihre Eigenschaften an.",
    lambda: rl.all_relations([1, 2]),
    [E("16 Relationen", lambda r: len(r.rows), 16, "2^(2²)"),
     E("Eigenschaften jeder Zeile", lambda r: all(set(p) == _eig(rel, [1, 2]) for rel, p, _ in r.rows), True, "nach Definition gerechnet")],
    "Jedes der 4 Paare ist drin oder nicht: 2⁴ Möglichkeiten.", source="Serie 10, Aufgabe 6; Lösung eigen")
_A7 = {"a": {(2, 2), (2, 3), (2, 4), (3, 2), (3, 3), (3, 4)}, "b": {(2, 4), (4, 2)}, "c": {(1, 1), (1, 2), (2, 1), (2, 2), (3, 3), (4, 4)},
       "d": {(1, 2), (2, 3), (3, 4)}, "e": {(1, 3), (1, 4), (2, 3), (2, 4), (3, 1), (3, 4)}, "f": {(1, 1), (2, 2), (3, 3), (4, 4)},
       "g": {(1, 3), (2, 4), (3, 3), (4, 1)}, "h": {(1, 1), (2, 2), (3, 1), (4, 2)}, "i": {(1, 1), (2, 1), (3, 1), (4, 1), (1, 2), (1, 3), (1, 4)},
       "j": {(1, 2), (2, 3), (3, 4), (4, 1)}}
for _k, _v in _A7.items():
    _ex(f"SW10.7{_k}", f"Eigenschaften von R ({_k})", f"Welche Eigenschaften hat R = {rl.make_relation(_v, _A4).text} ⊂ {{1, 2, 3, 4}}²?",
        (lambda v=_v: rl.relation_properties(v, _A4)),
        [E("Eigenschaften", lambda r: set(r.properties), _eig(_v, _A4), "Definition 4 bis 6, nach Definition gerechnet")],
        "Reflexiv und irreflexiv zuerst an der Diagonale prüfen; transitiv: jedes [x, y], [y, z] braucht [x, z].", source=f"Serie 10, Aufgabe 7 {_k}; Lösung eigen")
_ex("SW10.8", "Anzahl der Relationen R ⊂ {1, 2, 3}²", "Wie viele verschiedene Relationen R ⊂ {1, 2, 3}² gibt es?",
    lambda: _Teile("Anzahl", [("|P(A²)|", rl.all_relations([1, 2, 3]))]),
    [E("2⁹ = 512", lambda r: len(r.teile["|P(A²)|"].rows), 512, "9 Paare, je drin oder nicht")], "A² hat 9 Paare; jede Teilmenge ist eine Relation.", source="Serie 10, Aufgabe 8; Lösung eigen")
_C8 = {"a": (["reflexiv", "transitiv"], ["symmetrisch"]), "b": (["reflexiv", "symmetrisch"], ["transitiv"]), "c": (["transitiv", "symmetrisch"], ["reflexiv"]),
       "d": (["reflexiv"], ["symmetrisch", "transitiv"]), "e": (["symmetrisch"], ["reflexiv", "transitiv"]), "f": (["transitiv"], ["reflexiv", "symmetrisch"]),
       "g": ([], ["reflexiv", "symmetrisch", "transitiv"])}
for _k, (_m, _n) in _C8.items():
    _ex(f"SW10.8{_k}", f"Relation auf {{1, 2, 3}} mit {', '.join(_m) or 'keiner Eigenschaft'}" + (f", nicht {', '.join(_n)}" if _m else ""),
        f"Finden Sie eine Relation R ⊂ {{1, 2, 3}}², die {'zwar ' + ' und '.join(_m) + ' aber ' if _m else ''}{'nicht ' if len(_n) == 1 else 'weder '}{(' noch ' if len(_n) > 1 else '').join(_n)} ist.",
        (lambda m=_m, n=_n: rl.find_relation([1, 2, 3], m, n)),
        [E("hat die verlangten Eigenschaften", lambda r, m=_m: set(m) <= _eig(r.relation, [1, 2, 3]), True, "nach Definition gerechnet"),
         E("hat die verbotenen nicht", lambda r, n=_n: not (set(n) & _eig(r.relation, [1, 2, 3])), True, "nach Definition gerechnet")],
        "Mit möglichst wenigen Paaren probieren; die leere Relation ist transitiv und symmetrisch.", source=f"Serie 10, Aufgabe 8 {_k}; Lösung eigen")


_V11 = {(x, x) for x in (1, 2, 3, 4)} | {(1, 2), (2, 1), (3, 4), (4, 3)}


def _vertrauen_gegenbeispiel():
    """Aufgabe 11 b: reflexiv und transitiv, jedes x hat ein y != x mit y R x, aber nicht alle vertrauen sich."""
    res = rl.relation_properties(_V11, [1, 2, 3, 4])
    res.title = "Aufgabe 11 b: Gegenbeispiel zur Vertrauensrelation"
    res.steps.append(Step("Gegenbeispiel", "A = {1, 2, 3, 4}; die Gruppen {1, 2} und {3, 4} vertrauen sich gegenseitig. R ist reflexiv und transitiv, jede Organisation hat eine andere, die ihr vertraut, "
                          "aber [1, 3] ist nicht in R: nicht alle vertrauen sich.", items=[("R", rl.make_relation(_V11, [1, 2, 3, 4]).text), ("[1, 3] in R", False)], rule="Gegenbeispiel"))
    return res


_ex("SW10.11b", "Web of Trust: Gegenbeispiel", "Jede Organisation x ∈ A hat eine Organisation y ∈ A \\ {x}, die ihr vertraut (R reflexiv und transitiv). Vertrauen sich dann alle gegenseitig? Begründen Sie oder geben Sie ein Gegenbeispiel an.",
    _vertrauen_gegenbeispiel,
    [E("reflexiv und transitiv", lambda r: {"reflexiv", "transitiv"} <= set(r.properties), True, "Voraussetzung der Aufgabe"),
     E("jedes x hat ein y ≠ x mit y R x", lambda r: all(any(y != x and (y, x) in _V11 for y in (1, 2, 3, 4)) for x in (1, 2, 3, 4)), True, "Voraussetzung der Aufgabe"),
     E("nicht alle vertrauen sich", lambda r: (1, 3) not in _V11, True, "[1, 3] fehlt")],
    "Zwei getrennte Zweiergruppen genügen.", kind="optional", source="Serie 10, Aufgabe 11 b (optional); Lösung eigen")
_CB = {("a", "d"), ("b", "a"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "c")}
_ex("SW10.B1", "Hüllen von R = {[a, d], [b, a], [b, c], [c, a], [c, d], [d, c]}", "Bestimmen Sie die reflexive, symmetrische und transitive Hülle.",
    lambda: rl.relation_closures(_CB),
    [E("reflexive Hülle", lambda r: set(r.reflexive.relation), _CB | {(x, x) for x in "abcd"}, "Definition 7"),
     E("symmetrische Hülle", lambda r: set(r.symmetric.relation), _CB | {(y, x) for x, y in _CB}, "Definition 7"),
     E("transitive Hülle", lambda r: set(r.transitive.relation), _warshall(_CB, list("abcd")), "Warshall, unabhängig")],
    "Transitiv: nach jedem neuen Paar wieder alle Paare prüfen.", source="Serie 10, Seite 10 (Beispiel im Text)")
_ex("SW10.12", "Hüllen der Relationen aus Aufgabe 7", "Bestimmen Sie für die Relationen der Aufgabe 7 je die reflexive, symmetrische und transitive Hülle.",
    lambda: _Teile("Hüllen", [(k, rl.relation_closures(v, _A4)) for k, v in _A7.items()]),
    [E(f"7{k}: Hüllen", lambda r, k=k, v=v: (set(r.teile[k].reflexive.relation), set(r.teile[k].symmetric.relation), set(r.teile[k].transitive.relation)),
       (set(v) | {(x, x) for x in _A4}, set(v) | {(y, x) for x, y in v}, _warshall(v, _A4)), "Definition 7, unabhängig gerechnet") for k, v in _A7.items()],
    "Reflexiv: Diagonale ergänzen. Symmetrisch: Umkehrpaare ergänzen. Transitiv: wiederholen, bis nichts mehr dazukommt.", source="Serie 10, Aufgabe 12; Lösung eigen")
_ex("SW10.B2", "Äquivalenzklassen der Kongruenz modulo 3", "Bestimmen Sie die Äquivalenzklassen von x ≡ y genau dann, wenn x − y durch 3 teilbar ist (auf ℤ).",
    lambda: rl.residue_classes(3),
    [E("3 Klassen", lambda r: len(r.classes), 3, "Reste 0, 1, 2"),
     E("Klasse i = Zahlen mit Rest i", lambda r: all(all(x % 3 == i for x in c) for i, c in enumerate(r.classes)), True, "Python %")],
    "Zwei Zahlen sind äquivalent, wenn sie den gleichen Rest haben.", source="Serie 10, Seite 12 (Beispiel im Text)")
_ex("SW10.13", "Äquivalenzklassen modulo 12", "x ≡ y genau dann, wenn x − y durch 12 teilbar ist (auf ℤ). Bestimmen Sie alle Äquivalenzklassen.",
    lambda: rl.residue_classes(12),
    [E("12 Klassen", lambda r: len(r.classes), 12, "Reste 0 bis 11"),
     E("Klasse i = Zahlen mit Rest i", lambda r: all(all(x % 12 == i for x in c) for i, c in enumerate(r.classes)), True, "Python %")],
    "Die Klassen sind die Reste modulo 12.", source="Serie 10, Aufgabe 13; Lösung eigen")
_ex("SW10.14", "Äquivalenzklassen von MonatTage ∘ MonatTage⁻¹", "MonatTage ∘ MonatTage⁻¹ ist eine Äquivalenzrelation. Was sind die Äquivalenzklassen?",
    lambda: rl.equivalence_classes(rl.relation_compose(_MT, rl.relation_inverse(_MT)), list(range(1, 13))),
    [E("Klassen nach Tageszahl", lambda r: sorted(map(sorted, r.classes)), [[1, 3, 5, 7, 8, 10, 12], [2], [4, 6, 9, 11]], "31, 28/29 und 30 Tage")],
    "Zwei Monate sind äquivalent, wenn sie eine gemeinsame Tageszahl haben.", source="Serie 10, Aufgabe 14; Lösung eigen")
_ex("SW10.15a", "Hasse-Diagramm: kleiner auf {1, …, 5}", "Zeichne das Hasse-Diagramm der Relation kleiner auf {1, 2, 3, 4, 5}.",
    lambda: rl.hasse_diagram(rl.make_relation("kleiner", [1, 2, 3, 4, 5])),
    [E("eine Kette", lambda r: r.edges, [(1, 2), (2, 3), (3, 4), (4, 5)], "von Hand")], "Nur die direkten Nachfolger zeichnen.", source="Serie 10, Aufgabe 15 a; Lösung eigen")
_ex("SW10.15b", "Hasse-Diagramm: Teilmenge auf P({1, 2, 3, 4})", "Zeichne das Hasse-Diagramm der Relation Teilmenge auf P({1, 2, 3, 4}).",
    lambda: rl.hasse_diagram(rl.make_relation("Teilmenge", rl.power_set({1, 2, 3, 4}))),
    [E("Ebenen 1, 4, 6, 4, 1", lambda r: [len(l) for l in r.levels], [1, 4, 6, 4, 1], "Mächtigkeit der Teilmengen: C(4, k)"),
     E("32 Linien", lambda r: len(r.edges), 4 * 8, "jede Linie fügt ein Element hinzu: 4·2³")],
    "Je Ebene die Teilmengen gleicher Grösse; Linie, wenn sich genau ein Element unterscheidet.", source="Serie 10, Aufgabe 15 b; Lösung eigen")
_ex("SW10.15c", "Hasse-Diagramm: istTeilerVon auf {1, 2, 3, 4, 6, 8, 12}", "Zeichne das Hasse-Diagramm der Relation istTeilerVon auf {1, 2, 3, 4, 6, 8, 12}.",
    lambda: rl.hasse_diagram(rl.make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12])),
    [E("Linien", lambda r: r.edges, [(1, 2), (1, 3), (2, 4), (2, 6), (3, 6), (4, 8), (4, 12), (6, 12)], "von Hand"),
     E("maximale Elemente 8 und 12", lambda r: r.maximal, [8, 12], "kein Vielfaches in der Menge")],
    "Linie von a nach b, wenn a Teiler von b ist und kein c dazwischen liegt.", source="Serie 10, Aufgabe 15 c; Lösung eigen")
_ex("SW10.15d", "Hasse-Diagramm: alphabetisch auf {a, aba, abb, aab, aa, aaaa}", "Zeichne das Hasse-Diagramm der Relation alphabetisch auf {a, aba, abb, aab, aa, aaaa}.",
    lambda: rl.hasse_diagram(rl.make_relation("alphabetisch", ["a", "aba", "abb", "aab", "aa", "aaaa"])),
    [E("Totalordnung: eine Kette", lambda r: [e[0] for e in r.edges] + [r.edges[-1][1]], sorted(["a", "aba", "abb", "aab", "aa", "aaaa"]), "sorted() ordnet lexikografisch")],
    "Alphabetisch (Lexikon) ordnet je zwei Wörter: es ist eine Kette.", source="Serie 10, Aufgabe 15 d; Lösung eigen")
_PL = {"TwitterClient": ["JavaScript", "HTML/CSS"], "TwitterServer": ["C++", "Java", "Scala", "Ruby"], "AmazonClient": ["JavaScript", "HTML/CSS"], "AmazonServer": ["C++", "Java", "Perl"]}
_GL = {"Tom": ["HTML/CSS", "JavaScript", "Java"], "Sam": ["HTML/CSS"], "Ann": ["JavaScript", "Ruby", "Python"], "Eve": ["Ruby", "C++", "Perl"]}
_PL_R = {(p, l) for p, ls in _PL.items() for l in ls}
_GL_R = {(p, l) for p, ls in _GL.items() for l in ls}
_inv = lambda r: {(b, a) for a, b in r}      # noqa: E731
_ex("LG10.a", "Datenbank: Programmierer, Sprachen, Projekte", "Bestimmen Sie ProgrammerLanguage ∘ ProjectLanguage⁻¹, ProgrammerLanguage ∘ ProgrammerLanguage⁻¹ und ProjectLanguage ∘ ProjectLanguage⁻¹.",
    lambda: _Teile("Verkettungen", [("Programmer ∘ Project⁻¹", rl.relation_compose(_GL_R, rl.relation_inverse(_PL_R))),
                                   ("Programmer ∘ Programmer⁻¹", rl.relation_compose(_GL_R, rl.relation_inverse(_GL_R))),
                                   ("Project ∘ Project⁻¹", rl.relation_compose(_PL_R, rl.relation_inverse(_PL_R)))]),
    [E("Programmierer–Projekte", lambda r: set(r.teile["Programmer ∘ Project⁻¹"].relation), _verk(_GL_R, _inv(_PL_R)), "Definition 3, Mengenrechnung"),
     E("Programmierer–Programmierer", lambda r: set(r.teile["Programmer ∘ Programmer⁻¹"].relation), _verk(_GL_R, _inv(_GL_R)), "Definition 3"),
     E("Projekt–Projekt", lambda r: set(r.teile["Project ∘ Project⁻¹"].relation), _verk(_PL_R, _inv(_PL_R)), "Definition 3")],
    "Über die gemeinsame Sprache verketten.", source="Lerngerüst Serie 10 (a); Lösung eigen")
_C10 = [{("a", "b"), ("b", "c"), ("b", "d"), ("c", "a")}, {("a", "a"), ("a", "c"), ("b", "a"), ("b", "c"), ("b", "d"), ("c", "b"), ("c", "d"), ("d", "a")},
        {("a", "a"), ("a", "b"), ("a", "d"), ("b", "b"), ("b", "a"), ("c", "d"), ("d", "d")}, {("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")},
        {("a", "a"), ("b", "b"), ("c", "c"), ("d", "d")}, {("a", "a"), ("a", "c"), ("c", "a"), ("c", "c"), ("c", "d"), ("d", "c"), ("d", "d")},
        {("a", "a"), ("b", "b"), ("b", "c"), ("c", "b"), ("c", "c"), ("d", "d")}, {("a", "a"), ("b", "b"), ("b", "d"), ("c", "c"), ("c", "d"), ("d", "b"), ("d", "c"), ("d", "d")},
        {("a", "a"), ("a", "b"), ("a", "c"), ("b", "a"), ("b", "b"), ("b", "c"), ("c", "a"), ("c", "c"), ("d", "d")}]
_ex("LG10.c", "Eigenschaften und Hüllen von neun Relationen auf {a, b, c, d}", "Welche Eigenschaften haben die neun Relationen R auf {a, b, c, d}? Bestimmen Sie auch die reflexive, symmetrische und transitive Hülle.",
    lambda: _Teile("Relationen", [(f"R{i + 1}", rl.relation_closures(r, list("abcd"))) for i, r in enumerate(_C10)]),
    [E(f"R{i + 1}: Hüllen", lambda r, i=i, v=v: (set(r.teile[f"R{i + 1}"].reflexive.relation), set(r.teile[f"R{i + 1}"].symmetric.relation), set(r.teile[f"R{i + 1}"].transitive.relation)),
       (set(v) | {(x, x) for x in "abcd"}, set(v) | {(y, x) for x, y in v}, _warshall(v, list("abcd"))), "Definition 7, unabhängig") for i, v in enumerate(_C10)]
    + [E(f"R{i + 1}: Eigenschaften", lambda r, i=i, v=v: set(rl.relation_properties(v, list("abcd")).properties), _eig(v, "abcd"), "nach Definition gerechnet") for i, v in enumerate(_C10)],
    "Je Relation die sechs Eigenschaften prüfen, dann die Hüllen wie in Aufgabe 12.", source="Lerngerüst Serie 10 (c); Lösung eigen")
_BYT = list(range(256))
_ex("LG10.d", "Relationen auf Bytes: Äquivalenzklassen", "Sind a R b ⟺ »Summe der 1-Bits in a und b ist durch 2 teilbar«, »die drei ersten Bits sind identisch« und »Bits an erster und letzter Stelle sind gleich« Äquivalenzen auf den Datenworten der Länge 1 Byte? Bestimmen Sie die Klassen.",
    lambda: _Teile("Bytes", [("gerade Summe", rl.equivalence_classes(rl.make_relation(lambda a, b: (bin(a).count("1") + bin(b).count("1")) % 2 == 0, _BYT), _BYT)),
                             ("drei erste Bits", rl.equivalence_classes(rl.make_relation(lambda a, b: a >> 5 == b >> 5, _BYT), _BYT)),
                             ("erstes und letztes Bit", rl.equivalence_classes(rl.make_relation(lambda a, b: (a >> 7, a & 1) == (b >> 7, b & 1), _BYT), _BYT))]),
    [E("Klassen: 2, 8, 4", lambda r: [len(r.teile[k].classes) for k in r.teile], [2, 8, 4], "gerade Anzahl 1-Bits / 2³ Anfänge / 2² Randbits")],
    "Die vierte Relation (»gleiche Anfangssequenz«) ist nicht eindeutig gestellt und fehlt hier.", source="Lerngerüst Serie 10 (d), ohne die vierte Relation; Lösung eigen")
_L15 = [(1,), (2,), (3,), (4,), (1, 2), (1, 3), (1, 4), (2, 3), (2, 4), (3, 4), (1, 2, 3), (1, 2, 4), (1, 3, 4), (2, 3, 4), (1, 2, 3, 4)]
_ex("LG10.e", "Listen: max(L1) < min(L2) als strenge Teilordnung", "R: max(L1) < min(L2) auf den 15 Listen. Begründen Sie, dass R eine strenge Teilordnung ist, und stellen Sie sie in einem Hasse-Diagramm dar.",
    lambda: rl.hasse_diagram(rl.make_relation(lambda a, b: max(a) < min(b), _L15)),
    [E("irreflexiv, antisymmetrisch, transitiv", lambda r: {"irreflexiv", "antisymmetrisch", "transitiv"} <= _eig({(a, b) for a in _L15 for b in _L15 if max(a) < min(b)}, _L15), True, "Definition 8, nach Definition gerechnet"),
     E("minimale Elemente (ohne Vorgänger)", lambda r: sorted(r.minimal), sorted(a for a in _L15 if not any(max(b) < min(a) for b in _L15)), "unabhängig")],
    "Irreflexiv: max(L) < min(L) ist nie wahr. Transitiv: max(L1) < min(L2) ⩽ max(L2) < min(L3).", source="Lerngerüst Serie 10 (e); Lösung eigen")


# ==========================================================================
# Serie 11 — Graphen als Datenstruktur
# ==========================================================================
# Die Serie-11-PDF enthält handschriftliche Lösungen (nur als Bild). Die Graphen wurden aus den Bildern abgeschrieben und gegen die
# Adjazenzlisten und -matrizen der Lösung gegengeprüft. Fehler der Handlösung stehen im Docstring von rechnen/graphen.py (Aufgabe 12, 14).
from ..rechnen import graphen as gr

_US = gr.graph([("LA", "LC"), ("LC", "J"), ("LC", "T"), ("J", "DB"), ("T", "O"), ("DB", "O")])
_ex("SW11.4", "Strassennetz: Nachbarschaft und Grad", "Geben Sie für alle Knoten des Strassennetzes die Nachbarschaft N(X) und den Grad g(X) an.",
    lambda: gr.neighborhood(_US),
    [E("Grade", lambda r: {k: v["g"] for k, v in r.value.items()}, {"LA": 1, "LC": 3, "J": 2, "T": 2, "DB": 2, "O": 2}, "Handlösung der Serie 11"),
     E("N(LC)", lambda r: set(r.value["LC"]["N"]), {"LA", "J", "T"}, "Handlösung der Serie 11")],
    "N(X) sind alle Knoten, die durch eine Kante mit X verbunden sind; g(X) zählt die Kanten an X.", source="Serie 11, Aufgabe 4")
_D5 = gr.graph(list(zip("ABBCCDEEFFH", "BCEDEGBFEHG")), directed=True, nodes=list("ABCDEFGH"))
_ex("SW11.5", "Gerichteter Graph: Eingangs- und Ausgangsmenge und -grad", "Geben Sie für alle Knoten die Eingangsmenge N_in, die Ausgangsmenge N_out, den Eingangsgrad und den Ausgangsgrad an.",
    lambda: gr.neighborhood(_D5),
    [E("Eingangsgrade A bis H", lambda r: [r.value[x]["g_in"] for x in "ABCDEFGH"], [0, 2, 1, 1, 3, 1, 2, 1], "Handlösung der Serie 11"),
     E("Ausgangsgrade A bis H", lambda r: [r.value[x]["g_out"] for x in "ABCDEFGH"], [1, 2, 2, 1, 2, 2, 0, 1], "Handlösung der Serie 11"),
     E("Summe g_in = Summe g_out = |E|", lambda r: sum(v["g_in"] for v in r.value.values()) == sum(v["g_out"] for v in r.value.values()) == 11, True, "Handshaking Lemma, gerichtet")],
    "N_out(X): Pfeile, die von X wegzeigen; N_in(X): Pfeile, die auf X zeigen.", source="Serie 11, Aufgabe 5")
_E9 = {1: [("A", "B"), ("B", "C"), ("B", "E"), ("C", "D"), ("C", "E"), ("D", "E"), ("D", "G"), ("E", "F"), ("F", "H"), ("G", "H")],
       2: [("A", "H"), ("B", "D"), ("B", "E"), ("C", "H"), ("C", "E"), ("E", "F"), ("F", "G")],
       3: [("A", "B"), ("A", "C"), ("B", "H"), ("B", "E"), ("C", "D"), ("C", "H"), ("D", "G"), ("D", "H"), ("E", "B"), ("G", "F")],
       4: [("A", "B"), ("A", "D"), ("A", "C"), ("D", "A")]}
_N9 = {1: list("ABCDEFGH"), 2: list("ABCDEFGH"), 3: list("ABCDEFGH"), 4: list("ABCD")}
_L9 = {1: ["B", "ACE", "BDE", "CEG", "BCDF", "EH", "DH", "FG"], 2: ["H", "DE", "EH", "B", "BCF", "EG", "F", "AC"],
       3: ["BC", "EH", "DH", "GH", "B", "", "F", ""], 4: ["BCD", "", "", "A"]}
_G9 = {k: gr.Graph(_E9[k], nodes=_N9[k], directed=k in (3, 4)) for k in _E9}
for _k in _G9:
    _ex(f"SW11.9{'abcd'[_k - 1]}", f"Graph {_k}: Adjazenzliste, Adjazenzmatrix, Inzidenzmatrix", f"Speichern Sie Graph {_k} als Adjazenzliste, Adjazenzmatrix und Inzidenzmatrix.",
        (lambda k=_k: gr.graph_storage(_G9[k])),
        [E("Adjazenzliste", lambda r, k=_k: [sorted(r.value["liste"][x]) for x in _N9[k]], [sorted(s) for s in _L9[_k]], "Handlösung der Serie 11"),
         E("Adjazenzmatrix", lambda r, k=_k: r.value["adjazenz"], [[1 if b in _L9[_k][i] else 0 for b in _N9[_k]] for i in range(len(_N9[_k]))], "aus der Adjazenzliste der Handlösung"),
         E("Inzidenzmatrix: eine Spalte je Kante", lambda r, k=_k: all(len(row) == len(_E9[k]) for row in r.value["inzidenz"]), True, "|E| Spalten")],
        "Die Adjazenzliste nennt je Knoten seine Nachbarn; die Matrizen haben je Knoten eine Zeile; Inzidenzmatrix: je Kante eine Spalte (gerichtet Start +1, Ende −1).", source=f"Serie 11, Aufgabe 9 (Graph {_k})")
_ex("SW11.11", "Kosten der Suche nach einer Kante", "Wie viele Elemente müssen im schlechtesten Fall durchsucht werden, um in Graph 1 die Nachbarschaft von E zu bestimmen bzw. zu prüfen, ob E und B verbunden sind (Adjazenzliste, -matrix, Inzidenzmatrix)?",
    lambda: gr.lookup_costs(_G9[1], "E", "B"),
    [E("Verbindung E–B prüfen: Liste, Matrix, Inzidenz", lambda r: [r.value[("A", s)] for s in ("Adjazenzliste", "Adjazenzmatrix", "Inzidenzmatrix")], [3, 1, 10], "Handlösung: g(B), 1, |E|"),
     E("Nachbarschaft von E: Liste, Matrix, Inzidenz", lambda r: [r.value[("B", s)] for s in ("Adjazenzliste", "Adjazenzmatrix", "Inzidenzmatrix")], [4, 8, 70], "g(E), |V|, |E|·(|V|−1)")],
    "Adjazenzliste: die Liste des Knotens durchlaufen; Matrix: eine Zeile; Inzidenzmatrix: alle Kanten.", source="Serie 11, Aufgabe 11")
_ex("SW11.12", "Isomorphie-Test: 200 Knoten", "Ein Rechner prüft eine Abbildung auf Isomorphie in 0.001 s. Wie lange braucht der Test aller bijektiven Abbildungen zweier Graphen mit 200 Knoten?",
    lambda: gr.isomorphism_time(200, "0.001"),
    [E("200! Abbildungen", lambda r: r.value["abbildungen"], math.factorial(200), "math.factorial"),
     E("log10(Sekunden)", lambda r: round(math.log10(r.value["sekunden"].numerator) - math.log10(r.value["sekunden"].denominator), 3), round(math.lgamma(201) / math.log(10) - 3, 3), "log10(200!) − 3"),
     E("Jahre ≈ 10³⁶⁴", lambda r: "10^364" in r.summary, True, "Zusammenfassung")],
    "200! ist die Zahl der Abbildungen. Die Handlösung vergisst den Faktor 0.001 (siehe rechnen/graphen.py).", source="Serie 11, Aufgabe 12 (mit Korrektur der Handlösung)")
_PET = [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("E", "A"), ("A", "F"), ("B", "G"), ("C", "H"), ("D", "I"), ("E", "J"), ("F", "H"), ("H", "J"), ("J", "G"), ("G", "I"), ("I", "F")]
_F13 = dict(zip("ABCDEFGHIJ", [1, 2, 3, 4, 5, 0, 7, 9, 6, 8]))
_ex("SW11.13", "Petersen-Graph: Isomorphie", "Sind der Petersen-Graph (A bis J) und der Graph mit der Abbildung f isomorph? Belegen Sie mit der Abbildung.",
    lambda: gr.is_isomorphic(gr.Graph(_PET, nodes=list("ABCDEFGHIJ")), gr.Graph([(_F13[a], _F13[b]) for a, b in _PET], nodes=[_F13[x] for x in "ABCDEFGHIJ"])),
    [E("isomorph", lambda r: r.isomorphic, True, "die Abbildung f der Aufgabe erhält alle Kanten"),
     E("gefundenes f erhält die Kanten", lambda r: {frozenset((r.mapping[a], r.mapping[b])) for a, b in _PET} == {frozenset((_F13[a], _F13[b])) for a, b in _PET}, True, "Kantenmengen gleich nach Abbildung")],
    "Je Knoten gleicher Grad und gleiche Nachbarschaft; die Matrizen müssen nach der Abbildung übereinstimmen.", source="Serie 11, Aufgabe 13")
_H = {1: "A-B, A-C, A-E, B-D, B-F, C-D, C-G, D-H, E-F, E-G, F-H, G-H", 2: "J-O, J-P, J-L, O-I, O-M, P-I, P-K, I-N, L-M, L-K, M-N, K-N",
      3: "B-G, B-C, B-A, G-A, G-F, C-D, A-D, A-E, F-E, D-E", 4: "J-K, K-M, M-H, J-L, L-M, L-H, L-N, N-I, H-I"}
_ex("SW11.14", "Isomorphie von vier Graphen", "Welche der Graphen 1 bis 4 sind isomorph?",
    lambda: _Teile("Isomorphie", [("Graph 1 und 2", gr.is_isomorphic(_H[1], _H[2])), ("Graph 3 und 4", gr.is_isomorphic(_H[3], _H[4]))]),
    [E("Graph 1 ≅ Graph 2", lambda r: r.teile["Graph 1 und 2"].isomorphic, True, "Handlösung der Serie 11"),
     E("Graph 3 ≇ Graph 4", lambda r: r.teile["Graph 3 und 4"].isomorphic, False, "verschiedene Knotenzahl")],
    "Zuerst Knoten- und Kantenzahl und die Grade vergleichen.", source="Serie 11, Aufgabe 14 (Handlösung nennt Graph 2 irrtümlich zweimal)")
_ex("LG11.a", "Durchschnittlicher Knotengrad: 25 Flughäfen, 1000 Verbindungen", "Wie viele Flugverbindungen hat ein Flughafen durchschnittlich, wenn der Graph mit 25 Flughäfen 1000 Kanten hat?",
    lambda: gr.average_degree(25, 1000),
    [E("2·1000 / 25 = 80", lambda r: r.value, 80, "Handshaking Lemma"),
     E("Warnung: ein einfacher Graph hat höchstens 300 Kanten", lambda r: bool(r.warnings), True, "25·24/2 = 300 < 1000: parallele Kanten nötig")],
    "Σ g = 2·|E|, geteilt durch die Zahl der Knoten.", source="Lerngerüst Serie 11 (a); Lösung eigen (Hinweis: parallele Kanten nötig)")
_ex("LG11.c", "Isomorphie zweier Graphenpaare", "Sind die Graphen isomorph? Geben Sie die Abbildung der Knoten an und belegen Sie die Isomorphie mit Adjazenzmatrizen.",
    lambda: _Teile("Isomorphie", [("Fünfeck", gr.is_isomorphic("A-B, B-C, C-D, D-E, E-A", "1-4, 4-2, 2-5, 5-3, 3-1")),
                                   ("Zweites Paar", gr.is_isomorphic("A-B, A-D, A-E, B-C, B-D, B-E, C-D, D-E", "1-5, 1-4, 1-3, 2-5, 2-3, 3-5, 3-4, 4-5"))]),
    [E("beide Paare isomorph", lambda r: [t.isomorphic for t in r.teile.values()], [True, True], "Abbildung belegt mit Adjazenzmatrizen")],
    "Die Graphen wurden aus den Abbildungen des Lerngerüsts abgeschrieben (nur (c) in diesem Werkzeug).", source="Lerngerüst Serie 11 (c)")

# ==========================================================================
# Serie 12 — Spezielle Graphen
# ==========================================================================
# Die Serie 12 enthält nur Aufgabenstellungen; die Lösungen sind eigene Rechnungen mit unabhängiger Brute-Force-Probe.
# Nicht abgedeckt (Aufgaben mit Zeichnungen, die nicht abgeschrieben wurden): 2, 6, 9, 12 sowie die optionalen 11 (nur K₃,₃), 13.
from ..rechnen import spezialgraphen as spg

_ex("SW12.1a", "Kanten eines k-regulären Graphen", "Wie viele Kanten hat ein k-regulärer Graph mit n Knoten? (hier k = 3, n = 8)",
    lambda: spg.regular_graph(8, 3),
    [E("n·k/2 = 12", lambda r: r.value, 12, "Handshaking Lemma"), E("Beispielgraph hat Grad 3", lambda r: all(r.graph.degree(x) == 3 for x in r.graph.nodes), True, "geprüft am Beispiel")],
    "Σ g = n·k = 2·|E|.", source="Serie 12, Aufgabe 1 a; Lösung eigen")
_ex("SW12.1b", "Kanten von Kₙ", "Wie viele Kanten hat der vollständige Graph Kₙ? (hier n = 7)",
    lambda: spg.complete_graph(7),
    [E("n(n−1)/2 = 21", lambda r: r.value, 21, "Handshaking Lemma, (n−1)-regulär"), E("gezählte Kanten", lambda r: len(r.graph.edges), math.comb(7, 2), "math.comb")],
    "Jeder Knoten hat n − 1 Nachbarn, jede Kante wird doppelt gezählt.", source="Serie 12, Aufgabe 1 (zweite Teilaufgabe, dort wieder »a)« beschriftet); Lösung eigen")
_ex("SW12.3", "Spielturnier: zehn Teams, je vier Gegner", "Zehn Teams, jedes spielt gegen vier andere. Wie können Sie das Planungsproblem mit einem Graphen beschreiben?",
    lambda: spg.regular_graph(10, 4),
    [E("4-regulärer Graph mit 10 Knoten", lambda r: (len(r.graph.nodes), {r.graph.degree(x) for x in r.graph.nodes}), (10, {4}), "Modell: Team = Knoten, Spiel = Kante"),
     E("20 Spiele", lambda r: r.value, 20, "10·4/2")],
    "Knoten = Teams, Kante = Spiel; jeder Knoten hat Grad 4.", source="Serie 12, Aufgabe 3; Lösung eigen")
_T4 = {"A": [1, 3], "B": [1, 7], "C": [1, 2], "D": [1, 7, 3], "E": [2, 5], "F": [2, 4, 3], "G": [6, 3]}
_ex("SW12.4", "Aufgaben auf sieben Personen verteilen", "Ist es möglich, die sieben Aufgaben so auf die sieben Personen zu verteilen, dass jede genau eine löst? Stellen Sie das Problem mit einem Graphen dar.",
    lambda: spg.assignment(_T4),
    [E("möglich", lambda r: r.possible, True, "perfektes Matching gefunden"),
     E("gültige Zuordnung", lambda r: all(r.assignment[p] in _T4[p] for p in _T4) and sorted(r.assignment.values()) == list(range(1, 8)), True, "jede Aufgabe genau einmal, jede Person bei einer ihrer Aufgaben")],
    "Bipartiter Graph Personen–Aufgaben; gesucht ist ein perfektes Matching.", source="Serie 12, Aufgabe 4; Lösung eigen")
_ex("SW12.5", "Matchings mit k Kanten im Kₙ", "Wie viele verschiedene Matchings mit k Kanten gibt es im vollständigen Graphen Kₙ? (hier n = 6, k = 2)",
    lambda: spg.count_matchings(6, 2),
    [E("45", lambda r: r.value, math.comb(6, 4) * 3, "C(6, 4)·3 Zerlegungen von 4 Knoten in 2 Paare"), E("n!/(2^k·k!·(n−2k)!)", lambda r: r.value, math.factorial(6) // (4 * 2 * 2), "von Hand")],
    "Die 2k Knoten wählen, dann in Paare zerlegen.", kind="optional", source="Serie 12, Aufgabe 5 (optional); Lösung eigen")
_ex("SW12.7", "Bipartit mit |L| = |R|: Gradsummen", "Gegeben sei ein bipartiter Graph mit |L| = |R|. Welche Behauptungen stimmen: a) Summe der Knotengrade in L und R ist identisch, b) die Summe in L ist gerade, c) die Summe in L und R ist gerade? (Beispiel K₃,₃)",
    lambda: spg.complete_bipartite(3, 3),
    [E("a) Summe in L = Summe in R = |E|", lambda r: sum(r.graph.degree(x) for x in r.L) == sum(r.graph.degree(x) for x in r.R) == 9, True, "jede Kante hat ein Ende in L und eins in R"),
     E("b) falsch: die Summe in L ist 9, ungerade", lambda r: sum(r.graph.degree(x) for x in r.L) % 2 == 1, True, "Gegenbeispiel K₃,₃"),
     E("c) stimmt: Summe L + Summe R = 2·|E|", lambda r: (sum(r.graph.degree(x) for x in r.L) + sum(r.graph.degree(x) for x in r.R)) % 2 == 0, True, "Handshaking Lemma")],
    "Jede Kante zählt genau einmal zur Summe in L und einmal zu der in R.", source="Serie 12, Aufgabe 7; Lösung eigen")
_ex("SW12.8", "Grösste Kantenzahl eines vollständigen bipartiten Graphen", "Wie viele Kanten kann ein vollständiger bipartiter Graph mit total n Knoten maximal haben? (hier n = 7)",
    lambda: spg.max_bipartite_edges(7),
    [E("⌊n²/4⌋ = 12", lambda r: r.value, 12, "von Hand: 3·4"), E("Brute Force über a·(7−a)", lambda r: r.value, max(a * (7 - a) for a in range(1, 7)), "Python max()")],
    "|L| = a, |R| = n − a: a·(n−a) ist am grössten bei möglichst gleichen Seiten.", source="Serie 12, Aufgabe 8; Lösung eigen")
_ex("SW12.10", "Schranken für planare Graphen", "Warum gilt 2·|E| ⩾ 3·|F|, |E| ⩽ 3·|V| − 6, und warum ist der durchschnittliche Knotengrad kleiner als 6? (Beispiel V = 8, E = 12)",
    lambda: spg.planar_bounds(V=8, E=12),
    [E("höchstens 3·8 − 6 = 18 Kanten", lambda r: r.value["max_kanten"], 18, "Theorem von Euler"), E("12 Kanten erfüllen die Schranke", lambda r: r.value["erfuellt"], True, "12 ⩽ 18")],
    "Jede Fläche hat mindestens 3 Randkanten, jede Kante grenzt an höchstens 2 Flächen; dann Euler einsetzen.", source="Serie 12, Aufgabe 10; Lösung eigen")
_ex("SW12.11", "The Utilities Problem ist nicht planar", "Begründen Sie mit dem Theorem von Euler, dass der Graph des The Utilities Problem (K₃,₃) nicht planar ist.",
    lambda: spg.planar_check(spg.complete_bipartite(3, 3).graph),
    [E("nicht planar", lambda r: r.planar, False, "|E| = 9 > 2·6 − 4 = 8"), E("Begründung nennt die Schranke 2·|V| − 4", lambda r: "2·|V| − 4" in "".join(s.detail for s in r.steps), True, "Beweis der Aufgabe")],
    "Bipartit heisst ohne Dreiecke: jede Fläche hat mindestens 4 Randkanten, also |E| ⩽ 2·|V| − 4.", kind="optional", source="Serie 12, Aufgabe 11 (optional); Lösung eigen")
_ex("SW12.14", "Kanten eines Baums", "Wie viele Kanten hat ein Baum mit n Knoten? (hier n = 10)",
    lambda: spg.tree_edge_count(10),
    [E("n − 1 = 9", lambda r: r.value, 9, "jeder Nicht-Wurzel-Knoten hat genau eine Kante zum Elternknoten")], "Wurzel wählen und die Kanten zu den Elternknoten zählen.", source="Serie 12, Aufgabe 14; Lösung eigen")
_ex("SW12.15", "3-facher Baum mit Tiefe 8", "Wie viele Knoten kann ein 3-facher Baum mit maximaler Tiefe 8 höchstens haben?",
    lambda: spg.max_tree_nodes(3, 8),
    [E("9841", lambda r: r.value, sum(3 ** i for i in range(9)), "Python: 1 + 3 + … + 3⁸")], "Tiefe i hat höchstens 3ⁱ Knoten; geometrische Summe.", source="Serie 12, Aufgabe 15; Lösung eigen")
_TR = {1: "A-B, A-E, C-D, D-F", 2: "A-C, B-C, B-E, C-F, D-E", 3: "A-D, B-E, B-F, C-D, C-F", 4: "A-C, A-D, A-F, B-F, C-E, C-F"}
_ex("SW12.16", "Sind die vier Graphen Bäume?", "Sind die folgenden als Adjazenzliste gespeicherten Graphen Bäume? (Kantenlisten aus den Listen abgeleitet)",
    lambda: _Teile("Bäume", [(f"Graph {k}", spg.tree_check(v)) for k, v in _TR.items()]),
    [E("Graph 1 bis 4: nein, ja, ja, nein", lambda r: [r.teile[f"Graph {k}"].is_tree for k in (1, 2, 3, 4)], [False, True, True, False], "zusammenhängend und kreisfrei, von Hand"),
     E("|E| = |V| − 1 und zusammenhängend", lambda r: [len(t.graph.edges) == len(t.graph.nodes) - 1 and t.connected for t in r.teile.values()], [False, True, True, False], "Probe")],
    "Zusammenhängend und kreisfrei; oder |E| = |V| − 1 bei zusammenhängendem Graphen.", source="Serie 12, Aufgabe 16; Lösung eigen (Kantenlisten aus den Adjazenzlisten abgeschrieben)")
_ex("SW12.B1", "Baum mit Wurzel A: Eltern, Kinder, Geschwister, innere Knoten", "Bestimmen Sie im Baum der Seite 11 mit Wurzel A innere Knoten, Blätter, Tiefe, und für E den Eltern-, die Kind- und den Geschwisterknoten.",
    lambda: spg.tree_structure("A-B, A-C, C-D, C-E, E-F, E-G, E-H, G-I", "A"),
    [E("E: Eltern C, Kinder F, G, H, Geschwister D", lambda r: (r.parent["E"], r.children["E"], r.siblings["E"]), ("C", ["F", "G", "H"], ["D"]), "Text der Serie, Seite 11"),
     E("innere Knoten (inkl. Wurzel)", lambda r: r.inner, ["A", "C", "E", "G"], "innere Knoten haben Kinder"),
     E("Tiefe", lambda r: r.depth, {"A": 0, "B": 1, "C": 1, "D": 2, "E": 2, "F": 3, "G": 3, "H": 3, "I": 4}, "Kanten bis zur Wurzel")],
    "Der Elternknoten liegt näher an der Wurzel; Kinder desselben Elternknotens sind Geschwister.", source="Serie 12, Seite 11 (Beispiel im Text)")
_ex("LG12.a", "Kanten eines 5-regulären Graphen mit 10 Knoten", "Wie viele Kanten hat ein 5-regulärer Graph mit 10 Knoten?",
    lambda: spg.regular_graph(10, 5), [E("25", lambda r: r.value, 25, "10·5/2")], "Σ g = 2·|E|.", source="Lerngerüst Serie 12 (a)")
_ex("LG12.b", "Kein 3-regulärer Graph mit 7 Knoten", "Warum gibt es keinen 3-regulären Graphen mit 7 Knoten?",
    lambda: spg.regular_graph(7, 3),
    [E("existiert nicht", lambda r: r.exists, False, "n·k = 21 ist ungerade"), E("keine Kantenzahl", lambda r: r.value, None, "|E| = 21/2 ist keine ganze Zahl")],
    "Die Summe aller Grade muss gerade sein.", source="Lerngerüst Serie 12 (b)")
_ex("LG12.c", "Cliquenzahl im bipartiten und im vollständigen Graphen", "Wie gross ist die Cliquenzahl in einem bipartiten Graphen, wie in einem vollständigen Graphen?",
    lambda: _Teile("Cliquenzahl", [("bipartit (K₃,₄)", spg.clique_number(spg.complete_bipartite(3, 4).graph)), ("vollständig (K₅)", spg.clique_number(spg.complete_graph(5).graph))]),
    [E("bipartit: 2", lambda r: r.teile["bipartit (K₃,₄)"].number, 2, "kein Dreieck, aber Kanten"), E("vollständig Kₙ: n", lambda r: r.teile["vollständig (K₅)"].number, 5, "alle Knoten paarweise verbunden")],
    "Beispiele K₃,₄ und K₅; allgemein: bipartit höchstens 2 (ein Dreieck wäre ein Kreis ungerader Länge), Kₙ genau n.", source="Lerngerüst Serie 12 (c)")
_SRV = {"A1": ["S1", "S2", "S3"], "A2": ["S2", "S4"], "A3": ["S1", "S3", "S5"], "A4": ["S3", "S4", "S5"], "A5": ["S1", "S2", "S5"]}
_ex("LG12.d", "Fünf Aufgaben auf fünf Server", "Ist es möglich, die fünf Aufgaben auf die fünf Server zu verteilen, wenn jeder Server nur eine Aufgabe ausführen soll? Stellen Sie das Problem mit einem Graphen dar.",
    lambda: spg.assignment(_SRV),
    [E("möglich", lambda r: r.possible, True, "perfektes Matching"), E("gültig", lambda r: all(r.assignment[a] in _SRV[a] for a in _SRV) and len(set(r.assignment.values())) == 5, True, "alle Server verschieden")],
    "Bipartiter Graph Aufgaben–Server mit Kanten bei »ausführbar auf«.", source="Lerngerüst Serie 12 (d)")
_ex("LG12.e", "Bauer: 8 Pfosten, 11 Gitterdrähte, wie viele Weiden", "Ein Bauer schlägt 8 Pfosten ein und spannt 11 sich nicht kreuzende Gitterdrähte. Wie viele Weiden sind umzäunt?",
    lambda: spg.euler_formula(V=8, E=11),
    [E("|F| = 5 Flächen", lambda r: r.value, 5, "2 − 8 + 11"), E("4 umzäunte Weiden (ohne äussere Fläche)", lambda r: r.value - 1, 4, "die äussere Fläche ist keine Weide")],
    "Theorem von Euler nach |F| auflösen; die äussere Fläche abziehen.", source="Lerngerüst Serie 12 (e); Annahme: das Gitter ist zusammenhängend")
_ex("LG12.f", "Blätter eines 4-fachen Baums mit Tiefe 3", "Wie viele Blattknoten kann ein 4-facher Baum mit maximaler Tiefe 3 höchstens haben?",
    lambda: spg.max_tree_nodes(4, 3), [E("4³ = 64", lambda r: r.leaves, 64, "alle Knoten der letzten Ebene")], "Höchstens 4ⁱ Knoten in Tiefe i.", source="Lerngerüst Serie 12 (f)")
_M12 = [[0, 0, 1, 0, 0, 0, 1, 0], [0, 0, 0, 1, 0, 0, 0, 0], [1, 0, 0, 1, 0, 1, 0, 0], [0, 1, 1, 0, 0, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 0, 1], [0, 0, 1, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 1, 1, 0, 0, 0]]
_ex("LG12.g", "Baum aus der Adjazenzmatrix, Wurzel C", "Die Adjazenzmatrix eines Baums mit Wurzelknoten C (3. Spalte) ist gegeben. Bestimmen Sie innere Knoten, Blattknoten, Eltern-, Kind- und Geschwisterknoten.",
    lambda: spg.tree_structure(gr.Graph.from_adjacency_matrix(_M12, list("ABCDEFGH")), "C"),
    [E("innere Knoten", lambda r: r.inner, ["A", "C", "D", "H"], "Knoten mit Kindern, aus der Matrix gelesen"),
     E("Blattknoten", lambda r: r.leaves, ["B", "E", "F", "G"], "Knoten ohne Kinder"),
     E("D: Kinder B, H", lambda r: r.children["D"], ["B", "H"], "Zeile D der Matrix")],
    "Zeile = Nachbarn; von C aus nach aussen gehen.", source="Lerngerüst Serie 12 (g)")


# ==========================================================================
# Reihenfolge: je Woche erst die Serie, dann die Beispiele, dann das Lerngerüst
# ==========================================================================
def _sortierschluessel(e: Exercise):
    art = {"Serie": 0, "optional": 1, "Beispiel": 2, "Lerngerüst": 3}.get(e.kind, 4)
    teile = [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|[A-Za-z]+", e.id.split(".", 1)[1])]
    return e.week, art, teile


for _e in sorted(EXERCISES.values(), key=_sortierschluessel):
    EXERCISES[_e.id] = EXERCISES.pop(_e.id)
