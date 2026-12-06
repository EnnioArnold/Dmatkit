#!/usr/bin/env python3
"""
Tests für die Themen-Animationen (anim_<thema>.py): Aufträge, Fehlerfälle und
ein echter Render jeder Szene in niedriger Auflösung.
Start: python3 tests/tests_anim_neu.py

Gerendert wird nur, wenn manimgx (oder Manim CE) installiert ist; sonst bleiben
die Render-Tests übersprungen. Jede Szene braucht etwa 1 bis 3 Sekunden.
"""
import os
import sys
import tempfile

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_here, '..', '..'))

from dmatkit.grafik import anim  # noqa: E402
from dmatkit.grafik import (anim_algorithmen as alg, anim_aussagenlogik as al,  # noqa: E402
                            anim_graphen as gra, anim_induktion as ind, anim_kalkuel as kal,
                            anim_praedikate as pra, anim_rekursion as rek, anim_relationen as rel,
                            anim_spezialgraphen as spe, anim_zaehlen as zae)

#: Szenenschlüssel → Auftrag (je Szene mindestens ein Fall, einige mit Sonderfall).
JOBS = {
    "wahrheitstabelle": lambda: al.job_from_wahrheitstabelle("(A or B) and not C"),
    "aequivalenz": lambda: al.job_from_aequivalenz("(~(~P | ~Q) & (P -> Q)) -> P"),
    "quantoren_alle": lambda: pra.job_from_quantoren("forall", range(5, 14), "x < 10"),
    "quantoren_exists": lambda: pra.job_from_quantoren("exists", [3, 5, 8, 9], "x % 2 == 0"),
    "quantoren_alle_wahr": lambda: pra.job_from_quantoren("forall", [2, 4, 6], "x % 2 == 0"),
    "resolution": lambda: kal.job_from_resolution(["A -> B", "B -> C"], "A -> C"),
    "schlussregel": lambda: kal.job_from_schlussregel(["A -> B", "B -> C", "A"], "C"),
    "wachstum": lambda: alg.job_from_wachstum(),
    "o_notation": lambda: alg.job_from_o_notation("3*n**2+10*n", "n**2", C=4, x0=10),
    "aufrufbaum_merge": lambda: rek.job_from_aufrufbaum("mergeSort", [4, 6, 5, 1, 7, 4, 3, 1]),
    "aufrufbaum_kette": lambda: rek.job_from_aufrufbaum("fakultaet", 5),
    "domino": lambda: ind.job_from_domino("1 + 3 + … + (2n − 1) = n²"),
    "induktion_quadrate": lambda: ind.job_from_induktion_quadrate(5),
    "kombinationen": lambda: zae.job_from_kombinationen(5, 3),
    "inklusion": lambda: zae.job_from_inklusion(1000, (2, 3, 5)),
    "inklusion_zwei": lambda: zae.job_from_inklusion(100, (4, 6)),
    "handshake": lambda: gra.job_from_handshake("A-B, B-C, C-A, C-D, D-E"),
    "handshake_gerade": lambda: gra.job_from_handshake("A-B, B-C, C-D, D-A"),
    "isomorphie": lambda: gra.job_from_isomorphie("A-B, B-C, C-D, D-E, E-F, F-A, A-D",
                                                  "1-3, 3-5, 5-2, 2-4, 4-6, 6-1, 1-2"),
    "adjazenzmatrix": lambda: gra.job_from_adjazenzmatrix("A-B, B-C, C-A, C-D, D-E"),
    "verkettung": lambda: rel.job_from_verkettung([(1, "a"), (1, "b"), (2, "b"), (3, "c")],
                                                  [("a", 10), ("b", 10), ("b", 20), ("c", 30), ("d", 40)]),
    "huellen_transitiv": lambda: rel.job_from_huellen([(1, 2), (2, 3), (3, 4)], "transitiv", [1, 2, 3, 4]),
    "huellen_symmetrisch": lambda: rel.job_from_huellen([(1, 2), (2, 3), (3, 3)], "symmetrisch"),
    "huellen_reflexiv": lambda: rel.job_from_huellen([(1, 2), (2, 3), (3, 3)], "reflexiv"),
    "huellen_nichts": lambda: rel.job_from_huellen([(1, 2), (2, 3), (1, 3)], "transitiv"),
    "restklassen": lambda: rel.job_from_restklassen(3),
    "aequivalenzklassen": lambda: rel.job_from_aequivalenzklassen(
        "[1,1],[2,2],[3,3],[4,4],[5,5],[6,6],[1,4],[4,1],[2,5],[5,2],[3,6],[6,3]", [1, 2, 3, 4, 5, 6]),
    "hasse": lambda: rel.job_from_hasse(_teiler(), [1, 2, 3, 4, 6, 8, 12]),
    "hasse_kette": lambda: rel.job_from_hasse([(1, 1), (2, 2), (3, 3), (1, 2), (2, 3), (1, 3)]),
    "matching": lambda: spe.job_from_matching("L1-R1, L1-R2, L2-R2, L2-R3, L3-R1, L3-R3"),
    "matching_hall": lambda: spe.job_from_matching("L1-R1, L2-R1, L3-R1, L3-R2, L2-R2, L4-R3, L4-R4"),
    "matching_seiten": lambda: spe.job_from_matching("L1-R1, L1-R2, L2-R1, L2-R2, L3-R1, L3-R2"),
    "bipartit_ja": lambda: spe.job_from_bipartit("A-B, B-C, C-D, D-A, A-E"),
    "bipartit_nein": lambda: spe.job_from_bipartit("A-B, B-C, C-D, D-E, E-A, A-F"),
    "euler": lambda: spe.job_from_euler("A-B, B-C, C-A, A-D, B-D, C-D",
                                        {"A": (0.5, 1), "B": (0, 0), "C": (1, 0), "D": (0.5, 0.35)}),
    "euler_kreis": lambda: spe.job_from_euler("A-B, B-C, C-D, D-A, A-C"),
    "baum": lambda: spe.job_from_baum("A-B, A-C, C-D, C-E, E-F, B-G", "A"),
    "baum_wurzel_blatt": lambda: spe.job_from_baum("A-B, A-C, C-D", "D"),
}


def _teiler():
    from dmatkit.rechnen import relationen as rl
    return rl.make_relation("istTeilerVon", [1, 2, 3, 4, 6, 8, 12]).relation


def test_every_scene_is_registered():
    for name, make in JOBS.items():
        job = make()
        assert job.scene in anim.SCENE_NAMES and job.scene in anim._BUILDERS, name
        assert job.scene in anim._ERWARTET, name
        assert anim.AnimationJob.from_json(job.to_json()) == job, name


def test_job_values():
    t = al.job_from_wahrheitstabelle("(A or B) and not C").slides[0]
    assert t["kopf"][-1] == "(A ∨ B) ∧ ¬C" and [r[-1] for r in t["zeilen"]].count("1") == 3
    assert al.job_from_aequivalenz("(~(~P | ~Q) & (P -> Q)) -> P").slides[0]["einstufung"] == "Tautologie"
    q = pra.job_from_quantoren("exists", [3, 5, 8], "x % 2 == 0").slides[0]
    assert q["werte"] == [False, False, True]
    assert kal.job_from_resolution(["A -> B", "B -> C"], "A -> C").slides[0]["knoten"][-1]["klausel"] == "□"
    z = zae.job_from_kombinationen(5, 3).slides[0]
    assert (z["anzahl"], z["geordnet"], z["reihenfolgen"], len(z["gruppen"])) == (10, 60, 6, 10)
    i = zae.job_from_inklusion(1000, (2, 3, 5)).slides[0]
    assert i["summe"] == 734          # wie dk.count_divisible(1000, [2, 3, 5])
    r = rek.job_from_aufrufbaum("mergeSort", [4, 6, 5, 1]).slides[0]
    assert r["aufrufe"] == 7 and r["ergebnis"] == "[1, 4, 5, 6]"
    h = gra.job_from_handshake("A-B, B-C, C-A, C-D, D-E").slides[0]
    assert (h["summe"], h["ungerade"]) == (10, ["C", "E"])          # wie gr.handshake(...).value
    i = gra.job_from_isomorphie("A-B, B-C, C-A", "1-2, 2-3, 3-1").slides[0]
    assert sorted(i["f"].values()) == ["1", "2", "3"]
    a = gra.job_from_adjazenzmatrix("A-B, B-C").slides[0]
    assert a["matrix"] == [[0, 1, 0], [1, 0, 1], [0, 1, 0]]
    v = rel.job_from_verkettung([(1, 2), (2, 3)], [(2, 5), (3, 6)]).slides[0]
    assert v["ergebnis"] == [["1", "5"], ["2", "6"]] and v["wege"] == [["1", "2", "5"], ["2", "3", "6"]]
    t = rel.job_from_huellen([(1, 2), (2, 3), (3, 4)], "transitiv").slides[0]
    assert [len(r) for r in t["schritte"]] == [2, 1] and t["huelle"] == 6
    assert t["schritte"][1] == [["1", "4", "2"]] or t["schritte"][1] == [["1", "4", "3"]]
    k = rel.job_from_restklassen(3).slides[0]
    assert [len(c) for c in k["klassen"]] == [3, 2, 2] and k["elemente"][0] == "-3"
    h = rel.job_from_hasse(_teiler(), [1, 2, 3, 4, 6, 8, 12]).slides[0]
    assert (h["minimal"], sorted(h["maximal"], key=int), len(h["kanten"]), len(h["paare"])) == (["1"], ["8", "12"], 8, 15)
    m = spe.job_from_matching("L1-R1, L1-R2, L2-R2, L2-R3, L3-R1, L3-R3").slides[0]
    assert len(m["matching"]) == 3 and m["hall"] is None
    m = spe.job_from_matching("L1-R1, L2-R1, L3-R1, L3-R2, L2-R2, L4-R3, L4-R4").slides[0]
    assert m["matching"] is None and (len(m["hall"]), len(m["nachbarn"])) == (3, 2)
    b = spe.job_from_bipartit("A-B, B-C, C-A").slides[0]
    assert b["konflikt"] is not None and len(b["kreis"]) == 3 and b["schritte"][0] == ["A", 0, None]
    b = spe.job_from_bipartit("A-B, B-C, C-D, D-A").slides[0]
    assert b["konflikt"] is None and sorted(b["L"]) == ["A", "C"]
    e = spe.job_from_euler("A-B, B-C, C-A, A-D, B-D, C-D", {"A": (.5, 1), "B": (0, 0), "C": (1, 0), "D": (.5, .35)}).slides[0]
    assert e["flaechen"] == 4 and len(e["baum"]) == 3 and len(e["zusatz"]) == 3     # |F| = 2 − 4 + 6 (euler_formula)
    t = spe.job_from_baum("A-B, A-C, C-D", "A").slides[0]
    assert t["tiefe"] == {"A": 0, "B": 1, "C": 1, "D": 2} and t["blaetter"] == ["B", "D"] and t["hoehe"] == 2


def test_bad_input_is_rejected():
    bad = [lambda: al.job_from_wahrheitstabelle("A and B and C and D and E"),
           lambda: al.job_from_wahrheitstabelle("A"),
           lambda: pra.job_from_quantoren("immer", [1], "x > 0"),
           lambda: pra.job_from_quantoren("forall", range(30), "x > 0"),
           lambda: kal.job_from_schlussregel(["A"], "B"),
           lambda: alg.job_from_o_notation("n**2", "n", C=1, x0=1),
           lambda: rek.job_from_aufrufbaum("mergeSort", list(range(32))),
           lambda: ind.job_from_domino(anzahl=2),
           lambda: zae.job_from_kombinationen(9, 3),
           lambda: zae.job_from_inklusion(100, (2,)),
           lambda: gra.job_from_handshake("A>B, B>C"),
           lambda: gra.job_from_handshake("A-A, A-B"),
           lambda: gra.job_from_handshake("A-B, B-C, C-D, D-E, E-F, F-G, G-H, H-I"),
           lambda: gra.job_from_isomorphie("A-B, B-C", "1-2, 2-3, 3-1"),
           lambda: gra.job_from_adjazenzmatrix("A-B, A-B"),
           lambda: rel.job_from_verkettung([], [(1, 2)]),
           lambda: rel.job_from_huellen([(1, 2)], "unsinn"),
           lambda: rel.job_from_huellen([(i, i + 1) for i in range(1, 9)], "transitiv"),
           lambda: rel.job_from_restklassen(9),
           lambda: rel.job_from_aequivalenzklassen([(1, 1), (2, 2), (1, 2)]),
           lambda: rel.job_from_hasse([(1, 2), (2, 1)]),
           lambda: spe.job_from_matching("A-B, B-C, C-A"),
           lambda: spe.job_from_matching("L1-R1, L2-R1, L3-R1, L4-R1, L5-R1, L6-R1, L7-R1"),
           lambda: spe.job_from_bipartit("A>B, B>C"),
           lambda: spe.job_from_euler("A-B, C-D"),
           lambda: spe.job_from_euler("A-B, A-C, A-D, A-E, B-C, B-D, B-E, C-D, C-E, D-E"),
           lambda: spe.job_from_euler("A-B, B-C, C-D, D-A, A-C", {"A": (0, 1), "B": (1, 1), "C": (0, 0), "D": (1, 0)}),
           lambda: spe.job_from_baum("A-B, B-C, C-A", "A"),
           lambda: spe.job_from_baum("A-B, B-C", "Z")]
    for make in bad:
        try:
            make()
        except ValueError:
            continue
        raise AssertionError("ValueError erwartet")


def test_render_every_scene():
    ok, why = anim.manim_available()
    if not ok:
        print("übersprungen:", why)
        return
    with tempfile.TemporaryDirectory() as tmp:
        for name, make in JOBS.items():
            mp4 = anim.render(make(), out_dir=os.path.join(tmp, name), timeout=300)
            assert mp4.exists() and mp4.stat().st_size > 20_000, (name, mp4)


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
