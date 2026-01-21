from __future__ import annotations

from pathlib import Path

from board_games.db import (
    connect,
    init_db,
    list_games,
    upsert_game,
    get_game,
    update_game_wins,
    delete_game,
)
from board_games.db_catalog import init_catalog, catalog_count


class BoardGamesService:
    def __init__(self):
        self.conn = connect()
        init_db(self.conn)
        init_catalog(self.conn)

    def list_games(self):
        return list_games(self.conn)

    def add_game(self, record: dict):
        upsert_game(self.conn, record)

    def get_game(self, bgg_id: int):
        return get_game(self.conn, bgg_id)

    def update_wins(self, bgg_id: int, wins_a: int, wins_b: int):
        update_game_wins(self.conn, bgg_id, wins_a, wins_b)

    def delete_game(self, bgg_id: int):
        delete_game(self.conn, bgg_id)

    def catalog_count(self) -> int:
        return catalog_count(self.conn)

    def catalog_thumb_path(self, bgg_id: int) -> str | None:
        row = self.conn.execute(
            "SELECT thumb_path FROM catalog WHERE bgg_id=?",
            (bgg_id,),
        ).fetchone()
        return row["thumb_path"] if row else None

    def catalog_csv_path(self) -> Path:
        return Path(__file__).resolve().parent / "boardgames_ranks.csv"
