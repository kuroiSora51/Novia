from pathlib import Path


def catalog_thumbs_dir() -> Path:
    return Path(__file__).resolve().parent / "data" / "catalog_thumbs"


def existing_thumb_path(thumb_path: str | None, bgg_id: int | None = None) -> Path | None:
    if thumb_path:
        path = Path(thumb_path)
        if path.exists():
            return path

    if bgg_id is None:
        return None

    cached = catalog_thumbs_dir() / f"{bgg_id}.jpg"
    if cached.exists():
        return cached
    return None
