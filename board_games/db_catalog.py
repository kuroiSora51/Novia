# db_catalog.py
import sqlite3

def init_catalog(conn: sqlite3.Connection):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS catalog (
        bgg_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        yearpublished INTEGER,
        rank INTEGER,
        bayesaverage REAL,
        average REAL,
        usersrated INTEGER,
        is_expansion INTEGER,
        thumb_path TEXT
    )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_name ON catalog(name)")
    conn.commit()
    _ensure_catalog_columns(conn)

def _ensure_catalog_columns(conn: sqlite3.Connection):
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(catalog)").fetchall()]
    if "thumb_path" not in cols:
        conn.execute("ALTER TABLE catalog ADD COLUMN thumb_path TEXT")
        conn.commit()

def catalog_count(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM catalog").fetchone()[0]

def set_catalog_thumb_path(conn, bgg_id: int, thumb_path: str):
    conn.execute("UPDATE catalog SET thumb_path=? WHERE bgg_id=?", (thumb_path, bgg_id))
    conn.commit()
