"""
Design-Tokens für App, Zeichnungen und Animationen: EINE Stelle für Farben,
Radien, Abstände und Schriften.

Look angelehnt an eine unabhängige Analyse des Replicate-Designsystems
(getdesign.md): warmes Creme (#f9f7f3), Tinte (#202020), flache Farbblöcke mit
1px-Hairlines, keine Schatten, Pillen für alles Interaktive. Orange #ea2804 ist
der EINZIGE Akzent (CTA, Links, Hervorhebung), nie Fliesstext oder grosse Fläche.
Grün/Blau nur funktional. Code nur in dunklen Code-Wells (#202020).

Schriften liegen in `assets/fonts/` (SIL OFL): Bricolage Grotesque (Display,
Ersatz für rb-freigeist-neue), Geist (UI/Body, Ersatz für basier-square), JetBrains
Mono (Code). Statische TTFs statt variabler: Matplotlib und Typst (manimgx) lesen
von variablen Fonts nur die Standardinstanz, ein Bold wäre dort nicht erreichbar.

Reines Python, kein Qt/Matplotlib/Manim-Import auf Modulebene.
"""

from __future__ import annotations

from pathlib import Path

# --- Rohfarben ---------------------------------------------------------
PRIMARY = "#ea2804"           # Orange: einziger Akzent
PRIMARY_DEEP = "#c01f00"      # Hover/gedrückt, Fehler
HERO_GLOW = "#ff6a3d"         # nur Hero-Band, Glow, Partikel
HERO_PINK = "#f4a8a0"

INK = "#202020"
BODY = "#3a3a3a"
CHARCOAL = "#575757"
MUTE = "#646464"
ASH = "#8d8d8d"
STONE = "#bbbbbb"
ON_DARK = "#fcfcfc"

CANVAS = "#f9f7f3"            # warmes Creme, Seitenhintergrund
SURFACE_BONE = "#f3f0e8"
SURFACE_CARD = "#ffffff"
SURFACE_DARK = "#202020"      # Code-Wells, dunkle Karten
SURFACE_DEEP = "#000000"

HAIRLINE = "rgba(32,32,32,0.12)"        # für Qt-Stylesheets
HAIRLINE_SOLID = "#dfddda"              # dieselbe Hairline deckend auf CANVAS (Matplotlib)
HAIRLINE_STRONG = "#202020"
DIVIDER_DARK = "rgba(255,255,255,0.2)"
DIVIDER_DARK_SOLID = "#4d4d4d"          # deckend auf SURFACE_DARK

BADGE_SUCCESS = "#2b9a66"
RING_FOCUS = "rgba(59,130,246,0.5)"

# Warme Glows nur als Atmosphäre (Hero-Band), nie als Schriftfarbe
ORBS = (HERO_GLOW, HERO_PINK, PRIMARY, SURFACE_BONE)

# --- Radien, Abstände (px) ---------------------------------------------
RADIUS = dict(xs=4, sm=6, md=10, lg=16, full=9999)     # md = Karten, full = Pillen
SPACE = dict(xxs=2, xs=4, sm=8, md=12, base=16, lg=24, xl=32, xxl=48, section=96)

# --- Schriften: Kandidaten in Reihenfolge, danach Fallback --------------
FONT_DISPLAY = ["Bricolage Grotesque", "Helvetica Neue", "Helvetica", "Arial",
                "DejaVu Sans"]
FONT_UI = ["Geist", "Helvetica Neue", "Helvetica", "Arial", ".AppleSystemUIFont",
           "Segoe UI", "DejaVu Sans"]
FONT_MONO = ["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "DejaVu Sans Mono"]
DISPLAY_WEIGHT = 700
UI_WEIGHTS = (400, 600)        # nie 500
DISPLAY_SPACING = 97           # Prozent; negatives Tracking
UI_SPACING = 100

# Typo-Skala: Rolle -> (Schrift, Grösse px, Gewicht, Zeilenhöhe, Tracking em)
TYPE = {
    "display-xxl": ("display", 96, 700, 1.0, -0.03),
    "display-xl": ("display", 72, 700, 1.0, -0.03),
    "display-lg": ("display", 56, 700, 1.0, -0.02),
    "display-md": ("display", 40, 700, 1.05, -0.02),
    "display-sm": ("display", 32, 700, 1.1, -0.01),
    "title-lg": ("ui", 24, 600, 1.25, -0.01),
    "title-md": ("ui", 20, 600, 1.3, 0.0),
    "title-sm": ("ui", 16, 600, 1.4, 0.0),
    "body-lg": ("ui", 18, 400, 1.55, 0.0),
    "body": ("ui", 16, 400, 1.5, 0.0),
    "body-sm": ("ui", 14, 400, 1.5, 0.0),
    "label": ("ui", 14, 600, 1.2, 0.0),
    "code": ("mono", 14, 400, 1.5, 0.0),
    "caption": ("ui", 12, 400, 1.4, 0.01),
}

# --- App-Paletten (Schlüssel wie bisher in dmatkit_qt.T) ----------------
# blue* heisst aus Alt-Zeiten so: es ist der Akzent (jetzt Orange).
APP_LIGHT = dict(
    bg=CANVAS, nav=CANVAS, card=SURFACE_CARD, text=INK, sec=BODY, ter=MUTE,
    line=HAIRLINE_SOLID, hair=HAIRLINE_SOLID, fill=SURFACE_BONE, fill2=CANVAS,
    seg=SURFACE_CARD, blue=PRIMARY, blue_hi=PRIMARY_DEEP, blue_soft=SURFACE_BONE,
    on_blue=ON_DARK, green=BADGE_SUCCESS, green_soft="#e3f1ea", red=PRIMARY_DEEP,
    red_soft="#fbe3dc", amber="#8a5a00", amber_soft="#f6ecd6", flash="#fbe0d6",
    entry=SURFACE_CARD, line2=STONE, hi_soft="#fbe6df", scroll=STONE, shadow=0, dark=False)

# Dunkel: Seite surface-deep, Karten surface-dark, Text on-dark, Linien divider-dark.
APP_DARK = dict(
    bg=SURFACE_DEEP, nav=SURFACE_DEEP, card=SURFACE_DARK, text=ON_DARK, sec=STONE,
    ter=ASH, line=DIVIDER_DARK_SOLID, hair="#333333", fill="#2a2a2a", fill2="#111111",
    seg="#2a2a2a", blue=PRIMARY, blue_hi=HERO_GLOW, blue_soft="#2a2a2a",
    on_blue=ON_DARK, green="#3dbf85", green_soft="#0f2a1e", red=HERO_GLOW,
    red_soft="#3a1a12", amber="#e0a93b", amber_soft="#33280f", flash="#3a2016",
    entry="#111111", line2=CHARCOAL, hi_soft="#3a2016", scroll=CHARCOAL, shadow=0, dark=True)

# --- Zeichnungen (Matplotlib/Plotly) -----------------------------------
# Farbregel: Orange = das Hervorgehobene (Ergebnis, Bild, gesuchter Wert), Tinte =
# das Übrige, Charcoal = das Original, Ash gestrichelt = Hilfslinien. Wahr/falsch
# tragen Bedeutung und darum Grün/Rot-Orange (nur dort, nie als Akzent).
PLOT_BG = CANVAS
PLOT_INK = INK
PLOT_ACCENT = PRIMARY
PLOT_ORIGINAL = CHARCOAL
PLOT_MUTED = ASH
PLOT_GRID = HAIRLINE_SOLID
PLOT_COLORS = [INK, PRIMARY, ASH, CHARCOAL, HERO_GLOW, STONE]     # Reihen, Orange an Stelle 2

# fg Text/Linien, muted Beschriftung (MUTE hat auf Creme 5.6:1), ash Hilfslinien,
# accent Hervorhebung, red/good Bedeutung, tint Hervorhebungsfläche, soft neutrale Fläche.
PLOT_LIGHT = dict(
    dark=False, bg=PLOT_BG, fg=INK, muted=MUTE, ash=ASH, grid=HAIRLINE_SOLID, accent=PRIMARY,
    red=PRIMARY_DEEP, soft=SURFACE_BONE, tint="#fbe3dc", good=BADGE_SUCCESS, on_color=ON_DARK,
    series=PLOT_COLORS)
PLOT_DARK = dict(
    dark=True, bg=SURFACE_DARK, fg=ON_DARK, muted=STONE, ash=ASH, grid="#333333", accent=HERO_GLOW,
    red=HERO_GLOW, soft="#2a2a2a", tint="#3a2016", good="#3dbf85", on_color=SURFACE_DARK,
    series=[ON_DARK, HERO_GLOW, ASH, HERO_PINK, STONE, CHARCOAL])

# --- Animationen (Manim) -----------------------------------------------
# Standard Creme: dieselbe Fläche wie App und Zeichnungen, Tinte 15:1, Orange 4:1.
# Schlüssel = Felder von anim.Theme. bad ist Bedeutung (falsch), kein zweiter Akzent.
ANIM = dict(background=CANVAS, text=INK, muted=MUTE, accent=PRIMARY, highlight=HERO_PINK,
            good=BADGE_SUCCESS, bad=PRIMARY_DEEP, soft=HAIRLINE_SOLID)
ANIM_DARK = dict(background=SURFACE_DEEP, text=ON_DARK, muted=ASH, accent=HERO_GLOW,
                 highlight="#3a2016", good="#3dbf85", bad=HERO_GLOW, soft=DIVIDER_DARK_SOLID)
ANIM_LIGHT = ANIM

# --- Alt-Namen (der alte ElevenLabs-Stand; die App stellt auf die neuen um) ----
# shortcut: nur Brücke, damit app/dmatkit_qt.py bis zur Umstellung läuft; danach löschen.
SUCCESS, ERROR = BADGE_SUCCESS, PRIMARY_DEEP
MUTED, MUTED_SOFT = MUTE, ASH
MINT, PEACH, LAVENDER, SKY, ROSE = HERO_GLOW, HERO_PINK, SURFACE_BONE, HERO_PINK, HERO_GLOW
R_CARD, R_INPUT, R_PILL = RADIUS["lg"], RADIUS["sm"], 20      # Qt kennt kein 9999px
SHADOW_HOVER = (0, 0, 0, 0)                                    # flach: keine Schatten
T_FAST, T_PAGE = 150, 220
UI_FONTS, DISPLAY_FONTS, MONO_FONTS = FONT_UI, FONT_DISPLAY, FONT_MONO
LETTER_SPACING = 0.0

# --- Mitgelieferte Schriften --------------------------------------------
FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"


def font_files() -> list[Path]:
    """Die mitgelieferten TTF-Dateien (Bricolage Grotesque, Geist, JetBrains Mono)."""
    return sorted(FONT_DIR.glob("*.ttf"))


def register_mpl_fonts() -> bool:
    """Mitgelieferte Schriften bei Matplotlib anmelden (idempotent); True, wenn Geist bereitsteht."""
    try:
        import matplotlib.font_manager as fm
        have = {f.fname for f in fm.fontManager.ttflist}
        for path in font_files():
            if str(path) not in have:
                fm.fontManager.addfont(str(path))
        return any(f.name == "Geist" for f in fm.fontManager.ttflist)
    except Exception:
        return False


def register_qt_fonts() -> list[str]:
    """Mitgelieferte Schriften bei Qt anmelden (nach QApplication); gibt die Familien zurück."""
    from PySide6.QtGui import QFontDatabase
    families: list[str] = []
    for path in font_files():
        fid = QFontDatabase.addApplicationFont(str(path))
        if fid >= 0:
            families += QFontDatabase.applicationFontFamilies(fid)
    return sorted(set(families))
