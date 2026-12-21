"""
ChannelSubscription dataclass — represents a subscribed YouTube channel.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChannelSubscription:
    url: str
    name: str
    channel_id: str = ""
    max_videos: int = 10
    resolution: str = "Best"
    format: str = "mp4"
    save_path: str = ""
    enabled: bool = True
    last_checked: str = ""          # ISO datetime string, empty = never checked
    last_video_ids: list[str] = field(default_factory=list)  # IDs already queued

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "name": self.name,
            "channel_id": self.channel_id,
            "max_videos": self.max_videos,
            "resolution": self.resolution,
            "format": self.format,
            "save_path": self.save_path,
            "enabled": self.enabled,
            "last_checked": self.last_checked,
            "last_video_ids": self.last_video_ids,
        }

    @classmethod
    def from_dict(cls, data: dict) -> ChannelSubscription:
        return cls(
            url=data.get("url", ""),
            name=data.get("name", ""),
            channel_id=data.get("channel_id", ""),
            max_videos=data.get("max_videos", 10),
            resolution=data.get("resolution", "Best"),
            format=data.get("format", "mp4"),
            save_path=data.get("save_path", ""),
            enabled=data.get("enabled", True),
            last_checked=data.get("last_checked", ""),
            last_video_ids=data.get("last_video_ids", []),
        )
