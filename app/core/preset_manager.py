"""
PresetManager — manages built-in and user-defined quality presets.

Built-in presets are always present and cannot be edited or deleted.
Custom presets are persisted to ~/.tubegrab/presets.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.models.quality_preset import QualityPreset
from app.utils.logger import get_logger

logger = get_logger("core.preset_manager")

_DATA_DIR = Path.home() / ".tubegrab"
_PRESETS_FILE = _DATA_DIR / "presets.json"

# ---------------------------------------------------------------------------
# Built-in presets (non-deletable, non-editable)
# ---------------------------------------------------------------------------

_BUILTIN_PRESETS: list[QualityPreset] = [
    QualityPreset(
        preset_id="__builtin_hq__",
        name="🎬 High Quality",
        resolution="Best",
        format="mp4",
        audio_bitrate="192",
        is_builtin=True,
    ),
    QualityPreset(
        preset_id="__builtin_ds__",
        name="📱 Data Saver",
        resolution="480p",
        format="mp4",
        audio_bitrate="128",
        is_builtin=True,
    ),
    QualityPreset(
        preset_id="__builtin_ao__",
        name="🎵 Audio Only",
        resolution="Best",
        format="mp3",
        audio_bitrate="320",
        is_builtin=True,
    ),
]


class PresetManager:
    """Manages quality presets (built-in + user-defined)."""

    def __init__(self) -> None:
        self._path: Path = _PRESETS_FILE
        self._custom: list[QualityPreset] = []

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def load(self) -> None:
        """Load custom presets from disk."""
        try:
            if not self._path.exists():
                logger.debug("No presets file at %s", self._path)
                return
            with self._path.open("r", encoding="utf-8") as fh:
                raw: list[dict] = json.load(fh)
            items: list[QualityPreset] = []
            for entry in raw:
                try:
                    p = QualityPreset.from_dict(entry)
                    if not p.is_builtin:
                        items.append(p)
                except (KeyError, TypeError) as exc:
                    logger.warning("Skipping malformed preset: %s", exc)
            self._custom = items
            logger.debug("Custom presets loaded — %d items", len(self._custom))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Failed to load presets (%s); starting fresh", exc)
            self._custom = []

    def save(self) -> None:
        """Persist custom presets to disk (built-ins are never stored)."""
        try:
            _DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = [p.to_dict() for p in self._custom]
            with self._path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            logger.debug("Presets saved — %d custom items", len(self._custom))
        except OSError as exc:
            logger.error("Failed to save presets: %s", exc)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def add(self, preset: QualityPreset) -> None:
        """Add a custom preset."""
        preset.is_builtin = False
        self._custom.append(preset)
        self.save()
        logger.info("Preset added — %s", preset.name)

    def remove(self, preset_id: str) -> None:
        """Remove a custom preset (no-op for built-ins)."""
        before = len(self._custom)
        self._custom = [p for p in self._custom if p.preset_id != preset_id]
        if len(self._custom) < before:
            self.save()
            logger.info("Preset removed — id=%s", preset_id)

    def update(self, preset: QualityPreset) -> None:
        """Update a custom preset (no-op for built-ins)."""
        if preset.is_builtin:
            return
        for i, existing in enumerate(self._custom):
            if existing.preset_id == preset.preset_id:
                self._custom[i] = preset
                self.save()
                logger.info("Preset updated — %s", preset.name)
                return

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all(self) -> list[QualityPreset]:
        """Return built-in presets followed by custom presets."""
        return list(_BUILTIN_PRESETS) + list(self._custom)

    def get_by_id(self, preset_id: str) -> QualityPreset | None:
        for p in _BUILTIN_PRESETS:
            if p.preset_id == preset_id:
                return p
        return next((p for p in self._custom if p.preset_id == preset_id), None)
