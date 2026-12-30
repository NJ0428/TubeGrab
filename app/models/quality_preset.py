"""
QualityPreset dataclass — a named download quality configuration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class QualityPreset:
    name: str
    resolution: str    # "Best", "1080p", "720p", "480p", "360p", "2160p", "1440p"
    format: str        # "mp4", "webm", "mp3", "m4a"
    audio_bitrate: str # "128", "192", "320"
    preset_id: str = field(default_factory=lambda: str(uuid4()))
    is_builtin: bool = False  # built-in presets cannot be edited or deleted

    def to_dict(self) -> dict:
        return {
            "preset_id": self.preset_id,
            "name": self.name,
            "resolution": self.resolution,
            "format": self.format,
            "audio_bitrate": self.audio_bitrate,
            "is_builtin": self.is_builtin,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "QualityPreset":
        return cls(
            name=data["name"],
            resolution=data.get("resolution", "Best"),
            format=data.get("format", "mp4"),
            audio_bitrate=data.get("audio_bitrate", "192"),
            preset_id=data.get("preset_id", str(uuid4())),
            is_builtin=data.get("is_builtin", False),
        )
