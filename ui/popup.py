from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QToolButton, QHBoxLayout


def build_popup_header(
    title: str,
    title_object_name: str,
    on_close,
    parent=None,
) -> tuple[QHBoxLayout, QLabel, QToolButton]:
    title_lbl = QLabel(title, parent)
    title_lbl.setObjectName(title_object_name)

    close_btn = QToolButton(parent)
    close_btn.setText("x")
    close_btn.setObjectName("PopupClose")
    close_btn.setCursor(Qt.PointingHandCursor)
    if on_close:
        close_btn.clicked.connect(on_close)

    layout = QHBoxLayout()
    layout.addWidget(title_lbl)
    layout.addStretch(1)
    layout.addWidget(close_btn)
    return layout, title_lbl, close_btn
