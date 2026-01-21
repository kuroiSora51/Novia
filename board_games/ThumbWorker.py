# ThumbWorker.py
import sqlite3
from pathlib import Path
from PySide6.QtCore import Signal, QObject

from board_games.bgg import get_thumb_from_page, cache_image
from board_games.db_catalog import set_catalog_thumb_path


# -----------------------
# Paths
# -----------------------
def data_dir() -> Path:
    p = Path(__file__).resolve().parent / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p

def catalog_thumbs_dir() -> Path:
    p = data_dir() / "catalog_thumbs"
    p.mkdir(parents=True, exist_ok=True)
    return p



class ThumbWorker(QObject):
    thumb_ready = Signal(int, str)   # bgg_id, local_path
    status = Signal(str)
    done = Signal()

    def __init__(self, db_path: Path, ids: list[int]):
        super().__init__()
        self.db_path = db_path
        self.ids = ids
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        """
        For each id:
        - if catalog.thumb_path exists and file exists: skip
        - else: fetch thumb_url via BGG API, download thumbnail, save to disk, update catalog.thumb_path
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        for bgg_id in self.ids:
            if self._stop:
                break

            row = conn.execute(
                "SELECT thumb_path FROM catalog WHERE bgg_id=?",
                (bgg_id,)
            ).fetchone()
            existing = (row["thumb_path"] if row else None)

            if existing and Path(existing).exists():
                continue

            try:
                thumb_url = get_thumb_from_page(bgg_id)
                if not thumb_url:
                    continue

                dest = catalog_thumbs_dir() / f"{bgg_id}.jpg"
                local = cache_image(thumb_url, dest)  # should download only if missing
                if local:
                    set_catalog_thumb_path(conn, bgg_id, str(local))
                    self.thumb_ready.emit(bgg_id, str(local))

            except Exception as e:
                # Don’t spam errors; just report a short status line.
                self.status.emit(f"Thumb fetch skipped for id={bgg_id}: {e}")
                continue

        conn.close()
        self.done.emit()







