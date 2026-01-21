import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from board_games.board_games_panel import BoardGamesPanel
from novia_style import apply_app_style


def run():
    app = QApplication(sys.argv)
    app.setFont(QFont("Georgia", 10))
    app.setStyle("Fusion")
    apply_app_style(app)
    panel = BoardGamesPanel()
    panel.setWindowTitle("Our Board Games")
    panel.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
