"""
Prüfung der Rechnungen mit Wolfram|Alpha, ganz ohne Fenster: AppID, Anfragen, Antworten lesen,
Bericht. `run_wolfram_checks(appid, seite, eingaben, ergebnis, ask=…)` lässt sich im Test mit einer
Attrappe für `ask` aufrufen; `wolfram_support` sagt, ob und warum eine Rechnung prüfbar ist.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Sequence

import sympy as sp

import dmatkit as dk
from dmatkit.rechnen.core import fmt
from seiten.rechnungen import _groups, _ints, get_int

MINUS = "−"


# ==========================================================================
# Wolfram|Alpha
# ==========================================================================

def ssl_context():
    """
    Der Zertifikatsspeicher für die Anfragen.

    Ein mit pyenv gebautes Python benutzt den Speicher der OpenSSL-Version,
    gegen die es gebaut wurde — der ist auf macOS oft leer. Ist das Paket
    certifi vorhanden, nehmen wir dessen Zertifikate; das ist derselbe Satz,
    den auch Browser verwenden, und erspart jede Bastelei am System.
    """
    import ssl
    if os.environ.get("SSL_CERT_FILE"):
        return ssl.create_default_context()      # bewusst gesetzt, respektieren
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


WOLFRAM_URL = "https://api.wolframalpha.com/v2/query"
WOLFRAM_SITE = "https://www.wolframalpha.com/input"
APPID_FILE = Path.home() / ".dmatkit_wolfram_appid"
#: Wer schon eine AppID für anakit oder lialkit hinterlegt hat, braucht sie nicht noch einmal.
APPID_FALLBACKS = (Path.home() / ".anakit_wolfram_appid", Path.home() / ".gauss_wolfram_appid")
USER_AGENT = "dmatkit-app/1.0"
_CACHE: dict[str, str] = {}


def load_appid() -> str:
    key = os.environ.get("WOLFRAM_APPID", "").strip()
    if key:
        return key
    for path in (APPID_FILE, *APPID_FALLBACKS):
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value:
            return value
    return ""


def save_appid(key: str) -> None:
    APPID_FILE.write_text(key.strip(), encoding="utf-8")
    try:
        APPID_FILE.chmod(0o600)
    except OSError:
        pass

def browser_url(query: str) -> str:
    return f"{WOLFRAM_SITE}?i={urllib.parse.quote(query)}"


def explain_network_error(reason) -> str:
    """
    Macht aus dem technischen Grund einer fehlgeschlagenen Anfrage einen
    Satz, der sagt, woran es liegt und was zu tun ist.
    """
    import ssl
    import socket

    text = str(reason)
    if isinstance(reason, ssl.SSLCertVerificationError) or \
            "CERTIFICATE_VERIFY_FAILED" in text:
        try:
            import certifi                                    # noqa: F401
            return ("Das Sicherheitszertifikat liess sich nicht prüfen, obwohl "
                    "certifi vorhanden ist. Vermutlich hängt ein Netzwerkfilter "
                    "dazwischen, der den Verkehr aufbricht — probier ein "
                    "anderes Netz, etwa den Hotspot vom Handy.")
        except ImportError:
            return ("Das Sicherheitszertifikat liess sich nicht prüfen: diesem "
                    "Python fehlen die Wurzelzertifikate. „pip install certifi“ "
                    "ausführen und die App neu starten — sie nimmt die "
                    "Zertifikate dann von dort.")
    if isinstance(reason, socket.gaierror) or "Name or service not known" in text \
            or "nodename nor servname" in text:
        return ("Der Server api.wolframalpha.com war nicht auffindbar. Das "
                "deutet auf eine fehlende Internetverbindung oder einen "
                "blockierenden DNS hin.")
    if "Tunnel connection failed" in text or "proxy" in text.lower():
        return ("Ein Proxy im Netzwerk hat die Anfrage abgewiesen. In einem "
                "Firmen- oder Schulnetz hilft meist ein anderes Netz, etwa der "
                "Hotspot vom Handy.")
    if isinstance(reason, ConnectionRefusedError) or "refused" in text.lower():
        return ("Die Verbindung wurde abgewiesen — vermutlich blockiert eine "
                "Firewall oder ein Netzwerkfilter den Zugriff.")
    if isinstance(reason, (TimeoutError, socket.timeout)) or "timed out" in text:
        return ("Zeitüberschreitung beim Verbinden. Entweder ist die Leitung "
                "sehr langsam oder etwas blockiert die Anfrage.")
    return f"Keine Verbindung zu Wolfram|Alpha: {text}"


def cert_source() -> str:
    """Woher die Zertifikate kommen — gehört in die Diagnose."""
    if os.environ.get("SSL_CERT_FILE"):
        return "Zertifikat geprüft (SSL_CERT_FILE)."
    try:
        import certifi                                        # noqa: F401
        return "Zertifikat geprüft (certifi)."
    except ImportError:
        return "Zertifikat geprüft (Systemspeicher)."


def network_selftest(appid: str = "", timeout: float = 20) -> list[tuple[str, bool, str]]:
    """
    Prüft der Reihe nach: Namensauflösung, TLS-Verbindung, Antwort der API.
    Gibt je Schritt (Name, geklappt, Erläuterung) zurück.
    """
    import socket

    out: list[tuple[str, bool, str]] = []
    host = "api.wolframalpha.com"

    try:
        address = socket.gethostbyname(host)
        out.append(("Namensauflösung", True, f"{host} → {address}"))
    except OSError as exc:
        out.append(("Namensauflösung", False, explain_network_error(exc)))
        return out

    try:
        req = urllib.request.Request(f"https://{host}/",
                                     headers={"User-Agent": USER_AGENT})
        urllib.request.urlopen(req, timeout=timeout,
                               context=ssl_context()).read(64)
        out.append(("Verschlüsselte Verbindung", True, cert_source()))
    except urllib.error.HTTPError:
        # Eine Fehlerseite ist auch eine Antwort — die Leitung steht.
        out.append(("Verschlüsselte Verbindung", True, cert_source()))
    except urllib.error.URLError as exc:
        out.append(("Verschlüsselte Verbindung", False,
                    explain_network_error(exc.reason)))
        return out
    except OSError as exc:
        out.append(("Verschlüsselte Verbindung", False,
                    explain_network_error(exc)))
        return out

    if not appid:
        out.append(("AppID", False, "Noch keine AppID hinterlegt."))
        return out

    try:
        answer = wolfram_text(appid, "2+2", timeout=timeout)
        out.append(("Testabfrage 2+2", True, f"Antwort: {answer.splitlines()[0]}"))
    except RuntimeError as exc:
        out.append(("Testabfrage 2+2", False, str(exc)))
    return out


def wolfram_text(appid: str, query: str, timeout: float = 30) -> str:
    """Fragt die Full Results API und gibt den Klartext des Ergebnis-Pods."""
    if query in _CACHE:
        return _CACHE[query]
    params = urllib.parse.urlencode({
        "appid": appid, "input": query, "output": "json",
        "format": "plaintext", "podtimeout": "20",
    })
    req = urllib.request.Request(f"{WOLFRAM_URL}?{params}",
                                 headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout,
                                    context=ssl_context()) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError(
                "Die AppID wurde abgelehnt. Prüfe sie unter „AppID“ — eine "
                "frische AppID braucht manchmal ein paar Minuten.") from exc
        if exc.code == 429:
            raise RuntimeError("Zu viele Anfragen. Das kostenlose Kontingent "
                               "liegt bei 2000 Abfragen im Monat.") from exc
        raise RuntimeError(f"Wolfram antwortete mit HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(explain_network_error(exc.reason)) from exc
    except TimeoutError as exc:
        raise RuntimeError("Wolfram hat nicht rechtzeitig geantwortet. "
                           "Versuch es gleich noch einmal.") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Wolfram hat keine lesbare Antwort geschickt.") from exc
    except OSError as exc:                       # Verbindung abgebrochen u. ä.
        raise RuntimeError(explain_network_error(exc)) from exc

    qr = data.get("queryresult", {})
    if qr.get("error"):
        detail = qr.get("error")
        msg = detail.get("msg") if isinstance(detail, dict) else None
        raise RuntimeError(msg or "Wolfram meldet einen Fehler.")
    if not qr.get("success"):
        raise RuntimeError("Wolfram konnte die Anfrage nicht auswerten.")

    pods = qr.get("pods", [])
    preferred = [p for p in pods if p.get("id") in
                 ("Result", "Solution", "DecimalApproximation", "BaseConversion",
                  "BaseRepresentations", "Value")]
    for pod in preferred + pods:
        if pod.get("id") in ("Input", "InputInterpretation"):
            continue
        for sub in pod.get("subpods", []):
            text = (sub.get("plaintext") or "").strip()
            if text:
                _CACHE[query] = text
                return text
    raise RuntimeError("Wolfram hat kein Ergebnis zurückgegeben.")



# -- Eingaben für Wolfram und Antworten von Wolfram lesen ------------------
#
# Wolfram|Alpha versteht Wolfram-Language-Ausdrücke wie BooleanTable[…]. Für
# die Logik fragen wir immer dieselbe Sache: die Wahrheitstabelle eines
# Ausdrucks. Alles andere (Äquivalenz, Folgerung, Vereinfachung, Normalform)
# lässt sich darauf zurückführen: der Ausdruck ist genau dann überall wahr,
# wenn die Aussage gilt. Variablen heissen v1, v2, … — einzelne Buchstaben wie
# C, D, E, N, I haben bei Wolfram eine feste Bedeutung.

def wl(f, rename: dict) -> str:
    """Eine Formel als Wolfram-Language-Ausdruck."""
    kind = type(f).__name__
    if kind == "Var":
        return rename[f.name]
    if kind == "Const":
        return "True" if f.value else "False"
    args = ", ".join(wl(c, rename) for c in f.children)
    return {"Not": "Not", "And": "And", "Or": "Or", "Xor": "Xor", "Implies": "Implies",
            "Iff": "Equivalent"}[kind] + "[" + args + "]"


def table_query(expr, names: Sequence[str]) -> str:
    """BooleanTable-Anfrage für eine Formel über den Variablen `names`."""
    rename = {n: f"v{i + 1}" for i, n in enumerate(names)}
    return f"BooleanTable[{wl(expr, rename)}, {{{', '.join(rename.values())}}}]"


def our_vector(expr, names: Sequence[str]) -> list[bool]:
    """Unsere Wahrheitswerte in der Reihenfolge 0 0 / 0 1 / 1 0 / 1 1."""
    return [bool(expr.eval(env)) for env in dk.assignments(list(names))]


def parse_wolfram_bools(text: str) -> list[bool]:
    """Liest {True, False, …} aus Wolframs Antwort; ValueError, wenn nichts Lesbares dasteht."""
    words = re.findall(r"\b(true|false|t|f)\b", (text or "").lower())
    if not words:
        raise ValueError("nicht auswertbar: keine Wahrheitswerte gefunden")
    return [w in ("true", "t") for w in words]


def parse_wolfram_int(text: str) -> int:
    """Eine ganze Zahl aus Wolframs Antwort (»6 227 020 800«, »−4«, »6227020800«)."""
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = line.replace("−", "-").replace("’", "").replace("'", "")
    if "×10^" in line or "x10^" in line:
        raise ValueError("nicht auswertbar: Näherung statt ganzer Zahl")
    m = re.search(r"-?\d[\d ,  ]*", line)
    if not m:
        raise ValueError("nicht auswertbar: keine Zahl gefunden")
    digits = re.sub(r"[ ,  ]", "", m.group(0))
    return int(digits)


def parse_wolfram_number(text: str) -> float:
    """Eine Zahl, auch als Näherung wie »6.227×10^9« oder »≈ 1.9 × 10^9«."""
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = line.replace("−", "-").replace("’", "").replace("≈", " ")
    m = re.search(r"(-?\d[\d ,  ]*(?:\.\d+)?)\s*(?:[×x*·]\s*10\s*\^\s*\(?(-?\d+)\)?)?", line)
    if not m:
        raise ValueError("nicht auswertbar: keine Zahl gefunden")
    mant = float(re.sub(r"[ ,  ]", "", m.group(1)))
    return mant * 10 ** int(m.group(2)) if m.group(2) else mant


def parse_wolfram_base(text: str) -> str:
    """Ziffernfolge aus Wolframs Antwort wie »11001_2«, »ff₁₆« oder »0.101_2 (binary)«."""
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = re.split("[\u2080-\u2089]", line)[0].replace("−", "-")      # tiefgestellte Basis abschneiden
    m = re.match(r"\s*(-?[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)?)\s*(?:_\s*\{?\d+\}?|\(|$|\s)", line)
    if not m:
        raise ValueError("nicht auswertbar: keine Ziffernfolge gefunden")
    return m.group(1).upper()


def parse_wolfram_digits(text: str) -> str:
    """Die Dezimalziffern einer Näherung (»2.1036536536…«), ohne Auslassungspunkte."""
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = line.replace("≈", " ").replace("…", " ").replace("...", " ").replace(MINUS, "-")
    m = re.search(r"-?\d+(?:\.\d+)?", line)
    if not m:
        raise ValueError("nicht auswertbar: keine Zahl gefunden")
    return m.group(0)


def expand_periodic(text: str, base_digits: int = 40) -> str:
    """»2.10(365)« -> »2.10365365365…« (zum Vergleich mit Wolframs Näherung)."""
    m = re.fullmatch(r"(-?)(\d*)\.?(\d*)(?:\((\d+)\))?", text.replace(" ", ""))
    if not m:
        raise ValueError(text)
    sign, whole, pre, period = m.groups()
    frac = pre + ((period or "") * (base_digits // max(1, len(period or "1")) + 1))
    frac = frac[:base_digits]
    return f"{sign}{whole or '0'}" + ("." + frac if frac else "")


def prefix_equal(a: str, b: str, slack: int = 2) -> bool:
    """Stimmen zwei Ziffernfolgen in allen bis auf die letzten `slack` Stellen der kürzeren überein?"""
    n = min(len(a), len(b)) - slack
    return n >= 3 and a[:n] == b[:n]


# -- Vergleiche ---------------------------------------------------------------

@dataclass
class Check:
    """Ein einzelner Prüfpunkt im Bericht."""
    name: str
    status: str          # 'ok' | 'bad' | 'info' | 'error'
    ours: str = ""
    theirs: str = ""
    note: str = ""


class WolframReport:
    def __init__(self):
        self.checks: list[Check] = []
        self.texts: list[tuple[str, str]] = []     # (Frage, Wolframs Antwort)
        self.url: str = ""

    @property
    def verdict(self) -> str:
        if any(c.status == "bad" for c in self.checks):
            return "bad"
        if any(c.status == "error" for c in self.checks):
            return "warn"
        if any(c.status == "ok" for c in self.checks):
            return "ok"
        return "warn"

    @property
    def headline(self) -> str:
        return {
            "ok": "Wolfram|Alpha bestätigt das Ergebnis.",
            "bad": "Wolfram|Alpha kommt auf etwas anderes.",
            "warn": "Wolfram konnte nicht alles prüfen.",
        }[self.verdict]


def _ask(appid: str, queries: dict[str, str], ask=None) -> dict[str, object]:
    """Stellt die Anfragen nebeneinander und sammelt Antworten wie Fehler."""
    ask = ask or wolfram_text
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {key: pool.submit(ask, appid, q) for key, q in queries.items()}
        answers: dict[str, object] = {}
        for key, fut in futures.items():
            try:
                answers[key] = fut.result()
            except (RuntimeError, ValueError) as exc:
                answers[key] = exc
    # Scheitert alles, ist meist AppID oder Netz schuld — ein Bericht mit
    # lauter gleichen Fehlern hilft nicht.
    if answers and all(isinstance(v, Exception) for v in answers.values()):
        raise RuntimeError(str(next(iter(answers.values()))))
    return answers


def _first_line(answer) -> str:
    return str(answer).strip().splitlines()[0][:60] if str(answer).strip() else ""


def _note(report: WolframReport, label: str, answer) -> None:
    if isinstance(answer, str):
        report.texts.append((label, answer.replace("\n", "  ·  ")))


def _unreadable(report: WolframReport, name: str, ours: str, answer, exc) -> None:
    report.checks.append(Check(name, "info", ours=ours, note=(
        f"Wolframs Antwort „{_first_line(answer)}“ ist nicht auswertbar "
        f"({str(exc).replace('nicht auswertbar: ', '')}).")))


def check_table(report: WolframReport, name: str, expr, names: Sequence[str], answer,
                label: str = "", query: str = "", want_all_true: bool | None = None) -> None:
    """
    Vergleicht die Wahrheitstabelle von `expr` mit Wolframs BooleanTable.
    BooleanTable zählt mit »wahr« zuerst, wir mit »falsch« zuerst: der
    Vergleich dreht deshalb Wolframs Liste um.
    """
    ours = our_vector(expr, names)
    shown = "".join("1" if v else "0" for v in ours)
    if isinstance(answer, Exception):
        report.checks.append(Check(name, "error", ours=shown, note=str(answer)))
        return
    _note(report, label or name, answer)
    try:
        theirs = parse_wolfram_bools(answer)
    except ValueError as exc:
        _unreadable(report, name, shown, answer, exc)
        return
    theirs = theirs[::-1]
    if len(theirs) != len(ours):
        report.checks.append(Check(name, "info", ours=shown, note=(
            f"Wolfram lieferte {len(theirs)} statt {len(ours)} Werte — nicht vergleichbar.")))
        return
    same = theirs == ours
    report.checks.append(Check(name, "ok" if same else "bad", ours=shown,
                               theirs="" if same else "".join("1" if v else "0" for v in theirs),
                               note="Gleiche Wahrheitstabelle." if same else ""))


def check_int(report: WolframReport, name: str, ours: int, answer, label: str = "") -> None:
    if isinstance(answer, Exception):
        report.checks.append(Check(name, "error", ours=str(ours), note=str(answer)))
        return
    _note(report, label or name, answer)
    try:
        theirs = parse_wolfram_int(answer)
    except ValueError as exc:
        _unreadable(report, name, str(ours), answer, exc)
        return
    report.checks.append(Check(name, "ok" if theirs == ours else "bad", ours=str(ours),
                               theirs="" if theirs == ours else str(theirs)))


def check_digits(report: WolframReport, name: str, ours_text: str, theirs_text: str, answer,
                 label: str = "") -> None:
    """Wolframs Zifferndarstellung gegen unsere (nur die ersten Stellen, die Näherung rundet)."""
    if isinstance(answer, Exception):
        report.checks.append(Check(name, "error", ours=ours_text, note=str(answer)))
        return
    _note(report, label or name, answer)
    same = prefix_equal(ours_text.lower(), theirs_text.lower())
    report.checks.append(Check(name, "ok" if same else "bad", ours=ours_text,
                               theirs="" if same else theirs_text,
                               note="Die ersten Stellen stimmen überein." if same else ""))


def wolfram_term(expr, n: int) -> str:
    """f(n) als Anfrage: n wird in den Term eingesetzt, gerechnet wird bei Wolfram."""
    return re.sub(r"\bn\b", f"({n})", sp.sstr(expr)).replace("**", "^")


def check_maxn(report: WolframReport, name: str, res, ans_at, ans_next) -> None:
    """f(n) ≤ B < f(n+1) mit Wolframs Werten für f(n) und f(n+1)."""
    shown = f"n = {res.n}"
    for a in (ans_at, ans_next):
        if isinstance(a, Exception):
            report.checks.append(Check(name, "error", ours=shown, note=str(a)))
            return
    try:
        at, nxt = parse_wolfram_number(ans_at), parse_wolfram_number(ans_next)
    except ValueError as exc:
        _unreadable(report, name, shown, ans_at, exc)
        return
    budget = float(res.budget)
    ok = at <= budget * (1 + 1e-9) and nxt > budget * (1 - 1e-9)
    report.checks.append(Check(
        name, "ok" if ok else "bad", ours=shown,
        theirs="" if ok else f"f(n) = {at:.6g}, f(n+1) = {nxt:.6g}, B = {budget:.6g}",
        note=f"Wolfram: f({res.n}) = {at:.6g} ≤ B = {budget:.6g} < f({res.n + 1}) = {nxt:.6g}." if ok else ""))


UNSUPPORTED = ("Für diese Rechnung gibt es keine Prüfung mit Wolfram|Alpha — sie lässt sich dort "
               "nicht robust vergleichen.")


def check_sci(report: WolframReport, name: str, ours: int, answer, label: str = "") -> None:
    """Sehr grosse Zahl: Mantisse und Zehnerpotenz aus Wolframs »2.5 × 10^364« gegen unsere ganze Zahl."""
    shown = f"{str(ours)[0]}.{str(ours)[1:7]} × 10^{len(str(ours)) - 1}"
    if isinstance(answer, Exception):
        report.checks.append(Check(name, "error", ours=shown, note=str(answer)))
        return
    _note(report, label or name, answer)
    m = re.search(r"(\d(?:\.\d+)?)\s*[×x]\s*10\s*\^\s*\(?(-?\d+)", str(answer).replace("−", "-"))
    if not m:
        _unreadable(report, name, shown, answer, ValueError("nicht auswertbar: keine Zehnerpotenz gefunden"))
        return
    mant, exp = float(m.group(1)), int(m.group(2))
    same = exp == len(str(ours)) - 1 and abs(mant - float(f"{str(ours)[0]}.{str(ours)[1:12]}")) < 1e-9 * 10
    report.checks.append(Check(name, "ok" if same else "bad", ours=shown, theirs="" if same else f"{m.group(1)} × 10^{exp}"))


def _prod(parts) -> str:
    return "".join(f"({x})" for x in parts)


def zaehl_fragen(page: str, p: dict, r) -> list[tuple[str, str, int, str]]:
    """
    Wolfram-Anfragen für Zählergebnisse: (Name, Anfrage, unser Wert, »int« oder »sci«). Jede Anfrage ist eine
    einfache Rechnung, die Wolfram|Alpha einzeln versteht. ValueError mit dem Grund, wenn sich nichts vergleichen lässt.
    """
    a, v = p.get("action"), (getattr(r, "count", None) if r is not None else 0)
    val = getattr(r, "value", None) if r is not None else 0
    if page == "zaehlen":
        if a == "rule":
            z = _ints(p.get("zs", ""), "die Grössen", 0, 10 ** 12)
            q = {"sum": "+".join(map(str, z)), "product": "*".join(map(str, z)), "assign": f"{z[0]}/{z[-1]}",
                 "compl": f"{z[0]}-{z[-1]}"}[p.get("zr", "product")]
            return [("Ergebnis", q, v, "int")]
        if a == "fund":
            k, rep = p.get("fk", "comb"), p.get("fr") == "ja"
            if k == "permrep":
                s = _ints(p.get("fs", ""), "die Wiederholungen", 1, 5000)
                return [("Anzahl", f"{sum(s)}!/(" + "*".join(f"{x}!" for x in s) + ")", v, "int")]
            n = get_int(p, "fn", "n", 0, 5000)
            if k == "perm":
                return [("Anzahl", f"{n}!", v, "int")]
            kk = get_int(p, "fk2", "k", 0, 5000)
            if k == "var":
                if kk > n and not rep:
                    raise ValueError("Mit k > n gibt es keine Variation ohne Wiederholungen: dort nichts zu vergleichen.")
                return [("Anzahl", f"{n}^{kk}" if rep else f"{n}!/({n}-{kk})!", v, "int")]
            return [("Anzahl", f"binomial({n}+{kk}-1,{kk})" if rep else f"binomial({n},{kk})", v, "int")]
        if a == "bits":
            n = get_int(p, "bn", "n", 0, 5000)
            if not (p.get("bk") or "").strip():
                return [("Anzahl", f"2^{n}", v, "int")]
            k = get_int(p, "bk", "k", 0, n)
            return [("Anzahl", f"sum binomial({n}, i) for i=0 to {k}" if p.get("bm") == "hoechstens" else f"binomial({n},{k})", v, "int")]
        if a == "surj":
            n, m = get_int(p, "sn", "n", 0, 400), get_int(p, "sm", "m", 1, 200)
            return [("Anzahl", f"sum (-1)^i binomial({m},i) ({m}-i)^{n} for i=0 to {m}", v, "int")]
        if a == "grid":
            rr, u = get_int(p, "gr", "rechts", 0, 5000), get_int(p, "gu", "oben", 0, 5000)
            if (p.get("gv") or "").strip():
                x, y = _ints(p["gv"], "den Punkt", 0, 5000)
                return [("Wege über den Punkt", f"binomial({x + y},{x})*binomial({rr - x + u - y},{rr - x})", v, "int")]
            return [("Wege", f"binomial({rr + u},{rr})", v, "int")]
    if page == "zaehlkomplex":
        if a == "ie":
            return [("Grösse der Vereinigung", "Length[Union[" + ",".join("{" + ",".join(map(str, g)) + "}" for g in _groups(p.get("im"), "die Mengen")) + "]]", v, "int")]
        if a == "sieve" and p.get("sk") != "unused":
            n = get_int(p, "sn", "n", 1, 400)
            return [("Vertauschungen mit mindestens einem festen Platz", f"{n}!-subfactorial({n})", v, "int")]
        if a == "gf":
            gs = _groups(p.get("gm"), "die erlaubten Werte", 0, 5000)
            t = get_int(p, "gt", "die Summe", 0, 5000)
            poly = _prod("+".join(f"x^{x}" for x in g) for g in gs)
            return [("Koeffizient", f"SeriesCoefficient[{poly}, {{x, 0, {t}}}]", v, "int")]
        if a == "coins":
            cs = _ints(p.get("cm", ""), "die Münzen", 1, 5000)
            t = get_int(p, "ct", "den Betrag", 0, 5000)
            den = f"1-({'+'.join(f'x^{c}' for c in cs)})" if p.get("co") == "ja" else _prod(f"1-x^{c}" for c in cs)
            return [("Koeffizient", f"SeriesCoefficient[1/({den}), {{x, 0, {t}}}]", v, "int")]
    if page == "graphen":
        if a == "avg":
            if val is not None and Fraction(val).denominator != 1:
                raise ValueError("Der Durchschnitt ist nicht ganzzahlig: die Antwort von Wolfram|Alpha ließe sich nicht sicher lesen.")
            n, m = get_int(p, "gn", "n", 1, 10 ** 9), get_int(p, "gm", "m", 0, 10 ** 12)
            return [("Durchschnittsgrad", f"2*{m}/{n}", int(val or 0), "int")]
        if a == "isotime":
            n = get_int(p, "zn", "n", 1, 10 ** 6)
            return [("Dauer in Jahren", f"{n}! * {p.get('zs', '0.001')} seconds in years", int(val["jahre"]) if val else 0, "sci")]
    if page == "spezialgraphen":
        if a == "family":
            n, f = get_int(p, "sn", "n", 1, 60), p.get("sf", "complete")
            k = get_int(p, "sk", "k", 0, 60)
            if not isinstance(val, int) and r is not None:
                raise ValueError("Diesen Graphen gibt es nicht: dort nichts zu vergleichen.")
            return [("Kanten", {"complete": f"binomial({n},2)", "regular": f"{n}*{k}/2", "kbip": f"{n}*{k}"}[f], val, "int")]
        if a == "countm":
            n, k = get_int(p, "cn", "n", 0, 60), get_int(p, "ck", "k", 0, 30)
            if 2 * k > n:
                raise ValueError("Mit 2k > n gibt es keine solchen Matchings: dort nichts zu vergleichen.")
            return [("Matchings", f"{n}!/(2^{k}*{k}!*({n}-2*{k})!)", val, "int")]
        if a == "maxbip":
            return [("Grösste Kantenzahl", f"floor({get_int(p, 'mn', 'n', 1, 10 ** 6)}^2/4)", val, "int")]
        if a == "euler":
            V, E, Fl = (_opt(p, k) for k in ("ev", "ee", "ef"))
            if [V, E, Fl].count(None) != 1:
                raise ValueError("Genau eine Grösse muss fehlen, damit es etwas zu berechnen gibt.")
            q = f"2+{E}-{Fl}" if V is None else f"{V}+{Fl}-2" if E is None else f"2-{V}+{E}"
            return [("Fehlende Grösse", q, val, "int")]
        if a == "pbound":
            V = _opt(p, "pv")
            if V is None or V < 3:
                raise ValueError("Die Schranke gibt es erst ab |V| = 3: dort nichts zu vergleichen.")
            q = f"2*{V}-4" if p.get("et") == "ja" else f"3*{V}-6"
            return [("Höchste Kantenzahl", q, val["max_kanten"] if isinstance(val, dict) else 0, "int")]
        if a == "treenum":
            if p.get("tw") == "nodes":
                k, d = get_int(p, "tk", "k", 1, 60), get_int(p, "td", "die Tiefe", 0, 200)
                if k < 2:
                    raise ValueError("Für k = 1 gilt die Formel nicht: dort nichts zu vergleichen.")
                return [("Höchste Knotenzahl", f"({k}^({d}+1)-1)/({k}-1)", val, "int")]
            return [("Kanten", f"{get_int(p, 'tn', 'n', 1, 10 ** 9)}-1", val, "int")]
    raise ValueError(UNSUPPORTED)


def _opt(p: dict, key: str):
    return get_int(p, key, key, 0, 10 ** 6) if (p.get(key) or "").strip() else None


def wolfram_support(page: str, p: dict, result=None) -> str:
    """Leer, wenn sich die Rechnung prüfen lässt; sonst der Grund."""
    a = p.get("action")
    ok = {
        "datentypen": {"bool", "intop", "base", "frombase", "repeat", "fracbin"},
        "logik": {"tt", "equiv", "impl", "simplify", "nf"},
        "kalkuel": {"entails", "res", "cnf", "derive"},
        "algorithmen": {"maxn"},
        "zaehlen": {"rule", "fund", "bits", "surj", "grid"},
        "zaehlkomplex": {"ie", "sieve", "gf", "coins"},
        "graphen": {"avg", "isotime"},
        "spezialgraphen": {"family", "countm", "maxbip", "euler", "pbound", "treenum"},
    }
    if a not in ok.get(page, set()):
        return UNSUPPORTED
    if page == "datentypen" and result is not None:
        if a == "bool" and result.formula.variables():
            return "Mit Variablen lässt sich der Ausdruck bei Wolfram nicht prüfen."
        if a == "repeat" and getattr(result, "base", 10) != 10:
            return "Periodische Zahlen prüft Wolfram|Alpha nur im Dezimalsystem."
        if a == "base" and not 2 <= int(getattr(result, "base", 2)) <= 36:
            return UNSUPPORTED
    if page in ("zaehlen", "zaehlkomplex", "graphen", "spezialgraphen"):
        try:
            zaehl_fragen(page, p, result)
        except ValueError as exc:
            return str(exc)
    return ""


def wolfram_subtitle(page: str) -> str:
    return {
        "datentypen": "Vergleicht Umrechnungen, Brüche und Ganzzahl-Operationen mit Wolfram|Alpha.",
        "logik": "Vergleicht die Wahrheitstabelle mit BooleanTable bei Wolfram|Alpha.",
        "praedikate": "Für Quantoren gibt es keine Prüfung bei Wolfram|Alpha.",
        "kalkuel": "Prüft über die Wahrheitstabelle, ob die Folgerung beziehungsweise Umformung gilt.",
        "algorithmen": "Prüft das grösste n: f(n) ≤ Budget < f(n + 1) bei Wolfram|Alpha.",
        "induktion": "Für Induktion gibt es keine Prüfung bei Wolfram|Alpha. Die Probe mit konkreten Werten steht im Rechenweg.",
        "zaehlen": "Rechnet die Anzahl mit Binomialkoeffizient, Fakultät oder Summe bei Wolfram|Alpha nach (IPv4-Teilnetz ausgenommen).",
        "zaehlkomplex": "Vergleicht Vereinigung, Fixpunktfreie und Koeffizienten der erzeugenden Funktion mit Wolfram|Alpha; Teilbarkeit und Rekursion nicht.",
        "relationen": "Für Relationen gibt es keine Prüfung bei Wolfram|Alpha. Die Proben (Gegenbeispiele, Aufzählung) stehen im Rechenweg.",
        "graphen": "Prüft den Durchschnittsgrad und die Laufzeit n! · t bei Wolfram|Alpha; Graphen selbst versteht es nicht robust.",
        "spezialgraphen": "Prüft die Zahlen (Kanten, Matchings, Euler, Schranken, Bäume) bei Wolfram|Alpha; Matching, Bipartit und Planar nicht.",
        "rekursion": "Für Rekursion gibt es keine Prüfung bei Wolfram|Alpha. Die Rechnung prüft sich selbst (Probe im Rechenweg).",
    }[page]


def _vars_of(*formulas) -> list[str]:
    names: set[str] = set()
    for f in formulas:
        names |= set(f.variables())
    return sorted(names)


def _table_check_for(report, appid, label, expr, names, ask, title, want=None):
    q = table_query(expr, names)
    report.url = report.url or browser_url(q)
    ans = _ask(appid, {"t": q}, ask)["t"]
    check_table(report, title, expr, names, ans, label=label, query=q)


def run_wolfram_checks(appid: str, page: str, p: dict, result, ask=None) -> WolframReport:
    """
    Prüft eine Rechnung mit Wolfram|Alpha. `ask(appid, frage) -> Text` lässt
    sich im Test durch eine Attrappe ersetzen. Wirft RuntimeError, wenn
    Netz oder AppID versagen, und ValueError, wenn es nichts zu prüfen gibt.
    """
    why = wolfram_support(page, p, result)
    if why:
        raise ValueError(why)
    a = p.get("action")
    report = WolframReport()
    if page == "datentypen":
        if a == "bool":
            q = wl(result.formula, {})
            report.url = browser_url(q)
            ans = _ask(appid, {"b": q}, ask)["b"]
            if isinstance(ans, Exception):
                report.checks.append(Check("Wahrheitswert", "error", ours=fmt(result.value), note=str(ans)))
            else:
                _note(report, "Wahrheitswert", ans)
                try:
                    theirs = parse_wolfram_bools(ans)[0]
                    report.checks.append(Check("Wahrheitswert", "ok" if theirs == bool(result.value) else "bad",
                                               ours=fmt(result.value),
                                               theirs="" if theirs == bool(result.value) else fmt(theirs)))
                except ValueError as exc:
                    _unreadable(report, "Wahrheitswert", fmt(result.value), ans, exc)
        elif a == "intop":
            x, y, op = result.a, result.b, result.op
            qs = {"quotient": f"floor({x}/{y})", "remainder": f"mod({x}, {y})"} if op in ("//", "%", "divmod") \
                else {"value": f"({x}) {op} ({y})"}
            if op == "//":
                qs = {"quotient": qs["quotient"]}
            elif op == "%":
                qs = {"remainder": qs["remainder"]}
            report.url = browser_url(next(iter(qs.values())))
            answers = _ask(appid, qs, ask)
            names = {"quotient": ("Quotient", getattr(result, "quotient", result.value)),
                     "remainder": ("Rest", getattr(result, "remainder", result.value)),
                     "value": ("Ergebnis", result.value)}
            for key, ans in answers.items():
                label, ours = names[key]
                check_int(report, label, int(ours), ans, label=label)
        elif a == "base":
            b = result.base
            q = f"{result.number} in base {b}"
            report.url = browser_url(q)
            ans = _ask(appid, {"b": q}, ask)["b"]
            if isinstance(ans, Exception):
                report.checks.append(Check("Ziffernfolge", "error", ours=result.text, note=str(ans)))
            else:
                _note(report, "Ziffernfolge", ans)
                try:
                    theirs = parse_wolfram_base(ans).lstrip("0") or "0"
                    ours = result.text.upper().lstrip("0") or "0"
                    report.checks.append(Check("Ziffernfolge", "ok" if theirs == ours else "bad",
                                               ours=result.text, theirs="" if theirs == ours else theirs))
                except ValueError as exc:
                    _unreadable(report, "Ziffernfolge", result.text, ans, exc)
        elif a == "frombase":
            q = f"{result.text}_{result.base}"
            report.url = browser_url(q)
            ans = _ask(appid, {"b": q}, ask)["b"]
            check_int(report, "Dezimalzahl", int(result.number), ans, label="Dezimalzahl")
        elif a == "repeat":
            q = f"decimal expansion of {result.numerator}/{result.denominator}"
            report.url = browser_url(q)
            ans = _ask(appid, {"b": q}, ask)["b"]
            if isinstance(ans, Exception):
                report.checks.append(Check("Dezimalbruch", "error", ours=fmt(result.value), note=str(ans)))
            else:
                _note(report, "Dezimalentwicklung", ans)
                try:
                    check_digits(report, f"Bruch {result.numerator}/{result.denominator}",
                                 expand_periodic(result.text), parse_wolfram_digits(ans), ans)
                except ValueError as exc:
                    _unreadable(report, "Dezimalbruch", fmt(result.value), ans, exc)
        elif a == "fracbin":
            q = f"{result.source} in base 2"
            report.url = browser_url(q)
            ans = _ask(appid, {"b": q}, ask)["b"]
            if isinstance(ans, Exception):
                report.checks.append(Check("Binärdarstellung", "error", ours=result.text, note=str(ans)))
            else:
                _note(report, "Binärdarstellung", ans)
                try:
                    theirs = parse_wolfram_base(ans)
                    check_digits(report, "Binärdarstellung", expand_periodic(result.text), theirs, ans)
                except ValueError as exc:
                    _unreadable(report, "Binärdarstellung", result.text, ans, exc)
        return report
    if page == "logik":
        if a in ("tt", "nf"):
            f = result.formula
            names = list(result.variables)
            expr = f if a == "tt" else result.normal_form
            _table_check_for(report, appid, "Wahrheitstabelle", expr, names, ask,
                             "Wahrheitstabelle" if a == "tt" else f"{result.kind} hat dieselbe Tabelle wie die Formel")
            if a == "nf" and our_vector(f, names) != our_vector(expr, names):
                report.checks.append(Check("Normalform", "bad", note="Normalform und Formel unterscheiden sich."))
        elif a == "equiv":
            names = list(result.variables)
            _table_check_for(report, appid, "f ↔ g", dk.Iff(result.f, result.g), names, ask,
                             "f ↔ g ist überall wahr" if result.equivalent else "f ↔ g ist nicht überall wahr")
        elif a == "impl":
            names = list(result.variables)
            _table_check_for(report, appid, "f → g", dk.Implies(result.f, result.g), names, ask,
                             "f → g in allen Zeilen" if result.holds else "f → g nicht in allen Zeilen")
        elif a == "simplify":
            names = _vars_of(result.original)
            _table_check_for(report, appid, "Ergebnis", result.result, names, ask,
                             "Vereinfachte Formel hat dieselbe Tabelle")
            if our_vector(result.result, names) != our_vector(result.original, names):
                report.checks.append(Check("Vereinfachung", "bad", note="Ergebnis und Ausgangsformel unterscheiden sich."))
        return report
    if page == "kalkuel":
        if a == "cnf":
            names = _vars_of(result.original)
            _table_check_for(report, appid, "KNF", result.formula, names, ask,
                             "KNF hat dieselbe Tabelle wie die Formel")
            if our_vector(result.formula, names) != our_vector(result.original, names):
                report.checks.append(Check("KNF", "bad", note="KNF und Ausgangsformel unterscheiden sich."))
        else:
            wb = dk.big_and(result.wb_parts)
            q = result.q
            names = _vars_of(wb, q)
            _table_check_for(report, appid, "WB → Q", dk.Implies(wb, q), names, ask,
                             "WB ⊨ Q gilt (WB → Q überall wahr)" if bool(result.value)
                             else "WB ⊨ Q gilt nicht (WB → Q nicht überall wahr)")
        return report
    if page == "algorithmen":
        results = result.results if hasattr(result, "results") else {"f": result}
        queries, meta = {}, {}
        for name, r in results.items():
            for tag, nn in (("at", r.n), ("next", r.n + 1)):
                queries[f"{name}:{tag}"] = wolfram_term(r.expr, nn)
            meta[name] = r
        report.url = browser_url(next(iter(queries.values())))
        answers = _ask(appid, queries, ask)
        for name, r in meta.items():
            check_maxn(report, f"Grösstes n für {name}" if len(meta) > 1 else "Grösstes n",
                       r, answers[f"{name}:at"], answers[f"{name}:next"])
            if isinstance(answers[f"{name}:at"], str):
                _note(report, f"f({r.n})", answers[f"{name}:at"])
        return report
    fr = zaehl_fragen(page, p, result)
    report.url = browser_url(fr[0][1])
    answers = _ask(appid, {str(i): q for i, (_, q, _, _) in enumerate(fr)}, ask)
    for i, (name, _, ours, kind) in enumerate(fr):
        (check_sci if kind == "sci" else check_int)(report, name, int(ours), answers[str(i)])
    return report

