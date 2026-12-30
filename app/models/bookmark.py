"""
Bookmark dataclass — a saved URL with a name and optional tags.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass
class Bookmark:
    name: str
    url: str
    tags: list[str] = field(default_factory=list)
    bookmark_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict:
        return {
            "bookmark_id": self.bookmark_id,
            "name": self.name,
            "url": self.url,
            "tags": self.tags,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Bookmark":
        return cls(
            name=data["name"],
            url=data["url"],
            tags=data.get("tags", []),
            bookmark_id=data.get("bookmark_id", str(uuid4())),
            created_at=data.get("created_at", ""),
        )
