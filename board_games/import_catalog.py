# import_catalog.py
import csv
import sqlite3
from pathlib import Path

CSV_PATH = Path("boardgames_ranks.csv")  # put the file next to your app, or point to it

def import_catalog(conn: sqlite3.Connection, csv_path: Path):
    conn.execute("DELETE FROM catalog")  # simplest: rebuild each time; later we can do incremental updates
    conn.commit()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = []
        for r in reader:
            rows.append((
                int(r["id"]),
                r["name"],
                int(r["yearpublished"]) if r.get("yearpublished") else None,
                int(r["rank"]) if r.get("rank") else None,
                float(r["bayesaverage"]) if r.get("bayesaverage") else None,
                float(r["average"]) if r.get("average") else None,
                int(r["usersrated"]) if r.get("usersrated") else None,
                int(r["is_expansion"]) if r.get("is_expansion") else 0,
            ))

    conn.executemany("""
    INSERT INTO catalog
      (bgg_id, name, yearpublished, rank, bayesaverage, average, usersrated, is_expansion)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
