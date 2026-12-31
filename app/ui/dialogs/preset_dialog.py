"""
PresetDialog — manage quality presets (add / edit / remove / apply).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.preset_manager import PresetManager
from app.models.quality_preset import QualityPreset
from app.utils.i18n import tr
from app.utils.logger import get_logger

logger = get_logger("ui.dialogs.preset_dialog")

_RESOLUTIONS = ["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
_FORMATS = ["MP4", "WEBM", "MP3", "M4A"]
_BITRATES = ["128 kbps", "192 kbps", "320 kbps"]
_BITRATE_VALUES = ["128", "192", "320"]

_COL_NAME = 0
_COL_RES = 1
_COL_FMT = 2
_COL_BITRATE = 3
_COL_TYPE = 4
_NUM_COLS = 5


# ---------------------------------------------------------------------------
# Add / Edit sub-dialog
# ---------------------------------------------------------------------------

class _PresetEditDialog(QDialog):
    """Modal form for adding or editing a custom quality preset."""

    def __init__(
        self,
        preset: QualityPreset | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = preset is not None
        self.setWindowTitle(tr("Edit Preset") if self._editing else tr("Add Preset"))
        self.setMinimumWidth(400)
        self.setModal(True)
        self._build_ui(preset)

    def _build_ui(self, p: QualityPreset | None) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # Name
        layout.addWidget(QLabel(tr("Preset name:")))
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText(tr("e.g. My HD Preset"))
        if p:
            self._name_input.setText(p.name)
        layout.addWidget(self._name_input)

        # Resolution
        res_row = QHBoxLayout()
        res_row.addWidget(QLabel(tr("Resolution:")))
        self._res_combo = QComboBox()
        self._res_combo.addItems(_RESOLUTIONS)
        self._res_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        if p:
            idx = next(
                (i for i, r in enumerate(_RESOLUTIONS) if r.lower() == p.resolution.lower()),
                0,
            )
            self._res_combo.setCurrentIndex(idx)
        res_row.addWidget(self._res_combo)
        res_row.addStretch()
        layout.addLayout(res_row)

        # Format
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel(tr("Format:")))
        self._fmt_combo = QComboBox()
        self._fmt_combo.addItems(_FORMATS)
        self._fmt_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        if p:
            idx = next(
                (i for i, f in enumerate(_FORMATS) if f.lower() == p.format.lower()),
                0,
            )
            self._fmt_combo.setCurrentIndex(idx)
        fmt_row.addWidget(self._fmt_combo)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)

        # Audio bitrate
        br_row = QHBoxLayout()
        br_row.addWidget(QLabel(tr("Bitrate:")))
        self._bitrate_combo = QComboBox()
        self._bitrate_combo.addItems(_BITRATES)
        self._bitrate_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        if p:
            idx = next(
                (i for i, v in enumerate(_BITRATE_VALUES) if v == p.audio_bitrate),
                1,
            )
            self._bitrate_combo.setCurrentIndex(idx)
        else:
            self._bitrate_combo.setCurrentIndex(1)  # 192 kbps default
        br_row.addWidget(self._bitrate_combo)
        br_row.addStretch()
        layout.addLayout(br_row)

        # Status
        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("infoMeta")
        layout.addWidget(self._status_lbl)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton(tr("Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        self._save_btn = QPushButton(tr("Save"))
        self._save_btn.setObjectName("downloadButton")
        self._save_btn.setDefault(True)
        self._save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self._save_btn)
        layout.addLayout(btn_row)

    def _on_save(self) -> None:
        if not self._name_input.text().strip():
            self._status_lbl.setText(tr("Please enter a preset name."))
            return
        self.accept()

    def get_preset(self, existing: QualityPreset | None = None) -> QualityPreset:
        name = self._name_input.text().strip()
        resolution = self._res_combo.currentText()
        fmt = self._fmt_combo.currentText().lower()
        bitrate = _BITRATE_VALUES[self._bitrate_combo.currentIndex()]
        preset_id = existing.preset_id if existing else None

        p = QualityPreset(
            name=name,
            resolution=resolution,
            format=fmt,
            audio_bitrate=bitrate,
        )
        if preset_id:
            p.preset_id = preset_id
        return p


# ---------------------------------------------------------------------------
# Main dialog
# ---------------------------------------------------------------------------

class PresetDialog(QDialog):
    """Manage quality presets; apply one to the main window."""

    # Emitted when user clicks "Apply Preset".
    preset_selected: Signal = Signal(QualityPreset)

    def __init__(
        self,
        manager: PresetManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager

        self.setWindowTitle(tr("Quality Presets"))
        self.setMinimumSize(640, 400)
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

        # Header
        header = QLabel(tr("QUALITY PRESETS"))
        header.setObjectName("sectionLabel")
        layout.addWidget(header)

        info_lbl = QLabel(
            tr("Select a preset to quickly fill resolution, format, and bitrate settings.")
        )
        info_lbl.setObjectName("infoMeta")
        layout.addWidget(info_lbl)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self._add_btn = QPushButton(tr("+ Add Preset"))
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.clicked.connect(self._on_add)
        toolbar.addWidget(self._add_btn)

        self._edit_btn = QPushButton(tr("Edit"))
        self._edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edit_btn.setEnabled(False)
        self._edit_btn.clicked.connect(self._on_edit)
        toolbar.addWidget(self._edit_btn)

        self._remove_btn = QPushButton(tr("Remove"))
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.setEnabled(False)
        self._remove_btn.clicked.connect(self._on_remove)
        toolbar.addWidget(self._remove_btn)

        toolbar.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )
        layout.addLayout(toolbar)

        # Table
        self._table = QTableWidget(0, _NUM_COLS)
        self._table.setHorizontalHeaderLabels([
            tr("Name"),
            tr("Resolution"),
            tr("Format"),
            tr("Bitrate:"),
            tr("Type"),
        ])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(_COL_NAME, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(_COL_RES, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_FMT, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_BITRATE, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(_COL_TYPE, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(_COL_RES, 90)
        self._table.setColumnWidth(_COL_FMT, 70)
        self._table.setColumnWidth(_COL_BITRATE, 90)
        self._table.setColumnWidth(_COL_TYPE, 90)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        self._table.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self._table)

        # Bottom buttons
        btn_row = QHBoxLayout()

        self._apply_btn = QPushButton(tr("Apply Preset"))
        self._apply_btn.setObjectName("downloadButton")
        self._apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_btn.setEnabled(False)
        self._apply_btn.clicked.connect(self._on_apply)
        btn_row.addWidget(self._apply_btn)

        btn_row.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

        close_btn = QPushButton(tr("Close"))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    # Table population
    # ------------------------------------------------------------------

    def _populate_table(self) -> None:
        self._table.setRowCount(0)
        for preset in self._manager.get_all():
            self._append_row(preset)
        self._on_selection_changed()

    def _append_row(self, preset: QualityPreset) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)

        def _item(text: str) -> QTableWidgetItem:
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if preset.is_builtin:
                item.setForeground(QColor("#a0a0b0"))
            return item

        name_item = _item(preset.name)
        name_item.setData(Qt.ItemDataRole.UserRole, preset.preset_id)
        self._table.setItem(row, _COL_NAME, name_item)
        self._table.setItem(row, _COL_RES, _item(preset.resolution))
        self._table.setItem(row, _COL_FMT, _item(preset.format.upper()))
        self._table.setItem(row, _COL_BITRATE, _item(preset.audio_bitrate + " kbps"))
        type_text = tr("Built-in") if preset.is_builtin else tr("Custom")
        self._table.setItem(row, _COL_TYPE, _item(type_text))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _selected_preset(self) -> QualityPreset | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        name_item = self._table.item(row, _COL_NAME)
        if not name_item:
            return None
        preset_id = name_item.data(Qt.ItemDataRole.UserRole)
        return self._manager.get_by_id(preset_id)

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        preset = self._selected_preset()
        has_sel = preset is not None
        is_custom = has_sel and not preset.is_builtin
        self._apply_btn.setEnabled(has_sel)
        self._edit_btn.setEnabled(is_custom)
        self._remove_btn.setEnabled(is_custom)

    def _on_double_click(self, _item: QTableWidgetItem) -> None:
        self._on_apply()

    def _on_apply(self) -> None:
        preset = self._selected_preset()
        if preset:
            self.preset_selected.emit(preset)
            self.accept()

    def _on_add(self) -> None:
        dlg = _PresetEditDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_preset = dlg.get_preset()
            self._manager.add(new_preset)
            self._populate_table()
            logger.info("Preset added: %s", new_preset.name)

    def _on_edit(self) -> None:
        preset = self._selected_preset()
        if not preset or preset.is_builtin:
            return
        dlg = _PresetEditDialog(preset=preset, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            updated = dlg.get_preset(existing=preset)
            self._manager.update(updated)
            self._populate_table()
            logger.info("Preset updated: %s", updated.name)

    def _on_remove(self) -> None:
        preset = self._selected_preset()
        if not preset or preset.is_builtin:
            return
        reply = QMessageBox.question(
            self,
            tr("Remove Preset"),
            tr("Remove preset {}?").format(preset.name),
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._manager.remove(preset.preset_id)
            self._populate_table()
            logger.info("Preset removed: %s", preset.name)
