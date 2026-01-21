from dataclasses import dataclass

from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Hotspot:
    name: str
    rect: QRectF  # coordinates in original image pixels


class ImageHotspotView(QWidget):
    hotspot_clicked = Signal(str)
    resized = Signal()

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self._hotspots: list[Hotspot] = []
        self._draw_rect = QRectF()
        self._show_hotspots = False

    def set_hotspots(self, spots: list[Hotspot]):
        self._hotspots = spots
        self.update()

    def set_show_hotspots(self, show: bool):
        self._show_hotspots = show
        self.update()

    def draw_rect(self) -> QRectF:
        return QRectF(self._draw_rect)

    def image_rect_to_widget(self, r: QRectF) -> QRectF:
        if self._draw_rect.width() <= 0 or self._draw_rect.height() <= 0:
            return QRectF()
        scale_x = self._draw_rect.width() / self._pixmap.width()
        scale_y = self._draw_rect.height() / self._pixmap.height()
        x = self._draw_rect.x() + r.x() * scale_x
        y = self._draw_rect.y() + r.y() * scale_y
        return QRectF(x, y, r.width() * scale_x, r.height() * scale_y)

    def hotspot_widget_rect(self, name: str) -> QRectF:
        for spot in self._hotspots:
            if spot.name == name:
                return self.image_rect_to_widget(spot.rect)
        return QRectF()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        if self._pixmap.isNull():
            painter.fillRect(self.rect(), QColor("#222"))
            return

        # Cover widget (keep aspect ratio, centered)
        target = self.rect()
        pix = self._pixmap
        scale = max(target.width() / pix.width(), target.height() / pix.height())
        w = pix.width() * scale
        h = pix.height() * scale
        x = (target.width() - w) / 2
        y = (target.height() - h) / 2
        self._draw_rect = QRectF(x, y, w, h)

        painter.drawPixmap(self._draw_rect, pix, pix.rect())

        if self._show_hotspots:
            pen = QPen(QColor(255, 255, 255, 200), 2)
            painter.setPen(pen)
            painter.setBrush(QColor(255, 255, 255, 40))
            for spot in self._hotspots:
                r = self.image_rect_to_widget(spot.rect)
                painter.drawRect(r)
                painter.drawText(r.adjusted(6, 6, -6, -6), Qt.AlignLeft | Qt.AlignTop, spot.name)

    def _widget_point_to_image(self, pos) -> tuple[float, float] | None:
        if not self._draw_rect.contains(pos):
            return None
        scale_x = self._pixmap.width() / self._draw_rect.width()
        scale_y = self._pixmap.height() / self._draw_rect.height()
        x = (pos.x() - self._draw_rect.x()) * scale_x
        y = (pos.y() - self._draw_rect.y()) * scale_y
        return (x, y)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        img_pos = self._widget_point_to_image(event.position())
        if img_pos is None:
            return
        x, y = img_pos
        for spot in self._hotspots:
            if spot.rect.contains(x, y):
                self.hotspot_clicked.emit(spot.name)
                return

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()
