"""Lightweight tests for poker.core (run: python -m poker.test_core)."""
from . import core


def check(name, cond):
    print(("PASS" if cond else "FAIL") + " " + name)
    if not cond:
        raise SystemExit(1)


def test_normalize():
    check("normalize order", core.normalize_combo("Kh", "Ah") == "AhKh")
    check("normalize pair suit order", core.normalize_combo("7d", "7c") == "7c7d")


def test_class_combos():
    check("pair combos = 6", len(core.class_combos("AA")) == 6)
    check("suited combos = 4", len(core.class_combos("AKs")) == 4)
    check("offsuit combos = 12", len(core.class_combos("AKo")) == 12)


def test_class_label():
    check("top-left is AA", core.class_label(0, 0) == "AA")
    check("AKs upper", core.class_label(0, 1) == "AKs")
    check("AKo lower", core.class_label(1, 0) == "AKo")


def test_iso_roundtrip():
    # Two isomorphic flops must share a canonical key.
    c1, m1 = core.canonicalize_flop(["Ah", "Kd", "7c"])
    c2, m2 = core.canonicalize_flop(["As", "Kh", "7d"])  # same pattern, shifted suits
    check("isomorphic flops same canonical", c1 == c2)

    # Store a range on board1 (canonical space), remap to board2, expect the
    # equivalent combo to map correctly.
    entered = core.parse_range_string("AhKh")          # spade? actually hearts
    canon = core.remap_range(entered, m1)              # -> canonical space
    inv2 = core.invert_map(m2)                          # canon -> board2 suits
    back = core.remap_range(canon, inv2)
    # AhKh on board1: A and K share heart suit (a flush-draw-ish combo). On
    # board2 the equivalent must also be a matching same-suit combo, valid.
    combo = list(back.keys())[0]
    check("remapped combo is 4 chars", len(combo) == 4)
    check("remapped combo suited", combo[1] == combo[3])


def test_range_parse():
    r = core.parse_range_string("AA,KK,AKs:0.5")
    check("pair AA present", core.normalize_combo("Ah", "As") in r)
    check("AKs weighted 0.5", abs(list({k: v for k, v in r.items() if v == 0.5}.values())[0] - 0.5) < 1e-9)

    r2 = core.parse_range_string("TT+")
    labels = {"TT", "JJ", "QQ", "KK", "AA"}
    combos = set()
    for lab in labels:
        combos |= set(core.class_combos(lab))
    check("TT+ expands to 5 pairs", set(r2.keys()) == combos)

    r3 = core.parse_range_string("A2s+")
    check("A2s+ count", len(r3) == 4 * 12)  # A2s..AKs = 12 classes * 4 combos


def test_aggregate():
    rng = core.parse_range_string("AA,KK")
    grid = core.aggregate_grid(rng, ["Ah", "Kd", "7c"])
    # AA cell: Ah is on board so only 3 combos remain, all in range -> freq 1.
    aa = grid[0][0]
    check("AA available reduced by board", aa["available"] == 3)
    check("AA freq 1.0", abs(aa["freq"] - 1.0) < 1e-9)


if __name__ == "__main__":
    test_normalize()
    test_class_combos()
    test_class_label()
    test_iso_roundtrip()
    test_range_parse()
    test_aggregate()
    print("ALL PASS")
