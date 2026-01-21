import json
from pathlib import Path
from string import Template

from PySide6.QtWidgets import QApplication


def _load_theme() -> dict:
    path = Path(__file__).resolve().parent / "styles" / "theme.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_qss() -> str:
    qss_path = Path(__file__).resolve().parent / "styles" / "novia.qss"
    qss = qss_path.read_text(encoding="utf-8")
    theme = _load_theme()
    return Template(qss).safe_substitute(theme)


def apply_app_style(app: QApplication) -> None:
    app.setStyleSheet(load_qss())
