from PySide6.QtWidgets import QStackedWidget, QWidget


class HubRouter:
    def __init__(self, stack: QStackedWidget, home_widget: QWidget):
        self._stack = stack
        self._home = home_widget
        self._pages: dict[str, QWidget] = {}
        self._stack.addWidget(home_widget)

    def add_page(self, name: str, widget: QWidget) -> None:
        self._pages[name] = widget
        self._stack.addWidget(widget)

    def go(self, name: str) -> None:
        widget = self._pages.get(name)
        if widget:
            self._stack.setCurrentWidget(widget)

    def home(self) -> None:
        self._stack.setCurrentWidget(self._home)

    def current_name(self) -> str | None:
        current = self._stack.currentWidget()
        if current == self._home:
            return None
        for name, widget in self._pages.items():
            if widget == current:
                return name
        return None
