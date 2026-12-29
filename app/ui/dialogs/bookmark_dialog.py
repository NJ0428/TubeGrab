"""
BookmarkDialog — manage URL bookmarks (add / edit / remove / load into URL input).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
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

from app.core.bookmark_manager import BookmarkManager
from app.models.bookmark import Bookmark
from app.utils.i18n import tr
from app.utils.logger import get_logger
from app.utils.validators import is_valid_url

logger = get_logger("ui.dialogs.bookmark_dialog")

# Column indices
_COL_NAME = 0
_COL_URL = 1
_COL_TAGS = 2
_NUM_COLS = 3


# ---------------------------------------------------------------------------
# Add / Edit sub-dialog
# ---------------------------------------------------------------------------

class _BookmarkEditDialog(QDialog):
    """Modal form for adding or editing a bookmark."""

    def __init__(
        self,
        bookmark: Bookmark | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = bookmark is not None
        self.setWindowTitle(tr("Edit Bookmark") if self._editing else tr("Add Bookmark"))
        self.setMinimumWidth(460)
        self.setModal(True)
        self._build_ui(bookmark)

    def _build_ui(self, bm: Bookmark | None) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        # Name
        layout.addWidget(QLabel(tr("Name:")))
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText(tr("Bookmark name"))
        if bm:
            self._name_input.setText(bm.name)
        layout.addWidget(self._name_input)

        # URL
        layout.addWidget(QLabel("URL:"))
        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("https://www.youtube.com/...")
        if bm:
            self._url_input.setText(bm.url)
        layout.addWidget(self._url_input)

        # Tags
        layout.addWidget(QLabel(tr("Tags (comma-separated)")))
        self._tags_input = QLineEdit()
        self._tags_input.setPlaceholderText(tr("e.g. music, tutorial, english"))
        if bm:
            self._tags_input.setText(", ".join(bm.tags))
        layout.addWidget(self._tags_input)

        # Status label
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
        name = self._name_input.text().strip()
        url = self._url_input.text().strip()
        if not url:
            self._status_lbl.setText(tr("Please enter a URL first."))
            return
        if not is_valid_url(url):
            self._status_lbl.setText(tr("✘ Invalid URL"))
            return
        if not name:
            # Default name to domain + path
            name = url[:60]
        self.accept()

    def get_data(self) -> tuple[str, str, list[str]]:
        """Return (name, url, tags) after the dialog was accepted."""
        name = self._name_input.text().strip() or self._url_input.text().strip()[:60]
        url = self._url_input.text().strip()
        raw_tags = self._tags_input.text()
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        return name, url, tags


# ---------------------------------------------------------------------------
# Main dialog
# ---------------------------------------------------------------------------

class BookmarkDialog(QDialog):
    """Manage bookmarks and load a selected URL into the main window."""

    # Emitted when the user double-clicks a row or presses "Load URL".
    url_selected: Signal = Signal(str)

    def __init__(
        self,
        manager: BookmarkManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager

        self.setWindowTitle(tr("Bookmarks"))
        self.setMinimumSize(720, 480)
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
        header = QLabel(tr("BOOKMARKS"))
        header.setObjectName("sectionLabel")
        layout.addWidget(header)

        # Search + tag filter row
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(tr("Search by name or URL…"))
        self._search_input.textChanged.connect(self._apply_filter)
        filter_row.addWidget(self._search_input)

        filter_row.addWidget(QLabel(tr("Filter by tag:")))

        self._tag_combo = QComboBox()
        self._tag_combo.setFixedWidth(140)
        self._tag_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tag_combo.currentIndexChanged.connect(self._apply_filter)
        filter_row.addWidget(self._tag_combo)

        layout.addLayout(filter_row)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self._add_btn = QPushButton(tr("★ Add Bookmark"))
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
        self._table.setHorizontalHeaderLabels([tr("Name"), "URL", tr("Tags:")])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(_COL_NAME, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(_COL_URL, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(_COL_TAGS, QHeaderView.ResizeMode.ResizeToContents)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        self._table.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self._table)

        # Empty state label (shown when no bookmarks)
        self._empty_lbl = QLabel(tr("No bookmarks yet."))
        self._empty_lbl.setObjectName("infoMeta")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setVisible(False)
        layout.addWidget(self._empty_lbl)

        # Bottom buttons
        btn_row = QHBoxLayout()

        self._load_btn = QPushButton(tr("Load URL"))
        self._load_btn.setObjectName("downloadButton")
        self._load_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._load_btn.setEnabled(False)
        self._load_btn.clicked.connect(self._on_load_url)
        btn_row.addWidget(self._load_btn)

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
        """Reload all data from manager and refresh the tag filter combo."""
        self._refresh_tag_combo()
        self._apply_filter()

    def _refresh_tag_combo(self) -> None:
        self._tag_combo.blockSignals(True)
        self._tag_combo.clear()
        self._tag_combo.addItem(tr("All tags"))
        for tag in self._manager.get_all_tags():
            self._tag_combo.addItem(tag)
        self._tag_combo.blockSignals(False)

    def _apply_filter(self) -> None:
        """Filter table rows by current search text and selected tag."""
        query = self._search_input.text().lower().strip()
        tag_idx = self._tag_combo.currentIndex()
        active_tag = self._tag_combo.itemText(tag_idx) if tag_idx > 0 else ""

        bookmarks = self._manager.get_all()
        filtered = [
            bm for bm in bookmarks
            if (not query or query in bm.name.lower() or query in bm.url.lower())
            and (not active_tag or active_tag in bm.tags)
        ]

        self._table.setRowCount(0)
        for bm in filtered:
            self._append_row(bm)

        has_items = bool(filtered)
        self._table.setVisible(has_items)
        self._empty_lbl.setVisible(not has_items)
        self._on_selection_changed()

    def _append_row(self, bm: Bookmark) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)

        def _item(text: str, data: str = "") -> QTableWidgetItem:
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if data:
                item.setData(Qt.ItemDataRole.UserRole, data)
            return item

        self._table.setItem(row, _COL_NAME, _item(bm.name, bm.bookmark_id))
        self._table.setItem(row, _COL_URL, _item(bm.url))
        self._table.setItem(row, _COL_TAGS, _item(", ".join(bm.tags)))

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        has_sel = bool(self._table.selectedItems())
        self._edit_btn.setEnabled(has_sel)
        self._remove_btn.setEnabled(has_sel)
        self._load_btn.setEnabled(has_sel)

    def _on_double_click(self, _item: QTableWidgetItem) -> None:
        self._on_load_url()

    def _on_load_url(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        url_item = self._table.item(row, _COL_URL)
        if url_item:
            self.url_selected.emit(url_item.text())
            self.accept()

    def _on_add(self) -> None:
        dlg = _BookmarkEditDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, url, tags = dlg.get_data()
            if self._manager.has_url(url):
                QMessageBox.warning(
                    self, tr("Duplicate bookmark"), tr("This URL is already bookmarked.")
                )
                return
            bm = Bookmark(name=name, url=url, tags=tags)
            self._manager.add(bm)
            self._populate_table()
            logger.info("Bookmark added from dialog: %s", name)

    def _on_edit(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        name_item = self._table.item(row, _COL_NAME)
        if not name_item:
            return
        bookmark_id = name_item.data(Qt.ItemDataRole.UserRole)
        bm = self._manager.get_by_id(bookmark_id)
        if not bm:
            return
        dlg = _BookmarkEditDialog(bookmark=bm, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, url, tags = dlg.get_data()
            updated = Bookmark(
                name=name,
                url=url,
                tags=tags,
                bookmark_id=bm.bookmark_id,
                created_at=bm.created_at,
            )
            self._manager.update(updated)
            self._refresh_tag_combo()
            self._apply_filter()
            logger.info("Bookmark updated: %s", name)

    def _on_remove(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        name_item = self._table.item(row, _COL_NAME)
        url_item = self._table.item(row, _COL_URL)
        if not name_item or not url_item:
            return
        bookmark_id = name_item.data(Qt.ItemDataRole.UserRole)
        name = name_item.text()
        reply = QMessageBox.question(
            self,
            tr("Remove Bookmark"),
            tr("Remove bookmark for {}?").format(name),
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._manager.remove(bookmark_id)
            self._refresh_tag_combo()
            self._apply_filter()
            logger.info("Bookmark removed: %s", name)
