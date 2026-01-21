# chalkboard/chalkboard_panel.py
from pathlib import Path

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout
)

from chalkboard.leetcode_panel import LeetCodePopup
from chalkboard.integral_panel import IntegralPopup
from ui.hotspot_view import Hotspot, ImageHotspotView
from ui.popup_positioning import move_popup_to_rect


class ChalkboardPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ChalkboardPanel")

        img_path = Path(__file__).with_name("Chalkboard.jpeg")
        self._pixmap = QPixmap(str(img_path))

        self._cache_path = Path(__file__).with_name("daily_cache.json")

        self.view = ImageHotspotView(self._pixmap)
        self.view.setObjectName("ChalkboardView")
        self.view.setMinimumHeight(500)
        #self.view.set_show_hotspots(True)

        # Hotspots in image coordinates (3807x2144)
        self.view.set_hotspots([
            Hotspot("leetcode", QRectF(1100, 150, 900, 520)),
            Hotspot("integral", QRectF(1500, 1500, 900, 500)),
        ])

        # Fixed popup anchors (image coordinates)
        self._leetcode_anchor = QRectF(980, 320, 900, 220)
        self._integral_anchor = QRectF(1460, 1530, 700, 160)
        self.view.hotspot_clicked.connect(self._on_hotspot_clicked)
        self.view.resized.connect(self._position_popups)

        self.leetcode_popup = LeetCodePopup(self._cache_path, self.view)
        self.integral_popup = IntegralPopup(self.view)

        layout = QVBoxLayout()
        layout.addWidget(self.view, 1)
        self.setLayout(layout)

        self._position_popups()
        self.leetcode_popup.prefetch()

    def _position_popups(self):
        rect = self.view.draw_rect()
        if rect.isNull():
            return

        move_popup_to_rect(
            self.view,
            self.leetcode_popup,
            self.view.image_rect_to_widget(self._leetcode_anchor),
            align="below",
            max_ratio=0.75,
        )
        move_popup_to_rect(
            self.view,
            self.integral_popup,
            self.view.image_rect_to_widget(self._integral_anchor),
            align="center",
            max_ratio=0.55,
        )

    def _on_hotspot_clicked(self, name: str):
        if name == "leetcode":
            self.integral_popup.hide()
            self.leetcode_popup.setVisible(True)
            move_popup_to_rect(
                self.view,
                self.leetcode_popup,
                self.view.image_rect_to_widget(self._leetcode_anchor),
                align="below",
                max_ratio=0.75,
            )
            self.leetcode_popup.reload_daily()
        elif name == "integral":
            self.leetcode_popup.hide()
            self.integral_popup.setVisible(True)
            move_popup_to_rect(
                self.view,
                self.integral_popup,
                self.view.image_rect_to_widget(self._integral_anchor),
                align="center",
                max_ratio=0.55,
            )
