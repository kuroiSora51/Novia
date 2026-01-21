import sys
from pathlib import Path

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPixmap, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QWidget, QStackedWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox, QFrame
)

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from board_games.board_games_panel import BoardGamesPanel
from album.album_panel import AlbumPanel
from chalkboard.chalkboard_panel import ChalkboardPanel
from hw.hw_panel import HomeworkPanel
from novia_style import apply_app_style
from ui.hotspot_view import ImageHotspotView
from ui.popup import build_popup_header
from ui.popup_positioning import move_popup_to_rect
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

        body_lbl = QLabel(body)
        body_lbl.setObjectName("HubPopupBody")
        body_lbl.setWordWrap(True)
        body_lbl.setTextFormat(Qt.PlainText)
        top, _title_lbl, _close_btn = build_popup_header(
            title,
            "HubPopupTitle",
            self.hide,
            self,
        )

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(body_lbl)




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

        self.stack = QStackedWidget()
        self.router = HubRouter(self.stack, self.hub_view)

        pages = [
            HubPage("board_games", "Board Games", "board_games", BoardGamesPanel),
            HubPage("laptop", "Homework To-Do", "laptop", HomeworkPanel),
            HubPage("wall_photos", "Album", "wall_photos", AlbumPanel),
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
            "luna": HubPopup("Luna", "good morning!", self.hub_view),
            "yen": YenPopup(self.hub_view),
        }
        self._popups["yen"].state_changed.connect(self._position_popups)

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
        self.router.home()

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
