#!/usr/bin/env python3
"""
dmatkit — Diskrete Mathematik mit Rechenweg, als Desktop-App im Swiss Style (Qt).

Gebaut zum Modul DMATH-ALGO der HSLU (Semesterwochen 1 bis 9). Die App rechnet
mit demselben Paket `dmatkit` wie das Notebook; sie ist nur eine andere
Oberfläche dafür. Neun Seiten:

    Datentypen (SW1)        Boolesche Ausdrücke, Zahlsysteme, IEEE 754, Zweierkomplement, Mengen
    Aussagenlogik (SW2)     Wahrheitstabelle, Äquivalenz, Vereinfachen, Normalformen, Syntaxbaum
    Prädikatenlogik (SW3)   ∀ und ∃ über einem Universum, Duplikate, Quantoren negieren
    Beweiskalkül (SW4)      Folgerung ⊨, Resolution, KNF-Umformung, Ableitung
    Algorithmen (SW5)       Schritte zählen, Worst Case, Wachstum, grösstes n, Landau-Symbole
    Rekursion (SW6)         Rekursionsbaum, Hanoi, Master-Satz T(n) = a·T(n/b) + c·nᵏ, lineare Rekursionen
    Induktion (SW7)         Summenformeln, while-Schleifen, Parkettierung, Münzen, quickSort
    Zählen (SW8)            Summen-, Produkt-, Zuordnungsregel, die sechs Zählprobleme, Gitterwege, IPv4-Teilnetz
    Zählen II (SW9)         Inklusion und Exklusion, Rekursion beim Zählen, erzeugende Funktionen

Jede Seite zeigt ihr Ergebnis als Karte mit zwei Ansichten: Rechenweg (gesetzte
Formeln und Tabellen) und Zeichnung. Die Prüfung mit Wolfram|Alpha ist optional
und braucht eine kostenlose AppID von https://developer.wolframalpha.com/
(Umgebungsvariable WOLFRAM_APPID oder einmalige Eingabe in der App).

Installation:
    pip install PySide6 matplotlib sympy numpy        # plotly freiwillig

Start (aus dem Ordner heraus, egal wie er heisst):
    python3 app/dmatkit_qt.py
"""

from __future__ import annotations

import ast
import base64
import html
import json
import math
import os
import re
import sys
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Callable, Sequence

# Matplotlib ohne eigenes Fenster: die Figuren entstehen im Hintergrund,
# gezeigt werden sie von der Qt-Leinwand der App.
try:
    import matplotlib
    matplotlib.use("agg")
except Exception:                                            # pragma: no cover
    pass

from PySide6.QtCore import (QBuffer, QByteArray, QEasingCurve, QEvent, QIODevice, QObject, QPoint,
                            QPointF, QPropertyAnimation, QRectF, QSettings, QSize, Qt, QThread, QTimer,
                            QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QFontInfo, QFontMetricsF,
                           QGuiApplication, QImage, QLinearGradient, QMovie, QPainter, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog, QFrame,
                               QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMenu, QPlainTextEdit, QProgressBar,
                               QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QStyle, QStyleOption, QVBoxLayout, QWidget)

# Dieser Ordner ist selbst das Paket `dmatkit` — auch dann, wenn er nach dem
# GitHub-Download »dmatkit-main« heisst oder man `python3 app/dmatkit_qt.py`
# aufruft. Darum hier von Hand als Paket anmelden, vor allen Importen.
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # orb und seiten/ liegen neben dieser Datei
sys.modules.setdefault("dmatkit_qt", sys.modules[__name__])        # seiten/* importieren dieses Modul
if "dmatkit" not in sys.modules:
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location(
        "dmatkit", os.path.join(_HERE, "__init__.py"),
        submodule_search_locations=[_HERE])
    _pkg = _ilu.module_from_spec(_spec)
    sys.modules["dmatkit"] = _pkg
    _spec.loader.exec_module(_pkg)

import numpy as np                                            # noqa: E402
import sympy as sp                                            # noqa: E402

import dmatkit as dk                                          # noqa: E402
from dmatkit import design as ds                              # noqa: E402
from dmatkit.rechnen.core import fmt                          # noqa: E402
from dmatkit.rechnen.render import tex_any, text_any, tex_to_text   # noqa: E402
from orb import ThinkingOrb                                   # noqa: E402
from seiten import animationen                                # noqa: E402

# Animationen sind freiwillig: ohne manimgx sagt der Reiter, was zu tun ist.
try:
    from dmatkit.grafik import anim as dk_anim
except Exception:                                            # pragma: no cover
    dk_anim = None
# QtMultimedia spielt das MP4 ab; fehlt es, bleibt »Im Player öffnen«.
try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
    HAS_VIDEO = True
except Exception:                                            # pragma: no cover
    HAS_VIDEO = False

MINUS = "−"


from seiten.rechnungen import *                                # noqa: E402,F401,F403
from seiten.rechnungen import (DEFAULTS, EXAMPLES, PAGES, PAGE_KEYS, InputError, calc, figure_names,  # noqa: E402,F401
                               make_figure, friendly_error, growth_args, NO_FIGURE, action_of,
                               Field, Action, PageSpec, MAX_INPUT)
from seiten.pruefung import *                                  # noqa: E402,F401,F403
from seiten.pruefung import (APPID_FILE, load_appid, save_appid, run_wolfram_checks, wolfram_support,  # noqa: E402,F401
                             wolfram_subtitle, network_selftest, wolfram_text, Check, WolframReport)


# ==========================================================================
# Farben und Schriften
# ==========================================================================

# Werte stehen zentral in dmatkit/design.py (Replicate-Look, siehe README »Design«).
LIGHT = dict(ds.APP_LIGHT)
DARK = dict(ds.APP_DARK)

T: dict = dict(LIGHT)


def pick_font(candidates: Sequence[str], fallback: str) -> str:
    families = {f.lower(): f for f in QFontDatabase.families()}
    for name in candidates:
        if name.lower() in families:
            return families[name.lower()]
    return fallback


class Fonts:
    def __init__(self):
        ds.register_qt_fonts()           # mitgelieferte Schriften (assets/fonts)
        self.family = pick_font(ds.FONT_UI, "Sans Serif")
        self.display = pick_font(ds.FONT_DISPLAY, "Serif")
        self.mono_family = pick_font(ds.FONT_MONO, "Monospace")
        # Logik-Zeichen (∧ ∨ ¬ ⊕ ⊨ ⊢ ∀ ∃) fehlen vielen Schriften: in dieser Reihenfolge
        # wird pro Zeichen weitergesucht, bevor Qt selbst irgendeine Schrift nimmt.
        have = {f.lower() for f in QFontDatabase.families()}
        self.fallback = [n for n in ("Segoe UI Symbol", "Apple Symbols", "Cambria Math",
                                     "STIX Two Math", "Noto Sans Math", "Noto Sans Symbols 2",
                                     "DejaVu Sans", "Arial Unicode MS") if n.lower() in have]

    def f(self, size: int, weight: int = QFont.Normal,
          display: bool = False, mono: bool = False) -> QFont:
        # Überschriften ab 20 pt in der Display-Schrift (Bricolage 700), sonst Geist.
        size = max(size, 12)
        serif = display and size >= 20
        fam = self.mono_family if mono else (self.display if serif else self.family)
        font = QFont(fam, size)
        font.setFamilies([fam] + [n for n in self.fallback if n != fam])
        font.setWeight(QFont.Weight(ds.DISPLAY_WEIGHT) if serif else weight)
        if not mono:
            font.setLetterSpacing(QFont.PercentageSpacing,
                                  ds.DISPLAY_SPACING if serif else ds.UI_SPACING)
        return font


FONTS: Fonts | None = None


def qcolor(key: str) -> QColor:
    return QColor(T[key])


# ==========================================================================
# Gesetzte Formeln: LaTeX -> Matplotlib-Mathtext -> Bild
# ==========================================================================
#
# Die Rechenwege von dmatkit tragen ihre Terme als LaTeX. Matplotlib kann einen
# grossen Teil davon selbst setzen (Brüche, Wurzeln, Potenzen, Grenzwerte),
# ohne dass ein LaTeX auf dem Rechner stehen muss. Aus dem Ergebnis wird eine
# Alpha-Maske; die App färbt sie je nach Thema ein. Was Mathtext nicht kann
# (Fallunterscheidungen setzt die App selbst zeilenweise), fällt auf den
# Unicode-Text von render.tex_to_text zurück.

MATH_SCALE = 3                  # Bildpunkte je logischem Punkt: scharf auch auf Retina
_MATH_LOCK = threading.Lock()
_PARSER = None


@dataclass
class Mask:
    """Eine gesetzte Formel als Alpha-Maske; `depth` = Tiefe unter der Grundlinie."""
    alpha: "np.ndarray"
    depth: float

    @property
    def size(self) -> tuple[float, float]:
        """Logische Breite und Höhe."""
        h, w = self.alpha.shape
        return w / MATH_SCALE, h / MATH_SCALE


_MASKS: "OrderedDict[tuple[str, int], Mask | None]" = OrderedDict()
_MASK_LIMIT = 6000


def _escape_text(inner: str) -> str:
    inner = (inner.replace("\\", "").replace("_", r"\_").replace("%", r"\%")
             .replace("&", r"\&").replace("#", r"\#").replace("$", "")
             .replace("{", r"\{").replace("}", r"\}").replace("^", r"\^{}"))
    return inner


_SUB = {"\u2080": "0", "\u2081": "1", "\u2082": "2", "\u2083": "3", "\u2084": "4",
        "\u2085": "5", "\u2086": "6", "\u2087": "7", "\u2088": "8", "\u2089": "9",
        "\u208a": "+", "\u208b": "-", "\u2093": "x", "\u2095": "h", "\u2099": "n"}
_SUP = {"\u2070": "0", "\u00b9": "1", "\u00b2": "2", "\u00b3": "3", "\u2074": "4",
        "\u2075": "5", "\u2076": "6", "\u2077": "7", "\u2078": "8", "\u2079": "9",
        "\u207a": "+", "\u207b": "-", "\u207f": "n"}
_SUBRUN = re.compile("[" + "".join(_SUB) + "]+")
_SUPRUN = re.compile("[" + "".join(_SUP) + "]+")
#: Zeichen der Logik und Mengenlehre -> Mathtext-Befehl (nur ausserhalb von \text{…})
_SYMBOLS = {"\u2227": r"\wedge ", "\u2228": r"\vee ", "\u00ac": r"\neg ", "\u2295": r"\oplus ",
            "\u2194": r"\leftrightarrow ", "\u21d2": r"\Rightarrow ", "\u21d4": r"\Leftrightarrow ",
            "\u22a8": r"\models ", "\u22a2": r"\vdash ", "\u22ad": r"\nvDash ", "\u2200": r"\forall ",
            "\u2203": r"\exists ", "\u2208": r"\in ", "\u2209": r"\notin ", "\u2261": r"\equiv ",
            "\u2260": r"\neq ", "\u22a4": r"\top ", "\u22a5": r"\bot ", "\u2205": r"\emptyset ",
            "\u222a": r"\cup ", "\u2229": r"\cap ", "\u2216": r"\setminus ", "\u2286": r"\subseteq ",
            "\u0398": r"\Theta ", "\u03a9": r"\Omega ", "\u230a": r"\lfloor ", "\u230b": r"\rfloor ",
            "\u2308": r"\lceil ", "\u2309": r"\rceil ", "\u00d7": r"\times ", "\u2248": r"\approx ",
            "\u25a1": "\\text{\u25a1}", "\u2218": r"\circ ", "\u03b1": r"\alpha ", "\u03b2": r"\beta "}


def _text_piece(inner: str) -> str:
    """Text im Mathtext-Satz. Die Schrift dort hat keine tiefgestellten Ziffern (₂): sie werden zu echten Indizes."""
    inner = inner.replace("\n", " ")
    out, pos = [], 0
    for m in re.finditer("[" + "".join(_SUB) + "]+|[" + "".join(_SUP) + "]+", inner):
        if m.start() > pos:
            out.append(r"\text{" + _escape_text(inner[pos:m.start()]) + "}")
        elif not out:
            out.append("{}")
        run = m.group()
        out.append("_{" + "".join(_SUB[c] for c in run) + "}" if run[0] in _SUB
                   else "^{" + "".join(_SUP[c] for c in run) + "}")
        pos = m.end()
    if pos < len(inner) or not out:
        out.append(r"\text{" + _escape_text(inner[pos:]) + "}")
    return "".join(out)


def _unicode_math(s: str) -> str:
    s = _SUBRUN.sub(lambda m: "_{" + "".join(_SUB[c] for c in m.group()) + "}", s)
    s = _SUPRUN.sub(lambda m: "^{" + "".join(_SUP[c] for c in m.group()) + "}", s)
    s = (s.replace("\u2212", "-").replace("\u221e", r"\infty").replace("\u03c0", r"\pi")
          .replace("\u00b1", r"\pm").replace("\u2264", r"\leq").replace("\u2265", r"\geq")
          .replace("\u2192", r"\to ").replace("\u22c5", r"\cdot").replace("\u00b7", r"\cdot"))
    return "".join(_SYMBOLS.get(ch, ch) for ch in s)


_MACROS = {r"\operatorname": r"\mathrm", r"\textbf": r"\mathbf", r"\tfrac": r"\frac",
           r"\land": r"\wedge", r"\lor": r"\vee", r"\lnot": r"\neg", r"\implies": r"\Rightarrow",
           r"\iff": r"\Leftrightarrow", r"\Box": "\\text{\u25a1}", r"\square": "\\text{\u25a1}",
           r"\lvert": "|", r"\rvert": "|", r"\bigl": "", r"\bigr": "", r"\left.": "", r"\right.": ""}


def mathtext_ready(tex: str) -> str:
    """Passt LaTeX an das an, was Matplotlibs Mathtext versteht."""
    s = " ".join(tex.split("\n")).strip()
    for old, new in _MACROS.items():
        s = re.sub(re.escape(old) + r"(?![A-Za-z])", lambda _m, n=new: n, s)
    if not re.search(r"\\(?:d?frac|sqrt|lim|sum|int|binom|begin)", s):
        # Ohne hohe Inhalte wirken die mitwachsenden Klammern nur winzig.
        for old in (r"\left(", r"\right)", r"\left[", r"\right]"):
            s = s.replace(old, old[-1])
    out, pos = [], 0
    while True:                                 # Text bleibt Text: Zeichen dort nicht in Befehle verwandeln
        start = s.find(r"\text{", pos)
        if start < 0:
            break
        depth, i = 1, start + 6
        while i < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            i += 1
        out.append(_unicode_math(s[pos:start]))
        out.append(_text_piece(s[start + 6:i - 1] if depth == 0 else s[start + 6:]))
        pos = i
    out.append(_unicode_math(s[pos:]))
    return "".join(out)


def render_mask(tex: str, px: int) -> "Mask | None":
    """
    Setzt `tex` in der Schriftgrösse px (logische Bildpunkte). Gibt None, wenn
    Mathtext es nicht kann — der Aufrufer nimmt dann Text. Ergebnisse werden
    gemerkt; der Aufruf ist von mehreren Fäden aus sicher.
    """
    global _PARSER
    key = (tex, px)
    if key in _MASKS:
        return _MASKS[key]
    mask = None
    with _MATH_LOCK:
        if key in _MASKS:
            return _MASKS[key]
        try:
            from matplotlib.font_manager import FontProperties
            from matplotlib.mathtext import MathTextParser
            if _PARSER is None:
                _PARSER = MathTextParser("agg")
            prop = FontProperties(size=px, math_fontfamily="cm")
            raster = _PARSER.parse("$" + mathtext_ready(tex) + "$",
                                   dpi=72 * MATH_SCALE, prop=prop)
            alpha = np.array(raster.image, dtype=np.uint8)
            if alpha.ndim == 2 and alpha.size:
                mask = Mask(alpha, float(raster.depth))
        except Exception:
            mask = None
        _MASKS[key] = mask
        if len(_MASKS) > _MASK_LIMIT:
            _MASKS.popitem(last=False)
    return mask


def mask_image(mask: Mask, color: str, inline_px: int | None = None) -> QImage:
    """
    Färbt eine Maske ein. Mit inline_px wird sie oben oder unten aufgefüllt, bis
    die Mathe-Achse (etwa ¼ Schrifthöhe über der Grundlinie) in der Bildmitte
    liegt — so sitzt sie in einem Satz mit `vertical-align: middle` richtig.
    """
    alpha = mask.alpha
    if inline_px is not None:
        h = alpha.shape[0]
        axis = 0.27 * inline_px * MATH_SCALE
        ascent = h - mask.depth
        above, below = ascent - axis, mask.depth + axis
        half = max(above, below)
        top = max(0, int(round(half - above)))
        bottom = max(0, int(round(half - below)))
        alpha = np.pad(alpha, ((top, bottom), (0, 0)))
    h, w = alpha.shape
    col = QColor(color)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = col.red(), col.green(), col.blue()
    rgba[..., 3] = alpha
    image = QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888).copy()
    image.setDevicePixelRatio(MATH_SCALE)
    return image


def screen_dpr() -> float:
    screen = QGuiApplication.primaryScreen()
    return float(screen.devicePixelRatio()) if screen is not None else 1.0


def scaled_image(mask: Mask, color: str, scale: float = 1.0, dpr: float | None = None,
                 inline_px: int | None = None) -> "tuple[QImage, float, float]":
    """
    Die Maske in Bildschirmauflösung: aus dem dreifach gesetzten Bild glatt
    heruntergerechnet, damit dünne Striche (Klammern, Bruchstriche) nicht
    wegbrechen. Gibt (Bild, logische Breite, logische Höhe) zurück.
    """
    dpr = dpr or screen_dpr()
    image = mask_image(mask, color, inline_px)
    lw = image.width() / MATH_SCALE * scale
    lh = image.height() / MATH_SCALE * scale
    tw, th = max(1, round(lw * dpr)), max(1, round(lh * dpr))
    out = image.scaled(tw, th, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    out.setDevicePixelRatio(dpr)
    return out, lw, lh


_B64: "OrderedDict[tuple, str]" = OrderedDict()


def mask_data_uri(tex: str, px: int, color: str) -> "tuple[str, float, float] | None":
    """(data-URI, Breite, Höhe) für ein Bild im Fliesstext, oder None."""
    dpr = screen_dpr()
    key = (tex, px, color, dpr)
    mask = render_mask(tex, px)
    if mask is None:
        return None
    if key not in _B64:
        image, lw, lh = scaled_image(mask, color, 1.0, dpr, inline_px=px)
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        image.save(buf, "PNG")
        buf.close()
        _B64[key] = ("data:image/png;base64," + base64.b64encode(bytes(data)).decode(), lw, lh)
        if len(_B64) > 4000:
            _B64.popitem(last=False)
    return _B64[key]


# -- Das Ansichtsmodell: was die Karten zeigen, ganz ohne Fenster ------------

_WORD = re.compile(r"[A-Za-zÄÖÜäöüéèàç]{3,}")


def label_tex(label: str) -> str:
    """Eine Beschriftung wie »f'(x_0)« oder »Newton« als Mathtext-Stück."""
    if not label:
        return ""
    if "\\" in label:
        return label.replace(r"\!", "").strip()
    out = []
    for token in label.split(" "):
        if _WORD.fullmatch(token) and not re.search(r"[_^]", token):
            out.append(r"\text{" + token + "}")
        elif token:
            out.append(token)
    return r"\ ".join(out)


def _tex_value(obj, decimal: bool, digits: int) -> str:
    try:
        return tex_any(obj, decimal, digits)
    except Exception:
        return r"\text{" + str(obj) + "}"


_CASES = re.compile(r"\\begin\{cases\}(.*)\\end\{cases\}", re.S)


def split_cases(value_tex: str) -> "list[str] | None":
    """Zerlegt \\begin{cases} … \\end{cases} in einzelne Zeilen »Term für Bedingung«."""
    m = _CASES.search(value_tex)
    if not m:
        return None
    rows = []
    for row in re.split(r"\\\\", m.group(1)):
        if not row.strip():
            continue
        left, _, cond = row.partition("&")
        cond = cond.strip()
        if cond.startswith(r"\text{otherwise}"):
            cond = r"\text{sonst}"
        elif cond.startswith(r"\text{for}"):
            cond = cond[len(r"\text{for}"):].strip()
        if cond.startswith(r"\text{sonst}") or cond == "sonst":
            tail = r"\text{sonst}"
        elif cond:
            tail = r"\text{falls}\ " + cond
        else:
            tail = ""
        rows.append(r"\quad " + left.strip() + (r"\qquad " + tail if tail else ""))
    return rows


@dataclass
class ItemVM:
    """Eine benannte Grösse: »Beschriftung = Wert«, gesetzt oder als Text."""
    tex: "str | None"
    text: str
    lines: "list[str] | None" = None      # Fallunterscheidung: Kopf und Zeilen


def item_vm(name: str, obj, decimal: bool, digits: int, big: bool = False) -> ItemVM:
    value = _tex_value(obj, decimal, digits)
    head = label_tex(name)
    fallback = (tex_to_text(name) + " = " if name else "") + text_any(obj, decimal, digits)
    cases = split_cases(value)
    if cases:
        return ItemVM(None, fallback, [(head + " =") if head else r"\text{abschnittsweise}"] + cases)
    value = re.sub(r"(?<!d)\\frac", r"\\dfrac", value)       # Brüche in voller Grösse
    body = (head + " = " if head else "") + value
    return ItemVM(body, fallback)


def split_math(text: str) -> "list[tuple[str, str]]":
    """Teilt einen Satz mit $…$ in [('t', Text), ('m', LaTeX), …]."""
    parts: list[tuple[str, str]] = []
    pieces = text.split("$")
    if len(pieces) % 2 == 0:               # unpaariges $ — alles als Text
        return [("t", tex_to_text(text) if "\\" in text else text)]
    for i, piece in enumerate(pieces):
        if not piece:
            continue
        if i % 2:
            parts.append(("m", piece))
        else:
            parts.append(("t", tex_to_text(piece) if "\\" in piece else piece))
    return parts


@dataclass
class StepVM:
    index: int
    title: str
    rule: str
    detail: "list[tuple[str, str]]"
    items: "list[ItemVM]"
    note: str
    table: object = None          # dmatkit.Table oder None


@dataclass
class ResultVM:
    title: str
    summary: "list[tuple[str, str]]"
    warnings: "list[list[tuple[str, str]]]"
    steps: "list[StepVM]"
    highlights: "list[ItemVM]"
    decimal: bool = False


def build_vm(result, decimal: bool = False) -> ResultVM:
    """Macht aus einem dmatkit-Ergebnis das, was die Karten zeigen."""
    digits = getattr(result, "digits", 4)
    result.decimal = decimal
    steps = []
    for index, step in enumerate(result.steps, 1):
        steps.append(StepVM(
            index=index, title=step.title, rule=step.rule or "",
            detail=split_math(step.detail) if step.detail else [],
            items=[item_vm(n, o, decimal, digits) for n, o in step.items],
            note=step.note or "", table=getattr(step, "table", None)))
    return ResultVM(
        title=tex_to_text(result.title),
        summary=split_math(result.summary) if result.summary else [],
        warnings=[split_math(w) for w in result.warnings],
        steps=steps,
        highlights=[item_vm(n, o, decimal, digits, big=True) for n, o in result.highlights],
        decimal=decimal)


#: Schriftgrössen der Formeln in logischen Bildpunkten; setzt `setup_math_sizes`.
MATH_PX = {"detail": 15, "item": 17, "big": 20}


def setup_math_sizes():
    """Nach dem Start: die Formelgrösse an die Schrift der App anpassen."""
    def em(pt: int) -> int:
        return QFontInfo(FONTS.f(pt)).pixelSize() or int(pt * 4 / 3)
    MATH_PX["detail"] = int(em(11) * 1.18)
    MATH_PX["item"] = int(em(12) * 1.2)
    MATH_PX["big"] = int(em(13) * 1.4)


def warm_vm(vm: ResultVM):
    """Setzt alle Formeln eines Ergebnisses vor — im Hintergrundfaden."""
    for step in vm.steps:
        for kind, piece in step.detail:
            if kind == "m":
                render_mask(piece, MATH_PX["detail"])
        for item in step.items:
            _warm_item(item, MATH_PX["item"])
    for kind, piece in vm.summary:
        if kind == "m":
            render_mask(piece, MATH_PX["detail"])
    for item in vm.highlights:
        _warm_item(item, MATH_PX["big"])


def _warm_item(item: ItemVM, px: int):
    if item.tex:
        render_mask(item.tex, px)
    for line in item.lines or []:
        render_mask(line, px)


# ==========================================================================
# Bausteine
# ==========================================================================

def focus_ring(p: QPainter, rect):
    """Fokusring (ring-focus, 2 px) um eine Pille, für selbst gezeichnete Controls."""
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(59, 130, 246, 128), 2))
    r = QRectF(rect).adjusted(1, 1, -1, -1)
    p.drawRoundedRect(r, r.height() / 2, r.height() / 2)


class Card(QFrame):
    """Weisse Karte, Radius 10, 1px-Hairline, flach (kein Schatten)."""

    def __init__(self, parent=None, pad: int = 24):
        super().__init__(parent)
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(pad, pad, pad, pad)
        self.lay.setSpacing(0)

    def restyle(self):
        pass                      # alles im Stylesheet (#card)


def clear_layout(lay):
    """Entfernt alle Kinder sofort — deleteLater allein lässt sie sichtbar."""
    while lay.count():
        item = lay.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout():
            clear_layout(item.layout())
            item.layout().deleteLater()


PARTIKEL = None          # das Partikel-Overlay des Hauptfensters (app/partikel.py)


def funken_bei(widget: QWidget):
    """Ein paar Funken an der rechten Kante eines Widgets (z. B. wenn ein Ergebnis erscheint)."""
    if PARTIKEL is not None and widget.isVisible():
        PARTIKEL.funken_bei(widget)


class Atmosphere(QWidget):
    """
    Weiche warme Glows (Hero-Töne) hinter dem Seitenkopf, nur Stimmung: liegt unter allen
    Controls, fängt keine Mausereignisse und wird nur bei Grössen- oder
    Themenwechsel neu gemalt (als Pixmap gecacht, kostet beim Scrollen nichts).
    """
    HEIGHT = 380
    # (x-Anteil, y in px, Radius in px, Farbe)
    BLOBS = ((0.82, 40, 300, ds.ORBS[0]), (0.62, 120, 240, ds.ORBS[1]),
             (0.96, 190, 230, ds.ORBS[2]), (0.30, 20, 210, ds.ORBS[3]))

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._cache: QPixmap | None = None
        host.installEventFilter(self)
        self._fit(host)

    def _fit(self, host: QWidget):
        self.setGeometry(0, 0, host.width(), self.HEIGHT)
        self.lower()
        self._cache = None

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self._fit(obj)
        return False

    def restyle(self):
        self._cache = None
        self.update()

    def paintEvent(self, _event):
        if self._cache is None or self._cache.size() != self.size():
            self._cache = QPixmap(self.size())
            self._cache.fill(Qt.transparent)
            q = QPainter(self._cache)
            q.setPen(Qt.NoPen)
            top = 0.24 if T["dark"] else 0.55
            for fx, y, r, col in self.BLOBS:
                c = QColor(col)
                grad = QRadialGradient(QPointF(fx * self.width(), y), r)
                c.setAlphaF(top)
                grad.setColorAt(0.0, c)
                c.setAlphaF(top * 0.4)
                grad.setColorAt(0.55, c)
                c.setAlphaF(0.0)
                grad.setColorAt(1.0, c)
                q.setBrush(grad)
                q.drawEllipse(QPointF(fx * self.width(), y), r, r)
            # nach unten ausblenden, damit kein Rand entsteht
            fade = QLinearGradient(0, 0, 0, self.height())
            fade.setColorAt(0.0, QColor(0, 0, 0, 255))
            fade.setColorAt(1.0, QColor(0, 0, 0, 0))
            q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            q.fillRect(self._cache.rect(), fade)
            q.end()
        QPainter(self).drawPixmap(0, 0, self._cache)


def fade_in(widget: QWidget, ms: int = 200):
    """Blendet ein Widget kurz ein; der Effekt wird danach wieder entfernt."""
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start(QPropertyAnimation.DeleteWhenStopped)


class Segmented(QWidget):
    """Segmentierte Umschaltleiste; jedes Segment so breit wie sein Text (oder gleich breit mit seg_width)."""

    changed = Signal(int)

    def __init__(self, options: Sequence[str], value: int = 0,
                 seg_width: int | None = None, parent=None, pad: int = 32):
        super().__init__(parent)
        self.options = list(options)
        self.value = value
        self.enabled = True
        self.disabled_hint = ""
        self.fixed_w = seg_width
        self.pad = pad
        self.font_ = FONTS.f(13)
        self._measure()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(" / ".join(self.options))

    def _measure(self):
        metrics = QFontMetricsF(self.font_)
        self.widths = [self.fixed_w or int(metrics.horizontalAdvance(o)) + self.pad
                       for o in self.options]
        self.setFixedSize(sum(self.widths) + 6, 36)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("fill2") if not self.enabled else qcolor("fill"))
        r = self.height() / 2
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), r, r)
        p.setFont(self.font_)
        x = 3
        for i, text in enumerate(self.options):
            box = QRectF(x, 3, self.widths[i], self.height() - 6)
            x += self.widths[i]
            if i == self.value:
                p.setBrush(qcolor("fill") if not self.enabled else qcolor("seg"))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(box, box.height() / 2, box.height() / 2)
            if not self.enabled:
                p.setPen(qcolor("ter"))
            else:
                p.setPen(qcolor("text") if i == self.value else qcolor("sec"))
            p.drawText(box, Qt.AlignCenter, text)
        if self.hasFocus():
            focus_ring(p, self.rect())

    def keyPressEvent(self, event):
        step = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(event.key())
        j = self.value + step if step else -1
        if self.enabled and 0 <= j < len(self.options):
            self.value = j
            self.update()
            self.changed.emit(j)
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if not self.enabled:
            return
        px = event.position().x() - 3
        edge = 0
        for i, w in enumerate(self.widths):
            edge += w
            if px < edge:
                if i != self.value:
                    self.value = i
                    self.update()
                    self.changed.emit(i)
                return

    def set_options(self, options: Sequence[str], value: int = 0):
        """Tauscht die Segmente aus (z. B. wenn eine Ansicht wegfällt)."""
        self.options = list(options)
        self.value = min(value, len(self.options) - 1)
        self._measure()
        self.setAccessibleName(" / ".join(self.options))
        self.update()

    def set_value(self, i: int):
        self.value = i
        self.update()

    def set_enabled(self, on: bool):
        """Schaltet die Leiste stumm: sie bleibt stehen, nimmt aber keine Klicks."""
        if self.enabled == on:
            return
        self.enabled = on
        self.setCursor(Qt.PointingHandCursor if on else Qt.ArrowCursor)
        self.setToolTip("" if on else self.disabled_hint)
        self.update()


class Stepper(QWidget):
    """Minus / Wert / Plus in einer Pille."""

    stepped = Signal(int)

    def __init__(self, value: int, parent=None):
        super().__init__(parent)
        self.value = value
        self.font_ = FONTS.f(14)
        self.setFixedSize(108, 36)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("fill"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 18, 18)
        p.setFont(self.font_)
        p.setPen(qcolor("text"))
        h = self.height()
        p.drawText(QRectF(0, 0, 36, h), Qt.AlignCenter, MINUS)
        p.drawText(QRectF(36, 0, 36, h), Qt.AlignCenter, str(self.value))
        p.drawText(QRectF(72, 0, 36, h), Qt.AlignCenter, "+")

    def mousePressEvent(self, event):
        x = event.position().x()
        if x < 36:
            self.stepped.emit(-1)
        elif x > 72:
            self.stepped.emit(1)

    def set_value(self, value: int):
        self.value = value
        self.update()


class Dropdown(QPushButton):
    """Auswahlfeld mit Menü."""

    picked = Signal(str)

    def __init__(self, options: Sequence[str], value: str | None = None,
                 placeholder: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("dropdown")
        self.options = list(options)
        self.value = value if value is not None else (self.options[0] if self.options else "")
        self.placeholder = placeholder
        self.setText(f"  {placeholder or self.value}   ⌄")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(36)
        self.setFont(FONTS.f(13))
        self.clicked.connect(self._open)

    def set_options(self, options: Sequence[str]):
        self.options = list(options)

    def _open(self):
        if not self.options:
            return
        menu = QMenu(self)
        menu.setFont(FONTS.f(13))
        for opt in self.options:
            menu.addAction(opt, lambda o=opt: self._choose(o))
        menu.exec(self.mapToGlobal(QPoint(0, self.height() + 2)))

    def _choose(self, opt: str):
        self.value = opt
        if not self.placeholder:
            self.setText(f"  {opt}   ⌄")
        self.picked.emit(opt)

    def set_value(self, value: str):
        self.value = value
        if not self.placeholder:
            self.setText(f"  {value}   ⌄")


def pill(text: str, kind: str = "primary", on_click: Callable | None = None,
         small: bool = False) -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName(kind)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setFixedHeight(36 if small else 44)
    if kind != "plain":
        btn.setStyleSheet(f"border-radius: {18 if small else 22}px;")   # Pille; Qt kappt zu grosse Radien nicht
    btn.setFont(FONTS.f(14, QFont.DemiBold if kind == "primary" else QFont.Normal))
    if on_click:
        btn.clicked.connect(on_click)
    return btn


def label(text: str, size: int = 12, color: str = "text", weight=QFont.Normal,
          display: bool = False, mono: bool = False, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    lb.setFont(FONTS.f(size, weight, display, mono))
    lb.setProperty("colorKey", color)
    lb.setStyleSheet(f"color: {T[color]}; background: transparent;")
    lb.setWordWrap(wrap)
    lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if wrap:
        lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
    return lb


def wrapped(text: str, width: int, size: int = 11, color: str = "sec") -> QLabel:
    """
    Umbrochener Text mit selbst berechneter Höhe.

    Qt bestimmt die Höhe eines Labels, bevor es den Umbruch kennt; in einem
    Rahmen mit fester Breite bleibt sonst nur die erste Zeile sichtbar.
    """
    lb = label(text, size, color, wrap=True)
    lb.setFixedWidth(width)
    metrics = QFontMetricsF(lb.font())
    box = metrics.boundingRect(QRectF(0, 0, width, 10000), int(Qt.TextWordWrap), text)
    lb.setMinimumHeight(int(box.height()) + 4)
    return lb


def entry(text: str = "", width: int | None = None, placeholder: str = "",
          size: int = 14, height: int = 40) -> QLineEdit:
    """Ein Eingabefeld im Stil der App."""
    field = QLineEdit(text)
    field.setCursorPosition(0)           # lange Eingaben zeigen ihren Anfang, nicht das Ende
    field.setObjectName("cell")
    field.setFont(FONTS.f(size))
    field.setFixedHeight(height)
    if width:
        field.setFixedWidth(width)
    if placeholder:
        field.setPlaceholderText(placeholder)
    return field


class Badge(QLabel):
    def __init__(self, text: str, fg: str, bg: str, parent=None, small: bool = False):
        super().__init__(text, parent)
        self.fg, self.bg, self.small = fg, bg, small
        self.setFont(FONTS.f(12 if small else 12, QFont.DemiBold))
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.restyle()

    def restyle(self):
        py, px = (2, 10) if self.small else (4, 14)
        radius = (QFontMetricsF(self.font()).height() + 2 * py) / 2 - 1       # Pille: halbe Höhe
        self.setStyleSheet(
            f"color: {T[self.fg]}; background: {T[self.bg]};"
            f"border-radius: {int(radius)}px; padding: {py}px {px}px;")


def code_well(text: str) -> QLabel:
    """Formel oder Code in einem dunklen Code-Well (JetBrains Mono, on-dark)."""
    lb = QLabel(text)
    lb.setObjectName("codewell")
    lb.setFont(FONTS.f(13, mono=True))
    lb.setWordWrap(True)
    lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lb


def restyle_labels(root: QWidget):
    """Färbt alle mit label() erzeugten Beschriftungen neu ein."""
    for lb in root.findChildren(QLabel):
        if isinstance(lb, Badge):
            lb.restyle()
        elif isinstance(lb, RichLabel):
            lb.restyle()
        elif lb.property("colorKey"):
            lb.setStyleSheet(
                f"color: {T[lb.property('colorKey')]}; background: transparent;")
    for fl in root.findChildren(FormulaLabel):
        fl.update()


class Toast(QFrame):
    """Kurze Rückmeldung unten rechts, die sich selbst wieder ausblendet."""

    HEIGHT = 40

    def __init__(self, parent: QWidget, text: str, kind: str = "info"):
        super().__init__(parent)
        self.setObjectName("toast")
        tone = {"info": "text", "ok": "green", "bad": "red"}[kind]
        glyph = {"info": "", "ok": "✓  ", "bad": "✕  "}[kind]
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 18, 0)
        self.label = label(glyph + text, 11, tone, weight=QFont.DemiBold)
        lay.addWidget(self.label)
        self.setFixedHeight(self.HEIGHT)
        self.setStyleSheet(
            f"#toast {{ background: {T['card']}; border-radius: {ds.RADIUS['md']}px;"
            f"border: 1px solid {T['line']}; }}")
        self.adjustSize()
        self.setFixedWidth(max(180, self.label.sizeHint().width() + 40))


class ToastArea(QObject):
    """Stapelt die Meldungen und räumt sie nach ein paar Sekunden weg."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.host = host
        self.items: list[Toast] = []

    def show(self, text: str, kind: str = "info", ms: int = 2600):
        toast = Toast(self.host, text, kind)
        self.items.append(toast)
        if len(self.items) > 3:
            self._drop(self.items[0])
        toast.show()
        self._layout()
        QTimer.singleShot(ms, lambda: self._drop(toast))

    def _drop(self, toast: Toast):
        if toast not in self.items:
            return
        self.items.remove(toast)
        toast.hide()
        toast.deleteLater()
        self._layout()

    def _layout(self):
        bottom = self.host.height() - 24
        for toast in reversed(self.items):
            bottom -= Toast.HEIGHT + 8
            toast.move(self.host.width() - toast.width() - 24, bottom)
            toast.raise_()

    def reposition(self):
        self._layout()


# ==========================================================================
# Gesetzte Formeln im Fenster
# ==========================================================================

class RichLabel(QLabel):
    """
    Ein Absatz mit Text und eingebetteten Formeln; bricht um, wie ein Label es tut.

    Die Formeln stehen als Bilder (data-URI) im Fliesstext, mit der
    Mathe-Achse auf Höhe der Textmitte.
    """

    def __init__(self, parts: "list[tuple[str, str]]", size: int = 11,
                 color: str = "sec", weight=QFont.Normal, math_key: str = "detail",
                 parent=None):
        super().__init__(parent)
        self.parts, self.color_key, self.math_key = parts, color, math_key
        self.setFont(FONTS.f(size, weight))
        self.setWordWrap(True)
        self.setTextFormat(Qt.RichText)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        self.restyle()

    def restyle(self):
        col = T[self.color_key]
        self.setStyleSheet(f"color: {col}; background: transparent;")
        math_col = T["text"] if self.color_key in ("sec", "ter") else col
        out = []
        for kind, piece in self.parts:
            if kind == "m":
                uri = mask_data_uri(piece, MATH_PX[self.math_key], math_col)
                if uri is not None:
                    src, w, h = uri
                    out.append(f'<img src="{src}" width="{w:.1f}" height="{h:.1f}" '
                               f'style="vertical-align: middle;">')
                else:
                    out.append(html.escape(tex_to_text(piece)))
            else:
                esc = html.escape(piece).replace("\n", "<br>")
                if esc.startswith(" "):
                    esc = "&nbsp;" + esc[1:]
                if esc.endswith(" "):
                    esc = esc[:-1] + "&nbsp;"
                out.append(esc)
        self.setText("".join(out))

class FormulaLabel(QWidget):
    """
    Eine Zeile (oder ein paar Zeilen) gesetzter Formel, in Textfarbe gezeichnet.

    Ist sie breiter als der Platz, wird sie verkleinert statt abgeschnitten.
    Hat Mathtext sie nicht setzen können, steht der Unicode-Text da.
    """

    MIN_SCALE = 0.55

    def __init__(self, item: ItemVM, px: int, parent=None):
        super().__init__(parent)
        self.item, self.px = item, px
        lines = item.lines if item.lines else ([item.tex] if item.tex else [])
        masks = [render_mask(t, px) for t in lines]
        self.masks = masks if masks and all(m is not None for m in masks) else None
        self._cache: dict = {}
        self.gap = 4
        if self.masks:
            sizes = [m.size for m in self.masks]
            self.nat_w = max(w for w, _ in sizes) + 2
            self.nat_h = sum(h for _, h in sizes) + self.gap * (len(sizes) - 1) + 2
        else:
            self.font_ = FONTS.f(12)
            fm = QFontMetricsF(self.font_)
            self.nat_w = fm.horizontalAdvance(item.text) + 4
            self.nat_h = fm.height() + 4
        self.setFixedHeight(int(self.nat_h + 0.5))

    def natural_width(self) -> float:
        return self.nat_w

    def fit(self, avail: float) -> QSize:
        """Grösse bei verfügbarer Breite: verkleinert, wenn nötig."""
        if self.masks and self.nat_w > avail > 0:
            s = max(self.MIN_SCALE, avail / self.nat_w)
        else:
            s = 1.0
        return QSize(int(min(self.nat_w, avail) if avail > 0 else self.nat_w),
                     int(self.nat_h * s + 0.5))

    def sizeHint(self) -> QSize:
        return QSize(int(self.nat_w), int(self.nat_h + 0.5))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform
                         | QPainter.TextAntialiasing)
        color = T["text"]
        if not self.masks:
            p.setFont(self.font_)
            p.setPen(QColor(color))
            p.drawText(QRectF(0, 0, self.width(), self.height()),
                       Qt.AlignLeft | Qt.AlignVCenter, self.item.text)
            return
        scale = 1.0
        if self.nat_w > self.width() > 0:
            scale = max(self.MIN_SCALE, self.width() / self.nat_w)
        y = 1.0
        dpr = self.devicePixelRatioF()
        for mask in self.masks:
            key = (id(mask), color, round(scale * 100), dpr)
            if key not in self._cache:
                self._cache[key] = scaled_image(mask, color, scale, dpr)
            image, w, h = self._cache[key]
            p.drawImage(QPointF(1, y), image)
            y += h + self.gap * scale


class FlowBox(QWidget):
    """Legt Kinder nebeneinander und bricht in eine neue Zeile, wenn der Platz fehlt."""

    def __init__(self, hgap: int = 26, vgap: int = 8, parent=None):
        super().__init__(parent)
        self.kids: list[FormulaLabel] = []
        self.hgap, self.vgap = hgap, vgap
        self._last_width = -1

    def add(self, kid: "FormulaLabel"):
        kid.setParent(self)
        self.kids.append(kid)
        kid.show()
        self.relayout(max(self.width(), 560))

    def relayout(self, width: int):
        if width <= 0:
            return
        x0 = y0 = row_h = 0
        for kid in self.kids:
            size = kid.fit(width)
            if x0 and x0 + size.width() > width:
                x0, y0, row_h = 0, y0 + row_h + self.vgap, 0
            kid.setGeometry(x0, y0, size.width(), size.height())
            x0 += size.width() + self.hgap
            row_h = max(row_h, size.height())
        total = y0 + row_h
        if self.height() != total:
            self.setFixedHeight(total)
        self._last_width = width

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != self._last_width:
            self.relayout(event.size().width())


class TableView(QWidget):
    """
    Eine Tabelle des Rechenwegs (Wahrheitstabelle, Schrittzähler, Beweiszeilen).

    Zeilen mit Markierung sind eingefärbt: ok grün, bad rot, hi blau. Das Zeichen
    am rechten Rand (✓ ✗ ◀) trägt dieselbe Bedeutung, damit sie nicht nur an der
    Farbe hängt.
    """

    PAD_X, PAD_Y, MAX_CELL = 12, 5, 380
    GLYPH = {"ok": "✓", "bad": "✗", "hi": "◀"}
    TONE = {"ok": ("green_soft", "green"), "bad": ("red_soft", "red"), "hi": ("hi_soft", "text")}

    def __init__(self, table, parent=None):
        super().__init__(parent)
        self.table = table
        self.head_font = FONTS.f(11, QFont.DemiBold)
        self.cell_font = FONTS.f(11)
        hm, cm = QFontMetricsF(self.head_font), QFontMetricsF(self.cell_font)
        self.header = [tex_to_text(h) if "\\" in str(h) else str(h) for h in table.header]
        self.rows = [[text_any(c) for c in row] for row in table.rows]
        self.marked = bool(table.marks)
        widths = []
        for i, h in enumerate(self.header):
            cells = [cm.horizontalAdvance(r[i]) for r in self.rows if i < len(r)]
            widths.append(min(self.MAX_CELL, max([hm.horizontalAdvance(h)] + cells)) + 2 * self.PAD_X)
        self.widths = [max(36, w) for w in widths]
        self.glyph_w = 28 if self.marked else 0
        self.row_h = int(max(hm.height(), cm.height())) + 2 * self.PAD_Y
        self.setFixedSize(int(sum(self.widths)) + self.glyph_w + 1, self.row_h * (len(self.rows) + 1) + 1)

    def sizeHint(self) -> QSize:
        return self.size()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        total_w = self.width() - 1
        h = self.row_h
        p.fillRect(self.rect(), qcolor("card"))
        # Kopf
        p.fillRect(QRectF(0, 0, total_w, h), qcolor("fill"))
        p.setFont(self.head_font)
        p.setPen(qcolor("text"))
        x = 0.0
        for i, text in enumerate(self.header):
            p.drawText(QRectF(x, 0, self.widths[i], h), Qt.AlignCenter, text)
            x += self.widths[i]
        # Zeilen
        p.setFont(self.cell_font)
        for r, row in enumerate(self.rows):
            y = (r + 1) * h
            mark = self.table.marks.get(r, "")
            if mark in self.TONE:
                p.fillRect(QRectF(0, y, total_w, h), qcolor(self.TONE[mark][0]))
            x = 0.0
            p.setPen(qcolor("text"))
            for i, text in enumerate(row[:len(self.widths)]):
                rect = QRectF(x, y, self.widths[i], h)
                fm = QFontMetricsF(self.cell_font)
                p.drawText(rect, Qt.AlignCenter, fm.elidedText(text, Qt.ElideRight, self.widths[i] - 2 * self.PAD_X))
                x += self.widths[i]
            if mark in self.GLYPH:
                p.setPen(qcolor(self.TONE[mark][1]))
                p.drawText(QRectF(x, y, self.glyph_w, h), Qt.AlignCenter, self.GLYPH[mark])
        # Linien
        p.setPen(QPen(qcolor("hair"), 1))
        for r in range(len(self.rows) + 2):
            p.drawLine(0, r * h, total_w, r * h)
        x = 0.0
        for w in self.widths:
            p.drawLine(int(x), 0, int(x), self.height() - 1)
            x += w
        p.drawLine(int(x), 0, int(x), self.height() - 1)
        p.drawLine(total_w, 0, total_w, self.height() - 1)
        p.setPen(QPen(qcolor("line"), 1))
        p.drawLine(0, h, total_w, h)


class TableBox(QScrollArea):
    """Hält eine TableView; ist sie breiter als der Platz, läuft sie seitlich, nicht über den Rand."""

    def __init__(self, table, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(False)
        self.view = TableView(table)
        self.setWidget(self.view)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._fit(560)

    def _fit(self, width: int):
        extra = 14 if self.view.width() > width else 0
        self.setFixedHeight(self.view.height() + 2 + extra)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit(event.size().width())

    def sizeHint(self) -> QSize:
        return QSize(min(self.view.width() + 2, 900), self.view.height() + 2)


# ==========================================================================
# Ergebnisse darstellen
# ==========================================================================

class ResultView(QScrollArea):
    """Zeigt ein dmatkit-Ergebnis: Titel, Schrittkarten mit gesetzten Formeln, Endwerte."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        # Immer sichtbar: ein an- und abschaltender Balken liess Qt endlos umbrechen (Absturz).
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.host = QWidget()
        self.host.setObjectName("reshost")
        self.lay = QVBoxLayout(self.host)
        self.lay.setContentsMargins(0, 0, 8, 0)
        self.lay.setSpacing(10)
        self.setWidget(self.host)
        self.vm: ResultVM | None = None
        self.message = ("info", "Noch nichts gerechnet.")
        self._placeholder()

    def _clear(self):
        while self.lay.count():
            item = self.lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _placeholder(self, text: str = "Noch nichts gerechnet."):
        self._clear()
        self.vm = None
        self.message = ("info", text)
        self.lay.addStretch(2)
        lb = label(text, 20, "sec", display=True)
        lb.setAlignment(Qt.AlignHCenter)
        self.lay.addWidget(lb)
        self.lay.addStretch(3)

    def placeholder(self, text: str):
        self._placeholder(text)

    def busy(self, text: str = "Rechne …"):
        """Ladeanzeige: der Orb dreht sich, solange im Hintergrund gerechnet wird."""
        self._clear()
        self.vm = None
        self.message = ("busy", text)
        orb = ThinkingOrb(64, "working")
        orb.set_dark(T["dark"])
        self.lay.addSpacing(40)
        self.lay.addWidget(orb, 0, Qt.AlignHCenter)
        self.lay.addSpacing(8)
        self.lay.addWidget(label(text, 12, "ter"), 0, Qt.AlignHCenter)
        self.lay.addStretch(1)

    def show_error(self, message: str):
        self._clear()
        self.vm = None
        self.message = ("error", message)
        box = QFrame()
        box.setObjectName("errbox")
        box.setStyleSheet(f"#errbox {{ background: {T['red_soft']}; border-radius: {ds.RADIUS['sm']}px; }}")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(16, 13, 16, 13)
        bl.setSpacing(4)
        bl.addWidget(label("Das hat nicht geklappt", 12, "red", QFont.DemiBold))
        bl.addWidget(label(message, 12, "red", wrap=True))
        self.lay.addWidget(box)
        self.lay.addStretch(1)

    def restyle(self):
        """Nach einem Themawechsel dieselbe Anzeige in neuen Farben aufbauen."""
        if self.vm is not None:
            self.show_vm(self.vm)
        elif self.message[0] == "error":
            self.show_error(self.message[1])
        elif self.message[0] == "busy":
            self.busy(self.message[1])
        else:
            self._placeholder(self.message[1])

    def show_result(self, result, decimal: bool = False):
        self.show_vm(build_vm(result, decimal))

    def show_vm(self, vm: ResultVM):
        self._clear()
        self.vm = vm
        self.message = ("info", "")
        head = QVBoxLayout()
        head.setSpacing(3)
        title = label(vm.title, 15, weight=QFont.DemiBold, wrap=True)
        head.addWidget(title)
        if vm.summary:
            head.addWidget(RichLabel(vm.summary, 11, "sec"))
        holder = QWidget()
        holder.setLayout(head)
        self.lay.addWidget(holder)

        for warning in vm.warnings:
            box = QFrame()
            box.setObjectName("warnbox")
            box.setStyleSheet(f"#warnbox {{ background: {T['amber_soft']}; border-radius: {ds.RADIUS['md']}px; }}")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(14, 10, 14, 10)
            bl.addWidget(RichLabel(warning, 11, "amber"))
            self.lay.addWidget(box)

        for step in vm.steps:
            self.lay.addWidget(self._step_card(step))

        if vm.highlights:
            self.lay.addWidget(self._result_card(vm.highlights))
        self.lay.addStretch(1)

    def _step_card(self, step: StepVM) -> QWidget:
        card = QFrame()
        card.setObjectName("stepcard")
        card.setStyleSheet(f"#stepcard {{ background: {T['fill2']}; border-radius: {ds.RADIUS['md']}px;"
                           f"border: 1px solid {T['hair']}; }}")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 13, 16, 13)
        lay.setSpacing(5)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(label(f"{step.index}. {step.title}", 12, weight=QFont.DemiBold),
                       0, Qt.AlignVCenter)
        if step.rule:
            head.addWidget(Badge(step.rule, "blue", "blue_soft", small=True), 0, Qt.AlignVCenter)
        head.addStretch(1)
        lay.addLayout(head)
        if step.detail:
            lay.addWidget(RichLabel(step.detail, 11, "sec"))
        if step.items:
            flow = FlowBox()
            for item in step.items:
                flow.add(FormulaLabel(item, MATH_PX["item"]))
            lay.addWidget(flow)
        if step.table is not None:
            lay.addWidget(TableBox(step.table))
            if step.table.caption:
                lay.addWidget(label(step.table.caption, 10, "ter", wrap=True))
        if step.note:
            lay.addWidget(label(step.note, 10, "ter", wrap=True))
        return card

    def _result_card(self, highlights: "list[ItemVM]") -> QWidget:
        card = QFrame()
        card.setObjectName("rescard")
        card.setStyleSheet(f"#rescard {{ background: {T['blue_soft']}; border-radius: {ds.RADIUS['md']}px; }}")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 13, 16, 14)
        lay.setSpacing(6)
        lay.addWidget(label("Ergebnis", 10, "blue", QFont.DemiBold))
        flow = FlowBox(hgap=30, vgap=8)
        for item in highlights:
            flow.add(FormulaLabel(item, MATH_PX["big"]))
        lay.addWidget(flow)
        return card


# ==========================================================================
# Zeichnungen im Fenster
# ==========================================================================

def theme_figure(figure):
    """
    Passt eine Matplotlib-Figur an das gerade gewählte Thema an.

    Die Zeichnungen aus dmatkit.grafik.plots kennen `dark=` und kommen schon im
    richtigen Thema an; hier werden nur noch Hintergründe, Achsen und
    Beschriftungen auf die Kartenfarbe der App gezogen, damit zwischen
    Zeichnung und Karte keine Kante steht. Die Linien der Zeichnung selbst
    bleiben unberührt — ihre Farben tragen Bedeutung.
    """
    card, text, sec, line = T["card"], T["text"], T["sec"], T["line"]
    figure.patch.set_facecolor(card)
    for ax in figure.axes:
        ax.set_facecolor(card)
        ax.title.set_color(text)
        ax.tick_params(colors=sec, which="both")
        for spine in ax.spines.values():
            spine.set_color(line)
        for axis in (ax.xaxis, ax.yaxis):
            axis.label.set_color(sec)
        legend = ax.get_legend()
        if legend is not None:
            legend.get_frame().set_facecolor(card)
            legend.get_frame().set_edgecolor(line)
            for entry_ in legend.get_texts():
                entry_.set_color(text)


_ROLL: dict = {}


def _roll_canvas(figure):
    """Matplotlib-Leinwand: Mausrad rollt die Seite, Strg/Cmd + Mausrad zoomt (Import erst bei Bedarf)."""
    if "cls" not in _ROLL:
        from matplotlib.backends.backend_qtagg import FigureCanvas

        class RollCanvas(FigureCanvas):
            def wheelEvent(self, event):
                if event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
                    super().wheelEvent(event)
                else:
                    event.ignore()
        _ROLL["cls"] = RollCanvas
    return _ROLL["cls"](figure)


class PlotCanvas(QWidget):
    """
    Eine Zeichnung im Fenster selbst, nicht im Browser — in einer Rolleiste, damit hohe
    Bilder (Bäume, Tabellen) nicht auf Briefmarkengrösse schrumpfen.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.canvas = None
        self.figure = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget"
                                  " { background: transparent; }")
        outer.addWidget(self.scroll, 1)
        inner = QWidget()
        self.scroll.setWidget(inner)
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 0, 8, 0)
        self.lay.setSpacing(10)
        self.empty = label("Noch keine Zeichnung — erst rechnen.", 14, "sec", wrap=True)
        self.lay.addWidget(self.empty, 1, Qt.AlignCenter)
        self.readout = label("", 12, "sec")
        outer.addWidget(self.readout)
        self.hint = label("", 12, "ter", wrap=True)
        outer.addWidget(self.hint)
        self._drag = None

    @staticmethod
    def available() -> bool:
        try:
            from matplotlib.backends.backend_qtagg import FigureCanvas  # noqa
        except Exception:
            return False
        return True

    def show_figure(self, figure, hint: str = ""):
        """Zeigt eine Matplotlib-Figur; die vorige wird freigegeben."""
        self.clear()
        theme_figure(figure)
        self.figure = figure
        self.canvas = _roll_canvas(figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._fit_height()
        self.empty.hide()
        self.lay.insertWidget(0, self.canvas, 0, Qt.AlignTop)
        self.canvas.draw_idle()
        self.hint.setText(hint + ("  " if hint else "") +
                          "Strg/Cmd + Mausrad zoomt, Ziehen verschiebt, Doppelklick setzt zurück.")
        self._home = [(ax, ax.get_xlim(), ax.get_ylim()) for ax in figure.axes]
        for ev, fn in (("scroll_event", self._on_scroll), ("button_press_event", self._on_press),
                       ("button_release_event", self._on_release),
                       ("motion_notify_event", self._on_move), ("axes_leave_event", self._on_leave)):
            self.canvas.mpl_connect(ev, fn)
        QTimer.singleShot(60, lambda: funken_bei(self.canvas) if self.canvas else None)

    def _fit_height(self):
        """Höhe nach dem Seitenverhältnis der Figur: schmale Karten rollen, statt zu quetschen."""
        if self.canvas is None or self.figure is None:
            return
        fw, fh = self.figure.get_size_inches()
        width = max(480, self.scroll.viewport().width() - 12)
        self.canvas.setFixedHeight(max(380, min(1600, int(width * fh / max(fw, 0.1)))))   # nach oben bündig, kein Rand im Bild

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_height()

    # Zoom, Verschieben und Koordinaten-Anzeige direkt auf der Zeichnung.
    def _on_scroll(self, ev):
        ax = ev.inaxes
        if ax is None or ev.xdata is None:
            return
        k = 0.8 if ev.step > 0 else 1.25
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        ax.set_xlim(ev.xdata - (ev.xdata - x0) * k, ev.xdata + (x1 - ev.xdata) * k)
        ax.set_ylim(ev.ydata - (ev.ydata - y0) * k, ev.ydata + (y1 - ev.ydata) * k)
        self.canvas.draw_idle()

    def _on_press(self, ev):
        if ev.inaxes is None or ev.button != 1:
            return
        if ev.dblclick:
            for ax, xl, yl in self._home:
                ax.set_xlim(xl)
                ax.set_ylim(yl)
            self.canvas.draw_idle()
        else:
            self._drag = (ev.inaxes, ev.x, ev.y, ev.inaxes.get_xlim(), ev.inaxes.get_ylim())
            self.canvas.setCursor(Qt.ClosedHandCursor)

    def _on_release(self, ev):
        self._drag = None
        self.canvas.setCursor(Qt.ArrowCursor)

    def _on_move(self, ev):
        if self._drag is not None:
            ax, px, py, (x0, x1), (y0, y1) = self._drag
            inv = ax.transData.inverted()
            (ax_, ay_), (bx_, by_) = inv.transform((px, py)), inv.transform((ev.x, ev.y))
            dx, dy = ax_ - bx_, ay_ - by_
            ax.set_xlim(x0 + dx, x1 + dx)
            ax.set_ylim(y0 + dy, y1 + dy)
            self.canvas.draw_idle()
            return
        if ev.inaxes is None or ev.xdata is None:
            return self._on_leave(ev)
        text = f"x = {ev.xdata:.3f}   y = {ev.ydata:.3f}"
        for ln in ev.inaxes.get_lines():          # Wert der ersten Kurve unter dem Mauszeiger
            xs, ys = ln.get_xdata(), ln.get_ydata()
            if len(xs) > 50 and xs[0] <= ev.xdata <= xs[-1]:
                text += f"   Kurve: {np.interp(ev.xdata, xs, ys):.3f}"
                break
        self.readout.setText(text)

    def _on_leave(self, ev=None):
        self.readout.setText("")

    def show_message(self, text: str):
        self.clear()
        self.empty.setText(text)
        self.empty.show()
        self.hint.setText("")

    def clear(self):
        self._drag = None
        self.readout.setText("")
        if self.canvas is not None:
            self.canvas.hide()
            self.canvas.setParent(None)
            self.canvas.deleteLater()
            self.canvas = None
        if self.figure is not None:
            import matplotlib.pyplot as plt
            plt.close(self.figure)
            self.figure = None

    def restyle(self):
        if self.figure is not None and self.canvas is not None:
            theme_figure(self.figure)
            self.canvas.draw_idle()


class PlotPane(QWidget):
    """
    Die Ansicht »Zeichnung«: Leinwand, Umschalter zwischen Zeichnungen und —
    wenn Plotly da ist — dasselbe interaktiv im Browser. Speichern steht im
    Menü »Exportieren«.
    """

    variant_changed = Signal(int)
    browser_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.head_box = QWidget()
        self.head = QHBoxLayout(self.head_box)
        self.head.setContentsMargins(0, 0, 0, 0)
        self.head.setSpacing(8)
        self.seg_holder = QHBoxLayout()
        self.head.addLayout(self.seg_holder)
        self.head.addStretch(1)
        self.btn_browser = pill("Interaktiv im Browser", "plain",
                                lambda: self.browser_requested.emit(), small=True)
        self.btn_browser.setVisible(False)
        self.head.addWidget(self.btn_browser)
        self.head_box.hide()
        lay.addWidget(self.head_box)
        self.canvas = PlotCanvas()
        lay.addWidget(self.canvas, 1)
        self.seg = None
        self.names: list[str] = []

    @property
    def figure(self):
        return self.canvas.figure

    def _update_head(self):
        self.head_box.setVisible(self.seg is not None or not self.btn_browser.isHidden())

    def allow_browser(self, on: bool):
        self.btn_browser.setVisible(bool(on) and dk.has_plotly())
        self._update_head()

    def set_variants(self, names: Sequence[str], current: int = 0):
        """Zeigt den Umschalter nur, wenn es mehr als eine Zeichnung gibt."""
        if list(names) == self.names:
            if self.seg is not None:
                self.seg.set_value(current)
            return
        self.names = list(names)
        if self.seg is not None:
            self.seg.hide()
            self.seg.setParent(None)
            self.seg.deleteLater()
            self.seg = None
        if len(names) > 1:
            self.seg = Segmented(names, current)
            self.seg.changed.connect(self.variant_changed.emit)
            self.seg_holder.addWidget(self.seg)
        self._update_head()

    def show_figure(self, figure, hint: str = ""):
        self.canvas.show_figure(figure, hint)

    def show_message(self, text: str):
        self.canvas.show_message(text)

    def restyle(self):
        self.canvas.restyle()


def save_figure_dialog(parent, figure, default_name: str = "dmatkit-zeichnung") -> str:
    """Fragt nach einem Dateinamen und speichert die Figur; gibt den Pfad oder '' zurück."""
    if figure is None:
        return ""
    path, _ = QFileDialog.getSaveFileName(
        parent, "Zeichnung speichern", str(Path.home() / f"{default_name}.png"),
        "PNG-Bild (*.png);;PDF (*.pdf);;SVG (*.svg)")
    if not path:
        return ""
    figure.savefig(path, dpi=200, facecolor=figure.get_facecolor(), bbox_inches="tight")
    return path


# ==========================================================================
# Rechnen im Hintergrund
# ==========================================================================

def selftest_report(appid: str) -> WolframReport:
    """Die Verbindungsprüfung als Bericht: Namensauflösung, TLS, Testabfrage."""
    report = WolframReport()
    for name, ok, note in network_selftest(appid):
        report.checks.append(Check(name, "ok" if ok else "bad", note=note))
    return report


class ComputeWorker(QObject):
    """Rechnet eine Seite (Ergebnis, Ansichtsmodell, Zeichnung) ausserhalb des Fensters."""

    finished = Signal(int, object)

    def __init__(self, job_id: int, run):
        super().__init__()
        self.job_id, self.run_job = job_id, run

    def run(self):
        try:
            outcome = self.run_job()
        except BaseException as exc:            # nie den Faden mit Ausnahme beenden
            outcome = Outcome(error=friendly_error(exc))
        self.finished.emit(self.job_id, outcome)


@dataclass
class Outcome:
    """Was ein Rechenlauf liefert: Ergebnis samt Ansichtsmodell, oder einen Fehlersatz."""
    result: object = None
    vm: "ResultVM | None" = None
    figure: object = None
    figure_error: str = ""
    error: str = ""
    seconds: float = 0.0


#: pyplot teilt sich einen Zustand; zwei Zeichnungen gleichzeitig sind nicht sicher.
PLOT_LOCK = threading.Lock()


def run_page_job(page: str, p: dict, decimal: bool, dark: bool, variant: int = 0) -> Outcome:
    """
    Alles, was dauern kann, an einem Ort: rechnen, Formeln setzen, zeichnen.
    Läuft im Hintergrundfaden; gibt nie eine Ausnahme weiter.
    """
    import time
    start = time.time()
    try:
        result = calc(page, p)
    except InputError as exc:
        return Outcome(error=str(exc))
    except Exception as exc:
        return Outcome(error=friendly_error(exc))
    out = Outcome(result=result)
    try:
        out.vm = build_vm(result, decimal)
        warm_vm(out.vm)
    except Exception as exc:
        return Outcome(error=f"Der Rechenweg liess sich nicht darstellen: {exc}")
    try:
        with PLOT_LOCK:
            out.figure = make_figure(page, p, result, dark, variant)
    except NotImplementedError as exc:
        out.figure_error = str(exc) or "Zu dieser Rechnung gibt es keine Zeichnung."
    except Exception as exc:
        out.figure_error = f"Zeichnen ging nicht: {friendly_error(exc)}"
    out.seconds = time.time() - start
    return out


def run_figure_job(page: str, p: dict, result, dark: bool, variant: int) -> Outcome:
    """Nur die Zeichnung neu — nach Themawechsel oder Wechsel der Ansicht."""
    out = Outcome(result=result)
    try:
        with PLOT_LOCK:
            out.figure = make_figure(page, p, result, dark, variant)
    except NotImplementedError as exc:
        out.figure_error = str(exc) or "Zu dieser Rechnung gibt es keine Zeichnung."
    except Exception as exc:
        out.figure_error = f"Zeichnen ging nicht: {friendly_error(exc)}"
    return out


# ==========================================================================
# Einstellungen
# ==========================================================================

#: (Organisation, Anwendung) von QSettings; Tests setzen eine eigene, damit nie die echten Werte wechseln.
SETTINGS = ("dmatkit", "app")


def einstellung(key: str, default, typ=None):
    """Ein Wert aus den gespeicherten Einstellungen (QSettings »dmatkit/app«)."""
    return QSettings(*SETTINGS).value(key, default, type=typ if typ is not None else type(default))


#: Qualitätsstufen der Animation: Anzeigename -> (Stufe in anim.QUALITIES, Faktor für die geschätzte Rechenzeit)
ANIM_QUALITY = {"Schnell": ("low", 0.6), "Normal": ("medium", 1.0), "Scharf": ("high", 2.5)}


# ==========================================================================
# Prüfung mit Wolfram|Alpha: die Ansicht »Wolfram«
# ==========================================================================

class ChecksWorker(QObject):
    """Führt eine Prüffunktion aus, ohne das Fenster anzuhalten."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, run):
        super().__init__()
        self.run_checks = run

    def run(self):
        try:
            self.finished.emit(self.run_checks())
        except (RuntimeError, ValueError) as exc:
            self.failed.emit(str(exc))
        except Exception as exc:                  # nichts darf den Faden still sterben lassen
            self.failed.emit(f"Die Prüfung ist fehlgeschlagen: {exc}")


class WolframPanel(QWidget):
    """
    Die Prüfung mit Wolfram|Alpha als eigene Ansicht der Ergebniskarte.

    Sie kennt die Rechnung nicht: `build_checks(appid)` liefert die Aufgabe, die im
    Hintergrundfaden den Bericht baut; AppID, Darstellung und Fehler sind überall gleich.
    Der Bericht erscheint als Urteil, Zeilen »wir / Wolfram« und auf Wunsch mit den Rohantworten.
    """

    def __init__(self, build_checks, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.build_checks = build_checks
        self.report: WolframReport | None = None
        self.status: tuple[str, str] | None = None
        self.thread = None
        self.worker = None
        self.show_raw = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget"
                             " { background: transparent; }")
        outer.addWidget(scroll)
        inner = QWidget()
        scroll.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(0)
        self.sub = label(subtitle, 13, "sec", wrap=True)
        lay.addWidget(self.sub)
        lay.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn = pill("Jetzt prüfen", "primary", self.start)
        row.addWidget(self.btn)
        self.btn_key = pill("Einstellungen", "secondary", self.ask_appid, small=True)
        row.addWidget(self.btn_key)
        row.addStretch(1)
        lay.addLayout(row)
        self.body = QVBoxLayout()
        self.body.setSpacing(0)
        lay.addSpacing(8)
        lay.addLayout(self.body)
        lay.addStretch(1)
        self.render()

    # -- Bedienung --------------------------------------------------------

    def ask_appid(self):
        win = self.window()
        if hasattr(win, "show_settings"):
            win.show_settings("wolfram")
        self.render()

    def start(self):
        if self.thread is not None:
            return
        appid = load_appid()
        if not appid:
            self.ask_appid()
            appid = load_appid()
            if not appid:
                return
        try:
            run = self.build_checks(appid)
        except (ValueError, RuntimeError) as exc:
            self.status = ("bad", str(exc))
            self.render()
            return
        self.report = None
        self.status = ("busy", "Frage Wolfram|Alpha …")
        self.render()
        self.thread = QThread(self)
        self.worker = ChecksWorker(run)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.thread.start()

    def _stop_thread(self):
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait()
            self.thread = None
        self.worker = None

    def _done(self, report):
        self._stop_thread()
        self.report, self.status = report, None
        self.render()

    def _failed(self, message: str):
        self._stop_thread()
        self.report, self.status = None, ("bad", message)
        self.render()

    def wait(self, ms: int = 30000):
        """Wartet auf einen laufenden Lauf (für Tests); Ereignisse werden weiter verarbeitet."""
        import time
        end = time.time() + ms / 1000
        while self.thread is not None and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.01)

    def invalidate(self):
        """Nach einer Änderung an der Eingabe gilt der alte Bericht nicht mehr."""
        if self.thread is None and (self.report is not None or self.status is not None):
            self.report, self.status = None, None
            self.render()

    def set_subtitle(self, text: str):
        self.sub.setText(text)

    # -- Darstellung ------------------------------------------------------

    def _banner(self, report) -> QFrame:
        tone = {"ok": ("green", "green_soft", "✓"), "bad": ("red", "red_soft", "✕"),
                "warn": ("amber", "amber_soft", "!")}[report.verdict]
        ok = sum(c.status == "ok" for c in report.checks)
        zaehlbar = sum(c.status in ("ok", "bad") for c in report.checks)
        box = QFrame()
        box.setStyleSheet(f"QFrame {{ background: {T[tone[1]]}; border-radius: 12px; }}"
                          " QLabel { background: transparent; }")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)
        mark = label(tone[2], 20, tone[0], weight=QFont.Bold)
        mark.setFixedWidth(28)
        lay.addWidget(mark)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(report.headline, 15, tone[0], weight=QFont.DemiBold, wrap=True))
        if zaehlbar:
            col.addWidget(label(f"{ok} von {zaehlbar} Prüfpunkten stimmen überein.", 12, "sec"))
        lay.addLayout(col, 1)
        return box

    def _zeile(self, check) -> QFrame:
        farbe = {"ok": "green", "bad": "red", "info": "sec", "error": "amber"}[check.status]
        glyph = {"ok": "✓", "bad": "✕", "info": "•", "error": "!"}[check.status]
        box = QFrame()
        box.setObjectName("wzeile")
        box.setStyleSheet(f"#wzeile {{ background: {T['fill']}; border-radius: 10px; }}"
                          " QLabel { background: transparent; }")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)
        mark = label(glyph, 14, farbe, weight=QFont.Bold)
        mark.setFixedWidth(18)
        lay.addWidget(mark, 0, Qt.AlignTop)
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(label(check.name, 13, weight=QFont.DemiBold, wrap=True))
        if check.note:
            left.addWidget(label(check.note, 12, "ter", wrap=True))
        lay.addLayout(left, 1)
        if check.ours or check.theirs:
            vals = QVBoxLayout()
            vals.setSpacing(2)
            vals.addWidget(label(f"wir      {check.ours}", 12, mono=True))
            if check.theirs or check.status == "ok":
                vals.addWidget(label(f"Wolfram  {check.theirs or check.ours}", 12,
                                     "red" if check.status == "bad" else "text", mono=True))
            lay.addLayout(vals)
        return box

    def render(self):
        clear_layout(self.body)
        self.btn_key.setText("Einstellungen")
        if self.status:
            level, text = self.status
            color = {"busy": "sec", "bad": "red", "ok": "green"}[level]
            self.body.addSpacing(8)
            self.body.addWidget(label(text, 13, color, wrap=True))
            if level == "bad":
                self.body.addWidget(label("Die Rechnung selbst ist davon nicht betroffen — "
                                          "nur die Gegenprobe fehlt.", 12, "ter", wrap=True))
            self.btn.setEnabled(level != "busy")
            self.btn.setText("Prüfe …" if level == "busy" else "Jetzt prüfen")
            return

        self.btn.setEnabled(True)
        self.btn.setText("Jetzt prüfen")
        if self.report is None:
            if not load_appid():
                self.body.addSpacing(8)
                self.body.addWidget(label(
                    "Dafür braucht es einmalig eine kostenlose AppID — "
                    "unter »Einstellungen« eintragen.", 13, "ter", wrap=True))
            return

        report = self.report
        self.body.addSpacing(8)
        self.body.addWidget(self._banner(report))
        self.body.addSpacing(12)
        for check in report.checks:
            self.body.addWidget(self._zeile(check))
            self.body.addSpacing(6)

        links = QHBoxLayout()
        links.setSpacing(8)
        if report.texts:
            links.addWidget(pill("Wolframs Antworten ausblenden" if self.show_raw
                                 else "Wolframs Antworten zeigen", "secondary",
                                 self._toggle_raw, small=True))
        if report.url:
            btn = pill("Bei Wolfram öffnen", "plain", small=True)
            btn.clicked.connect(lambda: webbrowser.open(report.url))
            links.addWidget(btn)
        links.addStretch(1)
        holder = QWidget()
        holder.setLayout(links)
        self.body.addSpacing(10)
        self.body.addWidget(holder)
        if self.show_raw:
            for name, text in report.texts[:8]:
                self.body.addSpacing(8)
                self.body.addWidget(label(name, 12, "sec", weight=QFont.DemiBold))
                self.body.addWidget(code_well(text.replace("-", MINUS)))

    def _toggle_raw(self):
        self.show_raw = not self.show_raw
        self.render()

    def restyle(self):
        self.render()

    def shutdown(self):
        self._stop_thread()


# ==========================================================================
# Animation: Abspieler, Hintergrund-Rendern, Ansicht
# ==========================================================================

def manim_state() -> tuple[bool, str]:
    """(bereit, Begründung) — einmal zentral statt an jeder Karte neu."""
    if dk_anim is None:
        return False, "Das Modul grafik.anim lässt sich nicht laden."
    return dk_anim.manim_available()


def playable(video: Path) -> Path:
    """
    Schreibt das MP4 ohne B-Frames neu: manche Dateien der Engine haben Zeitstempel (pts < dts),
    an denen QtMultimedia scheitert — das Bild bleibt leer. Ohne ffmpeg bleibt die Datei, wie sie ist.
    """
    if shutil.which("ffmpeg") is None:
        return video
    fixed = video.with_name(video.stem + "-ok.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-c:v", "libx264",
                        "-bf", "0", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(fixed)], capture_output=True, text=True)
    return fixed if r.returncode == 0 and fixed.exists() else video


class AnimationWorker(QObject):
    """Rendert einen Manim-Auftrag, ohne das Fenster zu blockieren."""

    progress = Signal(int, str)
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, job, out_dir: Path):
        super().__init__()
        self.job, self.out_dir = job, out_dir

    def run(self):
        try:
            path = dk_anim.render(self.job, out_dir=self.out_dir,
                                  progress=lambda p, t: self.progress.emit(p, t))
            self.finished.emit(str(playable(Path(path))))
        except Exception as exc:                 # die Engine wirft vielerlei
            self.failed.emit(str(exc))


class MoviePlayer(QWidget):
    """
    Spielt das gerenderte MP4 über QtMultimedia ab. Die Bilder kommen über einen QVideoSink in
    ein QLabel: QVideoWidget bleibt auf macOS in Scroll-Ansichten leer.
    """

    clicked = Signal()
    ASPECT = 9 / 16              # die Engine rendert im Breitbild; danach richtet sich die Höhe

    def __init__(self, parent=None):
        super().__init__(parent)
        self.path = ""
        self.player = None
        self.audio = None
        self.sink = None
        self.aspect = self.ASPECT
        self.frames = 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.screen = QLabel()
        self.screen.setAlignment(Qt.AlignCenter)
        self.screen.setMinimumHeight(150)
        self.screen.setStyleSheet(f"background: {T['fill2']}; border-radius: 12px;")
        lay.addWidget(self.screen)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.btn_play = pill("Pause", "secondary", self.toggle, small=True)
        controls.addWidget(self.btn_play)
        self.btn_restart = pill("Von vorn", "secondary", self.restart, small=True)
        controls.addWidget(self.btn_restart)
        controls.addStretch(1)
        self.lbl_info = label("", 12, "ter")
        controls.addWidget(self.lbl_info)
        lay.addLayout(controls)

    @property
    def loaded(self) -> bool:
        return self.player is not None

    def load(self, path: str, note: str = ""):
        self.stop()
        if not HAS_VIDEO:
            self.screen.setText("QtMultimedia fehlt — die Datei lässt sich über »Im Player öffnen« ansehen.")
            return
        player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setMuted(True)               # die Animation hat keinen Ton
        player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.sink.videoFrameChanged.connect(self._frame)
        player.setVideoSink(self.sink)
        player.setLoops(QMediaPlayer.Infinite)
        player.errorOccurred.connect(self._video_failed)
        player.setSource(QUrl.fromLocalFile(path))
        self.player, self.path = player, path
        self.rescale()
        player.play()
        self.btn_play.setText("Pause")
        self.lbl_info.setText(note)

    def _frame(self, frame):
        """Ein Videobild übernehmen; das Seitenverhältnis kommt vom Bild selbst."""
        img = frame.toImage()
        if img.isNull() or img.width() == 0:
            return
        self.frames += 1
        aspect = img.height() / img.width()
        if abs(aspect - self.aspect) > 1e-3:
            self.aspect = aspect
            self.rescale()
        dpr = self.devicePixelRatioF()
        pix = QPixmap.fromImage(img).scaledToWidth(
            max(1, int(self.screen.width() * dpr)), Qt.SmoothTransformation)
        pix.setDevicePixelRatio(dpr)
        self.screen.setPixmap(pix)

    def _video_failed(self, _error, text: str):
        self._drop_player()
        self.screen.setText(f"Die Animation lässt sich nicht abspielen: {text}")

    def rescale(self):
        # Die Höhe aus der Breite ableiten, sonst bleiben Balken über und unter dem Bild stehen.
        width = max(220, self.width() - 4)
        self.screen.setFixedHeight(max(150, int(width * self.aspect)))
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.player is not None:
            self.rescale()

    def mouseReleaseEvent(self, event):
        if self.loaded and self.screen.geometry().contains(event.position().toPoint()):
            self.clicked.emit()

    def toggle(self):
        if self.player is None:
            return
        running = self.player.playbackState() == QMediaPlayer.PlayingState
        self.player.pause() if running else self.player.play()
        self.btn_play.setText("Abspielen" if running else "Pause")

    def restart(self):
        if self.player is not None:
            self.player.setPosition(0)
            self.player.play()
            self.btn_play.setText("Pause")

    def _drop_player(self):
        if self.player is not None:
            try:
                self.player.errorOccurred.disconnect(self._video_failed)
            except (RuntimeError, TypeError):
                pass
            self.player.stop()
            self.player.setVideoSink(None)
            self.player.deleteLater()
            self.player = None
        if self.audio is not None:
            self.audio.deleteLater()
            self.audio = None

    def stop(self):
        self._drop_player()
        self.path = ""
        self.frames = 0
        self.screen.clear()

    def restyle(self):
        self.screen.setStyleSheet(f"background: {T['fill2']}; border-radius: 12px;")


class AnimationWindow(QDialog):
    """Die Animation in voller Grösse."""

    def __init__(self, parent, path: str, title: str):
        super().__init__(parent)
        self.setWindowTitle("Animation")
        self.setModal(True)
        self.setStyleSheet(parent.styleSheet())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(label(title, 14, weight=QFont.DemiBold))
        head.addStretch(1)
        head.addWidget(pill("Schliessen", "plain", self.accept, small=True))
        lay.addLayout(head)
        self.player = MoviePlayer()
        lay.addWidget(self.player, 1)
        screen = parent.screen().availableGeometry()
        width = min(int(screen.width() * 0.85), 1400)
        self.resize(width, int(width * MoviePlayer.ASPECT) + 120)
        self.player.load(path, title)

    def done(self, result):
        self.player.stop()
        super().done(result)


class AnimationPane(QWidget):
    """
    Die Ansicht »Animation«. Die Seite liefert drei Rückrufe: `anim_scenes()` (Filme zur
    gewählten Rechnung: Beschriftung -> Schlüssel), `build_job(film, qualität)` (Auftrag oder ein
    Satz, warum es nichts zu zeigen gibt) und `anim_key()` (Fingerabdruck der Eingabe, damit ein
    veralteter Film als solcher gekennzeichnet wird).
    """

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self.page = page
        self.scenes: dict[str, str] = {}
        self.scene = "rechenweg"
        self.quality = einstellung("anim_qualitaet", "Normal")
        if self.quality not in ANIM_QUALITY:
            self.quality = "Normal"
        self.thread = None
        self.worker = None
        self.out_dir: Path | None = None
        self.stamp = None
        self.ready, why = manim_state()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.sub = label("Zeigt die Rechnung als kurzen Film, gerendert mit manimgx im Hintergrund.",
                         13, "sec", wrap=True)
        lay.addWidget(self.sub)
        lay.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.pick = Dropdown(["Rechenweg"], value="Rechenweg")
        self.pick.setMinimumWidth(240)
        self.pick.picked.connect(self._set_scene)
        row.addWidget(self.pick)
        self.quality_pick = Dropdown(list(ANIM_QUALITY), value=self.quality)
        self.quality_pick.setFixedWidth(130)
        self.quality_pick.picked.connect(self._set_quality)
        row.addWidget(self.quality_pick)
        row.addStretch(1)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.btn = pill("Rendern", "primary", self.render)
        row2.addWidget(self.btn)
        self.btn_big = pill("Gross anzeigen", "secondary", self.show_big, small=True)
        self.btn_big.hide()
        row2.addWidget(self.btn_big)
        self.btn_open = pill("Im Player öffnen", "plain", self.open_external, small=True)
        self.btn_open.hide()
        row2.addWidget(self.btn_open)
        row2.addStretch(1)
        lay.addSpacing(10)
        lay.addLayout(row2)
        self.hint = label("", 12, "ter", wrap=True)
        lay.addWidget(self.hint)
        self.bar = QProgressBar()
        self.bar.setObjectName("progress")
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.hide()
        lay.addSpacing(10)
        lay.addWidget(self.bar)
        self.orb = ThinkingOrb(64, "working")
        self.orb.set_dark(T["dark"])
        self.orb.hide()
        lay.addWidget(self.orb, alignment=Qt.AlignLeft)
        self.status = label("", 13, "sec", wrap=True)
        lay.addWidget(self.status)
        self.player = MoviePlayer()
        self.player.hide()
        self.player.clicked.connect(self.show_big)
        lay.addSpacing(12)
        lay.addWidget(self.player)
        lay.addStretch(1)
        if not self.ready:
            self.sub.setText(f"{why}\n\nSo kommt sie dazu:\n"
                             f"{dk_anim.INSTALL_HINT if dk_anim else 'pip install manimgx'}")
            for w in (self.pick, self.quality_pick, self.btn):
                w.hide()

    # -- Auswahl ----------------------------------------------------------

    def set_scenes(self, scenes: dict[str, str]):
        """Die Filme der gewählten Rechnung; die bisherige Wahl bleibt, wenn es sie noch gibt."""
        if scenes == self.scenes:
            return
        self.scenes = dict(scenes)
        keys = list(self.scenes.values())
        if self.scene not in keys:
            self.scene = keys[0] if keys else "rechenweg"
            self.stop_movie()
        self.pick.set_options(list(self.scenes))
        self.pick.set_value(next((k for k, v in self.scenes.items() if v == self.scene), "Rechenweg"))
        self.refresh()

    def _set_scene(self, name: str):
        self.scene = self.scenes[name]
        self.refresh()

    def _set_quality(self, name: str):
        self.quality = name
        self.refresh()

    def refresh(self):
        """Prüft, ob der gezeigte Film noch zur Eingabe passt."""
        if not self.ready:
            return
        busy = self.thread is not None
        self.btn.setEnabled(not busy)
        if busy:
            return
        if self.player.loaded and self.stamp is not None:
            self.hint.setText("" if self.stamp == self._stamp_now() else
                              "Zeigt einen früheren Stand. Neu rendern übernimmt die jetzige Eingabe.")
            return
        self.hint.setText(f"Ungefähr {self.estimate()} Sekunden Rechenzeit — das Rendern läuft im "
                          "Hintergrund, die App bleibt bedienbar.")

    def estimate(self) -> int:
        return int(30 * ANIM_QUALITY[self.quality][1])

    def _stamp_now(self):
        return (self.page.anim_key(), self.scene, self.quality, T["dark"])

    # -- Rendern ----------------------------------------------------------

    def render(self):
        if not self.ready or self.thread is not None:
            return
        try:
            job = self.page.build_job(self.scene, ANIM_QUALITY[self.quality][0])
        except Exception as exc:
            self._fail(str(exc))
            return
        if isinstance(job, str):              # nichts zu zeigen, mit Grund
            self._fail(job)
            return
        if self.out_dir is None:
            self.out_dir = Path(tempfile.mkdtemp(prefix="dmatkit-anim-"))
        target = self.out_dir / f"{self.scene}-{self.quality}-{int(time.time() * 1000)}"
        self.stop_movie()
        self.btn.setEnabled(False)
        self.hint.setText("")
        self.bar.setRange(0, 100)
        self.bar.setValue(2)
        self.bar.show()
        self.orb.set_dark(T["dark"])
        self.orb.show()
        self.status.setText("Animation startet …")
        self.thread = QThread(self)
        self.worker = AnimationWorker(job, target)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._progress)
        self.worker.finished.connect(self._done)
        self.worker.failed.connect(self._fail)
        self.thread.start()

    def _progress(self, percent: int, text: str):
        self.bar.setValue(percent)
        self.status.setText(f"{text} {percent} %" if percent < 100 else text)

    def _finish_thread(self):
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait()
            self.thread = None
        self.worker = None
        self.bar.hide()
        self.orb.hide()
        self.btn.setEnabled(True)

    def _done(self, path: str):
        self._finish_thread()
        self.stamp = self._stamp_now()
        self.status.setText("")
        self.movie_path = path
        size = Path(path).stat().st_size / 1e6
        self.player.show()
        self.player.load(path, f"{size:.1f} MB — zum Vergrössern anklicken")
        self.btn_big.setVisible(HAS_VIDEO)
        self.btn_open.show()
        funken_bei(self.btn)

    def _fail(self, message: str):
        self._finish_thread()
        self.status.setText(message.splitlines()[0] if message else "Das Rendern ist fehlgeschlagen.")
        self.stop_movie()

    def stop_movie(self):
        self.player.stop()
        self.player.hide()
        self.btn_big.hide()
        self.btn_open.hide()
        self.stamp = None
        self.movie_path = ""

    movie_path = ""

    def show_big(self):
        if self.player.loaded and self.player.path:
            AnimationWindow(self.window(), self.player.path, self.pick.value).exec()

    def open_external(self):
        if self.movie_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.movie_path))

    def wait(self, ms: int = 240000):
        """Wartet auf ein laufendes Rendern (für Tests)."""
        end = time.time() + ms / 1000
        while self.thread is not None and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.02)
        QApplication.processEvents()

    # -- Thema und Aufräumen ----------------------------------------------

    def restyle(self):
        self.player.restyle()
        self.orb.set_dark(T["dark"])
        self.refresh()

    def shutdown(self):
        """Beendet einen laufenden Lauf, damit das Fenster schliessen kann."""
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait(3000)
            self.thread = None
        self.player.stop()
        if self.out_dir is not None:
            shutil.rmtree(self.out_dir, ignore_errors=True)
            self.out_dir = None


# ==========================================================================
# Die Ergebniskarte: Rechenweg, Zeichnung, Animation, Wolfram
# ==========================================================================

TAB_NAMES = {0: "Rechenweg", 1: "Zeichnung", 2: "Animation", 3: "Wolfram"}


def show_view(page, index: int):
    """Schaltet die Ergebniskarte um, auch wenn der Nutzer nichts geklickt hat."""
    if index not in page.tabs:
        index = 0
    page.seg_out.set_value(page.tabs.index(index))
    page.stack_out.setCurrentIndex(index)


def update_tabs(page, plot: bool, anim: bool, wolfram: bool):
    """Zeigt nur die Ansichten, die es für diese Rechnung gibt."""
    tabs = [0] + ([1] if plot else []) + ([2] if anim else []) + ([3] if wolfram else [])
    if tabs == page.tabs:
        return
    now = page.stack_out.currentIndex()
    page.tabs = tabs
    page.seg_out.set_options([TAB_NAMES[t] for t in tabs])
    show_view(page, now if now in tabs else 0)


class CodeEdit(QPlainTextEdit):
    """Mehrzeiliges Feld im Stil der Eingabefelder; Strg/Cmd + Enter rechnet."""

    submitted = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and \
                event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
            self.submitted.emit()
            return
        if event.key() == Qt.Key_Tab:
            self.insertPlainText("    ")
            return
        super().keyPressEvent(event)


# ==========================================================================
# Eine Seite: Rechnung und Eingabe links, Ergebnis rechts
# ==========================================================================

HISTORY_LIMIT = 10


class ToolPage(QWidget):
    """
    Gemeinsames Gerüst der Rechenseiten (SW1 bis SW12).

    Links die Rechnung (Auswahl, Felder), rechts die Ergebniskarte mit den Ansichten
    Rechenweg, Zeichnung, Animation und Wolfram — jede nur, wenn es sie für diese Rechnung gibt.
    Was eine Seite kann, steht als Daten in `PAGES`: das Formular entsteht aus den Feldlisten.
    """

    def __init__(self, window, key: str, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.KEY = key
        self.spec = PAGES[key]
        self.window_ = window
        self.p: dict = dict(DEFAULTS[key])
        self.decimal = einstellung("dezimal", False, bool)
        self.result = None
        self.result_p: dict = {}
        self.vm: ResultVM | None = None
        self.stale = False
        self.history: list[tuple[str, dict]] = []
        self.job_id = 0
        self.running = False
        self.rerun = False
        self._jobs: dict = {}
        self.variant = 0
        self.inputs: dict[str, QWidget] = {}
        self.previews: dict[str, QLabel] = {}
        self.figure_job_id = 0
        self.tabs = [0, 1, 2, 3]
        self.wolfram_why = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 32)
        outer.setSpacing(0)
        outer.addWidget(label(self.spec.week, 12, "ter", weight=QFont.DemiBold))
        outer.addSpacing(4)
        outer.addWidget(label(self.spec.title, 40, weight=QFont.Bold, display=True))
        outer.addSpacing(8)
        outer.addWidget(label(self.spec.lede, 16, "sec", wrap=True))
        outer.addSpacing(24)
        cols = QHBoxLayout()
        cols.setSpacing(24)
        outer.addLayout(cols, 1)
        left = QVBoxLayout()
        left.setSpacing(16)
        cols.addLayout(left, 5)
        right = QVBoxLayout()
        cols.addLayout(right, 6)

        self._build_ops_card(left)
        self._build_input_card(left)
        left.addStretch(1)
        self._build_output_card(right)
        self.sync_widgets()
        self.anim.set_scenes(self.anim_scenes())

    # -- Aufbau -----------------------------------------------------------

    def _build_ops_card(self, left: QVBoxLayout):
        self.card_ops = Card()
        left.addWidget(self.card_ops)
        lay = self.card_ops.lay
        lay.addWidget(label("Rechnung", 16, weight=QFont.DemiBold))
        lay.addSpacing(12)
        self.chips: list[QPushButton] = []
        for act in self.spec.actions:
            b = pill(act.label, "chip", lambda _=False, a=act: self.set_action_label(a.label), small=True)
            b.setCheckable(True)
            self.chips.append(b)
            lay.addWidget(b)
            lay.addSpacing(6)
        lay.addSpacing(4)
        self.lbl_action = label("", 13, "sec", wrap=True)
        lay.addWidget(self.lbl_action)

    def _build_input_card(self, left: QVBoxLayout):
        self.card_input = Card()
        left.addWidget(self.card_input)
        lay = self.card_input.lay
        lay.addWidget(label("Eingabe", 16, weight=QFont.DemiBold))
        lay.addSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.dd_examples = Dropdown([n for n, _ in EXAMPLES[self.KEY]], placeholder="Beispiele")
        self.dd_examples.setMaximumWidth(210)
        self.dd_examples.picked.connect(self.load_example)
        row.addWidget(self.dd_examples)
        self.dd_history = Dropdown([], placeholder="Verlauf")
        self.dd_history.setMaximumWidth(150)
        self.dd_history.picked.connect(self.load_history)
        self.dd_history.setEnabled(False)
        row.addWidget(self.dd_history)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(16)
        self.form = QVBoxLayout()
        self.form.setSpacing(10)
        lay.addLayout(self.form)
        lay.addSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_compute = pill("Rechnen", "primary", self.compute)
        row.addWidget(self.btn_compute)
        self.seg_fmt = Segmented(["Exakt", "Dezimal"], int(self.decimal))
        self.seg_fmt.changed.connect(self.set_format)
        row.addWidget(self.seg_fmt)
        row.addStretch(1)
        lay.addLayout(row)
        self.lbl_err = label("", 13, "red", wrap=True)
        self.lbl_err.hide()
        lay.addSpacing(6)
        lay.addWidget(self.lbl_err)

    def _build_output_card(self, right: QVBoxLayout):
        self.card_out = Card()
        self.card_out.setMinimumHeight(560)
        right.addWidget(self.card_out, 1)
        head = QHBoxLayout()
        head.setSpacing(10)
        TABS = list(TAB_NAMES.values())
        # Gleich breite Segmente nach derselben Regel wie in Lial und ANA.
        self.seg_out = Segmented(TABS, 0, seg_width=max(98, int(max(QFontMetricsF(FONTS.f(13)).horizontalAdvance(t) for t in TABS)) + 32))
        self.seg_out.changed.connect(lambda i: self.stack_out.setCurrentIndex(self.tabs[i]))
        head.addWidget(self.seg_out)
        head.addStretch(1)
        self.card_out.lay.addLayout(head)
        # Status und Export unter den Tabs: die Kopfzeile bleibt wie in Lial und ANA.
        tools = QHBoxLayout()
        self.lbl_status = label("", 11, "ter")
        tools.addWidget(self.lbl_status)
        tools.addStretch(1)
        self.btn_export = pill("Exportieren  ⌄", "secondary", self.open_export_menu, small=True)
        tools.addWidget(self.btn_export)
        self.card_out.lay.addSpacing(10)
        self.card_out.lay.addLayout(tools)
        self.card_out.lay.addSpacing(12)
        self.stack_out = QStackedWidget()
        # Mit Auswahl, nicht pauschal: eine Regel ohne Auswahl vererbt sich auf
        # alle Kinder und nähme den Knöpfen darin ihre Farbe.
        self.stack_out.setObjectName("outstack")
        self.stack_out.setStyleSheet("#outstack { background: transparent; }")
        self.view = ResultView()
        self.plot = PlotPane()
        self.plot.variant_changed.connect(self.set_variant)
        self.plot.browser_requested.connect(self.open_in_browser)
        self.anim = AnimationPane(self)
        self.wolfram = WolframPanel(self._wolfram_run, wolfram_subtitle(self.KEY))
        for w in (self.view, self.plot, self.anim, self.wolfram):
            self.stack_out.addWidget(w)
        self.card_out.lay.addWidget(self.stack_out, 1)

    # -- Felder -----------------------------------------------------------

    def action(self) -> Action:
        try:
            return action_of(self.KEY, self.p.get("action", ""))
        except InputError:
            return self.spec.actions[0]

    def clear_form(self):
        self.inputs = {}
        self.previews = {}
        clear_layout(self.form)

    def build_form(self):
        """Baut die Felder zur gewählten Rechnung auf; kurze Felder stehen nebeneinander."""
        row: QHBoxLayout | None = None
        for fld in self.action().fields:
            if fld.kind == "choice":
                row = None
                self._add_choice(fld)
            elif fld.kind == "preset":
                row = None
                self._add_preset(fld)
            elif fld.w:
                if row is None:
                    row = QHBoxLayout()
                    row.setSpacing(12)
                    self.form.addLayout(row)
                row.addLayout(self._field_box(fld))
                row.addStretch(1)
                row.setStretch(row.count() - 1, 0)
            else:
                row = None
                self.form.addLayout(self._field_box(fld))

    def _field_box(self, fld: Field) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(fld.caption, 13, weight=QFont.DemiBold))
        text = self.p.get(fld.key, "")
        if fld.kind in ("lines", "code"):
            ed = CodeEdit()
            ed.setObjectName("cell")
            ed.setFont(FONTS.f(13, mono=True))
            ed.setPlainText(text)
            ed.setLineWrapMode(QPlainTextEdit.NoWrap if fld.kind == "code" else QPlainTextEdit.WidgetWidth)
            ed.setFixedHeight(int(QFontMetricsF(ed.font()).lineSpacing() * fld.rows) + 18)
            ed.setPlaceholderText(fld.ph)
            ed.textChanged.connect(lambda k=fld.key, e=ed: self.set_param(k, e.toPlainText()))
            ed.submitted.connect(self.compute)
        else:
            ed = entry(text, width=fld.w or None, placeholder=fld.ph)
            ed.setFont(FONTS.f(14, mono=True))
            ed.textChanged.connect(lambda t, k=fld.key: self.set_param(k, t))
            ed.returnPressed.connect(self.compute)
        ed.setAccessibleName(fld.caption)
        self.inputs[fld.key] = ed
        box.addWidget(ed)
        if fld.pv:
            pv = label("", 12, "ter", wrap=True)
            pv.hide()
            self.previews[fld.key] = pv
            box.addWidget(pv)
            self.update_preview(fld.key)
        if fld.note:
            box.addWidget(label(fld.note, 12, "ter", wrap=True))
        return box

    def _add_choice(self, fld: Field):
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(fld.caption, 13, weight=QFont.DemiBold))
        values = [v for v, _ in fld.options]
        current = self.p.get(fld.key, fld.default)
        seg = Segmented([t for _, t in fld.options], values.index(current) if current in values else 0,
                        pad=24)
        seg.changed.connect(lambda i, k=fld.key, vs=values: self.set_param(k, vs[i]))
        if seg.width() > 380:                 # zu breit für die Spalte: Auswahlmenü statt Leiste
            seg.deleteLater()
            names = [t for _, t in fld.options]
            seg = Dropdown(names, names[values.index(current) if current in values else 0])
            seg.picked.connect(lambda t, k=fld.key, vs=values, ns=names: self.set_param(k, vs[ns.index(t)]))
        box.addWidget(seg)
        holder = QHBoxLayout()
        holder.addLayout(box)
        holder.addStretch(1)
        self.form.addLayout(holder)
        self.inputs[fld.key] = seg

    def _add_preset(self, fld: Field):
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(fld.caption, 13, weight=QFont.DemiBold))
        dd = Dropdown([n for n, _ in fld.options], placeholder="Auswählen …")
        dd.picked.connect(lambda name, f=fld: self.apply_preset(f, name))
        box.addWidget(dd)
        holder = QHBoxLayout()
        holder.addLayout(box)
        holder.addStretch(1)
        self.form.addLayout(holder)

    def apply_preset(self, fld: Field, name: str):
        for n, values in fld.options:
            if n == name:
                self.p.update(values)
                self.sync_widgets()
                self.touch()
                return

    def _preview_text(self, fld_key: str) -> tuple[str, bool]:
        text = (self.p.get(fld_key) or "").strip()
        if not text:
            return "", False
        try:
            return "= " + dk.parse(text).to_str("unicode"), False
        except Exception as exc:                # der Kern sagt auf Deutsch, was nicht stimmt
            msg = friendly_error(exc)
            return (msg if len(msg) < 150 else msg[:147] + "…"), True

    def update_preview(self, key: str):
        pv = self.previews.get(key)
        if pv is None:
            return
        text, bad = self._preview_text(key)
        pv.setText(text)
        pv.setProperty("colorKey", "red" if bad else "ter")
        pv.setStyleSheet(f"color: {T['red' if bad else 'ter']}; background: transparent;")
        pv.setVisible(bool(text))

    # -- Zustand ----------------------------------------------------------

    def set_param(self, key: str, value: str):
        if self.p.get(key) == value:
            return
        self.p[key] = value
        self.update_preview(key)
        self.touch()

    def touch(self):
        """Die Eingabe hat sich geändert: Ergebnis und Prüfbericht gelten nicht mehr."""
        if self.result is not None and not self.stale:
            self.stale = True
            self.update_status()
        self.wolfram.invalidate()
        self.anim.refresh()

    def update_status(self, text: str | None = None):
        if text is not None:
            self.lbl_status.setText(text)
        elif self.running:
            self.lbl_status.setText("Rechne …")
        elif self.stale:
            self.lbl_status.setText("Eingabe geändert — neu rechnen")
        else:
            self.lbl_status.setText("")
        key = "amber" if self.stale and not self.running else "ter"
        self.lbl_status.setProperty("colorKey", key)
        self.lbl_status.setStyleSheet(f"color: {T[key]}; background: transparent;")

    def sync_widgets(self):
        """Zeigt den Zustand von self.p in den Widgets (nach Beispiel, Verlauf oder Wechsel der Rechnung)."""
        act = self.action()
        for b, a in zip(self.chips, self.spec.actions):
            b.setChecked(a.key == act.key)
        self.lbl_action.setText(act.desc)
        self.clear_form()
        self.build_form()
        self.seg_fmt.setVisible(act.decimal)
        self.seg_fmt.set_value(int(self.decimal))
        self.set_err("")
        if self.result is None or self.result_p.get("action") != act.key:
            update_tabs(self, True, True, True)
            self.anim.set_scenes(self.anim_scenes())

    def set_action_label(self, name: str):
        for act in self.spec.actions:
            if act.label == name:
                self.p["action"] = act.key
                self.sync_widgets()
                self.touch()
                return

    def set_format(self, index: int):
        self.decimal = bool(index)
        if self.result is not None:
            self.compute()

    def set_variant(self, index: int):
        """Eine andere Zeichnung zur selben Rechnung."""
        self.variant = index
        if self.result is not None:
            self.draw_variant()

    def set_err(self, text: str):
        self.lbl_err.setText(text)
        self.lbl_err.setVisible(bool(text))

    # -- Beispiele und Verlauf --------------------------------------------

    def load_example(self, name: str):
        for n, params in EXAMPLES[self.KEY]:
            if n == name:
                self.p = dict(DEFAULTS[self.KEY])
                self.p.update(params)
                self.variant = 0
                self.sync_widgets()
                self.compute()
                return

    def describe(self) -> str:
        act = self.action()
        for fld in act.fields:
            if fld.kind in ("line", "lines", "code") and fld.key != "code":
                first = (self.result_p.get(fld.key) or "").strip().splitlines()
                if first:
                    text = first[0]
                    return f"{act.label}: {text if len(text) < 38 else text[:36] + '…'}"
        return act.label

    def remember(self):
        text = self.describe()
        self.history = [(t, q) for t, q in self.history if q != self.result_p]
        self.history.insert(0, (text, dict(self.result_p)))
        del self.history[HISTORY_LIMIT:]
        self.dd_history.set_options([f"{i + 1}.  {t}" for i, (t, _) in enumerate(self.history)])
        self.dd_history.setEnabled(True)

    def load_history(self, name: str):
        index = int(name.split(".")[0]) - 1
        self.p = dict(self.history[index][1])
        self.sync_widgets()
        self.compute()

    # -- Rechnen ----------------------------------------------------------

    def params(self) -> dict:
        return dict(self.p)

    def compute(self):
        """Startet die Rechnung im Hintergrund (samt Zeichnung); das Fenster bleibt bedienbar."""
        if self.running:
            self.rerun = True
            return
        self.job_id += 1
        job = self.job_id
        p, dark, variant = self.params(), T["dark"], self.variant
        decimal = self.decimal and self.action().decimal
        self.running = True
        self.btn_compute.setEnabled(False)
        self.btn_compute.setText("Rechne …")
        self.update_status()
        if self.result is None:
            self.view.busy("Rechne …")
        self.start_worker(job, lambda: run_page_job(self.KEY, p, decimal, dark, variant),
                          self._computed, (p, decimal))

    def start_worker(self, job: int, run, handler, extra=()):
        """
        Startet `run` in einem eigenen Faden. Das Ergebnis kommt über ein Signal
        an eine Methode dieser Seite zurück, damit `handler` im Fenster-Faden
        läuft — eine blosse Funktion als Empfänger liefe im Hintergrundfaden.
        """
        thread = QThread(self)
        worker = ComputeWorker(job, run)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._job_finished)
        self._jobs[job] = (thread, worker, handler, extra)
        thread.start()

    def _job_finished(self, job_id: int, outcome):
        entry_ = self._jobs.pop(job_id, None)
        if entry_ is None:
            return
        thread, worker, handler, extra = entry_
        thread.quit()
        thread.wait()
        worker.deleteLater()
        thread.deleteLater()
        handler(job_id, outcome, *extra)

    def _computed(self, job: int, outcome: Outcome, p: dict, decimal: bool):
        self.running = False
        self.btn_compute.setEnabled(True)
        self.btn_compute.setText("Rechnen")
        if outcome.error:
            self.result, self.vm = None, None
            self.stale = False
            self.view.show_error(outcome.error)
            self.plot.show_message("Keine Zeichnung — die Rechnung ist nicht gelungen.")
            self.plot.allow_browser(False)
            self.wolfram_why = ""
            self.anim.set_scenes(self.anim_scenes())
            update_tabs(self, False, False, False)
            self.update_status("")
            show_view(self, 0)
        else:
            self.result, self.vm = outcome.result, outcome.vm
            self.result_p = dict(p)
            self.stale = False
            self.view.show_vm(outcome.vm)
            self._set_plot(outcome)
            self.anim.set_scenes(self.anim_scenes())
            self.wolfram_why = wolfram_support(self.KEY, p, outcome.result)
            update_tabs(self, outcome.figure is not None, self.anim.ready, not self.wolfram_why)
            self.remember()
            self.update_status("")
            self.lbl_status.setText(f"{outcome.seconds:.1f} s" if outcome.seconds >= 0.3 else "")
            if self.stack_out.currentIndex() not in self.tabs:
                show_view(self, 0)
            funken_bei(self.btn_compute)
            if einstellung("anim_auto", False, bool) and self.anim.ready:
                self.anim.render()
        self.wolfram.invalidate()
        self.anim.refresh()
        if self.rerun:
            self.rerun = False
            self.compute()

    def wait(self, ms: int = 60000):
        """Wartet, bis keine Rechnung mehr läuft (für Tests)."""
        end = time.time() + ms / 1000
        while (self.running or self._jobs) and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.005)
        QApplication.processEvents()

    def _set_plot(self, outcome: Outcome):
        names = figure_names(self.KEY, self.result_p)
        self.plot.set_variants(names, min(self.variant, len(names) - 1))
        self.plot.allow_browser(self.result_p.get("action") in ("growth", "maxn"))
        if outcome.figure is not None:
            self.plot.show_figure(outcome.figure)
        else:
            self.plot.show_message(outcome.figure_error or NO_FIGURE)

    def draw_variant(self):
        """Zeichnung neu bauen (Themawechsel, andere Ansicht) — im Hintergrund."""
        if self.result is None:
            return
        self.figure_job_id += 1
        job = self.figure_job_id
        page, p, result = self.KEY, dict(self.result_p), self.result
        dark, variant = T["dark"], self.variant

        def handler(job_id, outcome):
            if job_id != self.figure_job_id or self.result is not result:
                return
            self._set_plot(outcome)

        self.start_worker(job, lambda: run_figure_job(page, p, result, dark, variant), handler)

    # -- Animation --------------------------------------------------------

    def anim_scenes(self) -> dict[str, str]:
        """Die Filme zur gewählten Rechnung: der Rechenweg immer, dazu die Erklärfilme dieser Rechnung."""
        scenes = {"Rechenweg": "rechenweg"}
        try:
            scenes.update(dict(animationen.szenen(self.KEY, self.p)))
        except Exception:
            pass
        return scenes

    def anim_key(self):
        return (self.KEY, tuple(sorted(self.p.items())), id(self.result))

    def _anim_figure(self):
        """Die Figur des Reiters »Zeichnung« für die Animation; None, wenn es keine gibt."""
        try:
            with PLOT_LOCK:
                return make_figure(self.KEY, self.result_p, self.result, T["dark"], 0)
        except Exception:
            return None

    def build_job(self, scene: str, quality: str):
        """Auftrag für den Film `scene` oder ein Satz, warum es nichts zu zeigen gibt."""
        theme = dk_anim.Theme.dark() if T["dark"] else dk_anim.Theme()
        if scene == "rechenweg":
            if self.result is None:
                return "Erst rechnen, dann gibt es einen Rechenweg zum Animieren."
            return dk_anim.job_from_result(self.result, quality=quality, theme=theme,
                                           figure=self._anim_figure())
        try:
            return animationen.auftrag(self.KEY, self.p, scene, quality, theme)
        except (ValueError, InputError) as exc:
            return str(exc)

    # -- Prüfung mit Wolfram|Alpha ----------------------------------------

    def _wolfram_run(self, appid: str):
        """Gibt die Prüfung als Aufgabe zurück; ausgeführt wird sie im Faden."""
        if self.result is None:
            raise ValueError("Erst rechnen — die Prüfung vergleicht das Ergebnis der Rechnung.")
        if self.stale:
            raise ValueError("Die Eingabe hat sich seit der Rechnung geändert. Erst neu rechnen, "
                             "dann prüfen.")
        why = wolfram_support(self.KEY, self.result_p, self.result)
        if why:
            raise ValueError(why)
        page, p, result = self.KEY, dict(self.result_p), self.result
        return lambda: run_wolfram_checks(appid, page, p, result)

    # -- Exportieren ------------------------------------------------------

    def open_export_menu(self):
        menu = QMenu(self)
        menu.setFont(FONTS.f(13))
        menu.addAction("Rechenweg als LaTeX kopieren", self.copy_latex)
        menu.addAction("Rechenweg als Text kopieren", self.copy_text)
        menu.addSeparator()
        menu.addAction("Zeichnung speichern …", self.save_figure)
        menu.addAction("Zeichnung kopieren", self.copy_figure)
        menu.exec(self.btn_export.mapToGlobal(QPoint(0, self.btn_export.height() + 2)))

    def toast(self, text: str, kind: str = "info"):
        self.window_.toasts.show(text, kind)

    def latex_text(self) -> str:
        return self.result.latex() if self.result is not None else ""

    def copy_latex(self):
        if self.result is None:
            self.toast("Erst rechnen.", "bad")
            return
        QGuiApplication.clipboard().setText(self.latex_text())
        self.toast("LaTeX kopiert", "ok")

    def copy_text(self):
        if self.result is None:
            self.toast("Erst rechnen.", "bad")
            return
        QGuiApplication.clipboard().setText(repr(self.result))
        self.toast("Rechenweg als Text kopiert", "ok")

    def save_figure(self):
        figure = self.plot.figure
        if figure is None:
            self.toast("Es gibt keine Zeichnung zu speichern.", "bad")
            return
        try:
            path = save_figure_dialog(self, figure, f"dmatkit-{self.KEY}")
        except Exception as exc:
            self.toast(f"Speichern ging nicht: {exc}", "bad")
            return
        if path:
            self.toast(f"Gespeichert: {Path(path).name}", "ok")

    def copy_figure(self):
        canvas = self.plot.canvas.canvas
        if canvas is None:
            self.toast("Es gibt keine Zeichnung zu kopieren.", "bad")
            return
        QGuiApplication.clipboard().setPixmap(canvas.grab())
        self.toast("Zeichnung kopiert", "ok")

    def open_in_browser(self):
        """Dieselben Kurven mit Plotly, mit Zoom und Beschriftung beim Überfahren."""
        try:
            funcs, n_max, limit = growth_args(self.result_p, self.result)
            figure = dk.plotly_growth(funcs, n_max=n_max, log=True, mark_limit=limit, dark=T["dark"])
            path = Path(tempfile.mkdtemp(prefix="dmatkit-plot-")) / "plot.html"
            figure.write_html(str(path), include_plotlyjs="cdn")
            webbrowser.open(path.as_uri())
        except Exception as exc:
            self.toast(f"Browser-Zeichnung ging nicht: {friendly_error(exc)}", "bad")

    # -- Thema ------------------------------------------------------------

    def restyle(self):
        self.view.restyle()
        self.plot.restyle()
        self.anim.restyle()
        self.wolfram.restyle()
        self.update_status()
        for key in self.previews:
            self.update_preview(key)
        if self.result is not None:
            self.draw_variant()

    def shutdown(self):
        self.anim.shutdown()
        self.wolfram.shutdown()
        for thread, _worker, _h, _e in list(self._jobs.values()):
            thread.quit()
            thread.wait(3000)
        self._jobs.clear()


# ==========================================================================
# Hilfe und Einstellungen
# ==========================================================================

class HelpDialog(QDialog):
    """Kurze Erklärung der Schreibweise."""

    SECTIONS = [
        ("Formeln eingeben", "(A or B) and not C",
         "and, or, not, xor oder ∧ ∨ ¬ ⊕; Implikation mit ->, Äquivalenz mit <->. "
         "Vorrang: not vor and vor xor vor or vor -> vor <->. Variablen sind Buchstaben wie A, B, P, Q."),
        ("Prädikate und Universum", "x % 2 == 0   über   range(1, 10)",
         "Das Prädikat ist ein Python-Ausdruck mit Vergleichen und Rechnen (nie ein beliebiger Code). "
         "Universum: range(1, 10), 1..9, {1, 2, 3}, N, Z. Bei zwei Variablen »x: range(1, 4); y: {1, 2}«."),
        ("Zahlen und Zahlsysteme", "2.10(365)   0.00(10)   FF",
         "Perioden stehen in Klammern. Binärzahlen mit Komma sind erlaubt, Ziffern bis Basis 36 (A bis Z). "
         "Mengen schreibt man {a, b, c}."),
        ("Relationen und Graphen", "[1, 2], [2, 3]   A-B, B-C   A>B",
         "Eine Relation ist eine Menge von Paaren [x, y] oder eine Regel wie x < y. Kanten ungerichteter "
         "Graphen schreibt man A-B, gerichtete A>B; Kanten stehen mit Komma getrennt."),
        ("Code für Schrittzählung", "def f(n): …",
         "Erlaubt ist eine Teilmenge von Python (def, for, while, if, Rechnen, Listen). Eingaben als "
         "Name=Wert, z. B. Liste=[3, 1, 2], Element=2. Strg/Cmd + Enter rechnet auch aus dem Codefeld."),
        ("Exakt oder Dezimal", "1/3 ↔ 0.3333",
         "Gerechnet wird immer exakt. Wo es etwas ändert, zeigt die Seite den Schalter »Dezimal«; "
         "er rundet nur die Anzeige."),
        ("Animation", "Rechenweg, Erklärfilme",
         "Der Reiter »Animation« erscheint, wenn manimgx installiert ist. Er zeigt immer den Rechenweg "
         "als Film und, wo es einen gibt, einen Erklärfilm zur Rechnung."),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Hilfe")
        self.setModal(True)
        self.setFixedWidth(620)
        self.setStyleSheet(parent.styleSheet())
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumHeight(520)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(12)
        lay.addWidget(label("So gibst du etwas ein", 24, weight=QFont.Bold, display=True))
        for title, example, text in self.SECTIONS:
            box = QFrame()
            box.setObjectName("helpbox")
            box.setStyleSheet(f"#helpbox {{ background: {T['fill2']}; border-radius: {ds.RADIUS['md']}px; }}")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(16, 13, 16, 13)
            bl.setSpacing(4)
            row = QHBoxLayout()
            row.addWidget(label(title, 14, weight=QFont.DemiBold))
            row.addStretch(1)
            bl.addLayout(row)
            bl.addWidget(label(example, 13, "blue", mono=True, wrap=True))
            bl.addWidget(label(text, 13, "sec", wrap=True))
            lay.addWidget(box)
        lay.addSpacing(4)
        lay.addWidget(label("Prüfen mit Wolfram|Alpha", 14, weight=QFont.DemiBold))
        lay.addWidget(label("Wo es sich robust vergleichen lässt, prüft die Seite gegen Wolfram|Alpha (Reiter "
                            "»Wolfram«). Das ist freiwillig und braucht eine kostenlose AppID. Ohne Netz bleibt "
                            "die Rechnung selbst unberührt, nur die Gegenprobe meldet, was fehlt.",
                            13, "sec", wrap=True))
        lay.addSpacing(8)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(pill("Verstanden", "primary", self.accept, small=True))
        lay.addLayout(row)


class EinstellungenDialog(QDialog):
    """
    Einstellungen in Abschnitten: Wolfram|Alpha (AppID, Verbindungstest), Darstellung, Rechnen,
    Animation, Effekte. Alles ausser der AppID liegt in QSettings; die AppID in einer Datei im Benutzerordner.
    """

    def __init__(self, parent, fokus: str = ""):
        super().__init__(parent)
        self.win = parent
        self.setWindowTitle("Einstellungen")
        self.setModal(True)
        self.resize(680, 780)
        self.setObjectName("einstellungen")
        # Eigener Hintergrund: sonst zeigt der Dialog das Systemgrau statt der Seitenfarbe.
        self.setStyleSheet(parent.styleSheet() + f"""
            #einstellungen, #einstellungen QScrollArea > QWidget > QWidget {{ background: {T['bg']}; }}
            #einstellungen QLineEdit {{ selection-background-color: {T['blue_soft']};
                                         selection-color: {T['text']}; }}""")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 20)
        lay.setSpacing(10)
        lay.addWidget(label("Einstellungen", 28, weight=QFont.Bold, display=True))

        def abschnitt(titel: str, text: str = ""):
            lay.addSpacing(14)
            lay.addWidget(label(titel, 16, weight=QFont.DemiBold))
            if text:
                lay.addWidget(label(text, 12, "ter", wrap=True))

        def schalter(text: str, an: bool) -> QCheckBox:
            cb = QCheckBox(text)
            cb.setFont(FONTS.f(14))
            cb.setChecked(an)
            lay.addWidget(cb)
            return cb

        # -- Wolfram|Alpha
        abschnitt("Wolfram|Alpha",
                  "Mit einer kostenlosen AppID (developer.wolframalpha.com) prüft dmatkit Rechnungen "
                  "gegen Wolfram. Sie bleibt in deinem Benutzerordner und wird nur für Prüfanfragen verwendet.")
        self.field = QLineEdit(load_appid())
        self.field.setObjectName("cell")
        self.field.setFont(FONTS.f(13, mono=True))
        self.field.setFixedHeight(38)
        self.field.setEchoMode(QLineEdit.Password)
        self.field.setPlaceholderText("z. B. ABCDEF-GHIJKLMNOP")
        lay.addWidget(self.field)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_show = pill("Zeigen", "secondary", self._zeigen, small=True)
        row.addWidget(self.btn_show)
        row.addWidget(pill("Verbindung testen", "secondary", self._testen, small=True))
        row.addWidget(pill("Entfernen", "plain", self._entfernen, small=True))
        row.addWidget(pill("AppID holen", "plain", lambda: webbrowser.open(
            "https://developer.wolframalpha.com/access"), small=True))
        row.addStretch(1)
        lay.addLayout(row)
        self.lbl_test = label("", 12, "sec", wrap=True)
        lay.addWidget(self.lbl_test)
        if os.environ.get("WOLFRAM_APPID", "").strip():
            lay.addWidget(label("Die Umgebungsvariable WOLFRAM_APPID ist gesetzt und hat Vorrang.",
                                12, "ter", wrap=True))

        # -- Darstellung
        abschnitt("Darstellung")
        row = QHBoxLayout()
        row.addWidget(label("Farbschema", 14))
        row.addStretch(1)
        self.seg_theme = Segmented(["Hell", "Dunkel"], int(T["dark"]), seg_width=104)
        row.addWidget(self.seg_theme)
        lay.addLayout(row)

        # -- Rechnen
        abschnitt("Rechnen")
        row = QHBoxLayout()
        row.addWidget(label("Zahlenformat", 14))
        row.addStretch(1)
        self.seg_fmt = Segmented(["Exakt", "Dezimal"], int(einstellung("dezimal", False, bool)), seg_width=104)
        row.addWidget(self.seg_fmt)
        lay.addLayout(row)
        lay.addWidget(label("Gilt für die Rechenseiten (wo es etwas ändert) und die Aufgaben.",
                            12, "ter", wrap=True))

        # -- Animation
        abschnitt("Animation")
        ok, why = manim_state()
        lay.addWidget(label("Animation bereit." if ok else f"{why}", 12, "green" if ok else "amber", wrap=True))
        row = QHBoxLayout()
        row.addWidget(label("Standardqualität", 14))
        row.addStretch(1)
        self.drop_q = Dropdown(list(ANIM_QUALITY), value=einstellung("anim_qualitaet", "Normal"))
        self.drop_q.setFixedWidth(150)
        row.addWidget(self.drop_q)
        lay.addLayout(row)
        self.cb_auto_anim = schalter("Animation nach »Rechnen« gleich rendern",
                                     einstellung("anim_auto", False, bool))
        lay.addWidget(label("Das Rendern läuft im Hintergrund und kostet einige Sekunden "
                            "Rechenzeit je Rechnung.", 12, "ter", wrap=True))

        # -- Effekte
        abschnitt("Effekte")
        self.cb_an = schalter("Partikel-Effekte (Funken, Staub)", PARTIKEL is None or PARTIKEL.an)
        self.cb_ruhig = schalter("Bewegung reduzieren", PARTIKEL is not None and PARTIKEL.ruhig)
        lay.addWidget(label("Startwert für »Bewegung reduzieren« ist die Systemeinstellung "
                            "(macOS: Bedienungshilfen → Anzeige).", 12, "ter", wrap=True))

        lay.addStretch(1)
        lay.addSpacing(10)
        row = QHBoxLayout()
        row.addWidget(pill("Zurücksetzen", "plain", self._zuruecksetzen, small=True))
        row.addStretch(1)
        row.addWidget(pill("Abbrechen", "secondary", self.reject, small=True))
        row.addWidget(pill("Speichern", "primary", self.accept, small=True))
        lay.addLayout(row)
        self.accepted.connect(self._save)
        if fokus == "wolfram":
            self.field.setFocus()

    # -- Wolfram

    def _zeigen(self):
        offen = self.field.echoMode() == QLineEdit.Password
        self.field.setEchoMode(QLineEdit.Normal if offen else QLineEdit.Password)
        self.btn_show.setText("Verbergen" if offen else "Zeigen")

    def _testen(self):
        key = self.field.text().strip()
        if not key:
            self.lbl_test.setText("Bitte zuerst eine AppID eintragen.")
            return
        self.lbl_test.setText("Frage Wolfram|Alpha …")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            steps = network_selftest(key, timeout=15)
            self.lbl_test.setText("\n".join(f"{'✓' if ok else '✕'} {name}: {note}" for name, ok, note in steps))
        except Exception as exc:
            self.lbl_test.setText(f"✕ {exc}")
        finally:
            QApplication.restoreOverrideCursor()

    def _entfernen(self):
        self.field.clear()
        self.lbl_test.setText("Die AppID wird beim Speichern entfernt.")

    # -- Speichern

    def _zuruecksetzen(self):
        einst = QSettings(*SETTINGS)
        for k in ("dezimal", "anim_qualitaet", "anim_auto", "partikel", "ruhig", "dunkel"):
            einst.remove(k)
        self.seg_fmt.set_value(0)
        self.drop_q.set_value("Normal")
        self.cb_auto_anim.setChecked(False)
        self.cb_an.setChecked(True)
        self.seg_theme.set_value(0)
        self.lbl_test.setText("Eingaben auf Standard gesetzt — »Speichern« übernimmt sie.")

    def _save(self):
        einst = QSettings(*SETTINGS)
        key = self.field.text().strip()
        if key != load_appid() and not os.environ.get("WOLFRAM_APPID", "").strip():
            if key:
                save_appid(key)
            else:
                APPID_FILE.unlink(missing_ok=True)
        einst.setValue("dezimal", bool(self.seg_fmt.value))
        einst.setValue("anim_qualitaet", self.drop_q.value)
        einst.setValue("anim_auto", self.cb_auto_anim.isChecked())
        einst.setValue("partikel", self.cb_an.isChecked())
        einst.setValue("ruhig", self.cb_ruhig.isChecked())
        if PARTIKEL is not None:
            PARTIKEL.an, PARTIKEL.ruhig = self.cb_an.isChecked(), self.cb_ruhig.isChecked()
        self.win.apply_settings()
        if bool(self.seg_theme.value) != bool(T["dark"]):
            self.win.set_theme(self.seg_theme.value)


# ==========================================================================
# Hauptfenster
# ==========================================================================

#: Navigation nach Themen: (Gruppe, [(Eintrag, Ziel)]); Ziel = Seitenschlüssel[:Rechnung]
NAV = [
    ("", [("Start", "start")]),
    ("Zahlen & Daten · SW 1", [("Datentypen", "datentypen")]),
    ("Logik · SW 2–4", [("Aussagenlogik", "logik"), ("Prädikatenlogik", "praedikate"),
                        ("Beweiskalkül", "kalkuel")]),
    ("Algorithmen · SW 5–7", [("Algorithmen", "algorithmen"), ("Rekursion", "rekursion"),
                              ("Induktion", "induktion")]),
    ("Zählen · SW 8–9", [("Zählen", "zaehlen"), ("Zählen II", "zaehlkomplex")]),
    ("Strukturen · SW 10–12", [("Relationen", "relationen"), ("Graphen", "graphen"),
                                         ("Spezielle Graphen", "spezialgraphen")]),
    ("Üben", [("Aufgaben", "aufgaben")]),
]
NAV_FLAT = [e for _, entries in NAV for e in entries]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("dmatkit — Diskrete Mathematik mit Rechenweg")
        self.resize(1360, 900)
        self.setMinimumSize(1180, 680)             # Leiste 256 + zwei Spalten
        self._build()
        self.toasts = ToastArea(self.centralWidget())
        global PARTIKEL
        from partikel import PartikelOverlay
        PARTIKEL = PartikelOverlay(self.centralWidget())
        self.apply_settings()
        if einstellung("dunkel", False, bool):
            T.clear()
            T.update(DARK)
            self.seg_theme.set_value(1)
        self.apply_theme()
        self.navigate("Start")

    def apply_settings(self):
        """Die gespeicherten Einstellungen auf das laufende Fenster anwenden."""
        if PARTIKEL is not None:
            PARTIKEL.an = einstellung("partikel", True, bool)
            PARTIKEL.ruhig = einstellung("ruhig", PARTIKEL.ruhig, bool)
        for page in getattr(self, "pages", []):
            page.decimal = einstellung("dezimal", False, bool)
            page.seg_fmt.set_value(int(page.decimal))
        if hasattr(self, "page_aufgaben"):
            self.page_aufgaben.set_decimal(einstellung("dezimal", False, bool))

    # -- Aufbau -----------------------------------------------------------

    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Seitenleiste: nach Themen gruppiert (NAV)
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(256)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(16, 20, 16, 16)
        side.setSpacing(0)
        brand = QHBoxLayout()
        self.brand = label("dmatkit", 24, weight=QFont.Bold, display=True)
        brand.addWidget(self.brand)
        brand.addStretch(1)
        brand.addWidget(pill("Hilfe", "plain", self.show_help, small=True))
        side.addLayout(brand)
        side.addSpacing(12)
        navscroll = QScrollArea()
        navscroll.setWidgetResizable(True)
        navscroll.setFrameShape(QFrame.NoFrame)
        navscroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QWidget()
        host.setObjectName("sidehost")
        navscroll.setWidget(host)
        nl = QVBoxLayout(host)
        nl.setContentsMargins(0, 0, 4, 0)
        nl.setSpacing(2)
        self.nav_buttons: dict[str, QPushButton] = {}
        for group, entries in NAV:
            if group:
                nl.addSpacing(14)
                nl.addWidget(label(group, 12, "ter", weight=QFont.DemiBold))
                nl.addSpacing(4)
            for name, _target in entries:
                b = pill(name, "navitem", lambda _=False, n=name: self.navigate(n), small=True)
                b.setCheckable(True)
                b.setFont(FONTS.f(14))
                self.nav_buttons[name] = b
                nl.addWidget(b)
        nl.addStretch(1)
        side.addWidget(navscroll, 1)
        side.addSpacing(12)
        self.seg_theme = Segmented(["Hell", "Dunkel"], 0, seg_width=104)
        self.seg_theme.changed.connect(self.set_theme)
        side.addWidget(self.seg_theme)
        side.addSpacing(8)
        side.addWidget(pill("Einstellungen", "secondary", self.show_settings, small=True))
        outer.addWidget(self.sidebar)

        self.hairline = QFrame()
        self.hairline.setFixedWidth(1)
        outer.addWidget(self.hairline)

        # Die Seiten im Stapel (je in einer Rolleiste); die Leiste links schaltet um.
        from seiten.aufgaben import AufgabenSeite
        from seiten.start import StartSeite
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.page_start = StartSeite()
        self.page_start.gehe.connect(self.navigate)
        self.pages = [ToolPage(self, k) for k in PAGE_KEYS]
        self.page_aufgaben = AufgabenSeite(self)
        self.stack_pages = [self.page_start, *self.pages, self.page_aufgaben]
        for page in self.stack_pages:
            holder = QScrollArea()
            holder.setObjectName("page")
            holder.setWidgetResizable(True)
            holder.setFrameShape(QFrame.NoFrame)
            holder.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            holder.setWidget(page)
            if page is not self.page_start:
                Atmosphere(page)
            self.stack.addWidget(holder)

    # -- Aussehen ---------------------------------------------------------

    def apply_theme(self):
        ring = ds.RING_FOCUS
        sheet = f"""
        QWidget {{ color: {T['text']}; }}
        QMainWindow, #page, QStackedWidget {{ background: {T['bg']}; }}
        QScrollArea {{ background: transparent; }}
        #reshost {{ background: transparent; }}
        #sidebar, #sidehost {{ background: {T['nav']}; }}
        #card {{ background: {T['card']}; border-radius: {ds.RADIUS['md']}px;
                 border: 1px solid {T['line']}; }}
        #tile {{ background: {T['card']}; border-radius: {ds.RADIUS['md']}px;
                 border: 1px solid {T['line']}; }}
        #tile:hover {{ border: 1px solid {T['text']}; }}
        #tile:focus {{ border: 2px solid {ring}; }}
        #codewell {{ background: {ds.SURFACE_DARK if not T['dark'] else ds.SURFACE_DEEP};
                     color: {ds.ON_DARK}; border-radius: {ds.RADIUS['sm']}px; padding: 8px 12px;
                     border: 1px solid {T['line'] if T['dark'] else ds.SURFACE_DARK}; }}
        QPushButton {{ outline: none; }}
        QPushButton#primary {{ background: {T['blue']}; color: {T['on_blue']};
            border: 2px solid transparent; padding: 0 24px; }}
        QPushButton#primary:hover {{ background: {T['blue_hi']}; }}
        QPushButton#primary:pressed {{ background: {T['blue_hi']}; }}
        QPushButton#primary:focus {{ border: 2px solid {ring}; }}
        QPushButton#primary:disabled {{ background: {T['fill']}; color: {T['ter']}; }}
        QPushButton#secondary, QPushButton#chip {{ background: transparent; color: {T['text']};
            border: 1px solid {T['line2']}; padding: 0 18px; }}
        QPushButton#chip {{ text-align: left; }}
        QPushButton#secondary:hover, QPushButton#chip:hover {{ background: {T['fill']}; }}
        QPushButton#secondary:pressed {{ background: {T['line']}; }}
        QPushButton#secondary:focus, QPushButton#chip:focus {{ border: 2px solid {ring}; }}
        QPushButton#secondary:disabled {{ color: {T['ter']}; border-color: {T['hair']}; }}
        QPushButton#chip:checked {{ background: {T['blue']}; color: {T['on_blue']};
            border: 1px solid {T['blue']}; }}
        QPushButton#navitem {{ background: transparent; color: {T['sec']}; border: 2px solid transparent;
            border-radius: 18px; padding: 0 14px; text-align: left; }}
        QPushButton#navitem:hover {{ background: {T['fill']}; color: {T['text']}; }}
        QPushButton#navitem:focus {{ border: 2px solid {ring}; }}
        QPushButton#navitem:checked {{ background: {T['card']}; color: {T['blue']};
            border: 1px solid {T['line']}; font-weight: 600; }}
        QPushButton#hero {{ background: {ds.INK}; color: {ds.ON_DARK}; border: 2px solid transparent;
            padding: 0 24px; }}
        QPushButton#hero:hover {{ background: {ds.SURFACE_DEEP}; }}
        QPushButton#hero:focus, QPushButton#heroghost:focus {{ border: 2px solid {ds.ON_DARK}; }}
        QPushButton#heroghost {{ background: transparent; color: {ds.ON_DARK};
            border: 1px solid {ds.ON_DARK}; padding: 0 22px; }}
        QPushButton#heroghost:hover {{ background: rgba(255,255,255,0.12); }}
        QPushButton#plain {{ background: transparent; color: {T['blue']};
            border: none; padding: 0 10px; }}
        QPushButton#plain:hover {{ text-decoration: underline; }}
        QPushButton#plain:focus {{ text-decoration: underline; }}
        QPushButton#plain:disabled {{ color: {T['ter']}; }}
        QPushButton#dropdown {{ background: {T['fill']}; color: {T['text']};
            border: 2px solid transparent; border-radius: 18px; padding: 0 14px; text-align: left; }}
        QPushButton#dropdown:hover {{ background: {T['line']}; }}
        QPushButton#dropdown:focus {{ border: 2px solid {ring}; }}
        QPushButton#dropdown:disabled {{ color: {T['ter']}; }}
        QLineEdit#cell, QPlainTextEdit#cell {{ background: {T['entry']}; color: {T['text']};
            border: 1px solid {T['line2']}; border-radius: 8px; padding: 0 8px;
            selection-background-color: {T['blue']}; selection-color: {T['on_blue']}; }}
        QPlainTextEdit#cell {{ padding: 6px 8px; }}
        QLineEdit#cell:focus, QPlainTextEdit#cell:focus {{ border: 2px solid {T['text']}; }}
        QCheckBox {{ spacing: 10px; color: {T['text']}; background: transparent; }}
        QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 9px;
            border: 1px solid {T['line2']}; background: {T['entry']}; }}
        QCheckBox::indicator:checked {{ background: {T['blue']}; border: 1px solid {T['blue']}; }}
        QCheckBox:focus {{ color: {T['blue']}; }}
        QListWidget {{ background: transparent; border: none; outline: none; }}
        QListWidget::item {{ padding: 8px 12px; border-radius: 18px; color: {T['text']}; }}
        QListWidget::item:hover {{ background: {T['fill']}; }}
        QListWidget::item:selected {{ background: {T['blue']}; color: {T['on_blue']}; }}
        QMenu {{ background: {T['card']}; color: {T['text']};
            border: 1px solid {T['line']}; border-radius: {ds.RADIUS['md']}px; padding: 5px; }}
        QMenu::item {{ padding: 6px 22px; border-radius: 8px; }}
        QMenu::item:selected {{ background: {T['blue']}; color: {T['on_blue']}; }}
        QMenu::separator {{ height: 1px; background: {T['hair']}; margin: 4px 8px; }}
        QToolTip {{ background: {T['card']}; color: {T['text']};
            border: 1px solid {T['line']}; padding: 4px 8px; }}
        QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {T['line2']};
            border-radius: 4px; min-height: 40px; }}
        QScrollBar::handle:vertical:hover {{ background: {T['ter']}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
        QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
        QScrollBar::handle:horizontal {{ background: {T['line2']};
            border-radius: 4px; min-width: 40px; }}
        QDialog {{ background: {T['card']}; }}
        QProgressBar#progress {{ background: {T['fill']}; border: none; border-radius: 3px; }}
        QProgressBar#progress::chunk {{ background: {T['blue']}; border-radius: 3px; }}
        """
        self.setStyleSheet(sheet)
        self.hairline.setStyleSheet(f"background: {T['line']};")
        if PARTIKEL is not None:
            PARTIKEL.raise_()
        for atmos in self.findChildren(Atmosphere):
            atmos.restyle()
        for page in getattr(self, "stack_pages", []):
            page.restyle()
        restyle_labels(self)

    # -- Zustandswechsel --------------------------------------------------

    def set_theme(self, index: int):
        QSettings(*SETTINGS).setValue("dunkel", bool(index))
        self.seg_theme.set_value(index)
        T.clear()
        T.update(DARK if index else LIGHT)
        self.apply_theme()
        for widget in self.findChildren(QWidget):
            widget.update()

    def set_stack(self, index: int):
        """Seite im Stapel zeigen; die Leiste markiert den passenden Eintrag."""
        changed = self.stack.currentIndex() != index
        self.stack.setCurrentIndex(index)
        key = ("start", *PAGE_KEYS, "aufgaben")[index]
        for n, b in self.nav_buttons.items():
            b.setChecked(dict(NAV_FLAT)[n].split(":")[0] == key)
        if changed and self.isVisible():
            fade_in(self.stack.currentWidget())
            QTimer.singleShot(30, self._staub)

    def set_page(self, index: int):
        """Rechenseite Nummer `index` (0 = Datentypen) zeigen."""
        self.set_stack(index + 1)

    def navigate(self, name: str):
        """Einen Eintrag der Leiste öffnen (Seite und, falls angegeben, die Rechnung darauf)."""
        target = dict(NAV_FLAT)[name]
        key, _, arg = target.partition(":")
        order = ("start", *PAGE_KEYS, "aufgaben")
        self.set_stack(order.index(key))
        if arg and key in PAGE_KEYS:
            page = self.pages[PAGE_KEYS.index(key)]
            page.p["action"] = arg
            page.sync_widgets()

    def _staub(self):
        """Staub sammelt sich beim Seitenwechsel zur Form: Σ auf dem Hero-Band, sonst ein Pfeil."""
        if PARTIKEL is None:
            return
        if self.stack.currentIndex() == 0:
            PARTIKEL.staub("sigma", self.page_start.form_mitte(), groesse=1.6, hell=True, n=150)
        else:
            top = self.stack.mapTo(self, self.stack.rect().topRight())
            PARTIKEL.staub("pfeil", QPointF(top.x() - 130, top.y() + 64), groesse=0.9, n=90)

    @property
    def page(self) -> ToolPage:
        return self.pages[self.stack.currentIndex() - 1]

    def show_help(self):
        HelpDialog(self).exec()

    def show_settings(self, fokus: str = ""):
        EinstellungenDialog(self, fokus).exec()

    # -- Tastatur ---------------------------------------------------------

    def keyPressEvent(self, event):
        mods = event.modifiers()
        if mods & (Qt.ControlModifier | Qt.MetaModifier):
            if Qt.Key_1 <= event.key() <= Qt.Key_9:
                self.set_page(event.key() - Qt.Key_1)
                return
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) and 1 <= self.stack.currentIndex() <= len(self.pages):
                self.page.compute()
                return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "toasts"):
            self.toasts.reposition()

    def closeEvent(self, event):
        """Hintergrundläufe beenden und temporäre Renderdateien aufräumen."""
        for page in self.pages:
            page.shutdown()
        super().closeEvent(event)


def _prewarm_matplotlib():
    try:
        import matplotlib.pyplot  # noqa: F401
        from matplotlib.backends.backend_qtagg import FigureCanvas  # noqa: F401
        render_mask(r"\frac{a}{b}", 14)         # Mathtext und Schriften einmal laden
    except Exception:
        pass            # fehlt Matplotlib, meldet »Zeichnung« das selbst


def create_app(argv: Sequence[str] | None = None):
    """Legt QApplication, Schriften und Fenster an; gibt (app, window) zurück."""
    global FONTS
    app = QApplication.instance() or QApplication(list(argv if argv is not None else sys.argv))
    app.setApplicationName("dmatkit")
    ds.register_qt_fonts()                      # gleich nach QApplication, vor jeder Schriftwahl
    FONTS = Fonts()
    setup_math_sizes()
    window = MainWindow()
    return app, window


def main():
    app, window = create_app()
    window.show()
    # Matplotlib im Hintergrund vorladen, damit die erste Rechnung nicht stockt.
    threading.Thread(target=_prewarm_matplotlib, daemon=True).start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
