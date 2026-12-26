"""
SettingsDialog — application preferences editor.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QDoubleSpinBox,
    QSizePolicy,
)

from app.utils.config import Config
from app.utils.i18n import tr


class SettingsDialog(QDialog):
    settings_changed = Signal()
    theme_changed = Signal(str)
    language_changed = Signal(str)

    def __init__(self, config: Config, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self.setWindowTitle(tr("Settings"))
        self.setMinimumWidth(420)
        self._build_ui()
        self._load_values()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()
        form.setSpacing(10)
        form.setContentsMargins(0, 0, 0, 0)

        # Download path
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self._path_edit = QLineEdit()
        self._path_edit.setObjectName("savePathInput")
        self._path_edit.setPlaceholderText(tr("Select download folder…"))
        path_row.addWidget(self._path_edit)
        browse_btn = QPushButton(tr("Browse…"))
        browse_btn.setObjectName("iconButton")
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._on_browse)
        path_row.addWidget(browse_btn)
        form.addRow(QLabel(tr("Download path:")), path_row)

        # Default resolution
        self._resolution_combo = QComboBox()
        self._resolution_combo.addItems(
            ["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
        )
        form.addRow(QLabel(tr("Default resolution:")), self._resolution_combo)

        # Default format
        self._format_combo = QComboBox()
        self._format_combo.addItems(["MP4", "WEBM", "MP3", "M4A"])
        self._format_combo.currentTextChanged.connect(self._on_default_format_changed)
        form.addRow(QLabel(tr("Default format:")), self._format_combo)

        # Default audio bitrate
        self._bitrate_combo = QComboBox()
        self._bitrate_combo.addItems(["128 kbps", "192 kbps", "320 kbps"])
        self._bitrate_lbl = QLabel(tr("Default audio bitrate:"))
        form.addRow(self._bitrate_lbl, self._bitrate_combo)

        # Max concurrent downloads
        self._concurrent_spin = QSpinBox()
        self._concurrent_spin.setRange(1, 10)
        form.addRow(QLabel(tr("Max concurrent downloads:")), self._concurrent_spin)

        # Theme
        self._theme_combo = QComboBox()
        self._theme_combo.addItems([
            tr("Follow system"),
            tr("Always dark"),
            tr("Always light"),
        ])
        form.addRow(QLabel(tr("Theme:")), self._theme_combo)

        # Language
        self._language_combo = QComboBox()
        self._language_combo.addItems(["English", "한국어"])
        form.addRow(QLabel(tr("Language:")), self._language_combo)

        # Notify on complete
        self._notify_check = QCheckBox(tr("Notify when download completes"))
        form.addRow("", self._notify_check)

        # Clipboard detection
        self._clipboard_check = QCheckBox(
            tr("Auto-detect YouTube URLs from clipboard on focus")
        )
        form.addRow("", self._clipboard_check)

        # Clipboard auto-fill mode
        self._autofill_check = QCheckBox(tr("Auto-fill silently (no confirmation banner)"))
        form.addRow("", self._autofill_check)

        # Minimize to tray
        self._tray_check = QCheckBox(
            tr("Minimize to tray on close (instead of quitting)")
        )
        form.addRow("", self._tray_check)

        # Tray notifications
        self._tray_notify_check = QCheckBox(
            tr("Show tray notification on download complete")
        )
        form.addRow("", self._tray_notify_check)

        # ── Sound Notification ─────────────────────────────────────────
        sound_lbl = QLabel(tr("── Sound Notification ──"))
        sound_lbl.setObjectName("sectionLabel")
        form.addRow(sound_lbl)

        self._sound_check = QCheckBox(tr("Play sound on download complete"))
        self._sound_check.toggled.connect(self._on_sound_toggled)
        form.addRow("", self._sound_check)

        # Sound file row: path input + Browse + Default + Preview
        sound_file_row = QHBoxLayout()
        sound_file_row.setSpacing(6)
        self._sound_file_edit = QLineEdit()
        self._sound_file_edit.setPlaceholderText(tr("Default chime (built-in)"))
        self._sound_file_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        sound_file_row.addWidget(self._sound_file_edit)

        self._sound_browse_btn = QPushButton(tr("Browse…"))
        self._sound_browse_btn.setObjectName("iconButton")
        self._sound_browse_btn.setFixedWidth(72)
        self._sound_browse_btn.clicked.connect(self._on_sound_browse)
        sound_file_row.addWidget(self._sound_browse_btn)

        self._sound_default_btn = QPushButton(tr("Default"))
        self._sound_default_btn.setObjectName("clearBtn")
        self._sound_default_btn.setFixedWidth(60)
        self._sound_default_btn.clicked.connect(
            lambda: self._sound_file_edit.clear()
        )
        sound_file_row.addWidget(self._sound_default_btn)

        self._sound_preview_btn = QPushButton(tr("▶"))
        self._sound_preview_btn.setObjectName("iconButton")
        self._sound_preview_btn.setFixedWidth(32)
        self._sound_preview_btn.setToolTip(tr("Preview sound"))
        self._sound_preview_btn.clicked.connect(self._on_sound_preview)
        sound_file_row.addWidget(self._sound_preview_btn)

        sound_file_widget = QWidget()
        sound_file_widget.setLayout(sound_file_row)
        form.addRow(QLabel(tr("Sound file:")), sound_file_widget)
        self._sound_file_widget = sound_file_widget

        # ── Startup ───────────────────────────────────────────────────
        startup_lbl = QLabel(tr("── Startup ──"))
        startup_lbl.setObjectName("sectionLabel")
        form.addRow(startup_lbl)

        self._startup_check = QCheckBox(tr("Launch TubeGrab on Windows startup"))
        self._startup_check.toggled.connect(self._on_startup_toggled)
        form.addRow("", self._startup_check)

        self._startup_minimized_check = QCheckBox(tr("Start minimized to tray"))
        form.addRow("", self._startup_minimized_check)

        self._startup_status_lbl = QLabel("")
        self._startup_status_lbl.setObjectName("infoMeta")
        form.addRow("", self._startup_status_lbl)

        # ── Filename Template ─────────────────────────────────────────
        template_lbl = QLabel(tr("── Filename Template ──"))
        template_lbl.setObjectName("sectionLabel")
        form.addRow(template_lbl)

        # Template input + preview + error stacked in a column
        template_row = QVBoxLayout()
        template_row.setSpacing(4)

        self._template_edit = QLineEdit()
        self._template_edit.setPlaceholderText("{title}")
        self._template_edit.setObjectName("templateInput")
        self._template_edit.textChanged.connect(self._on_template_changed)
        template_row.addWidget(self._template_edit)

        self._template_preview_lbl = QLabel("")
        self._template_preview_lbl.setObjectName("infoMeta")
        template_row.addWidget(self._template_preview_lbl)

        self._template_error_lbl = QLabel("")
        self._template_error_lbl.setObjectName("urlValidInvalid")
        template_row.addWidget(self._template_error_lbl)

        template_widget = QWidget()
        template_widget.setLayout(template_row)
        form.addRow(QLabel(tr("Template:")), template_widget)

        # Quick-insert variable buttons
        hint_row = QHBoxLayout()
        hint_row.setSpacing(4)
        hint_lbl = QLabel(tr("Insert:"))
        hint_lbl.setObjectName("infoMeta")
        hint_row.addWidget(hint_lbl)
        for var in ("{title}", "{channel}", "{resolution}", "{date}", "{ext}"):
            btn = QPushButton(var)
            btn.setObjectName("clearBtn")
            btn.setFixedHeight(22)
            btn.clicked.connect(
                lambda checked=False, v=var: self._insert_template_var(v)
            )
            hint_row.addWidget(btn)
        hint_row.addStretch(1)
        hint_widget = QWidget()
        hint_widget.setLayout(hint_row)
        form.addRow("", hint_widget)

        # ── Speed Limit ───────────────────────────────────────────────
        speed_lbl = QLabel(tr("── Speed Limit ──"))
        speed_lbl.setObjectName("sectionLabel")
        form.addRow(speed_lbl)

        self._speed_limit_check = QCheckBox(tr("Limit download speed"))
        self._speed_limit_check.toggled.connect(self._on_speed_limit_toggled)
        form.addRow("", self._speed_limit_check)

        speed_row = QHBoxLayout()
        speed_row.setSpacing(6)
        self._speed_spin = QDoubleSpinBox()
        self._speed_spin.setRange(0.1, 99999.0)
        self._speed_spin.setDecimals(1)
        self._speed_spin.setSingleStep(1.0)
        self._speed_spin.setFixedWidth(100)
        speed_row.addWidget(self._speed_spin)
        self._speed_unit_combo = QComboBox()
        self._speed_unit_combo.addItems(["KB/s", "MB/s"])
        self._speed_unit_combo.setFixedWidth(70)
        self._speed_unit_combo.currentIndexChanged.connect(self._on_speed_unit_changed)
        speed_row.addWidget(self._speed_unit_combo)
        speed_row.addStretch(1)
        self._speed_row_widget = QWidget()
        self._speed_row_widget.setLayout(speed_row)
        form.addRow(QLabel(tr("Max speed:")), self._speed_row_widget)

        # ── Thumbnail ─────────────────────────────────────────────────
        thumb_lbl = QLabel(tr("── Thumbnail ──"))
        thumb_lbl.setObjectName("sectionLabel")
        form.addRow(thumb_lbl)

        self._save_thumbnail_check = QCheckBox(tr("Save thumbnail (.jpg) with video by default"))
        form.addRow("", self._save_thumbnail_check)

        self._thumbnail_only_check = QCheckBox(tr("Thumbnail only by default (no video/audio)"))
        form.addRow("", self._thumbnail_only_check)

        self._save_thumbnail_check.toggled.connect(self._on_save_thumbnail_changed)
        self._thumbnail_only_check.toggled.connect(self._on_thumbnail_only_changed)

        # ── Audio Tags ────────────────────────────────────────────────
        tags_lbl = QLabel(tr("── Audio Tags ──"))
        tags_lbl.setObjectName("sectionLabel")
        form.addRow(tags_lbl)

        self._auto_tag_check = QCheckBox(tr("Auto-tag MP3/M4A with metadata after download"))
        form.addRow("", self._auto_tag_check)

        tags_desc = QLabel(tr("Tags written: title, artist, album art, genre, year"))
        tags_desc.setObjectName("infoMeta")
        form.addRow("", tags_desc)

        # mutagen availability indicator + install button
        mutagen_row = QHBoxLayout()
        mutagen_row.setSpacing(8)
        self._mutagen_status_lbl = QLabel("")
        self._mutagen_status_lbl.setObjectName("infoMeta")
        mutagen_row.addWidget(self._mutagen_status_lbl)
        self._install_mutagen_btn = QPushButton(tr("Install mutagen"))
        self._install_mutagen_btn.setObjectName("fetchButton")
        self._install_mutagen_btn.setFixedWidth(130)
        self._install_mutagen_btn.clicked.connect(self._on_install_mutagen)
        mutagen_row.addWidget(self._install_mutagen_btn)
        mutagen_row.addStretch(1)
        mutagen_widget = QWidget()
        mutagen_widget.setLayout(mutagen_row)
        form.addRow(QLabel(tr("mutagen status:")), mutagen_widget)

        # ── After Download ────────────────────────────────────────────
        after_lbl = QLabel(tr("── After Download ──"))
        after_lbl.setObjectName("sectionLabel")
        form.addRow(after_lbl)

        self._on_file_complete_combo = QComboBox()
        self._on_file_complete_combo.addItems([
            tr("Do nothing"), tr("Open file"), tr("Open folder")
        ])
        form.addRow(QLabel(tr("When a download finishes:")), self._on_file_complete_combo)

        self._on_all_complete_combo = QComboBox()
        self._on_all_complete_combo.addItems([
            tr("Do nothing"), tr("Shutdown PC"), tr("Sleep")
        ])
        form.addRow(QLabel(tr("When all downloads finish:")), self._on_all_complete_combo)

        # ── URL History ───────────────────────────────────────────────
        url_hist_lbl = QLabel(tr("── URL History ──"))
        url_hist_lbl.setObjectName("sectionLabel")
        form.addRow(url_hist_lbl)

        self._url_history_max_spin = QSpinBox()
        self._url_history_max_spin.setRange(10, 500)
        self._url_history_max_spin.setSingleStep(10)
        form.addRow(QLabel(tr("Max saved URLs:")), self._url_history_max_spin)

        url_hist_btn_row = QHBoxLayout()
        url_hist_btn_row.setSpacing(8)
        self._clear_url_history_btn = QPushButton(tr("Clear URL History"))
        self._clear_url_history_btn.setObjectName("clearBtn")
        self._clear_url_history_btn.clicked.connect(self._on_clear_url_history)
        url_hist_btn_row.addWidget(self._clear_url_history_btn)
        self._url_history_count_lbl = QLabel("")
        self._url_history_count_lbl.setObjectName("infoMeta")
        url_hist_btn_row.addWidget(self._url_history_count_lbl)
        url_hist_btn_row.addStretch(1)
        url_hist_btn_widget = QWidget()
        url_hist_btn_widget.setLayout(url_hist_btn_row)
        form.addRow("", url_hist_btn_widget)

        # ── Cookies ───────────────────────────────────────────────────
        cookies_lbl = QLabel(tr("── Cookies ──"))
        cookies_lbl.setObjectName("sectionLabel")
        form.addRow(cookies_lbl)

        cookies_desc = QLabel(tr("Use a cookies.txt file (exported from your browser) to download members-only, age-restricted, or login-required videos."))
        cookies_desc.setObjectName("infoMeta")
        cookies_desc.setWordWrap(True)
        form.addRow("", cookies_desc)

        cookies_path_row = QHBoxLayout()
        cookies_path_row.setSpacing(8)
        self._cookies_edit = QLineEdit()
        self._cookies_edit.setObjectName("savePathInput")
        self._cookies_edit.setPlaceholderText(tr("Path to cookies.txt…"))
        cookies_path_row.addWidget(self._cookies_edit)
        cookies_browse_btn = QPushButton(tr("Browse…"))
        cookies_browse_btn.setObjectName("iconButton")
        cookies_browse_btn.setFixedWidth(80)
        cookies_browse_btn.clicked.connect(self._on_cookies_browse)
        cookies_path_row.addWidget(cookies_browse_btn)
        form.addRow(QLabel(tr("Cookies file:")), cookies_path_row)

        cookies_check_row = QHBoxLayout()
        cookies_check_row.setSpacing(8)
        self._cookies_check_btn = QPushButton(tr("Check Status"))
        self._cookies_check_btn.setObjectName("fetchButton")
        self._cookies_check_btn.setFixedWidth(110)
        self._cookies_check_btn.clicked.connect(self._on_cookies_check)
        cookies_check_row.addWidget(self._cookies_check_btn)
        self._cookies_status_lbl = QLabel("")
        self._cookies_status_lbl.setObjectName("infoMeta")
        cookies_check_row.addWidget(self._cookies_status_lbl)
        cookies_check_row.addStretch(1)
        cookies_check_widget = QWidget()
        cookies_check_widget.setLayout(cookies_check_row)
        form.addRow("", cookies_check_widget)

        # ── yt-dlp ────────────────────────────────────────────────────
        ytdlp_lbl = QLabel(tr("── yt-dlp ──"))
        ytdlp_lbl.setObjectName("sectionLabel")
        form.addRow(ytdlp_lbl)

        # Current version display
        self._ytdlp_version_lbl = QLabel("\u2026")
        self._ytdlp_version_lbl.setObjectName("infoMeta")
        form.addRow(QLabel(tr("Installed version:")), self._ytdlp_version_lbl)

        # Auto-update checkbox
        self._auto_update_check = QCheckBox(tr("Automatically update yt-dlp on startup"))
        form.addRow("", self._auto_update_check)

        # Manual update button row
        update_row = QHBoxLayout()
        update_row.setSpacing(8)
        self._update_btn = QPushButton(tr("Update Now"))
        self._update_btn.setObjectName("fetchButton")
        self._update_btn.setFixedWidth(120)
        self._update_btn.clicked.connect(self._on_update_now)
        update_row.addWidget(self._update_btn)
        self._update_status_lbl = QLabel("")
        self._update_status_lbl.setObjectName("infoMeta")
        update_row.addWidget(self._update_status_lbl)
        update_row.addStretch(1)
        update_widget = QWidget()
        update_widget.setLayout(update_row)
        form.addRow("", update_widget)

        root.addLayout(form)

        # OK / Cancel
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _load_values(self) -> None:
        self._path_edit.setText(
            self._config.get("download_path") or str(Path.home() / "Downloads")
        )

        res = (self._config.get("default_resolution") or "best").lower()
        res_map = {
            "best": "Best", "2160p": "2160p", "1440p": "1440p",
            "1080p": "1080p", "720p": "720p", "480p": "480p", "360p": "360p",
        }
        idx = self._resolution_combo.findText(res_map.get(res, "Best"))
        if idx >= 0:
            self._resolution_combo.setCurrentIndex(idx)

        fmt = (self._config.get("default_format") or "mp4").upper()
        fmt_idx = self._format_combo.findText(fmt)
        if fmt_idx >= 0:
            self._format_combo.setCurrentIndex(fmt_idx)

        bitrate = self._config.get("default_audio_bitrate") or "192"
        bitrate_idx = {"128": 0, "192": 1, "320": 2}.get(bitrate, 1)
        self._bitrate_combo.setCurrentIndex(bitrate_idx)
        self._on_default_format_changed(fmt)

        self._concurrent_spin.setValue(
            int(self._config.get("max_concurrent_downloads") or 3)
        )

        _theme_mode_map = {
            "system": tr("Follow system"),
            "dark": tr("Always dark"),
            "light": tr("Always light"),
        }
        theme_mode = self._config.get("theme_mode") or "dark"
        theme_idx = self._theme_combo.findText(_theme_mode_map.get(theme_mode, tr("Always dark")))
        if theme_idx >= 0:
            self._theme_combo.setCurrentIndex(theme_idx)

        # Language
        lang = self._config.get("language") or "en"
        lang_map = {"en": "English", "ko": "한국어"}
        lang_idx = self._language_combo.findText(lang_map.get(lang, "English"))
        if lang_idx >= 0:
            self._language_combo.setCurrentIndex(lang_idx)

        self._notify_check.setChecked(
            bool(self._config.get("notify_on_complete"))
        )
        self._clipboard_check.setChecked(bool(self._config.get("clipboard_detection")))
        self._autofill_check.setChecked(bool(self._config.get("clipboard_auto_fill")))
        self._tray_check.setChecked(bool(self._config.get("minimize_to_tray")))
        self._tray_notify_check.setChecked(bool(self._config.get("tray_notifications")))

        # Sound notification
        sound_on = bool(self._config.get("sound_on_complete"))
        self._sound_check.setChecked(sound_on)
        self._sound_file_edit.setText(self._config.get("sound_file") or "")
        self._on_sound_toggled(sound_on)

        # Startup
        from app.core.startup import is_registered
        startup_on = bool(self._config.get("run_on_startup"))
        self._startup_check.setChecked(startup_on)
        self._startup_minimized_check.setChecked(bool(self._config.get("startup_minimized")))
        self._startup_minimized_check.setEnabled(startup_on)
        self._update_startup_status(is_registered())

        self._template_edit.setText(
            self._config.get("filename_template") or ""
        )
        self._on_template_changed(self._template_edit.text())

        # Speed limit
        speed_enabled = bool(self._config.get("speed_limit_enabled"))
        speed_kbps = int(self._config.get("speed_limit_kbps") or 1024)
        self._speed_limit_check.setChecked(speed_enabled)
        # Display in MB/s when >= 1024 KB/s, otherwise KB/s
        if speed_kbps >= 1024 and speed_kbps % 1024 == 0:
            self._speed_unit_combo.setCurrentIndex(1)  # MB/s
            self._speed_spin.setValue(speed_kbps / 1024.0)
        else:
            self._speed_unit_combo.setCurrentIndex(0)  # KB/s
            self._speed_spin.setValue(float(speed_kbps))
        self._on_speed_limit_toggled(speed_enabled)

        # After Download
        _file_map = {"nothing": 0, "open_file": 1, "open_folder": 2}
        self._on_file_complete_combo.setCurrentIndex(
            _file_map.get(self._config.get("on_file_complete") or "nothing", 0)
        )
        _all_map = {"nothing": 0, "shutdown": 1, "sleep": 2}
        self._on_all_complete_combo.setCurrentIndex(
            _all_map.get(self._config.get("on_all_complete") or "nothing", 0)
        )

        from app.core.updater import get_ytdlp_version
        self._ytdlp_version_lbl.setText(get_ytdlp_version())
        self._auto_update_check.setChecked(bool(self._config.get("auto_update_ytdlp")))

        # Cookies
        self._cookies_edit.setText(self._config.get("cookies_file") or "")
        self._cookies_status_lbl.setText("")

        # URL History
        url_history_max = int(self._config.get("url_history_max") or 50)
        self._url_history_max_spin.setValue(url_history_max)
        self._refresh_url_history_count()

        # Thumbnail defaults
        thumb_on = bool(self._config.get("save_thumbnail"))
        thumb_only = bool(self._config.get("thumbnail_only"))
        self._save_thumbnail_check.setChecked(thumb_on)
        self._thumbnail_only_check.setChecked(thumb_only)
        if thumb_only:
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)

        # Audio Tags
        self._auto_tag_check.setChecked(bool(self._config.get("auto_tag")))
        self._refresh_mutagen_status()

    def _on_template_changed(self, text: str) -> None:
        """Update preview and error labels whenever the template text changes."""
        from app.utils.filename_template import (
            DEFAULT_TEMPLATE,
            render_template,
            validate_template,
        )

        template = text.strip() or DEFAULT_TEMPLATE
        is_valid, err = validate_template(template)
        if not is_valid:
            self._template_error_lbl.setText(err)
            self._template_preview_lbl.setText("")
        else:
            self._template_error_lbl.setText("")
            preview = render_template(
                template=template,
                title="My Awesome Video",
                channel="Some Channel",
                resolution="1080p",
                ext="mp4",
                task_id="abcd1234",
            )
            self._template_preview_lbl.setText(tr("Preview: {}").format(f"{preview}.mp4"))

    def _insert_template_var(self, var: str) -> None:
        """Insert *var* at the current cursor position in the template input."""
        cursor_pos = self._template_edit.cursorPosition()
        current = self._template_edit.text()
        new_text = current[:cursor_pos] + var + current[cursor_pos:]
        self._template_edit.setText(new_text)
        self._template_edit.setCursorPosition(cursor_pos + len(var))

    def _on_save_thumbnail_changed(self, checked: bool) -> None:
        if not checked:
            self._thumbnail_only_check.setChecked(False)

    def _on_thumbnail_only_changed(self, checked: bool) -> None:
        if checked:
            self._save_thumbnail_check.setChecked(True)
            self._save_thumbnail_check.setEnabled(False)
        else:
            self._save_thumbnail_check.setEnabled(True)

    def _on_sound_toggled(self, enabled: bool) -> None:
        """Enable or disable the sound file row based on the checkbox."""
        self._sound_file_widget.setEnabled(enabled)

    def _on_sound_browse(self) -> None:
        """Open a file dialog to choose a custom notification sound."""
        current = self._sound_file_edit.text() or str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Select Sound File"),
            current,
            "Audio files (*.wav *.mp3);;All files (*)",
        )
        if path:
            self._sound_file_edit.setText(path)

    def _on_sound_preview(self) -> None:
        """Play the currently selected (or default) sound as a preview."""
        from app.utils.sound_player import play_sound
        path = self._sound_file_edit.text().strip()
        play_sound(path)

    def _on_speed_limit_toggled(self, enabled: bool) -> None:
        """Enable or disable the speed input row based on the toggle."""
        self._speed_row_widget.setEnabled(enabled)

    def _on_speed_unit_changed(self, index: int) -> None:
        """Convert displayed value when user switches between KB/s and MB/s."""
        current = self._speed_spin.value()
        if index == 1:  # switched to MB/s
            self._speed_spin.setRange(0.1, 99999.0)
            self._speed_spin.setValue(max(0.1, current / 1024.0))
        else:  # switched to KB/s
            self._speed_spin.setRange(1.0, 999999.0)
            self._speed_spin.setValue(max(1.0, current * 1024.0))

    def _on_startup_toggled(self, enabled: bool) -> None:
        """Enable/disable the minimized sub-option based on the startup checkbox."""
        self._startup_minimized_check.setEnabled(enabled)

    def _update_startup_status(self, registered: bool) -> None:
        """Refresh the startup status label."""
        if registered:
            self._startup_status_lbl.setText(tr("✔ Registered in startup"))
            self._startup_status_lbl.setObjectName("urlValidValid")
        else:
            self._startup_status_lbl.setText(tr("✗ Not registered"))
            self._startup_status_lbl.setObjectName("infoMeta")
        self._startup_status_lbl.setStyleSheet("")

    def _on_default_format_changed(self, fmt: str) -> None:
        """Show bitrate row only when an audio format is selected as default."""
        is_audio = fmt.upper() in ("MP3", "M4A")
        self._bitrate_lbl.setVisible(is_audio)
        self._bitrate_combo.setVisible(is_audio)

    def _on_browse(self) -> None:
        current = self._path_edit.text() or str(Path.home() / "Downloads")
        folder = QFileDialog.getExistingDirectory(
            self,
            tr("Select Download Folder"),
            current,
            QFileDialog.Option.ShowDirsOnly,
        )
        if folder:
            self._path_edit.setText(folder)

    def _refresh_url_history_count(self) -> None:
        count = len(self._config.get("url_history") or [])
        self._url_history_count_lbl.setText(tr("{} URLs saved").format(count))

    def _on_clear_url_history(self) -> None:
        self._config.set("url_history", [])
        self._config.save()
        self._refresh_url_history_count()

    def _on_cookies_browse(self) -> None:
        current = self._cookies_edit.text() or str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Select Cookies File"),
            current,
            "Text files (*.txt);;All files (*)",
        )
        if path:
            self._cookies_edit.setText(path)
            self._cookies_status_lbl.setText("")

    def _on_cookies_check(self) -> None:
        path_str = self._cookies_edit.text().strip()
        if not path_str:
            self._cookies_status_lbl.setText(tr("No file selected"))
            self._cookies_status_lbl.setObjectName("infoMeta")
            self._cookies_status_lbl.setStyleSheet("")
            return

        p = Path(path_str)
        if not p.exists():
            self._cookies_status_lbl.setText(tr("✗ File not found"))
            self._cookies_status_lbl.setObjectName("urlValidInvalid")
            self._cookies_status_lbl.setStyleSheet("")
            return

        if p.stat().st_size == 0:
            self._cookies_status_lbl.setText(tr("✗ File is empty"))
            self._cookies_status_lbl.setObjectName("urlValidInvalid")
            self._cookies_status_lbl.setStyleSheet("")
            return

        # Check for Netscape cookie format header
        try:
            with p.open("r", encoding="utf-8", errors="replace") as fh:
                first_line = fh.readline()
        except OSError:
            self._cookies_status_lbl.setText(tr("✗ Cannot read file"))
            self._cookies_status_lbl.setObjectName("urlValidInvalid")
            self._cookies_status_lbl.setStyleSheet("")
            return

        if "Netscape HTTP Cookie File" in first_line or first_line.startswith("#"):
            self._cookies_status_lbl.setText(tr("✔ Valid cookies file"))
            self._cookies_status_lbl.setObjectName("urlValidValid")
        else:
            self._cookies_status_lbl.setText(tr("⚠ Unknown format (may still work)"))
            self._cookies_status_lbl.setObjectName("infoMeta")
        self._cookies_status_lbl.setStyleSheet("")

    def _on_accept(self) -> None:
        old_theme_mode = self._config.get("theme_mode") or "dark"
        old_lang = self._config.get("language") or "en"

        self._config.set("download_path", self._path_edit.text().strip())
        self._config.set(
            "default_resolution",
            self._resolution_combo.currentText().lower(),
        )
        self._config.set(
            "default_format",
            self._format_combo.currentText().lower(),
        )
        bitrate_text = self._bitrate_combo.currentText()  # e.g. "192 kbps"
        self._config.set("default_audio_bitrate", bitrate_text.split()[0])
        self._config.set("max_concurrent_downloads", self._concurrent_spin.value())

        # Theme mode — resolve display text back to internal value
        theme_display = self._theme_combo.currentText()
        theme_mode_reverse = {
            tr("Follow system"): "system",
            tr("Always dark"): "dark",
            tr("Always light"): "light",
        }
        new_theme_mode = theme_mode_reverse.get(theme_display, "dark")
        self._config.set("theme_mode", new_theme_mode)
        # Keep legacy "theme" key in sync for reference
        new_theme = new_theme_mode  # may be "system", resolved by load_theme

        # Language
        lang_display = self._language_combo.currentText()
        lang_reverse = {"English": "en", "한국어": "ko"}
        new_lang = lang_reverse.get(lang_display, "en")
        self._config.set("language", new_lang)

        self._config.set("notify_on_complete", self._notify_check.isChecked())
        self._config.set("clipboard_detection", self._clipboard_check.isChecked())
        self._config.set("clipboard_auto_fill", self._autofill_check.isChecked())
        self._config.set("minimize_to_tray", self._tray_check.isChecked())
        self._config.set("tray_notifications", self._tray_notify_check.isChecked())
        self._config.set("sound_on_complete", self._sound_check.isChecked())
        self._config.set("sound_file", self._sound_file_edit.text().strip())
        self._config.set("filename_template", self._template_edit.text().strip())
        self._config.set("auto_update_ytdlp", self._auto_update_check.isChecked())

        # After Download
        _file_opts = ["nothing", "open_file", "open_folder"]
        self._config.set(
            "on_file_complete",
            _file_opts[self._on_file_complete_combo.currentIndex()],
        )
        _all_opts = ["nothing", "shutdown", "sleep"]
        self._config.set(
            "on_all_complete",
            _all_opts[self._on_all_complete_combo.currentIndex()],
        )

        # Speed limit
        self._config.set("speed_limit_enabled", self._speed_limit_check.isChecked())
        raw_value = self._speed_spin.value()
        if self._speed_unit_combo.currentText() == "MB/s":
            kbps = int(raw_value * 1024)
        else:
            kbps = int(raw_value)
        self._config.set("speed_limit_kbps", max(1, kbps))

        # Startup
        startup_on = self._startup_check.isChecked()
        startup_min = self._startup_minimized_check.isChecked()
        self._config.set("run_on_startup", startup_on)
        self._config.set("startup_minimized", startup_min)

        # Cookies
        self._config.set("cookies_file", self._cookies_edit.text().strip())

        # URL History
        self._config.set("url_history_max", self._url_history_max_spin.value())

        # Thumbnail defaults
        self._config.set("save_thumbnail", self._save_thumbnail_check.isChecked())
        self._config.set("thumbnail_only", self._thumbnail_only_check.isChecked())

        # Audio Tags
        self._config.set("auto_tag", self._auto_tag_check.isChecked())

        self._config.save()

        # Apply startup registry change immediately
        from app.core.startup import register, unregister
        if startup_on:
            register(minimized=startup_min)
        else:
            unregister()

        self.settings_changed.emit()
        if new_theme_mode != old_theme_mode:
            self.theme_changed.emit(new_theme_mode)
        if new_lang != old_lang:
            self.language_changed.emit(new_lang)

        self.accept()

    # ------------------------------------------------------------------
    # Audio Tags helpers
    # ------------------------------------------------------------------

    def _refresh_mutagen_status(self) -> None:
        """Check whether mutagen is importable and update the status label."""
        try:
            import mutagen  # noqa: F401
            self._mutagen_status_lbl.setText(tr("mutagen installed"))
            self._mutagen_status_lbl.setStyleSheet("color: green;")
            self._install_mutagen_btn.setVisible(False)
        except ImportError:
            self._mutagen_status_lbl.setText(tr("mutagen not installed — tags will not be written"))
            self._mutagen_status_lbl.setStyleSheet("color: orange;")
            self._install_mutagen_btn.setVisible(True)

    def _on_install_mutagen(self) -> None:
        """Install mutagen via pip in a background thread."""
        import subprocess
        import sys
        self._install_mutagen_btn.setEnabled(False)
        self._install_mutagen_btn.setText(tr("Installing…"))

        from PySide6.QtCore import QThread, Signal as _Signal

        class _PipThread(QThread):
            done: _Signal = _Signal(bool, str)

            def run(self) -> None:
                try:
                    result = subprocess.run(
                        [sys.executable, "-m", "pip", "install", "mutagen"],
                        capture_output=True, text=True, timeout=120,
                    )
                    if result.returncode == 0:
                        self.done.emit(True, "")
                    else:
                        self.done.emit(False, result.stderr.strip()[:200])
                except Exception as exc:
                    self.done.emit(False, str(exc))

        self._pip_thread = _PipThread(parent=self)
        self._pip_thread.done.connect(self._on_mutagen_install_done)
        self._pip_thread.start()

    def _on_mutagen_install_done(self, success: bool, error: str) -> None:
        self._install_mutagen_btn.setEnabled(True)
        self._install_mutagen_btn.setText(tr("Install mutagen"))
        if success:
            self._refresh_mutagen_status()
        else:
            self._mutagen_status_lbl.setText(tr("Install failed: {}").format(error))

    def _on_update_now(self) -> None:
        """Start a manual yt-dlp update in the background."""
        from app.workers.update_worker import UpdateWorker
        self._update_btn.setEnabled(False)
        self._update_status_lbl.setText(tr("Updating…"))
        worker = UpdateWorker(auto_update=True, parent=self)
        worker.update_finished.connect(self._on_update_result)
        worker.error.connect(lambda msg: self._on_update_result_error(msg))
        # Keep reference to avoid GC
        self._update_worker = worker
        worker.start()

    def _on_update_result(self, result: object) -> None:
        """Handle the UpdateResult emitted by UpdateWorker."""
        from app.core.updater import UpdateResult
        r: UpdateResult = result  # type: ignore[assignment]
        self._update_btn.setEnabled(True)
        if r.success:
            self._update_status_lbl.setText(r.message)
            self._ytdlp_version_lbl.setText(r.new_version)
        else:
            self._update_status_lbl.setText(tr("Failed: {}").format(r.message[:80]))

    def _on_update_result_error(self, msg: str) -> None:
        """Handle unexpected worker errors."""
        self._update_btn.setEnabled(True)
        self._update_status_lbl.setText(tr("Error (settings): {}").format(msg[:80]))
