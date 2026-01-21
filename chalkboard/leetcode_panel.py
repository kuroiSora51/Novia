# chalkboard/leetcode_panel.py
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QFont, QDesktopServices
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy
)

from chalkboard.fetch_leetcode import fetch_leetcode_daily
from ui.popup import build_popup_header


@dataclass(frozen=True)
class DailyProblem:
    date: str
    title: str
    difficulty: str
    url: str


class ClickLabel(QLabel):
    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self._url = url
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if self._url:
            QDesktopServices.openUrl(QUrl(self._url))
        super().mousePressEvent(event)


class DailyLoader(QThread):
    loaded = Signal(object, bool)  # DailyProblem, used_stale
    failed = Signal(str)

    def __init__(self, cache_path: Path):
        super().__init__()
        self._cache_path = cache_path

    def run(self):
        try:
            problem, used_stale = get_daily_problem(self._cache_path)
            self.loaded.emit(problem, used_stale)
        except Exception as e:
            self.failed.emit(str(e))


def _load_cache(path: Path) -> dict:
    if not path.exists():
        return {"by_date": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("by_date"), dict):
            return data
    except Exception:
        pass
    return {"by_date": {}}


def _save_cache(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _as_daily(raw: dict) -> DailyProblem:
    return DailyProblem(
        date=str(raw["date"]),
        title=str(raw["title"]),
        difficulty=str(raw["difficulty"]),
        url=str(raw["url"]),
    )


def get_daily_problem(cache_path: Path) -> tuple[DailyProblem, bool]:
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    cache = _load_cache(cache_path)
    by_date = cache.get("by_date", {})

    if today in by_date:
        return _as_daily(by_date[today]), False

    try:
        raw = fetch_leetcode_daily()
        by_date[today] = raw
        cache["by_date"] = by_date
        _save_cache(cache_path, cache)
        return _as_daily(raw), False
    except Exception:
        if yesterday in by_date:
            return _as_daily(by_date[yesterday]), True
        raise


class LeetCodePopup(QFrame):
    def __init__(self, cache_path: Path, parent=None):
        super().__init__(parent)
        self.setObjectName("LeetCodePopup")
        self.setVisible(False)
        self.setMinimumWidth(420)

        self._cache_path = cache_path
        self._worker: DailyLoader | None = None

        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)

        top, title_lbl, _close_btn = build_popup_header(
            "Daily LeetCode",
            "DailyTitle",
            self.hide,
            self,
        )
        title_lbl.setFont(title_font)

        self.leetcode_problem = ClickLabel("")
        self.leetcode_problem.setObjectName("DailyProblem")
        problem_font = QFont()
        problem_font.setPointSize(10)
        self.leetcode_problem.setFont(problem_font)
        self.leetcode_problem.setWordWrap(True)
        self.leetcode_problem.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.leetcode_link = ClickLabel("")
        self.leetcode_link.setObjectName("DailyLink")
        link_font = QFont()
        link_font.setPointSize(9)
        self.leetcode_link.setFont(link_font)
        self.leetcode_link.setWordWrap(True)

        self.leetcode_status = QLabel("")
        self.leetcode_status.setObjectName("DailyStatus")
        self.leetcode_status.setVisible(False)

        self.leetcode_refresh = QPushButton("Refresh")
        self.leetcode_refresh.setObjectName("DailyRefresh")
        self.leetcode_refresh.clicked.connect(self.reload_daily)

        actions = QHBoxLayout()
        actions.addWidget(self.leetcode_refresh)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.leetcode_problem)
        layout.addWidget(self.leetcode_link)
        layout.addWidget(self.leetcode_status)
        layout.addLayout(actions)

    def reload_daily(self):
        if self._worker and self._worker.isRunning():
            return

        self.leetcode_refresh.setEnabled(False)
        self.leetcode_status.setText("Loading...")
        self.leetcode_status.setVisible(True)
        self.leetcode_problem.setText("")
        self.leetcode_problem.setCursor(Qt.ArrowCursor)
        self.leetcode_link.setText("")
        self.leetcode_link.setCursor(Qt.ArrowCursor)

        self._worker = DailyLoader(self._cache_path)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(lambda: self.leetcode_refresh.setEnabled(True))
        self._worker.start()

    def _on_loaded(self, problem: DailyProblem, used_stale: bool):
        label = f"{problem.title} ({problem.difficulty})"
        self.leetcode_problem.setText(label)
        self.leetcode_problem._url = problem.url
        self.leetcode_problem.setCursor(Qt.PointingHandCursor)
        self.leetcode_link.setText("Access link here")
        self.leetcode_link._url = problem.url
        self.leetcode_link.setCursor(Qt.PointingHandCursor)

        if used_stale:
            self.leetcode_status.setText("Using cached problem.")
            self.leetcode_status.setVisible(True)
        else:
            self.leetcode_status.setText("")
            self.leetcode_status.setVisible(False)

    def _on_failed(self, msg: str):
        self.leetcode_status.setText(f"Failed to load daily problem: {msg}")
        self.leetcode_status.setVisible(True)

    def prefetch(self):
        if self._cache_path.exists():
            return
        self.reload_daily()
