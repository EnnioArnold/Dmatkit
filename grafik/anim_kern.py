#!/usr/bin/env python3
"""
Gemeinsame Grundlage der Themen-Animationen (didaktischer 3Blue1Brown-Stil im
Creme/Orange-Look): stetige Bewegung, mitgehende Objekte, eine kurze
Erklärzeile unten, der Titel oben links.

Farbcode: Original Tinte/Ash, Hervorhebung und Ergebnis Orange, Hilfslinien
Ash gestrichelt, Hairlines für Rahmen. Alles flach, keine Schatten.
`bauen()` liefert die Grundklasse erst beim Rendern, damit das Modul ohne
Engine importierbar bleibt.

Jede Themen-Datei (anim_<thema>.py) bietet `build_scenes()` (Szenenklassen,
im Kindprozess gebaut) und `job_from_<szene>()` (Auftrag für die App). Die
Daten der Szene stehen als ein dict in `job.slides[0]`.
"""

from __future__ import annotations

import dataclasses
import importlib
import os
import re

from .. import design as D
from .anim import AnimationJob, Theme, engine

_TIEF = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")
_HOCH = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")

#: Orange als einziger Akzent; fehlt der Token (alte design.py), gilt der Wert der Vorlage.
ORANGE = getattr(D, "PRIMARY", "#ea2804")


def tief(text: str) -> str:
    """»A_1« → »A₁« (Text kann keine Indizes setzen)."""
    return re.sub(r"_\{?([0-9+-]+)\}?", lambda m: m.group(1).translate(_TIEF), text)


def hoch(text: str) -> str:
    """»n^2« → »n²«."""
    return re.sub(r"\^\{?([0-9+\-n]+)\}?", lambda m: m.group(1).translate(_HOCH), text)


def theme_neu(theme: Theme | None = None) -> Theme:
    """Standard-Theme der Animationen: der Akzent ist Orange (nicht die Tinte)."""
    t = theme or Theme()
    if t.accent.lower() == t.text.lower():
        t = dataclasses.replace(t, accent=ORANGE)
    return t


def auftrag(szene: str, daten: dict, titel: str, theme: Theme | None = None,
            quality: str = "low") -> AnimationJob:
    """Packt die Daten einer Szene in einen Auftrag (ein dict in `slides`)."""
    return AnimationJob(slides=[daten], title=titel, scene=szene, theme=theme_neu(theme),
                        quality=quality)


def _schrift():
    """(Text-Schrift, Titel-Schrift, Ordner) – Geist/Bricolage aus assets/fonts, sonst Systemschrift."""
    ordner = getattr(D, "FONT_DIR", None)
    if ordner is not None and os.path.isdir(str(ordner)) and engine() == "manimgx":
        return "Geist", "Bricolage Grotesque", str(ordner)
    from .anim import _pick_font
    f = _pick_font() or "Noto Sans"
    return f, f, None


def bauen():
    """Grundklasse `Basis` (Szene mit Titel, Erklärzeile, Hilfsmobjekten) erst beim Rendern bauen."""
    import numpy as np
    mod = importlib.import_module(engine())
    g = lambda *names: tuple(getattr(mod, n) for n in names)        # noqa: E731
    Scene, VGroup, FadeIn, FadeOut, FadeTransform, Write, RoundedRectangle, Rectangle, DOWN, UP, LEFT = g(
        "Scene", "VGroup", "FadeIn", "FadeOut", "FadeTransform", "Write", "RoundedRectangle",
        "Rectangle", "DOWN", "UP", "LEFT")
    font, kopf_font, ordner = _schrift()

    def Text(*a, display=False, **kw):
        kw.setdefault("font", kopf_font if display else font)
        if ordner:
            kw.setdefault("font_paths", [ordner])
        if display and ordner:
            kw.setdefault("weight", "BOLD")
        return mod.Text(*a, **kw)

    class Basis(Scene):
        """Titel oben links, eine Erklärzeile unten, ruhige Zeitkurve."""

        def setup(self):
            self.job = AnimationJob.from_json(os.environ["DMATKIT_JOB"])
            self.th = self.job.theme
            self.d = self.job.slides[0]
            self.camera.background_color = self.th.background
            self._erkl = None
            self._kopf = None

        def play(self, *a, **kw):
            kw.setdefault("rate_func", mod.ease_in_out_sine)
            return super().play(*a, **kw)

        # -- Text ----------------------------------------------------------
        def txt(self, s, size=30, farbe=None, **kw):
            return Text(s, font_size=size, color=farbe or self.th.text, **kw)

        def kopf(self, text, sub=""):
            gr = VGroup(Text(text, font_size=34, color=self.th.text, display=True))
            if sub:
                gr.add(Text(sub, font_size=26, color=self.th.muted))
            gr.arrange(DOWN, buff=0.14, aligned_edge=LEFT).to_corner(UP + LEFT, buff=0.5)
            self.play(Write(gr), run_time=1.0)
            self._kopf = gr
            return gr

        def erklaere(self, text, run_time=0.7):
            """Eine Zeile unten; die vorige geht in die neue über."""
            neu = Text(text, font_size=25, color=self.th.text)
            if neu.width > 12.6:
                neu.scale(12.6 / neu.width)
            neu.to_edge(DOWN, buff=0.4)
            if self._erkl is None:
                self.play(FadeIn(neu, shift=UP * 0.15), run_time=run_time)
            else:
                self.play(FadeTransform(self._erkl, neu), run_time=run_time)
            self._erkl = neu
            return neu

        # -- Formen --------------------------------------------------------
        def pille(self, s, size=26, farbe=None, fuell=None, rand=None, innen=0.3):
            """Beschriftete Pille: Hairline-Rand, optional gefüllt (dann Text in Creme)."""
            t = self.txt(s, size, farbe or (self.th.background if fuell else self.th.text))
            h = t.height + 2 * innen * 0.8
            box = RoundedRectangle(corner_radius=h / 2, width=t.width + 2 * innen + h * 0.4, height=h,
                                   stroke_color=rand or fuell or self.th.soft, stroke_width=2.5,
                                   fill_color=fuell or self.th.background, fill_opacity=1 if fuell else 0)
            t.move_to(box)
            return VGroup(box, t)

        def karte(self, breite, hoehe, rand=None, fuell=None, deckkraft=1.0, radius=0.18, strich=2.5):
            return RoundedRectangle(corner_radius=min(radius, hoehe / 2, breite / 2), width=breite,
                                    height=hoehe, stroke_color=rand or self.th.soft, stroke_width=strich,
                                    fill_color=fuell or self.th.background,
                                    fill_opacity=deckkraft if fuell else 0)

        def zelle(self, s, w=0.8, h=0.6, size=26, farbe=None, fuell=None, rand=None):
            """Tabellenzelle: Rechteck mit Hairline und zentriertem Text."""
            box = Rectangle(width=w, height=h, stroke_color=rand or self.th.soft, stroke_width=2,
                            fill_color=fuell or self.th.background, fill_opacity=1 if fuell else 0)
            t = self.txt(s, size, farbe)
            return VGroup(box, t.move_to(box))

        def gestrichelt(self, a, b, farbe=None, breite=3):
            return mod.DashedLine(a, b, color=farbe or self.th.muted, stroke_width=breite)

        def warte(self, s=1.0):
            self.wait(s)

        def ende(self):
            self.wait(2.2)

    Basis.Text = staticmethod(Text)
    Basis.mod = mod
    Basis.np = np
    return Basis
