"""
ChannelDialog — manage channel subscriptions and queue new videos for download.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.channel_fetcher import ChannelEntry
from app.core.subscription_manager import SubscriptionManager
from app.models.channel_subscription import ChannelSubscription
from app.utils.config import Config
from app.utils.i18n import tr
from app.utils.logger import get_logger
from app.workers.channel_worker import ChannelFetchWorker, ChannelInfoWorker

logger = get_logger("ui.dialogs.channel_dialog")

_RESOLUTIONS = ["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
_FORMATS = ["mp4", "webm", "mp3", "m4a"]


# ---------------------------------------------------------------------------
# Add / Edit channel sub-dialog
# ---------------------------------------------------------------------------

class _ChannelEditDialog(QDialog):
    """Modal form for adding or editing a ChannelSubscription."""

    def __init__(
        self,
        config: Config,
        subscription: ChannelSubscription | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._editing = subscription is not None
        self._info_worker: ChannelInfoWorker | None = None

        title = tr("Edit Channel") if self._editing else tr("Add Channel")
        self.setWindowTitle(title)
        self.setMinimumWidth(480)
        self.setModal(True)

        self._build_ui(subscription)

    # ------------------------------------------------------------------

    def _build_ui(self, sub: ChannelSubscription | None) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # Channel URL
        layout.addWidget(QLabel(tr("Channel URL:")))
        url_row = QHBoxLayout()
        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("https://www.youtube.com/@channel")
        if sub:
            self._url_input.setText(sub.url)
            self._url_input.setReadOnly(self._editing)
        url_row.addWidget(self._url_input)
        self._detect_btn = QPushButton(tr("Auto-detect Name"))
        self._detect_btn.setFixedWidth(140)
        self._detect_btn.clicked.connect(self._on_detect)
        url_row.addWidget(self._detect_btn)
        layout.addLayout(url_row)

        # Channel name
        layout.addWidget(QLabel(tr("Name:")))
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText(tr("Channel name"))
        if sub:
            self._name_input.setText(sub.name)
        layout.addWidget(self._name_input)

        # Max videos
        max_row = QHBoxLayout()
        max_row.addWidget(QLabel(tr("Max Videos:")))
        self._max_spin = QSpinBox()
        self._max_spin.setRange(1, 200)
        self._max_spin.setValue(sub.max_videos if sub else 10)
        self._max_spin.setFixedWidth(80)
        max_row.addWidget(self._max_spin)
        max_row.addStretch()
        layout.addLayout(max_row)

        # Resolution
        res_row = QHBoxLayout()
        res_row.addWidget(QLabel(tr("Resolution:")))
        self._res_combo = QComboBox()
        self._res_combo.addItems(_RESOLUTIONS)
        self._res_combo.setCurrentText(sub.resolution if sub else "Best")
        res_row.addWidget(self._res_combo)
        res_row.addStretch()
        layout.addLayout(res_row)

        # Format
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel(tr("Format:")))
        self._fmt_combo = QComboBox()
        self._fmt_combo.addItems([f.upper() for f in _FORMATS])
        self._fmt_combo.setCurrentText((sub.format if sub else "mp4").upper())
        fmt_row.addWidget(self._fmt_combo)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)

        # Save path
        layout.addWidget(QLabel(tr("Save to:")))
        path_row = QHBoxLayout()
        default_path = str(Path.home() / "Downloads")
        self._path_input = QLineEdit()
        self._path_input.setPlaceholderText(default_path)
        if sub and sub.save_path:
            self._path_input.setText(sub.save_path)
        elif not sub:
            self._path_input.setText(self._config.get("download_path") or default_path)
        path_row.addWidget(self._path_input)
        browse_btn = QPushButton(tr("Browse…"))
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._on_browse)
        path_row.addWidget(browse_btn)
        layout.addLayout(path_row)

        # Status label (for auto-detect feedback)
        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("statusLabel")
        layout.addWidget(self._status_lbl)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton(tr("Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        self._save_btn = QPushButton(tr("Save"))
        self._save_btn.setDefault(True)
        self._save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self._save_btn)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------

    def _on_browse(self) -> None:
        current = self._path_input.text() or str(Path.home() / "Downloads")
        folder = QFileDialog.getExistingDirectory(
            self, tr("Select Download Folder"), current, QFileDialog.Option.ShowDirsOnly
        )
        if folder:
            self._path_input.setText(folder)

    def _on_detect(self) -> None:
        url = self._url_input.text().strip()
        if not url:
            self._status_lbl.setText(tr("Please enter a URL first."))
            return
        self._detect_btn.setEnabled(False)
        self._status_lbl.setText(tr("Fetching channel info…"))
        self._info_worker = ChannelInfoWorker(url, parent=self)
        self._info_worker.finished.connect(self._on_info_fetched)
        self._info_worker.error.connect(self._on_info_error)
        self._info_worker.start()

    def _on_info_fetched(self, name: str, channel_id: str) -> None:
        self._name_input.setText(name)
        self._status_lbl.setText(f"✔ {name}")
        self._detect_btn.setEnabled(True)
        self._info_worker = None

    def _on_info_error(self, msg: str) -> None:
        self._status_lbl.setText(tr("Error: {}").format(msg[:60]))
        self._detect_btn.setEnabled(True)
        self._info_worker = None

    def _on_save(self) -> None:
        url = self._url_input.text().strip()
        name = self._name_input.text().strip()
        if not url:
            self._status_lbl.setText(tr("Please enter a URL first."))
            return
        if not name:
            name = url
        self.accept()

    # ------------------------------------------------------------------
    # Result accessor
    # ------------------------------------------------------------------

    def get_subscription(self, existing: ChannelSubscription | None = None) -> ChannelSubscription:
        url = self._url_input.text().strip()
        name = self._name_input.text().strip() or url
        fmt = self._fmt_combo.currentText().lower()
        channel_id = existing.channel_id if existing else ""
        last_video_ids = existing.last_video_ids if existing else []
        last_checked = existing.last_checked if existing else ""

        return ChannelSubscription(
            url=url,
            name=name,
            channel_id=channel_id,
            max_videos=self._max_spin.value(),
            resolution=self._res_combo.currentText(),
            format=fmt,
            save_path=self._path_input.text().strip(),
            enabled=existing.enabled if existing else True,
            last_checked=last_checked,
            last_video_ids=last_video_ids,
        )


# ---------------------------------------------------------------------------
# New-videos selection sub-dialog
# ---------------------------------------------------------------------------

class _NewVideosDialog(QDialog):
    """Shows newly found videos for a channel and lets the user select which to download."""

    download_selected: Signal = Signal(list)  # list[str] urls

    def __init__(
        self,
        channel_name: str,
        entries: list[ChannelEntry],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("New Videos — {}").format(channel_name))
        self.setMinimumSize(600, 400)
        self.setModal(True)
        self._entries = entries
        self._build_ui(channel_name)

    def _build_ui(self, channel_name: str) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 16, 16, 16)

        header = QLabel(
            tr("{} new video(s) found for {}").format(len(self._entries), channel_name)
        )
        header.setObjectName("sectionLabel")
        layout.addWidget(header)

        self._table = QTableWidget(len(self._entries), 3)
        self._table.setHorizontalHeaderLabels(["", tr("Title"), tr("Duration")])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 32)
        self._table.setColumnWidth(2, 80)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        self._checkboxes: list[QCheckBox] = []
        for row, entry in enumerate(self._entries):
            cb = QCheckBox()
            cb.setChecked(True)
            cb_widget = QWidget()
            cb_layout = QHBoxLayout(cb_widget)
            cb_layout.setContentsMargins(4, 0, 0, 0)
            cb_layout.addWidget(cb)
            self._table.setCellWidget(row, 0, cb_widget)
            self._checkboxes.append(cb)

            title_item = QTableWidgetItem(entry.title)
            title_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self._table.setItem(row, 1, title_item)

            dur = entry.duration
            if dur:
                h, rem = divmod(dur, 3600)
                m, s = divmod(rem, 60)
                dur_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
            else:
                dur_str = "—"
            dur_item = QTableWidgetItem(dur_str)
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dur_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self._table.setItem(row, 2, dur_item)

        layout.addWidget(self._table)

        sel_row = QHBoxLayout()
        sel_all_btn = QPushButton(tr("Select All"))
        sel_all_btn.clicked.connect(lambda: [cb.setChecked(True) for cb in self._checkboxes])
        desel_all_btn = QPushButton(tr("Deselect All"))
        desel_all_btn.clicked.connect(lambda: [cb.setChecked(False) for cb in self._checkboxes])
        sel_row.addWidget(sel_all_btn)
        sel_row.addWidget(desel_all_btn)
        sel_row.addStretch()
        layout.addLayout(sel_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton(tr("Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        self._dl_btn = QPushButton(tr("Download Selected ({})").format(len(self._entries)))
        self._dl_btn.setDefault(True)
        self._dl_btn.clicked.connect(self._on_download)
        btn_row.addWidget(self._dl_btn)
        layout.addLayout(btn_row)

        for cb in self._checkboxes:
            cb.toggled.connect(self._update_download_btn)

    def _update_download_btn(self) -> None:
        count = sum(1 for cb in self._checkboxes if cb.isChecked())
        self._dl_btn.setText(tr("Download Selected ({})").format(count))
        self._dl_btn.setEnabled(count > 0)

    def _on_download(self) -> None:
        selected = [
            self._entries[i].url
            for i, cb in enumerate(self._checkboxes)
            if cb.isChecked()
        ]
        self.download_selected.emit(selected)
        self.accept()

    def get_new_video_ids(self) -> list[str]:
        """Return IDs of all checked entries (to mark as queued)."""
        return [
            self._entries[i].video_id
            for i, cb in enumerate(self._checkboxes)
            if cb.isChecked() and self._entries[i].video_id
        ]


# ---------------------------------------------------------------------------
# Main ChannelDialog
# ---------------------------------------------------------------------------

_COL_ENABLED = 0
_COL_NAME = 1
_COL_URL = 2
_COL_MAX = 3
_COL_RESOLUTION = 4
_COL_FORMAT = 5
_COL_LAST_CHECKED = 6
_COL_ACTIONS = 7
_NUM_COLS = 8


class ChannelDialog(QDialog):
    """Manage channel subscriptions and queue new videos for download.

    Signals:
        download_requested: (urls, resolution, fmt, save_path) — same contract
                            as PlaylistDialog, so MainWindow can reuse the same slot.
    """

    download_requested: Signal = Signal(list, str, str, str)

    def __init__(
        self,
        subscription_manager: SubscriptionManager,
        config: Config,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._manager = subscription_manager
        self._config = config
        self._fetch_worker: ChannelFetchWorker | None = None
        self._refresh_queue: list[ChannelSubscription] = []  # for Refresh All
        self._refresh_results: list[tuple[str, str, str]] = []  # (url, resolution, fmt, save_path) batched
        self._pending_download_batches: list[tuple[list[str], str, str, str]] = []

        self.setWindowTitle(tr("Channel Subscriptions"))
        self.setMinimumSize(860, 500)
        self.setModal(True)

        self._build_ui()
        self._populate_table()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header label
        header = QLabel(tr("CHANNEL SUBSCRIPTIONS"))
        header.setObjectName("sectionLabel")
        layout.addWidget(header)

        # Toolbar
        toolbar = QHBoxLayout()
        self._add_btn = QPushButton(tr("+ Add Channel"))
        self._add_btn.clicked.connect(self._on_add)
        toolbar.addWidget(self._add_btn)

        self._remove_btn = QPushButton(tr("Remove"))
        self._remove_btn.clicked.connect(self._on_remove)
        self._remove_btn.setEnabled(False)
        toolbar.addWidget(self._remove_btn)

        self._edit_btn = QPushButton(tr("Edit"))
        self._edit_btn.clicked.connect(self._on_edit)
        self._edit_btn.setEnabled(False)
        toolbar.addWidget(self._edit_btn)

        toolbar.addStretch()

        self._refresh_sel_btn = QPushButton(tr("↺ Refresh Selected"))
        self._refresh_sel_btn.clicked.connect(self._on_refresh_selected)
        self._refresh_sel_btn.setEnabled(False)
        toolbar.addWidget(self._refresh_sel_btn)

        self._refresh_all_btn = QPushButton(tr("↺ Refresh All"))
        self._refresh_all_btn.clicked.connect(self._on_refresh_all)
        toolbar.addWidget(self._refresh_all_btn)

        layout.addLayout(toolbar)

        # Table
        self._table = QTableWidget(0, _NUM_COLS)
        self._table.setHorizontalHeaderLabels([
            tr("On"),
            tr("Name"),
            tr("URL"),
            tr("Max"),
            tr("Resolution"),
            tr("Format"),
            tr("Last Checked"),
            tr("Actions"),
        ])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(_COL_ENABLED, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_NAME, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(_COL_URL, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(_COL_MAX, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_RESOLUTION, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_FORMAT, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_LAST_CHECKED, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_ACTIONS, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(_COL_ENABLED, 36)
        self._table.setColumnWidth(_COL_MAX, 50)
        self._table.setColumnWidth(_COL_RESOLUTION, 80)
        self._table.setColumnWidth(_COL_FORMAT, 60)
        self._table.setColumnWidth(_COL_LAST_CHECKED, 140)
        self._table.setColumnWidth(_COL_ACTIONS, 110)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._table)

        # Status label
        self._status_lbl = QLabel(tr("Ready"))
        self._status_lbl.setObjectName("statusLabel")
        layout.addWidget(self._status_lbl)

        # Close button
        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton(tr("Close"))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)

    def _populate_table(self) -> None:
        """Reload the table from the subscription manager."""
        self._table.setRowCount(0)
        for sub in self._manager.get_all():
            self._append_row(sub)
        self._on_selection_changed()

    def _append_row(self, sub: ChannelSubscription) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)

        # Enabled checkbox
        cb = QCheckBox()
        cb.setChecked(sub.enabled)
        cb_widget = QWidget()
        cb_layout = QHBoxLayout(cb_widget)
        cb_layout.setContentsMargins(4, 0, 0, 0)
        cb_layout.addWidget(cb)
        cb.toggled.connect(lambda checked, url=sub.url: self._on_toggle_enabled(url, checked))
        self._table.setCellWidget(row, _COL_ENABLED, cb_widget)

        def _item(text: str) -> QTableWidgetItem:
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            return item

        self._table.setItem(row, _COL_NAME, _item(sub.name))
        self._table.setItem(row, _COL_URL, _item(sub.url))
        self._table.setItem(row, _COL_MAX, _item(str(sub.max_videos)))
        self._table.setItem(row, _COL_RESOLUTION, _item(sub.resolution))
        self._table.setItem(row, _COL_FORMAT, _item(sub.format.upper()))
        last = sub.last_checked[:16].replace("T", " ") if sub.last_checked else tr("Never")
        self._table.setItem(row, _COL_LAST_CHECKED, _item(last))

        # Individual refresh button
        refresh_btn = QPushButton(tr("↺ Refresh"))
        refresh_btn.setFixedHeight(26)
        refresh_btn.clicked.connect(lambda _, url=sub.url: self._on_refresh_one(url))
        self._table.setCellWidget(row, _COL_ACTIONS, refresh_btn)

    def _update_row(self, row: int, sub: ChannelSubscription) -> None:
        """Update table row data without rebuilding it."""
        def _item(text: str) -> QTableWidgetItem:
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            return item

        self._table.item(row, _COL_NAME).setText(sub.name)
        self._table.item(row, _COL_MAX).setText(str(sub.max_videos))
        self._table.item(row, _COL_RESOLUTION).setText(sub.resolution)
        self._table.item(row, _COL_FORMAT).setText(sub.format.upper())
        last = sub.last_checked[:16].replace("T", " ") if sub.last_checked else tr("Never")
        self._table.item(row, _COL_LAST_CHECKED).setText(last)

    # ------------------------------------------------------------------
    # Toolbar slots
    # ------------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        has_sel = bool(self._table.selectedItems())
        self._remove_btn.setEnabled(has_sel)
        self._edit_btn.setEnabled(has_sel)
        self._refresh_sel_btn.setEnabled(has_sel)

    def _on_toggle_enabled(self, url: str, checked: bool) -> None:
        sub = self._manager.get_by_url(url)
        if sub:
            sub.enabled = checked
            self._manager.update(sub)

    def _on_add(self) -> None:
        dlg = _ChannelEditDialog(self._config, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_sub = dlg.get_subscription()
            if self._manager.get_by_url(new_sub.url):
                QMessageBox.warning(
                    self,
                    tr("Duplicate"),
                    tr("This channel URL is already subscribed."),
                )
                return
            self._manager.add(new_sub)
            self._append_row(new_sub)
            logger.info("Added subscription: %s", new_sub.name)

    def _on_remove(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        url = self._table.item(row, _COL_URL).text()
        name = self._table.item(row, _COL_NAME).text()
        reply = QMessageBox.question(
            self,
            tr("Remove Channel"),
            tr("Remove subscription for {}?").format(name),
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._manager.remove(url)
            self._table.removeRow(row)
            logger.info("Removed subscription: %s", url)

    def _on_edit(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        url = self._table.item(row, _COL_URL).text()
        sub = self._manager.get_by_url(url)
        if not sub:
            return
        dlg = _ChannelEditDialog(self._config, subscription=sub, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            updated = dlg.get_subscription(existing=sub)
            self._manager.update(updated)
            self._update_row(row, updated)
            logger.info("Updated subscription: %s", updated.name)

    # ------------------------------------------------------------------
    # Refresh — single channel
    # ------------------------------------------------------------------

    def _on_refresh_selected(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        url = self._table.item(row, _COL_URL).text()
        self._on_refresh_one(url)

    def _on_refresh_one(self, url: str) -> None:
        if self._fetch_worker and self._fetch_worker.isRunning():
            self._status_lbl.setText(tr("Already fetching, please wait…"))
            return
        sub = self._manager.get_by_url(url)
        if not sub:
            return
        self._set_buttons_enabled(False)
        self._status_lbl.setText(tr("Fetching {}…").format(sub.name))
        self._fetch_worker = ChannelFetchWorker(sub, parent=self)
        self._fetch_worker.progress.connect(
            lambda cur, tot: self._status_lbl.setText(
                tr("Fetching {}: {}/{}…").format(sub.name, cur, tot)
            )
        )
        self._fetch_worker.finished.connect(self._on_single_fetch_finished)
        self._fetch_worker.error.connect(self._on_single_fetch_error)
        self._fetch_worker.start()

    def _on_single_fetch_finished(self, url: str, entries: list) -> None:
        self._set_buttons_enabled(True)
        sub = self._manager.get_by_url(url)
        if not sub:
            return

        # Update last_checked
        sub.last_checked = datetime.now().isoformat()
        self._manager.update(sub)
        self._refresh_last_checked_cell(url, sub.last_checked)

        if not entries:
            self._status_lbl.setText(tr("No new videos found for {}.").format(sub.name))
            logger.info("No new videos for %s", sub.name)
            return

        self._status_lbl.setText(
            tr("{} new video(s) found for {}").format(len(entries), sub.name)
        )

        # Show selection dialog
        sel_dlg = _NewVideosDialog(sub.name, entries, parent=self)
        sel_dlg.download_selected.connect(
            lambda urls, _sub=sub: self._queue_channel_download(urls, _sub, entries)
        )
        sel_dlg.exec()

    def _on_single_fetch_error(self, url: str, msg: str) -> None:
        self._set_buttons_enabled(True)
        sub = self._manager.get_by_url(url)
        name = sub.name if sub else url
        self._status_lbl.setText(tr("Error: {}").format(msg[:80]))
        logger.error("Fetch error for %s: %s", name, msg)

    # ------------------------------------------------------------------
    # Refresh All
    # ------------------------------------------------------------------

    def _on_refresh_all(self) -> None:
        if self._fetch_worker and self._fetch_worker.isRunning():
            self._status_lbl.setText(tr("Already fetching, please wait…"))
            return
        enabled = [s for s in self._manager.get_all() if s.enabled]
        if not enabled:
            self._status_lbl.setText(tr("No enabled channels to refresh."))
            return
        self._refresh_queue = list(enabled)
        self._pending_download_batches = []
        self._set_buttons_enabled(False)
        self._status_lbl.setText(
            tr("Refreshing all channels (0/{})…").format(len(self._refresh_queue))
        )
        self._start_next_refresh()

    def _start_next_refresh(self) -> None:
        if not self._refresh_queue:
            self._on_refresh_all_done()
            return

        sub = self._refresh_queue.pop(0)
        remaining = len(self._refresh_queue)
        self._status_lbl.setText(tr("Fetching {}… ({} remaining)").format(sub.name, remaining))

        self._fetch_worker = ChannelFetchWorker(sub, parent=self)
        self._fetch_worker.finished.connect(self._on_batch_fetch_finished)
        self._fetch_worker.error.connect(self._on_batch_fetch_error)
        self._fetch_worker.start()

    def _on_batch_fetch_finished(self, url: str, entries: list) -> None:
        sub = self._manager.get_by_url(url)
        if sub and entries:
            # Auto-queue all new videos
            new_ids = [e.video_id for e in entries if e.video_id]
            sub.last_video_ids = list(set(sub.last_video_ids) | set(new_ids))
            sub.last_checked = datetime.now().isoformat()
            self._manager.update(sub)
            self._refresh_last_checked_cell(url, sub.last_checked)

            urls = [e.url for e in entries]
            save_path = sub.save_path or self._config.get("download_path") or str(Path.home() / "Downloads")
            self._pending_download_batches.append(
                (urls, sub.resolution, sub.format, save_path)
            )
            logger.info("Batch: queuing %d videos from %s", len(urls), sub.name)
        elif sub:
            sub.last_checked = datetime.now().isoformat()
            self._manager.update(sub)
            self._refresh_last_checked_cell(url, sub.last_checked)

        self._start_next_refresh()

    def _on_batch_fetch_error(self, url: str, msg: str) -> None:
        sub = self._manager.get_by_url(url)
        logger.error("Batch fetch error for %s: %s", url, msg)
        self._start_next_refresh()  # continue with remaining channels

    def _on_refresh_all_done(self) -> None:
        self._set_buttons_enabled(True)
        total = sum(len(batch[0]) for batch in self._pending_download_batches)

        if total == 0:
            self._status_lbl.setText(tr("Refresh complete — no new videos found."))
            return

        self._status_lbl.setText(
            tr("Refresh complete — queuing {} new video(s)…").format(total)
        )
        for urls, resolution, fmt, save_path in self._pending_download_batches:
            self.download_requested.emit(urls, resolution, fmt, save_path)

        self._pending_download_batches = []

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _queue_channel_download(
        self,
        urls: list[str],
        sub: ChannelSubscription,
        all_entries: list[ChannelEntry],
    ) -> None:
        """Queue selected URLs and update subscription's last_video_ids."""
        # Mark all fetched IDs (not just selected) to avoid re-fetching next time
        new_ids = [e.video_id for e in all_entries if e.video_id]
        sub.last_video_ids = list(set(sub.last_video_ids) | set(new_ids))
        sub.last_checked = datetime.now().isoformat()
        self._manager.update(sub)
        self._refresh_last_checked_cell(sub.url, sub.last_checked)

        save_path = sub.save_path or self._config.get("download_path") or str(Path.home() / "Downloads")
        self.download_requested.emit(urls, sub.resolution, sub.format, save_path)
        self._status_lbl.setText(tr("Queued {} videos for download").format(len(urls)))

    def _refresh_last_checked_cell(self, url: str, last_checked: str) -> None:
        """Update the Last Checked cell for the given URL."""
        for row in range(self._table.rowCount()):
            if self._table.item(row, _COL_URL) and self._table.item(row, _COL_URL).text() == url:
                last = last_checked[:16].replace("T", " ") if last_checked else tr("Never")
                item = self._table.item(row, _COL_LAST_CHECKED)
                if item:
                    item.setText(last)
                break

    def _set_buttons_enabled(self, enabled: bool) -> None:
        self._add_btn.setEnabled(enabled)
        self._remove_btn.setEnabled(enabled)
        self._edit_btn.setEnabled(enabled)
        self._refresh_sel_btn.setEnabled(enabled)
        self._refresh_all_btn.setEnabled(enabled)
        for row in range(self._table.rowCount()):
            btn = self._table.cellWidget(row, _COL_ACTIONS)
            if btn:
                btn.setEnabled(enabled)
