import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = os.environ.get("WINE_DB_PATH", "/data/wines.db")

# Fallback to local dev path when /data is not writable
if not Path(DB_PATH).parent.exists() or not os.access(Path(DB_PATH).parent, os.W_OK):
    DB_PATH = str(Path(__file__).resolve().parent.parent / "wines.db")

Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS wines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    vintage TEXT,
    producer TEXT,
    region TEXT,
    grapes TEXT,
    date_drunk TEXT,
    place TEXT,
    companions TEXT,
    rating REAL,
    tasting_notes TEXT,
    pairing TEXT,
    overview TEXT,
    investment_note TEXT,
    image_path TEXT,
    raw_input TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_wines_date ON wines(date_drunk);
CREATE INDEX IF NOT EXISTS idx_wines_rating ON wines(rating);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def row_to_dict(row: sqlite3.Row) -> dict:
    return {k: row[k] for k in row.keys()}
