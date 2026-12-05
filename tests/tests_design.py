#!/usr/bin/env python3
"""
Tests für design.py: Replicate-Tokens, mitgelieferte Schriften, Paletten der App.
Start: python3 tests/tests_design.py
"""
import os
import sys

os.environ.setdefault("MPLBACKEND", "Agg")
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(_here)))   # Elternordner des Pakets dmatkit

from dmatkit import design as D  # noqa: E402

KEYS = {"bg", "nav", "card", "text", "sec", "ter", "line", "hair", "fill", "fill2", "seg",
        "blue", "blue_hi", "blue_soft", "on_blue", "green", "green_soft", "red", "red_soft",
        "amber", "amber_soft", "flash", "entry", "line2", "hi_soft", "scroll", "shadow", "dark"}


def test_tokens():
    assert D.PRIMARY == "#ea2804" and D.CANVAS == "#f9f7f3" and D.INK == "#202020"
    assert D.RADIUS["md"] == 10 and D.RADIUS["full"] == 9999
    assert sorted(D.SPACE.values()) == [2, 4, 8, 12, 16, 24, 32, 48, 96]
    assert D.TYPE["display-xxl"][0] == "display" and D.TYPE["caption"][0] == "ui"
    assert 500 not in D.UI_WEIGHTS


def test_app_palettes_keep_keys():
    assert set(D.APP_LIGHT) == KEYS and set(D.APP_DARK) == KEYS   # dmatkit_qt.T liest diese Schlüssel
    assert D.APP_LIGHT["blue"] == D.PRIMARY and D.APP_DARK["bg"] == D.SURFACE_DEEP


def test_one_accent():
    """Orange ist der einzige Akzent in Zeichnungen und Animationen."""
    assert D.PLOT_ACCENT == D.ANIM["accent"] == D.PRIMARY
    assert D.PLOT_ORIGINAL == D.CHARCOAL


def test_plot_and_anim_themes():
    """Zeichnungen und Animationen lesen dieselben Tokens; Dunkel hat dieselben Schlüssel."""
    assert set(D.PLOT_LIGHT) == set(D.PLOT_DARK)
    assert D.PLOT_LIGHT["bg"] == D.CANVAS and D.PLOT_LIGHT["accent"] == D.PRIMARY
    from dmatkit.grafik import anim
    assert set(D.ANIM) == set(D.ANIM_DARK) == set(anim.Theme.__dataclass_fields__)
    assert anim.Theme().accent == D.PRIMARY and anim.Theme.dark().background == D.SURFACE_DEEP


def test_legacy_names_for_app():
    """Die App (bis zur Umstellung) liest diese Alt-Namen."""
    for name in ("R_CARD", "R_INPUT", "T_PAGE", "SHADOW_HOVER", "UI_FONTS", "DISPLAY_FONTS",
                 "MONO_FONTS", "LETTER_SPACING", "MINT", "PEACH", "LAVENDER", "SKY", "ROSE"):
        assert hasattr(D, name), name
    assert D.SHADOW_HOVER[3] == 0                                    # flach: kein Schatten


def test_fonts_bundled():
    names = {p.name for p in D.font_files()}
    assert {"Geist-Regular.ttf", "Geist-SemiBold.ttf", "BricolageGrotesque-Bold.ttf",
            "JetBrainsMono-Regular.ttf"} <= names
    for lic in ("OFL-Geist.txt", "OFL-BricolageGrotesque.txt", "OFL-JetBrainsMono.txt"):
        assert (D.FONT_DIR / lic).is_file()


def test_mpl_fonts():
    import matplotlib.font_manager as fm
    assert D.register_mpl_fonts() and D.register_mpl_fonts()          # idempotent
    have = {f.name for f in fm.fontManager.ttflist}
    assert {"Geist", "Bricolage Grotesque", "JetBrains Mono"} <= have
    from dmatkit.grafik import plots
    assert plots._fonts()[0] == "Geist" and plots._fonts()[-1] == "DejaVu Sans"   # Rückfall für ¬ ∧ ∨ ⊕
    assert plots._display()[0] == "Bricolage Grotesque"


def test_qt_fonts():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    fams = D.register_qt_fonts()
    assert {"Geist", "Bricolage Grotesque", "JetBrains Mono"} <= set(fams), fams


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                import traceback
                fails += 1
                print("FAIL", name, repr(e))
                traceback.print_exc()
    print("alle Tests bestanden" if not fails else f"{fails} Test(s) fehlgeschlagen")
    sys.exit(1 if fails else 0)
