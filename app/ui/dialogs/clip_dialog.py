"""
ClipDialog — lets the user specify a start/end time range for video clipping.
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from app.models.video import VideoInfo
from app.utils.i18n import tr

_TIME_RE = re.compile(r"^(\d{1,2}):([0-5]\d):([0-5]\d)$")


def _parse_seconds(t: str) -> float | None:
    """Convert HH:MM:SS to seconds, or return None if invalid."""
    m = _TIME_RE.match(t.strip())
    if not m:
        return None
    h, mn, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return h * 3600 + mn * 60 + s


def _format_duration(seconds: int) -> str:
    """Format seconds as H:MM:SS or MM:SS."""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


class ClipDialog(QDialog):
    """Dialog for specifying a clip (start/end time) for partial download.

    Signals:
        clip_options_set: Emitted when confirmed.
            Arguments: (start: str, end: str)
                       Empty strings mean "not set / disabled".
    """

    clip_options_set = Signal(str, str)

    def __init__(
        self,
        video_info: VideoInfo | None = None,
        clip_start: str = "",
        clip_end: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._video_info = video_info
        self._init_start = clip_start
        self._init_end = clip_end
        self.setWindowTitle(tr("Clip Options"))
        self.setMinimumWidth(420)
        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        # Header
        header_lbl = QLabel(tr("Clip Options"))
        header_font = QFont()
        header_font.setBold(True)
        header_font.setPointSize(14)
        header_lbl.setFont(header_font)
        layout.addWidget(header_lbl)

        # Video duration info
        if self._video_info and self._video_info.duration > 0:
            dur_lbl = QLabel(
                tr("Video duration: {}").format(
                    _format_duration(self._video_info.duration)
                )
            )
            dur_lbl.setObjectName("infoMeta")
            layout.addWidget(dur_lbl)

        # Enable checkbox
        self._enable_chk = QCheckBox(tr("Enable clip (download a specific segment only)"))
        self._enable_chk.setChecked(bool(self._init_start or self._init_end))
        layout.addWidget(self._enable_chk)

        # Time inputs
        self._time_widget = QWidget()
        time_layout = QVBoxLayout(self._time_widget)
        time_layout.setContentsMargins(0, 0, 0, 0)
        time_layout.setSpacing(8)

        # Validator: HH:MM:SS pattern (permissive — full validation on OK)
        hms_validator = QRegularExpressionValidator(
            r"\d{0,2}:?\d{0,2}:?\d{0,2}", self
        )

        # Start row
        start_row = QHBoxLayout()
        start_row.setSpacing(8)

        start_lbl = QLabel(tr("Start time (HH:MM:SS):"))
        start_lbl.setFixedWidth(180)
        start_row.addWidget(start_lbl)

        self._start_edit = QLineEdit()
        self._start_edit.setPlaceholderText("00:00:00")
        self._start_edit.setFixedWidth(120)
        self._start_edit.setText(self._init_start)
        start_row.addWidget(self._start_edit)

        start_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        time_layout.addLayout(start_row)

        # End row
        end_row = QHBoxLayout()
        end_row.setSpacing(8)

        end_lbl = QLabel(tr("End time (HH:MM:SS):"))
        end_lbl.setFixedWidth(180)
        end_row.addWidget(end_lbl)

        self._end_edit = QLineEdit()
        self._end_edit.setPlaceholderText(
            _format_duration(self._video_info.duration)
            if self._video_info and self._video_info.duration > 0
            else "00:05:00"
        )
        self._end_edit.setFixedWidth(120)
        self._end_edit.setText(self._init_end)
        end_row.addWidget(self._end_edit)

        end_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        time_layout.addLayout(end_row)

        layout.addWidget(self._time_widget)

        # Validation error label
        self._error_lbl = QLabel("")
        self._error_lbl.setObjectName("infoMeta")
        self._error_lbl.setStyleSheet("color: #e05050;")
        self._error_lbl.setVisible(False)
        layout.addWidget(self._error_lbl)

        # Note
        note_lbl = QLabel(
            tr("Note: Clipping requires FFmpeg. Cuts may not be frame-accurate without re-encoding.")
        )
        note_lbl.setObjectName("infoMeta")
        note_lbl.setWordWrap(True)
        layout.addWidget(note_lbl)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        # OK / Cancel buttons
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.accepted.connect(self._on_ok)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        # Wire enable toggle
        self._enable_chk.toggled.connect(self._time_widget.setEnabled)
        self._time_widget.setEnabled(self._enable_chk.isChecked())

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_ok(self) -> None:
        if not self._enable_chk.isChecked():
            self.clip_options_set.emit("", "")
            self.accept()
            return

        start_text = self._start_edit.text().strip()
        end_text = self._end_edit.text().strip()

        # Normalise bare seconds or MM:SS → HH:MM:SS
        start_text = self._normalise(start_text) if start_text else "00:00:00"
        end_text = self._normalise(end_text) if end_text else ""

        start_secs = _parse_seconds(start_text)
        end_secs = _parse_seconds(end_text) if end_text else None

        if start_secs is None:
            self._show_error(tr("Invalid start time. Use HH:MM:SS format."))
            return
        if end_text and end_secs is None:
            self._show_error(tr("Invalid end time. Use HH:MM:SS format."))
            return
        if end_secs is not None and end_secs <= start_secs:
            self._show_error(tr("End time must be after start time."))
            return

        self._error_lbl.setVisible(False)
        self.clip_options_set.emit(start_text, end_text)
        self.accept()

    def _show_error(self, msg: str) -> None:
        self._error_lbl.setText(msg)
        self._error_lbl.setVisible(True)

    @staticmethod
    def _normalise(t: str) -> str:
        """Pad a time string to HH:MM:SS."""
        parts = t.split(":")
        if len(parts) == 1:
            # bare seconds
            return f"00:00:{int(parts[0]):02d}"
        if len(parts) == 2:
            return f"00:{int(parts[0]):02d}:{int(parts[1]):02d}"
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}:{int(parts[2]):02d}"
