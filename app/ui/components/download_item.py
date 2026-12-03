"""
DownloadItemWidget — card widget representing one download task.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QDrag, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from app.models.download_task import DownloadTask
from app.utils.i18n import tr

# MIME type used for queue drag-and-drop reordering
QUEUE_DRAG_MIME = "application/x-tubegrab-task-id"


class _DragHandle(QLabel):
    """Grip icon that initiates a drag-reorder operation on its parent item."""

    def __init__(self, parent: "DownloadItemWidget") -> None:
        super().__init__("⠿", parent)
        self.setObjectName("dragHandle")
        self.setFixedWidth(16)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip(tr("Drag to reorder"))
        self._drag_start: QPoint | None = None

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._drag_start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            delta = (event.position().toPoint() - self._drag_start).manhattanLength()
            if delta >= QApplication.startDragDistance():
                self._do_drag()
                self._drag_start = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._drag_start = None
        super().mouseReleaseEvent(event)

    def _do_drag(self) -> None:
        parent_item = self.parent()
        if not isinstance(parent_item, DownloadItemWidget):
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(QUEUE_DRAG_MIME, parent_item.task_id.encode("utf-8"))
        drag.setMimeData(mime)
        pixmap = parent_item.grab()
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                min(pixmap.width(), 420),
                pixmap.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            drag.setPixmap(scaled)
            drag.setHotSpot(QPoint(20, scaled.height() // 2))
        drag.exec(Qt.DropAction.MoveAction)


class DownloadItemWidget(QFrame):
    cancel_requested = Signal(str)
    open_file_requested = Signal(str)
    retry_requested = Signal(str)
    move_top_requested = Signal(str)
    move_bottom_requested = Signal(str)

    def __init__(self, task: DownloadTask, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("downloadItem")
        self._task_id = task.task_id
        self._file_path = ""
        self._build_ui()
        self.update_task(task)

    @property
    def task_id(self) -> str:
        return self._task_id

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 8, 10, 8)
        outer.setSpacing(8)

        # Drag handle (shown only for pending items)
        self._drag_handle = _DragHandle(self)
        outer.addWidget(self._drag_handle)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setObjectName("thumbnailLabel")
        self._thumb_lbl.setFixedSize(80, 45)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setText("…")
        outer.addWidget(self._thumb_lbl)

        info_col = QVBoxLayout()
        info_col.setSpacing(3)
        info_col.setContentsMargins(0, 0, 0, 0)

        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("infoTitle")
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        info_col.addWidget(self._title_lbl)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        info_col.addWidget(self._progress_bar)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        self._speed_lbl = QLabel()
        self._speed_lbl.setObjectName("infoMeta")
        stats_row.addWidget(self._speed_lbl)

        self._eta_lbl = QLabel()
        self._eta_lbl.setObjectName("infoMeta")
        stats_row.addWidget(self._eta_lbl)

        self._size_lbl = QLabel()
        self._size_lbl.setObjectName("infoMeta")
        stats_row.addWidget(self._size_lbl)

        stats_row.addStretch(1)

        self._status_lbl = QLabel()
        self._status_lbl.setObjectName("infoMeta")
        stats_row.addWidget(self._status_lbl)

        info_col.addLayout(stats_row)
        outer.addLayout(info_col, stretch=1)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        btn_col.setContentsMargins(0, 0, 0, 0)

        # Move-to-top / move-to-bottom buttons (pending only)
        move_row = QHBoxLayout()
        move_row.setSpacing(2)
        move_row.setContentsMargins(0, 0, 0, 0)

        self._move_top_btn = QPushButton("▲")
        self._move_top_btn.setObjectName("moveBtn")
        self._move_top_btn.setFixedSize(30, 22)
        self._move_top_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._move_top_btn.setToolTip(tr("Move to top of queue"))
        self._move_top_btn.clicked.connect(lambda: self.move_top_requested.emit(self._task_id))
        move_row.addWidget(self._move_top_btn)

        self._move_bottom_btn = QPushButton("▼")
        self._move_bottom_btn.setObjectName("moveBtn")
        self._move_bottom_btn.setFixedSize(30, 22)
        self._move_bottom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._move_bottom_btn.setToolTip(tr("Move to bottom of queue"))
        self._move_bottom_btn.clicked.connect(
            lambda: self.move_bottom_requested.emit(self._task_id)
        )
        move_row.addWidget(self._move_bottom_btn)
        btn_col.addLayout(move_row)

        self._cancel_btn = QPushButton(tr("Cancel"))
        self._cancel_btn.setObjectName("iconButton")
        self._cancel_btn.setFixedWidth(64)
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self._task_id))
        btn_col.addWidget(self._cancel_btn)

        self._open_btn = QPushButton(tr("Open File"))
        self._open_btn.setObjectName("iconButton")
        self._open_btn.setFixedWidth(64)
        self._open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_btn.clicked.connect(lambda: self.open_file_requested.emit(self._file_path))
        self._open_btn.setVisible(False)
        btn_col.addWidget(self._open_btn)

        self._retry_btn = QPushButton(tr("Retry"))
        self._retry_btn.setObjectName("iconButton")
        self._retry_btn.setFixedWidth(64)
        self._retry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._retry_btn.clicked.connect(lambda: self.retry_requested.emit(self._task_id))
        self._retry_btn.setVisible(False)
        btn_col.addWidget(self._retry_btn)

        btn_col.addStretch(1)
        outer.addLayout(btn_col)

    def update_task(self, task: DownloadTask) -> None:
        """Refresh all UI elements from the given task snapshot."""
        title = task.video_info.title
        fm = self._title_lbl.fontMetrics()
        elided = fm.elidedText(title, Qt.TextElideMode.ElideRight, self._title_lbl.width() or 400)
        self._title_lbl.setText(elided)

        self._progress_bar.setValue(int(task.progress))

        self._speed_lbl.setText(task.speed or "")
        self._eta_lbl.setText(tr("ETA: {}").format(task.eta) if task.eta else "")

        if task.downloaded_bytes > 0:
            self._size_lbl.setText(f"{_fmt_bytes(task.downloaded_bytes)} / {task.total_bytes_str}")
        else:
            self._size_lbl.setText("")

        status_key = task.status.capitalize()
        self._status_lbl.setText(tr(status_key))

        is_pending = task.status == "pending"
        is_active = task.status in ("pending", "downloading")
        is_done = task.status == "completed"
        is_failed = task.status == "failed"

        self._drag_handle.setVisible(is_pending)
        self._move_top_btn.setVisible(is_pending)
        self._move_bottom_btn.setVisible(is_pending)
        self._cancel_btn.setVisible(is_active)
        self._open_btn.setVisible(is_done)
        self._retry_btn.setVisible(is_failed)

        if is_done:
            self._file_path = task.output_file or os.path.join(task.save_path, task.video_info.title)

        if task.error_message and is_failed:
            self._status_lbl.setToolTip(task.error_message)

        self._task_id = task.task_id

    def retranslate_ui(self) -> None:
        """Update static button labels for the active language."""
        self._cancel_btn.setText(tr("Cancel"))
        self._open_btn.setText(tr("Open File"))
        self._retry_btn.setText(tr("Retry"))
        self._drag_handle.setToolTip(tr("Drag to reorder"))
        self._move_top_btn.setToolTip(tr("Move to top of queue"))
        self._move_bottom_btn.setToolTip(tr("Move to bottom of queue"))

    def set_thumbnail(self, pixmap: QPixmap) -> None:
        scaled = pixmap.scaled(
            80, 45,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._thumb_lbl.setPixmap(scaled)


def _fmt_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
