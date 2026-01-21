# catalog_search.py
import sqlite3

def search_catalog(conn: sqlite3.Connection, q: str, limit: int = 25):
    q = q.strip()
    if not q:
        return []

    # prioritize: starts-with matches first, then contains
    return conn.execute("""
        SELECT bgg_id, name, yearpublished, rank, bayesaverage, usersrated, thumb_path
        FROM catalog
        WHERE name LIKE ? OR name LIKE ?
        ORDER BY
            CASE WHEN name LIKE ? THEN 0 ELSE 1 END,
            rank IS NULL, rank ASC,
            usersrated DESC
        LIMIT ?
    """, (f"{q}%", f"%{q}%", f"{q}%", limit)).fetchall()
