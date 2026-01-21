# album/db.py
import sqlite3
from pathlib import Path


def get_db_path() -> Path:
    data_dir = Path(__file__).resolve().parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "album.sqlite"


def connect():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS photos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT NOT NULL,
        added_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()


def add_photo(conn: sqlite3.Connection, path: str):
    conn.execute("INSERT INTO photos (path) VALUES (?)", (path,))
    conn.commit()


def list_photos(conn: sqlite3.Connection):
    return conn.execute("""
        SELECT id, path, added_at
        FROM photos
        ORDER BY id DESC
    """).fetchall()


def delete_photos(conn: sqlite3.Connection, ids: list[int]):
    if not ids:
        return
    placeholders = ",".join("?" for _ in ids)
    conn.execute(f"DELETE FROM photos WHERE id IN ({placeholders})", ids)
    conn.commit()


def update_photo_path(conn: sqlite3.Connection, photo_id: int, new_path: str):
    conn.execute("UPDATE photos SET path = ? WHERE id = ?", (new_path, photo_id))
    conn.commit()
