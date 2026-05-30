"""JSON-file backed storage for canonical-flop solutions.

A solution is stored per (canonical_flop, players). Ranges are kept in
*canonical suit space* so they can be remapped onto any isomorphic board.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Dict, List, Optional

_LOCK = threading.Lock()

DATA_PATH = os.environ.get("POKER_DATA_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "solutions.json"))


def _key(canonical_flop: str, players: int) -> str:
    return f"{canonical_flop}|{players}"


def _load() -> Dict[str, dict]:
    if not os.path.exists(DATA_PATH):
        return {}
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: Dict[str, dict]) -> None:
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    tmp = DATA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, DATA_PATH)


def get_solution(canonical_flop: str, players: int) -> Optional[dict]:
    with _LOCK:
        data = _load()
        return data.get(_key(canonical_flop, players))


def upsert_range(canonical_flop: str, players: int, position: str,
                 canonical_range: Dict[str, float]) -> dict:
    """Store/replace one position's range (canonical space)."""
    with _LOCK:
        data = _load()
        k = _key(canonical_flop, players)
        rec = data.get(k) or {"flop": canonical_flop, "players": players, "positions": {}}
        rec["positions"][position] = canonical_range
        data[k] = rec
        _save(data)
        return rec


def delete_position(canonical_flop: str, players: int, position: str) -> None:
    with _LOCK:
        data = _load()
        k = _key(canonical_flop, players)
        rec = data.get(k)
        if rec and position in rec.get("positions", {}):
            del rec["positions"][position]
            if not rec["positions"]:
                del data[k]
            _save(data)


def list_solutions() -> List[dict]:
    with _LOCK:
        data = _load()
        out = []
        for rec in data.values():
            out.append({
                "flop": rec["flop"],
                "players": rec["players"],
                "positions": sorted(rec.get("positions", {}).keys()),
            })
        return sorted(out, key=lambda r: (r["players"], r["flop"]))
