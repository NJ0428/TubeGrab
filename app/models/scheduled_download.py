"""
ScheduledDownload dataclass — represents a single scheduled download job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class ScheduledDownload:
    url: str
    title: str                        # display name (auto-detected or URL)
    scheduled_time: str               # ISO datetime "YYYY-MM-DDTHH:MM:00"
    repeat: str = "once"              # "once" | "daily" | "weekly"
    resolution: str = "Best"
    format: str = "mp4"
    save_path: str = ""
    schedule_id: str = field(default_factory=lambda: str(uuid4()))
    enabled: bool = True
    last_run: str = ""                # ISO datetime of last execution, or ""

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "schedule_id": self.schedule_id,
            "url": self.url,
            "title": self.title,
            "scheduled_time": self.scheduled_time,
            "repeat": self.repeat,
            "resolution": self.resolution,
            "format": self.format,
            "save_path": self.save_path,
            "enabled": self.enabled,
            "last_run": self.last_run,
        }

    @classmethod
    def from_dict(cls, data: dict) -> ScheduledDownload:
        return cls(
            schedule_id=data.get("schedule_id", str(uuid4())),
            url=data.get("url", ""),
            title=data.get("title", ""),
            scheduled_time=data.get("scheduled_time", ""),
            repeat=data.get("repeat", "once"),
            resolution=data.get("resolution", "Best"),
            format=data.get("format", "mp4"),
            save_path=data.get("save_path", ""),
            enabled=data.get("enabled", True),
            last_run=data.get("last_run", ""),
        )
