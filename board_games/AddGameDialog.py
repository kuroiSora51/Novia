#AddGameDialog.py
from PySide6.QtCore import Qt, QThread, QSize
from PySide6.QtGui import QPixmap, QIcon

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QListWidget,
    QListWidgetItem, QListView, QMessageBox, QDialog, QDialogButtonBox
)

from board_games.db import get_db_path
from board_games.catalog_search import search_catalog
from board_games.db_catalog import catalog_count

from board_games.ThumbWorker import ThumbWorker
from board_games.thumb_paths import existing_thumb_path

# -----------------------
# Dialog: Add Game
# -----------------------
class AddGameDialog(QDialog):
    def __init__(self, conn, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add game")
        self.resize(760, 460)
        self.conn = conn

        self.query = QLineEdit()
        self.query.setPlaceholderText("Search board game name (e.g., 'Cascadia')")

        self.search_btn = QPushButton("Search")
        self.search_btn.setDefault(True)
        self.search_btn.setAutoDefault(True)

        self.results = QListWidget()
        self.results.setViewMode(QListView.IconMode)
        self.results.setResizeMode(QListView.Adjust)
        self.results.setMovement(QListView.Static)
        self.results.setWrapping(True)
        self.results.setWordWrap(True)
        self.results.setIconSize(QSize(180, 120))
        self.results.setGridSize(QSize(240, 170))
        self.source = QLabel("Search source: local catalog (CSV -> SQLite)")
        self.thumb_status = QLabel("")

        top = QHBoxLayout()
        top.addWidget(self.query)
        top.addWidget(self.search_btn)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.add_btn = QPushButton("Add selected")
        self.add_btn.setEnabled(False)
        self.buttons.addButton(self.add_btn, QDialogButtonBox.AcceptRole)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(self.source)
        layout.addWidget(self.thumb_status)
        layout.addWidget(QLabel("Results:"))
        layout.addWidget(self.results)
        layout.addWidget(self.buttons)
        self.setLayout(layout)

        self.search_btn.clicked.connect(self.on_search)
        self.query.returnPressed.connect(self.on_search)
        self.results.currentItemChanged.connect(self.on_select)
        self.add_btn.clicked.connect(self.accept)

        self._selected = None

        # background thumbnail fetch
        self._thread = None
        self._worker = None

    def _cleanup_worker(self):
        if self._worker:
            self._worker.stop()
        if self._thread:
            self._thread.quit()
            self._thread.wait()
        self._worker = None
        self._thread = None

    def _set_result_icon_if_cached(
        self,
        item: QListWidgetItem,
        thumb_path: str | None,
        bgg_id: int | None = None,
    ):
        p = existing_thumb_path(thumb_path, bgg_id)
        if not p:
            return
        pix = QPixmap(str(p))
        if pix.isNull():
            return
        icon_size = self.results.iconSize()
        item.setIcon(QIcon(pix.scaled(icon_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)))

    def _start_thumb_worker_for_ids(self, ids: list[int]):
        # stop previous worker if running
        self._cleanup_worker()

        self._thread = QThread()
        self._worker = ThumbWorker(get_db_path(), ids)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.thumb_ready.connect(self._on_thumb_ready)
        self._worker.status.connect(self._on_thumb_status)
        self._worker.done.connect(self._on_thumb_done)
        self._worker.done.connect(self._thread.quit)

        self._thread.start()

    def _on_thumb_ready(self, bgg_id: int, local_path: str):
        # update icon for matching list item
        for i in range(self.results.count()):
            it = self.results.item(i)
            payload = it.data(Qt.UserRole)
            if isinstance(payload, dict) and int(payload.get("bgg_id", -1)) == bgg_id:
                self._set_result_icon_if_cached(it, local_path, bgg_id)
                break

    def _on_thumb_status(self, msg: str):
        # show a short status (last message)
        self.thumb_status.setText(msg)

    def _on_thumb_done(self):
        self.thumb_status.setText("Thumbnails updated for these results (cached).")

    def on_search(self):
        q = self.query.text().strip()
        if not q:
            return

        if catalog_count(self.conn) == 0:
            QMessageBox.warning(
                self,
                "Catalog not imported",
                "Your local catalog is empty.\n\nClick 'Import catalog CSV' in the main window first."
            )
            return

        self.results.clear()
        self.add_btn.setEnabled(False)
        self._selected = None
        self.thumb_status.setText("")

        try:
            rows = search_catalog(self.conn, q)
        except Exception as e:
            QMessageBox.critical(self, "Search failed", str(e))
            return

        if not rows:
            self.results.addItem(QListWidgetItem("No matches. Try a different spelling."))
            return

        ids_to_fetch = []
        for r in rows:
            payload = {
                "bgg_id": int(r["bgg_id"]),
                "name": r["name"],
                "year": r["yearpublished"] or ""
            }
            text = f'{payload["name"]} ({payload["year"]})' if payload["year"] else payload["name"]
            li = QListWidgetItem(text)
            li.setData(Qt.UserRole, payload)

            # if cached, show immediately
            thumb_path = r["thumb_path"] if "thumb_path" in r.keys() else None
            self._set_result_icon_if_cached(li, thumb_path, payload["bgg_id"])

            # if missing, schedule for background fetch
            if not existing_thumb_path(thumb_path, payload["bgg_id"]):
                ids_to_fetch.append(payload["bgg_id"])

            self.results.addItem(li)

        # Fetch missing thumbs for *these* results (once per game)
        if ids_to_fetch:
            self.thumb_status.setText("Fetching missing thumbnails for these results…")
            self._start_thumb_worker_for_ids(ids_to_fetch)
        else:
            self.thumb_status.setText("All thumbnails already cached for these results.")

    def on_select(self, current, _prev):
        if current is None:
            self._selected = None
            self.add_btn.setEnabled(False)
            return
        payload = current.data(Qt.UserRole)
        if not isinstance(payload, dict) or "bgg_id" not in payload:
            self._selected = None
            self.add_btn.setEnabled(False)
            return
        self._selected = payload
        self.add_btn.setEnabled(True)

    def selected(self):
        return self._selected

    def closeEvent(self, event):
        self._cleanup_worker()
        super().closeEvent(event)

    def accept(self):
        self._cleanup_worker()
        super().accept()

    def reject(self):
        self._cleanup_worker()
        super().reject()

