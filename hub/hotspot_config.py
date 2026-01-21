import json
from pathlib import Path

from PySide6.QtCore import QRectF

from ui.hotspot_view import Hotspot


def _as_rect(values) -> QRectF:
    if not isinstance(values, (list, tuple)) or len(values) != 4:
        raise ValueError(f"Expected 4 numbers for rect, got: {values}")
    return QRectF(float(values[0]), float(values[1]), float(values[2]), float(values[3]))


def load_hotspot_config(path: Path) -> tuple[list[Hotspot], dict[str, QRectF]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    hotspots = [
        Hotspot(item["name"], _as_rect(item["rect"]))
        for item in raw.get("hotspots", [])
    ]
    anchors = {
        name: _as_rect(rect)
        for name, rect in raw.get("anchors", {}).items()
    }
    return hotspots, anchors
