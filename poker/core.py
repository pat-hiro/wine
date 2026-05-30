"""Core poker logic for the Kukuruchi (Pot Fold) range viewer.

This module is intentionally dependency-free (pure stdlib) so it can be unit
tested and reused from the FastAPI layer.

Key concepts
------------
* A **card** is a 2-char string: rank char + suit char, e.g. ``"Ah"``.
* Ranks are ``23456789TJQKA`` (low -> high), suits are ``cdhs``.
* A **combo** is a normalized 4-char string of two cards, higher card first,
  e.g. ``"AhKh"``. Normalization makes the key order-independent.
* Suit **isomorphism**: two flops that are identical up to a relabeling of
  suits share the same strategy. We canonicalize a flop to a single
  representative and remember the suit permutation, so a solution stored once
  covers all 24 suit-variants of that flop pattern.
"""

from __future__ import annotations

from itertools import combinations, permutations
from typing import Dict, List, Tuple

RANKS = "23456789TJQKA"          # index 0..12, low to high
RANK_ORDER = {r: i for i, r in enumerate(RANKS)}
SUITS = "cdhs"
SUIT_ORDER = {s: i for i, s in enumerate(SUITS)}

# Grid display order: high rank first (A, K, Q, ... 2).
GRID_RANKS = RANKS[::-1]


# --------------------------------------------------------------------------- #
# Card / combo helpers
# --------------------------------------------------------------------------- #
def card_key(card: str) -> Tuple[int, int]:
    """Sort key for a card: higher rank first, then suit order."""
    return (-RANK_ORDER[card[0]], SUIT_ORDER[card[1]])


def normalize_combo(a: str, b: str) -> str:
    """Return the canonical 4-char key for a two-card combo."""
    hi, lo = sorted((a, b), key=card_key)
    return hi + lo


def split_combo(combo: str) -> Tuple[str, str]:
    return combo[0:2], combo[2:4]


def full_deck() -> List[str]:
    return [r + s for r in RANKS for s in SUITS]


# --------------------------------------------------------------------------- #
# Hand classes (13x13 grid)
# --------------------------------------------------------------------------- #
def class_label(i: int, j: int) -> str:
    """Label for grid cell (row i, col j) using GRID_RANKS order.

    i == j -> pair (e.g. 'AA'); i < j -> suited; i > j -> offsuit.
    """
    ri, rj = GRID_RANKS[i], GRID_RANKS[j]
    if i == j:
        return ri + rj
    if i < j:  # upper triangle -> suited
        return ri + rj + "s"
    return rj + ri + "o"  # lower triangle -> offsuit (high rank first)


def class_combos(label: str) -> List[str]:
    """All 4-char combos belonging to a hand class label (ignoring board)."""
    combos: List[str] = []
    if len(label) == 2:  # pair, e.g. "AA"
        r = label[0]
        for s1, s2 in combinations(SUITS, 2):
            combos.append(normalize_combo(r + s1, r + s2))
    else:
        r1, r2, kind = label[0], label[1], label[2]
        if kind == "s":
            for s in SUITS:
                combos.append(normalize_combo(r1 + s, r2 + s))
        else:  # offsuit
            for s1 in SUITS:
                for s2 in SUITS:
                    if s1 != s2:
                        combos.append(normalize_combo(r1 + s1, r2 + s2))
    # dedupe while keeping order
    seen = set()
    out = []
    for c in combos:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


# --------------------------------------------------------------------------- #
# Suit isomorphism
# --------------------------------------------------------------------------- #
def _board_repr(cards: Tuple[str, str, str]) -> str:
    """Stable string for a set of board cards (sorted)."""
    return "".join(sorted(cards, key=card_key))


def canonicalize_flop(flop: List[str]) -> Tuple[str, Dict[str, str]]:
    """Return (canonical_flop_str, suit_map).

    ``suit_map`` maps an *entered* suit -> *canonical* suit. Applying it to the
    entered flop yields ``canonical_flop_str``. We pick the lexicographically
    smallest representation over all 24 suit permutations; this is fully
    determined by the suit equality structure + ranks, so isomorphic flops
    collapse to one key.
    """
    best_str = None
    best_map: Dict[str, str] = {}
    for perm in permutations(SUITS):
        smap = {s: perm[i] for i, s in enumerate(SUITS)}
        mapped = tuple(c[0] + smap[c[1]] for c in flop)
        rep = _board_repr(mapped)
        if best_str is None or rep < best_str:
            best_str = rep
            best_map = smap
    return best_str, best_map


def invert_map(m: Dict[str, str]) -> Dict[str, str]:
    return {v: k for k, v in m.items()}


def remap_combo(combo: str, suit_map: Dict[str, str]) -> str:
    a, b = split_combo(combo)
    a2 = a[0] + suit_map[a[1]]
    b2 = b[0] + suit_map[b[1]]
    return normalize_combo(a2, b2)


def remap_range(rng: Dict[str, float], suit_map: Dict[str, str]) -> Dict[str, float]:
    return {remap_combo(c, suit_map): w for c, w in rng.items()}


# --------------------------------------------------------------------------- #
# Range-string parsing (PioSOLVER / GTO Wizard style)
# --------------------------------------------------------------------------- #
def _expand_pairs(lo: str, hi: str) -> List[str]:
    a, b = RANK_ORDER[lo], RANK_ORDER[hi]
    lo_i, hi_i = min(a, b), max(a, b)
    return [RANKS[i] + RANKS[i] for i in range(lo_i, hi_i + 1)]


def parse_range_string(text: str) -> Dict[str, float]:
    """Parse a weighted range string into ``{combo: weight}`` (call freq).

    Supported tokens (comma or whitespace separated), each optionally
    suffixed with ``:weight`` (default 1.0):

    * Explicit combos: ``AhKh``, ``7c7d``
    * Hand classes: ``AA``, ``AKs``, ``AKo``
    * Plus ranges: ``TT+``, ``ATs+``, ``ATo+``, ``A2s+``
    * Dash ranges: ``AKs-ATs`` (same gap class), ``99-66``
    """
    result: Dict[str, float] = {}
    tokens = [t for t in text.replace("\n", ",").replace(" ", ",").split(",") if t.strip()]
    for tok in tokens:
        tok = tok.strip()
        weight = 1.0
        if ":" in tok:
            tok, w = tok.split(":", 1)
            try:
                weight = float(w)
            except ValueError:
                weight = 1.0
        for combo in _expand_token(tok.strip()):
            result[combo] = weight
    return result


def _class_to_combos(label: str) -> List[str]:
    return class_combos(label)


def _expand_token(tok: str) -> List[str]:
    if not tok:
        return []
    # Explicit combo: 4 chars, rank/suit/rank/suit
    if len(tok) == 4 and tok[1] in SUITS and tok[3] in SUITS:
        return [normalize_combo(tok[0:2], tok[2:4])]

    # Plus ranges
    if tok.endswith("+"):
        return _expand_plus(tok[:-1])

    # Dash ranges
    if "-" in tok:
        left, right = tok.split("-", 1)
        return _expand_dash(left, right)

    # Plain class
    return _class_to_combos(tok)


def _expand_plus(base: str) -> List[str]:
    combos: List[str] = []
    if len(base) == 2 and base[0] == base[1]:  # pair "TT+"
        for lab in _expand_pairs(base[0], "A"):
            combos += class_combos(lab)
        return combos
    if len(base) == 3:  # "ATs+" / "ATo+"
        hi, lo, kind = base[0], base[1], base[2]
        hi_i, lo_i = RANK_ORDER[hi], RANK_ORDER[lo]
        for k in range(lo_i, hi_i):  # lo .. hi-1 as the kicker
            combos += class_combos(hi + RANKS[k] + kind)
        return combos
    return class_combos(base)


def _expand_dash(left: str, right: str) -> List[str]:
    combos: List[str] = []
    # pairs "99-66"
    if len(left) == 2 and left[0] == left[1] and len(right) == 2 and right[0] == right[1]:
        for lab in _expand_pairs(right[0], left[0]):
            combos += class_combos(lab)
        return combos
    # "AKs-ATs": same high card and kind, varying kicker
    if len(left) == 3 and len(right) == 3 and left[0] == right[0] and left[2] == right[2]:
        hi, kind = left[0], left[2]
        a, b = RANK_ORDER[left[1]], RANK_ORDER[right[1]]
        for k in range(min(a, b), max(a, b) + 1):
            combos += class_combos(hi + RANKS[k] + kind)
        return combos
    # fallback: just the endpoints
    return class_combos(left) + class_combos(right)


# --------------------------------------------------------------------------- #
# Aggregation to a 13x13 grid for a specific board
# --------------------------------------------------------------------------- #
def board_blocked(board: List[str]) -> set:
    return set(board)


def aggregate_grid(rng: Dict[str, float], board: List[str]) -> List[List[dict]]:
    """Build a 13x13 grid of cells for the given range on the given board.

    Each cell: {label, freq (avg call% over available combos), available,
    in_range}. Board-blocked combos are excluded. Combos absent from ``rng``
    count as fold (weight 0).
    """
    blocked = board_blocked(board)
    grid: List[List[dict]] = []
    for i in range(13):
        row = []
        for j in range(13):
            label = class_label(i, j)
            combos = [c for c in class_combos(label)
                      if split_combo(c)[0] not in blocked and split_combo(c)[1] not in blocked]
            available = len(combos)
            if available == 0:
                row.append({"label": label, "freq": None, "available": 0, "in_range": 0})
                continue
            weights = [rng.get(c, 0.0) for c in combos]
            in_range = sum(1 for w in weights if w > 0)
            freq = sum(weights) / available
            row.append({"label": label, "freq": freq, "available": available, "in_range": in_range})
        grid.append(row)
    return grid


def positions_for(players: int) -> List[str]:
    if players == 2:
        return ["SB", "BB"]
    if players == 3:
        return ["SB", "BB", "BTN"]
    raise ValueError("players must be 2 or 3")
