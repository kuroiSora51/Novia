# board games panel for the hub
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QListWidget, QListWidgetItem, QListView,
    QMessageBox, QDialog, QSpinBox
)

from board_games.services import BoardGamesService
from board_games.import_catalog import import_catalog

from board_games.AddGameDialog import AddGameDialog
from board_games.thumb_paths import existing_thumb_path


class BoardGamesPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("BoardGamesPanel")
        self.resize(980, 560)

        self.service = BoardGamesService()
        self.conn = self.service.conn

        self.shelf = QListWidget()
        self.shelf.setViewMode(QListView.IconMode)
        self.shelf.setResizeMode(QListView.Adjust)
        self.shelf.setMovement(QListView.Static)
        self.shelf.setWrapping(True)
        self.shelf.setWordWrap(True)
        self.shelf.setIconSize(QSize(200, 140))
        self.shelf.setGridSize(QSize(260, 200))
        self.status = QLabel("")

        self.add_game_btn = QPushButton("Add game")
        self.delete_game_btn = QPushButton("Delete game")
        self.delete_game_btn.setEnabled(False)
        self.import_catalog_btn = QPushButton("Import catalog CSV")
        self.refresh_btn = QPushButton("Refresh")

        top = QHBoxLayout()
        top.addWidget(self.add_game_btn)
        top.addWidget(self.delete_game_btn)
        top.addWidget(self.import_catalog_btn)
        top.addWidget(self.refresh_btn)
        top.addStretch(1)

        self.detail_image = QLabel()
        self.detail_image.setFixedSize(160, 160)
        self.detail_image.setAlignment(Qt.AlignCenter)

        self.detail_title = QLabel("Select a game")
        self.detail_title.setObjectName("TitleLabel")
        self.detail_title.setWordWrap(True)

        self.wins_a = QSpinBox()
        self.wins_b = QSpinBox()
        self.wins_a.setRange(0, 999)
        self.wins_b.setRange(0, 999)
        self.wins_a.setButtonSymbols(QSpinBox.ButtonSymbols.UpDownArrows)
        self.wins_b.setButtonSymbols(QSpinBox.ButtonSymbols.UpDownArrows)
        self.wins_label = QLabel("")

        self.wins_a_label = QLabel("Puppy wins")
        self.wins_b_label = QLabel("Kitty wins")

        self._current_bgg_id = None
        self._loading = False

        stats = QGridLayout()
        stats.addWidget(self.wins_a_label, 0, 0)
        stats.addWidget(self.wins_a, 0, 1)
        stats.addWidget(self.wins_b_label, 1, 0)
        stats.addWidget(self.wins_b, 1, 1)
        stats.addWidget(self.wins_label, 2, 0, 1, 2)

        right = QVBoxLayout()
        right.addWidget(self.detail_image)
        right.addWidget(self.detail_title)
        right.addSpacing(8)
        right.addLayout(stats)
        right.addStretch(1)

        split = QHBoxLayout()
        split.addWidget(self.shelf, 3)
        split.addLayout(right, 2)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(QLabel("Game shelf:"))
        layout.addLayout(split, 1)
        layout.addWidget(self.status)
        self.setLayout(layout)

        self.add_game_btn.clicked.connect(self.add_game_flow)
        self.delete_game_btn.clicked.connect(self.delete_game_flow)
        self.import_catalog_btn.clicked.connect(self.import_catalog_flow)
        self.refresh_btn.clicked.connect(self.reload_shelf)
        self.shelf.currentItemChanged.connect(self.on_game_selected)
        self.wins_a.valueChanged.connect(self.on_wins_changed)
        self.wins_b.valueChanged.connect(self.on_wins_changed)

        self.reload_shelf()

    def reload_shelf(self):
        self.shelf.clear()
        rows = self.service.list_games()

        icon_size = self.shelf.iconSize()

        for r in rows:
            title = r["name"]
            if r["year"]:
                title += f" ({r['year']})"

            item = QListWidgetItem(title)

            thumb_path = existing_thumb_path(r["thumb_path"], int(r["bgg_id"]))
            if thumb_path:
                pix = QPixmap(str(thumb_path))
                if not pix.isNull():
                    icon = QIcon(pix.scaled(icon_size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    item.setIcon(icon)

            item.setData(Qt.UserRole, int(r["bgg_id"]))
            self.shelf.addItem(item)

        self.status.setText(f"Saved games: {len(rows)}")
        if rows:
            self.shelf.setCurrentRow(0)
        else:
            self.on_game_selected(None, None)

    def add_game_flow(self):
        if self.service.catalog_count() == 0:
            QMessageBox.warning(
                self,
                "Catalog empty",
                "Import the CSV first.\n\nClick 'Import catalog CSV' and make sure "
                "boardgames_ranks.csv is next to this script."
            )
            return

        dlg = AddGameDialog(self.conn, self)
        if dlg.exec() != QDialog.Accepted:
            return

        chosen = dlg.selected()
        if not chosen:
            return

        thumb_path = existing_thumb_path(
            self.service.catalog_thumb_path(chosen["bgg_id"]),
            chosen["bgg_id"],
        )

        record = {
            "bgg_id": chosen["bgg_id"],
            "name": chosen["name"],
            "year": chosen.get("year", ""),
            "thumb_url": None,
            "image_url": None,
            "thumb_path": str(thumb_path) if thumb_path else None,
            "wins_a": None,
            "wins_b": None,
        }

        try:
            self.service.add_game(record)
        except Exception as e:
            QMessageBox.critical(self, "Add failed", str(e))
            return

        self.reload_shelf()

    def delete_game_flow(self):
        if self._current_bgg_id is None:
            return
        title = self.detail_title.text()
        confirm = QMessageBox.question(
            self,
            "Delete game",
            f"Remove '{title}' from your shelf?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return
        self.service.delete_game(self._current_bgg_id)
        self.reload_shelf()

    def import_catalog_flow(self):
        csv_path = self.service.catalog_csv_path()
        if not csv_path.exists():
            QMessageBox.warning(self, "Catalog not found", f"Missing file: {csv_path}")
            return
        try:
            import_catalog(self.service.conn, csv_path)
            total = self.service.catalog_count()
            QMessageBox.information(self, "Catalog imported", f"Catalog rows: {total}")
        except Exception as e:
            QMessageBox.critical(self, "Catalog import failed", str(e))

    def on_game_selected(self, current, _prev):
        self._loading = True
        if current is None:
            self._current_bgg_id = None
            self.detail_title.setText("Select a game")
            self.detail_image.setPixmap(QPixmap())
            self.wins_a.setValue(0)
            self.wins_b.setValue(0)
            self.wins_label.setText("")
            self.wins_a.setEnabled(False)
            self.wins_b.setEnabled(False)
            self.delete_game_btn.setEnabled(False)
            self._loading = False
            return

        bgg_id = int(current.data(Qt.UserRole))
        row = self.service.get_game(bgg_id)
        self._current_bgg_id = bgg_id
        self.delete_game_btn.setEnabled(True)

        title = row["name"]
        if row["year"]:
            title += f" ({row['year']})"
        self.detail_title.setText(title)

        pix = QPixmap()
        thumb_path = existing_thumb_path(row["thumb_path"], bgg_id)
        if thumb_path:
            pix = QPixmap(str(thumb_path))
        if not pix.isNull():
            self.detail_image.setPixmap(pix.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.detail_image.setPixmap(QPixmap())

        self.wins_a.setValue(int(row["wins_a"] or 0))
        self.wins_b.setValue(int(row["wins_b"] or 0))
        self.wins_a.setEnabled(True)
        self.wins_b.setEnabled(True)
        self._update_leader_label()
        self._loading = False

    def on_wins_changed(self):
        if self._loading or self._current_bgg_id is None:
            return
        self.service.update_wins(self._current_bgg_id, self.wins_a.value(), self.wins_b.value())
        self._update_leader_label()

    def _update_leader_label(self):
        a = self.wins_a.value()
        b = self.wins_b.value()
        if a == b:
            self.wins_label.setText("Tied so far.")
        elif a > b:
            self.wins_label.setText("Leader: Puppy")
        else:
            self.wins_label.setText("Leader: Kitty")
