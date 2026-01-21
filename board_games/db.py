# db.py
import sqlite3
from pathlib import Path

def get_db_path() -> Path:
    data_dir = Path(__file__).resolve().parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "app.sqlite"

def connect():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn

def init_db(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS games (
        bgg_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        year TEXT,
        thumb_url TEXT,
        image_url TEXT,
        thumb_path TEXT,
        wins_a INTEGER,
        wins_b INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)
    _ensure_game_columns(conn)
    conn.commit()

def _ensure_game_columns(conn: sqlite3.Connection):
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(games)").fetchall()]
    if "wins_a" not in cols:
        conn.execute("ALTER TABLE games ADD COLUMN wins_a INTEGER")
    if "wins_b" not in cols:
        conn.execute("ALTER TABLE games ADD COLUMN wins_b INTEGER")
    conn.execute("UPDATE games SET wins_a = 0 WHERE wins_a IS NULL")
    conn.execute("UPDATE games SET wins_b = 0 WHERE wins_b IS NULL")

def upsert_game(conn, game: dict):
    conn.execute("""
    INSERT INTO games (bgg_id, name, year, thumb_url, image_url, thumb_path, wins_a, wins_b)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(bgg_id) DO UPDATE SET
        name=excluded.name,
        year=excluded.year,
        thumb_url=excluded.thumb_url,
        image_url=excluded.image_url,
        thumb_path=excluded.thumb_path,
        wins_a=COALESCE(excluded.wins_a, games.wins_a),
        wins_b=COALESCE(excluded.wins_b, games.wins_b)
    """, (
        game["bgg_id"], game["name"], game.get("year"),
        game.get("thumb_url"), game.get("image_url"), game.get("thumb_path"),
        game.get("wins_a"), game.get("wins_b")
    ))
    conn.commit()

def list_games(conn):
    return conn.execute("""
        SELECT bgg_id, name, year, thumb_path, wins_a, wins_b
        FROM games
        ORDER BY name COLLATE NOCASE
    """).fetchall()

def get_game(conn, bgg_id: int):
    return conn.execute("""
        SELECT bgg_id, name, year, thumb_path, image_url, wins_a, wins_b
        FROM games
        WHERE bgg_id = ?
    """, (bgg_id,)).fetchone()

def update_game_wins(conn, bgg_id: int, wins_a: int, wins_b: int):
    conn.execute("""
        UPDATE games
        SET wins_a = ?, wins_b = ?
        WHERE bgg_id = ?
    """, (wins_a, wins_b, bgg_id))
    conn.commit()

def delete_game(conn, bgg_id: int):
    conn.execute("DELETE FROM games WHERE bgg_id = ?", (bgg_id,))
    conn.commit()
