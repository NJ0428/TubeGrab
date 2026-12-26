"""
ScheduleDialog — manage scheduled downloads.

Features:
  - Table listing all schedules (enabled toggle, URL/title, time, repeat, next run, actions)
  - Add dialog with date/time picker, repeat mode, resolution, format, save path
  - Delete button per row
  - Enable/disable toggle per row
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.schedule_manager import ScheduleManager
from app.models.scheduled_download import ScheduledDownload
from app.utils.config import Config
from app.utils.i18n import tr
from app.utils.logger import get_logger

logger = get_logger("ui.dialogs.schedule_dialog")

_RESOLUTIONS = ["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
_FORMATS = ["mp4", "webm", "mp3", "m4a"]
_REPEATS = ["once", "daily", "weekly"]

_COL_ENABLED = 0
_COL_TITLE = 1
_COL_TIME = 2
_COL_REPEAT = 3
_COL_NEXT = 4
_COL_ACTIONS = 5
_NUM_COLS = 6


# ---------------------------------------------------------------------------
# Add / Edit schedule form dialog
# ---------------------------------------------------------------------------

class _ScheduleEditDialog(QDialog):
    """Modal form for adding or editing a ScheduledDownload."""

    def __init__(
        self,
        config: Config,
        schedule: ScheduledDownload | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._editing = schedule is not None

        title = tr("Edit Schedule") if self._editing else tr("Add Schedule")
        self.setWindowTitle(title)
        self.setMinimumWidth(500)
        self.setModal(True)

        self._build_ui(schedule)

    # ------------------------------------------------------------------

    def _build_ui(self, sched: ScheduledDownload | None) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # URL
        layout.addWidget(QLabel(tr("Video URL:")))
        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        if sched:
            self._url_input.setText(sched.url)
        layout.addWidget(self._url_input)

        # Scheduled time
        layout.addWidget(QLabel(tr("Scheduled Time:")))
        self._dt_edit = QDateTimeEdit()
        self._dt_edit.setDisplayFormat("yyyy-MM-dd  HH:mm")
        self._dt_edit.setCalendarPopup(True)
        if sched and sched.scheduled_time:
            try:
                dt = datetime.fromisoformat(sched.scheduled_time)
            except ValueError:
                dt = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=1)
        else:
            # Default: next hour, rounded
            dt = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=1)
        from PySide6.QtCore import QDateTime
        self._dt_edit.setDateTime(QDateTime(
            dt.year, dt.month, dt.day,
            dt.hour, dt.minute, 0,
        ))
        layout.addWidget(self._dt_edit)

        # Repeat
        repeat_row = QHBoxLayout()
        repeat_row.addWidget(QLabel(tr("Repeat:")))
        self._repeat_combo = QComboBox()
        self._repeat_combo.addItems([tr("Once"), tr("Daily"), tr("Weekly")])
        if sched:
            idx = {"once": 0, "daily": 1, "weekly": 2}.get(sched.repeat, 0)
            self._repeat_combo.setCurrentIndex(idx)
        repeat_row.addWidget(self._repeat_combo)
        repeat_row.addStretch()
        layout.addLayout(repeat_row)

        # Resolution
        res_row = QHBoxLayout()
        res_row.addWidget(QLabel(tr("Resolution:")))
        self._res_combo = QComboBox()
        self._res_combo.addItems(_RESOLUTIONS)
        self._res_combo.setCurrentText(sched.resolution if sched else "Best")
        res_row.addWidget(self._res_combo)
        res_row.addStretch()
        layout.addLayout(res_row)

        # Format
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel(tr("Format:")))
        self._fmt_combo = QComboBox()
        self._fmt_combo.addItems([f.upper() for f in _FORMATS])
        self._fmt_combo.setCurrentText((sched.format if sched else "mp4").upper())
        fmt_row.addWidget(self._fmt_combo)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)

        # Save path
        layout.addWidget(QLabel(tr("Save to:")))
        path_row = QHBoxLayout()
        default_path = str(Path.home() / "Downloads")
        self._path_input = QLineEdit()
        self._path_input.setPlaceholderText(default_path)
        if sched and sched.save_path:
            self._path_input.setText(sched.save_path)
        elif not sched:
            self._path_input.setText(self._config.get("download_path") or default_path)
        path_row.addWidget(self._path_input)
        browse_btn = QPushButton(tr("Browse…"))
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._on_browse)
        path_row.addWidget(browse_btn)
        layout.addLayout(path_row)

        # Status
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

    def _on_save(self) -> None:
        url = self._url_input.text().strip()
        if not url:
            self._status_lbl.setText(tr("Please enter a URL first."))
            return
        self.accept()

    # ------------------------------------------------------------------
    # Result accessor
    # ------------------------------------------------------------------

    def get_schedule(self, existing: ScheduledDownload | None = None) -> ScheduledDownload:
        url = self._url_input.text().strip()
        qdt = self._dt_edit.dateTime()
        dt = datetime(
            qdt.date().year(), qdt.date().month(), qdt.date().day(),
            qdt.time().hour(), qdt.time().minute(), 0,
        )
        repeat_map = {0: "once", 1: "daily", 2: "weekly"}
        repeat = repeat_map[self._repeat_combo.currentIndex()]
        fmt = self._fmt_combo.currentText().lower()

        return ScheduledDownload(
            schedule_id=existing.schedule_id if existing else __import__("uuid").uuid4().__str__(),
            url=url,
            title=existing.title if existing else url,
            scheduled_time=dt.isoformat(),
            repeat=repeat,
            resolution=self._res_combo.currentText(),
            format=fmt,
            save_path=self._path_input.text().strip(),
            enabled=existing.enabled if existing else True,
            last_run=existing.last_run if existing else "",
        )


# ---------------------------------------------------------------------------
# Main ScheduleDialog
# ---------------------------------------------------------------------------

def _next_run_text(sched: ScheduledDownload) -> str:
    """Return a human-readable string for when the schedule will next fire."""
    if not sched.enabled:
        return tr("Disabled")
    if not sched.scheduled_time:
        return "—"
    try:
        target = datetime.fromisoformat(sched.scheduled_time)
    except ValueError:
        return "—"

    now = datetime.now()

    if sched.repeat == "once":
        if sched.last_run:
            return tr("Done")
        return target.strftime("%Y-%m-%d %H:%M")

    if sched.repeat == "daily":
        # Next occurrence today or tomorrow
        candidate = now.replace(hour=target.hour, minute=target.minute, second=0, microsecond=0)
        if candidate <= now:
            from datetime import timedelta
            candidate += timedelta(days=1)
        return candidate.strftime("%m-%d %H:%M")

    if sched.repeat == "weekly":
        # Next occurrence this or next week on target weekday
        from datetime import timedelta
        days_ahead = (target.weekday() - now.weekday()) % 7
        candidate = (now + timedelta(days=days_ahead)).replace(
            hour=target.hour, minute=target.minute, second=0, microsecond=0
        )
        if candidate <= now:
            candidate += timedelta(weeks=1)
        return candidate.strftime("%m-%d %H:%M")

    return "—"


class ScheduleDialog(QDialog):
    """Manage scheduled downloads."""

    def __init__(
        self,
        schedule_manager: ScheduleManager,
        config: Config,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._manager = schedule_manager
        self._config = config

        self.setWindowTitle(tr("Scheduled Downloads"))
        self.setMinimumSize(820, 480)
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

        header = QLabel(tr("SCHEDULED DOWNLOADS"))
        header.setObjectName("sectionLabel")
        layout.addWidget(header)

        # Toolbar
        toolbar = QHBoxLayout()
        self._add_btn = QPushButton(tr("+ Add Schedule"))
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
        layout.addLayout(toolbar)

        # Table
        self._table = QTableWidget(0, _NUM_COLS)
        self._table.setHorizontalHeaderLabels([
            tr("On"),
            tr("URL / Title"),
            tr("Scheduled Time"),
            tr("Repeat"),
            tr("Next Run"),
            tr("Actions"),
        ])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(_COL_ENABLED, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_TITLE, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(_COL_TIME, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_REPEAT, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_NEXT, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_ACTIONS, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(_COL_ENABLED, 36)
        self._table.setColumnWidth(_COL_TIME, 140)
        self._table.setColumnWidth(_COL_REPEAT, 80)
        self._table.setColumnWidth(_COL_NEXT, 110)
        self._table.setColumnWidth(_COL_ACTIONS, 80)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._table)

        # Status
        self._status_lbl = QLabel(tr("Ready"))
        self._status_lbl.setObjectName("statusLabel")
        layout.addWidget(self._status_lbl)

        # Close
        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton(tr("Close"))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)

    def _populate_table(self) -> None:
        self._table.setRowCount(0)
        for sched in self._manager.get_all():
            self._append_row(sched)
        self._on_selection_changed()

    def _append_row(self, sched: ScheduledDownload) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)

        # Enabled checkbox
        cb = QCheckBox()
        cb.setChecked(sched.enabled)
        cb_widget = QWidget()
        cb_layout = QHBoxLayout(cb_widget)
        cb_layout.setContentsMargins(4, 0, 0, 0)
        cb_layout.addWidget(cb)
        cb.toggled.connect(
            lambda checked, sid=sched.schedule_id: self._on_toggle_enabled(sid, checked)
        )
        self._table.setCellWidget(row, _COL_ENABLED, cb_widget)

        def _item(text: str) -> QTableWidgetItem:
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            return item

        display_title = sched.title if sched.title and sched.title != sched.url else sched.url
        self._table.setItem(row, _COL_TITLE, _item(display_title))

        # Scheduled time
        try:
            dt = datetime.fromisoformat(sched.scheduled_time)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            time_str = sched.scheduled_time or "—"
        self._table.setItem(row, _COL_TIME, _item(time_str))

        # Repeat label
        repeat_labels = {"once": tr("Once"), "daily": tr("Daily"), "weekly": tr("Weekly")}
        self._table.setItem(row, _COL_REPEAT, _item(repeat_labels.get(sched.repeat, sched.repeat)))

        # Next run
        self._table.setItem(row, _COL_NEXT, _item(_next_run_text(sched)))

        # Delete button
        del_btn = QPushButton(tr("Remove"))
        del_btn.setFixedHeight(26)
        del_btn.clicked.connect(lambda _, sid=sched.schedule_id: self._on_remove_by_id(sid))
        self._table.setCellWidget(row, _COL_ACTIONS, del_btn)

    def _update_row(self, row: int, sched: ScheduledDownload) -> None:
        display_title = sched.title if sched.title and sched.title != sched.url else sched.url
        self._table.item(row, _COL_TITLE).setText(display_title)
        try:
            dt = datetime.fromisoformat(sched.scheduled_time)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            time_str = sched.scheduled_time or "—"
        self._table.item(row, _COL_TIME).setText(time_str)
        repeat_labels = {"once": tr("Once"), "daily": tr("Daily"), "weekly": tr("Weekly")}
        self._table.item(row, _COL_REPEAT).setText(repeat_labels.get(sched.repeat, sched.repeat))
        self._table.item(row, _COL_NEXT).setText(_next_run_text(sched))

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        has_sel = bool(self._table.selectedItems())
        self._remove_btn.setEnabled(has_sel)
        self._edit_btn.setEnabled(has_sel)

    def _on_toggle_enabled(self, schedule_id: str, checked: bool) -> None:
        sched = self._manager.get_by_id(schedule_id)
        if sched:
            sched.enabled = checked
            self._manager.update(sched)
            # Refresh next-run column
            for row in range(self._table.rowCount()):
                btn = self._table.cellWidget(row, _COL_ACTIONS)
                # Identify row by checking title matches
                cb_widget = self._table.cellWidget(row, _COL_ENABLED)
                if cb_widget:
                    cb = cb_widget.findChild(QCheckBox)
                    if cb and cb.isChecked() == checked:
                        item = self._table.item(row, _COL_NEXT)
                        if item:
                            item.setText(_next_run_text(sched))
                        break

    def _on_add(self) -> None:
        dlg = _ScheduleEditDialog(self._config, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_sched = dlg.get_schedule()
            self._manager.add(new_sched)
            self._append_row(new_sched)
            self._status_lbl.setText(tr("Schedule added."))
            logger.info("Added schedule: %s", new_sched.schedule_id)

    def _on_remove(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        item = self._table.item(row, _COL_TITLE)
        if not item:
            return
        # Find the schedule_id by matching the title/url in this row
        schedules = self._manager.get_all()
        if row < len(schedules):
            sched = schedules[row]
            self._remove_schedule(row, sched.schedule_id, sched.title or sched.url)

    def _on_remove_by_id(self, schedule_id: str) -> None:
        schedules = self._manager.get_all()
        for row, sched in enumerate(schedules):
            if sched.schedule_id == schedule_id:
                self._remove_schedule(row, schedule_id, sched.title or sched.url)
                return

    def _remove_schedule(self, row: int, schedule_id: str, label: str) -> None:
        reply = QMessageBox.question(
            self,
            tr("Remove Schedule"),
            tr("Remove scheduled download for {}?").format(label),
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._manager.remove(schedule_id)
            self._table.removeRow(row)
            self._status_lbl.setText(tr("Schedule removed."))
            logger.info("Removed schedule: %s", schedule_id)

    def _on_edit(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        schedules = self._manager.get_all()
        if row >= len(schedules):
            return
        sched = schedules[row]
        dlg = _ScheduleEditDialog(self._config, schedule=sched, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            updated = dlg.get_schedule(existing=sched)
            self._manager.update(updated)
            self._update_row(row, updated)
            self._status_lbl.setText(tr("Schedule updated."))
            logger.info("Updated schedule: %s", updated.schedule_id)

    # ------------------------------------------------------------------
    # Public refresh (called by MainWindow when a schedule fires)
    # ------------------------------------------------------------------

    def refresh_row(self, schedule_id: str) -> None:
        """Refresh the Next Run column for the given schedule (call after trigger)."""
        schedules = self._manager.get_all()
        for row, sched in enumerate(schedules):
            if sched.schedule_id == schedule_id:
                next_text = _next_run_text(sched)
                item = self._table.item(row, _COL_NEXT)
                if item:
                    item.setText(next_text)
                break
