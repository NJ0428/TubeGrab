"""
ScheduleManager — persists scheduled downloads to disk.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.models.scheduled_download import ScheduledDownload
from app.utils.logger import get_logger

logger = get_logger("core.schedule_manager")

_SCHEDULES_FILE = Path.home() / ".tubegrab" / "schedules.json"


class ScheduleManager:
    def __init__(self) -> None:
        self._schedules: list[ScheduledDownload] = []
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        try:
            if _SCHEDULES_FILE.exists():
                with open(_SCHEDULES_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._schedules = [ScheduledDownload.from_dict(item) for item in data]
                logger.debug("Loaded %d schedules", len(self._schedules))
        except Exception as exc:
            logger.error("Failed to load schedules: %s", exc)
            self._schedules = []

    def save(self) -> None:
        try:
            _SCHEDULES_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(_SCHEDULES_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    [s.to_dict() for s in self._schedules],
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception as exc:
            logger.error("Failed to save schedules: %s", exc)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def get_all(self) -> list[ScheduledDownload]:
        return list(self._schedules)

    def add(self, schedule: ScheduledDownload) -> None:
        self._schedules.append(schedule)
        self.save()

    def remove(self, schedule_id: str) -> None:
        self._schedules = [s for s in self._schedules if s.schedule_id != schedule_id]
        self.save()

    def update(self, schedule: ScheduledDownload) -> None:
        for i, s in enumerate(self._schedules):
            if s.schedule_id == schedule.schedule_id:
                self._schedules[i] = schedule
                self.save()
                return
        logger.warning("update called for unknown schedule_id: %s", schedule.schedule_id)

    def get_by_id(self, schedule_id: str) -> ScheduledDownload | None:
        for s in self._schedules:
            if s.schedule_id == schedule_id:
                return s
        return None
