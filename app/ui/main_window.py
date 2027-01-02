"""
TubeGrab – Main Application Window (Phase 4)
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QCursor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QFont,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStatusBar,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from app.core.download_manager import DownloadManager
from app.core.ffmpeg import find_ffmpeg
from app.core.updater import get_ytdlp_version  # noqa: F401 — used in type hints / runtime
from app.workers.update_worker import UpdateWorker
from app.core.history import HistoryManager
from app.models.download_task import DownloadTask
from app.models.playlist import PlaylistInfo
from app.models.history_entry import HistoryEntry
from app.models.video import VideoInfo
from app.ui.components.clipboard_banner import ClipboardBanner
from app.ui.components.download_item import QUEUE_DRAG_MIME, DownloadItemWidget
from app.ui.components.progress_card import ProgressCardWidget
from app.ui.components.url_input import UrlInputWidget
from app.ui.components.video_info import VideoInfoWidget
from app.ui.dialogs.about_dialog import AboutDialog
from app.ui.dialogs.batch_dialog import BatchDialog
from app.ui.dialogs.prequeue_dialog import PreQueueDialog
from app.ui.dialogs.bookmark_dialog import BookmarkDialog
from app.ui.dialogs.preset_dialog import PresetDialog
from app.core.bookmark_manager import BookmarkManager
from app.core.preset_manager import PresetManager
from app.ui.dialogs.channel_dialog import ChannelDialog
from app.ui.dialogs.schedule_dialog import ScheduleDialog
from app.ui.dialogs.ffmpeg_dialog import FfmpegWarningDialog
from app.ui.dialogs.history_dialog import HistoryDialog
from app.ui.dialogs.playlist_dialog import PlaylistDialog
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.mini_player import MiniPlayer
from app.ui.tray_icon import TrayIcon
from app.ui.dialogs.subtitle_dialog import SubtitleDialog
from app.ui.dialogs.clip_dialog import ClipDialog
from app.core.subscription_manager import SubscriptionManager
from app.core.schedule_manager import ScheduleManager
from app.workers.schedule_worker import ScheduleWorker
from app.utils.config import Config
from app.utils.i18n import set_language, tr
from app.utils.logger import get_logger
from app.utils.system_theme import SystemThemeWatcher, get_system_theme
from app.utils.validators import is_playlist_url, is_valid_url
from app.workers.metadata_worker import MetadataWorker
from app.workers.playlist_worker import PlaylistWorker

logger = get_logger("ui.main_window")

_STYLES_DIR = Path(__file__).resolve().parents[2] / "assets" / "styles"


class _DownloadListWidget(QWidget):
    """Content widget for the download scroll area.

    Accepts drag-reorder drops carrying ``QUEUE_DRAG_MIME`` data and shows a
    blue indicator line at the insertion point while dragging.
    """

    item_reorder_requested: Signal = Signal(str, int)  # (task_id, layout_index)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._indicator = QFrame(self)
        self._indicator.setObjectName("dropIndicator")
        self._indicator.setFixedHeight(2)
        self._indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._indicator.raise_()
        self._indicator.hide()

    # ------------------------------------------------------------------
    # Drag-and-drop events
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(QUEUE_DRAG_MIME):
            event.acceptProposedAction()
            self._move_indicator(event.position().toPoint())
            self._indicator.show()
            self._indicator.raise_()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(QUEUE_DRAG_MIME):
            event.acceptProposedAction()
            self._move_indicator(event.position().toPoint())
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:  # type: ignore[override]
        self._indicator.hide()

    def dropEvent(self, event) -> None:  # type: ignore[override]
        self._indicator.hide()
        if event.mimeData().hasFormat(QUEUE_DRAG_MIME):
            task_id = bytes(event.mimeData().data(QUEUE_DRAG_MIME)).decode("utf-8")
            target = self._drop_index(event.position().toPoint())
            self.item_reorder_requested.emit(task_id, target)
            event.acceptProposedAction()
        else:
            event.ignore()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if self._indicator.isVisible():
            self._indicator.setFixedWidth(self.width())

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _move_indicator(self, pos) -> None:  # type: ignore[no-untyped-def]
        y = self._indicator_y(pos)
        self._indicator.setGeometry(0, y - 1, self.width(), 2)

    def _indicator_y(self, pos) -> int:
        layout = self.layout()
        if layout is None:
            return 0
        for i in range(layout.count()):
            li = layout.itemAt(i)
            if li is None:
                continue
            w = li.widget()
            if w is None or not w.isVisible():
                continue
            r = w.geometry()
            if pos.y() < r.center().y():
                return r.top()
        # Below all visible widgets — snap to bottom of last visible widget
        for i in range(layout.count() - 1, -1, -1):
            li = layout.itemAt(i)
            if li and li.widget() and li.widget().isVisible():
                return li.widget().geometry().bottom()
        return 0

    def _drop_index(self, pos) -> int:
        layout = self.layout()
        if layout is None:
            return 0
        for i in range(layout.count()):
            li = layout.itemAt(i)
            if li is None:
                continue
            w = li.widget()
            if w is None or not w.isVisible():
                continue
            if pos.y() < w.geometry().center().y():
                return i
        return layout.count()


class _DropOverlay(QWidget):
    """Semi-transparent overlay shown while a dragged item is over the main window."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("dropOverlay")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        self._icon_lbl = QLabel()
        self._icon_lbl.setObjectName("dropOverlayIcon")
        self._icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon_lbl)

        self._text_lbl = QLabel()
        self._text_lbl.setObjectName("dropOverlayText")
        self._text_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._text_lbl)

        self.hide()

    def _fit_to_parent(self) -> None:
        if self.parent():
            self.setGeometry(self.parent().rect())  # type: ignore[union-attr]

    def show_url_mode(self) -> None:
        self._icon_lbl.setText("🔗")
        self._text_lbl.setText(tr("Drop to fetch video info"))
        self._fit_to_parent()
        self.show()
        self.raise_()

    def show_file_mode(self) -> None:
        self._icon_lbl.setText("📄")
        self._text_lbl.setText(tr("Drop .txt file for batch download"))
        self._fit_to_parent()
        self.show()
        self.raise_()

    def show_invalid_mode(self) -> None:
        self._icon_lbl.setText("⚠")
        self._text_lbl.setText(tr("Only YouTube URLs or .txt files supported"))
        self._fit_to_parent()
        self.show()
        self.raise_()


class MainWindow(QMainWindow):
    """Primary application window for TubeGrab."""

    def __init__(self, config: Config | None = None) -> None:
        super().__init__()
        self._config = config or Config()
        self._config.load()
        self._history_manager = HistoryManager()
        self._history_manager.load()
        self._subscription_manager = SubscriptionManager()
        self._schedule_manager = ScheduleManager()
        self._bookmark_manager = BookmarkManager()
        self._bookmark_manager.load()
        self._preset_manager = PresetManager()
        self._preset_manager.load()
        theme_mode = self._config.get("theme_mode") or "dark"
        self._current_theme: str = (
            get_system_theme() if theme_mode == "system"
            else theme_mode
        )
        self._video_info: VideoInfo | None = None
        self._download_items: dict[str, DownloadItemWidget] = {}
        self._metadata_worker: MetadataWorker | None = None
        self._playlist_worker: PlaylistWorker | None = None
        self._subtitle_langs: list[str] = []
        self._subtitle_format: str = ""
        self._subtitle_only: bool = False
        self._clip_start: str = ""
        self._clip_end: str = ""
        self._save_thumbnail: bool = bool(self._config.get("save_thumbnail"))
        self._thumbnail_only: bool = bool(self._config.get("thumbnail_only"))
        self._last_clipboard_url: str = ""  # tracks last detected URL to avoid repeat prompts
        self._had_active_downloads: bool = False  # used to detect "all downloads finished"

        # Detect ffmpeg once at startup
        self._ffmpeg_path: str | None = find_ffmpeg()

        # Centralised download manager (owns all workers)
        self._download_manager = DownloadManager(
            self._config,
            self._ffmpeg_path,
            parent=self,
        )

        self._build_ui()
        self._connect_signals()

        # Load URL history into autocomplete
        url_history: list[str] = self._config.get("url_history") or []
        self._url_input.set_history(url_history)

        # Mini player (created after UI so download_manager is ready)
        self._mini_player = MiniPlayer(self._download_manager, parent=self)
        self._mini_player.expand_requested.connect(self._on_mini_expand)

        # Drag-and-drop: timer to debounce overlay hide on widget transitions
        self._drag_hide_timer = QTimer(self)
        self._drag_hide_timer.setSingleShot(True)
        self._drag_hide_timer.setInterval(80)
        self._drag_hide_timer.timeout.connect(self._check_hide_drop_overlay)
        QApplication.instance().installEventFilter(self)

        # System tray
        self._tray_icon = TrayIcon(parent=self)
        self._tray_icon.show_window_requested.connect(self._on_tray_show)
        self._tray_icon.exit_requested.connect(self._on_tray_exit)
        self._tray_icon.pause_requested.connect(self._on_tray_pause)
        self._tray_icon.resume_requested.connect(self._on_tray_resume)
        self._tray_icon.show()
        self._force_quit: bool = False  # True when tray Exit is clicked

        # System theme watcher — polls Windows registry every 2 s
        self._system_theme_watcher = SystemThemeWatcher(parent=self)
        self._system_theme_watcher.theme_changed.connect(self._on_system_theme_changed)
        self._system_theme_watcher.start()

        self._update_worker: UpdateWorker | None = None
        # Schedule startup update check after window is shown (2s delay)
        if self._config.get("auto_update_ytdlp"):
            QTimer.singleShot(2000, self._check_ytdlp_update)

        if self._ffmpeg_path:
            logger.info("ffmpeg detected at: %s", self._ffmpeg_path)
        else:
            logger.warning("ffmpeg not found — audio post-processing will be unavailable")

        # Start the scheduled-download background checker
        self._schedule_worker = ScheduleWorker(self._schedule_manager, parent=self)
        self._schedule_worker.triggered.connect(self._on_schedule_triggered)
        self._schedule_worker.start()

        logger.info("MainWindow initialised")

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.setWindowTitle("TubeGrab")
        self.setMinimumSize(900, 650)
        self.resize(1000, 720)

        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)
        self.setAcceptDrops(True)
        self._drop_overlay = _DropOverlay(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_top_bar())

        content_scroll = QScrollArea()
        content_scroll.setWidgetResizable(True)
        content_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        content_scroll.setObjectName("mainScrollArea")
        content_scroll.setFrameShape(QFrame.Shape.NoFrame)

        content_widget = QWidget()
        content_widget.setObjectName("contentWidget")
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(20, 16, 20, 16)
        content_layout.setSpacing(14)

        # URL input
        url_card = QFrame()
        url_card.setObjectName("card")
        url_card_layout = QVBoxLayout(url_card)
        url_card_layout.setContentsMargins(14, 12, 14, 12)
        url_card_layout.setSpacing(8)

        self._video_url_lbl = QLabel(tr("VIDEO URL"))
        self._video_url_lbl.setObjectName("sectionLabel")
        url_card_layout.addWidget(self._video_url_lbl)

        self._url_input = UrlInputWidget()
        url_card_layout.addWidget(self._url_input)
        content_layout.addWidget(url_card)

        # Clipboard detection banner (hidden by default)
        self._clipboard_banner = ClipboardBanner("", parent=content_widget)
        self._clipboard_banner.setVisible(False)
        content_layout.addWidget(self._clipboard_banner)

        # Video info
        info_card = QFrame()
        info_card.setObjectName("infoCard")
        info_card_layout = QVBoxLayout(info_card)
        info_card_layout.setContentsMargins(12, 10, 12, 10)
        info_card_layout.setSpacing(0)

        self._video_info_widget = VideoInfoWidget()
        info_card_layout.addWidget(self._video_info_widget)
        self._info_card = info_card
        self._info_card.setVisible(False)
        content_layout.addWidget(self._info_card)

        # Download options
        content_layout.addWidget(self._build_download_options())

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFrameShape(QFrame.Shape.HLine)
        content_layout.addWidget(sep)

        # Download list
        content_layout.addWidget(self._build_download_list())

        content_layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        content_scroll.setWidget(content_widget)
        root_layout.addWidget(content_scroll, stretch=1)

        # Status bar with progress card
        self._status_bar = QStatusBar()
        self._status_bar.setObjectName("statusBar")
        self.setStatusBar(self._status_bar)

        self._progress_card = ProgressCardWidget()
        self._status_bar.addPermanentWidget(self._progress_card)

        if self._ffmpeg_path is None:
            self._status_bar.showMessage(
                tr("Warning: ffmpeg not found — audio extraction may fail."), 8000
            )
            QTimer.singleShot(500, self._show_ffmpeg_warning)
        else:
            self._status_bar.showMessage(tr("Ready"))

    def _build_top_bar(self) -> QWidget:
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        top_bar.setFixedHeight(56)

        layout = QHBoxLayout(top_bar)
        layout.setContentsMargins(20, 0, 16, 0)
        layout.setSpacing(10)

        title_lbl = QLabel("TubeGrab")
        title_lbl.setObjectName("appTitle")
        font = QFont()
        font.setBold(True)
        font.setPointSize(16)
        title_lbl.setFont(font)
        layout.addWidget(title_lbl)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._history_btn = QPushButton(tr("🕐 History"))
        self._history_btn.setObjectName("iconButton")
        self._history_btn.setToolTip(tr("View download history"))
        self._history_btn.setFixedHeight(32)
        self._history_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._history_btn)

        self._batch_btn = QPushButton(tr("⊞ Batch"))
        self._batch_btn.setObjectName("iconButton")
        self._batch_btn.setToolTip(tr("Add multiple URLs at once"))
        self._batch_btn.setFixedHeight(32)
        self._batch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._batch_btn)

        self._prequeue_btn = QPushButton(tr("⊟ Pre-Queue"))
        self._prequeue_btn.setObjectName("iconButton")
        self._prequeue_btn.setToolTip(tr("Pre-load URLs with metadata preview"))
        self._prequeue_btn.setFixedHeight(32)
        self._prequeue_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._prequeue_btn)

        self._bookmarks_btn = QPushButton(tr("★ Bookmarks"))
        self._bookmarks_btn.setObjectName("iconButton")
        self._bookmarks_btn.setToolTip(tr("Manage URL bookmarks"))
        self._bookmarks_btn.setFixedHeight(32)
        self._bookmarks_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._bookmarks_btn)

        self._channel_btn = QPushButton(tr("☆ Channels"))
        self._channel_btn.setObjectName("iconButton")
        self._channel_btn.setToolTip(tr("Manage channel subscriptions"))
        self._channel_btn.setFixedHeight(32)
        self._channel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._channel_btn)

        self._schedule_btn = QPushButton(tr("⏰ Schedule"))
        self._schedule_btn.setObjectName("iconButton")
        self._schedule_btn.setToolTip(tr("Manage scheduled downloads"))
        self._schedule_btn.setFixedHeight(32)
        self._schedule_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._schedule_btn)

        self._mini_btn = QPushButton(tr("⊟ Mini"))
        self._mini_btn.setObjectName("iconButton")
        self._mini_btn.setToolTip(tr("Switch to mini player mode"))
        self._mini_btn.setFixedHeight(32)
        self._mini_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._mini_btn)

        self._theme_btn = QPushButton(tr("☀ Light"))
        self._theme_btn.setObjectName("iconButton")
        self._theme_btn.setToolTip(tr("Toggle light / dark theme"))
        self._theme_btn.setFixedHeight(32)
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._theme_btn)

        self._about_btn = QPushButton(tr("ℹ About"))
        self._about_btn.setObjectName("iconButton")
        self._about_btn.setToolTip(tr("About TubeGrab"))
        self._about_btn.setFixedHeight(32)
        self._about_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._about_btn)

        self._settings_btn = QPushButton(tr("⚙ Settings"))
        self._settings_btn.setObjectName("iconButton")
        self._settings_btn.setToolTip(tr("Open settings"))
        self._settings_btn.setFixedHeight(32)
        self._settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._settings_btn)

        return top_bar

    def _build_download_options(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        self._dl_options_lbl = QLabel(tr("DOWNLOAD OPTIONS"))
        self._dl_options_lbl.setObjectName("sectionLabel")
        layout.addWidget(self._dl_options_lbl)

        # Preset quick-select row
        row_preset = QHBoxLayout()
        row_preset.setSpacing(10)

        self._preset_lbl = QLabel(tr("Preset:"))
        self._preset_lbl.setFixedWidth(78)
        row_preset.addWidget(self._preset_lbl)

        self._preset_combo = QComboBox()
        self._preset_combo.setObjectName("resolutionCombo")
        self._preset_combo.setFixedWidth(200)
        self._preset_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        row_preset.addWidget(self._preset_combo)

        self._preset_manage_btn = QPushButton(tr("Manage…"))
        self._preset_manage_btn.setObjectName("iconButton")
        self._preset_manage_btn.setFixedWidth(80)
        self._preset_manage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._preset_manage_btn.setToolTip(tr("Add, edit or remove quality presets"))
        row_preset.addWidget(self._preset_manage_btn)

        row_preset.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        layout.addLayout(row_preset)

        row1 = QHBoxLayout()
        row1.setSpacing(12)

        self._res_lbl = QLabel(tr("Resolution:"))
        self._res_lbl.setFixedWidth(78)
        row1.addWidget(self._res_lbl)

        self._resolution_combo = QComboBox()
        self._resolution_combo.setObjectName("resolutionCombo")
        self._resolution_combo.addItems(
            ["Best", "2160p (4K)", "1440p (2K)", "1080p", "720p", "480p", "360p"]
        )
        self._resolution_combo.setFixedWidth(160)
        self._resolution_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        row1.addWidget(self._resolution_combo)

        row1.addSpacerItem(
            QSpacerItem(20, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        )

        self._fmt_lbl = QLabel(tr("Format:"))
        self._fmt_lbl.setFixedWidth(52)
        row1.addWidget(self._fmt_lbl)

        self._format_combo = QComboBox()
        self._format_combo.setObjectName("formatCombo")
        self._format_combo.addItems(["MP4", "WEBM", "MP3", "M4A"])
        self._format_combo.setFixedWidth(120)
        self._format_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        row1.addWidget(self._format_combo)

        row1.addSpacerItem(
            QSpacerItem(16, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        )

        self._bitrate_lbl = QLabel(tr("Quality:"))
        self._bitrate_lbl.setFixedWidth(52)
        row1.addWidget(self._bitrate_lbl)

        self._bitrate_combo = QComboBox()
        self._bitrate_combo.setObjectName("bitrateCombo")
        self._bitrate_combo.addItems(["128 kbps", "192 kbps", "320 kbps"])
        self._bitrate_combo.setFixedWidth(100)
        self._bitrate_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        default_bitrate = self._config.get("default_audio_bitrate") or "192"
        bitrate_idx = {"128": 0, "192": 1, "320": 2}.get(default_bitrate, 1)
        self._bitrate_combo.setCurrentIndex(bitrate_idx)
        row1.addWidget(self._bitrate_combo)

        row1.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        layout.addLayout(row1)

        # Show/hide bitrate widgets based on initial format
        self._update_bitrate_visibility(self._format_combo.currentText())
        self._format_combo.currentTextChanged.connect(self._update_bitrate_visibility)

        # Subtitle row
        row_sub = QHBoxLayout()
        row_sub.setSpacing(8)

        self._sub_lbl = QLabel(tr("Subtitles:"))
        self._sub_lbl.setFixedWidth(78)
        row_sub.addWidget(self._sub_lbl)

        self._subtitle_status_lbl = QLabel(tr("None"))
        self._subtitle_status_lbl.setObjectName("infoMeta")
        row_sub.addWidget(self._subtitle_status_lbl)

        row_sub.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._subtitle_btn = QPushButton(tr("Configure\u2026"))
        self._subtitle_btn.setObjectName("iconButton")
        self._subtitle_btn.setFixedWidth(96)
        self._subtitle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        row_sub.addWidget(self._subtitle_btn)
        layout.addLayout(row_sub)

        # Clip row
        row_clip = QHBoxLayout()
        row_clip.setSpacing(8)

        self._clip_lbl = QLabel(tr("Clip:"))
        self._clip_lbl.setFixedWidth(78)
        row_clip.addWidget(self._clip_lbl)

        self._clip_status_lbl = QLabel(tr("Not set"))
        self._clip_status_lbl.setObjectName("infoMeta")
        row_clip.addWidget(self._clip_status_lbl)

        row_clip.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._clip_btn = QPushButton(tr("Configure clip range\u2026"))
        self._clip_btn.setObjectName("iconButton")
        self._clip_btn.setFixedWidth(160)
        self._clip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        row_clip.addWidget(self._clip_btn)
        layout.addLayout(row_clip)

        # Thumbnail row
        row_thumb = QHBoxLayout()
        row_thumb.setSpacing(8)

        self._thumb_lbl = QLabel(tr("Thumbnail:"))
        self._thumb_lbl.setFixedWidth(78)
        row_thumb.addWidget(self._thumb_lbl)

        self._save_thumbnail_check = QCheckBox(tr("Save thumbnail (.jpg)"))
        self._save_thumbnail_check.setChecked(self._save_thumbnail)
        row_thumb.addWidget(self._save_thumbnail_check)

        self._thumbnail_only_check = QCheckBox(tr("Thumbnail only"))
        self._thumbnail_only_check.setChecked(self._thumbnail_only)
        row_thumb.addWidget(self._thumbnail_only_check)

        row_thumb.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        layout.addLayout(row_thumb)

        self._save_thumbnail_check.toggled.connect(self._on_thumbnail_check_changed)
        self._thumbnail_only_check.toggled.connect(self._on_thumbnail_only_changed)
        # Sync initial state
        if self._thumbnail_only:
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)

        row2 = QHBoxLayout()
        row2.setSpacing(8)

        self._save_path_lbl = QLabel(tr("Save to:"))
        self._save_path_lbl.setFixedWidth(52)
        row2.addWidget(self._save_path_lbl)

        self._save_path_input = QLineEdit()
        self._save_path_input.setObjectName("savePathInput")
        self._save_path_input.setPlaceholderText(tr("Select download folder…"))
        default_path = self._config.get("download_path") or str(Path.home() / "Downloads")
        self._save_path_input.setText(default_path)
        row2.addWidget(self._save_path_input)

        self._browse_btn = QPushButton(tr("Browse…"))
        self._browse_btn.setObjectName("iconButton")
        self._browse_btn.setToolTip(tr("Choose download folder"))
        self._browse_btn.setFixedWidth(80)
        self._browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        row2.addWidget(self._browse_btn)

        layout.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._download_btn = QPushButton(tr("⬇  Download"))
        self._download_btn.setObjectName("downloadButton")
        self._download_btn.setToolTip(tr("Start downloading the video"))
        self._download_btn.setFixedWidth(200)
        self._download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        row3.addWidget(self._download_btn)

        row3.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        layout.addLayout(row3)

        return card

    def _build_download_list(self) -> QWidget:
        container = QWidget()
        container.setObjectName("downloadListContainer")

        outer_layout = QVBoxLayout(container)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        self._downloads_hdr_lbl = QLabel(tr("DOWNLOADS"))
        self._downloads_hdr_lbl.setObjectName("sectionLabel")
        header_row.addWidget(self._downloads_hdr_lbl)

        header_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        self._clear_btn = QPushButton(tr("Clear Completed"))
        self._clear_btn.setObjectName("clearBtn")
        self._clear_btn.setToolTip(tr("Remove completed, failed, and cancelled items"))
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setFixedHeight(26)
        self._clear_btn.clicked.connect(self._on_clear_completed)
        header_row.addWidget(self._clear_btn)

        outer_layout.addLayout(header_row)

        self._download_scroll = QScrollArea()
        self._download_scroll.setObjectName("downloadScroll")
        self._download_scroll.setWidgetResizable(True)
        self._download_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._download_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._download_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._download_scroll.setMinimumHeight(160)

        self._download_list_widget = _DownloadListWidget()
        self._download_list_widget.setObjectName("downloadListWidget")
        self._download_list_layout = QVBoxLayout(self._download_list_widget)
        self._download_list_layout.setContentsMargins(0, 0, 0, 0)
        self._download_list_layout.setSpacing(4)
        self._download_list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._empty_lbl = QLabel(tr("No downloads yet. Paste a URL above to get started."))
        self._empty_lbl.setObjectName("infoMeta")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._download_list_layout.addWidget(self._empty_lbl)

        self._download_list_widget.item_reorder_requested.connect(self._on_item_reorder)
        self._download_scroll.setWidget(self._download_list_widget)
        outer_layout.addWidget(self._download_scroll)

        return container

    # ------------------------------------------------------------------
    # Signal connections
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        # Clipboard banner
        self._clipboard_banner.use_requested.connect(self._on_clipboard_use)
        self._clipboard_banner.dismissed.connect(self._on_clipboard_dismiss)

        # URL / metadata
        self._url_input.fetch_requested.connect(self._on_fetch_requested)

        # Download options toolbar
        self._browse_btn.clicked.connect(self._on_browse)
        self._download_btn.clicked.connect(self._on_download_clicked)
        self._subtitle_btn.clicked.connect(self._on_subtitle_configure)
        self._clip_btn.clicked.connect(self._on_clip_configure)

        # App-level
        self._history_btn.clicked.connect(self._on_history)
        self._batch_btn.clicked.connect(self._on_batch)
        self._prequeue_btn.clicked.connect(self._on_prequeue)
        self._bookmarks_btn.clicked.connect(self._on_bookmarks)
        self._channel_btn.clicked.connect(self._on_channels)
        self._preset_combo.currentIndexChanged.connect(self._on_preset_combo_changed)
        self._preset_manage_btn.clicked.connect(self._on_manage_presets)
        self._schedule_btn.clicked.connect(self._on_schedule)
        self._mini_btn.clicked.connect(self._on_mini_mode)
        self._theme_btn.clicked.connect(self._on_toggle_theme)
        self._about_btn.clicked.connect(self._on_about)
        self._settings_btn.clicked.connect(self._on_settings)

        # DownloadManager signals
        self._download_manager.task_progress.connect(self._on_download_progress)
        self._download_manager.task_finished.connect(self._on_download_finished)
        self._download_manager.task_failed.connect(self._on_download_error_from_manager)
        self._download_manager.task_cancelled.connect(self._on_download_cancelled)
        self._download_manager.queue_changed.connect(self._on_queue_changed)

        # Populate preset combo after all signals are wired
        self._reload_preset_combo()

    # ------------------------------------------------------------------
    # Slot handlers — metadata
    # ------------------------------------------------------------------

    def _add_url_to_history(self, url: str) -> None:
        """Prepend *url* to URL history, deduplicate, enforce max, then persist."""
        history: list[str] = list(self._config.get("url_history") or [])
        # Remove existing occurrence so it moves to the front
        history = [u for u in history if u != url]
        history.insert(0, url)
        max_entries: int = int(self._config.get("url_history_max") or 50)
        history = history[:max_entries]
        self._config.set("url_history", history)
        self._config.save()
        self._url_input.set_history(history)

    def _on_fetch_requested(self, url: str) -> None:
        """Handle fetch_requested signal from UrlInputWidget."""
        logger.info("Fetch info requested for: %s", url)
        if is_playlist_url(url):
            self._start_playlist_fetch(url)
        else:
            self._start_metadata_fetch(url)

    def _start_metadata_fetch(self, url: str) -> None:
        """Stop any old worker, create a new MetadataWorker and start it."""
        if self._metadata_worker is not None and self._metadata_worker.isRunning():
            self._metadata_worker.finished.disconnect()
            self._metadata_worker.error.disconnect()
            self._metadata_worker.quit()
            self._metadata_worker.wait(3000)
            self._metadata_worker = None

        self._url_input.set_loading(True)
        self._status_bar.showMessage(tr("Fetching info for: {} …").format(url))

        worker = MetadataWorker(url, parent=self)
        worker.finished.connect(self._on_metadata_finished)
        worker.error.connect(self._on_metadata_error)
        self._metadata_worker = worker
        worker.start()

    def _start_playlist_fetch(self, url: str) -> None:
        """Stop any old playlist worker, create a new PlaylistWorker and start it."""
        if self._playlist_worker is not None and self._playlist_worker.isRunning():
            self._playlist_worker.finished.disconnect()
            self._playlist_worker.error.disconnect()
            self._playlist_worker.progress.disconnect()
            self._playlist_worker.quit()
            self._playlist_worker.wait(3000)
            self._playlist_worker = None

        self._url_input.set_loading(True)
        self._status_bar.showMessage(tr("Fetching playlist info…"))

        worker = PlaylistWorker(url, parent=self)
        worker.finished.connect(self._on_playlist_finished)
        worker.error.connect(self._on_playlist_error)
        worker.progress.connect(self._on_playlist_progress)
        self._playlist_worker = worker
        worker.start()

    def _on_metadata_finished(self, video_info: VideoInfo) -> None:
        """Slot: metadata fetched successfully."""
        self._video_info = video_info
        self._video_info_widget.show_info(video_info)
        self._info_card.setVisible(True)
        self._url_input.set_loading(False)
        self._add_url_to_history(video_info.url)

        # Reset subtitle state for the new video
        self._subtitle_langs = []
        self._subtitle_format = ""
        self._subtitle_only = False
        self._subtitle_status_lbl.setText(tr("None"))

        # Reset clip state for the new video
        self._clip_start = ""
        self._clip_end = ""
        self._clip_status_lbl.setText(tr("Not set"))

        # Populate the resolution combo with whatever this video actually offers
        self._resolution_combo.clear()
        if video_info.available_resolutions:
            self._resolution_combo.addItems(video_info.available_resolutions)
        else:
            self._resolution_combo.addItems(
                ["Best", "1080p", "720p", "480p", "360p"]
            )

        self._status_bar.showMessage(
            tr("Ready — {}").format(video_info.title[:70]), 6000
        )
        logger.info("Metadata displayed for: %s", video_info.title)

    def _on_metadata_error(self, msg: str) -> None:
        """Slot: metadata fetch failed."""
        self._url_input.set_loading(False)
        self._status_bar.showMessage(tr("Error: {}").format(msg), 8000)
        logger.warning("Metadata fetch error: %s", msg)

    # ------------------------------------------------------------------
    # Slot handlers — playlist
    # ------------------------------------------------------------------

    def _on_playlist_progress(self, current: int, total: int) -> None:
        """Slot: update status bar while playlist entries are being fetched."""
        self._status_bar.showMessage(
            tr("Fetching playlist: {}/{} videos…").format(current, total)
        )

    def _on_playlist_finished(self, playlist_info: PlaylistInfo) -> None:
        """Slot: playlist metadata fetched successfully — open the selection dialog."""
        self._url_input.set_loading(False)
        self._add_url_to_history(self._url_input.current_url())
        logger.info(
            "Playlist fetched — title=%r entries=%d",
            playlist_info.title,
            playlist_info.total_count,
        )

        dialog = PlaylistDialog(playlist_info, self._config, parent=self)
        dialog.download_requested.connect(self._on_playlist_download_requested)
        dialog.exec()

    def _on_playlist_error(self, msg: str) -> None:
        """Slot: playlist fetch failed."""
        self._url_input.set_loading(False)
        self._status_bar.showMessage(tr("Playlist error: {}").format(msg), 8000)
        logger.warning("Playlist fetch error: %s", msg)

    def _on_playlist_download_requested(
        self,
        urls: list,
        resolution: str,
        fmt: str,
        save_path: str,
    ) -> None:
        """Slot: user confirmed playlist download — queue all selected videos."""
        fmt_lower = fmt.lower()
        for url in urls:
            vi = VideoInfo(
                url=url,
                title=url,
                channel="",
                duration=0,
                thumbnail_url="",
            )
            task = DownloadTask(
                video_info=vi,
                resolution=resolution,
                format=fmt_lower,
                save_path=save_path,
                filename_template=self._config.get("filename_template") or "",
                cookies_file=self._config.get("cookies_file") or "",
                auto_tag=self._should_auto_tag(fmt_lower),
            )
            self._download_manager.add_task(task)
            self.add_download_item(task)

        self._status_bar.showMessage(
            tr("Queued {} videos for download").format(len(urls))
        )
        logger.info(
            "Queued %d playlist videos — resolution=%s format=%s path=%s",
            len(urls),
            resolution,
            fmt_lower,
            save_path,
        )

    # ------------------------------------------------------------------
    # Slot handlers — download
    # ------------------------------------------------------------------

    def _on_subtitle_configure(self) -> None:
        """Open the SubtitleDialog for the user to configure subtitle options."""
        dialog = SubtitleDialog(self._video_info, parent=self)
        dialog.subtitle_options_set.connect(self._on_subtitle_options_set)
        dialog.exec()

    def _on_subtitle_options_set(
        self,
        langs: list,
        fmt: str,
        subtitle_only: bool,
    ) -> None:
        """Store subtitle settings and update the status label."""
        self._subtitle_langs = langs
        self._subtitle_format = fmt
        self._subtitle_only = subtitle_only

        if not langs:
            self._subtitle_status_lbl.setText(tr("None"))
        else:
            status = f"{', '.join(langs).upper()} \u00b7 {fmt.upper()}"
            if subtitle_only:
                status += tr(" (subtitle only)")
            self._subtitle_status_lbl.setText(status)

    def _on_clip_configure(self) -> None:
        """Open the ClipDialog for the user to configure clip range."""
        dialog = ClipDialog(
            self._video_info,
            clip_start=self._clip_start,
            clip_end=self._clip_end,
            parent=self,
        )
        dialog.clip_options_set.connect(self._on_clip_options_set)
        dialog.exec()

    def _on_clip_options_set(self, start: str, end: str) -> None:
        """Store clip settings and update the status label."""
        self._clip_start = start
        self._clip_end = end
        if not start and not end:
            self._clip_status_lbl.setText(tr("Not set"))
        else:
            s = start or "00:00:00"
            e = end if end else tr("end")
            self._clip_status_lbl.setText(tr("{} ~ {}").format(s, e))

    def _update_bitrate_visibility(self, fmt: str) -> None:
        """Show bitrate selector only for audio-only formats (MP3, M4A)."""
        visible = fmt.upper() in ("MP3", "M4A")
        self._bitrate_lbl.setVisible(visible)
        self._bitrate_combo.setVisible(visible)

    def _on_thumbnail_check_changed(self, checked: bool) -> None:
        """Update internal save_thumbnail state."""
        self._save_thumbnail = checked
        if not checked:
            # Un-checking save_thumbnail also un-checks thumbnail_only
            self._thumbnail_only_check.setChecked(False)

    def _on_thumbnail_only_changed(self, checked: bool) -> None:
        """When thumbnail_only is toggled, force save_thumbnail on/off."""
        self._thumbnail_only = checked
        if checked:
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)
        else:
            self._save_thumbnail_check.setEnabled(True)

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
            self._config.set("download_path", folder)
            self._config.save()
            logger.debug("Download path set to: %s", folder)

    def _on_download_clicked(self) -> None:
        """Queue a download via DownloadManager when the Download button is pressed."""
        url = self._url_input.current_url()
        if not url:
            self._status_bar.showMessage(tr("Please enter a URL first."), 3000)
            return

        video = self._video_info or VideoInfo(
            url=url,
            title=url,
            channel="Unknown",
            duration=0,
            thumbnail_url="",
        )

        resolution = self._resolution_combo.currentText()
        fmt = self._format_combo.currentText().lower()
        save_path = self._save_path_input.text().strip()
        bitrate_text = self._bitrate_combo.currentText()  # e.g. "192 kbps"
        audio_bitrate = bitrate_text.split()[0]  # "192"

        task = DownloadTask(
            video_info=video,
            resolution=resolution,
            format=fmt,
            save_path=save_path,
            subtitle_langs=self._subtitle_langs,
            subtitle_format=self._subtitle_format,
            subtitle_only=self._subtitle_only,
            filename_template=self._config.get("filename_template") or "",
            save_thumbnail=self._save_thumbnail,
            thumbnail_only=self._thumbnail_only,
            cookies_file=self._config.get("cookies_file") or "",
            audio_bitrate=audio_bitrate,
            auto_tag=self._should_auto_tag(fmt),
            clip_start=self._clip_start,
            clip_end=self._clip_end,
        )

        # Hand ownership to the manager and add the UI item
        self._download_manager.add_task(task)
        self.add_download_item(task)

        logger.info(
            "Download queued — url=%s resolution=%s format=%s path=%s",
            url, resolution, fmt, save_path,
        )

    def _on_cancel_download(self, task_id: str) -> None:
        """Slot: user clicked Cancel on a DownloadItemWidget."""
        logger.info("Cancel requested via UI — task_id=%s", task_id)
        self._download_manager.cancel_task(task_id)
        self._status_bar.showMessage(tr("Cancelling download…"), 3000)

    def _on_retry_download(self, task_id: str) -> None:
        """Re-queue a failed/cancelled download through the manager."""
        task = self._download_manager.get_task(task_id)
        if task is None:
            logger.warning("Retry requested but task not found: %s", task_id)
            self._status_bar.showMessage(tr("Could not retry: task not found."), 3000)
            return

        self._download_manager.retry_task(task_id)

        # Update the existing item widget with the reset task state
        item = self._download_items.get(task_id)
        if item is not None:
            item.update_task(task)

        self._status_bar.showMessage(tr("Retrying download…"), 3000)
        logger.info("Retry requested for task: %s", task_id)

    def _on_download_progress(
        self,
        task_id: str,
        pct: float,
        speed: str,
        eta: str,
        downloaded_bytes: int,
        total_bytes: int,
    ) -> None:
        """Slot: update UI for in-progress download."""
        task = self._download_manager.get_task(task_id)
        if task is None:
            return

        item = self._download_items.get(task_id)
        if item is not None:
            item.update_task(task)

    def _on_download_finished(self, task_id: str, file_path: str) -> None:
        """Slot: a download completed successfully."""
        task = self._download_manager.get_task(task_id)
        if task is not None:
            item = self._download_items.get(task_id)
            if item is not None:
                item.update_task(task)
            title = task.video_info.title[:60]
        else:
            title = task_id

        self._status_bar.showMessage(tr("Download complete: {}").format(title), 6000)
        logger.info("Download finished — task_id=%s file_path=%s", task_id, file_path)

        # Record to history
        task = self._download_manager.get_task(task_id)
        if task is not None and task.status == "completed":
            entry: HistoryEntry = HistoryManager.entry_from_task(task)
            self._history_manager.add(entry)
            logger.debug("History entry recorded — task_id=%s", task_id)

        if self._config.get("tray_notifications") and not self.isActiveWindow():
            video_title = task.video_info.title if task else task_id
            self._tray_icon.show_download_notification(video_title)

        # Sound notification
        if self._config.get("sound_on_complete"):
            from app.utils.sound_player import play_sound
            play_sound(self._config.get("sound_file") or "")

        # Per-file post-download action
        action = self._config.get("on_file_complete") or "nothing"
        if file_path and action == "open_file":
            self._open_file_with_default_app(file_path)
        elif file_path and action == "open_folder":
            self._open_containing_folder(file_path)

    def _on_download_error_from_manager(self, task_id: str, msg: str) -> None:
        """Slot: a download failed (non-cancellation error)."""
        task = self._download_manager.get_task(task_id)
        if task is not None:
            item = self._download_items.get(task_id)
            if item is not None:
                item.update_task(task)

        self._status_bar.showMessage(tr("Download failed: {}").format(msg), 8000)
        logger.error("Download failed — task_id=%s error=%s", task_id, msg)

        if self._config.get("tray_notifications") and not self.isActiveWindow():
            task = self._download_manager.get_task(task_id)
            if task is not None:
                self._tray_icon.show_error_notification(task.video_info.title, msg)

    def _on_download_cancelled(self, task_id: str) -> None:
        """Slot: a download was cancelled."""
        task = self._download_manager.get_task(task_id)
        if task is not None:
            item = self._download_items.get(task_id)
            if item is not None:
                item.update_task(task)

        self._status_bar.showMessage(tr("Download cancelled."), 4000)
        logger.info("Download cancelled — task_id=%s", task_id)

    def _on_queue_changed(self, total: int, active: int, pending: int) -> None:
        """Slot: update the progress card and status bar whenever queue state changes."""
        completed = total - active - pending
        # Clamp to avoid negative values if counts are momentarily inconsistent
        completed = max(0, completed)
        self._progress_card.update_stats(total, active, completed)

        if active > 0:
            self._status_bar.showMessage(
                tr("Downloading {} file(s) — {} queued").format(active, pending), 0
            )
            self._had_active_downloads = True
        elif self._had_active_downloads and total > 0 and pending == 0:
            # All downloads just finished
            self._had_active_downloads = False
            self._trigger_all_complete_action()

        self._tray_icon.update_badge(active, paused=self._download_manager.paused)

    def _on_open_file(self, file_path: str) -> None:
        import subprocess
        import sys
        logger.info("Open file requested: %s", file_path)
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", file_path])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", file_path])
            else:
                subprocess.Popen(["xdg-open", str(Path(file_path).parent)])
        except OSError as exc:
            logger.error("Failed to open file location: %s", exc)

    def _open_file_with_default_app(self, file_path: str) -> None:
        """Open *file_path* with the OS default application."""
        import os
        import subprocess
        import sys
        logger.info("Opening file with default app: %s", file_path)
        try:
            if sys.platform == "win32":
                os.startfile(file_path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", file_path])
            else:
                subprocess.Popen(["xdg-open", file_path])
        except OSError as exc:
            logger.error("Failed to open file: %s", exc)

    def _open_containing_folder(self, file_path: str) -> None:
        """Open the folder that contains *file_path* in the system file manager."""
        import subprocess
        import sys
        folder = str(Path(file_path).parent)
        logger.info("Opening containing folder: %s", folder)
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", folder])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except OSError as exc:
            logger.error("Failed to open folder: %s", exc)

    def _trigger_all_complete_action(self) -> None:
        """Execute the configured post-all-complete system action."""
        from app.ui.dialogs.post_complete_dialog import PostCompleteDialog
        action = self._config.get("on_all_complete") or "nothing"
        if action in ("shutdown", "sleep"):
            logger.info("All downloads finished — showing post-complete dialog (%s)", action)
            dialog = PostCompleteDialog(action, parent=self)
            dialog.exec()

    def _on_mini_mode(self) -> None:
        """Switch to compact floating mini player mode."""
        self._mini_player.sync_existing_tasks()
        self.hide()
        self._mini_player.show()
        self._mini_player.raise_()
        self._mini_player.activateWindow()
        logger.info("Switched to mini player mode")

    def _on_mini_expand(self) -> None:
        """Return from mini player to main window."""
        self._mini_player.hide()
        self.show()
        self.raise_()
        self.activateWindow()
        logger.info("Returned to main window from mini player")

    def _on_tray_show(self) -> None:
        """Restore window from tray."""
        self._mini_player.hide()
        self.show()
        self.raise_()
        self.activateWindow()

    def _on_tray_exit(self) -> None:
        """Exit from tray menu — cancel downloads and quit."""
        self._force_quit = True
        self.close()

    def _on_tray_pause(self) -> None:
        """Pause the download queue via the tray menu."""
        self._download_manager.pause()
        self._tray_icon.update_badge(self._download_manager.active_count, paused=True)
        self._status_bar.showMessage(tr("Downloads paused."), 3000)
        logger.info("Downloads paused via tray")

    def _on_tray_resume(self) -> None:
        """Resume the download queue via the tray menu."""
        self._download_manager.resume()
        self._tray_icon.update_badge(self._download_manager.active_count, paused=False)
        self._status_bar.showMessage(tr("Downloads resumed."), 3000)
        logger.info("Downloads resumed via tray")

    def _on_toggle_theme(self) -> None:
        # Always switch to an explicit mode (overrides "system" if active)
        new_theme = "light" if self._current_theme == "dark" else "dark"
        self._config.set("theme_mode", new_theme)
        self.load_theme(new_theme)
        logger.info("Theme toggled to: %s", new_theme)

    def _on_system_theme_changed(self, system_theme: str) -> None:
        """React to Windows system theme changes — only when mode is 'system'."""
        if (self._config.get("theme_mode") or "dark") == "system":
            self.load_theme(system_theme)
            logger.info("System theme changed → applying: %s", system_theme)

    def _on_settings(self) -> None:
        dialog = SettingsDialog(self._config, parent=self)
        dialog.settings_changed.connect(self._on_settings_changed)
        dialog.theme_changed.connect(self.load_theme)
        dialog.language_changed.connect(self._on_language_changed)
        dialog.exec()

    def _on_settings_changed(self) -> None:
        default_path = self._config.get("download_path") or str(Path.home() / "Downloads")
        self._save_path_input.setText(default_path)
        # Sync default audio bitrate from settings
        default_bitrate = self._config.get("default_audio_bitrate") or "192"
        bitrate_idx = {"128": 0, "192": 1, "320": 2}.get(default_bitrate, 1)
        self._bitrate_combo.setCurrentIndex(bitrate_idx)
        logger.debug("Settings reloaded into main window")

    def _on_language_changed(self, lang: str) -> None:
        """Apply a new UI language and retranslate all visible persistent widgets."""
        set_language(lang)
        self._retranslate_ui()
        logger.info("Language changed to: %s", lang)

    def _on_history(self) -> None:
        """Open the HistoryDialog."""
        dialog = HistoryDialog(self._history_manager, parent=self)
        dialog.redownload_requested.connect(self._on_history_redownload)
        dialog.exec()

    def _on_history_redownload(
        self, url: str, resolution: str, fmt: str, save_path: str
    ) -> None:
        """Slot: user requested a re-download from the history dialog."""
        vi = VideoInfo(url=url, title=url, channel="", duration=0, thumbnail_url="")
        task = DownloadTask(
            video_info=vi,
            resolution=resolution,
            format=fmt,
            save_path=save_path,
            filename_template=self._config.get("filename_template") or "",
            cookies_file=self._config.get("cookies_file") or "",
        )
        self._download_manager.add_task(task)
        self.add_download_item(task)
        self._status_bar.showMessage(tr("Re-download queued: {}").format(url[:60]), 4000)
        logger.info("Re-download queued from history — url=%s", url)

    def _on_batch(self) -> None:
        """Open the BatchDialog for multi-URL input."""
        dialog = BatchDialog(self._config, parent=self)
        dialog.batch_download_requested.connect(self._on_batch_download_requested)
        dialog.exec()

    def _on_prequeue(self) -> None:
        """Open the PreQueueDialog for URL pre-loading with metadata preview."""
        dialog = PreQueueDialog(self._config, parent=self)
        dialog.download_requested.connect(self._on_prequeue_download_requested)
        dialog.exec()

    def _on_bookmarks(self) -> None:
        """Open the BookmarkDialog for managing URL bookmarks."""
        dialog = BookmarkDialog(self._bookmark_manager, parent=self)
        dialog.url_selected.connect(self._on_bookmark_url_selected)
        dialog.exec()

    def _on_bookmark_url_selected(self, url: str) -> None:
        """Load a URL from bookmarks into the URL input field."""
        self._url_input._url_edit.setText(url)
        self._status_bar.showMessage(tr("URL loaded from bookmark: {}").format(url[:60]), 4000)
        logger.info("URL loaded from bookmark: %s", url)

    def _on_preset_combo_changed(self, index: int) -> None:
        """Apply the selected preset to the download option controls."""
        if index <= 0:
            return
        preset_id = self._preset_combo.itemData(index)
        if not preset_id:
            return
        preset = self._preset_manager.get_by_id(preset_id)
        if preset:
            self._apply_preset(preset)
            self._status_bar.showMessage(tr("Preset applied: {}").format(preset.name), 3000)
            logger.info("Preset applied: %s", preset.name)

    def _apply_preset(self, preset) -> None:
        """Fill resolution, format, and bitrate from a QualityPreset."""
        # Resolution — match by prefix (handles "Best", "1080p", "2160p (4K)" etc.)
        for i in range(self._resolution_combo.count()):
            item_text = self._resolution_combo.itemText(i)
            if item_text.lower().startswith(preset.resolution.lower()):
                self._resolution_combo.setCurrentIndex(i)
                break

        # Format
        idx = self._format_combo.findText(preset.format.upper())
        if idx >= 0:
            self._format_combo.setCurrentIndex(idx)

        # Bitrate
        bitrate_map = {"128": 0, "192": 1, "320": 2}
        self._bitrate_combo.setCurrentIndex(bitrate_map.get(preset.audio_bitrate, 1))

    def _on_manage_presets(self) -> None:
        """Open the PresetDialog to add/edit/remove quality presets."""
        dialog = PresetDialog(self._preset_manager, parent=self)
        dialog.preset_selected.connect(self._on_preset_applied_from_dialog)
        dialog.exec()
        self._reload_preset_combo()

    def _on_preset_applied_from_dialog(self, preset) -> None:
        self._apply_preset(preset)
        # Sync combobox to the applied preset
        for i in range(self._preset_combo.count()):
            if self._preset_combo.itemData(i) == preset.preset_id:
                self._preset_combo.blockSignals(True)
                self._preset_combo.setCurrentIndex(i)
                self._preset_combo.blockSignals(False)
                break
        self._status_bar.showMessage(tr("Preset applied: {}").format(preset.name), 3000)

    def _reload_preset_combo(self) -> None:
        """Rebuild the preset combobox from current preset manager state."""
        self._preset_combo.blockSignals(True)
        self._preset_combo.clear()
        self._preset_combo.addItem(tr("— Quick Preset —"))
        for preset in self._preset_manager.get_all():
            self._preset_combo.addItem(preset.name, preset.preset_id)
        self._preset_combo.setCurrentIndex(0)
        self._preset_combo.blockSignals(False)

    def _on_prequeue_download_requested(
        self,
        video_infos: list,
        resolution: str,
        fmt: str,
        save_path: str,
        save_thumbnail: bool = False,
        thumbnail_only: bool = False,
    ) -> None:
        """Slot: user confirmed pre-queue download — create tasks from fetched VideoInfos."""
        fmt_lower = fmt.lower()
        for vi in video_infos:
            task = DownloadTask(
                video_info=vi,
                resolution=resolution,
                format=fmt_lower,
                save_path=save_path,
                filename_template=self._config.get("filename_template") or "",
                save_thumbnail=save_thumbnail,
                thumbnail_only=thumbnail_only,
                cookies_file=self._config.get("cookies_file") or "",
                auto_tag=bool(self._config.get("auto_tag")),
            )
            self._download_manager.add_task(task)
            self.add_download_item(task)

        count = len(video_infos)
        key = "Batch: {} URL added to queue." if count == 1 else "Batch: {} URLs added to queue."
        self._status_bar.showMessage(tr(key).format(count), 5000)
        logger.info(
            "Pre-queue download started — count=%d resolution=%s format=%s",
            count,
            resolution,
            fmt_lower,
        )

    def _on_batch_download_requested(
        self,
        urls: list,
        resolution: str,
        fmt: str,
        save_path: str,
        save_thumbnail: bool = False,
        thumbnail_only: bool = False,
    ) -> None:
        """Slot: user confirmed batch download — queue all valid URLs."""
        fmt_lower = fmt.lower()
        for url in urls:
            vi = VideoInfo(
                url=url,
                title=url,
                channel="",
                duration=0,
                thumbnail_url="",
            )
            task = DownloadTask(
                video_info=vi,
                resolution=resolution,
                format=fmt_lower,
                save_path=save_path,
                filename_template=self._config.get("filename_template") or "",
                save_thumbnail=save_thumbnail,
                thumbnail_only=thumbnail_only,
                cookies_file=self._config.get("cookies_file") or "",
            )
            self._download_manager.add_task(task)
            self.add_download_item(task)

        count = len(urls)
        key = "Batch: {} URL added to queue." if count == 1 else "Batch: {} URLs added to queue."
        self._status_bar.showMessage(tr(key).format(count), 5000)
        logger.info(
            "Batch download queued — count=%d resolution=%s format=%s",
            count,
            resolution,
            fmt_lower,
        )

    def _on_channels(self) -> None:
        """Open the ChannelDialog for managing channel subscriptions."""
        dialog = ChannelDialog(self._subscription_manager, self._config, parent=self)
        dialog.download_requested.connect(self._on_channel_download_requested)
        dialog.exec()

    def _on_channel_download_requested(
        self,
        urls: list,
        resolution: str,
        fmt: str,
        save_path: str,
    ) -> None:
        """Slot: channel refresh found new videos — queue them for download."""
        fmt_lower = fmt.lower()
        for url in urls:
            vi = VideoInfo(
                url=url,
                title=url,
                channel="",
                duration=0,
                thumbnail_url="",
            )
            task = DownloadTask(
                video_info=vi,
                resolution=resolution,
                format=fmt_lower,
                save_path=save_path,
                filename_template=self._config.get("filename_template") or "",
                cookies_file=self._config.get("cookies_file") or "",
                auto_tag=self._should_auto_tag(fmt_lower),
            )
            self._download_manager.add_task(task)
            self.add_download_item(task)

        count = len(urls)
        self._status_bar.showMessage(
            tr("Channel subscriptions queued: {} video(s)").format(count), 5000
        )
        logger.info(
            "Channel download queued — count=%d resolution=%s format=%s",
            count, resolution, fmt_lower,
        )

    def _should_auto_tag(self, fmt: str) -> bool:
        """Return True if auto-tagging should be applied for the given format."""
        return fmt.lower() in ("mp3", "m4a") and bool(self._config.get("auto_tag"))

    def _on_schedule(self) -> None:
        """Open the ScheduleDialog for managing scheduled downloads."""
        dialog = ScheduleDialog(self._schedule_manager, self._config, parent=self)
        dialog.exec()

    def _on_schedule_triggered(
        self,
        schedule_id: str,
        url: str,
        resolution: str,
        fmt: str,
        save_path: str,
    ) -> None:
        """Slot: a scheduled download has become due — queue it."""
        from pathlib import Path as _Path
        effective_path = save_path or self._config.get("download_path") or str(_Path.home() / "Downloads")
        vi = VideoInfo(
            url=url,
            title=url,
            channel="",
            duration=0,
            thumbnail_url="",
        )
        fmt_lower = fmt.lower()
        task = DownloadTask(
            video_info=vi,
            resolution=resolution,
            format=fmt_lower,
            save_path=effective_path,
            filename_template=self._config.get("filename_template") or "",
            cookies_file=self._config.get("cookies_file") or "",
            auto_tag=self._should_auto_tag(fmt_lower),
        )
        self._download_manager.add_task(task)
        self.add_download_item(task)
        self._status_bar.showMessage(
            tr("Scheduled download triggered: {}").format(url[:60]), 6000
        )
        logger.info("Scheduled download triggered: schedule_id=%s url=%s", schedule_id, url)

    def _on_about(self) -> None:
        """Open the About dialog."""
        dialog = AboutDialog(parent=self)
        dialog.exec()

    def _show_ffmpeg_warning(self) -> None:
        """Show the FFmpeg warning dialog (called via QTimer after main window appears)."""
        dialog = FfmpegWarningDialog(parent=self)
        dialog.exec()

    def _on_clear_completed(self) -> None:
        """Remove all completed, failed, and cancelled download items from the UI."""
        done_statuses = {"completed", "failed", "cancelled"}
        to_remove = [
            task_id
            for task_id, item in self._download_items.items()
            if self._download_manager.get_task(task_id) is not None
            and self._download_manager.get_task(task_id).status in done_statuses
        ]

        for task_id in to_remove:
            item = self._download_items.pop(task_id, None)
            if item is not None:
                self._download_list_layout.removeWidget(item)
                item.setParent(None)
                item.deleteLater()

        if not self._download_items:
            self._empty_lbl.setVisible(True)

        logger.debug("Cleared %d completed/failed/cancelled items", len(to_remove))

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def add_download_item(self, task: DownloadTask) -> None:
        """Insert a DownloadItemWidget for *task* into the list."""
        self._empty_lbl.setVisible(False)
        item = DownloadItemWidget(task)
        item.cancel_requested.connect(self._on_cancel_download)
        item.open_file_requested.connect(self._on_open_file)
        item.retry_requested.connect(self._on_retry_download)
        item.move_top_requested.connect(self._on_move_to_top)
        item.move_bottom_requested.connect(self._on_move_to_bottom)
        self._download_items[task.task_id] = item
        self._download_list_layout.addWidget(item)

    def _on_move_to_top(self, task_id: str) -> None:
        """Move *task_id* to the front of the queue and to the top of the list."""
        item = self._download_items.get(task_id)
        if item is None:
            return
        task = self._download_manager.get_task(task_id)
        if task is None or task.status != "pending":
            return
        self._download_manager.move_task_to_front(task_id)
        layout = self._download_list_layout
        layout.removeWidget(item)
        layout.insertWidget(0, item)

    def _on_move_to_bottom(self, task_id: str) -> None:
        """Move *task_id* to the back of the queue and to the bottom of the list."""
        item = self._download_items.get(task_id)
        if item is None:
            return
        task = self._download_manager.get_task(task_id)
        if task is None or task.status != "pending":
            return
        self._download_manager.move_task_to_back(task_id)
        layout = self._download_list_layout
        layout.removeWidget(item)
        layout.addWidget(item)

    def _on_item_reorder(self, task_id: str, target_index: int) -> None:
        """Handle a drag-and-drop reorder for *task_id* to *target_index*."""
        item = self._download_items.get(task_id)
        if item is None:
            return
        task = self._download_manager.get_task(task_id)
        if task is None or task.status != "pending":
            return
        layout = self._download_list_layout
        current_index = layout.indexOf(item)
        if current_index == -1 or current_index == target_index:
            return
        layout.removeWidget(item)
        # Adjust target after removal
        adjusted = target_index - 1 if current_index < target_index else target_index
        adjusted = max(0, min(adjusted, layout.count()))
        layout.insertWidget(adjusted, item)
        self._sync_queue_to_ui()

    def _sync_queue_to_ui(self) -> None:
        """Rebuild the manager queue order from the current UI layout order."""
        layout = self._download_list_layout
        ordered_pending: list[str] = []
        for i in range(layout.count()):
            li = layout.itemAt(i)
            if li is None:
                continue
            w = li.widget()
            if not isinstance(w, DownloadItemWidget):
                continue
            t = self._download_manager.get_task(w.task_id)
            if t and t.status == "pending":
                ordered_pending.append(w.task_id)
        self._download_manager.set_pending_order(ordered_pending)

    def _update_progress_card(self) -> None:
        """Delegate to queue_changed counts sourced from the manager."""
        total = self._download_manager.total_count
        active = self._download_manager.active_count
        pending = self._download_manager.pending_count
        self._on_queue_changed(total, active, pending)

    # ------------------------------------------------------------------
    # Retranslation
    # ------------------------------------------------------------------

    def _retranslate_ui(self) -> None:
        """Update all persistent UI text to the currently active language."""
        # Top bar buttons
        self._history_btn.setText(tr("🕐 History"))
        self._history_btn.setToolTip(tr("View download history"))
        self._batch_btn.setText(tr("⊞ Batch"))
        self._batch_btn.setToolTip(tr("Add multiple URLs at once"))
        self._prequeue_btn.setText(tr("⊟ Pre-Queue"))
        self._prequeue_btn.setToolTip(tr("Pre-load URLs with metadata preview"))
        self._bookmarks_btn.setText(tr("★ Bookmarks"))
        self._bookmarks_btn.setToolTip(tr("Manage URL bookmarks"))
        self._channel_btn.setText(tr("☆ Channels"))
        self._channel_btn.setToolTip(tr("Manage channel subscriptions"))
        self._mini_btn.setText(tr("⊟ Mini"))
        self._mini_btn.setToolTip(tr("Switch to mini player mode"))
        self._theme_btn.setToolTip(tr("Toggle light / dark theme"))
        self._about_btn.setText(tr("ℹ About"))
        self._about_btn.setToolTip(tr("About TubeGrab"))
        self._settings_btn.setText(tr("⚙ Settings"))
        self._settings_btn.setToolTip(tr("Open settings"))

        # Update theme button text and tooltip based on current mode
        self._theme_btn.setText(
            tr("☀ Light") if self._current_theme == "dark" else tr("☾ Dark")
        )
        if (self._config.get("theme_mode") or "dark") == "system":
            self._theme_btn.setToolTip(tr("Following system theme — click to override"))
        else:
            self._theme_btn.setToolTip(tr("Toggle light / dark theme"))

        # Main sections
        self._video_url_lbl.setText(tr("VIDEO URL"))
        self._dl_options_lbl.setText(tr("DOWNLOAD OPTIONS"))
        self._preset_lbl.setText(tr("Preset:"))
        self._preset_manage_btn.setText(tr("Manage…"))
        self._preset_manage_btn.setToolTip(tr("Add, edit or remove quality presets"))
        self._reload_preset_combo()
        self._res_lbl.setText(tr("Resolution:"))
        self._fmt_lbl.setText(tr("Format:"))
        self._bitrate_lbl.setText(tr("Quality:"))
        self._sub_lbl.setText(tr("Subtitles:"))
        self._subtitle_btn.setText(tr("Configure\u2026"))
        self._save_path_lbl.setText(tr("Save to:"))
        self._save_path_input.setPlaceholderText(tr("Select download folder…"))
        self._browse_btn.setText(tr("Browse…"))
        self._browse_btn.setToolTip(tr("Choose download folder"))
        self._download_btn.setText(tr("⬇  Download"))
        self._download_btn.setToolTip(tr("Start downloading the video"))

        # Download list
        self._downloads_hdr_lbl.setText(tr("DOWNLOADS"))
        self._clear_btn.setText(tr("Clear Completed"))
        self._clear_btn.setToolTip(tr("Remove completed, failed, and cancelled items"))
        self._empty_lbl.setText(
            tr("No downloads yet. Paste a URL above to get started.")
        )

        # Subtitle status — only update if currently showing "None"
        if self._subtitle_status_lbl.text() in ("None", "없음"):
            self._subtitle_status_lbl.setText(tr("None"))

        # Sub-widgets
        self._url_input.retranslate_ui()
        self._clipboard_banner.retranslate_ui()
        self._progress_card.retranslate_ui()
        self._tray_icon.retranslate_ui()
        self._mini_player.retranslate_ui()

        # Download items
        for item in self._download_items.values():
            item.retranslate_ui()

    # ------------------------------------------------------------------
    # Theme management
    # ------------------------------------------------------------------

    def load_theme(self, theme: str) -> None:
        """Load and apply a QSS theme.

        *theme* can be ``'dark'``, ``'light'``, or ``'system'``.
        When ``'system'`` is passed the actual theme is resolved from the
        Windows registry and the system watcher is kept active.
        """
        # Resolve "system" to the actual current system theme
        if theme == "system":
            self._config.set("theme_mode", "system")
            self._config.save()
            theme = get_system_theme()
        else:
            # Explicit mode: update theme_mode so watcher doesn't override
            self._config.set("theme_mode", theme)

        qss_path = _STYLES_DIR / f"{theme}.qss"
        if not qss_path.exists():
            logger.warning("Theme file not found: %s", qss_path)
            return

        try:
            qss = qss_path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error("Failed to read theme file %s: %s", qss_path, exc)
            return

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss)

        self._current_theme = theme
        self._config.set("theme", theme)
        self._config.save()

        # Button tooltip hints at system-follow mode when active
        theme_mode = self._config.get("theme_mode") or "dark"
        if theme_mode == "system":
            self._theme_btn.setText(
                tr("☀ Light") if theme == "dark" else tr("☾ Dark")
            )
            self._theme_btn.setToolTip(tr("Following system theme — click to override"))
        else:
            self._theme_btn.setText(tr("☀ Light") if theme == "dark" else tr("☾ Dark"))
            self._theme_btn.setToolTip(tr("Toggle light / dark theme"))
        logger.debug("Theme applied: %s (mode=%s)", theme, theme_mode)

    # ------------------------------------------------------------------
    # Clipboard detection
    # ------------------------------------------------------------------

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._check_clipboard()

    def _check_clipboard(self) -> None:
        """Check the clipboard for a YouTube URL and act according to settings."""
        if not self._config.get("clipboard_detection"):
            return
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if not text or not is_valid_url(text):
            return
        # Don't re-prompt for the same URL or a URL already in the input
        if text == self._last_clipboard_url:
            return
        if text == self._url_input.current_url():
            return
        self._last_clipboard_url = text
        if self._config.get("clipboard_auto_fill"):
            # Silent auto-fill: set the URL directly
            self._url_input._url_edit.setText(text)
            self._status_bar.showMessage(tr("URL auto-filled from clipboard."), 3000)
        else:
            # Show confirmation banner
            self._clipboard_banner.set_url(text)
            self._clipboard_banner.setVisible(True)

    def _on_clipboard_use(self, url: str) -> None:
        """Slot: user accepted the clipboard URL from the banner."""
        self._clipboard_banner.setVisible(False)
        self._url_input._url_edit.setText(url)
        self._status_bar.showMessage(tr("URL loaded from clipboard."), 3000)

    def _on_clipboard_dismiss(self) -> None:
        """Slot: user dismissed the clipboard banner."""
        self._clipboard_banner.setVisible(False)

    # ------------------------------------------------------------------
    # yt-dlp auto-update
    # ------------------------------------------------------------------

    def _check_ytdlp_update(self) -> None:
        """Run yt-dlp version check + auto-update in the background."""
        auto_update = bool(self._config.get("auto_update_ytdlp"))
        worker = UpdateWorker(auto_update=auto_update, parent=self)
        worker.version_checked.connect(self._on_ytdlp_version_checked)
        worker.update_finished.connect(self._on_ytdlp_update_finished)
        self._update_worker = worker
        worker.start()
        logger.info("yt-dlp update check started (auto_update=%s)", auto_update)

    def _on_ytdlp_version_checked(self, current: str, latest: str) -> None:
        """Slot: called once the PyPI version check completes."""
        if latest and latest != current:
            self._status_bar.showMessage(
                tr("yt-dlp update available: {} → {} (updating…)").format(current, latest),
                5000,
            )
            logger.info("yt-dlp update available: %s → %s", current, latest)
        else:
            logger.info("yt-dlp is up to date (%s)", current)

    def _on_ytdlp_update_finished(self, result: object) -> None:
        """Slot: called when the update worker finishes."""
        from app.core.updater import UpdateResult
        r: UpdateResult = result  # type: ignore[assignment]
        if r.updated:
            self._status_bar.showMessage(r.message, 6000)
            if self._config.get("tray_notifications"):
                self._tray_icon.showMessage(
                    "TubeGrab",
                    r.message,
                    QSystemTrayIcon.MessageIcon.Information,
                    4000,
                )
        elif not r.success:
            logger.warning("yt-dlp auto-update failed: %s", r.message)

    # ------------------------------------------------------------------
    # Drag-and-drop support
    # ------------------------------------------------------------------

    def eventFilter(self, obj: object, event: QEvent) -> bool:
        """Application-level event filter to track drag events across all child widgets."""
        if not (isinstance(obj, QWidget) and obj.window() is self):
            return super().eventFilter(obj, event)

        t = event.type()

        if t == QEvent.Type.DragEnter:
            mime = event.mimeData()  # type: ignore[union-attr]
            if not mime.hasFormat(QUEUE_DRAG_MIME):
                self._show_drop_overlay(mime)

        elif t == QEvent.Type.DragLeave:
            # DragLeave fires on each widget during cursor movement; debounce it
            self._drag_hide_timer.start(80)

        elif t == QEvent.Type.Drop:
            self._drop_overlay.hide()
            self._drag_hide_timer.stop()
            mime = event.mimeData()  # type: ignore[union-attr]
            if mime.hasUrls():
                for qurl in mime.urls():
                    if qurl.isLocalFile() and qurl.toLocalFile().lower().endswith(".txt"):
                        self._handle_drop_file(qurl.toLocalFile())
                        return True  # consume — don't let QLineEdit insert the file path

        elif t == QEvent.Type.Resize and obj is self.centralWidget():
            if self._drop_overlay.isVisible():
                self._drop_overlay.setGeometry(self.centralWidget().rect())

        return super().eventFilter(obj, event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        """Accept drags over non-interactive areas of the window."""
        mime = event.mimeData()
        if mime.hasUrls() or (mime.hasText() and is_valid_url(mime.text().strip())):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        """Hide overlay when drag leaves the main window."""
        self._drop_overlay.hide()
        self._drag_hide_timer.stop()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        """Handle drops on non-interactive areas of the window."""
        self._drop_overlay.hide()
        self._drag_hide_timer.stop()
        mime = event.mimeData()
        if mime.hasUrls():
            for qurl in mime.urls():
                if qurl.isLocalFile():
                    path = qurl.toLocalFile()
                    if path.lower().endswith(".txt"):
                        self._handle_drop_file(path)
                        event.acceptProposedAction()
                        return
                else:
                    raw = qurl.toString()
                    if is_valid_url(raw):
                        self._handle_drop_url(raw)
                        event.acceptProposedAction()
                        return
        elif mime.hasText():
            text = mime.text().strip()
            if is_valid_url(text):
                self._handle_drop_url(text)
                event.acceptProposedAction()
                return
        event.ignore()

    def _show_drop_overlay(self, mime) -> None:  # type: ignore[no-untyped-def]
        """Determine drop type from MIME data and show the appropriate overlay mode."""
        if mime.hasUrls():
            for qurl in mime.urls():
                if qurl.isLocalFile():
                    if qurl.toLocalFile().lower().endswith(".txt"):
                        self._drop_overlay.show_file_mode()
                        return
                else:
                    if is_valid_url(qurl.toString()):
                        self._drop_overlay.show_url_mode()
                        return
        if mime.hasText() and is_valid_url(mime.text().strip()):
            self._drop_overlay.show_url_mode()
            return
        self._drop_overlay.show_invalid_mode()

    def _check_hide_drop_overlay(self) -> None:
        """Hide overlay if the cursor has left our window (called after debounce timer)."""
        widget_at = QApplication.widgetAt(QCursor.pos())
        if widget_at is None or widget_at.window() is not self:
            self._drop_overlay.hide()

    def _handle_drop_url(self, url: str) -> None:
        """Handle a YouTube URL dropped onto the window."""
        self._url_input.set_url(url)
        self._status_bar.showMessage(tr("URL dropped: {}").format(url[:60]), 4000)
        logger.info("URL dropped: %s", url)

    def _handle_drop_file(self, path: str) -> None:
        """Read a dropped .txt file and open the BatchDialog pre-filled with its contents."""
        try:
            content = Path(path).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            self._status_bar.showMessage(tr("Could not read dropped file."), 4000)
            logger.warning("Could not read dropped file: %s", path)
            return
        dialog = BatchDialog(self._config, parent=self)
        dialog.set_initial_text(content)
        dialog.batch_download_requested.connect(self._on_batch_download_requested)
        dialog.exec()

    # ------------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        # Minimize to tray unless force-quit or tray not available
        if (
            not self._force_quit
            and self._config.get("minimize_to_tray")
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            event.ignore()
            self.hide()
            self._tray_icon.showMessage(
                "TubeGrab",
                tr("TubeGrab is running in the background."),
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            return

        logger.info("TubeGrab shutting down — cancelling all downloads")
        self._download_manager.cancel_all()

        for worker in list(self._download_manager._workers.values()):
            if worker.isRunning():
                worker.quit()
                finished = worker.wait(5000)
                if not finished:
                    logger.warning("Worker did not stop in time; terminating")
                    worker.terminate()
                    worker.wait(2000)

        if self._metadata_worker is not None and self._metadata_worker.isRunning():
            self._metadata_worker.quit()
            self._metadata_worker.wait(3000)

        if self._playlist_worker is not None and self._playlist_worker.isRunning():
            self._playlist_worker.quit()
            self._playlist_worker.wait(3000)

        if self._update_worker is not None and self._update_worker.isRunning():
            self._update_worker.quit()
            self._update_worker.wait(5000)

        self._schedule_worker.stop()
        if self._schedule_worker.isRunning():
            self._schedule_worker.wait(3000)

        self._tray_icon.hide()
        event.accept()
