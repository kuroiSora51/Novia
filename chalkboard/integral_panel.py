# chalkboard/integral_panel.py
import io
import json
import re
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QToolButton, QSizePolicy
)



from chalkboard.fetch_integral import fetch_daily_integral

_STATE_PATH = Path(__file__).with_name("integral_state.json")
_CACHE_PATH = Path(__file__).with_name("integral_cache.json")
_BASE_DAY = 128


def _load_state() -> dict:
    if _STATE_PATH.exists():
        try:
            data = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "base_date" in data:
                return data
        except Exception:
            pass
    state = {"base_date": date.today().isoformat(), "base_day": _BASE_DAY}
    _STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def current_day() -> int:
    state = _load_state()
    base_date = date.fromisoformat(state["base_date"])
    base_day = int(state.get("base_day", _BASE_DAY))
    delta = (date.today() - base_date).days
    return base_day + delta


def _load_cache() -> dict:
    if _CACHE_PATH.exists():
        try:
            data = json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_cache(cache: dict) -> None:
    _CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def _extract_integrals(latex: str) -> str:
    if not latex:
        return ""
    matches = re.findall(r"\\int.*?(?:dx|d\s*x|\\,dx|\\mathrm\{d\}x)", latex, flags=re.DOTALL)
    if matches:
        return "\n".join(m.strip() for m in matches)
    return latex.strip()


def _render_latex_pixmap(latex: str, dpi: int = 200) -> QPixmap | None:
    """
    Render LaTeX -> transparent PNG -> QPixmap using matplotlib mathtext.
    Note: matplotlib mathtext supports a large subset of LaTeX (not all of it).
    """
    if not latex:
        return None

    latex = latex.strip()
    # Ensure math mode for mathtext
    if "$" not in latex:
        latex = f"${latex}$"

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    # Start tiny; we'll resize to exact bbox
    fig = plt.figure(figsize=(0.01, 0.01), dpi=dpi)
    fig.patch.set_alpha(0.0)
    ax = fig.add_subplot(111)
    ax.axis("off")

    # Bigger font to avoid "tiny math" look
    text = ax.text(0, 0, latex, fontsize=15)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bbox = text.get_window_extent(renderer=renderer)

    width_in = max(0.01, bbox.width / dpi)
    height_in = max(0.01, bbox.height / dpi)

    fig.set_size_inches((width_in, height_in))
    ax.set_position([0, 0, 1, 1])

    fig.canvas.draw()

    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        dpi=dpi,
        transparent=True,
        bbox_inches="tight",
        pad_inches=0.12,
    )
    plt.close(fig)
    buf.seek(0)

    pix = QPixmap()
    pix.loadFromData(buf.getvalue())
    return pix if not pix.isNull() else None


class IntegralLoader(QThread):
    loaded = Signal(object)
    failed = Signal(str, object)  # msg, cached_data

    def __init__(self, day: int, difficulty: str):
        super().__init__()
        self._day = day
        self._difficulty = difficulty

    def run(self):
        cache = _load_cache()
        cache_key = f"{self._day}:{self._difficulty}"
        yesterday_key = f"{self._day - 1}:{self._difficulty}"
        try:
            data = fetch_daily_integral(self._day, self._difficulty)
            cache[cache_key] = data
            _save_cache(cache)
            self.loaded.emit(data)
        except Exception as e:
            cached = cache.get(yesterday_key)
            self.failed.emit(str(e), cached)


class IntegralPrefetcher(QThread):
    def __init__(self, day: int):
        super().__init__()
        self._day = day

    def run(self):
        cache = _load_cache()
        for difficulty in ("BEGINNER", "EASY", "MEDIUM", "HARD"):
            cache_key = f"{self._day}:{difficulty}"
            if cache_key in cache:
                continue
            try:
                data = fetch_daily_integral(self._day, difficulty)
            except Exception:
                continue
            cache[cache_key] = data
            _save_cache(cache)


class IntegralPopup(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("IntegralPopup")
        self.setVisible(False)
        self._worker: IntegralLoader | None = None
        self._prefetcher: IntegralPrefetcher | None = None
        self._loaded_once = False
        self._integral_pixmap: QPixmap | None = None
        self._last_difficulty: str | None = None
        self.setMinimumSize(360, 240)

        title = QLabel("Daily Integral")
        title.setObjectName("IntegralTitle")
        tf = QFont()
        tf.setPointSize(12)
        tf.setBold(True)
        title.setFont(tf)

        close_btn = QToolButton()
        close_btn.setText("x")
        close_btn.setObjectName("PopupClose")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.hide)

        # Keep a text fallback (hidden unless render fails)
        self.problem_text = QLabel("")
        self.problem_text.setObjectName("IntegralProblemText")
        self.problem_text.setWordWrap(True)
        self.problem_text.setVisible(False)
        self.problem_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        # Primary renderer target
        self.problem_image = QLabel("")
        self.problem_image.setObjectName("IntegralProblemImage")
        self.problem_image.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)

        self.problem_image.setScaledContents(False)
        self.problem_image.setVisible(True)
        self.problem_image.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.status = QLabel("")
        self.status.setObjectName("IntegralStatus")
        
        self._update_retries = 0
        self._max_update_retries = 8


        buttons = QHBoxLayout()
        self.beginner_btn = QPushButton("Beginner")
        self.easy_btn = QPushButton("Easy")
        self.medium_btn = QPushButton("Medium")
        self.hard_btn = QPushButton("Hard")
        buttons.addWidget(self.beginner_btn)
        buttons.addWidget(self.easy_btn)
        buttons.addWidget(self.medium_btn)
        buttons.addWidget(self.hard_btn)

        top = QHBoxLayout()
        top.addWidget(title)
        top.addStretch(1)
        top.addWidget(close_btn)

        # IMPORTANT: give the math area stretch
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)
        layout.addLayout(top)
        layout.addWidget(self.problem_image, 1)   # <-- takes remaining vertical space
        layout.addWidget(self.problem_text, 1)    # <-- takes remaining space if shown
        layout.addWidget(self.status, 0)
        layout.addLayout(buttons)

        self.beginner_btn.clicked.connect(lambda: self.load_integral("BEGINNER"))
        self.easy_btn.clicked.connect(lambda: self.load_integral("EASY"))
        self.medium_btn.clicked.connect(lambda: self.load_integral("MEDIUM"))
        self.hard_btn.clicked.connect(lambda: self.load_integral("HARD"))

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded_once:
            self.load_integral("BEGINNER")
        self._schedule_update()
        QTimer.singleShot(200, self._force_relayout)
        QTimer.singleShot(300, self._refresh_from_cache)


    def load_integral(self, difficulty: str):
        if self._worker and self._worker.isRunning():
            return

        day = current_day()
        self._loaded_once = True
        self._last_difficulty = difficulty
        self.status.setText(f"Loading {difficulty.title()}...")

        self._worker = IntegralLoader(day, difficulty)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

        if not self._prefetcher or not self._prefetcher.isRunning():
            self._prefetcher = IntegralPrefetcher(day)
            self._prefetcher.start()

    def _on_loaded(self, data: dict):
        latex = (data.get("latex") or "").strip()
        integral = _extract_integrals(latex)
        if not integral:
            integral = r"\text{No integral text returned.}"


        pix = _render_latex_pixmap(integral)
        if not pix:
            # Fallback to raw text if matplotlib isn't available or latex unsupported
            self._integral_pixmap = None
            self.problem_image.clear()
            self.problem_image.setVisible(False)

            self.problem_text.setVisible(True)
            self.problem_text.setText(integral)
            self.status.setText("")
            return

        self.problem_text.setVisible(False)
        self.problem_text.setText("")

        self._integral_pixmap = pix
        self.problem_image.setVisible(True)
        self._schedule_update()
        self.status.setText("")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_integral_pixmap()

    def _force_relayout(self):
        # Nudge layout sizing so the pixmap scales after the popup is fully shown.
        self.resize(self.size())
        self._update_integral_pixmap()

    def _refresh_from_cache(self):
        if not self._last_difficulty:
            return
        if self._worker and self._worker.isRunning():
            return
        cache = _load_cache()
        cache_key = f"{current_day()}:{self._last_difficulty}"
        cached = cache.get(cache_key)
        if cached:
            self._on_loaded(cached)
        else:
            self.load_integral(self._last_difficulty)

    def _schedule_update(self):
        self._update_retries = 0
        QTimer.singleShot(0, self._update_integral_pixmap)

    def _update_integral_pixmap(self):
        if not self._integral_pixmap or not self.problem_image.isVisible():
            return

        if self.width() <= 0 or self.height() <= 0:
            if self._update_retries < self._max_update_retries:
                self._update_retries += 1
                QTimer.singleShot(30, self._update_integral_pixmap)
            return

        # Fit to available popup size (no fixed 120px cap)
        max_width = max(200, self.width() - 24)

        # Rough reserve for header + buttons + margins
        reserved = 180
        max_height = max(140, self.height() - reserved)

        scaled = self._integral_pixmap.scaled(
            max_width,
            max_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.problem_image.setPixmap(scaled)
        # Don't force fixed height; let layout manage, but set a min so it can show fully
        self.problem_image.setMinimumHeight(min(scaled.height(), max_height))
        if self._update_retries < self._max_update_retries:
            self._update_retries += 1
            QTimer.singleShot(30, self._update_integral_pixmap)

    def _on_failed(self, msg: str, cached: dict | None):
        if cached:
            latex = cached.get("latex") or ""
            integral = _extract_integrals(latex)
            if not integral:
                integral = "No integral text returned."
            pix = _render_latex_pixmap(integral)
            if pix:
                self._integral_pixmap = pix
                self.problem_image.setVisible(True)
                self._schedule_update()
                self.problem_text.setVisible(False)
            else:
                self.problem_image.clear()
                self.problem_image.setVisible(False)
                self.problem_text.setVisible(True)
                self.problem_text.setText(integral)
            self.status.setText("Using cached integral from yesterday.")
            return
        self.status.setText(f"Failed to load: {msg}")
