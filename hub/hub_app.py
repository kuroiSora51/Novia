import sys
from pathlib import Path

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPixmap, QFont, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QWidget, QStackedWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox, QFrame
)

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from board_games.board_games_panel import BoardGamesPanel
from board_games.connect4_panel import Connect4Panel
from album.album_panel import AlbumPanel
from chalkboard.chalkboard_panel import ChalkboardPanel
from hw.hw_panel import HomeworkPanel
from novia_style import apply_app_style
from ui.hotspot_view import ImageHotspotView
from ui.popup import build_popup_header
from ui.popup_positioning import move_popup_to_rect
from hub.events import EventManager
from hub.hotspot_config import load_hotspot_config
from hub.page_registry import HubPage
from hub.router import HubRouter
from hub.yen import YenPopup


class HubPopup(QFrame):
    def __init__(self, title: str, body: str, parent=None):
        super().__init__(parent)
        self.setObjectName("HubPopup")
        self.setVisible(False)
        self.setMinimumWidth(220)

        self.body_lbl = QLabel(body)
        self.body_lbl.setObjectName("HubPopupBody")
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setTextFormat(Qt.PlainText)
        top, self.title_lbl, _close_btn = build_popup_header(
            title,
            "HubPopupTitle",
            self.hide,
            self,
        )

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.body_lbl)

    def set_message(self, title: str, body: str) -> None:
        self.title_lbl.setText(title)
        self.body_lbl.setText(body)
        self.adjustSize()




class HubWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("HubWindow")
        self.setWindowTitle("Novia Hub")
        self.resize(1200, 800)

        img_path = Path(__file__).resolve().parent.parent / "Hub.png"
        self.setWindowIcon(QIcon(str(img_path)))
        pixmap = QPixmap(str(img_path))
        if pixmap.isNull():
            QMessageBox.critical(self, "Missing image", f"Could not load: {img_path}")
        self.hub_view = ImageHotspotView(pixmap)
        self.events = EventManager()

        self.stack = QStackedWidget()
        self.router = HubRouter(self.stack, self.hub_view)

        pages = [
            HubPage("board_games", "Board Games", "board_games", BoardGamesPanel),
            HubPage("connect4", "Connect 4", "connect4", lambda: Connect4Panel(event_manager=self.events)),
            HubPage("laptop", "Homework To-Do", "laptop", HomeworkPanel),
            HubPage("wall_photos", "Album", "wall_photos", lambda: AlbumPanel(event_manager=self.events)),
            HubPage("chalkboard", "Chalkboard", "chalkboard", ChalkboardPanel),
        ]
        self._route_by_hotspot: dict[str, str] = {}
        for page in pages:
            widget = self._wrap_panel(page.title, page.factory())
            self.router.add_page(page.name, widget)
            self._route_by_hotspot[page.hotspot] = page.name

        layout = QVBoxLayout()
        layout.addWidget(self.stack)
        self.setLayout(layout)

        config_path = Path(__file__).with_name("hotspots.json")
        try:
            hotspots, anchors = load_hotspot_config(config_path)
        except Exception as exc:
            QMessageBox.critical(self, "Hotspot config error", f"{config_path}\n\n{exc}")
            hotspots, anchors = [], {}

        self.hub_view.set_hotspots(hotspots)
        self.hub_view.hotspot_clicked.connect(self._on_hotspot_clicked)
        self.hub_view.resized.connect(self._position_popups)

        self._popup_anchors = anchors

        self._popups = {
            "sticky_note": HubPopup("My YiXin <3", "          :>", self.hub_view),
            "luna": HubPopup("Luna", self._luna_dialogue(), self.hub_view),
            "yen": YenPopup(self.hub_view),
        }
        self._event_popup = HubPopup("", "", self.hub_view)
        self._popups["yen"].state_changed.connect(self._position_popups)
        self._install_event_shortcuts()

    def _luna_dialogue(self) -> str:
        if self.events.is_active("event1"):
            return "Yen just hanged a cute picture in the wall. You should see it!"
        return "good morning!"

    def _wrap_panel(self, title: str, panel: QWidget) -> QWidget:
        container = QWidget()
        header = QHBoxLayout()
        title_lbl = QLabel(title)
        title_lbl.setFont(QFont("Georgia", 16))
        back_btn = QPushButton("Back to hub")
        back_btn.clicked.connect(self._go_home)
        header.addWidget(back_btn)
        header.addStretch(1)
        header.addWidget(title_lbl)
        header.addStretch(1)

        layout = QVBoxLayout()
        layout.addLayout(header)
        layout.addWidget(panel, 1)
        container.setLayout(layout)
        return container

    def _placeholder_panel(self, title: str) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()
        label = QLabel(f"{title}\n(coming soon)")
        label.setAlignment(Qt.AlignCenter)
        label.setFont(QFont("Georgia", 18))
        layout.addWidget(label, 1)
        w.setLayout(layout)
        return self._wrap_panel(title, w)

    def _on_hotspot_clicked(self, name: str):
        if self._handle_event_hotspot(name):
            return
        if name in self._route_by_hotspot:
            self.router.go(self._route_by_hotspot[name])
        elif name in self._popups:
            yen_popup = self._popups["yen"]
            yen_was_visible = yen_popup.isVisible()
            for key, popup in self._popups.items():
                popup.setVisible(key == name)
            if name == "yen":
                yen_popup.on_hotspot_click(yen_was_visible)
            anchor = self._popup_anchors.get(name)
            if anchor:
                move_popup_to_rect(
                    self.hub_view,
                    self._popups[name],
                    self.hub_view.image_rect_to_widget(anchor),
                    align="above",
                    max_ratio=0.35,
                )

    def _go_home(self):
        if self.events.is_active("event1") and self.router.current_name() == "wall_photos":
            self.events.complete_event1_start_event2()
        self.router.home()
        if self.events.should_open_event2_intro():
            self.events.event2_intro_opened()
            self._show_next_event2_dialog_line()
        elif self.events.should_open_event3_intro():
            self.events.event3_intro_opened()
            self._show_next_event3_dialog_line()

    def _handle_event_hotspot(self, name: str) -> bool:
        if self.events.is_active("event3") and name == "yen":
            self._show_next_event3_dialog_line()
            return True

        if self.events.is_active("event2") and name in ("luna", "yen"):
            if not self.events.event2_dialog_done():
                self._show_next_event2_dialog_line()
            elif name == "luna":
                self._show_event_character_message("luna", "Luna", "help pleashu")
            elif self.events.event2_challenge_started():
                self._show_event_character_message("yen", "Yen", "Let's play")
            else:
                self.events.start_event2_challenge()
                self._show_event_character_message("yen", "Yen", "I will take it off if u win me in Connect 4")
            return True

        if self.events.event2_challenge_started() and name == "board_games":
            answer = QMessageBox.question(
                self,
                "Start Game?",
                "Start Game?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                self.router.go("connect4")
            return True

        return False

    def _install_event_shortcuts(self) -> None:
        self._event_shortcuts = []
        for number in range(1, 10):
            shortcut = QShortcut(QKeySequence(f"Alt+{number}"), self)
            shortcut.activated.connect(lambda n=number: self._jump_to_event(n))
            self._event_shortcuts.append(shortcut)

    def _jump_to_event(self, number: int) -> None:
        self.events.start(f"event{number}")
        self.router.home()
        self._event_popup.hide()
        if number == 2 and self.events.should_open_event2_intro():
            self.events.event2_intro_opened()
            self._show_next_event2_dialog_line()
        elif number == 3 and self.events.should_open_event3_intro():
            self.events.event3_intro_opened()
            self._show_next_event3_dialog_line()

    def _show_next_event2_dialog_line(self) -> None:
        line = self.events.advance_event2_dialog()
        if not line:
            return
        character, title, body = line
        self._show_event_character_message(character, title, body)

    def _show_next_event3_dialog_line(self) -> None:
        line = self.events.advance_event3_dialog()
        if not line:
            return
        character, title, body = line
        self._show_event_character_message(character, title, body)

    def _show_event_character_message(self, character: str, title: str, body: str) -> None:
        for popup in self._popups.values():
            popup.hide()
        self._event_popup.set_message(title, body)
        self._event_popup.show()
        anchor = self._popup_anchors.get(character)
        if anchor:
            move_popup_to_rect(
                self.hub_view,
                self._event_popup,
                self.hub_view.image_rect_to_widget(anchor),
                align="above",
                max_ratio=0.35,
            )

    def _position_popups(self):
        for name, popup in self._popups.items():
            if not popup.isVisible():
                continue
            anchor = self._popup_anchors.get(name)
            if not anchor:
                continue
            move_popup_to_rect(
                self.hub_view,
                popup,
                self.hub_view.image_rect_to_widget(anchor),
                align="above",
                max_ratio=0.35,
            )
        if self._event_popup.isVisible():
            for character in ("luna", "yen"):
                anchor = self._popup_anchors.get(character)
                if anchor and self._event_popup.title_lbl.text().lower() == character:
                    move_popup_to_rect(
                        self.hub_view,
                        self._event_popup,
                        self.hub_view.image_rect_to_widget(anchor),
                        align="above",
                        max_ratio=0.35,
                    )
                    break

def run():
    app = QApplication(sys.argv)
    app.setFont(QFont("Georgia", 10))
    app.setStyle("Fusion")
    apply_app_style(app)
    icon_path = _ROOT / "Hub.png"
    app.setWindowIcon(QIcon(str(icon_path)))
    w = HubWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
