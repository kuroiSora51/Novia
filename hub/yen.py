from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtWidgets import QFrame, QLabel, QWidget, QHBoxLayout, QVBoxLayout, QPushButton

from chalkboard.fetch_integral import fetch_daily_integral
from chalkboard.integral_panel import current_day
from ui.popup import build_popup_header


class YenAnswerLoader(QThread):
    loaded = Signal(str, str)  # difficulty, answer
    failed = Signal(str, str)  # difficulty, error

    def __init__(self, day: int, difficulty: str):
        super().__init__()
        self._day = day
        self._difficulty = difficulty

    def run(self):
        try:
            data = fetch_daily_integral(self._day, self._difficulty)
            answer = data.get("raw", {}).get("puzzle_data", {}).get("answerPretty")
            if not answer:
                raise RuntimeError("Missing answerPretty in response.")
            self.loaded.emit(self._difficulty, str(answer))
        except Exception as exc:
            self.failed.emit(self._difficulty, str(exc))


class YenPopup(QFrame):
    state_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("HubPopup")
        self.setVisible(False)
        self.setMinimumWidth(240)
        self._state = "greeting"
        self._answers: dict[str, str] = {}
        self._selected_difficulty: str | None = None
        self._loader: YenAnswerLoader | None = None
        self._pending_answer = False

        self.body_lbl = QLabel("")
        self.body_lbl.setObjectName("HubPopupBody")
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setTextFormat(Qt.PlainText)
        top, _title_lbl, _close_btn = build_popup_header(
            "Yen",
            "HubPopupTitle",
            self.hide,
            self,
        )

        self.diff_container = QWidget()
        diff_layout = QHBoxLayout(self.diff_container)
        diff_layout.setContentsMargins(0, 0, 0, 0)
        self.beginner_btn = QPushButton("Beginner")
        self.easy_btn = QPushButton("Easy")
        self.medium_btn = QPushButton("Medium")
        self.hard_btn = QPushButton("Hard")
        diff_layout.addWidget(self.beginner_btn)
        diff_layout.addWidget(self.easy_btn)
        diff_layout.addWidget(self.medium_btn)
        diff_layout.addWidget(self.hard_btn)

        self.answer_container = QWidget()
        answer_layout = QHBoxLayout(self.answer_container)
        answer_layout.setContentsMargins(0, 0, 0, 0)
        self.yes_btn = QPushButton("Yes")
        self.no_btn = QPushButton("No")
        answer_layout.addWidget(self.yes_btn)
        answer_layout.addWidget(self.no_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.body_lbl)
        layout.addWidget(self.diff_container)
        layout.addWidget(self.answer_container)

        self.beginner_btn.clicked.connect(lambda: self._select_difficulty("BEGINNER"))
        self.easy_btn.clicked.connect(lambda: self._select_difficulty("EASY"))
        self.medium_btn.clicked.connect(lambda: self._select_difficulty("MEDIUM"))
        self.hard_btn.clicked.connect(lambda: self._select_difficulty("HARD"))
        self.yes_btn.clicked.connect(lambda: self._set_state("answer"))
        self.no_btn.clicked.connect(lambda: self._set_state("decline"))

        self._set_state("greeting")

    def on_hotspot_click(self, was_visible: bool):
        if not was_visible:
            self._set_state("greeting")
        elif self._state == "greeting":
            self._set_state("difficulty")

    def _set_state(self, state: str):
        self._state = state
        if state == "greeting":
            self.body_lbl.setText("Hallo")
            self.diff_container.setVisible(False)
            self.answer_container.setVisible(False)
        elif state == "difficulty":
            self.body_lbl.setText("Luna and I solved the daily integrals")
            self.diff_container.setVisible(True)
            self.answer_container.setVisible(False)
        elif state == "confirm":
            self.body_lbl.setText("do you want to know the answer?")
            self.diff_container.setVisible(False)
            self.answer_container.setVisible(True)
        elif state == "decline":
            self.body_lbl.setText("Sure, good luck!")
            self.diff_container.setVisible(False)
            self.answer_container.setVisible(False)
        else:
            answer = self._get_selected_answer()
            self.body_lbl.setText(f"the answer is {answer}")
            self.diff_container.setVisible(False)
            self.answer_container.setVisible(False)
        self.adjustSize()
        self.state_changed.emit()

    def _select_difficulty(self, difficulty: str):
        self._selected_difficulty = difficulty
        self._pending_answer = True
        self._ensure_answer(difficulty)
        self._set_state("confirm")

    def _get_selected_answer(self) -> str:
        if not self._selected_difficulty:
            return "You can do it!"
        answer = self._answers.get(self._selected_difficulty)
        if answer:
            return answer
        if self._pending_answer:
            return "..."
        return "-1"

    def _ensure_answer(self, difficulty: str):
        if difficulty in self._answers:
            return
        if self._loader and self._loader.isRunning():
            return
        day = current_day()
        self._loader = YenAnswerLoader(day, difficulty)
        self._loader.loaded.connect(self._on_answer_loaded)
        self._loader.failed.connect(self._on_answer_failed)
        self._loader.start()

    def _on_answer_loaded(self, difficulty: str, answer: str):
        self._answers[difficulty] = answer
        self._pending_answer = False
        if self._state == "answer" and self._selected_difficulty == difficulty:
            self._set_state("answer")

    def _on_answer_failed(self, difficulty: str, _error: str):
        self._answers[difficulty] = "You can do it!"
        self._pending_answer = False
        if self._state == "answer" and self._selected_difficulty == difficulty:
            self._set_state("answer")
