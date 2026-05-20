from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMessageBox
)


ROWS = 6
COLUMNS = 7
EMPTY = 0
PLAYER = 1
YEN = 2


class Connect4Panel(QWidget):
    def __init__(self, event_manager=None, parent=None):
        super().__init__(parent)
        self.setObjectName("Connect4Panel")
        self.event_manager = event_manager
        self.board = [[EMPTY for _ in range(COLUMNS)] for _ in range(ROWS)]
        self.game_over = False

        self.status = QLabel("Your turn.")
        self.status.setObjectName("Connect4Status")
        self.status.setAlignment(Qt.AlignCenter)

        self.column_buttons: list[QPushButton] = []
        controls = QHBoxLayout()
        for col in range(COLUMNS):
            btn = QPushButton("v")
            btn.setObjectName("Connect4Drop")
            btn.clicked.connect(lambda _checked=False, c=col: self.play_column(c))
            controls.addWidget(btn)
            self.column_buttons.append(btn)

        self.cells: list[list[QLabel]] = []
        board_layout = QVBoxLayout()
        board_layout.setSpacing(6)
        for row in range(ROWS):
            row_layout = QHBoxLayout()
            row_layout.setSpacing(6)
            cells_row = []
            for col in range(COLUMNS):
                cell = QLabel("")
                cell.setObjectName("Connect4Cell")
                cell.setFixedSize(58, 58)
                cell.setAlignment(Qt.AlignCenter)
                row_layout.addWidget(cell)
                cells_row.append(cell)
            board_layout.addLayout(row_layout)
            self.cells.append(cells_row)

        self.reset_btn = QPushButton("Reset")
        self.reset_btn.clicked.connect(self.reset_game)

        outer = QVBoxLayout(self)
        outer.addWidget(self.status)
        outer.addLayout(controls)
        outer.addLayout(board_layout)
        outer.addWidget(self.reset_btn, alignment=Qt.AlignCenter)
        outer.addStretch(1)
        self._render()

    def reset_game(self):
        self.board = [[EMPTY for _ in range(COLUMNS)] for _ in range(ROWS)]
        self.game_over = False
        self.status.setText("Your turn.")
        self._render()

    def play_column(self, col: int):
        if self.game_over:
            return
        if not self._drop_piece(col, PLAYER):
            return
        if self._finish_if_needed(PLAYER):
            return
        yen_col = self._choose_yen_move()
        if yen_col is not None:
            self._drop_piece(yen_col, YEN)
            self._finish_if_needed(YEN)
        self._render()

    def _drop_piece(self, col: int, piece: int) -> bool:
        for row in range(ROWS - 1, -1, -1):
            if self.board[row][col] == EMPTY:
                self.board[row][col] = piece
                return True
        return False

    def _choose_yen_move(self) -> int | None:
        legal = [c for c in range(COLUMNS) if self.board[0][c] == EMPTY]
        if not legal:
            return None

        for col in legal:
            if self._would_win(col, YEN):
                return col
        for col in legal:
            if self._would_win(col, PLAYER):
                return col

        order = [3, 2, 4, 1, 5, 0, 6]
        for col in order:
            if col in legal:
                return col
        return legal[0]

    def _would_win(self, col: int, piece: int) -> bool:
        row = next((r for r in range(ROWS - 1, -1, -1) if self.board[r][col] == EMPTY), None)
        if row is None:
            return False
        self.board[row][col] = piece
        won = self._has_winner(piece)
        self.board[row][col] = EMPTY
        return won

    def _finish_if_needed(self, piece: int) -> bool:
        self._render()
        if self._has_winner(piece):
            self.game_over = True
            for btn in self.column_buttons:
                btn.setEnabled(False)
            if piece == PLAYER:
                self.status.setText("You won. Yen has to take them off.")
                if self.event_manager and self.event_manager.is_active("event2"):
                    self.event_manager.complete_event2_start_event3()
                QMessageBox.information(self, "You won", "You won! Yen will take them off.")
            else:
                self.status.setText("Yen won. Try again.")
                QMessageBox.information(self, "Yen won", "Yen won this round. Try again?")
            return True
        if all(self.board[0][c] != EMPTY for c in range(COLUMNS)):
            self.game_over = True
            self.status.setText("Draw. Try again.")
            QMessageBox.information(self, "Draw", "No winner. Try again?")
            return True
        self.status.setText("Your turn.")
        return False

    def _has_winner(self, piece: int) -> bool:
        directions = [(0, 1), (1, 0), (1, 1), (1, -1)]
        for row in range(ROWS):
            for col in range(COLUMNS):
                if self.board[row][col] != piece:
                    continue
                for dr, dc in directions:
                    if self._count_from(row, col, dr, dc, piece) >= 4:
                        return True
        return False

    def _count_from(self, row: int, col: int, dr: int, dc: int, piece: int) -> int:
        count = 0
        while 0 <= row < ROWS and 0 <= col < COLUMNS and self.board[row][col] == piece:
            count += 1
            row += dr
            col += dc
        return count

    def _render(self):
        for col, btn in enumerate(self.column_buttons):
            btn.setEnabled(not self.game_over and self.board[0][col] == EMPTY)
        for row in range(ROWS):
            for col in range(COLUMNS):
                cell = self.cells[row][col]
                value = self.board[row][col]
                if value == PLAYER:
                    cell.setText("M")
                    cell.setProperty("piece", "player")
                elif value == YEN:
                    cell.setText("Y")
                    cell.setProperty("piece", "yen")
                else:
                    cell.setText("")
                    cell.setProperty("piece", "empty")
                cell.style().unpolish(cell)
                cell.style().polish(cell)
