import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import claude_client
from .db import DB_PATH, get_conn, init_db, row_to_dict

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = Path(os.environ.get("WINE_UPLOAD_DIR", str(Path(DB_PATH).parent / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

init_db()

app = FastAPI(title="Wine Logger")


app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


EDITABLE_FIELDS = [
    "name",
    "vintage",
    "producer",
    "region",
    "grapes",
    "date_drunk",
    "place",
    "companions",
    "rating",
    "tasting_notes",
    "pairing",
    "overview",
    "investment_note",
]


def _insert_wine(data: dict) -> int:
    cols = [
        "name",
        "vintage",
        "producer",
        "region",
        "grapes",
        "date_drunk",
        "place",
        "companions",
        "rating",
        "tasting_notes",
        "pairing",
        "overview",
        "investment_note",
        "image_path",
        "raw_input",
    ]
    values = [data.get(c) for c in cols]
    placeholders = ",".join(["?"] * len(cols))
    with get_conn() as conn:
        cur = conn.execute(
            f"INSERT INTO wines ({','.join(cols)}) VALUES ({placeholders})", values
        )
        return cur.lastrowid


def _save_upload(upload: UploadFile) -> str:
    suffix = Path(upload.filename or "upload").suffix.lower() or ".jpg"
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        suffix = ".jpg"
    fname = f"{uuid.uuid4().hex}{suffix}"
    dest = UPLOAD_DIR / fname
    with dest.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    return str(dest)


def _image_url(image_path: Optional[str]) -> Optional[str]:
    if not image_path:
        return None
    name = Path(image_path).name
    return f"/uploads/{name}"


def _wine_with_url(row: dict) -> dict:
    row["image_url"] = _image_url(row.get("image_path"))
    return row


@app.post("/api/wines/analyze-label")
async def analyze_label(image: UploadFile = File(...)) -> dict:
    path = _save_upload(image)
    try:
        extracted = claude_client.analyze_label_image(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"label analysis failed: {e}")
    return {"image_path": path, "image_url": _image_url(path), **extracted}


@app.post("/api/wines")
async def create_wine(
    name: str = Form(...),
    vintage: str = Form(""),
    producer: str = Form(""),
    region: str = Form(""),
    grapes: str = Form(""),
    date_drunk: str = Form(""),
    place: str = Form(""),
    companions: str = Form(""),
    rating: Optional[float] = Form(None),
    raw_input: str = Form(""),
    image_path: str = Form(""),
    image: Optional[UploadFile] = File(None),
) -> dict:
    stored_image = image_path or None
    if image is not None and image.filename:
        stored_image = _save_upload(image)

    simple = bool(raw_input and raw_input.strip().startswith("！")) or bool(
        raw_input and raw_input.strip().startswith("!")
    )

    cleaned_raw = raw_input
    if simple:
        cleaned_raw = re.sub(r"^[!！]+\s*", "", raw_input.strip())

    wine_for_ai = {
        "name": name,
        "vintage": vintage,
        "producer": producer,
        "region": region,
        "grapes": grapes,
        "date_drunk": date_drunk,
        "place": place,
        "companions": companions,
        "rating": rating,
        "raw_input": cleaned_raw,
    }

    try:
        analysis = claude_client.generate_wine_analysis(wine_for_ai, simple=simple)
    except Exception as e:
        analysis = {
            "tasting_notes": f"[AI生成エラー: {e}]",
            "pairing": "",
            "overview": "",
            "investment_note": "",
        }

    wine_id = _insert_wine(
        {
            "name": name,
            "vintage": vintage or None,
            "producer": producer or None,
            "region": region or None,
            "grapes": grapes or None,
            "date_drunk": date_drunk or None,
            "place": place or None,
            "companions": companions or None,
            "rating": rating,
            "tasting_notes": analysis["tasting_notes"],
            "pairing": analysis["pairing"],
            "overview": analysis["overview"],
            "investment_note": analysis["investment_note"],
            "image_path": stored_image,
            "raw_input": raw_input or None,
        }
    )
    return await get_wine(wine_id)


@app.get("/api/wines")
def list_wines(
    q: str = Query(""),
    sort: str = Query("date"),
) -> dict:
    order = "date_drunk DESC, id DESC" if sort == "date" else "rating DESC, id DESC"
    sql = f"SELECT * FROM wines"
    params: list = []
    if q:
        sql += " WHERE name LIKE ? OR region LIKE ? OR producer LIKE ? OR date_drunk LIKE ?"
        like = f"%{q}%"
        params = [like, like, like, like]
    sql += f" ORDER BY {order}"
    with get_conn() as conn:
        rows = [row_to_dict(r) for r in conn.execute(sql, params).fetchall()]
    return {"items": [_wine_with_url(r) for r in rows]}


@app.get("/api/wines/stats")
def stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) c FROM wines").fetchone()["c"]
        regions = [
            row_to_dict(r)
            for r in conn.execute(
                "SELECT COALESCE(NULLIF(region,''),'不明') label, COUNT(*) count FROM wines GROUP BY label ORDER BY count DESC LIMIT 20"
            ).fetchall()
        ]
        grapes_rows = conn.execute(
            "SELECT grapes FROM wines WHERE grapes IS NOT NULL AND grapes<>''"
        ).fetchall()
        grape_counts: dict[str, int] = {}
        for r in grapes_rows:
            for g in re.split(r"[,、/／]+", r["grapes"]):
                g = g.strip()
                if g:
                    grape_counts[g] = grape_counts.get(g, 0) + 1
        grapes = [
            {"label": k, "count": v}
            for k, v in sorted(grape_counts.items(), key=lambda x: -x[1])[:20]
        ]
        monthly = [
            row_to_dict(r)
            for r in conn.execute(
                "SELECT substr(date_drunk,1,7) month, COUNT(*) count FROM wines "
                "WHERE date_drunk IS NOT NULL AND date_drunk<>'' "
                "GROUP BY month ORDER BY month"
            ).fetchall()
        ]
        avg_rating = conn.execute(
            "SELECT AVG(rating) a FROM wines WHERE rating IS NOT NULL"
        ).fetchone()["a"]
    return {
        "total": total,
        "avg_rating": round(avg_rating, 2) if avg_rating else None,
        "regions": regions,
        "grapes": grapes,
        "monthly": monthly,
    }


@app.get("/api/wines/{wine_id}")
async def get_wine(wine_id: int) -> dict:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM wines WHERE id=?", (wine_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="not found")
    return _wine_with_url(row_to_dict(row))


@app.put("/api/wines/{wine_id}")
async def update_wine(wine_id: int, payload: dict) -> dict:
    fields = {k: v for k, v in payload.items() if k in EDITABLE_FIELDS}
    if not fields:
        raise HTTPException(status_code=400, detail="no editable fields")
    sets = ", ".join(f"{k}=?" for k in fields)
    values = list(fields.values()) + [wine_id]
    with get_conn() as conn:
        cur = conn.execute(f"UPDATE wines SET {sets} WHERE id=?", values)
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="not found")
    return await get_wine(wine_id)


@app.delete("/api/wines/{wine_id}")
def delete_wine(wine_id: int) -> dict:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM wines WHERE id=?", (wine_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True, "ts": datetime.utcnow().isoformat()}
