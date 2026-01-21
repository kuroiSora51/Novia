from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QWidget


def move_popup_to_rect(
    view,
    popup: QWidget,
    spot_rect: QRectF,
    align: str = "above",
    max_ratio: float = 0.6,
    pad: int = 12,
) -> None:
    draw_rect = view.draw_rect()
    if draw_rect.isNull() or spot_rect.isNull():
        return

    hint = popup.sizeHint()
    min_w = popup.minimumWidth() if popup.minimumWidth() > 0 else hint.width()
    min_h = popup.minimumHeight() if popup.minimumHeight() > 0 else hint.height()
    w = min(max(min_w, hint.width()), int(draw_rect.width() * max_ratio))
    popup.setFixedWidth(w)
    popup.adjustSize()
    h = min(max(min_h, popup.sizeHint().height()), int(draw_rect.height() * 0.6))

    center_x = spot_rect.center().x()
    if align == "center":
        x = int(center_x - w / 2)
        y = int(spot_rect.center().y() - h / 2)
    elif align == "below":
        x = int(center_x - w / 2)
        y = int(spot_rect.bottom() + pad)
    else:
        x = int(center_x - w / 2)
        y = int(spot_rect.top() - h - pad)

    min_x = int(draw_rect.left() + pad)
    max_x = int(draw_rect.right() - w - pad)
    min_y = int(draw_rect.top() + pad)
    max_y = int(draw_rect.bottom() - h - pad)

    x = max(min_x, min(x, max_x))
    y = max(min_y, min(y, max_y))

    popup.setGeometry(x, y, w, h)
