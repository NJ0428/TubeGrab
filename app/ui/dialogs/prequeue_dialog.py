"""
PreQueueDialog — pre-load multiple URLs, preview metadata, then start downloads.

사용자가 여러 URL을 미리 추가하고 메타데이터를 확인한 뒤
한 번에 다운로드를 시작할 수 있는 사전 큐 다이얼로그.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from app.models.video import VideoInfo
from app.utils.config import Config
from app.utils.i18n import tr
from app.utils.logger import get_logger
from app.utils.validators import is_valid_url
from app.workers.metadata_worker import MetadataWorker

logger = get_logger("ui.dialogs.prequeue")


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class _PreQueueEntry:
    url: str
    status: str = "fetching"   # "fetching" | "ready" | "error"
    video_info: Optional[VideoInfo] = None
    error_msg: str = ""


# ---------------------------------------------------------------------------
# Thumbnail loader
# ---------------------------------------------------------------------------

class _ThumbnailLoader(QThread):
    """Downloads a thumbnail image in a background thread."""

    finished: Signal = Signal(str, bytes)  # (url, image_data)

    def __init__(self, url: str, thumb_url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url
        self._thumb_url = thumb_url

    def run(self) -> None:
        try:
            import httpx
            resp = httpx.get(self._thumb_url, timeout=10, follow_redirects=True)
            if resp.status_code == 200:
                self.finished.emit(self._url, bytes(resp.content))
        except Exception as exc:
            logger.debug("Thumbnail load failed for %s: %s", self._url, exc)


# ---------------------------------------------------------------------------
# Individual item widget
# ---------------------------------------------------------------------------

class _PreQueueItemWidget(QFrame):
    """Widget representing one pre-queued URL with its metadata state."""

    remove_requested: Signal = Signal(str)    # url
    move_up_requested: Signal = Signal(str)   # url
    move_down_requested: Signal = Signal(str) # url

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url
        self.setObjectName("downloadItem")
        self._build_ui()
        self._set_fetching()

    @property
    def url(self) -> str:
        return self._url

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Thumbnail placeholder
        self._thumb_lbl = QLabel()
        self._thumb_lbl.setObjectName("thumbnailLabel")
        self._thumb_lbl.setFixedSize(64, 36)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setText("…")
        layout.addWidget(self._thumb_lbl)

        # Info column
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        info_col.setContentsMargins(0, 0, 0, 0)

        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("infoTitle")
        self._title_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        info_col.addWidget(self._title_lbl)

        self._meta_lbl = QLabel()
        self._meta_lbl.setObjectName("infoMeta")
        info_col.addWidget(self._meta_lbl)

        layout.addLayout(info_col, stretch=1)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        btn_row.setContentsMargins(0, 0, 0, 0)

        self._up_btn = QPushButton("▲")
        self._up_btn.setObjectName("moveBtn")
        self._up_btn.setFixedSize(28, 28)
        self._up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._up_btn.setToolTip(tr("Move up"))
        self._up_btn.clicked.connect(lambda: self.move_up_requested.emit(self._url))
        btn_row.addWidget(self._up_btn)

        self._down_btn = QPushButton("▼")
        self._down_btn.setObjectName("moveBtn")
        self._down_btn.setFixedSize(28, 28)
        self._down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._down_btn.setToolTip(tr("Move down"))
        self._down_btn.clicked.connect(lambda: self.move_down_requested.emit(self._url))
        btn_row.addWidget(self._down_btn)

        self._remove_btn = QPushButton("✕")
        self._remove_btn.setObjectName("iconButton")
        self._remove_btn.setFixedSize(28, 28)
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.setToolTip(tr("Remove"))
        self._remove_btn.clicked.connect(lambda: self.remove_requested.emit(self._url))
        btn_row.addWidget(self._remove_btn)

        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    # State update helpers
    # ------------------------------------------------------------------

    def _set_fetching(self) -> None:
        url_short = self._url[:70] + ("…" if len(self._url) > 70 else "")
        self._title_lbl.setText(url_short)
        self._meta_lbl.setText(tr("Fetching…"))
        self._meta_lbl.setStyleSheet("color: #a0a0b0;")

    def set_ready(self, video_info: VideoInfo) -> None:
        fm = self._title_lbl.fontMetrics()
        elided = fm.elidedText(
            video_info.title, Qt.TextElideMode.ElideRight,
            self._title_lbl.width() or 500,
        )
        self._title_lbl.setText(elided)

        parts: list[str] = []
        if video_info.channel:
            parts.append(video_info.channel)
        if video_info.duration:
            parts.append(video_info.duration_str)
        self._meta_lbl.setText("  •  ".join(parts) if parts else "")
        self._meta_lbl.setStyleSheet("")

    def set_error(self, error_msg: str) -> None:
        url_short = self._url[:70] + ("…" if len(self._url) > 70 else "")
        self._title_lbl.setText(url_short)
        self._meta_lbl.setText(tr("Error: {}").format(error_msg[:100]))
        self._meta_lbl.setStyleSheet("color: #e94560;")

    def set_thumbnail(self, pixmap: QPixmap) -> None:
        scaled = pixmap.scaled(
            64, 36,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._thumb_lbl.setPixmap(scaled)

    def set_move_enabled(self, up: bool, down: bool) -> None:
        self._up_btn.setEnabled(up)
        self._down_btn.setEnabled(down)

    def retranslate_ui(self) -> None:
        self._up_btn.setToolTip(tr("Move up"))
        self._down_btn.setToolTip(tr("Move down"))
        self._remove_btn.setToolTip(tr("Remove"))
        # Refresh meta label text for "Fetching…" string if still fetching
        if self._meta_lbl.text() in ("Fetching…", "가져오는 중…"):
            self._meta_lbl.setText(tr("Fetching…"))


# ---------------------------------------------------------------------------
# Main dialog
# ---------------------------------------------------------------------------

class PreQueueDialog(QDialog):
    """Pre-queue dialog: add URLs, preview metadata, reorder/remove, then download."""

    # Emitted when user clicks Start Downloads.
    # Args: (video_infos, resolution, fmt, save_path, save_thumbnail, thumbnail_only)
    download_requested: Signal = Signal(list, str, str, str, bool, bool)

    def __init__(self, config: Config, parent=None) -> None:
        super().__init__(parent)
        self._config = config

        self.setWindowTitle(tr("Pre-Queue"))
        self.setMinimumSize(700, 560)
        self.resize(760, 620)

        # Ordered entries and per-URL widgets/workers
        self._entries: list[_PreQueueEntry] = []
        self._widgets: dict[str, _PreQueueItemWidget] = {}
        self._metadata_workers: dict[str, MetadataWorker] = {}
        self._thumb_loaders: dict[str, _ThumbnailLoader] = {}

        self._build_ui()
        self._connect_signals()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(10)

        # Header
        title_lbl = QLabel(tr("PRE-QUEUE"))
        title_lbl.setObjectName("sectionLabel")
        root.addWidget(title_lbl)

        info_lbl = QLabel(
            tr("Add URLs to preview metadata, then start downloads all at once.")
        )
        info_lbl.setObjectName("infoMeta")
        root.addWidget(info_lbl)

        # URL input row
        url_row = QHBoxLayout()
        url_row.setSpacing(8)

        self._url_input = QLineEdit()
        self._url_input.setObjectName("savePathInput")
        self._url_input.setPlaceholderText(tr("Enter YouTube URL…"))
        url_row.addWidget(self._url_input)

        self._add_btn = QPushButton(tr("Add"))
        self._add_btn.setObjectName("fetchButton")
        self._add_btn.setFixedWidth(70)
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        url_row.addWidget(self._add_btn)

        self._paste_all_btn = QPushButton(tr("Paste All"))
        self._paste_all_btn.setObjectName("iconButton")
        self._paste_all_btn.setFixedWidth(90)
        self._paste_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._paste_all_btn.setToolTip(tr("Paste all URLs from clipboard (one per line)"))
        url_row.addWidget(self._paste_all_btn)

        root.addLayout(url_row)

        # Items scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setObjectName("mainScrollArea")

        self._list_widget = QWidget()
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(4)
        self._list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._empty_lbl = QLabel(tr("No URLs added yet."))
        self._empty_lbl.setObjectName("infoMeta")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._list_layout.addWidget(self._empty_lbl)

        self._scroll.setWidget(self._list_widget)
        self._scroll.setMinimumHeight(220)
        root.addWidget(self._scroll, stretch=1)

        # Queue status label
        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("infoMeta")
        root.addWidget(self._status_lbl)

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)

        # Download options
        opts_row = QHBoxLayout()
        opts_row.setSpacing(10)

        self._res_lbl = QLabel(tr("Resolution:"))
        opts_row.addWidget(self._res_lbl)

        self._resolution_combo = QComboBox()
        self._resolution_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self._resolution_combo.setFixedWidth(130)
        self._resolution_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        default_res = (self._config.get("default_resolution") or "best").lower()
        for i in range(self._resolution_combo.count()):
            if self._resolution_combo.itemText(i).lower() == default_res:
                self._resolution_combo.setCurrentIndex(i)
                break
        opts_row.addWidget(self._resolution_combo)

        opts_row.addSpacerItem(
            QSpacerItem(16, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        )

        self._fmt_lbl = QLabel(tr("Format:"))
        opts_row.addWidget(self._fmt_lbl)

        self._format_combo = QComboBox()
        self._format_combo.addItems(["MP4", "WEBM", "MP3", "M4A"])
        self._format_combo.setFixedWidth(100)
        self._format_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        default_fmt = (self._config.get("default_format") or "mp4").upper()
        for i in range(self._format_combo.count()):
            if self._format_combo.itemText(i) == default_fmt:
                self._format_combo.setCurrentIndex(i)
                break
        opts_row.addWidget(self._format_combo)

        opts_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        root.addLayout(opts_row)

        # Thumbnail options
        thumb_row = QHBoxLayout()
        thumb_row.setSpacing(10)

        self._thumb_lbl_opt = QLabel(tr("Thumbnail:"))
        thumb_row.addWidget(self._thumb_lbl_opt)

        self._save_thumbnail_check = QCheckBox(tr("Save thumbnail (.jpg)"))
        self._save_thumbnail_check.setChecked(bool(self._config.get("save_thumbnail")))
        thumb_row.addWidget(self._save_thumbnail_check)

        self._thumbnail_only_check = QCheckBox(tr("Thumbnail only"))
        self._thumbnail_only_check.setChecked(bool(self._config.get("thumbnail_only")))
        thumb_row.addWidget(self._thumbnail_only_check)

        thumb_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        root.addLayout(thumb_row)

        if bool(self._config.get("thumbnail_only")):
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)

        # Save path
        path_row = QHBoxLayout()
        path_row.setSpacing(8)

        self._path_lbl = QLabel(tr("Save to:"))
        path_row.addWidget(self._path_lbl)

        self._save_path_input = QLineEdit()
        self._save_path_input.setObjectName("savePathInput")
        self._save_path_input.setPlaceholderText(tr("Select download folder…"))
        default_path = self._config.get("download_path") or str(
            Path.home() / "Downloads"
        )
        self._save_path_input.setText(default_path)
        path_row.addWidget(self._save_path_input)

        self._browse_btn = QPushButton(tr("Browse…"))
        self._browse_btn.setObjectName("iconButton")
        self._browse_btn.setFixedWidth(80)
        self._browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._browse_btn.setToolTip(tr("Choose download folder"))
        path_row.addWidget(self._browse_btn)
        root.addLayout(path_row)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self._clear_all_btn = QPushButton(tr("Clear All"))
        self._clear_all_btn.setObjectName("iconButton")
        self._clear_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_all_btn.setEnabled(False)
        btn_row.addWidget(self._clear_all_btn)

        btn_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._download_btn = QPushButton(tr("Start Downloads ({})").format(0))
        self._download_btn.setObjectName("downloadButton")
        self._download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._download_btn.setEnabled(False)
        btn_row.addWidget(self._download_btn)

        cancel_btn = QPushButton(tr("Cancel"))
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        root.addLayout(btn_row)

    def _connect_signals(self) -> None:
        self._add_btn.clicked.connect(self._on_add_url)
        self._url_input.returnPressed.connect(self._on_add_url)
        self._paste_all_btn.clicked.connect(self._on_paste_all)
        self._browse_btn.clicked.connect(self._on_browse)
        self._clear_all_btn.clicked.connect(self._on_clear_all)
        self._download_btn.clicked.connect(self._on_start_downloads)
        self._save_thumbnail_check.toggled.connect(self._on_save_thumbnail_changed)
        self._thumbnail_only_check.toggled.connect(self._on_thumbnail_only_changed)

    # ------------------------------------------------------------------
    # Item management
    # ------------------------------------------------------------------

    def _add_url(self, url: str) -> None:
        """Validate and add a single URL to the pre-queue."""
        url = url.strip()
        if not url or not is_valid_url(url):
            return
        if any(e.url == url for e in self._entries):
            return  # duplicate

        entry = _PreQueueEntry(url=url)
        self._entries.append(entry)

        widget = _PreQueueItemWidget(url, parent=self._list_widget)
        widget.remove_requested.connect(self._on_remove)
        widget.move_up_requested.connect(self._on_move_up)
        widget.move_down_requested.connect(self._on_move_down)
        self._widgets[url] = widget

        if len(self._entries) == 1:
            self._empty_lbl.setVisible(False)

        self._list_layout.addWidget(widget)
        self._update_move_buttons()
        self._update_status()

        # Start metadata fetch
        worker = MetadataWorker(url, parent=self)
        worker.finished.connect(
            lambda vi, u=url: self._on_metadata_finished(u, vi)
        )
        worker.error.connect(
            lambda err, u=url: self._on_metadata_error(u, err)
        )
        self._metadata_workers[url] = worker
        worker.start()
        logger.debug("Pre-queue: metadata fetch started for %s", url)

    def _on_remove(self, url: str) -> None:
        """Remove a URL from the pre-queue and cancel its workers."""
        entry = next((e for e in self._entries if e.url == url), None)
        if entry is None:
            return
        self._entries.remove(entry)

        # Cancel metadata worker
        worker = self._metadata_workers.pop(url, None)
        if worker and worker.isRunning():
            worker.finished.disconnect()
            worker.error.disconnect()
            worker.quit()
            worker.wait(2000)

        # Cancel thumbnail loader
        loader = self._thumb_loaders.pop(url, None)
        if loader and loader.isRunning():
            loader.finished.disconnect()
            loader.quit()
            loader.wait(1000)

        widget = self._widgets.pop(url, None)
        if widget:
            self._list_layout.removeWidget(widget)
            widget.deleteLater()

        if not self._entries:
            self._empty_lbl.setVisible(True)

        self._update_move_buttons()
        self._update_status()

    def _on_move_up(self, url: str) -> None:
        idx = next((i for i, e in enumerate(self._entries) if e.url == url), -1)
        if idx <= 0:
            return
        self._entries[idx], self._entries[idx - 1] = (
            self._entries[idx - 1],
            self._entries[idx],
        )
        self._rebuild_list_layout()

    def _on_move_down(self, url: str) -> None:
        idx = next((i for i, e in enumerate(self._entries) if e.url == url), -1)
        if idx < 0 or idx >= len(self._entries) - 1:
            return
        self._entries[idx], self._entries[idx + 1] = (
            self._entries[idx + 1],
            self._entries[idx],
        )
        self._rebuild_list_layout()

    def _rebuild_list_layout(self) -> None:
        """Re-add item widgets in the current _entries order."""
        # Detach all item widgets from layout (keep empty_lbl)
        for i in range(self._list_layout.count() - 1, -1, -1):
            item = self._list_layout.itemAt(i)
            if item and item.widget() and item.widget() is not self._empty_lbl:
                self._list_layout.removeWidget(item.widget())

        # Re-attach in sorted order
        for entry in self._entries:
            w = self._widgets.get(entry.url)
            if w:
                self._list_layout.addWidget(w)

        self._update_move_buttons()

    def _update_move_buttons(self) -> None:
        last = len(self._entries) - 1
        for i, entry in enumerate(self._entries):
            w = self._widgets.get(entry.url)
            if w:
                w.set_move_enabled(up=(i > 0), down=(i < last))

    def _update_status(self) -> None:
        total = len(self._entries)
        ready = sum(1 for e in self._entries if e.status == "ready")
        fetching = sum(1 for e in self._entries if e.status == "fetching")
        error = sum(1 for e in self._entries if e.status == "error")

        if total == 0:
            self._status_lbl.setText("")
        else:
            parts: list[str] = []
            if ready:
                parts.append(tr("{} ready").format(ready))
            if fetching:
                parts.append(tr("{} fetching…").format(fetching))
            if error:
                parts.append(tr("{} error").format(error))
            self._status_lbl.setText(
                tr("{} items").format(total) + "  —  " + ",  ".join(parts)
            )

        self._clear_all_btn.setEnabled(total > 0)
        self._download_btn.setText(tr("Start Downloads ({})").format(ready))
        self._download_btn.setEnabled(ready > 0)

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _on_add_url(self) -> None:
        url = self._url_input.text().strip()
        if url:
            self._add_url(url)
            self._url_input.clear()

    def _on_paste_all(self) -> None:
        """Paste all lines from clipboard; each valid URL is added."""
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        added = 0
        for line in text.splitlines():
            stripped = line.strip()
            if stripped and is_valid_url(stripped):
                self._add_url(stripped)
                added += 1
        logger.debug("Pre-queue: paste-all added %d URL(s)", added)

    def _on_browse(self) -> None:
        current = self._save_path_input.text() or str(Path.home() / "Downloads")
        folder = QFileDialog.getExistingDirectory(
            self,
            tr("Select Download Folder"),
            current,
            QFileDialog.Option.ShowDirsOnly,
        )
        if folder:
            self._save_path_input.setText(folder)

    def _on_clear_all(self) -> None:
        """Remove all items from the pre-queue."""
        for url in list(self._widgets.keys()):
            self._on_remove(url)

    def _on_save_thumbnail_changed(self, checked: bool) -> None:
        if not checked:
            self._thumbnail_only_check.setChecked(False)

    def _on_thumbnail_only_changed(self, checked: bool) -> None:
        if checked:
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)
        else:
            self._save_thumbnail_check.setEnabled(True)

    def _on_start_downloads(self) -> None:
        """Emit download_requested for all ready items and close the dialog."""
        ready_infos = [
            e.video_info
            for e in self._entries
            if e.status == "ready" and e.video_info is not None
        ]
        if not ready_infos:
            return

        resolution = self._resolution_combo.currentText()
        fmt = self._format_combo.currentText()
        save_path = self._save_path_input.text().strip()
        save_thumbnail = self._save_thumbnail_check.isChecked()
        thumbnail_only = self._thumbnail_only_check.isChecked()

        self.download_requested.emit(
            ready_infos, resolution, fmt, save_path, save_thumbnail, thumbnail_only
        )
        self.accept()

    def _on_metadata_finished(self, url: str, video_info: VideoInfo) -> None:
        entry = next((e for e in self._entries if e.url == url), None)
        if entry is None:
            return
        entry.status = "ready"
        entry.video_info = video_info

        w = self._widgets.get(url)
        if w:
            w.set_ready(video_info)

        self._metadata_workers.pop(url, None)
        self._update_status()
        logger.debug("Pre-queue: metadata ready for %s — %s", url, video_info.title)

        # Start thumbnail load
        if video_info.thumbnail_url:
            loader = _ThumbnailLoader(url, video_info.thumbnail_url, parent=self)
            loader.finished.connect(self._on_thumbnail_loaded)
            self._thumb_loaders[url] = loader
            loader.start()

    def _on_metadata_error(self, url: str, error_msg: str) -> None:
        entry = next((e for e in self._entries if e.url == url), None)
        if entry is None:
            return
        entry.status = "error"
        entry.error_msg = error_msg

        w = self._widgets.get(url)
        if w:
            w.set_error(error_msg)

        self._metadata_workers.pop(url, None)
        self._update_status()
        logger.debug("Pre-queue: metadata error for %s: %s", url, error_msg)

    def _on_thumbnail_loaded(self, url: str, image_data: bytes) -> None:
        self._thumb_loaders.pop(url, None)
        w = self._widgets.get(url)
        if not w:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(image_data):
            w.set_thumbnail(pixmap)

    # ------------------------------------------------------------------
    # Cleanup & retranslation
    # ------------------------------------------------------------------

    def done(self, result: int) -> None:
        """Clean up all running workers before closing."""
        self._cleanup_workers()
        super().done(result)

    def _cleanup_workers(self) -> None:
        for worker in list(self._metadata_workers.values()):
            if worker.isRunning():
                worker.finished.disconnect()
                worker.error.disconnect()
                worker.quit()
                worker.wait(2000)
        self._metadata_workers.clear()

        for loader in list(self._thumb_loaders.values()):
            if loader.isRunning():
                loader.finished.disconnect()
                loader.quit()
                loader.wait(1000)
        self._thumb_loaders.clear()

    def retranslate_ui(self) -> None:
        """Update all UI text to the currently active language."""
        self.setWindowTitle(tr("Pre-Queue"))
        self._res_lbl.setText(tr("Resolution:"))
        self._fmt_lbl.setText(tr("Format:"))
        self._thumb_lbl_opt.setText(tr("Thumbnail:"))
        self._save_thumbnail_check.setText(tr("Save thumbnail (.jpg)"))
        self._thumbnail_only_check.setText(tr("Thumbnail only"))
        self._path_lbl.setText(tr("Save to:"))
        self._save_path_input.setPlaceholderText(tr("Select download folder…"))
        self._browse_btn.setText(tr("Browse…"))
        self._browse_btn.setToolTip(tr("Choose download folder"))
        self._add_btn.setText(tr("Add"))
        self._paste_all_btn.setText(tr("Paste All"))
        self._paste_all_btn.setToolTip(tr("Paste all URLs from clipboard (one per line)"))
        self._url_input.setPlaceholderText(tr("Enter YouTube URL…"))
        self._clear_all_btn.setText(tr("Clear All"))
        self._empty_lbl.setText(tr("No URLs added yet."))
        self._update_status()

        for w in self._widgets.values():
            w.retranslate_ui()
