#!/usr/bin/env python3
"""Tests für app/orb.py: alle Zustände rendern, Presets stimmen mit dem Original-Spec."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import orb

orb.demo()
f, speed, o = orb.resolve("composing", 64)
assert speed == 2.34 and o["lanes"] == 3   # round(2.5) wie JS Math.round
assert o["ghostN"] == 38 and o["segs"] == 44 and o["bandMul"] == 3.9
print("tests_orb: alle ok")
