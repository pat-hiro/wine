"""FastAPI app: Kukuruchi (Pot Fold) GTO range viewer.

Endpoints
---------
GET  /api/solution?flop=AhKd7c&players=2
        -> per-position 13x13 grids for the entered board (remapped from the
           stored canonical solution). ``exists`` flags which positions have data.
POST /api/solution   {flop, players, position, range}
        -> parse a GTO Wizard range string, canonicalize and store it.
GET  /api/solutions  -> list of stored canonical solutions.
GET  /                -> the single-page web UI.
"""

from __future__ import annotations

import os
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import core, store

app = FastAPI(title="Kukuruchi GTO Viewer")

WEB_DIR = os.path.join(os.path.dirname(__file__), "..", "web")


def parse_flop(flop: str) -> List[str]:
    flop = flop.strip().replace(" ", "").replace(",", "")
    if len(flop) != 6:
        raise HTTPException(400, "flop must be 3 cards, e.g. AhKd7c")
    cards = [flop[0:2], flop[2:4], flop[4:6]]
    for c in cards:
        if c[0] not in core.RANKS or c[1] not in core.SUITS:
            raise HTTPException(400, f"invalid card: {c}")
    if len(set(cards)) != 3:
        raise HTTPException(400, "duplicate cards in flop")
    return cards


@app.get("/api/solution")
def api_get_solution(flop: str, players: int = 2):
    if players not in (2, 3):
        raise HTTPException(400, "players must be 2 or 3")
    board = parse_flop(flop)
    canonical, suit_map = core.canonicalize_flop(board)
    inv = core.invert_map(suit_map)  # canonical suit -> entered suit
    rec = store.get_solution(canonical, players)

    positions = core.positions_for(players)
    out_positions = {}
    for pos in positions:
        canon_range = (rec or {}).get("positions", {}).get(pos)
        exists = canon_range is not None
        if exists:
            entered_range = core.remap_range(canon_range, inv)
        else:
            entered_range = {}
        grid = core.aggregate_grid(entered_range, board)
        total_combos = sum(1 for _ in entered_range if entered_range[_] > 0)
        out_positions[pos] = {
            "exists": exists,
            "grid": grid,
            "combos_in_range": total_combos,
        }

    return {
        "flop": "".join(board),
        "canonical": canonical,
        "players": players,
        "positions": out_positions,
    }


class RangePayload(BaseModel):
    flop: str
    players: int
    position: str
    range: str


@app.post("/api/solution")
def api_post_solution(payload: RangePayload):
    if payload.players not in (2, 3):
        raise HTTPException(400, "players must be 2 or 3")
    valid_positions = core.positions_for(payload.players)
    if payload.position not in valid_positions:
        raise HTTPException(400, f"position must be one of {valid_positions}")
    board = parse_flop(payload.flop)
    canonical, suit_map = core.canonicalize_flop(board)

    entered_range = core.parse_range_string(payload.range)
    if not entered_range:
        raise HTTPException(400, "could not parse any combos from range")
    # Convert entered-board range -> canonical suit space for storage.
    canonical_range = core.remap_range(entered_range, suit_map)
    store.upsert_range(canonical, payload.players, payload.position, canonical_range)
    return {"ok": True, "canonical": canonical, "combos": len(canonical_range)}


@app.delete("/api/solution")
def api_delete_solution(flop: str, players: int, position: str):
    board = parse_flop(flop)
    canonical, _ = core.canonicalize_flop(board)
    store.delete_position(canonical, players, position)
    return {"ok": True}


@app.get("/api/solutions")
def api_list_solutions():
    return store.list_solutions()


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(os.path.join(WEB_DIR, "index.html"))


# Serve static assets (app.js, etc.)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")
