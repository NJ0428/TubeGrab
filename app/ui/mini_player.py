"""
MiniPlayer — compact floating download progress window for TubeGrab.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QPoint, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.download_manager import DownloadManager
from app.models.download_task import DownloadTask
from app.utils.i18n import tr
from app.utils.logger import get_logger

logger = get_logger("ui.mini_player")


class _TitleBar(QWidget):
    """Draggable custom title bar for the frameless MiniPlayer window."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("miniTitleBar")
        self.setFixedHeight(38)
        self._drag_start: QPoint | None = None

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = (
                event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            )
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._drag_start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_start)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._drag_start = None
        super().mouseReleaseEvent(event)


class MiniDownloadRow(QFrame):
    """Compact representation of a single download task."""

    def __init__(self, task: DownloadTask, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("miniDownloadRow")
        self._task_id = task.task_id
        self._build_ui()
        self.update_task(task)

    @property
    def task_id(self) -> str:
        return self._task_id

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 5)
        layout.setSpacing(3)

        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("miniRowTitle")
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self._title_lbl)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(5)
        self._progress_bar.setTextVisible(False)
        layout.addWidget(self._progress_bar)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        meta_row.setContentsMargins(0, 0, 0, 0)

        self._speed_lbl = QLabel()
        self._speed_lbl.setObjectName("miniRowMeta")
        meta_row.addWidget(self._speed_lbl)

        self._eta_lbl = QLabel()
        self._eta_lbl.setObjectName("miniRowMeta")
        meta_row.addWidget(self._eta_lbl)

        meta_row.addStretch(1)

        self._status_lbl = QLabel()
        self._status_lbl.setObjectName("miniRowStatus")
        meta_row.addWidget(self._status_lbl)

        layout.addLayout(meta_row)

    def update_task(self, task: DownloadTask) -> None:
        title = task.video_info.title
        fm = self._title_lbl.fontMetrics()
        elided = fm.elidedText(title, Qt.TextElideMode.ElideRight, self._title_lbl.width() or 290)
        self._title_lbl.setText(elided)
        self._progress_bar.setValue(int(task.progress))
        self._speed_lbl.setText(task.speed or "")
        self._eta_lbl.setText(tr("ETA: {}").format(task.eta) if task.eta else "")
        self._status_lbl.setText(tr(task.status.capitalize()))


class MiniPlayer(QWidget):
    """Small floating window showing download progress.

    Signals:
        expand_requested: Emitted when the user wants to return to the main window.
    """

    expand_requested: Signal = Signal()

    def __init__(
        self,
        download_manager: DownloadManager,
        parent: QWidget | None = None,
    ) -> None:
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        super().__init__(parent, flags)
        self.setObjectName("miniPlayer")
        self.setWindowTitle("TubeGrab Mini")
        self.setMinimumWidth(340)
        self.setMaximumWidth(400)
        self._download_manager = download_manager
        self._rows: dict[str, MiniDownloadRow] = {}
        self._first_show = True
        self._build_ui()
        self._connect_signals()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Title bar ──────────────────────────────────────────────────
        self._title_bar = _TitleBar(self)
        tb_layout = QHBoxLayout(self._title_bar)
        tb_layout.setContentsMargins(12, 0, 6, 0)
        tb_layout.setSpacing(2)

        self._app_title_lbl = QLabel("TubeGrab")
        self._app_title_lbl.setObjectName("miniAppTitle")
        tb_layout.addWidget(self._app_title_lbl)

        tb_layout.addStretch(1)

        self._stats_lbl = QLabel()
        self._stats_lbl.setObjectName("miniStats")
        tb_layout.addWidget(self._stats_lbl)

        # Pin (always on top) button
        self._pin_btn = QPushButton("📌")
        self._pin_btn.setObjectName("miniControlBtn")
        self._pin_btn.setFixedSize(28, 28)
        self._pin_btn.setCheckable(True)
        self._pin_btn.setToolTip(tr("Always on top"))
        self._pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pin_btn.clicked.connect(self._on_pin_toggled)
        tb_layout.addWidget(self._pin_btn)

        # Expand button — returns to main window
        self._expand_btn = QPushButton("⬜")
        self._expand_btn.setObjectName("miniControlBtn")
        self._expand_btn.setFixedSize(28, 28)
        self._expand_btn.setToolTip(tr("Return to main window"))
        self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._expand_btn.clicked.connect(self.expand_requested.emit)
        tb_layout.addWidget(self._expand_btn)

        # Close button — also returns to main window
        self._close_btn = QPushButton("✕")
        self._close_btn.setObjectName("miniCloseBtn")
        self._close_btn.setFixedSize(28, 28)
        self._close_btn.setToolTip(tr("Close mini player"))
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.clicked.connect(self.expand_requested.emit)
        tb_layout.addWidget(self._close_btn)

        root.addWidget(self._title_bar)

        # Separator line
        sep = QFrame()
        sep.setObjectName("miniSeparator")
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        root.addWidget(sep)

        # ── Download list ──────────────────────────────────────────────
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setMinimumHeight(60)
        self._scroll.setMaximumHeight(380)

        self._list_widget = QWidget()
        self._list_widget.setObjectName("miniListWidget")
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(6, 6, 6, 6)
        self._list_layout.setSpacing(4)
        self._list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._empty_lbl = QLabel(tr("No active downloads"))
        self._empty_lbl.setObjectName("miniEmptyLabel")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._list_layout.addWidget(self._empty_lbl)

        self._scroll.setWidget(self._list_widget)
        root.addWidget(self._scroll)

    def _connect_signals(self) -> None:
        dm = self._download_manager
        dm.task_queued.connect(self._on_task_queued)
        dm.task_progress.connect(self._on_task_progress)
        dm.task_finished.connect(self._on_task_finished)
        dm.task_failed.connect(self._on_task_failed)
        dm.task_cancelled.connect(self._on_task_cancelled)
        dm.queue_changed.connect(self._on_queue_changed)

    # ------------------------------------------------------------------
    # Slots — DownloadManager signals
    # ------------------------------------------------------------------

    def _on_task_queued(self, task_id: str) -> None:
        task = self._download_manager.get_task(task_id)
        if task is not None and task_id not in self._rows:
            self._add_row(task)

    def _on_task_progress(
        self,
        task_id: str,
        pct: float,
        speed: str,
        eta: str,
        dl: int,
        total: int,
    ) -> None:
        task = self._download_manager.get_task(task_id)
        if task is None:
            return
        row = self._rows.get(task_id)
        if row is not None:
            row.update_task(task)
        elif task.status in ("downloading", "pending"):
            self._add_row(task)

    def _on_task_finished(self, task_id: str, _file_path: str) -> None:
        task = self._download_manager.get_task(task_id)
        row = self._rows.get(task_id)
        if row is not None and task is not None:
            row.update_task(task)
        QTimer.singleShot(3000, lambda: self._remove_row(task_id))

    def _on_task_failed(self, task_id: str, _msg: str) -> None:
        task = self._download_manager.get_task(task_id)
        row = self._rows.get(task_id)
        if row is not None and task is not None:
            row.update_task(task)
        QTimer.singleShot(5000, lambda: self._remove_row(task_id))

    def _on_task_cancelled(self, task_id: str) -> None:
        self._remove_row(task_id)

    def _on_queue_changed(self, total: int, active: int, pending: int) -> None:
        completed = max(0, total - active - pending)
        self._stats_lbl.setText(tr("↓{} ✓{}").format(active, completed))

    # ------------------------------------------------------------------
    # Row management
    # ------------------------------------------------------------------

    def _add_row(self, task: DownloadTask) -> None:
        self._empty_lbl.setVisible(False)
        row = MiniDownloadRow(task)
        self._rows[task.task_id] = row
        self._list_layout.addWidget(row)
        self.adjustSize()

    def _remove_row(self, task_id: str) -> None:
        row = self._rows.pop(task_id, None)
        if row is not None:
            self._list_layout.removeWidget(row)
            row.setParent(None)
            row.deleteLater()
        if not self._rows:
            self._empty_lbl.setVisible(True)
        self.adjustSize()

    # ------------------------------------------------------------------
    # Pin (always on top) toggle
    # ------------------------------------------------------------------

    def _on_pin_toggled(self, checked: bool) -> None:
        flags = self.windowFlags()
        if checked:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def sync_existing_tasks(self) -> None:
        """Add rows for tasks already in the queue (called when first opened)."""
        for task in self._download_manager.get_all_tasks():
            if task.status in ("downloading", "pending") and task.task_id not in self._rows:
                self._add_row(task)
        self._empty_lbl.setVisible(len(self._rows) == 0)

    def retranslate_ui(self) -> None:
        self._pin_btn.setToolTip(tr("Always on top"))
        self._expand_btn.setToolTip(tr("Return to main window"))
        self._close_btn.setToolTip(tr("Close mini player"))
        self._empty_lbl.setText(tr("No active downloads"))

    # ------------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        if self._first_show:
            self._first_show = False
            self.adjustSize()
            screen = QApplication.primaryScreen()
            if screen:
                geom = screen.availableGeometry()
                x = geom.right() - self.width() - 20
                y = geom.bottom() - self.height() - 20
                self.move(x, y)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        # Closing the mini player window returns to the main window
        event.ignore()
        self.expand_requested.emit()
