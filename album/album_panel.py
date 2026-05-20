# album/album_panel.py
from pathlib import Path
import shutil
import time

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QListView, QFileDialog, QMessageBox,
    QDialog, QScrollArea, QInputDialog
)

from album.db import connect, init_db, add_photo, list_photos, delete_photos, update_photo_path


EVENT_PHOTO_LABELS = ["L", "O", "O", "K", "U", "P"]


def photos_dir() -> Path:
    p = Path(__file__).resolve().parent / "photos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _convert_heic_to_jpg(src: Path, dest: Path):
    try:
        from pillow_heif import read_heif
        from PIL import Image
    except Exception as e:
        raise RuntimeError("HEIC support requires pillow-heif and Pillow.") from e

    heif_file = read_heif(str(src))
    image = Image.frombytes(
        heif_file.mode,
        heif_file.size,
        heif_file.data,
        "raw",
        heif_file.mode,
        heif_file.stride,
    )
    image.save(dest, format="JPEG", quality=92)


class ImageViewerDialog(QDialog):
    def __init__(self, image_paths: list[Path], start_index: int, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self._paths = image_paths
        self._index = max(0, min(start_index, len(image_paths) - 1))
        self.setWindowTitle(self._paths[self._index].name)
        self.resize(900, 700)
        self._pixmap = QPixmap(str(self._paths[self._index]))

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setFocusPolicy(Qt.NoFocus)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.image_label)
        scroll.setFocusPolicy(Qt.NoFocus)

        nav = QHBoxLayout()
        self.prev_btn = QPushButton("Prev")
        self.next_btn = QPushButton("Next")
        self.prev_btn.clicked.connect(self.prev_image)
        self.next_btn.clicked.connect(self.next_image)
        nav.addWidget(self.prev_btn)
        nav.addStretch(1)
        nav.addWidget(self.next_btn)

        layout = QVBoxLayout()
        layout.addLayout(nav)
        layout.addWidget(scroll)
        self.setLayout(layout)

        self._update_pixmap()

        QShortcut(QKeySequence(Qt.Key_Left), self, activated=self.prev_image)
        QShortcut(QKeySequence(Qt.Key_Right), self, activated=self.next_image)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_pixmap()

    def _update_pixmap(self):
        if self._pixmap.isNull():
            self.image_label.setText("Image not available.")
            return
        avail = self.image_label.size()
        if avail.width() <= 0 or avail.height() <= 0:
            return
        scaled = self._pixmap.scaled(avail, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled)

    def _load_index(self, idx: int):
        if not self._paths:
            return
        self._index = max(0, min(idx, len(self._paths) - 1))
        path = self._paths[self._index]
        self.setWindowTitle(path.name)
        self._pixmap = QPixmap(str(path))
        self._update_pixmap()

    def prev_image(self):
        if self._index > 0:
            self._load_index(self._index - 1)

    def next_image(self):
        if self._index < len(self._paths) - 1:
            self._load_index(self._index + 1)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Left:
            self.prev_image()
        elif event.key() == Qt.Key_Right:
            self.next_image()
        else:
            super().keyPressEvent(event)


class AlbumPanel(QWidget):
    def __init__(self, parent=None, event_manager=None):
        super().__init__(parent)
        self.setObjectName("AlbumPanel")
        self.event_manager = event_manager

        self.conn = connect()
        init_db(self.conn)

        self.add_btn = QPushButton("Add photos")
        self.delete_btn = QPushButton("Remove selected")
        self.rename_btn = QPushButton("Rename")
        self.delete_btn.setEnabled(False)
        self.rename_btn.setEnabled(False)
        self.refresh_btn = QPushButton("Refresh")

        top = QHBoxLayout()
        top.addWidget(self.add_btn)
        top.addWidget(self.rename_btn)
        top.addWidget(self.delete_btn)
        top.addWidget(self.refresh_btn)
        top.addStretch(1)

        self.gallery = QListWidget()
        self.gallery.setViewMode(QListView.IconMode)
        self.gallery.setResizeMode(QListView.Adjust)
        self.gallery.setMovement(QListView.Static)
        self.gallery.setWrapping(True)
        self.gallery.setWordWrap(True)
        self.gallery.setIconSize(QSize(200, 140))
        self.gallery.setGridSize(QSize(240, 200))
        self.gallery.setSelectionMode(QListWidget.ExtendedSelection)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(QLabel("Album:"))
        layout.addWidget(self.gallery, 1)
        self.setLayout(layout)

        self.add_btn.clicked.connect(self.add_photos_flow)
        self.rename_btn.clicked.connect(self.rename_photo_flow)
        self.delete_btn.clicked.connect(self.delete_photos_flow)
        self.refresh_btn.clicked.connect(self.reload_gallery)
        self.gallery.itemSelectionChanged.connect(self._on_selection_changed)
        self.gallery.itemDoubleClicked.connect(self.open_photo_viewer)

        self.reload_gallery()

    def _event1_paths(self) -> list[Path]:
        if not self.event_manager:
            return []
        if not (self.event_manager.is_active("event1") or self.event_manager.is_active("event2")):
            return []
        return [p for p in self.event_manager.event1_wall_photos() if p.exists()]

    def _on_selection_changed(self):
        count = len(self.gallery.selectedItems())
        event_active = bool(self._event1_paths())
        self.delete_btn.setEnabled(count > 0 and not event_active)
        self.rename_btn.setEnabled(count == 1 and not event_active)

    def reload_gallery(self):
        self.gallery.clear()
        event_paths = self._event1_paths()
        if event_paths:
            self._load_event1_gallery(event_paths)
            self._on_selection_changed()
            return

        self.add_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)
        rows = list_photos(self.conn)
        icon_size = self.gallery.iconSize()

        for r in rows:
            path = Path(r["path"])
            label = path.stem
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, int(r["id"]))
            item.setData(Qt.UserRole + 1, str(path))

            if path.exists():
                pix = QPixmap(str(path))
                if not pix.isNull():
                    item.setIcon(QIcon(pix.scaled(icon_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            else:
                item.setText(f"{label} (missing)")

            self.gallery.addItem(item)

    def _load_event1_gallery(self, paths: list[Path]):
        icon_size = self.gallery.iconSize()
        self.add_btn.setEnabled(False)
        self.refresh_btn.setEnabled(False)

        for index, path in enumerate(paths):
            label = EVENT_PHOTO_LABELS[index] if index < len(EVENT_PHOTO_LABELS) else path.stem
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, None)
            item.setData(Qt.UserRole + 1, str(path))
            item.setData(Qt.UserRole + 2, True)
            item.setData(Qt.UserRole + 3, index)

            pix = QPixmap(str(path))
            if not pix.isNull():
                item.setIcon(QIcon(pix.scaled(icon_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)))

            self.gallery.addItem(item)

    def add_photos_flow(self):
        if self._event1_paths():
            return
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Add photos",
            str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.heic *.heif)"
        )
        if not files:
            return
        for f in files:
            src = Path(f)
            if not src.exists():
                continue
            stamp = int(time.time() * 1000)
            ext = src.suffix.lower()
            if ext in (".heic", ".heif"):
                dest = photos_dir() / f"{stamp}_{src.stem}.jpg"
                try:
                    _convert_heic_to_jpg(src, dest)
                except Exception as e:
                    QMessageBox.warning(self, "HEIC import failed", str(e))
                    continue
            else:
                dest = photos_dir() / f"{stamp}_{src.name}"
                shutil.copy2(src, dest)
            add_photo(self.conn, str(dest))
        self.reload_gallery()

    def delete_photos_flow(self):
        if self._event1_paths():
            return
        items = self.gallery.selectedItems()
        if not items:
            return
        confirm = QMessageBox.question(
            self,
            "Remove photos",
            f"Remove {len(items)} selected photo(s) from the album?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return
        ids = [int(it.data(Qt.UserRole)) for it in items]
        delete_photos(self.conn, ids)
        self.reload_gallery()

    def rename_photo_flow(self):
        if self._event1_paths():
            return
        items = self.gallery.selectedItems()
        if len(items) != 1:
            return
        item = items[0]
        photo_id = int(item.data(Qt.UserRole))
        path_str = item.data(Qt.UserRole + 1)
        if not path_str:
            return
        path = Path(path_str)
        if not path.exists():
            QMessageBox.warning(self, "Missing file", "That image file is missing.")
            return

        current_name = path.stem
        new_name, ok = QInputDialog.getText(self, "Rename photo", "New name:", text=current_name)
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name:
            return

        new_path = path.with_name(f"{new_name}{path.suffix}")
        if new_path.exists():
            QMessageBox.warning(self, "Name exists", "A photo with that name already exists.")
            return

        try:
            path.rename(new_path)
        except Exception as e:
            QMessageBox.critical(self, "Rename failed", str(e))
            return

        update_photo_path(self.conn, photo_id, str(new_path))
        self.reload_gallery()

    def open_photo_viewer(self, item: QListWidgetItem):
        path_str = item.data(Qt.UserRole + 1)
        if not path_str:
            return
        if item.data(Qt.UserRole + 2):
            paths = self._event1_paths()
            index = int(item.data(Qt.UserRole + 3) or 0)
            if paths:
                dlg = ImageViewerDialog(paths, index, self)
                dlg.exec()
            return

        rows = list_photos(self.conn)
        paths = [Path(r["path"]) for r in rows if Path(r["path"]).exists()]
        try:
            index = paths.index(Path(path_str))
        except ValueError:
            index = 0
        if not paths:
            QMessageBox.warning(self, "Missing file", "That image file is missing.")
            return
        dlg = ImageViewerDialog(paths, index, self)
        dlg.exec()
