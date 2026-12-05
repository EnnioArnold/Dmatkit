"""
Thinking-Orb für Qt: Python-Port der Engine aus github.com/Jakubantalik/thinking-orbs (MIT).

Portiert sind drei der neun Zustände: working (Orbits), composing (Band) und
breathing (Ring), jeweils im 64er- und 20er-Preset. Kein Gravity-Effekt.
Die Geometrie ist reine Mathematik über (Größe, Zeit); gezeichnet wird mit QPainter.

Start:
    python3 orb.py   # rendert jeden Zustand und prüft die Frames
"""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

# ── Engine (1:1 nach src/engine/{core,orbits,ribbon,profiles}.ts) ─────────


def _round(x):  # JS Math.round rundet .5 auf, Python rundet zur geraden Zahl
    return math.floor(x + 0.5)


def hash_d(a, b):
    h = math.sin(a * 12.9898 + b * 78.233) * 43758.5453
    return h - math.floor(h)


def fib_dir(i, n):
    y = 1 - 2 * (i + 0.5) / n
    rad = math.sqrt(1 - y * y)
    a = i * math.pi * (3 - math.sqrt(5))
    return rad * math.cos(a), y, rad * math.sin(a)


def make_proj(yaw, tilt, cx, cy):
    st, ct, sy, cyw = math.sin(tilt), math.cos(tilt), math.sin(yaw), math.cos(yaw)

    def proj(x, y, z):
        x1 = x * cyw + z * sy
        z1 = -x * sy + z * cyw
        return cx + x1, cy - (y * ct - z1 * st), y * st + z1 * ct
    return proj


def finalize(dots, r_min):
    """Unsichtbares verwerfen, Radius klemmen, hinten→vorne sortieren."""
    vis = [d for d in dots if d["a"] >= 0.02]
    for d in vis:
        d["r"] = max(r_min, d["r"])
    return sorted(vis, key=lambda d: d["z"])


def frame_orbits(size, t, o):
    cx = cy = size / 2
    big_r = size / 2 * 0.82
    pt = make_proj(t * 0.12, 0.3, cx, cy)
    rs = (size / 300) ** o["rsPow"]
    dots = []
    particles = o["particles"]
    for orb in range(o["orbitN"]):
        h1, h2, h3 = hash_d(orb, 1.7), hash_d(orb, 5.2), hash_d(orb, 8.9)
        ro = big_r * (0.45 + 0.52 * h1)
        th, phi = h1 * 2 * math.pi, math.acos(2 * h2 - 1)
        nx, ny, nz = math.sin(phi) * math.cos(th), math.cos(phi), math.sin(phi) * math.sin(th)
        ux, uy, uz = -ny, nx, 0.0
        ul = max(1e-6, math.hypot(ux, uy))
        ux, uy = ux / ul, uy / ul
        vx, vy, vz = ny * uz - nz * uy, nz * ux - nx * uz, nx * uy - ny * ux
        speed = (0.25 + 0.55 * h3) * (1 if h3 > 0.5 else -1)

        def at(a):
            c, s = math.cos(a), math.sin(a)
            return pt((ux * c + vx * s) * ro, (uy * c + vy * s) * ro, (uz * c + vz * s) * ro)

        for k in range(o["ghostN"]):
            px, py, z = at(k / o["ghostN"] * 2 * math.pi)
            depth = (z / ro + 1) / 2
            dots.append(dict(x=px, y=py, z=z, r=o["ghostR"] * rs, w=0.72,
                             a=o["ghostA"] * (0.4 + 0.6 * depth)))
        for m in range(particles):
            px, py, z = at(t * speed + m / particles * 2 * math.pi + h2 * 6)
            depth = (z / ro + 1) / 2
            dots.append(dict(x=px, y=py, z=z, r=(o["partR"] + o["partRDepth"] * depth) * rs,
                             w=0.3 - 0.22 * depth, a=1.0))
    return finalize(dots, o["rMin"])


def frame_ribbon(size, t, o):
    cx = cy = size / 2
    big_r = size / 2 * 0.78
    spin, cam_tilt = o.get("spin", 1), 0.3
    pt = make_proj(t * 0.1 * spin, cam_tilt, cx, cy)
    rs = (size / 300) ** o["rsPow"]
    wob_mul = o.get("wobMul", 1)
    face_on = bool(o.get("faceOn"))
    dots = []
    for i in range(o["ghostN"]):
        d = fib_dir(i, o["ghostN"])
        px, py, z = pt(d[0] * big_r, d[1] * big_r, d[2] * big_r)
        depth = (z / big_r + 1) / 2
        dots.append(dict(x=px, y=py, z=z, r=0.8 * rs, w=0.78, a=0.1 + 0.22 * depth))

    ya = t * 0.24 * spin
    ta = -cam_tilt if face_on else 0.55 + 0.3 * math.sin(t * 0.18) * spin
    ux, uy, uz = math.cos(ya), 0.0, math.sin(ya)
    vx, vy, vz = -uz * math.sin(ta), math.cos(ta), ux * math.sin(ta)
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    wob_amp = 0.23 * wob_mul
    base_r = big_r / (1 + 0.85 * wob_amp) if face_on else big_r
    lanes = max(1, _round(o["lanes"] * o.get("bandMul", 1)))
    segs = o["segs"]
    mid = (lanes - 1) / 2
    for w in range(lanes):
        lane_off = (w - mid) * 0.075
        edge = abs(w - mid) / max(1, mid)
        for k in range(segs):
            a = k / segs * 2 * math.pi
            wob = (0.16 * math.sin(a * 3 - t * 1.7 + w * 0.22)
                   + 0.07 * math.sin(a * 5 + t * 1.1)) * wob_mul
            radial = 1 + wob if face_on else 1
            off = lane_off if face_on else lane_off + wob
            x = ux * math.cos(a) + vx * math.sin(a) + nx * off
            y = uy * math.cos(a) + vy * math.sin(a) + ny * off
            z = uz * math.cos(a) + vz * math.sin(a) + nz * off
            ln = math.sqrt(x * x + y * y + z * z)
            rr = base_r * radial
            px, py, zr = pt(x / ln * rr, y / ln * rr, z / ln * rr)
            depth = (zr / big_r + 1) / 2
            dots.append(dict(x=px, y=py, z=zr,
                             r=(o["rBase"] + o["rDepth"] * depth) * (1 - 0.25 * edge) * rs,
                             w=0.52 - 0.44 * depth + 0.18 * edge, a=0.4 + 0.6 * depth))
    return finalize(dots, o["rMin"])


# ── Presets (src/presets.ts, src/engine/profiles.ts) ───────────────────────

BASE = {
    "orbits": dict(orbitN=12, ghostN=40, ghostR=0.9, ghostA=0.5, particles=3,
                   partR=1.2, partRDepth=1.6, rsPow=0.6, rMin=0.3),
    "ribbon": dict(lanes=5, segs=88, ghostN=150, rBase=1.1, rDepth=1.7, rsPow=0.6, rMin=0.3),
    "ring": dict(lanes=5, segs=88, ghostN=0, faceOn=1, rBase=1.1, rDepth=1.7, rsPow=0.6, rMin=0.3),
}
PRESETS = {  # (Tempo, Anzahl, Größe, Extras) je Preset 64 / 20
    "orbits": {64: (1.885, 1, 1, {}), 20: (3.9, 0.238, 2.4, {})},
    "ribbon": {64: (2.34, 0.25, 0.85, dict(spin=0, bandMul=3.9, wobMul=1)),
               20: (3.12, 0.051, 1.073, dict(spin=0, bandMul=4.94, wobMul=1))},
    "ring": {64: (3.24, 0.25, 0.956, dict(spin=0, bandMul=3.627, wobMul=0.368)),
             20: (3.78, 0.028, 1.622, dict(spin=0, bandMul=3.968, wobMul=0.565))},
}
ZUSTAENDE = {"working": ("orbits", frame_orbits), "composing": ("ribbon", frame_ribbon),
             "breathing": ("ring", frame_ribbon)}
RADIUS_KEYS = ("rBase", "rDepth", "ghostR", "partR", "partRDepth")


def resolve(zustand, size):
    mode, frame = ZUSTAENDE[zustand]
    speed, count, scale, extra = PRESETS[mode][size]
    o = dict(BASE[mode])
    if count != 1:
        if "lanes" in o:   # 2-D-Gitter: je Seite √count, flache Listen linear
            rt = math.sqrt(count)
            o["lanes"], o["segs"] = max(2, _round(o["lanes"] * rt)), max(2, _round(o["segs"] * rt))
        for k in ("orbitN", "ghostN"):
            if o.get(k):
                o[k] = max(1, _round(o[k] * count))
    for k in RADIUS_KEYS:
        if k in o:
            o[k] *= scale
    o.update(extra)
    return frame, speed, o


class ThinkingOrb(QWidget):
    """Läuft nur, solange das Widget sichtbar ist — der Timer hält sonst die CPU wach."""

    def __init__(self, size: int = 64, zustand: str = "composing", parent=None):
        super().__init__(parent)
        assert size in (64, 20), "nur die zwei getunten Presets 64 und 20"
        self.setFixedSize(size, size)
        self.dark = False
        self.zustand = zustand
        self._t0 = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setInterval(33)  # ~30 fps
        self.timer.timeout.connect(self.update)

    def set_dark(self, dark: bool):
        self.dark = bool(dark)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def paintEvent(self, event):
        frame, speed, opts = resolve(self.zustand, self.width())
        t = (time.monotonic() - self._t0) * speed
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for d in frame(self.width(), t, opts):
            w = min(1.0, max(0.0, d["w"]))
            g = round((1 - w if self.dark else w) * 255)
            p.setBrush(QColor(g, g, g, round(d["a"] * 255)))
            p.drawEllipse(QRectF(d["x"] - d["r"], d["y"] - d["r"], 2 * d["r"], 2 * d["r"]))
        p.end()


def demo():
    """Rendert jeden Zustand in beiden Größen; schlägt fehl, wenn nichts gezeichnet wurde."""
    import os
    import sys
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    for zustand in ZUSTAENDE:
        for size in (64, 20):
            orb = ThinkingOrb(size, zustand)
            # Geometrie liegt im Rahmen und ändert sich mit der Zeit
            f, _, o = resolve(zustand, size)
            a, b = f(size, 1.0, o), f(size, 2.0, o)
            assert a and all(-1 <= d["x"] <= size + 1 for d in a), zustand
            assert [d["x"] for d in a] != [d["x"] for d in b], f"{zustand} steht still"
            print(f"ok — {zustand}/{size}: {len(a)} Punkte")


if __name__ == "__main__":
    demo()
