"""
ScheduleWorker — background thread that fires scheduled downloads at the right time.

Checks every 30 seconds. For each enabled schedule:
  - "once":   triggers if now >= scheduled_time and has never run
  - "daily":  triggers if HH:MM matches and hasn't run today
  - "weekly": triggers if weekday + HH:MM match and hasn't run this week
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QThread, Signal

from app.core.schedule_manager import ScheduleManager
from app.models.scheduled_download import ScheduledDownload
from app.utils.logger import get_logger

logger = get_logger("workers.schedule_worker")

_CHECK_INTERVAL_MS = 30_000  # 30 seconds


class ScheduleWorker(QThread):
    """Periodically checks all schedules and emits ``triggered`` for due items."""

    triggered: Signal = Signal(str, str, str, str, str)
    # (schedule_id, url, resolution, fmt, save_path)

    def __init__(self, manager: ScheduleManager, parent=None) -> None:
        super().__init__(parent)
        self._manager = manager
        self._running = False

    # ------------------------------------------------------------------
    # Thread lifecycle
    # ------------------------------------------------------------------

    def run(self) -> None:
        self._running = True
        logger.debug("ScheduleWorker started")
        while self._running:
            self._check_schedules()
            # Sleep in 1-second chunks so stop() is responsive
            for _ in range(_CHECK_INTERVAL_MS // 1000):
                if not self._running:
                    break
                self.msleep(1000)
        logger.debug("ScheduleWorker stopped")

    def stop(self) -> None:
        self._running = False

    # ------------------------------------------------------------------
    # Core logic
    # ------------------------------------------------------------------

    def _check_schedules(self) -> None:
        now = datetime.now()
        for sched in self._manager.get_all():
            if not sched.enabled:
                continue
            if self._is_due(sched, now):
                logger.info(
                    "Schedule triggered: id=%s url=%s repeat=%s",
                    sched.schedule_id, sched.url, sched.repeat,
                )
                # Mark as run before emitting so a re-entrant call won't double-fire
                sched.last_run = now.isoformat()
                # Disable "once" schedules after firing
                if sched.repeat == "once":
                    sched.enabled = False
                self._manager.update(sched)
                self.triggered.emit(
                    sched.schedule_id,
                    sched.url,
                    sched.resolution,
                    sched.format,
                    sched.save_path,
                )

    def _is_due(self, sched: ScheduledDownload, now: datetime) -> bool:
        """Return True if *sched* should fire right now."""
        if not sched.scheduled_time:
            return False
        try:
            target = datetime.fromisoformat(sched.scheduled_time)
        except ValueError:
            logger.warning("Invalid scheduled_time for %s: %r", sched.schedule_id, sched.scheduled_time)
            return False

        if sched.repeat == "once":
            if sched.last_run:
                return False  # already fired
            # Fire when current minute >= target minute
            return now.replace(second=0, microsecond=0) >= target.replace(second=0, microsecond=0)

        if sched.repeat == "daily":
            # Fire when HH:MM matches and hasn't run today
            if now.hour != target.hour or now.minute != target.minute:
                return False
            if sched.last_run:
                try:
                    last = datetime.fromisoformat(sched.last_run)
                    if last.date() == now.date():
                        return False  # already ran today
                except ValueError:
                    pass
            return True

        if sched.repeat == "weekly":
            # Fire when weekday + HH:MM matches and hasn't run this week (same date)
            if target.weekday() != now.weekday():
                return False
            if now.hour != target.hour or now.minute != target.minute:
                return False
            if sched.last_run:
                try:
                    last = datetime.fromisoformat(sched.last_run)
                    if last.date() == now.date():
                        return False
                except ValueError:
                    pass
            return True

        return False
