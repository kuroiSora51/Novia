# homework/homework_panel.py
import json
import os
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame
)
from PySide6.QtWidgets import QToolButton

from canvasapi import Canvas


# ---------- env ----------
def load_env(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


# ---------- date helpers ----------
def parse_canvas_dt(s: str) -> datetime | None:
    # Canvas usually gives: "2026-01-21T00:00:00Z"
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s)
    except Exception:
        return None


def format_due(dt: datetime) -> str:
    # Cross-platform: remove leading zeros without %-d / %-I
    return dt.strftime("%a %b %d, %I:%M %p").replace(" 0", " ")


def due_phrase(delta_days: int) -> str:
    if delta_days < 0:
        return "Overdue"
    if delta_days == 0:
        return "Due today"
    if delta_days == 1:
        return "Due tomorrow"
    if 2 <= delta_days <= 9:
        return f"Due in {delta_days} days"
    return "Due later"


# ---------- data ----------
@dataclass
class TodoRow:
    course: str
    title: str
    due: datetime | None
    url: str | None
    key: str


# ---------- worker thread ----------
class TodoLoader(QThread):
    loaded = Signal(list)   # list[TodoRow]
    failed = Signal(str)

    def __init__(self, canvas: Canvas):
        super().__init__()
        self._canvas = canvas

    def run(self):
        try:
            todos = list(self._canvas.get_todo_items())
            rows: list[TodoRow] = []

            for item in todos:
                assignment = getattr(item, "assignment", None) or {}
                title = assignment.get("name") or getattr(item, "type", None) or "Untitled"
                course = getattr(item, "context_name", None) or "Unknown course"
                due = parse_canvas_dt(assignment.get("due_at") or "")

                # Canvas responses vary; try likely fields
                url = assignment.get("html_url") or assignment.get("url") or None
                raw_id = assignment.get("id") or getattr(item, "id", None)
                if raw_id is None:
                    due_key = due.isoformat() if due else ""
                    raw_id = f"{course}|{title}|{due_key}"

                rows.append(TodoRow(course=course, title=title, due=due, url=url, key=str(raw_id)))

            self.loaded.emit(rows)
        except Exception as e:
            self.failed.emit(str(e))


class ClickRow(QFrame):
    """A dismissible row that can open a URL (if provided)."""
    def __init__(
        self,
        title: str,
        subtitle: str,
        url: str | None,
        urgent: bool,
        key: str,
        on_dismiss,
        parent=None,
    ):
        super().__init__(parent)
        self._url = url
        self._key = key
        self._on_dismiss = on_dismiss

        self.setObjectName("TodoRow")
        self.setCursor(Qt.PointingHandCursor if url else Qt.ArrowCursor)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 6)
        outer.setSpacing(8)

        # ✅ Checkmark button
        self.check = QToolButton()
        self.check.setText("✓")
        self.check.setObjectName("CheckButton")
        self.check.setCursor(Qt.PointingHandCursor)
        self.check.clicked.connect(self._dismiss)

        outer.addWidget(self.check, alignment=Qt.AlignTop)

        # Text column
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("TodoTitle")
        title_lbl.setProperty("urgent", bool(urgent))

        subtitle_lbl = QLabel(subtitle)
        subtitle_lbl.setObjectName("TodoSubtitle")

        text_col.addWidget(title_lbl)
        text_col.addWidget(subtitle_lbl)

        if url:
            hint = QLabel("Double-click to open in Canvas")
            hint.setObjectName("TodoHint")
            text_col.addWidget(hint)

        outer.addLayout(text_col, 1)

    def _dismiss(self):
        if self._on_dismiss:
            self._on_dismiss(self._key)
        self.hide()

    def mouseDoubleClickEvent(self, event):
        if self._url:
            QDesktopServices.openUrl(QUrl(self._url))
        super().mouseDoubleClickEvent(event)



class HomeworkPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("HomeworkPanel")

        self.refresh_btn = QPushButton("Refresh")
        self.status = QLabel("")

        # Scroll area containing stacked section cards
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)

        self.container = QWidget()
        self.sections = QVBoxLayout(self.container)
        self.sections.setContentsMargins(0, 0, 0, 0)
        self.sections.setSpacing(10)
        self.scroll.setWidget(self.container)

        # Top bar
        top = QHBoxLayout()
        top.addWidget(self.refresh_btn)
        top.addStretch(1)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(QLabel("Homework to-do:"))
        layout.addWidget(self.scroll, 1)
        layout.addWidget(self.status)
        self.setLayout(layout)

        self.refresh_btn.clicked.connect(self._on_refresh)

        self._canvas: Canvas | None = None
        self._worker: TodoLoader | None = None
        self._tz = datetime.now().astimezone().tzinfo or timezone.utc
        self._dismissed_path = Path(__file__).with_name("dismissed_todos.json")
        self._dismissed = self._load_dismissed()
        self._last_rows: list[TodoRow] = []

        self.reload_todos()

    def _get_canvas(self) -> Canvas | None:
        if self._canvas is not None:
            return self._canvas

        load_env(Path(__file__).with_name("info.env"))
        api_url = os.getenv("API_URL")
        api_key = os.getenv("API_KEY")
        if not api_url or not api_key:
            return None

        self._canvas = Canvas(api_url, api_key)
        return self._canvas

    def _clear_sections(self):
        while self.sections.count():
            item = self.sections.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _load_dismissed(self) -> set[str]:
        if not self._dismissed_path.exists():
            return set()
        try:
            data = json.loads(self._dismissed_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return {str(x) for x in data}
        except Exception:
            return set()
        return set()

    def _save_dismissed(self):
        data = sorted(self._dismissed)
        self._dismissed_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _on_refresh(self):
        self._dismissed = set()
        self._save_dismissed()
        self.reload_todos()

    def reload_todos(self):
        self._clear_sections()

        canvas = self._get_canvas()
        if canvas is None:
            self.status.setText("Missing API_URL or API_KEY. Set them in homework/info.env.")
            return

        if self._worker and self._worker.isRunning():
            return

        self.refresh_btn.setEnabled(False)
        self.status.setText("Loading…")

        self._worker = TodoLoader(canvas)
        self._worker.loaded.connect(self._render_rows)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(lambda: self.refresh_btn.setEnabled(True))
        self._worker.start()

    def _on_failed(self, msg: str):
        self.status.setText(f"Failed to load: {msg}")

    def _make_section_card(self, title: str, count: int) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("SectionCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(8)

        header = QLabel(f"{title} ({count} items)")
        header.setObjectName("SectionHeader")

        card_layout.addWidget(header)
        return card, card_layout

    def _render_rows(self, rows: list[TodoRow]):
        self._clear_sections()
        self._last_rows = rows

        now = datetime.now(tz=self._tz)

        # Sort: due soonest first, undated last
        rows = [r for r in rows if r.key not in self._dismissed]
        rows.sort(key=lambda r: (r.due is None, r.due or datetime.max.replace(tzinfo=timezone.utc), r.course, r.title))

        groups: dict[str, list[TodoRow]] = {
            "Overdue": [],
            "Today": [],
            "Tomorrow": [],
            "This Week": [],
            "Later": [],
            "No due date": [],
        }

        for r in rows:
            if r.due is None:
                groups["No due date"].append(r)
                continue

            due_local = r.due.astimezone(self._tz)
            delta_days = (due_local.date() - now.date()).days

            if due_local < now:
                groups["Overdue"].append(r)
            elif delta_days == 0:
                groups["Today"].append(r)
            elif delta_days == 1:
                groups["Tomorrow"].append(r)
            elif 2 <= delta_days <= 7:
                groups["This Week"].append(r)
            else:
                groups["Later"].append(r)

        total = 0
        for gname, items in groups.items():
            if not items:
                continue

            total += len(items)
            card, card_layout = self._make_section_card(gname, len(items))

            for r in items:
                subtitle_parts = [r.course]

                if r.due:
                    d = r.due.astimezone(self._tz)
                    delta_days = (d.date() - now.date()).days
                    subtitle_parts.append(due_phrase(delta_days))
                    subtitle_parts.append(format_due(d))

                subtitle = " | ".join(subtitle_parts)
                urgent = gname in ("Overdue", "Today")

                card_layout.addWidget(
                    ClickRow(
                        title=r.title,
                        subtitle=subtitle,
                        url=r.url,
                        urgent=urgent,
                        key=r.key,
                        on_dismiss=self._dismiss_item,
                    )
                )

            self.sections.addWidget(card)

        self.sections.addStretch(1)

        if total == 0:
            self.status.setText("No homework to-do items.")
        else:
            self.status.setText(f"Loaded {total} item(s).")

    def _dismiss_item(self, key: str):
        self._dismissed.add(key)
        self._save_dismissed()
        if self._last_rows:
            self._render_rows(list(self._last_rows))

