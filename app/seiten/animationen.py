"""
Die zwölf Erklärfilme (grafik/anim_*.py) den Rechnungen der Seiten zuordnen, ganz ohne Fenster.

`szenen(seite, eingaben)` nennt die Filme, die zu dieser Rechnung passen (Beschriftung, Schlüssel);
`auftrag(seite, eingaben, schluessel, qualitaet, theme)` baut den Auftrag für `anim.render` und wirft
ValueError mit einem deutschen Satz, wenn die Eingabe für den Film nicht passt (zu gross, kein Beweis …).
Der Film »Rechenweg« (jedes Ergebnis Schritt für Schritt) kommt von der Seite selbst.
"""

from __future__ import annotations

import re

from dmatkit.grafik import anim_algorithmen, anim_aussagenlogik, anim_induktion, anim_kalkuel
from dmatkit.grafik import anim_praedikate, anim_rekursion, anim_zaehlen
from seiten.rechnungen import (InputError, get_int, get_text, read_formulas, read_funcs, read_universes,
                               _int_list)

#: (Seite, Rechnung) -> [(Beschriftung, Schlüssel)]
FILME = {
    ("logik", "tt"): [("Wahrheitstabelle Schritt für Schritt", "wahrheitstabelle")],
    ("logik", "simplify"): [("Umformungskette", "aequivalenz")],
    ("praedikate", "quant"): [("Quantor als Schleife", "quantoren")],
    ("kalkuel", "entails"): [("Resolutionsbeweis", "resolution")],
    ("kalkuel", "res"): [("Resolutionsbeweis", "resolution")],
    ("kalkuel", "derive"): [("Ableitung mit Schlussregeln", "schlussregel")],
    ("algorithmen", "growth"): [("Wachstum der Funktionen", "wachstum")],
    ("algorithmen", "landau"): [("Die O-Notation", "o_notation")],
    ("rekursion", "tree"): [("Aufrufbaum", "aufrufbaum")],
    ("induktion", "sum"): [("Dominoeffekt", "domino"), ("Ungerade Zahlen und Quadrate", "induktion_quadrate")],
    ("induktion", "coins"): [("Dominoeffekt", "domino")],
    ("induktion", "loop"): [("Dominoeffekt", "domino")],
    ("zaehlen", "fund"): [("Kombinationen zählen", "kombinationen")],
    ("zaehlkomplex", "div"): [("Inklusion und Exklusion", "inklusion")],
}

def szenen(seite: str, p: dict) -> list[tuple[str, str]]:
    out = list(FILME.get((seite, p.get("action")), ()))
    if (seite, p.get("action")) == ("zaehlen", "fund") and (p.get("fk") != "comb" or p.get("fr") == "ja"):
        return []                  # der Film zeigt Kombinationen ohne Wiederholung
    return out


def auftrag(seite: str, p: dict, schluessel: str, qualitaet: str, theme):
    """Der Auftrag für den Film `schluessel` zur Rechnung `p`; ValueError/InputError mit Satz, wenn er nicht passt."""
    kw = dict(theme=theme, quality=qualitaet)
    if schluessel == "wahrheitstabelle":
        return anim_aussagenlogik.job_from_wahrheitstabelle(get_text(p, "f", "die Formel"), **kw)
    if schluessel == "aequivalenz":
        return anim_aussagenlogik.job_from_aequivalenz(get_text(p, "f", "die Formel"), **kw)
    if schluessel == "quantoren":
        spec = get_text(p, "qs", "die Quantoren")
        unis = read_universes(p.get("qu", ""), spec)
        if len(unis) != 1:
            raise ValueError("Der Film zeigt einen Quantor mit einer Variablen, etwa ∀x.")
        kind = "forall" if "∀" in spec or "forall" in spec.lower() else "exists"
        return anim_praedikate.job_from_quantoren(kind, next(iter(unis.values())),
                                                  get_text(p, "qp", "das Prädikat"), "p", **kw)
    if schluessel in ("resolution", "schlussregel"):
        wb, q = read_formulas(p.get("wb", "")), get_text(p, "q", "die Anfrage Q")
        fn = anim_kalkuel.job_from_resolution if schluessel == "resolution" else anim_kalkuel.job_from_schlussregel
        return fn(wb, q, **kw)
    if schluessel == "wachstum":
        funcs = read_funcs(p.get("gf", ""))
        nvals = _int_list(p.get("gn", ""), "die n-Werte") or [10]
        return anim_algorithmen.job_from_wachstum(funcs, n_max=max(4, min(max(nvals), 40)), **kw)
    if schluessel == "o_notation":
        n = lambda t: re.sub(r"\bx\b", "n", get_text(p, t, "die Funktion"))
        return anim_algorithmen.job_from_o_notation(n("lf"), n("lg"), **kw)
    if schluessel == "aufrufbaum":
        alg = p.get("ralg", "mergeSort")
        if alg == "mergeSort":
            arg = _int_list(p.get("rarg", ""), "die Liste")
        else:
            arg = get_int(p, "rarg", "n", 1, 12)
        return anim_rekursion.job_from_aufrufbaum(alg, arg, **kw)
    if schluessel == "domino":
        aussage = {"sum": f"Σ ({p.get('ut', '')}) = {p.get('uc', '')}",
                   "coins": "n = 2a + 5b", "loop": f"{p.get('la', '')}ⁿ mod {p.get('lm', '')} ∈ Reste"}.get(p.get("action"), "")
        n0 = {"sum": lambda: get_int(p, "u0", "n₀", 0, 100), "coins": lambda: 4}.get(p.get("action"), lambda: 0)()
        return anim_induktion.job_from_domino(aussage, n0=n0, **kw)
    if schluessel == "induktion_quadrate":
        return anim_induktion.job_from_induktion_quadrate(**kw)
    if schluessel == "kombinationen":
        return anim_zaehlen.job_from_kombinationen(get_int(p, "fn", "n", 1, 6), get_int(p, "fk2", "k", 1, 4), **kw)
    if schluessel == "inklusion":
        teiler = _int_list(p.get("dd", ""), "die Teiler") or []
        return anim_zaehlen.job_from_inklusion(get_int(p, "dl", "n", 1, 10 ** 9), teiler, **kw)
    raise ValueError(f"Unbekannter Film {schluessel!r}.")
